"""Dónde está el sol y qué sombra da un edificio. Python puro, sin red.

La posición del sol sale de las fórmulas de la NOAA (Global Monitoring Laboratory, «General Solar Position
Calculations»): se equivocan en menos de un minuto de tiempo, de sobra para una sombra de barrio.

La sombra de un edificio de planta rectangular y techo plano sobre suelo plano es, a cada hora, la envolvente de su
planta y de esa misma planta corrida `altura / tan(elevación del sol)` metros en la dirección contraria al sol.
Es una sombra **como máximo**: no descuenta la que ya dan los edificios que existen ni el relieve.
"""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from hif.zona import geo

ZONA_CHILE = ZoneInfo("America/Santiago")
# Con el sol más bajo que esto la sombra se alarga sin fin y ya casi todo está a la sombra de algo: no se cuenta.
ELEVACION_MINIMA = 10.0
PASO_MINUTOS = 30
URL_NOAA = "https://gml.noaa.gov/grad/solcalc/solareqns.PDF"


def posicion(lat: float, lon: float, cuando: datetime) -> tuple[float, float]:
    """(elevación sobre el horizonte, azimut desde el norte en el sentido del reloj), en grados. `cuando` con zona."""
    t = cuando.astimezone(UTC)
    dia_juliano = t.toordinal() + 1721424.5 + (t.hour + t.minute / 60 + t.second / 3600) / 24
    siglo = (dia_juliano - 2451545.0) / 36525
    longitud_media = (280.46646 + siglo * (36000.76983 + siglo * 0.0003032)) % 360
    anomalia = math.radians(357.52911 + siglo * (35999.05029 - 0.0001537 * siglo))
    excentricidad = 0.016708634 - siglo * (0.000042037 + 0.0000001267 * siglo)
    centro = (math.sin(anomalia) * (1.914602 - siglo * (0.004817 + 0.000014 * siglo))
              + math.sin(2 * anomalia) * (0.019993 - 0.000101 * siglo) + math.sin(3 * anomalia) * 0.000289)
    nodo = math.radians(125.04 - 1934.136 * siglo)
    longitud = math.radians(longitud_media + centro - 0.00569 - 0.00478 * math.sin(nodo))
    oblicuidad = math.radians(23 + (26 + (21.448 - siglo * (46.815 + siglo * (0.00059 - siglo * 0.001813))) / 60) / 60
                              + 0.00256 * math.cos(nodo))
    declinacion = math.asin(math.sin(oblicuidad) * math.sin(longitud))
    y = math.tan(oblicuidad / 2) ** 2
    l0 = math.radians(longitud_media)
    ecuacion_tiempo = 4 * math.degrees(
        y * math.sin(2 * l0) - 2 * excentricidad * math.sin(anomalia)
        + 4 * excentricidad * y * math.sin(anomalia) * math.cos(2 * l0)
        - 0.5 * y * y * math.sin(4 * l0) - 1.25 * excentricidad ** 2 * math.sin(2 * anomalia))
    minutos = t.hour * 60 + t.minute + t.second / 60
    angulo_horario = math.radians(((minutos + ecuacion_tiempo + 4 * lon) % 1440) / 4 - 180)
    fi = math.radians(lat)
    coseno = math.sin(fi) * math.sin(declinacion) + math.cos(fi) * math.cos(declinacion) * math.cos(angulo_horario)
    elevacion = 90 - math.degrees(math.acos(max(-1.0, min(1.0, coseno))))
    azimut = (math.degrees(math.atan2(math.sin(angulo_horario),
                                      math.cos(angulo_horario) * math.sin(fi) - math.tan(declinacion) * math.cos(fi)))
              + 180) % 360
    return elevacion, azimut


def solsticio_invierno(anio: int) -> date:
    """El día con menos sol del año en el hemisferio sur (21 de junio; varía un día según el año)."""
    return date(anio, 6, 21)


def horas(lat: float, lon: float, dia: date, *, minima: float = ELEVACION_MINIMA,
          paso_min: int = PASO_MINUTOS) -> list[dict[str, float | str]]:
    """El sol de ese día cada `paso_min` minutos (hora de Chile), solo mientras está a más de `minima` grados."""
    salida = []
    t = datetime(dia.year, dia.month, dia.day, 0, 0, tzinfo=ZONA_CHILE)
    for _ in range(24 * 60 // paso_min):
        elevacion, azimut = posicion(lat, lon, t)
        if elevacion >= minima:
            salida.append({"hora": t.strftime("%H:%M"), "elevacion": round(elevacion, 1), "azimut": round(azimut, 1)})
        t += timedelta(minutes=paso_min)
    return salida


def sombra(planta: list[geo.Punto], altura_m: float, elevacion: float, azimut: float) -> list[geo.Punto]:
    """Sombra en el suelo (metros, contra el reloj) de un prisma de esa planta y altura, con el sol en esa posición."""
    largo = altura_m / math.tan(math.radians(elevacion))
    hacia = math.radians(azimut + 180)  # la sombra cae al lado contrario del sol
    dx, dy = largo * math.sin(hacia), largo * math.cos(hacia)
    return geo.envolvente([*planta, *((x + dx, y + dy) for x, y in planta)])


def largo_sombra(altura_m: float, elevacion: float) -> float:
    return altura_m / math.tan(math.radians(elevacion))
