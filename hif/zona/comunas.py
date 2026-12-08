"""Comunas comparadas (#128): el índice comparativo de las 346 comunas (hif/zona/indice.py, #119) sobre sus límites
oficiales, para pintarlas en el globo y ver cuáles están mejor y peor en cada indicador.

Lee solo lo precargado en data/comunas/ (scripts/precargar_comunas.py): la demo no sale a la red. Cada comuna trae el
valor y el percentil nacional (0 a 100, más es mejor) de cada indicador, el puntaje de cada dimensión y el lugar en el
país. Lo que no tiene dato va como None: el globo la pinta sin relleno y dice «sin dato».
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from hif.zona import cercanos, precios
from hif.zona.indice import DIMENSIONES, INDICADORES, _percentiles

CARPETA = Path(__file__).resolve().parents[2] / "data" / "comunas"

# Cómo se dice cada indicador en el globo: unidad corta del valor y, si aplica, la advertencia que lo acompaña.
UNIDADES = {"alcantarillado": "%", "agua_red": "%", "internet_fija": "%", "lena": "%",
            "delitos": "por 100 mil hab.", "violentos": "por 100 mil hab.", "mp25": "t/año por 10 mil hab.",
            "areas_verdes": "m²/hab.", "salud_aps": "por 10 mil hab.", "colegios": "por cada 100 de 5 a 17 años"}
FUENTE_DE = {"alcantarillado": "censo2024_comunas", "agua_red": "censo2024_comunas", "internet_fija": "censo2024_comunas",
             "lena": "censo2024_comunas", "delitos": "delitos_comunas", "violentos": "delitos_comunas",
             "mp25": "emisiones_retc", "areas_verdes": "areas_verdes_comunas", "salud_aps": "salud",
             "colegios": "escuelas"}
ADVERTENCIA_COLEGIOS = ("Cupos ocupados en los colegios de la comuna, no edificios. Puede pasar de 100: incluye párvulos y "
                        "adultos de esos colegios y alumnos que viven en otra comuna. La población de 5 a 17 años se "
                        "estima con los grupos de 5 años del Censo 2024.")
ADVERTENCIA_DELITOS = ("Casos policiales: denuncias y detenciones en flagrancia. Lo que no se denuncia no aparece, así "
                       "que una tasa más baja no prueba que haya menos delitos.")


@lru_cache(maxsize=1)
def _indice() -> dict[str, Any]:
    ruta = CARPETA / "indice.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else {}


@lru_cache(maxsize=32)
def _limites(cut_reg: str) -> tuple[dict[str, Any], ...]:
    ruta = CARPETA / "limites" / f"{cut_reg}.geojson"
    return tuple(json.loads(ruta.read_text(encoding="utf-8"))["features"]) if ruta.is_file() else ()


@lru_cache(maxsize=1)
def _contornos() -> dict[str, list[list[list[float]]]]:
    """El contorno exterior de cada región: {cut_reg: [anillo, …]} (scripts/precargar_contornos.py). Vacío si falta."""
    ruta = CARPETA / "contornos.json"
    return json.loads(ruta.read_text(encoding="utf-8")).get("regiones", {}) if ruta.is_file() else {}


@lru_cache(maxsize=1)
def _rangos() -> dict[str, dict[str, float]]:
    """Percentil nacional (0 a 100, más es mejor) del puntaje total y de cada dimensión. El puntaje es un promedio de
    percentiles y se amontona cerca de 50: para pintarlo se usa su posición entre las 346 comunas."""
    datos = _indice().get("comunas") or {}
    salida: dict[str, dict[str, float]] = {cut: {} for cut in datos}
    for clave in [*DIMENSIONES, "puntaje"]:
        serie = {cut: d["puntaje"] if clave == "puntaje" else (d.get("dimensiones") or {}).get(clave)
                 for cut, d in datos.items()}
        for cut, p in _percentiles({c: v for c, v in serie.items() if v is not None}, 1).items():
            salida[cut][clave] = p
    return salida


def disponible() -> bool:
    return bool(_indice().get("comunas"))


def regiones() -> list[dict[str, str]]:
    """Las regiones con límites precargados: [{cut_reg, region}], de norte a sur por código."""
    vistas: dict[str, str] = {}
    for c in (_indice().get("comunas") or {}).values():
        if c.get("cut_reg"):
            vistas.setdefault(c["cut_reg"], c["region"])
    return [{"cut_reg": k, "region": v} for k, v in sorted(vistas.items())]


def region_de(comuna: str) -> str:
    """Código de la región de una comuna («Mejillones» ▶ «02»); "" si no la conoce."""
    k = cercanos.clave(comuna)
    return next((c["cut_reg"] for c in (_indice().get("comunas") or {}).values()
                 if c.get("cut_reg") and cercanos.clave(c["comuna"]) == k), "")


def _fuente(ind: str) -> dict[str, str]:
    f = (_indice().get("fuentes") or {}).get(FUENTE_DE[ind]) or {}
    return {"fuente": f.get("fuente", ""), "url": f.get("url", ""), "fecha": f.get("fecha", "")}


def indicadores() -> list[dict[str, Any]]:
    """Lo que se puede pintar: el puntaje total, cada dimensión y cada indicador, con su fuente y fecha.

    Un indicador cuya base no se precargó (sin fuente) queda fuera: no hay nada que pintar."""
    salida: list[dict[str, Any]] = [{"id": "puntaje", "tipo": "total", "nombre": "Índice comparativo (todas las dimensiones)",
                                     "unidad": "puntaje de 0 a 100", "fuente": "Índice comparativo de comunas (#119)",
                                     "url": "", "fecha": _indice().get("generado", "")}]
    for dim, nombre in DIMENSIONES.items():
        salida.append({"id": f"dim:{dim}", "tipo": "dimension", "nombre": nombre, "unidad": "puntaje de 0 a 100",
                       "fuente": "Índice comparativo de comunas (#119)", "url": "",
                       "fecha": _indice().get("generado", ""),
                       "advertencia": ADVERTENCIA_DELITOS if dim == "seguridad" else ""})
    for ind, nombre, dim, sentido, _ in INDICADORES:
        f = _fuente(ind)
        if not f["fuente"]:
            continue
        salida.append({"id": ind, "tipo": "indicador", "nombre": nombre, "dimension": dim, "sentido": sentido,
                       "unidad": UNIDADES[ind], **f,
                       "advertencia": ADVERTENCIA_DELITOS if ind in ("delitos", "violentos")
                       else ADVERTENCIA_COLEGIOS if ind == "colegios" else ""})
    return salida + precios.indicadores()   # «Precio de la vivienda»: eje aparte, no entra al puntaje


def mapa(region: str = "", comuna: str = "") -> dict[str, Any]:
    """FeatureCollection de las comunas de una región (`region`="02"), de la región de `comuna`, o de todo Chile
    (`region`="todas"). Cada feature trae valores, percentiles, dimensiones, puntaje y lugar en el país. `contornos`
    trae el borde exterior de la región, como anillos [[lon, lat], …]; vacío cuando es todo Chile."""
    if not disponible():
        return {"disponible": False, "motivo": "Falta data/comunas/ (scripts/precargar_comunas.py).",
                "geojson": {"type": "FeatureCollection", "features": []}}
    datos = _indice()["comunas"]
    codigos = [r["cut_reg"] for r in regiones()]
    if region == "todas":
        elegidas = codigos
    else:
        region = region or region_de(comuna)
        elegidas = [region] if region in codigos else []
    features = []
    for cut_reg in elegidas:
        for f in _limites(cut_reg):
            cut = f["properties"]["cut"]
            d = datos.get(cut)
            if not d:
                continue
            pv, pp = precios.valores().get(cut, {}), precios.percentiles().get(cut, {})
            features.append({"type": "Feature", "geometry": f["geometry"], "properties": {
                "cut": cut, "comuna": d["comuna"], "cut_reg": cut_reg, "region": d["region"],
                "poblacion": d.get("poblacion"), "valores": {**d["valores"], **pv},
                "percentiles": {**d["percentiles"], **pp},
                "dimensiones": d["dimensiones"], "puntaje": d["puntaje"], "lugar": d.get("lugar"), "de": d.get("de"),
                "rangos": _rangos().get(cut, {}),
                "areas_verdes_dudoso": d.get("areas_verdes_dudoso", False)}})
    nombre = next((r["region"] for r in regiones() if r["cut_reg"] == (elegidas[0] if len(elegidas) == 1 else "")),
                  "Todo Chile" if region == "todas" else "")
    return {"disponible": bool(features), "region": "todas" if region == "todas" else (elegidas[0] if elegidas else ""),
            "region_nombre": nombre, "regiones": regiones(), "indicadores": indicadores(),
            "generado": _indice().get("generado", ""), "nota": _indice().get("nota", ""),
            "limites": _indice().get("limites", {}),
            # la línea de afuera de la región que se está viendo, para que el globo marque dónde termina. En todo Chile
            # no va: dieciséis contornos gruesos, con los cientos de islas del sur, tapan el mapa en vez de ordenarlo
            "contornos": _contornos().get(elegidas[0], []) if len(elegidas) == 1 else [],
            "geojson": {"type": "FeatureCollection", "features": features}}
