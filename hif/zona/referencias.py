"""Puntos de referencia y distancias en el lugar que dice la persona.

La gente no habla en direcciones: «a tres cuadras del metro Pajaritos», «a 2 km al norte de la planta»,
«Pajaritos con Las Rejas», «cerca del hospital de Temuco», «en 5 km a la redonda de Calbuco». Antes ese texto iba
entero a Nominatim, que no lo encuentra, y el radio era fijo (500 m una dirección, 1,5 km un sector).

- `interpretar(texto)` separa la referencia (lo que se busca en el mapa) de la distancia, el rumbo y el radio. No
  sale a la red.
- `ubicar(texto)` busca la referencia (con la comuna, si la persona la dijo), corre el punto si hay rumbo, busca la
  esquina en OpenStreetMap (Overpass) y deja el radio pedido. Si la referencia no aparece, toma la comuna y lo dice
  en `Lugar.nota`: AnIA le cuenta a la persona cómo se ubicó y le puede pedir otra referencia.

Ejemplos de `interpretar`:

    «a 3 cuadras del metro Pajaritos, Estación Central» ▶ base «metro Pajaritos, Estación Central», radio 300 m
    «a 2 km al norte de la planta, Mejillones»          ▶ base «la planta, Mejillones», 2.000 m al norte
    «Pajaritos con Las Rejas, Estación Central»         ▶ la esquina de Pajaritos con Las Rejas, en Estación Central
    «cerca del Hospital Regional de Temuco»             ▶ base «Hospital Regional de Temuco», radio 1 km
    «en 5 km a la redonda de Calbuco»                   ▶ base «Calbuco», radio 5 km
"""

from __future__ import annotations

import logging
import math
import re
import unicodedata
from dataclasses import dataclass, replace

from hif.http import ServiceError
from hif.zona import comunas, recolectar
from hif.zona.tipos import Lugar

log = logging.getLogger(__name__)

CUADRA_M = 100  # una cuadra en Chile: entre 100 y 125 m de esquina a esquina
A_PIE_M_MIN = 80  # caminando, ~5 km/h
EN_AUTO_M_MIN = 400  # en auto o micro por la ciudad, ~24 km/h
RADIO_MIN_M = 300  # «a 50 m» igual mira la cuadra
RADIO_MAX_M = 20000  # más allá, las fuentes con radio (permisos del INE, GeoIDE) traen demasiado
# «al norte de X» sin distancia: cuánto se corre el punto, según qué tan grande es X
CORRER_SIN_DISTANCIA = {"punto": 500, "sector": 1500, "comuna": 3000}
# «cerca de X» y parecidos: el radio alrededor de X (lo que no está aquí, «al lado», «frente», «detrás», va a 300 m)
RADIO_CERCA = (("muy cerca", 500), ("cerquita", 500), ("a pocas cuadras", 500), ("cerca", 1000), ("cercan", 1000),
               ("proxim", 1000), ("alrededor", 1000), ("en torno", 1000))
RADIO_PEGADO = 300
OVERPASS = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter", "https://overpass.kumi.systems/api/interpreter")

RUMBOS = {"norte": 0, "nororiente": 45, "oriente": 90, "suroriente": 135, "sur": 180, "surponiente": 225,
          "poniente": 270, "norponiente": 315}
SINONIMOS_RUMBO = {"noreste": "nororiente", "este": "oriente", "sureste": "suroriente", "suroeste": "surponiente",
                   "oeste": "poniente", "noroeste": "norponiente"}
NUMEROS = {"un par de": 2, "una": 1, "uno": 1, "un": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
           "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "quince": 15, "veinte": 20,
           "treinta": 30, "cuarenta": 40, "cincuenta": 50, "cien": 100, "media": 0.5, "medio": 0.5}
MODOS_AUTO = ("en auto", "en carro", "en micro", "en bus", "manejando")

# ---------- expresiones (sobre el texto en minúsculas y sin tildes, del mismo largo que el original) ----------

