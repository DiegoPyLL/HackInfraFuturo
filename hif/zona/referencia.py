"""Lugares relativos: «Quilicura cerca del aeropuerto», «frente a la plaza de Buin».

Nominatim no entiende frases relativas: con el texto completo no encuentra nada, y con «aeropuerto» solo da con un
caserío de Punta Arenas. Este módulo separa el texto en la **base** (la comuna o el sector que la persona nombra) y la
**referencia** (lo que tiene cerca), y calcula dónde buscar:

- si la referencia cae dentro de la base, se busca alrededor de la referencia;
- si cae fuera (el aeropuerto de Santiago está en Pudahuel, no en Quilicura), se busca en el borde de la base que
  mira a la referencia, un poco hacia adentro;
- si la base no trae polígono (un pueblo o un barrio marcado con un punto), en el punto medio entre las dos.

El radio alcanza la referencia, entre `RADIO_CERCA_M` y `RADIO_MAX_M`. Aquí no hay red: las consultas a
OpenStreetMap las hace `hif.zona.recolectar.geocodificar`.
"""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any

Punto = tuple[float, float]  # (lat, lon)
Poligono = list[list[Punto]]  # anillo exterior y hoyos

R_TIERRA = 6371000.0
RADIO_CERCA_M = 1000  # «cerca de X»: lo que se camina en unos 10 minutos
RADIO_MAX_M = 4000  # más allá ya no es «cerca», y la búsqueda se vuelve la comuna entera
ADENTRO_M = 300  # desde el borde hacia adentro: justo en el límite se cuela la comuna vecina
MARGEN_CERCANO_M = 500  # primera búsqueda de la referencia: la base y su orilla
MARGEN_AMPLIO_M = 6000  # segunda búsqueda: lo que se ve desde la base (el aeropuerto desde Quilicura)

# «cerca del», «al lado de la», «a dos cuadras de», «frente al», «junto a los»…
_DE = r"(?:del|de(?:\s+(?:la|las|los|el))?)"
_A = r"(?:al|a(?:\s+(?:la|las|los|el))?)"
_CUANTO = r"(?:una|un|unas|unos|pocas|pocos|dos|tres|cuatro|cinco|diez|\d+)"
_RAIZ_DE = (r"(?:cerca|al\s+lado|a\s+un\s+lado|enfrente|a\s+pasos|"
            rf"a\s+{_CUANTO}\s+(?:cuadras?|calles?|metros|minutos?|km|kil[oó]metros?)|"
            r"detr[aá]s|atr[aá]s|a\s+la\s+altura|en\s+las\s+cercan[ií]as|alrededor|por\s+el\s+lado|"
            r"al\s+(?:norte|sur|oriente|poniente|este|oeste))")
_RAIZ_A = r"(?:cerca|junto|frente|cercan[oa]s?|pr[oó]xim[oa]s?|pegad[oa]s?)"
RELACION = re.compile(rf"\b(?:{_RAIZ_DE}\s+{_DE}|{_RAIZ_A}\s+{_A})\b", re.I)

# «cerca de mi casa» no es un lugar del mapa: la base basta.
_PERSONAL = {"mi", "mis", "tu", "tus", "su", "sus", "nuestro", "nuestra", "nuestros", "nuestras", "aqui", "aquí",
             "aca", "acá", "ahi", "ahí", "alli", "allí", "donde", "casa"}
# Palabras sueltas que quedan entre la base y la relación: «Quilicura, en la parte cerca del aeropuerto».
_RELLENO = {"en", "por", "justo", "muy", "bien", "la", "el", "parte", "sector", "zona", "lado", "que", "queda", "esta",
            "está", "y", "más", "mas"}
_CALLE = re.compile(r"^(?:calle|avenida|av\.?|avda\.?|pasaje|psje\.?|camino|ruta|autopista|carretera)\b", re.I)
# Vías de OpenStreetMap (category «highway»): un paradero o una estación también son «highway», y esos sí sirven.
_VIAS = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "service",
         "living_street", "pedestrian", "footway", "path", "track", "cycleway", "steps", "road", "motorway_link",
         "trunk_link", "primary_link", "secondary_link", "tertiary_link"}
ALIAS = {"plaza": "Plaza de Armas"}


# ---------- texto ----------

def _recortar_base(texto: str) -> str:
    palabras = texto.replace(",", " , ").split()
    while palabras and (palabras[-1].lower() in _RELLENO or palabras[-1] == ","):
        palabras.pop()
    return " ".join(palabras).replace(" ,", ",").strip(" ,;.")


def _limpia(texto: str) -> str:
    return texto.strip(" ,;.:«»\"'").strip()


