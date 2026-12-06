"""Proyectos de «Lo que viene» para la capa Calle: `buscar_proyectos`, conectada al motor del #33.

Lee los proyectos del motor de zonas (`hif.zona.herramientas.buscar_proyectos`), que a su vez lee las precargas
de `data/lentes/<lugar>/` (SEIA, SMA y SUBPESCA). Se quedan solo los que tienen **ubicación precisa** (certeza ✔):
un proyecto ubicado en el centro de la comuna (≈) no sirve para decir «el reporte está junto a este proyecto».
Tampoco se piden los permisos del INE en vivo: la capa Calle no hace consultas a la red para esto.

Una lente sin precarga todavía (como Ciudad antes de `data/lentes/estacion-central/`) usa los ejemplos ilustrativos
de `proyectos_demo.json`, marcados con `ejemplo: true`. Cuando llegue su precarga, se usan los datos reales sin
cambiar nada aquí.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Literal, TypedDict

Lente = Literal["ciudad", "industria", "mar"]
LENTES: tuple[Lente, ...] = ("ciudad", "industria", "mar")

PROYECTOS_DEMO = Path(__file__).with_name("proyectos_demo.json")


class Proyecto(TypedDict, total=False):
    id: str          # obligatorio. Del motor: «seia:<IdSea>», «sma:<id>», «subpesca:<N_PERT>»
    nombre: str      # obligatorio
    lente: Lente     # obligatorio
    lat: float       # obligatorio
    lon: float       # obligatorio
    comuna: str
    tipo: str        # proyecto_seia, unidad_sma, concesion, solicitud…
    estado: str      # Aprobado, En trámite, En construcción, Sancionado, Fiscalizado
    fuente: str
    url: str
    ejemplo: bool    # True si es un ejemplo ilustrativo, no un dato oficial


def distancia_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia en metros (haversine)."""
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _demo(lentes_sin_datos: set[str]) -> list[Proyecto]:
    datos = json.loads(PROYECTOS_DEMO.read_text(encoding="utf-8"))["proyectos"]
    return [{**p, "id": str(p["id"]), "ejemplo": True} for p in datos if p["lente"] in lentes_sin_datos]


def _del_motor(precarga: dict[str, Any], lat: float, lon: float, radio_m: float | None) -> list[Proyecto]:
    from hif.zona import herramientas

    r = herramientas.buscar_proyectos(precarga["lente"], lat, lon, int(radio_m or 0), comuna=precarga["comuna"],
                                      permisos=[], max_lista=1_000_000)  # permisos=[]: sin consulta en vivo al INE
    salida: list[Proyecto] = []
    for p in r["proyectos"]:
        if p.get("certeza") != "✔" or p.get("lat") is None or p.get("lon") is None or not p.get("nombre"):
            continue
        salida.append({
            "id": str(p["id"]), "nombre": str(p["nombre"]), "lente": precarga["lente"],
            "lat": float(p["lat"]), "lon": float(p["lon"]), "comuna": precarga["comuna"], "tipo": p.get("tipo") or "",
            "estado": herramientas.ESTADOS.get(p.get("estado"), p.get("estado") or ""),
            "fuente": p.get("fuente") or "", "url": p.get("url") or "", "ejemplo": False,
        })
    return salida


def buscar_proyectos(lat: float | None = None, lon: float | None = None, radio_m: float | None = None,
                     lente: Lente | None = None, limite: int | None = None) -> list[Proyecto]:
    """Proyectos cerca de un punto, del más cercano al más lejano.

    Con `lat`/`lon`: los de la precarga más cercana (a menos de 25 km), dentro de `radio_m` si viene.
    Sin `lat`/`lon`: todos los de todas las precargas (filtrados por `lente` si viene).
    """
    from hif.zona import lentes as zona_lentes

    precargas = [p for p in zona_lentes.precargas().values() if p.get("centroide")]
    sin_datos = set(LENTES) - {p["lente"] for p in precargas}
    proyectos: list[Proyecto] = []
    if lat is None or lon is None:
        for pc in precargas:
            if lente is None or pc["lente"] == lente:
                proyectos += _del_motor(pc, *pc["centroide"], None)
    else:
        pc = zona_lentes.precarga_para(lat=lat, lon=lon)
        if pc and (lente is None or pc["lente"] == lente):
            proyectos += _del_motor(pc, lat, lon, radio_m)
    proyectos += [p for p in _demo(sin_datos) if lente is None or p["lente"] == lente]

    if lat is not None and lon is not None:
        con_d = sorted(((distancia_m(lat, lon, p["lat"], p["lon"]), p) for p in proyectos), key=lambda x: x[0])
        proyectos = [p for d, p in con_d if radio_m is None or d <= radio_m]
    return proyectos[:limite] if limite else proyectos


def proyecto_por_id(id_proyecto: str) -> Proyecto | None:
    return next((p for p in buscar_proyectos() if p["id"] == str(id_proyecto)), None)