_NUM = r"(?P<num>\d+(?:[.,]\d+)?|" + "|".join(sorted(NUMEROS, key=len, reverse=True)) + ")"
_UNIDAD = r"(?P<unidad>kilometros?|kms?|metros?|mts?|m|cuadras?|manzanas?|minutos?|mins?)"
_MODO = r"(?:\s+(?P<modo>caminando|a pie|andando|en auto|en carro|en micro|en bus|manejando))?"
_DIST = rf"(?<![\w.,]){_NUM}\s*{_UNIDAD}(?!\w)(?P<ymedio>\s+y\s+medi[ao])?{_MODO}"
_RUMBO = (r"(?P<rumbo>nororiente|norponiente|noreste|noroeste|norte|suroriente|surponiente|sureste|suroeste|sur|"
          r"oriente|poniente|este|oeste)")
_DE = r"\s+(?:alrededor\s+del?|en\s+torno\s+al?|desde|del|de)\s+(?P<base>\S.*)"

# «a 300 m del metro», «en un radio de 5 km de Calbuco», «a 2 km al norte de la planta», «5 km a la redonda de X»
R_DISTANCIA = re.compile(
    r"(?:\b(?:en\s+un\s+radio\s+de|un\s+radio\s+de|radio\s+de|a\s+menos\s+de|a\s+unos?|a\s+unas|dentro\s+de|hasta|en|a)"
    rf"\s+)?{_DIST}(?:\s+a\s+la\s+redonda)?(?:\s+(?:hacia\s+el|al|por\s+el)\s+{_RUMBO})?{_DE}")
# «Mejillones en un radio de 10 km», «Calbuco, 5 km a la redonda»
R_RADIO_FINAL = re.compile(rf"^(?P<base>.+?)[\s,]+(?:en\s+)?(?:un\s+)?radio\s+de\s+{_DIST}\s*$")
R_REDONDA_FINAL = re.compile(rf"^(?P<base>.+?)[\s,]+(?:en\s+)?{_DIST}\s+a\s+la\s+redonda\s*$")
# «al norte de Temuco», «en el sector oriente de Calbuco»
R_RUMBO = re.compile(
    r"\b(?:al|hacia\s+el|en\s+el\s+sector|en\s+el\s+lado|por\s+el\s+lado|en\s+la\s+zona|sector|zona)\s+"
    rf"{_RUMBO}\s+(?:del|de)\s+(?P<base>\S.*)")
# «cerca del estadio», «frente a la plaza», «a la vuelta del consultorio»
R_CERCA = re.compile(
    r"\b(?P<rel>muy\s+cerca|cerquita|cerca|cercan[oa]s?|proxim[oa]s?|junto|al\s+lado|al\s+costado|a\s+un\s+costado|"
    r"frente|enfrente|en\s+frente|detras|atras|a\s+la\s+vuelta|alrededor|en\s+torno|pegad[oa]s?|a\s+pasos|"
    r"a\s+unos\s+pasos|a\s+pocas\s+cuadras|a\s+metros)\s+(?:del|de|al|a)\s+(?P<base>\S.*)")
# «esquina de Pajaritos con Las Rejas», «Pajaritos con Las Rejas», «Grecia esq. Vespucio»
R_ESQUINA = re.compile(r"\besquina\s+(?:de\s+)?(?P<a>[^,]+?)\s+(?:con|y)\s+(?P<b>[^,]+)")
R_CON = re.compile(r"^(?P<a>[^,]+?)\s+(?:esquina|esq\.?|con)\s+(?P<b>[^,]+)")
# «Pajaritos entre Las Rejas y 5 de Abril», «entre Las Rejas y 5 de Abril»
R_ENTRE = re.compile(r"^(?:(?P<calle>[^,]+?)\s+)?entre\s+(?P<a>[^,]+?)\s+y\s+(?P<b>[^,]+)")
_RELLENO = re.compile(r"^(?:(?:yo|vivo|estoy|queda|quedo|trabajo|busco|mi\s+casa|esta|en|por)(?:\s+|$))+")
_ARTICULO = re.compile(r"^(?:el|la|los|las)\s+", re.I)
_METRO = re.compile(r"^(?:(?:el|la)\s+)?(?:estaci[oó]n\s+(?:del?\s+)?metro|metro)\s+", re.I)
_CENTRO = re.compile(r"^(?:el\s+)?centro(?:\s+de\s+la\s+ciudad)?$", re.I)  # «el centro de Copiapó» = Copiapó
_PROPIO = re.compile(r"^(?:mi|mis|nuestr[oa]s?)\s+", re.I)  # «mi casa en Buin»: no está en el mapa