def separar(texto: str) -> tuple[str, str, str]:
    """`(base, relación, referencia)`. «Quilicura cerca del aeropuerto» ▶ ("Quilicura", "cerca del", "aeropuerto");
    «cerca de la plaza en Buin» ▶ ("Buin", "cerca de la", "plaza"). Sin referencia de mapa: (texto, "", "")."""
    texto = " ".join(texto.split())
    m = RELACION.search(texto)
    if not m:
        return texto, "", ""
    base, despues = _recortar_base(texto[:m.start()]), texto[m.end():]
    if base:
        referencia = re.split(r"[,;.¿?!()]", despues, maxsplit=1)[0]
    else:  # «cerca del aeropuerto, Quilicura» / «cerca del aeropuerto en Quilicura»
        partes = re.split(r"\s*,\s*|\s+en\s+", despues, maxsplit=1)
        referencia, base = partes[0], _limpia(partes[1]) if len(partes) > 1 else ""
    referencia = _limpia(referencia)
    primera = referencia.split()[0].lower() if referencia else ""
    if not referencia or primera in _PERSONAL:
        return (base or texto), "", ""
    return base, " ".join(m.group(0).lower().split()), referencia


_CORTE = re.compile(r"[,;.¿?!()]|\s(?:y|que|para|porque|donde|pero|hay|es|son|con|me|nos|se)\s"
                    r"|\sen\s(?=[A-ZÁÉÍÓÚÑ])")


def en_pregunta(pregunta: str) -> str:
    """«Vivo en Quilicura cerca del aeropuerto, ¿hay ruido?» ▶ «cerca del aeropuerto». Sin referencia de mapa
    («cerca de mi casa») ▶ ""."""
    for m in RELACION.finditer(pregunta):
        referencia = _limpia(_CORTE.split(pregunta[m.end():], maxsplit=1)[0])
        palabras = referencia.split()
        if palabras and palabras[0].lower() not in _PERSONAL and len(palabras) <= 6:
            return f"{' '.join(m.group(0).lower().split())} {referencia}"
    return ""


