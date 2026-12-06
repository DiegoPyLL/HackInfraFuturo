"""Las tres lentes de «Lo que viene» (#33): ciudad, industria y minería, mar y acuicultura.

Un motor, tres lentes: cambian las fuentes, las capas del mapa y los indicadores; el flujo y las garantías son los
mismos. Las lentes con datos precargados viven en `data/lentes/<slug>/` (SEIA + SMA, y SUBPESCA y MMA en el mar).
"""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from typing import Any

from hif import config
from hif.zona.territorio import clave as slug

DATOS = config.ROOT / "data" / "lentes"

LENTES = {
    "ciudad": {"nombre": "Ciudad", "icono": "🏙️",
               "pregunta": "¿Qué se construye cerca y alcanzan los servicios?"},
    "industria": {"nombre": "Industria y minería", "icono": "⛏️",
                  "pregunta": "¿Qué proyectos industriales vienen y qué han cumplido?"},
    "mar": {"nombre": "Mar y acuicultura", "icono": "🐟",
            "pregunta": "¿Qué pasa con las salmoneras y el mar del que vivo?"},
}

# Lente de cada precarga de la demo (#34, #35, #36).
LENTE_DE_PRECARGA = {"estacion-central": "ciudad", "mejillones": "industria", "calbuco": "mar", "colina": "industria"}

# Data centers (#79): van a la lente industria y, si la pregunta no dice dónde, al territorio precargado con data centers.
# «servidores públicos» no cuenta: es otra cosa.
DATA_CENTER = r"data ?cent(er|re)s?|datacenters?|centros? de (almacenamiento de )?datos|\bservidores\b(?! public)"

_REGLAS = (
    ("industria", DATA_CENTER),
    ("mar", r"salmon|acuicult|caleta|\bpesca|pescador|marea roja|\bmar\b|\bbahia|borde costero|concesion(es)? marina|"
            r"centros? de cultivo|chorito|mitilicult|\bmoluscos?\b"),
    ("industria", r"\bminer|\bmina\b|relave|termoelectric|\bpuerto|portuari|industri|\bplantas? (de|industrial)|hidrogeno|"
                  r"fundici|desaladora|\bfaena|emisiones|chimenea|central (electrica|termica)|\bsma\b|\brca\b|"
                  r"fiscaliza|sancion"),
)
RADIO_PRECARGA_M = 25000


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


@lru_cache(maxsize=1)
def precargas() -> dict[str, dict[str, Any]]:
    """Lentes con datos en disco: {slug: {comuna, centroide, lente, generado}}."""
    salida = {}
    for resumen in sorted(DATOS.glob("*/resumen.json")) if DATOS.is_dir() else []:
        r = json.loads(resumen.read_text(encoding="utf-8"))
        s = resumen.parent.name
        salida[s] = {"slug": s, "comuna": r.get("comuna") or s, "centroide": r.get("centroide"),
                     "lente": LENTE_DE_PRECARGA.get(s, "ciudad"), "generado": r.get("generado", "")}
    return salida


def es_data_center(pregunta: str) -> bool:
    return bool(re.search(DATA_CENTER, _sin_tildes(pregunta)))


def precarga_data_centers() -> dict[str, Any] | None:
    """La precarga con data centers (data_centers.json), para las preguntas que no dicen dónde: Colina, la de la
    demo (#79); si no está, la que tiene más proyectos de data centers."""
    con = {s: p for s, p in precargas().items() if (DATOS / s / "data_centers.json").is_file()}
    if "colina" in con:
        return con["colina"]

    def cuantos(s: str) -> int:
        try:
            return len(json.loads((DATOS / s / "data_centers.json").read_text(encoding="utf-8")).get("proyectos", []))
        except (OSError, ValueError, AttributeError):
            return 0
    return con[max(con, key=cuantos)] if con else None


def precarga_para(comuna: str = "", lat: float | None = None, lon: float | None = None) -> dict[str, Any] | None:
    """La precarga de la comuna, o la más cercana a menos de 25 km del punto."""
    from hif.zona.recolectar import distancia_m
    todas = precargas()
    if comuna and slug(comuna) in todas:
        return todas[slug(comuna)]
    if lat is None or lon is None:
        return None
    cerca = [(distancia_m(lat, lon, *p["centroide"]), p) for p in todas.values() if p.get("centroide")]
    cerca = [x for x in cerca if x[0] <= RADIO_PRECARGA_M]
    return min(cerca, key=lambda x: x[0])[1] if cerca else None


def por_reglas(pregunta: str) -> str:
    """La lente que se nota en la pregunta, o "" si la pregunta no la dice."""
    t = _sin_tildes(pregunta)
    return next((lente for lente, patron in _REGLAS if re.search(patron, t)), "")


