"""Proyectos de «Lo que viene»: la interfaz `buscar_proyectos`. PENDIENTE del issue #33.

Hoy esto es solo el contrato. Lo que devuelve la función sale de `proyectos_demo.json`, que son
**ejemplos ilustrativos** (uno o dos por lente: Estación Central, Mejillones y Calbuco) y van marcados
con `ejemplo: true`. El #33 la reemplaza por los proyectos precargados de SEIA + SMA
(`data/lentes/<slug>/proyectos.geojson`) sin cambiar la firma, y la capa Calle sigue funcionando igual.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Literal, TypedDict

Lente = Literal["ciudad", "industria", "mar"]
LENTES: tuple[Lente, ...] = ("ciudad", "industria", "mar")

PROYECTOS_DEMO = Path(__file__).with_name("proyectos_demo.json")


class Proyecto(TypedDict, total=False):
    id: str          # obligatorio. Con datos reales: el IdSea del SEIA, o el código BIP de una obra pública
    nombre: str      # obligatorio
    lente: Lente     # obligatorio
    lat: float       # obligatorio
    lon: float       # obligatorio
    comuna: str
    tipo: str        # p. ej. «edificio», «obra pública», «portuario», «centro de cultivo»
    estado: str      # p. ej. «aprobado», «en trámite», «en construcción»
    ejemplo: bool    # True si es un ejemplo ilustrativo, no un dato oficial


def distancia_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia en metros (haversine)."""
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _todos() -> list[Proyecto]:
    datos = json.loads(PROYECTOS_DEMO.read_text(encoding="utf-8"))["proyectos"]
    return [{**p, "id": str(p["id"]), "ejemplo": True} for p in datos]


def buscar_proyectos(lat: float | None = None, lon: float | None = None, radio_m: float | None = None,
                     lente: Lente | None = None) -> list[Proyecto]:
    """Proyectos cerca de un punto, del más cercano al más lejano.

    Sin `lat`/`lon` devuelve todos (filtrados por `lente` si viene). Con `radio_m`, solo los que quedan dentro.
    PENDIENTE #33: hoy lee los ejemplos de `proyectos_demo.json`.
    """
    ps = [p for p in _todos() if lente is None or p["lente"] == lente]
    if lat is None or lon is None:
        return ps
    con_d = sorted(((distancia_m(lat, lon, p["lat"], p["lon"]), p) for p in ps), key=lambda x: x[0])
    return [p for d, p in con_d if radio_m is None or d <= radio_m]