def _plano(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


def con_referencia(lugar: str, pregunta: str) -> str:
    """El lugar con la referencia que trae la pregunta, si no la tiene: «Quilicura» + «Vivo en Quilicura cerca del
    aeropuerto» ▶ «Quilicura, cerca del aeropuerto». Sin ella, el agente buscaría en el centro de la comuna."""
    if not lugar or RELACION.search(lugar) or not (cerca := en_pregunta(pregunta)):
        return lugar
    referencia = RELACION.sub("", cerca, count=1).strip()
    if _plano(referencia) in _plano(lugar) or _plano(lugar) in _plano(referencia):
        return lugar  # «Maipú, Templo Votivo» ya la trae; «cerca de Buin» es la base misma
    return f"{lugar}, {cerca}"


def es_calle(referencia: str) -> bool:
    return bool(_CALLE.match(referencia.strip()))


def es_nombre_propio(referencia: str) -> bool:
    """«Estadio Nacional» se puede buscar en todo Chile; «aeropuerto» sin comuna es cualquiera."""
    return any(p[:1].isupper() for p in referencia.split())


# ---------- geometría (plano local en metros: basta para unos pocos kilómetros) ----------

def distancia_m(a: Punto, b: Punto) -> float:
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_TIERRA * math.asin(math.sqrt(h))


def _xy(origen: Punto, p: Punto) -> tuple[float, float]:
    x = math.radians(p[1] - origen[1]) * R_TIERRA * math.cos(math.radians(origen[0]))
    return x, math.radians(p[0] - origen[0]) * R_TIERRA


def _latlon(origen: Punto, x: float, y: float) -> Punto:
    return (origen[0] + math.degrees(y / R_TIERRA),
            origen[1] + math.degrees(x / (R_TIERRA * math.cos(math.radians(origen[0])))))


def entre(a: Punto, b: Punto, fraccion: float) -> Punto:
    return a[0] + (b[0] - a[0]) * fraccion, a[1] + (b[1] - a[1]) * fraccion


def poligonos(geojson: dict[str, Any] | None) -> list[Poligono]:
    """Polygon o MultiPolygon de GeoJSON ([lon, lat]) ▶ polígonos en (lat, lon). Otro tipo o nada ▶ []."""
    tipo, coords = (geojson or {}).get("type"), (geojson or {}).get("coordinates") or []
    if tipo == "Polygon":
        coords = [coords]
    elif tipo != "MultiPolygon":
        return []
    return [[[(float(lat), float(lon)) for lon, lat, *_ in anillo] for anillo in poli if len(anillo) >= 4]
            for poli in coords if poli]


def dentro(p: Punto, polis: list[Poligono]) -> bool:
    """Par-impar sobre todos los anillos de cada polígono: los hoyos quedan fuera."""
    lat, lon = p
    for poli in polis:
        adentro = False
        for anillo in poli:
            for (la1, lo1), (la2, lo2) in zip(anillo, anillo[1:]):
                if (la1 > lat) != (la2 > lat) and lon < lo1 + (lat - la1) * (lo2 - lo1) / (la2 - la1):
                    adentro = not adentro
        if adentro:
            return True
    return False


def borde_mas_cercano(p: Punto, polis: list[Poligono]) -> Punto:
    mejor, mejor_d = p, math.inf
    for poli in polis:
        for anillo in poli:
            for a, b in zip(anillo, anillo[1:]):
                (ax, ay), (bx, by) = _xy(p, a), _xy(p, b)
                dx, dy = bx - ax, by - ay
                t = max(0.0, min(1.0, -(ax * dx + ay * dy) / (dx * dx + dy * dy))) if dx or dy else 0.0
                x, y = ax + t * dx, ay + t * dy
                if (d := math.hypot(x, y)) < mejor_d:
                    mejor, mejor_d = _latlon(p, x, y), d
    return mejor


def punto_de_busqueda(centro_base: Punto, ref: Punto, polis: list[Poligono]) -> tuple[Punto, str]:
    """Dónde buscar y cómo se eligió: «referencia» (cae dentro), «borde» (el lado de la base que la mira) o
    «medio» (sin polígono y lejos de la base)."""
    if polis:
        if dentro(ref, polis):
            return ref, "referencia"
        borde = borde_mas_cercano(ref, polis)
        total = distancia_m(borde, centro_base)
        for metros in (ADENTRO_M, ADENTRO_M / 2, 2 * ADENTRO_M, 4 * ADENTRO_M):
            if metros < total and dentro(p := entre(borde, centro_base, metros / total), polis):
                return p, "borde"
        return (centro_base if dentro(centro_base, polis) else borde), "borde"
    if distancia_m(centro_base, ref) <= RADIO_MAX_M:
        return ref, "referencia"
    return entre(centro_base, ref, 0.5), "medio"


def radio(centro: Punto, ref: Punto) -> int:
    """Lo suficiente para alcanzar la referencia, redondeado a 100 m, entre `RADIO_CERCA_M` y `RADIO_MAX_M`."""
    return int(min(RADIO_MAX_M, max(RADIO_CERCA_M, math.ceil(distancia_m(centro, ref) / 100) * 100)))


def caja(r: dict[str, Any], margen_m: float) -> str:
    """El `boundingbox` de Nominatim ([sur, norte, oeste, este]) con un margen, como `viewbox` (oeste,norte,este,sur).
    Una base sin caja (o un punto) usa su coordenada."""
    lat, lon = float(r["lat"]), float(r["lon"])
    sur, norte, oeste, este = (float(x) for x in (r.get("boundingbox") or (lat, lat, lon, lon)))
    dlat = math.degrees(margen_m / R_TIERRA)
    dlon = dlat / max(math.cos(math.radians(lat)), 0.01)
    return f"{oeste - dlon:.5f},{norte + dlat:.5f},{este + dlon:.5f},{sur - dlat:.5f}"


def consulta(referencia: str) -> str:
    """En Chile, «la plaza» de una comuna es su Plaza de Armas (y «plaza» sola es tan común que Nominatim la ignora)."""
    return ALIAS.get(referencia.lower(), referencia)


def _en_caja(c: dict[str, Any], viewbox: str) -> bool:
    oeste, norte, este, sur = (float(x) for x in viewbox.split(","))
    return sur <= float(c["lat"]) <= norte and oeste <= float(c["lon"]) <= este


def elegir(candidatos: list[dict[str, Any]], referencia: str, base: dict[str, Any]) -> dict[str, Any] | None:
    """El más importante según Nominatim: «aeropuerto, Quilicura» trae primero el «Parque Industrial Aeropuerto»
    (un barrio), pero el aeropuerto pesa mucho más. Fuera quedan la base misma, lo que está lejos de ella y, salvo que
    la persona nombre una calle, las vías: «cerca del aeropuerto» no es la «Avenida Aeropuerto». Un paradero sí
    sirve: «Templo Votivo» en OpenStreetMap es un paradero frente al templo."""
    calle, misma, lejos = es_calle(referencia), (base.get("osm_type"), base.get("osm_id")), caja(base, MARGEN_AMPLIO_M)
    validos = [c for c in candidatos
               if (calle or not (c.get("category") == "highway" and c.get("type") in _VIAS))
               and (misma == (None, None) or (c.get("osm_type"), c.get("osm_id")) != misma) and _en_caja(c, lejos)]
    return max(validos, key=lambda c: float(c.get("importance") or 0), default=None)
