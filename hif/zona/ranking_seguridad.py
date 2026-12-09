"""«¿Cuál es la comuna más segura de la quinta región?»: las comunas de una región ordenadas por casos policiales.

La pidió alguien el 9-dic-2026 con «Pedir que aprendamos a responderlo» y no había respuesta: la ficha mira un lugar,
no compara comunas. Los datos ya estaban: el índice comparativo (data/comunas/indice.json, hif/zona/indice.py) trae la
tasa de casos policiales 2025 del CEAD de las 346 comunas. Aquí se ordenan las de la región y se responde sin IA,
como la pregunta por el sol (hif/zona/asoleo.py): cada punto cita el CEAD.

«Más segura» se mide como menos casos policiales por cada 100 mil habitantes, y se dice así. No es lo mismo que
sentirse seguro ni que haber menos delitos: lo que no se denuncia no aparece, y en las comunas de veraneo los casos se
dividen solo por los residentes.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from hif.zona import cercanos, comunas
from hif.zona.tipos import Lugar

# La pregunta compara comunas por seguridad: «la comuna más segura», «las comunas con menos delitos», «más peligrosa».
_COMPARA = re.compile(
    r"\b(?:mas|menos)\s+(?:segur[ao]s?|insegur[ao]s?|peligros[ao]s?|tranquil[ao]s?)\b|"
    r"\b(?:mas|menos)\s+(?:delitos|delincuencia|robos|asaltos|portonazos|crimen(?:es)?)\b|"
    r"\branking\b.*\b(?:seguridad|delitos|delincuencia)\b|\b(?:seguridad|delitos|delincuencia)\b.*\branking\b")
_COMUNAS = re.compile(r"\bcomunas?\b|\bdonde\b|\bciudad(?:es)?\b|\bsector(?:es)?\b|\bbarrios?\b")
_PEOR = re.compile(r"\bmenos\s+(?:segur|tranquil)|\bmas\s+(?:insegur|peligros|delitos|delincuencia|robos|asaltos|"
                   r"portonazos|crimen)")

# Las regiones por número: «quinta región», «5ta región», «V región», «región de Valparaíso».
_ORDINALES = {"primera": "01", "1ra": "01", "segunda": "02", "2da": "02", "tercera": "03", "3ra": "03",
              "cuarta": "04", "4ta": "04", "quinta": "05", "5ta": "05", "sexta": "06", "6ta": "06",
              "septima": "07", "7ma": "07", "octava": "08", "8va": "08", "novena": "09", "9na": "09",
              "decima": "10", "10ma": "10", "undecima": "11", "onceava": "11", "duodecima": "12", "doceava": "12",
              "decimocuarta": "14", "decimoquinta": "15", "decimosexta": "16"}
_ROMANOS = {"i": "01", "ii": "02", "iii": "03", "iv": "04", "v": "05", "vi": "06", "vii": "07", "viii": "08",
            "ix": "09", "x": "10", "xi": "11", "xii": "12", "xiii": "13", "xiv": "14", "xv": "15", "xvi": "16"}
# Otros nombres de cada región: el corto que usa la gente y el de su capital («la región de Concepción»).
_ALIAS = {"01": ("tarapaca",), "02": ("antofagasta",), "03": ("atacama",), "04": ("coquimbo",),
          "05": ("valparaiso",), "06": ("ohiggins", "o higgins", "libertador"), "07": ("maule",),
          "08": ("biobio", "bio bio", "bio-bio"), "09": ("araucania",), "10": ("los lagos",),
          "11": ("aysen", "aisen"), "12": ("magallanes",), "13": ("metropolitana", "santiago", "rm"),
          "14": ("los rios",), "15": ("arica",), "16": ("nuble",)}
CAPITALES = {"01": "Iquique", "02": "Antofagasta", "03": "Copiapó", "04": "La Serena", "05": "Valparaíso",
             "06": "Rancagua", "07": "Talca", "08": "Concepción", "09": "Temuco", "10": "Puerto Montt",
             "11": "Coyhaique", "12": "Punta Arenas", "13": "Santiago", "14": "Valdivia", "15": "Arica",
             "16": "Chillán"}
CUANTAS = 3
NO_SABEMOS = ("Cuántos delitos no se denuncian en cada comuna: los casos policiales solo cuentan denuncias y "
              "detenciones.")
ADVERTENCIA_FLOTANTE = ("En las comunas de veraneo o con mucho comercio la tasa sube: los casos se dividen solo por "
                        "quienes viven ahí, no por quienes la visitan.")


@dataclass(frozen=True)
class Pedido:
    cut_reg: str  # la región que nombra la pregunta; "" si no nombra ninguna (se usa la del lugar)
    peor: bool  # «la más peligrosa»: se ordena al revés


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


def region_en(texto: str) -> str:
    """El código de la región que nombra el texto («quinta región», «V región», «región del Biobío»), o ""."""
    t = _sin_tildes(texto).replace("'", " ").replace("’", " ")
    m = re.search(r"\b(\w+)\s+region\b", t)
    if m and m.group(1) in _ORDINALES:
        return _ORDINALES[m.group(1)]
    if m and m.group(1) in _ROMANOS and m.group(1) != "i":  # «i región» es raro y choca con otras palabras
        return _ROMANOS[m.group(1)]
    m = re.search(r"\bregion\s+(?:n(?:umero|°|º)?\s*)?(\d{1,2}|[ivx]+)\b", t)
    if m:
        v = m.group(1)
        codigo = v.zfill(2) if v.isdigit() else _ROMANOS.get(v, "")
        if codigo in CAPITALES:
            return codigo
    m = re.search(r"\bregion\s+(?:de\s+(?:la\s+|los\s+)?|del\s+)?([a-z][a-z \-]+)", t)
    if m:
        resto = m.group(1)
        for codigo, nombres in _ALIAS.items():
            if any(resto.startswith(n) for n in nombres):
                return codigo
    if re.search(r"\b(?:la\s+)?rm\b|\bregion metropolitana\b", t):
        return "13"
    return ""


def detectar(pregunta: str) -> Pedido | None:
    """El pedido, si la pregunta compara comunas por seguridad; None si es otra cosa («¿es segura Concón?» la sigue
    respondiendo la ficha)."""
    t = _sin_tildes(pregunta)
    if not (_COMPARA.search(t) and (_COMUNAS.search(t) or region_en(pregunta))):
        return None
    return Pedido(region_en(pregunta), bool(_PEOR.search(t)))


def _region_del_lugar(lugar: Lugar | None) -> str:
    if not lugar or not lugar.comuna:
        return ""
    k = cercanos.clave(lugar.comuna)
    return next((c["cut_reg"] for c in (comunas._indice().get("comunas") or {}).values()
                 if cercanos.clave(c["comuna"]) == k), "")


def _miles(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".")


def _lista(filas: list[dict[str, Any]], campo: str) -> str:
    partes = [f"{f['comuna']} ({_miles(f['valores'][campo])})" for f in filas]
    return partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " y " + partes[-1]


def respuesta(pedido: Pedido, lugar: Lugar | None = None) -> dict[str, Any] | None:
    """La respuesta de la etapa 4, con las comunas de la región ordenadas por casos policiales. None si no se sabe qué
    región es o no hay datos."""
    cut_reg = pedido.cut_reg or _region_del_lugar(lugar)
    todas = [c for c in (comunas._indice().get("comunas") or {}).values()
             if c.get("cut_reg") == cut_reg and (c.get("valores") or {}).get("delitos") is not None]
    if len(todas) < 2:
        return None
    region = todas[0]["region"]
    fuente = (comunas._indice().get("fuentes") or {}).get("delitos_comunas") or cercanos.fuente("delitos_comunas")
    ano = (re.search(r"\b(20\d\d)\b", fuente.get("fuente", "")) or re.search(r"(20\d\d)", fuente.get("fecha", "")))
    ano_txt = ano.group(1) if ano else ""
    orden = sorted(todas, key=lambda c: c["valores"]["delitos"], reverse=pedido.peor)
    violentos = sorted([c for c in todas if c["valores"].get("violentos") is not None],
                       key=lambda c: c["valores"]["violentos"], reverse=pedido.peor)
    n = len(orden)
    primera = orden[0]
    extremo = "más" if pedido.peor else "menos"
    de_region = f"la Región de {region}" if cut_reg != "13" else "la Región Metropolitana"
    corte = f"en {ano_txt} " if ano_txt else ""

    def punto(texto: str) -> dict[str, Any]:
        return {"texto": texto, "citas": [{
            "fuente_id": "ficha:cead", "articulo": "Casos policiales por 100 mil habitantes",
            "titulo": fuente.get("fuente") or "CEAD · Casos policiales", "texto_citado": texto,
            "url": fuente.get("url") or "https://cead.minsegpublica.gob.cl/estadisticas-delictuales/", "oficial": True,
            "fecha": fuente.get("fecha", ""), "advertencias": [comunas.ADVERTENCIA_DELITOS]}]}

    titular = (f"De las {n} comunas de {de_region}, la que tuvo {extremo} casos policiales por habitante {corte}"
               f"fue {primera['comuna']}: {_miles(primera['valores']['delitos'])} cada 100 mil habitantes, según el "
               f"CEAD.")
    puntos = [punto(titular),
              punto(f"Le siguen {_lista(orden[1:CUANTAS], 'delitos')} casos policiales cada 100 mil habitantes.")]
    if violentos:
        puntos.append(punto(f"Si se cuentan solo los delitos violentos (contra la vida o la integridad y robos "
                            f"violentos), las de {extremo} casos son {_lista(violentos[:CUANTAS], 'violentos')} cada "
                            f"100 mil habitantes."))
    otro_extremo = list(reversed(orden[-CUANTAS:]))
    puntos.append(punto(f"En el otro extremo, con {'menos' if pedido.peor else 'más'} casos: "
                        f"{_lista(otro_extremo, 'delitos')} cada 100 mil habitantes."))
    if lugar and lugar.comuna:
        k = cercanos.clave(lugar.comuna)
        if (i := next((i for i, c in enumerate(orden) if cercanos.clave(c["comuna"]) == k), None)) is not None \
                and i >= CUANTAS:
            c = orden[i]
            puntos.append(punto(f"{c['comuna']} queda en el lugar {i + 1} de {n}, con "
                                f"{_miles(c['valores']['delitos'])} casos cada 100 mil habitantes."))
    return {"disponible": True, "respuesta": titular, "puntos": puntos, "no_sabemos": [NO_SABEMOS],
            "siguiente_paso": {"accion": "", "destinatario": "", "borrador": ""},
            "advertencias": [comunas.ADVERTENCIA_DELITOS, ADVERTENCIA_FLOTANTE], "citas_descartadas": 0,
            "reintento": False, "modelo": "sin IA: casos policiales del CEAD"}
