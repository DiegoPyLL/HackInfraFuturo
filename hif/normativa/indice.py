"""Normas precargadas: texto oficial leído una vez desde bcn.cl, cortado por artículo y guardado en hif/normas/.

Sirve para lo que Croma no tiene (los códigos, las leyes antiguas) y para que la demo no dependa de la red.
Cada norma es un JSON con su `fuente_url`, la fecha de lectura (`leido`) y los artículos con texto limpio
(ver hif/normativa/texto_bcn.py). No tiene fecha de versión: quien lo cite debe advertirlo (campo `advertencia`).

    from hif.normativa import indice
    norma = indice.cargar("Código del Trabajo")     # o "207436", o "codigo del trabajo"
    indice.articulo(norma, "22")                    # o "Artículo 22", "art. 22", "152 quáter G"
    indice.buscar(norma, "horas extraordinarias")   # artículos con todas las palabras
"""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

CARPETA = Path(__file__).resolve().parents[1] / "normas"


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", str(texto).lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s-]", " ", texto)).strip()


@lru_cache(maxsize=None)
def _todas() -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(CARPETA.glob("*.json"))}


def disponibles() -> list[dict]:
    """Resumen de cada norma precargada (sin los artículos)."""
    return [{k: v for k, v in n.items() if k != "articulos"} | {"articulos": len(n["articulos"])}
            for n in _todas().values()]


def cargar(ley: str) -> dict | None:
    """La norma por su idNorma o por cualquiera de sus nombres comunes. None si no está precargada."""
    clave = normalizar(ley)
    for norm_id, norma in _todas().items():
        nombres = {normalizar(n) for n in norma.get("nombres_comunes", [])} | {norm_id, normalizar(norma["nombre"])}
        if clave in nombres:
            return norma
    return None


def _clave_articulo(texto: str) -> str:
    """"Artículo 152 quáter G" -> "152 quater g"; "art. 22" -> "22"; "Artículo 1 transitorio" -> "1 transitorio"."""
    texto = normalizar(texto)
    texto = re.sub(r"^(?:articulo|art)\s+", "", texto)
    return re.sub(r"\s*-\s*", "-", texto)


def articulo(norma: dict, etiqueta: str) -> dict | None:
    """El artículo por su número o etiqueta. Sin "transitorio", busca primero en el articulado permanente."""
    clave = _clave_articulo(etiqueta)
    for a in norma["articulos"]:
        if _clave_articulo(a["articulo"]) == clave:
            return a
    return None


def buscar(norma: dict, consulta: str, limite: int = 10) -> list[dict]:
    """Artículos que contienen todas las palabras de la consulta (sin tildes ni mayúsculas), en orden del texto."""
    palabras = [p for p in normalizar(consulta).split() if len(p) > 2]
    if not palabras:
        return []
    salida = []
    for a in norma["articulos"]:
        texto = normalizar(a["texto"])
        if all(p in texto for p in palabras):
            salida.append(a)
            if len(salida) >= limite:
                break
    return salida
