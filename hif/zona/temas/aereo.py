"""Tema «aéreo» del globo y del tablero: aeródromos, helipuertos, zonas sin drones y rutas aéreas (aerovías) de
la DGAC.

Las capas y las frases salen de `hif/zona/aereo.py`, que lee los archivos nacionales aerodromos.csv, aerovias.csv y
pistas.csv de data/nacional/ (`scripts/precargar_nacional.py aerodromos aerovias pistas`). A diferencia de los temas
que leen una precarga por lente, este funciona en cualquier lugar de Chile con punto; sin los archivos no suma nada.

La celda de «Ruido y luz» repite las frases de la ficha (misma fuente y fecha): dice a qué distancia están, no cuánto
ruido hacen.
"""
from __future__ import annotations

from typing import Any

from hif.zona import aereo, herramientas
from hif.zona.temas import Zona
from hif.zona.tipos import Lugar

INDICADOR = "Aeródromos y helipuertos cercanos (DGAC)"


def capas(z: Zona) -> list[dict[str, Any]]:
    if z.lat is None or z.lon is None:
        return []
    return aereo.capas(z.lat, z.lon, z.radio_m)


def celdas(z: Zona) -> list[dict[str, Any]]:
    if z.lat is None or z.lon is None:
        return []
    por = {d.clave: d for d in aereo.datos(Lugar(z.comuna, z.lat, z.lon, comuna=z.comuna))}
    d = herramientas._juntar(por, "aerodromos.helipuertos", "aerodromos.cercano")
    return [herramientas._de(d, "ruido_luz", INDICADOR)] if d else []