def _plano(texto: str) -> str:
    """Minúsculas y sin tildes, con el mismo largo que `texto` (para cortar el original con los mismos índices)."""
    return "".join((unicodedata.normalize("NFKD", c)[:1].lower()[:1] or c) for c in texto)


def metros_txt(m: float) -> str:
    """300 ▶ «300 m»; 1500 ▶ «1,5 km»; 2000 ▶ «2 km»."""
    if m < 1000:
        return f"{int(round(m / 10) * 10)} m"
    return f"{round(m / 1000, 1):g} km".replace(".", ",")


def desplazar(lat: float, lon: float, metros: float, grados: float) -> tuple[float, float]:
    """El punto a `metros` de (lat, lon) en el rumbo `grados` (0 = norte, 90 = oriente)."""
    r, b = 6371000.0, math.radians(grados)
    dlat = metros * math.cos(b) / r
    dlon = metros * math.sin(b) / (r * math.cos(math.radians(lat)))
    return lat + math.degrees(dlat), lon + math.degrees(dlon)


@dataclass(frozen=True)
class Referencia:
    texto: str  # lo que dijo la persona
    base: str  # lo que se busca en el mapa (con la comuna, si la dijo)
    radio_m: int = 0  # el radio pedido alrededor de la referencia; 0 = el de siempre
    distancia_m: int = 0  # con rumbo: cuánto se corre el punto
    rumbo: str = ""  # norte, nororiente, oriente…
    cerca: bool = False  # «cerca de X»: si X es una comuna, es la comuna entera (no un radio)
    conversion: str = ""  # «3 cuadras ≈ 300 m»
    esquina: tuple[str, ...] = ()  # (A, B): la esquina de A con B
    entre: tuple[str, ...] = ()  # (calle, A, B) o ("", A, B): entre A y B

    @property
    def contexto(self) -> str:
        """Lo que va después de la primera coma de la base: la comuna, casi siempre."""
        partes = [p.strip() for p in self.base.split(",") if p.strip()]
        return ", ".join(partes[1:])

    @property
    def relativa(self) -> bool:
        """¿Hay algo más que un lugar (distancia, rumbo, radio, esquina)?"""
        return bool(self.radio_m or self.rumbo or self.esquina or self.entre)


def _fin_distancia(m: re.Match[str]) -> int:
    return max(m.end(g) for g in ("unidad", "ymedio", "modo") if m[g])


def _metros(texto: str, m: re.Match[str]) -> tuple[int, str]:
    """La distancia de un `_DIST` en metros y, si hubo que convertir (cuadras, minutos), cómo se convirtió."""
    num = m["num"]
    if num[0].isdigit():
        n = float(num.replace(".", "")) if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", num) else float(num.replace(",", "."))
    else:
        n = NUMEROS[num]
    if m["ymedio"]:
        n += 0.5
    unidad, modo = m["unidad"], m["modo"] or ""
    if unidad.startswith(("kilo", "km")):
        return int(round(n * 1000)), ""
    dicho = " ".join(texto[m.start("num"):_fin_distancia(m)].split())
    if unidad.startswith(("cuadra", "manzana")):
        metros = n * CUADRA_M
    elif unidad.startswith("min"):
        metros = n * (EN_AUTO_M_MIN if modo in MODOS_AUTO else A_PIE_M_MIN)
        if not modo:
            dicho += " a pie"
    else:
        return int(round(n)), ""
    return int(round(metros)), f"{dicho} ≈ {metros_txt(metros)}"


