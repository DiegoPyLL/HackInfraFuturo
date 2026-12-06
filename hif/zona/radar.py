"""Radar de problemas recientes del territorio: inundaciones, aluviones, tsunami, volcanes, incendios, relaves,
vertederos y quemas, agua.

Cada tema junta el dato oficial (áreas de riesgo de GeoIDE, catastro de relaves de Sernageomin) con la prensa de
los últimos 12 meses (búsqueda web). Un tema está «activo» si hay un hallazgo oficial cerca o al menos una noticia
fechada en los últimos 12 meses. La prensa nunca se presenta como dato oficial.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, timedelta

from hif.zona.tipos import Dato, Hecho, Referencia, Tema

TEMAS = (
    ("inundacion", "Inundaciones y desbordes", "inundacion"),
    ("remocion", "Aluviones, quebradas y remoción en masa", "remocion"),
    ("tsunami", "Tsunami y marejadas", "tsunami"),
    ("volcanico", "Volcanes", "volcan"),
    ("incendios", "Incendios forestales y de interfaz", "incendio"),
    ("industrial", "Incendios industriales y sustancias peligrosas", "industria"),
    ("relaves", "Relaves y derrames mineros", "relave"),
    ("residuos", "Vertederos, microbasurales y quemas", "residuos"),
    ("agua", "Agua y contaminación", "agua"),
)

# Orden importa: «incendio en un vertedero» es residuos; «incendio en una planta» es industrial.
_PALABRAS = (
    ("relaves", r"relave|relaveducto|tranque de relave|derrame miner|minera"),
    ("residuos", r"vertedero|microbasural|basural|quema|residuo|relleno sanitario"),
    ("industrial", r"planta|frigor|industri|amon[ií]aco|qu[ií]mic|bodega|f[aá]brica|sustancia|gas t[oó]xico|explosi"),
    ("volcanico", r"volc[aá]n|erupci[oó]n|lahar|ceniza volc|sernageomin.*alerta"),
    ("tsunami", r"tsunami|maremoto|marejada|oleaje anormal"),
    ("incendios", r"incendio|forestal|pastizal|interfaz|conaf|brigad"),
    ("remocion", r"aluvi|remoci[oó]n|desliz|derrumbe|quebrada|socav[oó]n|rodado"),
    ("inundacion", r"inund|desborde|crecida|anegamient|temporal|lluvia"),
    ("agua", r"\bagua|sequ[ií]a|escasez h[ií]drica|contamin|malos olores|\bsmog\b|calidad del aire|napas|\bapr\b"),
)

VENTANA_DIAS = 365

INSTRUCCIONES = (
    "Eres un buscador de noticias de Chile para una herramienta pública de información territorial. Buscas en la web "
    "y respondes en español con una lista de hechos verificables, uno por línea, con este formato exacto:\n"
    "- dd/mm/aaaa: el hecho en una frase, con el lugar exacto — medio\n"
    "Solo hechos que estén en los resultados de búsqueda, con su fecha real de publicación. Sin opiniones, sin "
    "culpables y sin hechos de otras comunas. Si no encuentras nada, responde solo: Sin hechos.")


def consulta(lugar_txt: str, comuna: str, region: str, hoy: date) -> str:
    desde = (hoy - timedelta(days=VENTANA_DIAS)).strftime("%d/%m/%Y")
    donde = f"la comuna de {comuna}" if lugar_txt.endswith(comuna) else f"{lugar_txt} y el resto de la comuna de {comuna}"
    return (f"Busca noticias publicadas desde el {desde} sobre {donde} ({region}, Chile) "
            "relacionadas con: incendios forestales o de interfaz; incendios industriales, fugas o sustancias "
            "peligrosas; inundaciones o desbordes; aluviones, derrumbes o remociones en masa; marejadas o alertas "
            "de tsunami; actividad volcánica; relaves o derrames mineros; vertederos ilegales, "
            "microbasurales o quemas; contaminación o escasez de agua. Lista hasta 6 hechos, los más recientes primero.")


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def tema_de(texto: str) -> str:
    t = texto.lower()
    for tema, patron in _PALABRAS:
        if re.search(patron, t) or re.search(patron, _sin_tildes(t)):
            return tema
    return ""


def _fecha(linea: str) -> str:
    if m := re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", linea):
        d, mes, a = int(m.group(1)), int(m.group(2)), int(m.group(3))
    elif m := re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", linea):
        a, mes, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        return ""
    try:
        return date(a, mes, d).isoformat()
    except ValueError:
        return ""


def _medio(url: str) -> str:
    m = re.match(r"https?://(?:www\.|amp\.|m\.)?([^/]+)", url or "")
    return m.group(1) if m else ""


def hechos(bloques: list[dict], busqueda: str) -> list[Hecho]:
    """Bloques de la respuesta de Mistral ▶ hechos con sus enlaces.

    Las referencias llegan intercaladas con el texto, justo después de la línea que respaldan: se marcan en el texto,
    se corta por líneas y cada línea con viñeta se queda con sus marcas.
    """
    texto, refs = [], []
    for b in bloques:
        if b.get("type") == "text":
            texto.append(b.get("text") or "")
        elif b.get("type") == "tool_reference" and b.get("url"):
            refs.append(Referencia(" ".join(str(b.get("title") or "").split())[:200], b["url"], _medio(b["url"])))
            texto.append(f"⟦{len(refs) - 1}⟧")
    salida = []
    for linea in "".join(texto).splitlines():
        marcas = [int(i) for i in re.findall(r"⟦(\d+)⟧", linea)]
        limpia = re.sub(r"\s*⟦\d+⟧", "", linea).strip()
        limpia = re.sub(r"^[-*•]\s*|^\d+[.)]\s*", "", limpia).strip().rstrip(" .") + "."
        if len(limpia) < 25 or not marcas or limpia.lower().startswith("sin hechos"):
            continue
        vistas, propias = set(), []
        for i in marcas:
            if refs[i].url not in vistas:
                vistas.add(refs[i].url)
                propias.append(refs[i])
        salida.append(Hecho(limpia.replace("**", ""), _fecha(limpia), tema_de(limpia), busqueda, propias[:3]))
    return salida


def evaluar(datos: list[Dato], hechos_web: list[Hecho], hoy: date) -> list[Tema]:
    limite = (hoy - timedelta(days=VENTANA_DIAS)).isoformat()
    temas = []
    for id_, nombre, icono in TEMAS:
        oficiales = [d.clave for d in datos if d.tema == id_ and d.extra.get("hallazgo")]
        recientes = [h for h in hechos_web if h.tema == id_ and h.fecha and h.fecha >= limite]
        partes = []
        if oficiales:
            partes.append(f"{len(oficiales)} dato{'s' if len(oficiales) != 1 else ''} oficial"
                          f"{'es' if len(oficiales) != 1 else ''} cerca")
        if recientes:
            partes.append(f"{len(recientes)} noticia{'s' if len(recientes) != 1 else ''} en 12 meses")
        temas.append(Tema(id_, nombre, icono, bool(oficiales or recientes), oficiales, len(recientes),
                          " · ".join(partes) or "sin señales"))
    return temas
