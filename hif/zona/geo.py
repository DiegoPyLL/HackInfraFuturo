"""Geometría plana mínima, en Python puro (sin shapely): metros alrededor de un punto, punto dentro de un polígono,
área, centro y envolvente convexa. La usan «Tu cuadra» (hif/zona/cuadra.py) y la simulación de sombra (hif/zona/sol.py).

Los polígonos son listas de anillos; un anillo, una lista de (x, y). Las distancias son de barrio (hasta unos pocos
kilómetros): a esa escala, proyectar con un plano tangente en el punto se equivoca en centímetros.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

Punto = tuple[float, float]
Anillo = Sequence[Punto]

RADIO_TIERRA_M = 6_371_000.0


class Plano:
    """Plano tangente en (lat, lon): x al este e y al norte, en metros."""

    def __init__(self, lat: float, lon: float) -> None:
        self.lat, self.lon = lat, lon
        self._m_lat = math.radians(1) * RADIO_TIERRA_M
        self._m_lon = self._m_lat * math.cos(math.radians(lat))

    def a_metros(self, lon: float, lat: float) -> Punto:
        return (lon - self.lon) * self._m_lon, (lat - self.lat) * self._m_lat

    def a_grados(self, x: float, y: float) -> Punto:
        """(lon, lat), en el orden de GeoJSON."""
        return self.lon + x / self._m_lon, self.lat + y / self._m_lat

    def caja(self, radio_m: float) -> tuple[float, float, float, float]:
        """(oeste, sur, este, norte) del círculo de `radio_m` alrededor del punto."""
        dx, dy = radio_m / self._m_lon, radio_m / self._m_lat
        return self.lon - dx, self.lat - dy, self.lon + dx, self.lat + dy


def area_anillo(anillo: Anillo) -> float:
    """Área con signo (positiva si va contra el reloj)."""
    s = 0.0
    for (x1, y1), (x2, y2) in zip(anillo, [*anillo[1:], anillo[0]]):
        s += x1 * y2 - x2 * y1
    return s / 2


def area(poligono: Sequence[Anillo]) -> float:
    """Área de un polígono con huecos: el anillo exterior menos los interiores."""
    if not poligono:
        return 0.0
    return abs(area_anillo(poligono[0])) - sum(abs(area_anillo(h)) for h in poligono[1:])


def centro(anillo: Anillo) -> Punto:
    """Centroide del anillo; si es degenerado (sin área), el promedio de sus vértices."""
    a = area_anillo(anillo)
    if abs(a) < 1e-9:
        n = len(anillo) or 1
        return sum(p[0] for p in anillo) / n, sum(p[1] for p in anillo) / n
    cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(anillo, [*anillo[1:], anillo[0]]):
        f = x1 * y2 - x2 * y1
        cx += (x1 + x2) * f
        cy += (y1 + y2) * f
    return cx / (6 * a), cy / (6 * a)


def en_anillo(x: float, y: float, anillo: Anillo) -> bool:
    """Punto dentro del anillo (rayo horizontal; el borde cuenta de un lado)."""
    dentro = False
    j = len(anillo) - 1
    for i in range(len(anillo)):
        xi, yi = anillo[i]
        xj, yj = anillo[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            dentro = not dentro
        j = i
    return dentro


def en_poligono(x: float, y: float, poligono: Sequence[Anillo]) -> bool:
    """Dentro del anillo exterior y fuera de todos los huecos."""
    return bool(poligono) and en_anillo(x, y, poligono[0]) and not any(en_anillo(x, y, h) for h in poligono[1:])


def caja(puntos: Iterable[Punto]) -> tuple[float, float, float, float]:
    xs, ys = zip(*puntos)
    return min(xs), min(ys), max(xs), max(ys)


def envolvente(puntos: Iterable[Punto]) -> list[Punto]:
    """Envolvente convexa (cadena monótona de Andrew), contra el reloj y sin repetir el primer punto."""
    p = sorted(set(puntos))
    if len(p) <= 2:
        return p

    def giro(o: Punto, a: Punto, b: Punto) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    abajo: list[Punto] = []
    for q in p:
        while len(abajo) >= 2 and giro(abajo[-2], abajo[-1], q) <= 0:
            abajo.pop()
        abajo.append(q)
    arriba: list[Punto] = []
    for q in reversed(p):
        while len(arriba) >= 2 and giro(arriba[-2], arriba[-1], q) <= 0:
            arriba.pop()
        arriba.append(q)
    return abajo[:-1] + arriba[:-1]


def en_convexo(x: float, y: float, convexo: Sequence[Punto]) -> bool:
    """Punto dentro de un polígono convexo dado contra el reloj (más rápido que `en_anillo`)."""
    j = len(convexo) - 1
    for i in range(len(convexo)):
        xi, yi = convexo[i]
        xj, yj = convexo[j]
        if (xi - xj) * (y - yj) - (yi - yj) * (x - xj) < 0:
            return False
        j = i
    return len(convexo) >= 3


def rectangulo(frente_m: float, fondo_m: float, giro_grados: float = 0.0) -> list[Punto]:
    """Rectángulo centrado en el origen: `frente_m` de este a oeste y `fondo_m` de norte a sur, girado `giro_grados`
    en el sentido del reloj (0 = alineado con los puntos cardinales)."""
    a = -math.radians(giro_grados)
    c, s = math.cos(a), math.sin(a)
    mx, my = frente_m / 2, fondo_m / 2
    return [(x * c - y * s, x * s + y * c) for x, y in ((-mx, -my), (mx, -my), (mx, my), (-mx, my))]