def _con_prefijo(texto: str, inicio: int, base: str) -> tuple[str, bool]:
    """Lo que la persona dijo antes de la referencia, si es un nombre («Temuco, cerca del hospital»), va como
    contexto. Si trae un número es su dirección: manda la dirección (con la comuna de la base) y la referencia sobra
    (el segundo valor es False)."""
    prefijo = texto[:inicio].strip(" ,.;:")
    if m := _RELLENO.match(_plano(prefijo)):
        prefijo = prefijo[m.end():].strip(" ,.;:")
    if any(c.isdigit() for c in prefijo):
        return ", ".join(x for x in (prefijo, base.partition(",")[2].strip()) if x), False
    if not prefijo or not any(c.isupper() for c in prefijo):
        return base, True
    return f"{base}, {prefijo}", True


def _nombre_propio(texto: str) -> bool:
    t = re.sub(r"^(?:avenida|avda\.?|av\.?|calle|pasaje|psje\.?)\s+", "", texto.strip(), flags=re.I)
    return bool(t) and (t[0].isupper() or t[0].isdigit())


def interpretar(texto: str) -> Referencia:
    """Separa la referencia de la distancia, el rumbo y el radio. Sin relación reconocible, la base es el texto."""
    texto = " ".join(str(texto or "").split())
    t = _plano(texto)
    corte = lambda m, g: texto[m.start(g):m.end(g)].strip()  # noqa: E731

    if m := R_ENTRE.search(t):
        calle, a, b = (corte(m, "calle") if m["calle"] else ""), corte(m, "a"), corte(m, "b")
        resto = texto[m.end():].strip(" ,")
        if _nombre_propio(a) and _nombre_propio(b) and (not calle or _nombre_propio(calle)):
            return Referencia(texto, ", ".join(x for x in (calle or a, resto) if x), entre=(calle, a, b))
    if m := (R_ESQUINA.search(t) or R_CON.search(t)):
        a, b = corte(m, "a"), corte(m, "b")
        if m.re is R_ESQUINA or (_nombre_propio(a) and _nombre_propio(b)):
            resto = texto[m.end():].strip(" ,")
            return Referencia(texto, ", ".join(x for x in (a, resto) if x), esquina=(a, b))

    if m := R_DISTANCIA.search(t):
        base, relativa = _con_prefijo(texto, m.start(), texto[m.start("base"):].strip(" ,."))
        if not relativa:
            return Referencia(texto, base)
        metros, conversion = _metros(texto, m)
        if m["rumbo"]:
            return Referencia(texto, base, distancia_m=metros, rumbo=SINONIMOS_RUMBO.get(m["rumbo"], m["rumbo"]),
                              conversion=conversion)
        return Referencia(texto, base, radio_m=max(metros, RADIO_MIN_M), conversion=conversion)
    if m := (R_RADIO_FINAL.search(t) or R_REDONDA_FINAL.search(t)):
        metros, conversion = _metros(texto, m)
        return Referencia(texto, corte(m, "base").strip(" ,."), radio_m=max(metros, RADIO_MIN_M), conversion=conversion)
    if m := R_RUMBO.search(t):
        base, relativa = _con_prefijo(texto, m.start(), texto[m.start("base"):].strip(" ,."))
        if not relativa:
            return Referencia(texto, base)
        return Referencia(texto, base, rumbo=SINONIMOS_RUMBO.get(m["rumbo"], m["rumbo"]))
    if m := R_CERCA.search(t):
        base, relativa = _con_prefijo(texto, m.start(), texto[m.start("base"):].strip(" ,."))
        if not relativa:
            return Referencia(texto, base)
        rel = " ".join(m["rel"].split())
        radio = next((r for clave, r in RADIO_CERCA if rel.startswith(clave)), RADIO_PEGADO)
        return Referencia(texto, base, radio_m=radio, cerca=True)
    return Referencia(texto, texto)