def elegir(dicha: str, comuna: str = "", lat: float | None = None, lon: float | None = None) -> tuple[str, str]:
    """La lente final y por qué: la que dice la pregunta; si no dice, la del territorio precargado; si no, ciudad."""
    if dicha in LENTES:
        return dicha, "la pregunta"
    p = precarga_para(comuna, lat, lon)
    if p:
        return p["lente"], f"los datos precargados de {p['comuna']}"
    return "ciudad", "por defecto"


PERFILES_PREDIO = ("busco_vivir", "construyo", "no_dice")


def documentos_predio(comuna: str, datos: list | None = None) -> list[dict[str, str]]:
    """Lo que revisa un estudio de títulos y un perito antes de comprar o construir, con quién lo emite."""
    datos = datos or []
    por = {d.clave: d for d in datos}
    sanitaria = por.get("agua.sanitaria")
    agua_donde = "la empresa sanitaria del sector" if sanitaria else "el comité o cooperativa de agua potable rural (APR)"
    if sanitaria and "territorio operacional de " in sanitaria.valor:
        agua_donde = sanitaria.valor.split("territorio operacional de ")[1].split(" (")[0]
    docs = [
        {"nombre": "Certificado de Informaciones Previas (CIP)", "donde": f"Dirección de Obras Municipales de {comuna}",
         "para_que": "Qué se puede construir (usos, altura, densidad), si el predio está afecto a utilidad pública y "
                     "si está en un área de riesgo (OGUC art. 1.4.4).", "url": ""},
        {"nombre": "Copia de inscripción de dominio con vigencia", "donde": "Conservador de Bienes Raíces",
         "para_que": "Quién es el dueño hoy. Pídela con menos de 30 días.", "url": ""},
        {"nombre": "Certificado de hipotecas, gravámenes, prohibiciones e interdicciones (10 a 30 años)",
         "donde": "Conservador de Bienes Raíces",
         "para_que": "Deudas, servidumbres, embargos, litigios o prohibiciones que impidan vender.", "url": ""},
        {"nombre": "Certificado de no expropiación municipal", "donde": f"Municipalidad de {comuna} (Dirección de Obras)",
         "para_que": "Si una calle, plaza o ensanche proyectado afecta el predio.", "url": ""},
        {"nombre": "Certificado de no expropiación del SERVIU", "donde": "SERVIU regional",
         "para_que": "Si una obra vial o de vivienda del Estado afecta el predio.", "url": ""},
        {"nombre": "Permiso de edificación y certificado de recepción final", "donde": f"Dirección de Obras de {comuna}",
         "para_que": "Que lo construido está aprobado: una ampliación sin permiso no está regularizada.", "url": ""},
        {"nombre": "Certificado de avalúo fiscal y de deuda de contribuciones", "donde": "SII y Tesorería (TGR)",
         "para_que": "Avalúo del predio y contribuciones al día.", "url": "https://www.sii.cl"},
        {"nombre": "Certificado de factibilidad de agua potable y alcantarillado", "donde": agua_donde,
         "para_que": "Que el predio tiene o puede tener agua potable y alcantarillado.", "url": ""},
        {"nombre": "Si es departamento o condominio: certificado de deuda de gastos comunes",
         "donde": "Administración del condominio",
         "para_que": "Que no hay deudas de gastos comunes (Ley 21.442 de copropiedad).", "url": ""},
    ]
    riesgos = [d for d in datos if d.extra.get("hallazgo") and d.grupo in ("riesgo", "tsunami", "volcan")]
    if riesgos or "quebradas.cercanas" in por and por["quebradas.cercanas"].certeza != "sin_dato" \
            and "no dibuja" not in por["quebradas.cercanas"].valor:
        docs.insert(1, {"nombre": "Revisar las áreas de riesgo en el CIP", "donde": f"Dirección de Obras de {comuna}",
                        "para_que": "La búsqueda encontró riesgos cerca (" + ", ".join(
                            sorted({d.etiqueta.split(" · ")[0].lower() for d in riesgos}) or ["quebradas o cauces"])
                                    + "). Un área de riesgo puede exigir estudios o limitar lo que se construye "
                                      "(OGUC art. 2.1.17).", "url": ""})
    return docs


