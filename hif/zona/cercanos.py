"""Archivos nacionales precargados (data/nacional/, scripts/precargar_nacional.py): colegios, salud, Carabineros,
emisiones del RETC y datos por comuna (Censo 2024, CEAD, ICVU, norma lumínica).

Se leen una vez por proceso. Un archivo que falta no es un error: la búsqueda dice «sin dato» y sigue.
"""

from __future__ import annotations

import csv
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from hif.zona import territorio
from hif.zona.recolectar import distancia_m

CARPETA = Path(__file__).resolve().parents[2] / "data" / "nacional"

# Nombres que OpenStreetMap y el INE escriben distinto (clave de OSM ▶ clave del INE).
ALIAS = {"aysen": "aisen", "coihaique": "coyhaique", "llaillay": "llay-llay", "marchigue": "marchihue",
         "paiguano": "paihuano", "til-til": "tiltil", "trehuaco": "treguaco", "rapa-nui": "isla-de-pascua",
         "alto-bio-bio": "alto-biobio", "cabo-de-hornos-(ex-navarino)": "cabo-de-hornos", "la-calera": "calera",
         "san-pedro-atacama": "san-pedro-de-atacama"}


def clave(comuna: str) -> str:
    k = territorio.clave(comuna or "")
    return ALIAS.get(k, k)


@lru_cache(maxsize=16)
def tabla(nombre: str) -> tuple[dict[str, str], ...]:
    ruta = CARPETA / f"{nombre}.csv"
    if not ruta.is_file():
        return ()
    with ruta.open(encoding="utf-8") as f:
        return tuple(csv.DictReader(f))


@lru_cache(maxsize=1)
def _fuentes() -> dict[str, dict[str, Any]]:
    ruta = CARPETA / "fuentes.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else {}


def fuente(nombre: str) -> dict[str, str]:
    """{fuente, url, responsable, fecha, nota} del archivo, para citarlo como cualquier otro dato."""
    f = _fuentes().get(nombre) or {}
    return {k: str(f.get(k) or "") for k in ("fuente", "url", "responsable", "fecha", "nota")}


@lru_cache(maxsize=16)
def _por_comuna(nombre: str) -> dict[str, dict[str, str]]:
    return {clave(f.get("comuna", "")): f for f in tabla(nombre)}


def de_comuna(nombre: str, comuna: str) -> dict[str, str] | None:
    return _por_comuna(nombre).get(clave(comuna))


def en_comuna(nombre: str, comuna: str) -> list[dict[str, str]]:
    k = clave(comuna)
    return [f for f in tabla(nombre) if clave(f.get("comuna", "")) == k]


def cerca(nombre: str, lat: float, lon: float, radio_m: float = 0, filtro=None) -> list[tuple[float, dict[str, str]]]:
    """Filas con lat/lon ordenadas por distancia; con `radio_m`, solo las de adentro."""
    salida = []
    margen = (radio_m or 0) / 100000 + 0.01  # descarte rápido por grados antes de la distancia exacta
    for f in tabla(nombre):
        try:
            flat, flon = float(f["lat"]), float(f["lon"])
        except (KeyError, ValueError):
            continue
        if radio_m and (abs(flat - lat) > margen or abs(flon - lon) > margen * 2):
            continue
        if filtro and not filtro(f):
            continue
        d = distancia_m(lat, lon, flat, flon)
        if not radio_m or d <= radio_m:
            salida.append((d, f))
    salida.sort(key=lambda x: x[0])
    return salida


def numero(texto: Any) -> float:
    try:
        return float(str(texto or "0").replace(",", "."))
    except ValueError:
        return 0.0