# ---------- ubicar en el mapa ----------

def _partes(base: str) -> tuple[str, str]:
    """«metro Pajaritos, Estación Central» o «metro Pajaritos en Estación Central» ▶ («metro Pajaritos», «Estación
    Central»). Sin coma, la comuna sale de «… de/en X» solo si X es una comuna de verdad («Plaza de Armas» no)."""
    nombre, _, resto = (x.strip() for x in base.partition(","))
    if not resto:  # el primer corte que deja una comuna conocida: «San Pedro de la Paz» entero, no «la Paz»
        for m in re.finditer(r"\s+(?:de|en)\s+", nombre):
            donde = nombre[m.end():].strip()
            if donde[:1].isupper() and comunas.region_de(donde):
                return nombre[:m.start()].strip(), donde
    return nombre, resto


def _candidatos(base: str) -> list[str]:
    """La base y sus variantes, de la más precisa a la más suelta: tal cual, «X, Comuna», sin «metro» y sin artículo."""
    nombre, comuna = _partes(base)
    variantes = (nombre, _METRO.sub("", nombre), _ARTICULO.sub("", _METRO.sub("", nombre)))
    return list(dict.fromkeys([base] + [", ".join(x for x in (v, comuna) if x) for v in variantes if v]))


def _buscar(base: str) -> tuple[Lugar, str]:
    """`Lugar` de la base y, si no apareció y se tomó la comuna, la nota que lo dice. Sin nada: `SinLugar`."""
    nombre, comuna = _partes(base)
    if comuna and _CENTRO.match(nombre):  # el centro de la comuna es el punto que da OpenStreetMap a la comuna
        return recolectar.geocodificar(comuna), ""
    propio = bool(_PROPIO.match(nombre))
    for candidato in ([] if propio and comuna else _candidatos(base)):
        try:
            return recolectar.geocodificar(candidato), ""
        except recolectar.SinLugar:
            continue
    if comuna:
        try:
            lugar = recolectar.geocodificar(comuna)
        except recolectar.SinLugar:
            pass
        else:
            donde = lugar.nombre or comuna
            if propio:
                return lugar, (f"«{nombre}» no está en el mapa: tomé {donde} completa. Con una calle, una esquina o un "
                               "lugar conocido cerca se puede mirar su cuadra.")
            return lugar, (f"No encontré «{nombre}» en el mapa: tomé {donde} completa. Con una calle, una esquina o un "
                           "lugar conocido cerca se puede precisar.")
    raise recolectar.SinLugar(f"No encontramos «{base}» en Chile. Prueba con una calle y la comuna, una esquina "
                              "(«Pajaritos con Las Rejas, Estación Central») o un lugar conocido cerca.")


def _en_punto(lat: float, lon: float, base: Lugar, **campos) -> Lugar:
    """Un `Lugar` en (lat, lon) con la comuna de ese punto (búsqueda inversa); si no responde, la de `base`."""
    comuna, region, region_nombre = base.comuna, base.region, base.region_nombre
    try:
        inversa = recolectar._osm("/reverse", {"lat": lat, "lon": lon, "zoom": 10}) or {}
    except ServiceError:
        inversa = {}
    if inversa.get("name"):
        direccion = inversa.get("address") or {}
        comuna = inversa["name"]
        region = direccion.get("ISO3166-2-lvl4") or region
        region_nombre = direccion.get("state") or region_nombre
    return replace(base, lat=lat, lon=lon, comuna=comuna, region=region, region_nombre=region_nombre, **campos)


