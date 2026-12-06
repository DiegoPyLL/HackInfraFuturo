"""Cómo se calcula el índice comparativo de comunas (página /indice): cada paso con datos reales, la validación de
cada indicador contra el ICVU 2025 y lo necesario para que la persona cambie los pesos en su navegador.

Lee solo lo precargado y versionado en data/comunas/ (indice.json, icvu.json y precios.json): la página funciona sin
red y sin data/nacional/.

Sobre la validación: un indicador que se parece poco al ICVU no es por eso menos importante. El ICVU mide también
empleo, negocios e ingresos; por eso el precio del m², que no es calidad de vida, se le parece más (Spearman 0,70)
que la seguridad o la salud. La página lo dice junto a cada número.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from hif.zona import cercanos, precios
from hif.zona.comunas import ADVERTENCIA_COLEGIOS, ADVERTENCIA_DELITOS, FUENTE_DE, UNIDADES
from hif.zona.indice import DIMENSIONES, INDICADORES, NIVELES_ICVU, spearman

CARPETA = Path(__file__).resolve().parents[2] / "data" / "comunas"


@lru_cache(maxsize=4)
def _leer(nombre: str) -> dict[str, Any]:
    ruta = CARPETA / nombre
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else {}


def _rho(pares: list[tuple[float, float]]) -> dict[str, Any]:
    """Spearman entre el nivel del ICVU (1 a 4) y un valor; None si hay muy pocas comunas para decir algo."""
    if len(pares) < 10:
        return {"rho": None, "n": len(pares)}
    return {"rho": spearman([a for a, _ in pares], [b for _, b in pares]), "n": len(pares)}


def _validacion(comunas: dict[str, Any], icvu: dict[str, Any]) -> dict[str, Any]:
    nivel = {cut: NIVELES_ICVU[c["nivel_2025"]] for cut, c in icvu.items() if c.get("nivel_2025") in NIVELES_ICVU}

    def pares(valor) -> list[tuple[float, float]]:
        return [(nivel[cut], v) for cut, c in comunas.items() if cut in nivel and (v := valor(cut, c)) is not None]

    por_nivel = {}
    for nombre, n in NIVELES_ICVU.items():
        ps = [c["puntaje"] for cut, c in comunas.items() if nivel.get(cut) == n and c.get("puntaje") is not None]
        por_nivel[nombre] = {"comunas": len(ps), "puntaje_promedio": round(sum(ps) / len(ps), 1) if ps else None}
    pv = precios.valores()
    return {
        "indicadores": {ind: _rho(pares(lambda cut, c, ind=ind: (c.get("percentiles") or {}).get(ind)))
                        for ind, *_ in INDICADORES},
        "dimensiones": {dim: _rho(pares(lambda cut, c, dim=dim: (c.get("dimensiones") or {}).get(dim)))
                        for dim in DIMENSIONES},
        "puntaje": {**_rho(pares(lambda cut, c: c.get("puntaje"))), "por_nivel": por_nivel},
        "precio_venta": _rho(pares(lambda cut, c: (pv.get(cut) or {}).get("venta_m2"))),
    }


def _ejemplo(comunas: dict[str, Any], nombre: str) -> dict[str, Any] | None:
    k = cercanos.clave(nombre)
    cut = next((c for c, d in comunas.items() if cercanos.clave(d["comuna"]) == k), None)
    if cut is None:
        return None
    d = comunas[cut]
    return {"cut": cut, "comuna": d["comuna"], "region": d.get("region", ""), "poblacion": d.get("poblacion"),
            "valores": d.get("valores") or {}, "percentiles": d.get("percentiles") or {},
            "dimensiones": d.get("dimensiones") or {}, "puntaje": d.get("puntaje"), "lugar": d.get("lugar"),
            "de": d.get("de"), "precio": precios.texto_comuna(d["comuna"])}


def metodo(comuna: str = "") -> dict[str, Any]:
    """Todo lo que la página /indice muestra. `comuna` elige el ejemplo (por omisión, Estación Central)."""
    indice, icvu = _leer("indice.json"), _leer("icvu.json")
    comunas: dict[str, Any] = indice.get("comunas") or {}
    if not comunas:
        return {"disponible": False, "motivo": "Falta data/comunas/indice.json (scripts/precargar_comunas.py)."}
    niveles: dict[str, Any] = icvu.get("comunas") or {}
    val = _validacion(comunas, niveles) if niveles else None
    fuentes = indice.get("fuentes") or {}
    indicadores = []
    for ind, nombre, dim, sentido, equivalente in INDICADORES:
        f = fuentes.get(FUENTE_DE[ind]) or {}
        con_dato = sum(1 for c in comunas.values() if (c.get("percentiles") or {}).get(ind) is not None)
        indicadores.append({
            "id": ind, "nombre": nombre, "dimension": dim, "sentido": sentido, "unidad": UNIDADES[ind],
            "icvu_equivalente": equivalente, "fuente": f.get("fuente", ""), "url": f.get("url", ""),
            "fecha": f.get("fecha", ""), "responsable": f.get("responsable", ""), "con_dato": con_dato,
            "advertencia": ADVERTENCIA_DELITOS if ind in ("delitos", "violentos")
            else ADVERTENCIA_COLEGIOS if ind == "colegios" else "",
            "validacion": (val or {}).get("indicadores", {}).get(ind)})
    dimensiones = [{"id": dim, "nombre": nombre, "indicadores": [i for i, _, d, *_ in INDICADORES if d == dim],
                    "validacion": (val or {}).get("dimensiones", {}).get(dim)} for dim, nombre in DIMENSIONES.items()]
    ejemplo = _ejemplo(comunas, comuna) or _ejemplo(comunas, "Estación Central")
    return {
        "disponible": True, "generado": indice.get("generado", ""), "total": len(comunas),
        "indicadores": indicadores, "dimensiones": dimensiones,
        "validacion": None if val is None else {"puntaje": val["puntaje"], "precio_venta": val["precio_venta"],
                                                "fuente": icvu.get("fuente") or {}},
        "comunas": [{"cut": cut, "comuna": c["comuna"], "region": c.get("region", ""), "cut_reg": c.get("cut_reg", ""),
                     "dimensiones": c.get("dimensiones") or {}, "puntaje": c.get("puntaje"),
                     "icvu": (niveles.get(cut) or {}).get("nivel_2025")}
                    for cut, c in sorted(comunas.items())],
        "ejemplo": ejemplo,
    }