def acciones(lente: str, comuna: str, proyectos: list[dict] | None = None, *, perfil: str = "",
             datos: list | None = None) -> list[dict]:
    """«¿A quién le pregunto?»: borradores por lente. Solo borradores: la persona los revisa y los envía ella.
    Si la persona compra, construye o no dijo su perfil, al final va el checklist de documentos del predio."""
    proyectos = proyectos or []
    en_tramite = [p for p in proyectos if p.get("estado") == "en_tramite" and p.get("tipo") == "proyecto_seia"]
    sancionados = [p for p in proyectos if p.get("estado") == "sancionado"]
    transparencia = "https://www.portaltransparencia.cl"
    lista = []
    if lente == "ciudad":
        lista.append({
            "titulo": "Pedir los permisos de edificación cerca de tu casa", "canal": "Solicitud de transparencia",
            "destinatario": f"Dirección de Obras Municipales de {comuna}", "url": transparencia,
            "borrador": (f"Solicito, conforme a la Ley 20.285, el listado de permisos de edificación y anteproyectos "
                         f"aprobados en la comuna de {comuna} desde el 1 de enero de 2024, con dirección, destino, "
                         f"número de unidades, altura en pisos y fecha de aprobación.")})
    cip = {"titulo": "Saber qué se puede construir en un predio", "canal": "Certificado de Informaciones Previas",
           "destinatario": f"Dirección de Obras Municipales de {comuna}", "url": "",
           "borrador": (f"Solicito el Certificado de Informaciones Previas del predio ubicado en [dirección], rol "
                        f"[rol], comuna de {comuna}.")}
    if lente == "ciudad":
        lista.append(cip)
    if lente in ("industria", "mar") or en_tramite:
        nombre = en_tramite[0]["nombre"] if en_tramite else "[nombre del proyecto]"
        lista.append({
            "titulo": "Opinar sobre un proyecto en evaluación", "canal": "Observación ciudadana en el SEIA",
            "destinatario": "Servicio de Evaluación Ambiental (SEA)",
            "url": en_tramite[0].get("url", "https://seia.sea.gob.cl") if en_tramite else "https://seia.sea.gob.cl",
            "borrador": (f"En el marco de la participación ciudadana del proyecto «{nombre}», observo que [describe el "
                         f"efecto que te preocupa: agua, aire, ruido, tránsito, mar], y solicito que el titular informe "
                         f"cómo lo evaluó y qué medidas propone. Esta observación debe ser respondida en la "
                         f"Resolución de Calificación Ambiental.")})
    if lente in ("industria", "mar"):
        nombre = sancionados[0]["nombre"] if sancionados else "[nombre de la instalación o el centro]"
        lista.append({
            "titulo": "Denunciar un incumplimiento ambiental", "canal": "Denuncia a la Superintendencia del Medio Ambiente",
            "destinatario": "Superintendencia del Medio Ambiente (SMA)", "url": "https://www.sma.gob.cl",
            "borrador": (f"Denuncio que la unidad «{nombre}», en la comuna de {comuna}, estaría incumpliendo [la "
                         f"condición de su RCA o la norma] porque [qué viste, cuándo y dónde]. Adjunto [fotos, videos o "
                         f"registros].")})
    if lente == "mar":
        lista.append({
            "titulo": "Pedir el estado del fondo marino de los centros cercanos", "canal": "Solicitud de transparencia",
            "destinatario": "Servicio Nacional de Pesca y Acuicultura (SERNAPESCA)", "url": transparencia,
            "borrador": (f"Solicito, conforme a la Ley 20.285, los resultados de las Informaciones Ambientales (INFA) "
                         f"de los centros de cultivo de la comuna de {comuna} de los últimos tres años, indicando "
                         f"código de centro, fecha y condición aeróbica o anaeróbica.")})
    if lente == "industria":
        lista.append({
            "titulo": "Pedir los datos de calidad del aire", "canal": "Solicitud de transparencia",
            "destinatario": "Ministerio del Medio Ambiente (SEREMI de la región)", "url": transparencia,
            "borrador": (f"Solicito, conforme a la Ley 20.285, las mediciones de MP10, MP2,5 y SO2 de las estaciones "
                         f"de monitoreo más cercanas a la comuna de {comuna} de los últimos tres años, y la norma "
                         f"aplicable a cada contaminante.")})
    if lente != "ciudad":  # el CIP sirve en todas las lentes, pero sin desplazar la acción propia de la lente
        lista.append(cip)
    if perfil in PERFILES_PREDIO:
        docs = documentos_predio(comuna, datos)
        lista.append({
            "titulo": "Documentos para revisar antes de comprar o construir", "canal": "Checklist del predio",
            "destinatario": "Conservador de Bienes Raíces, Dirección de Obras, SERVIU y SII", "url": "",
            "borrador": "\n".join(f"☐ {d['nombre']} — {d['donde']}: {d['para_que']}" for d in docs),
            "documentos": docs})
    return lista
