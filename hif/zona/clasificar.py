"""Etapa 1: identificar el tipo de consulta, el perfil y el lugar. Mistral rápido con salida JSON.

Si Mistral no está o falla, unas reglas de palabras clave dan una clasificación razonable: la ficha automática sale
igual y la etapa lo dice.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from hif.http import ServiceError
from hif.zona import lentes, llm, referencia, territorio
from hif.zona.tipos import LENTES, PERFILES, TIPOS, Clasificacion

PROMPT = Path(__file__).resolve().parents[2] / "prompts" / "zona" / "clasificar.md"

_REGLAS = (
    ("fuera_de_alcance", r"precio|plusvalia|cuanto vale|cuanto cuesta mi casa|tasacion|por quien votar|ignora (las|tus)"),
    ("riesgos_y_alertas", r"inund|incendio|relave|vertedero|quema|basural|contamin|aluvi|riesgo|seguro|derrame|humo|"
                          r"tsunami|maremoto|volcan|remocion|quebrada|delincu|delito|robo|asalto|seguridad"),
    ("participacion", r"opinar|consulta publica|participa|audiencia|observacion|imagen objetivo"),
    ("legalidad_y_reclamo", r"legal|reclam|denunci|ilegal|demand|paraliz"),
    ("patrimonio", r"patrimon|monumento|zona tipica|conservacion historica"),
    ("tramite", r"certificado|\bcip\b|tramite|recepcion|como pido|solicitar permiso"),
    ("que_se_puede_construir", r"cuantos pisos|se puede construir|puedo construir|altura|densidad|uso de suelo"),
    ("impacto_entorno", r"trafico|sombra|ruido|colegio|consultorio|area verde|plaza|congestion|transporte|escuela|"
                        r"jardin infantil|hospital|cesfam|posta|comisaria|carabineros|internet|wifi|starlink|satelital|"
                        r"alcantarillado|agua potable|luz|luminica|calidad de vida|parque|zonas? verdes?|"
                        r"avion|aeropuerto|aerodromo|aerovia|helicoptero|helipuerto|\bvuelos?\b|\bdron(es)?\b"),
    ("que_viene", r"van a construir|construccion|proyecto|edificio|futuro|nuevo|viene|inmobiliari"),
)


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


# Lo que va antes del nombre de una calle: «Av. Padre Hurtado», «calle Los Andes», «Alonso de Camargo con Colón».
_ANTES_DE_CALLE = re.compile(r"(?:\bav(?:da)?\.?|\bavenida|\bcalle|\bpasaje|\bpsje\.?|\bcamino|\bruta|\bautopista|"
                             r"\bcostanera|\besquina|\bcon|\by)\s+$")


def _lugar_en(pregunta: str) -> str:
    """Sin IA: una comuna conocida (precargas y planes) o lo que sigue a «en» / «de» con mayúscula.

    - Si la persona escribe «comuna de X», manda X.
    - Un nombre que va detrás de «Av.», «calle», «con»… es una calle, no la comuna: en «Alonso de Camargo con Av. Padre
      Hurtado en la comuna de Las Condes» el lugar es Las Condes, no Padre Hurtado (lo pidió alguien el 8-dic-2026).
    - Si nombra varias comunas, manda la que aparece primero: en «Vitacura, Santiago» la comuna es Vitacura."""
    t = _sin_tildes(pregunta)
    conocidas = [p["comuna"] for p in lentes.precargas().values()] + [p.comuna for p in territorio.planes().values()]
    hallados: list[tuple[int, int, int, str]] = []
    for n in set(conocidas):
        for m in re.finditer(rf"\b{re.escape(_sin_tildes(n))}\b", t):
            antes = t[:m.start()]
            if re.search(r"\bcomuna\s+(?:de\s+)?$", antes):
                prioridad = 0
            elif _ANTES_DE_CALLE.search(antes):
                prioridad = 2
            else:
                prioridad = 1
            hallados.append((prioridad, m.start(), -len(n), n))
    if hallados:
        return min(hallados)[3]
    m = re.search(r"\b(?:en|de|cerca de)\s+([A-ZÁÉÍÓÚÑ][\wáéíóúñ]+(?:\s+(?:de\s+)?[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+)*)", pregunta)
    return m.group(1) if m else ""


def por_reglas(pregunta: str, lugar: str = "") -> Clasificacion:
    t = _sin_tildes(pregunta)
    lugar = referencia.con_referencia(lugar or _lugar_en(pregunta), pregunta)
    tipo = next((tipo for tipo, patron in _REGLAS if re.search(patron, t)), "general")
    perfil = ("vivo_aqui" if re.search(r"\bmi (casa|barrio|calle|cuadra|depto|departamento)|vivo en|al lado", t) else
              "trabajo_aqui" if re.search(r"trabajo en|soy (pescador|buzo|alguero|mariscador|trabajador)|mi caleta|"
                                          r"mi (trabajo|pega|bote)|pescadores", t) else
              "busco_vivir" if re.search(r"comprar|arrendar|mudar|busco (casa|depto)", t) else
              "construyo" if re.search(r"invertir|inmobiliaria|mi proyecto|desarroll", t) else "no_dice")
    return Clasificacion(pregunta, tipo, perfil, lugar, "futuro" if tipo == "que_viene" else "hoy",
                         "Clasificada por palabras clave (sin IA).", lentes.por_reglas(pregunta))


def clasificar(pregunta: str, lugar: str = "", perfil: str = "", uso: llm.Uso | None = None, *,
               lente: str = "") -> Clasificacion:
    """`perfil` y `lente`, si la persona los eligió en la pantalla, mandan sobre lo que detecte el modelo."""
    try:
        if not llm.disponible():
            raise ServiceError("mistral", "sin llave")
        datos = llm.json_chat(PROMPT.read_text(encoding="utf-8"),
                              f"<consulta>\n{pregunta}\n</consulta>\n<lugar>\n{lugar}\n</lugar>",
                              modelo=llm.MODELO_RAPIDO, max_tokens=400, uso=uso, nombre="clasificar")
        c = Clasificacion(pregunta,
                          datos.get("tipo") if datos.get("tipo") in TIPOS else "general",
                          datos.get("perfil") if datos.get("perfil") in PERFILES else "no_dice",
                          str(datos.get("lugar") or lugar).strip()[:200],
                          "futuro" if datos.get("horizonte") == "futuro" else "hoy",
                          str(datos.get("motivo") or "").strip()[:240],
                          datos.get("lente") if datos.get("lente") in LENTES else lentes.por_reglas(pregunta))
    except (ServiceError, ValueError, KeyError, TypeError):
        c = por_reglas(pregunta, lugar)
    if perfil in PERFILES and perfil != "no_dice":
        c.perfil = perfil
    if lente in LENTES:
        c.lente = lente
    if lugar.strip():
        c.lugar = lugar.strip()  # lo que escribió la persona manda: el modelo solo lo completa si faltaba
    c.lugar = referencia.con_referencia(c.lugar, pregunta)  # «cerca del aeropuerto» no se pierde
    if lentes.es_data_center(pregunta):  # #79: lente industria y, sin lugar, el territorio con data centers
        c.lente = lente if lente in LENTES else "industria"
        if not c.lugar and (p := lentes.precarga_data_centers()):
            c.lugar = p["comuna"]
    return c
