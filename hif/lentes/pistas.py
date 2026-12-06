"""Pistas de los aeródromos (OpenStreetMap), para dibujar la zona donde la DGAC prohíbe volar drones.

La DGAC publica el punto de referencia de cada aeródromo (`hif.lentes.aip`), no sus pistas, y la regla de drones se
mide desde la pista. La DAN 151 (Ed. 3, mayo de 2024, 151.103 g 5) prohíbe «Operar a una distancia menor de dos (2)
kilómetros de la prolongación del eje de la pista, medidos desde el umbral y a una distancia menor de un (1) kilómetro
paralelo al eje de la pista de un aeródromo».

Las pistas salen de OpenStreetMap (aeroway=runway; © colaboradores de OpenStreetMap, licencia ODbL). Cada una se
asigna al aeródromo de la DGAC más cercano, a menos de 3 km; las que no tienen uno cerca se descartan. Los tramos con
la misma designación («17L/35R») se juntan en una sola pista, de un extremo al otro.

    python scripts/precargar_nacional.py aerodromos pistas
"""
from __future__ import annotations

import math
from typing import Any

OVERPASS = "https://overpass-api.de/api/interpreter"
CONSULTA = ('[out:json][timeout:180];area["ISO3166-1"="CL"][admin_level=2]->.cl;'
            'way["aeroway"="runway"](area.cl);out tags geom;')
PAGINA = "https://www.openstreetmap.org/copyright"
MAX_DISTANCIA_M = 3000


def _distancia_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371000.0 * math.asin(math.sqrt(x))


def _extremos(nodos: list[tuple[float, float]]) -> tuple[tuple[float, float], tuple[float, float], float]:
    """Los dos nodos más lejanos entre sí: los umbrales de una pista recta, aunque venga en tramos."""
    mejor = (nodos[0], nodos[-1], _distancia_m(nodos[0], nodos[-1]))
    for i, a in enumerate(nodos):
        for b in nodos[i + 1:]:
            if (d := _distancia_m(a, b)) > mejor[2]:
                mejor = (a, b, d)
    return mejor


def filas_pistas(elementos: list[dict[str, Any]], aerodromos: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Una fila por pista con el OACI de su aeródromo y sus dos extremos. `aerodromos`: filas de aerodromos.csv."""
    puntos = [((float(a["lat"]), float(a["lon"])), a["oaci"]) for a in aerodromos if a.get("tipo") == "aerodromo"]
    grupos: dict[tuple[str, str], dict[str, Any]] = {}
    for w in elementos:
        geometria = w.get("geometry") or []
        if w.get("type") != "way" or len(geometria) < 2 or not puntos:
            continue
        nodos = [(float(p["lat"]), float(p["lon"])) for p in geometria]
        centro = (sum(p[0] for p in nodos) / len(nodos), sum(p[1] for p in nodos) / len(nodos))
        distancia, oaci = min((_distancia_m(centro, p), o) for p, o in puntos)
        if distancia > MAX_DISTANCIA_M:
            continue
        tags = w.get("tags") or {}
        ref = " ".join(str(tags.get("ref") or "").upper().split())
        g = grupos.setdefault((oaci, ref or f"osm:{w.get('id')}"), {"nodos": [], "osm": [], "superficie": ""})
        g["nodos"] += nodos
        g["osm"].append(str(w.get("id")))
        g["superficie"] = g["superficie"] or str(tags.get("surface") or "")
    filas = []
    for (oaci, ref), g in sorted(grupos.items()):
        a, b, largo = _extremos(g["nodos"])
        filas.append({"oaci": oaci, "pista": "" if ref.startswith("osm:") else ref,
                      "lat1": round(a[0], 6), "lon1": round(a[1], 6), "lat2": round(b[0], 6), "lon2": round(b[1], 6),
                      "largo_m": round(largo), "superficie": g["superficie"], "osm": ";".join(g["osm"])})
    return filas
