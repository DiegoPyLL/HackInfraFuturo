"""Tema «minería» del globo y del tablero: instalaciones mineras, pasivos ambientales mineros y exploración (SIGEX)
de Sernageomin.

Las capas y las frases salen de `hif/zona/mineria.py`, que lee los archivos nacionales mineria_instalaciones.csv,
mineria_pasivos.csv y sigex_proyectos.csv de data/nacional/ (`scripts/precargar_nacional.py mineria pasivos sigex`).
Funciona en cualquier lugar de Chile con punto; sin los archivos no suma nada.

La celda de «Riesgos» repite la frase de la ficha sobre los pasivos ambientales mineros (misma fuente y fecha).
"""
from __future__ import annotations

from typing import Any

from hif.zona import herramientas, mineria
from hif.zona.temas import Zona
from hif.zona.tipos import Lugar

INDICADOR = "Pasivos ambientales mineros cercanos (Sernageomin)"


def capas(z: Zona) -> list[dict[str, Any]]:
    if z.lat is None or z.lon is None:
        return []
    return mineria.capas(z.lat, z.lon, z.radio_m)


def celdas(z: Zona) -> list[dict[str, Any]]:
    if z.lat is None or z.lon is None:
        return []
    por = {d.clave: d for d in mineria.datos(Lugar(z.comuna, z.lat, z.lon, comuna=z.comuna))}
    d = por.get("pasivos_mineros.cercanos")
    return [herramientas._de(d, "riesgos", INDICADOR)] if d else []