def _rx(nombre: str) -> str:
    """«Av. Las Rejas» ▶ regex de Overpass que no distingue tildes («l[aáAÁ]s r[eéEÉ]j[aáAÁ]s»), sin «Avenida»,
    «Calle»… Cualquier otro signo queda como comodín: así no hay nada que escapar."""
    nucleo = re.sub(r"^(?:avenida|avda\.?|av\.?|calle|pasaje|psje\.?|camino)\s+", "", nombre.strip(), flags=re.I)
    clases = {"a": "[aáAÁ]", "e": "[eéEÉ]", "i": "[iíIÍ]", "o": "[oóOÓ]", "u": "[uúüUÚÜ]", "n": "[nñNÑ]"}
    return "".join(clases.get(c) or (c if c.isalnum() or c in " -" else ".") for c in _plano(nucleo))


def _overpass(consulta: str) -> list[dict]:
    for url in OVERPASS:
        try:
            return recolectar._get("overpass", url, {"data": consulta}).get("elements") or []
        except Exception as exc:  # noqa: BLE001  (Overpass se satura seguido: se prueba el otro servidor)
            log.info("Overpass %s no respondió: %s", url, exc)
    return []


# Dos calles que se cruzan comparten un nodo, pero Nominatim no siempre devuelve el tramo del cruce: en «Alonso de
# Camargo con Av. Padre Hurtado» lo más cercano que da queda a ~60 m. La búsqueda mira la cuadra entera, así que
# un punto a menos de una cuadra del cruce sirve.
ESQUINA_MAX_M = 120


def _tramos(nombre: str, comuna: str, **extra) -> list[list[tuple[float, float]]]:
    """Los tramos (líneas) de una calle en la comuna, según Nominatim, como listas de (lat, lon)."""
    resultados = recolectar._osm("/search", {"q": f"{nombre}, {comuna}", "limit": 10, "countrycodes": "cl",
                                            "polygon_geojson": 1, **extra}) or []
    # Nominatim completa con lo que encuentra cerca («Avenida Apoquindo» dentro de una caja trae «Padre Hurtado Sur»):
    # solo sirven las calles que se llaman como la pedida.
    nucleo = _plano(re.sub(r"^(?:avenida|avda\.?|av\.?|calle|pasaje|psje\.?|camino)\s+", "", nombre.strip(), flags=re.I))
    tramos = []
    for r in resultados:
        if r.get("category") != "highway" or nucleo not in _plano(r.get("name") or ""):
            continue
        g = r.get("geojson") or {}
        lineas = [g["coordinates"]] if g.get("type") == "LineString" else \
            g.get("coordinates") if g.get("type") == "MultiLineString" else []
        tramos += [[(float(p[1]), float(p[0])) for p in linea] for linea in lineas if linea]
    return tramos


def _esquina_nominatim(a: str, b: str, comuna: str) -> list[tuple[float, float]]:
    """La esquina sin Overpass, que se satura seguido (el 9-dic-2026 estaban caídos sus cuatro servidores): los tramos
    de la calle A en la comuna y los de la calle B dentro de la caja de A; donde un punto de A y uno de B quedan a
    menos de ESQUINA_MAX_M, ahí se cruzan."""
    try:
        tramos_a = _tramos(a, comuna)
        if not tramos_a:
            return []
        lats = [p[0] for t in tramos_a for p in t]
        lons = [p[1] for t in tramos_a for p in t]
        margen = 0.002  # ~200 m
        caja = f"{min(lons) - margen},{max(lats) + margen},{max(lons) + margen},{min(lats) - margen}"
        tramos_b = _tramos(b, comuna, viewbox=caja, bounded=1) or _tramos(b, comuna)
    except (ServiceError, ValueError, KeyError) as exc:
        log.info("Nominatim no dio los tramos de %s y %s: %s", a, b, exc)
        return []
    origen = tramos_a[0][0]
    escala_lon = 111_320 * math.cos(math.radians(origen[0]))

    def plano(p: tuple[float, float]) -> tuple[float, float]:  # metros en un plano local: a esta escala, plano
        return (p[1] - origen[1]) * escala_lon, (p[0] - origen[0]) * 110_540

    segs_a = [(plano(t[i]), plano(t[i + 1])) for t in tramos_a for i in range(len(t) - 1)]
    segs_b = [(plano(t[i]), plano(t[i + 1])) for t in tramos_b for i in range(len(t) - 1)]
    mejor: tuple[float, tuple[float, float]] | None = None
    for sa in segs_a:
        for sb in segs_b:
            d, punto = _entre_segmentos(sa, sb)
            if mejor is None or d < mejor[0]:
                mejor = (d, punto)
    if not mejor or mejor[0] > ESQUINA_MAX_M:
        return []
    x, y = mejor[1]
    return [(origen[0] + y / 110_540, origen[1] + x / escala_lon)]


