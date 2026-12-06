"""Aeródromos, helipuertos, rutas aéreas (aerovías) y zonas sin drones de la DGAC cerca de un lugar.

Lee los archivos nacionales de `scripts/precargar_nacional.py aerodromos aerovias pistas` (data/nacional/, ver
`hif.lentes.aip` y `hif.lentes.pistas`): la búsqueda funciona sin red y en cualquier lugar de Chile.

- `datos(lugar)`: el recolector de la búsqueda (`recolectar.RECOLECTORES`). Frases citables: el aeródromo más
  cercano, los helipuertos a menos de 3 km, las aerovías a menos de 10 km y, si el lugar cae en una, la zona sin
  drones de un aeródromo.
- `capas(lat, lon, radio_m)`: las capas del globo (`hif/zona/temas/aereo.py`): aeródromos y helipuertos como
  puntos, la zona sin drones de cada aeródromo y las aerovías recortadas alrededor del lugar, para que una ruta de
  1.000 km no aleje el mapa.

Zona sin drones: la DAN 151 de la DGAC (Ed. 3, mayo de 2024, 151.103 g 5) prohíbe «Operar a una distancia menor de
dos (2) kilómetros de la prolongación del eje de la pista, medidos desde el umbral y a una distancia menor de un (1)
kilómetro paralelo al eje de la pista de un aeródromo». Se dibuja como un rectángulo por pista: 1 km a cada lado del
eje y 2 km más allá de cada umbral. Las pistas salen de OpenStreetMap; sin pista, un círculo de 2 km alrededor del
punto de referencia del aeródromo. Las dos son aproximadas (≈).

Las distancias son en línea recta; a una aerovía, hasta su eje, sobre el círculo máximo entre sus puntos. No miden
ruido. Sin los archivos, todo devuelve [] y la búsqueda sigue.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from hif.zona import cercanos, herramientas
from hif.zona import recolectar as rc
from hif.zona.tipos import Dato, Lugar

RADIO_AERODROMOS_M = 15000
RADIO_HELIPUERTOS_M = 3000
RADIO_AEROVIAS_M = 10000
RADIO_MAPA_HELIPUERTOS_M = 5000  # en el mapa se ven algunos más que en la frase (o los del radio de la consulta)
RADIO_MAPA_M = 20000  # caja de las aerovías en el mapa (o el radio de la consulta, si es mayor)
CERCANO_MAX_M = 50000  # en el mapa, el más cercano de cada tipo entra aunque quede fuera del radio, hasta aquí
PASO_M = 5000  # aerovías densificadas sobre el círculo máximo: con tramos cortos, distancia y recorte son exactos
MAX_NOMBRES = 3  # aeródromos y helipuertos con nombre en una frase
MAX_AEROVIAS = 6
R_TIERRA = 6371000.0

DRONES_UMBRAL_M = 2000  # DAN 151, 151.103 g 5: por la prolongación del eje de la pista, medidos desde el umbral
DRONES_EJE_M = 1000  # y paralelo al eje de la pista, a cada lado
DRONES_SIN_PISTA_M = 2000  # sin pista en OpenStreetMap: círculo alrededor del punto de referencia del aeródromo
ALCANCE_DRONES_M = 10000  # aeródromos que se revisan para saber si el lugar cae en su zona sin drones
DAN151 = "https://www.dgac.gob.cl/wp-content/uploads/2024/05/DAN-151-ED3-27MAY2024.pdf"
DGAC = "Dirección General de Aeronáutica Civil (DGAC)"
FUENTE_DRONES = "DGAC · DAN 151 (151.103 g 5) y pistas de OpenStreetMap"
COLOR_DRONES = "#dc2626"

HORARIOS = {"HJ": "opera de sol a sol", "H24": "opera las 24 horas"}  # abreviaturas OACI
CATEGORIAS = {  # categoría ▶ (nombre en la leyenda, color, nombre del color)
    "aerodromo_publico": ("Aeródromo de uso público", "#1d4ed8", "azul"),
    "aerodromo_privado": ("Aeródromo privado", "#0e7490", "verde azulado"),
    "aerodromo_militar": ("Aeródromo militar", "#4b5563", "gris"),
    "helipuerto": ("Helipuerto", "#db2777", "rosado"),
    "helipuerto_asistencial": ("Helipuerto con fines asistenciales (hospitales)", "#b91c1c", "rojo"),
}
COLOR_AEROVIA = {"inferior": "#d97706", "superior": "#9ca3af"}
ADVERTENCIA = ("Distancias en línea recta: no miden ruido. Para construir en altura cerca de un aeródromo o "
               "helipuerto, la DGAC emite el certificado de altura para edificaciones cercanas a aeródromos y "
               "radioayudas, y el plan regulador puede fijar zonas o radios de restricción a su alrededor (LGUC, "
               "art. 60).")
ADVERTENCIA_AEROVIAS = ("Una aerovía es un corredor de vuelo en altura: no dice a qué altura pasa cada vuelo ni cuánto "
                        "ruido hace. Las rutas de llegada y salida de cada aeropuerto y los corredores visuales de "
                        "helicópteros están en las cartas del AIP (PDF) y no se revisaron.")
REGLA_DRONES = ("La DAN 151 de la DGAC (Ed. 3, mayo de 2024, 151.103 g 5) prohíbe «Operar a una distancia menor de "
                "dos (2) kilómetros de la prolongación del eje de la pista, medidos desde el umbral y a una distancia "
                "menor de un (1) kilómetro paralelo al eje de la pista de un aeródromo».")
ADVERTENCIA_DRONES = (f"{REGLA_DRONES} La pista sale de OpenStreetMap (mapa colaborativo): confírmalo con la DGAC "
                      "antes de volar. Hay otras restricciones, como las zonas restringidas o peligrosas del AIP y los "
                      "NOTAM.")

Punto = tuple[float, float]  # (lat, lon)
Caja = tuple[float, float, float, float]  # (sur, oeste, norte, este)


# ---------- texto ----------

def _n(n: int, uno: str, varios: str) -> str:
    return f"{n} {uno if n == 1 else varios}"


def _radio_txt(m: int) -> str:
    return f"{m // 1000} km" if m >= 1000 and m % 1000 == 0 else rc._distancia_txt(m)


def _donde(lugar: Lugar) -> str:
    return f"del centro de {lugar.comuna}" if lugar.alcance == "comuna" and lugar.comuna else "del lugar"


def _codigos(f: dict[str, str]) -> list[str]:
    return [f"{nombre} {f[clave]}" for nombre, clave in (("OACI", "oaci"), ("IATA", "iata")) if f.get(clave)]


def _uno(d: float, f: dict[str, str]) -> str:
    """«Chicureo» (OACI SCHC, uso público), a 4,4 km"""
    return f"«{f['nombre']}» ({', '.join([*_codigos(f), 'uso ' + f['uso']])}), a {rc._distancia_txt(d)}"


def _item(d: float, f: dict[str, str]) -> str:
    """«Chicureo» (OACI SCHC, uso público, a 4,4 km)"""
    return f"«{f['nombre']}» ({', '.join([*_codigos(f), 'uso ' + f['uso'], 'a ' + rc._distancia_txt(d)])})"


def _base(archivo: str) -> dict[str, str]:
    f = cercanos.fuente(archivo)
    return dict(capa="entorno", fuente=f["fuente"], url=f["url"], fecha=f["fecha"], responsable=f["responsable"])


# ---------- geometría ----------

def _vector(p: Punto) -> tuple[float, float, float]:
    la, lo = math.radians(p[0]), math.radians(p[1])
    return math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)


def _latlon(v: tuple[float, float, float]) -> Punto:
    x, y, z = v
    return math.degrees(math.atan2(z, math.hypot(x, y))), math.degrees(math.atan2(y, x))


def densificar(puntos: list[Punto], paso_m: float = PASO_M) -> list[Punto]:
    """Puntos intermedios cada `paso_m` como máximo sobre el círculo máximo entre puntos consecutivos."""
    salida = puntos[:1]
    for a, b in zip(puntos, puntos[1:]):
        va, vb = _vector(a), _vector(b)
        omega = math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(va, vb)))))
        n = math.ceil(omega * R_TIERRA / paso_m)
        for i in range(1, n if omega > 1e-12 else 0):
            t = i / n
            s1, s2 = math.sin((1 - t) * omega) / math.sin(omega), math.sin(t * omega) / math.sin(omega)
            salida.append(_latlon(tuple(s1 * x + s2 * y for x, y in zip(va, vb))))
        salida.append(b)
    return salida


def _xy(origen: Punto, p: Punto) -> tuple[float, float]:
    """Metros al este y al norte de `origen` (proyección local: exacta para segmentos cortos y cercanos)."""
    return (math.radians(p[1] - origen[1]) * math.cos(math.radians(origen[0])) * R_TIERRA,
            math.radians(p[0] - origen[0]) * R_TIERRA)


def _desde(origen: Punto, x: float, y: float) -> Punto:
    """El punto a `x` metros al este e `y` al norte de `origen` (la inversa de `_xy`)."""
    return (origen[0] + math.degrees(y / R_TIERRA),
            origen[1] + math.degrees(x / (R_TIERRA * math.cos(math.radians(origen[0])))))


def _al_segmento(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Distancia del origen (0, 0) al segmento a–b, en el plano."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    largo2 = dx * dx + dy * dy
    t = 0.0 if largo2 == 0 else max(0.0, min(1.0, -(a[0] * dx + a[1] * dy) / largo2))
    return math.hypot(a[0] + t * dx, a[1] + t * dy)


def distancia_linea_m(lat: float, lon: float, puntos: list[Punto]) -> float:
    """Distancia en línea recta del punto a la polilínea (densificada: segmentos cortos)."""
    origen = (lat, lon)
    if len(puntos) == 1:
        return rc.distancia_m(lat, lon, *puntos[0])
    return min(_al_segmento(_xy(origen, a), _xy(origen, b)) for a, b in zip(puntos, puntos[1:]))


def caja(lat: float, lon: float, radio_m: float) -> Caja:
    dlat = math.degrees(radio_m / R_TIERRA)
    dlon = dlat / max(math.cos(math.radians(lat)), 0.01)
    return lat - dlat, lon - dlon, lat + dlat, lon + dlon


def _se_cruzan(a: Caja, b: Caja) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def _cortar(a: Punto, b: Punto, c: Caja) -> tuple[Punto, Punto] | None:
    """Liang–Barsky: el tramo de a–b dentro de la caja; los extremos que no se cortan quedan idénticos."""
    s, o, n, e = c
    dlat, dlon = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dlon, a[1] - o), (dlon, e - a[1]), (-dlat, a[0] - s), (dlat, n - a[0])):
        if p == 0:
            if q < 0:
                return None
            continue
        t = q / p
        if p < 0:
            if t > t1:
                return None
            t0 = max(t0, t)
        else:
            if t < t0:
                return None
            t1 = min(t1, t)
    return (a if t0 == 0 else (a[0] + t0 * dlat, a[1] + t0 * dlon),
            b if t1 == 1 else (a[0] + t1 * dlat, a[1] + t1 * dlon))


def recortar(puntos: list[Punto], c: Caja) -> list[list[Punto]]:
    """Las partes de la polilínea que quedan dentro de la caja, cortadas en su borde."""
    partes: list[list[Punto]] = []
    actual: list[Punto] = []
    for a, b in zip(puntos, puntos[1:]):
        tramo = _cortar(a, b, c)
        if tramo is None:
            if actual:
                partes.append(actual)
            actual = []
            continue
        entra, sale = tramo
        if actual and actual[-1] != entra:
            partes.append(actual)
            actual = []
        if not actual:
            actual = [entra]
        actual.append(sale)
        if sale != b:  # salió de la caja
            partes.append(actual)
            actual = []
    if actual:
        partes.append(actual)
    return [p for p in partes if len(p) >= 2]


def _ejes(a: Punto, b: Punto) -> tuple[Punto, tuple[float, float], tuple[float, float], float, float, float]:
    """Pista a–b en metros alrededor de su centro: (centro, a, b, largo, ux, uy), con u de a hacia b."""
    centro = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    (ax, ay), (bx, by) = _xy(centro, a), _xy(centro, b)
    largo = math.hypot(bx - ax, by - ay)
    return centro, (ax, ay), (bx, by), largo, (bx - ax) / largo if largo else 0.0, (by - ay) / largo if largo else 0.0


def rectangulo_pista(a: Punto, b: Punto) -> list[Punto]:
    """La zona sin drones de la pista a–b: 1 km a cada lado del eje y 2 km más allá de cada umbral (anillo cerrado,
    en sentido antihorario)."""
    centro, (ax, ay), (bx, by), _, ux, uy = _ejes(a, b)
    nx, ny, u, e = -uy, ux, DRONES_UMBRAL_M, DRONES_EJE_M
    esquinas = [(ax - u * ux + e * nx, ay - u * uy + e * ny), (ax - u * ux - e * nx, ay - u * uy - e * ny),
                (bx + u * ux - e * nx, by + u * uy - e * ny), (bx + u * ux + e * nx, by + u * uy + e * ny)]
    anillo = [_desde(centro, x, y) for x, y in esquinas]
    return anillo + anillo[:1]


def circulo(centro: Punto, radio_m: float, lados: int = 48) -> list[Punto]:
    anillo = [_desde(centro, radio_m * math.cos(2 * math.pi * i / lados), radio_m * math.sin(2 * math.pi * i / lados))
              for i in range(lados)]
    return anillo + anillo[:1]


def en_zona_de_pista(p: Punto, a: Punto, b: Punto) -> float | None:
    """La distancia de `p` a la pista a–b si cae en su zona sin drones; None si queda afuera."""
    centro, (ax, ay), (bx, by), largo, ux, uy = _ejes(a, b)
    if largo < 1:
        return None
    px, py = _xy(centro, p)
    a_lo_largo = (px - ax) * ux + (py - ay) * uy
    al_lado = abs(-(px - ax) * uy + (py - ay) * ux)
    if -DRONES_UMBRAL_M <= a_lo_largo <= largo + DRONES_UMBRAL_M and al_lado <= DRONES_EJE_M:
        return _al_segmento((ax - px, ay - py), (bx - px, by - py))
    return None


# ---------- lo que se arma una vez por archivo ----------

_armados: dict[str, tuple[Any, Any]] = {}


def _armado(archivo: str, armar: Callable[[Any], Any]) -> Any:
    """Lo armado a partir de una tabla nacional, una vez por archivo: se arma de nuevo si cambia la tabla."""
    filas = cercanos.tabla(archivo)
    previo = _armados.get(archivo)
    if previo is None or previo[0] is not filas:
        previo = _armados[archivo] = (filas, armar(filas))
    return previo[1]


def _armar_lineas(filas: Any) -> dict[str, tuple[str, list[Punto], Caja]]:
    grupos: dict[str, list[dict[str, str]]] = {}
    for f in filas:
        grupos.setdefault(f["aerovia"], []).append(f)
    salida = {}
    for nombre, ps in grupos.items():
        ps = sorted(ps, key=lambda f: int(f["orden"]))
        if len(ps) < 2:  # la parte chilena de algunas rutas es un solo punto: no hay línea que dibujar
            continue
        denso = densificar([(float(f["lat"]), float(f["lon"])) for f in ps])
        lats, lons = [p[0] for p in denso], [p[1] for p in denso]
        espacio = ps[0].get("espacio") or ("superior" if nombre.upper().startswith("U") else "inferior")
        salida[nombre] = (espacio, denso, (min(lats), min(lons), max(lats), max(lons)))
    return salida


def lineas() -> dict[str, tuple[str, list[Punto], Caja]]:
    """designador ▶ (espacio, puntos densificados, caja que los contiene)."""
    return _armado("aerovias", _armar_lineas)


def _armar_pistas(filas: Any) -> dict[str, list[tuple[Punto, Punto, str]]]:
    salida: dict[str, list[tuple[Punto, Punto, str]]] = {}
    for f in filas:
        a, b = (float(f["lat1"]), float(f["lon1"])), (float(f["lat2"]), float(f["lon2"]))
        if a != b:
            salida.setdefault(f["oaci"], []).append((a, b, f.get("pista") or ""))
    return salida


def pistas() -> dict[str, list[tuple[Punto, Punto, str]]]:
    """OACI ▶ [(extremo, extremo, designación)] de sus pistas en OpenStreetMap."""
    return _armado("pistas", _armar_pistas)


def aerovias_cerca(lat: float, lon: float, radio_m: float) -> list[tuple[float, str, str]]:
    """(distancia, designador, espacio) de las aerovías a menos de `radio_m`, de la más cercana a la más lejana."""
    c = caja(lat, lon, radio_m)
    cerca = []
    for nombre, (espacio, puntos, contorno) in lineas().items():
        if _se_cruzan(contorno, c) and (d := distancia_linea_m(lat, lon, puntos)) <= radio_m:
            cerca.append((d, nombre, espacio))
    return sorted(cerca)


def zona_drones(lat: float, lon: float) -> dict[str, Any] | None:
    """El aeródromo en cuya zona sin drones cae el punto, el más cercano si son varios: {distancia (a la pista, o al
    punto de referencia si no hay pista), fila, pista, por_pista}. None si no cae en ninguna."""
    por_pista = pistas() if cercanos.tabla("pistas") else {}
    for d, f in cercanos.cerca("aerodromos", lat, lon, ALCANCE_DRONES_M, lambda f: f["tipo"] == "aerodromo"):
        propias = por_pista.get(f["oaci"])
        if propias:
            dentro = [(dd, ref) for a, b, ref in propias if (dd := en_zona_de_pista((lat, lon), a, b)) is not None]
            if dentro:
                dd, ref = min(dentro)
                return {"distancia": dd, "fila": f, "pista": ref, "por_pista": True}
        elif d <= DRONES_SIN_PISTA_M:
            return {"distancia": d, "fila": f, "pista": "", "por_pista": False}
    return None


# ---------- recolector: frases citables para la ficha ----------

def datos(lugar: Lugar) -> list[Dato]:
    if lugar.lat is None or lugar.lon is None:
        return []
    salida: list[Dato] = []
    if cercanos.tabla("aerodromos"):
        salida += _datos_aerodromos(lugar) + _datos_drones(lugar)
    if cercanos.tabla("aerovias"):
        salida += _datos_aerovias(lugar)
    return salida


def _datos_aerodromos(lugar: Lugar) -> list[Dato]:
    todos = cercanos.cerca("aerodromos", lugar.lat, lugar.lon)
    base, donde = _base("aerodromos"), _donde(lugar)
    salida: list[Dato] = []
    aerodromos = [(d, f) for d, f in todos if f["tipo"] != "helipuerto"]
    if aerodromos:
        radio = _radio_txt(RADIO_AERODROMOS_M)
        cerca = [(d, f) for d, f in aerodromos if d <= RADIO_AERODROMOS_M]
        if cerca:
            texto = (f"A menos de {radio} {donde} hay "
                     f"{_n(len(cerca), 'aeródromo registrado', 'aeródromos registrados')} en el AIP de la DGAC. "
                     f"El más cercano es {_uno(*cerca[0])}.")
            if len(cerca) > 1:
                siguen = "; ".join(_item(*x) for x in cerca[1:MAX_NOMBRES])
                texto += f" {'Le sigue' if len(cerca) == 2 else 'Le siguen'}: {siguen}."
        else:
            texto = (f"No hay aeródromos registrados en el AIP de la DGAC a menos de {radio} {donde}. "
                     f"El más cercano es {_uno(*aerodromos[0])}.")
        salida.append(Dato("aerodromos.cercano", etiqueta="Aeródromos y aeropuertos", valor=texto,
                           advertencia=ADVERTENCIA, **base))
    helipuertos = [(d, f) for d, f in todos if f["tipo"] == "helipuerto"]
    if helipuertos:
        radio = _radio_txt(RADIO_HELIPUERTOS_M)
        cerca = [(d, f) for d, f in helipuertos if d <= RADIO_HELIPUERTOS_M]
        if cerca:
            lista = "; ".join(_item(*x) for x in cerca[:MAX_NOMBRES])
            texto = (f"A menos de {radio} {donde} hay "
                     f"{_n(len(cerca), 'helipuerto registrado', 'helipuertos registrados')} en el AIP de la DGAC"
                     + (f": {lista}." if len(cerca) <= MAX_NOMBRES else f". Los {MAX_NOMBRES} más cercanos: {lista}."))
        else:
            texto = (f"No hay helipuertos registrados en el AIP de la DGAC a menos de {radio} {donde}. "
                     f"El más cercano es {_uno(*helipuertos[0])}.")
        salida.append(Dato("aerodromos.helipuertos", etiqueta="Helipuertos", valor=texto, **base))
    return salida


def _datos_drones(lugar: Lugar) -> list[Dato]:
    """Solo si el lugar cae en una zona sin drones: una comuna entera no está «dentro» (el mapa la muestra)."""
    if lugar.alcance == "comuna" or not (z := zona_drones(lugar.lat, lugar.lon)):
        return []
    f, d = z["fila"], rc._distancia_txt(z["distancia"])
    nombre = f"«{f['nombre']}»" + (f" ({', '.join(_codigos(f))})" if _codigos(f) else "")
    if z["por_pista"]:
        texto = (f"El lugar está dentro de la zona sin drones del aeródromo {nombre}: a {d} de su pista"
                 f"{' ' + z['pista'] if z['pista'] else ''}, donde la DGAC prohíbe volar drones (DAN 151).")
    else:
        texto = (f"El lugar está a {d} del aeródromo {nombre}: probablemente dentro de la zona donde la DGAC prohíbe "
                 "volar drones (DAN 151).")
    fecha = (cercanos.fuente("pistas")["fecha"] if z["por_pista"] else "") or cercanos.fuente("aerodromos")["fecha"]
    return [Dato("drones.zona", capa="entorno", etiqueta="Zona sin drones", valor=texto, fuente=FUENTE_DRONES,
                 url=DAN151, fecha=fecha, responsable=DGAC, certeza="aproximado", advertencia=ADVERTENCIA_DRONES)]


def _datos_aerovias(lugar: Lugar) -> list[Dato]:
    if not lineas():
        return []
    radio, donde = _radio_txt(RADIO_AEROVIAS_M), _donde(lugar)
    cerca = aerovias_cerca(lugar.lat, lugar.lon, RADIO_AEROVIAS_M)
    if not cerca:
        texto = f"Ninguna ruta aérea (aerovía) publicada en el AIP de la DGAC pasa a menos de {radio} {donde}."
    else:
        lista = "; ".join(f"{nombre} (a {rc._distancia_txt(d)})" for d, nombre, _ in cerca[:MAX_AEROVIAS])
        if len(cerca) > MAX_AEROVIAS:
            lista += f" y {len(cerca) - MAX_AEROVIAS} más"
        superiores = sum(1 for *_, espacio in cerca if espacio == "superior")
        texto = (f"A menos de {radio} {donde} {'pasa' if len(cerca) == 1 else 'pasan'} "
                 f"{_n(len(cerca), 'ruta aérea (aerovía) publicada', 'rutas aéreas (aerovías) publicadas')} en el AIP "
                 f"de la DGAC: {lista}.")
        if superiores:
            texto += f" {_n(superiores, 'es', 'son')} del espacio aéreo superior (prefijo U)."
    return [Dato("aerovias.cercanas", etiqueta="Rutas aéreas (aerovías)", valor=texto,
                 advertencia=ADVERTENCIA_AEROVIAS, **_base("aerovias"))]


# ---------- capas del globo ----------

def _categoria(f: dict[str, str]) -> str:
    if f["tipo"] == "helipuerto":
        return "helipuerto_asistencial" if "asistencial" in f["uso"] else "helipuerto"
    if f["uso"] == "militar":
        return "aerodromo_militar"
    return "aerodromo_privado" if f["uso"].startswith("privado") else "aerodromo_publico"


def _en_mapa(lat: float, lon: float, radio_m: int) -> list[tuple[float, dict[str, str]]]:
    """Los del radio (15 km los aeródromos, 5 km los helipuertos, o el de la consulta si es mayor) y el más cercano
    de cada tipo hasta 50 km."""
    limite = {"aerodromo": max(radio_m, RADIO_AERODROMOS_M), "helipuerto": max(radio_m, RADIO_MAPA_HELIPUERTOS_M)}
    vistos: set[str] = set()
    salida = []
    for d, f in cercanos.cerca("aerodromos", lat, lon):
        primero = f["tipo"] not in vistos and d <= CERCANO_MAX_M
        vistos.add(f["tipo"])
        if d <= limite[f["tipo"]] or primero:
            salida.append((d, f))
    return salida


def capas(lat: float, lon: float, radio_m: int = 0) -> list[dict[str, Any]]:
    if not cercanos.tabla("aerodromos"):
        return [c for c in (_capa_aerovias(lat, lon, radio_m),) if c]
    en_mapa = _en_mapa(lat, lon, radio_m)
    return [c for c in (_capa_aerodromos(en_mapa), _capa_drones(en_mapa), _capa_aerovias(lat, lon, radio_m)) if c]


def _capa_aerodromos(en_mapa: list[tuple[float, dict[str, str]]]) -> dict[str, Any] | None:
    fuente = cercanos.fuente("aerodromos")
    feats = []
    for d, f in en_mapa:
        cat = _categoria(f)
        horario = HORARIOS.get(f.get("horas") or "", f"horario {f['horas']}" if f.get("horas") else "")
        detalle = " · ".join(x for x in ("Helipuerto" if f["tipo"] == "helipuerto" else "Aeródromo", f"uso {f['uso']}",
                                         *_codigos(f), horario, f"a {rc._distancia_txt(d)} del lugar consultado") if x)
        feats.append(herramientas._feature(
            {"type": "Point", "coordinates": [float(f["lon"]), float(f["lat"])]},
            id=f"aerodromo:{f['oaci'] or f['nombre']}", nombre=f["nombre"], tipo=f["tipo"], estado=None,
            detalle=detalle, categoria=cat, uso=f["uso"], oaci=f["oaci"], iata=f.get("iata") or None,
            distancia_km=round(d / 1000, 1), fuente=fuente["fuente"], fecha=fuente["fecha"],
            url=f.get("aip") or fuente["url"], certeza="✔", color=CATEGORIAS[cat][1]))
    if not feats:
        return None
    leyenda = ". ".join(f"{nombre}: {color}" for nombre, _, color in CATEGORIAS.values())
    return herramientas._capa(
        "aerodromos", "Aeródromos y helipuertos (DGAC)", "aerodromo",
        {"fuente": fuente["fuente"], "url": fuente["url"], "responsable": fuente["responsable"]}, fuente["fecha"],
        feats, visible=False, color=CATEGORIAS["aerodromo_publico"][1],
        nota=f"{leyenda}. Registro vigente del AIP Chile. Distancias en línea recta: no miden ruido.")


def _anillos(anillos: list[list[Punto]]) -> dict[str, Any]:
    coords = [[[[round(p[1], 6), round(p[0], 6)] for p in anillo]] for anillo in anillos]
    return ({"type": "Polygon", "coordinates": coords[0]} if len(coords) == 1 else
            {"type": "MultiPolygon", "coordinates": coords})


def _capa_drones(en_mapa: list[tuple[float, dict[str, str]]]) -> dict[str, Any] | None:
    """La zona sin drones de cada aeropuerto y aeródromo del mapa (los helipuertos no tienen pista: no se dibujan)."""
    por_pista = pistas() if cercanos.tabla("pistas") else {}
    osm, aip = cercanos.fuente("pistas"), cercanos.fuente("aerodromos")
    feats = []
    for _, f in en_mapa:
        if f["tipo"] != "aerodromo":
            continue
        propias = por_pista.get(f["oaci"]) or []
        if propias:
            refs = ", ".join(r for *_, r in propias if r)
            geometria = _anillos([rectangulo_pista(a, b) for a, b, _ in propias])
            detalle = (f"{_n(len(propias), 'pista', 'pistas')} de OpenStreetMap{f' ({refs})' if refs else ''}: 1 km a "
                       "cada lado del eje y 2 km más allá de cada umbral (DAN 151)")
            fecha = osm["fecha"]
        else:
            geometria = _anillos([circulo((float(f["lat"]), float(f["lon"])), DRONES_SIN_PISTA_M)])
            detalle = ("Sin pista en OpenStreetMap: círculo de 2 km alrededor del punto de referencia del aeródromo "
                       "(aproximado)")
            fecha = aip["fecha"]
        feats.append(herramientas._feature(
            geometria, id=f"drones:{f['oaci'] or f['nombre']}", nombre=f"Zona sin drones · {f['nombre']}",
            tipo="zona_drones", estado=None, detalle=detalle, oaci=f["oaci"], fuente=FUENTE_DRONES, fecha=fecha,
            url=DAN151, certeza="≈", color=COLOR_DRONES))
    if not feats:
        return None
    return herramientas._capa(
        "drones", "Zonas sin drones de aeropuertos y aeródromos (DGAC)", "zona_drones",
        {"fuente": FUENTE_DRONES, "url": DAN151, "responsable": DGAC}, osm["fecha"] or aip["fecha"], feats,
        visible=False, certeza="aproximado", color=COLOR_DRONES,
        nota=f"{REGLA_DRONES} Rectángulo por pista: 1 km a cada lado del eje y 2 km más allá de cada umbral, con la "
             "pista de OpenStreetMap; sin pista, un círculo de 2 km alrededor del punto de referencia del aeródromo. "
             "Los helipuertos no tienen pista: no se dibujan. La Ed. 4 de la DAN 151, en consulta desde abril de 2026, "
             "propone un radio de 3 millas náuticas (5,6 km) desde el centro del aeródromo.")


def _capa_aerovias(lat: float, lon: float, radio_m: int) -> dict[str, Any] | None:
    if not cercanos.tabla("aerovias") or not lineas():
        return None
    fuente = cercanos.fuente("aerovias")
    c = caja(lat, lon, max(radio_m, RADIO_MAPA_M))
    feats = []
    for nombre, (espacio, puntos, contorno) in sorted(lineas().items()):
        if not _se_cruzan(contorno, c) or not (partes := recortar(puntos, c)):
            continue
        d = distancia_linea_m(lat, lon, puntos)
        coords = [[[round(p[1], 5), round(p[0], 5)] for p in parte] for parte in partes]
        geometria = ({"type": "LineString", "coordinates": coords[0]} if len(coords) == 1 else
                     {"type": "MultiLineString", "coordinates": coords})
        feats.append(herramientas._feature(
            geometria, id=f"aerovia:{nombre}", nombre=nombre, tipo="aerovia", estado=None,
            detalle=f"Ruta aérea ATS · espacio aéreo {espacio} · a {rc._distancia_txt(d)} del lugar consultado",
            espacio=espacio, distancia_km=round(d / 1000, 1), fuente=fuente["fuente"], fecha=fuente["fecha"],
            url=fuente["url"], certeza="✔", color=COLOR_AEROVIA[espacio]))
    if not feats:
        return None
    return herramientas._capa(
        "aerovias", "Rutas aéreas · aerovías (DGAC)", "aerovia",
        {"fuente": fuente["fuente"], "url": fuente["url"], "responsable": fuente["responsable"]}, fuente["fecha"],
        feats, visible=False, color=COLOR_AEROVIA["inferior"],
        nota=f"Ámbar: espacio aéreo inferior; gris: superior (prefijo U). {ADVERTENCIA_AEROVIAS}")
