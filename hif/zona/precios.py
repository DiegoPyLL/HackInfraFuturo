"""Precio de la vivienda por comuna y calidad de vida frente a ese precio, para leer el índice comparativo
(hif/zona/indice.py) junto a lo que cuesta vivir en cada comuna.

El precio no entra al puntaje del índice: «más caro» no es «mejor» y, si entrara, el índice terminaría midiendo
ingresos. Va como un eje aparte, con tres usos:

1. Precio de mercado (Índice de precios Aguila, CC BY 4.0): mediana del m² en avisos de venta y de arriendo de casas
   y departamentos. Solo en las comunas con 30 avisos o más (unas 107).
2. Contexto oficial para las 346 comunas (SII, Estadísticas de Bienes Raíces): % de predios no agrícolas exentos de
   contribuciones y avalúo fiscal promedio. El % de exentos es el que mejor sigue al precio de mercado: correlación de
   rangos de Spearman de −0,83 con la mediana de Aguila en las 107 comunas que tienen las dos (el avalúo promedio,
   0,60, lo distorsionan las industrias: Mejillones queda sobre Vitacura).
3. Calidad frente a precio: entre las comunas con precio de mercado, el percentil del puntaje del índice menos el
   percentil del precio de venta. +30 quiere decir que la comuna está 30 puntos de percentil más arriba en calidad de
   vida que en precio: rinde más de lo que cuesta.

Lee solo data/comunas/precios.json (scripts/precargar_precios.py): la demo no sale a la red.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from hif.zona import cercanos
from hif.zona.indice import _percentiles

RUTA = Path(__file__).resolve().parents[2] / "data" / "comunas" / "precios.json"
INDICE = RUTA.parent / "indice.json"

# (id, nombre, unidad, fuente, sentido del percentil: +1 = más alto, más caro / más calidad por precio, escala)
INDICADORES = (
    ("calidad_precio", "Calidad de vida frente a su precio (puntos de percentil)", "puntos", "aguila", 1, "divergente"),
    ("venta_m2", "Precio de venta por m² (UF, avisos de casas y departamentos)", "UF/m²", "aguila", 1, "secuencial"),
    ("arriendo_m2", "Arriendo por m² al mes (avisos de casas y departamentos)", "$/m² al mes", "aguila", 1,
     "secuencial"),
    ("exentos", "Predios exentos de contribuciones (% de los no agrícolas)", "%", "sii_bienes_raices", -1,
     "secuencial"),
    ("avaluo", "Avalúo fiscal promedio por predio no agrícola (millones de $)", "millones de $", "sii_bienes_raices", 1,
     "secuencial"),
)
ADVERTENCIAS = {
    "calidad_precio": ("Compara la posición de la comuna en el índice con su posición en precio, solo entre las comunas "
                       "con avisos suficientes. El índice no mide empleo ni ingresos. En balnearios y destinos turísticos el precio lo "
                       "fija la segunda vivienda, no lo que paga quien vive ahí todo el año."),
    "venta_m2": "Precio pedido en avisos, no el de compraventas cerradas. Promedio de casas y departamentos, ponderado "
                "por la cantidad de avisos.",
    "arriendo_m2": "Arriendo pedido en avisos. Promedio de casas y departamentos, ponderado por la cantidad de avisos.",
    "exentos": ("Un predio exento tiene un avalúo bajo el mínimo del impuesto territorial: más exentos, viviendas de "
                "menor valor. Por eso se pinta al revés: más exentos, color más claro (más barata)."),
    "avaluo": ("Incluye comercio e industria: en comunas mineras o portuarias sube por la industria, no por la vivienda. "
               "El avalúo fiscal es menor que el precio de mercado."),
}


@lru_cache(maxsize=1)
def _datos() -> dict[str, Any]:
    return json.loads(RUTA.read_text(encoding="utf-8")) if RUTA.is_file() else {}


@lru_cache(maxsize=1)
def _puntajes() -> dict[str, float]:
    if not INDICE.is_file():
        return {}
    comunas = json.loads(INDICE.read_text(encoding="utf-8")).get("comunas") or {}
    return {cut: c["puntaje"] for cut, c in comunas.items() if c.get("puntaje") is not None}


def disponible() -> bool:
    return bool(_datos().get("comunas"))


def _ponderado(por_tipo: dict[str, dict[str, Any]] | None) -> float | None:
    """Mediana por m² de casas y departamentos, ponderada por la cantidad de avisos de cada tipo."""
    tipos = [t for t in (por_tipo or {}).values() if t.get("mediana_m2") and t.get("avisos")]
    if not tipos:
        return None
    return sum(t["mediana_m2"] * t["avisos"] for t in tipos) / sum(t["avisos"] for t in tipos)


@lru_cache(maxsize=1)
def valores() -> dict[str, dict[str, float | None]]:
    """Valor de cada indicador por código CUT (None = sin dato)."""
    salida: dict[str, dict[str, float | None]] = {}
    for cut, c in (_datos().get("comunas") or {}).items():
        s, a = c.get("sii") or {}, c.get("aguila") or {}
        salida[cut] = {
            "venta_m2": _ponderado(a.get("venta")),
            "arriendo_m2": _ponderado(a.get("arriendo")),
            "exentos": s.get("pct_exentos"),
            "avaluo": s["avaluo_promedio_miles"] / 1000 if s.get("avaluo_promedio_miles") else None,
        }
    # Calidad frente a precio: percentil del puntaje menos percentil del precio, entre las comunas que tienen los dos.
    puntajes = _puntajes()
    ambos = [cut for cut, v in salida.items() if v["venta_m2"] is not None and cut in puntajes]
    if len(ambos) >= 10:
        p_calidad = _percentiles({c: puntajes[c] for c in ambos}, 1)
        p_precio = _percentiles({c: salida[c]["venta_m2"] for c in ambos}, 1)
        for c in ambos:
            salida[c]["calidad_precio"] = round(p_calidad[c] - p_precio[c], 1)
    for v in salida.values():
        v.setdefault("calidad_precio", None)
    return salida


@lru_cache(maxsize=1)
def percentiles() -> dict[str, dict[str, float | None]]:
    """Percentil nacional (0 a 100) de cada indicador entre las comunas con dato. En los de precio, más alto es más
    caro; en calidad frente a precio, más alto es mejor."""
    v = valores()
    pct = {ind: _percentiles({c: x[ind] for c, x in v.items() if x[ind] is not None}, sentido)
           for ind, _, _, _, sentido, _ in INDICADORES}
    return {cut: {ind: pct[ind].get(cut) for ind, *_ in INDICADORES} for cut in v}


def fuente(clave: str) -> dict[str, str]:
    f = (_datos().get("fuentes") or {}).get(clave) or {}
    return {k: str(f.get(k) or "") for k in ("fuente", "url", "responsable", "fecha", "nota")}


def indicadores() -> list[dict[str, Any]]:
    """Lo que el globo puede pintar en el grupo «Precio de la vivienda», con fuente, fecha, escala y advertencia."""
    if not disponible():
        return []
    salida = []
    for ind, nombre, unidad, clave, sentido, escala in INDICADORES:
        f = fuente(clave)
        if ind == "calidad_precio":
            f = {**f, "fuente": "Índice comparativo de comunas (#119) frente al " + f["fuente"]}
        salida.append({"id": ind, "tipo": "indicador", "grupo": "precio", "nombre": nombre, "unidad": unidad,
                       "sentido": sentido, "escala": escala, "fuente": f["fuente"], "url": f["url"],
                       "fecha": f["fecha"], "advertencia": ADVERTENCIAS[ind]})
    return salida


def de_comuna(nombre: str) -> dict[str, Any] | None:
    k = cercanos.clave(nombre)
    cut = next((c for c, d in (_datos().get("comunas") or {}).items() if cercanos.clave(d["comuna"]) == k), None)
    if cut is None:
        return None
    return {"cut": cut, "comuna": _datos()["comunas"][cut]["comuna"], "valores": valores()[cut],
            "percentiles": percentiles()[cut]}


def _n(x: float, d: int = 1) -> str:
    return f"{x:,.{d}f}".replace(",", "§").replace(".", ",").replace("§", ".")


def texto_comuna(nombre: str) -> str | None:
    """La frase citable del precio de una comuna (None si no hay nada)."""
    r = de_comuna(nombre)
    if not r:
        return None
    v, p = r["valores"], r["percentiles"]
    partes = []
    if v["venta_m2"] is not None:
        partes.append(f"En avisos, el m² se pide a {_n(v['venta_m2'])} UF en venta"
                      + (f" y a ${_n(v['arriendo_m2'], 0)} al mes en arriendo" if v["arriendo_m2"] is not None else "")
                      + f" (más cara que el {p['venta_m2']:.0f} % de las comunas con avisos suficientes).")
    if v["exentos"] is not None:
        partes.append(f"Según el SII, el {v['exentos']:.0f} % de sus predios no agrícolas está exento de contribuciones.")
    if v["calidad_precio"] is not None:
        d = v["calidad_precio"]
        if abs(d) < 10:
            partes.append("En el índice comparativo queda en una posición parecida a la de su precio: calidad y precio "
                          "van parejos.")
        else:
            partes.append(f"En el índice comparativo queda {_n(abs(d), 0)} puntos de percentil "
                          f"{'más arriba' if d > 0 else 'más abajo'} que en precio: rinde "
                          f"{'más' if d > 0 else 'menos'} de lo que cuesta.")
    return " ".join(partes) or None