def _entre_segmentos(s: tuple[tuple[float, float], tuple[float, float]],
                     t: tuple[tuple[float, float], tuple[float, float]]) -> tuple[float, tuple[float, float]]:
    """Distancia (m) entre dos segmentos del plano y el punto donde se tocan (o el medio de lo más cercano)."""
    (x1, y1), (x2, y2) = s
    (x3, y3), (x4, y4) = t
    den = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
    if den:
        u = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / den
        v = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / den
        if 0 <= u <= 1 and 0 <= v <= 1:
            return 0.0, (x1 + u * (x2 - x1), y1 + u * (y2 - y1))

    def al_segmento(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> tuple[float, tuple[float, float]]:
        dx, dy = b[0] - a[0], b[1] - a[1]
        largo2 = dx * dx + dy * dy
        k = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / largo2)) if largo2 else 0.0
        q = (a[0] + k * dx, a[1] + k * dy)
        return math.hypot(p[0] - q[0], p[1] - q[1]), ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)

    return min((al_segmento(s[0], *t), al_segmento(s[1], *t), al_segmento(t[0], *s), al_segmento(t[1], *s)),
               key=lambda x: x[0])


def esquina(a: str, b: str, comuna: str = "", cerca: tuple[float, float] | None = None) -> tuple[float, float] | None:
    """Dónde se cruzan las calles `a` y `b` (OpenStreetMap): dentro de la comuna, o a menos de 5 km de `cerca`."""
    if comuna:
        area = f'area["boundary"="administrative"]["admin_level"="8"]["name"~"^{_rx(comuna.split(",")[0])}$",i]->.c;'
        donde = "way(area.c)"
    elif cerca:
        area, donde = "", f"way(around:5000,{cerca[0]:.6f},{cerca[1]:.6f})"
    else:
        return None
    consulta = (f'[out:json][timeout:20];{area}{donde}["highway"]["name"~"{_rx(a)}",i]->.a;'
                f'{donde}["highway"]["name"~"{_rx(b)}",i]->.b;node(w.a)(w.b);out 10;')
    nodos = [(n["lat"], n["lon"]) for n in _overpass(consulta) if "lat" in n and "lon" in n]
    if not nodos and comuna:
        nodos = _esquina_nominatim(a, b, comuna)
    if not nodos:
        return None
    if cerca:
        return min(nodos, key=lambda p: recolectar.distancia_m(cerca[0], cerca[1], p[0], p[1]))
    return nodos[0]


def _ubicar_esquina(ref: Referencia) -> tuple[Lugar, str]:
    a, b = ref.esquina
    calle, nota = _buscar(ref.base)  # la calle A (con la comuna): da la región y sirve de respaldo
    if nota:
        return calle, nota
    punto = esquina(a, b, ref.contexto, None if ref.contexto else (calle.lat, calle.lon))
    if punto is None:
        return calle, (f"No encontré la esquina de {a} con {b} en OpenStreetMap: tomé {calle.nombre or a}. Con la "
                       "comuna o un número de calle se puede precisar.")
    return _en_punto(*punto, calle, nombre=f"{a} con {b}", alcance="punto", referencia=f"la esquina de {a} con {b}"), ""


def _ubicar_entre(ref: Referencia) -> tuple[Lugar, str]:
    calle, a, b = ref.entre
    lugar, nota = _buscar(ref.base)
    if nota:
        return lugar, nota
    if calle:  # «Pajaritos entre Las Rejas y 5 de Abril»: entre las dos esquinas de Pajaritos
        cerca = None if ref.contexto else (lugar.lat, lugar.lon)
        puntos = [esquina(calle, x, ref.contexto, cerca) for x in (a, b)]
    else:  # «entre Las Rejas y 5 de Abril»: entre las dos calles
        puntos = []
        for x in (a, b):
            try:
                y = recolectar.geocodificar(", ".join(v for v in (x, ref.contexto) if v))
                puntos.append((y.lat, y.lon))
            except recolectar.SinLugar:
                puntos.append(None)
    if any(p is None for p in puntos):
        return lugar, f"No encontré el tramo entre {a} y {b}: tomé {lugar.nombre}."
    (la1, lo1), (la2, lo2) = puntos
    radio = int(min(max(recolectar.distancia_m(la1, lo1, la2, lo2) / 2 + 150, RADIO_MIN_M), RADIO_MAX_M))
    nombre = f"{calle + ' ' if calle else ''}entre {a} y {b}"
    return _en_punto((la1 + la2) / 2, (lo1 + lo2) / 2, lugar, nombre=nombre, alcance="punto", radio=radio,
                     referencia=f"{nombre}, a menos de {metros_txt(radio)}"), ""


def _ancla(base: str) -> tuple[Lugar, str]:
    """La referencia en el mapa: una esquina, un tramo o un lugar. La nota, si no apareció y se tomó otra cosa."""
    sub = interpretar(base)
    if sub.entre:
        return _ubicar_entre(sub)
    if sub.esquina:
        return _ubicar_esquina(sub)
    return _buscar(base)


def ubicar(texto: str) -> Lugar:
    """Texto libre con referencias y distancias ▶ `Lugar` con el punto, el radio pedido y cómo se ubicó.

    Sin referencias (una dirección, un sector o una comuna) es `recolectar.geocodificar` de siempre; si no aparece y
    el texto nombra la comuna, se toma la comuna y se dice en `nota`.
    """
    ref = interpretar(texto)
    lugar, nota = _ancla(ref.base if not (ref.entre or ref.esquina) else ref.texto)
    lugar = replace(lugar, texto=ref.texto)
    if nota:  # la referencia no apareció: ni radio ni rumbo, que quedarían alrededor de otra cosa
        return replace(lugar, nota=nota, radio=0, referencia="")
    notas = [ref.conversion] if ref.conversion else []
    if ref.rumbo:
        metros = ref.distancia_m or CORRER_SIN_DISTANCIA.get(lugar.alcance, 1000)
        if not ref.distancia_m:
            notas.append(f"Sin distancia: tomé un punto a unos {metros_txt(metros)} al {ref.rumbo}.")
        referencia = f"{metros_txt(metros)} al {ref.rumbo} de {lugar.nombre}"
        lat, lon = desplazar(lugar.lat, lugar.lon, metros, RUMBOS[ref.rumbo])
        return _en_punto(lat, lon, lugar, nombre=referencia, alcance="punto", referencia=referencia, radio=0,
                         nota=" ".join(notas))
    if ref.radio_m:
        if ref.cerca and lugar.alcance == "comuna":  # «cerca de Buin» es Buin
            return lugar
        radio = min(ref.radio_m, RADIO_MAX_M)
        if radio < ref.radio_m:
            notas.append(f"El radio quedó en {metros_txt(radio)}, el máximo.")
        donde = f"del centro de {lugar.nombre}" if lugar.alcance == "comuna" else f"de {lugar.nombre}"
        return replace(lugar, alcance="sector" if lugar.alcance == "comuna" else lugar.alcance, radio=radio,
                       referencia=f"a menos de {metros_txt(radio)} {donde}", nota=" ".join(notas))
    return lugar
