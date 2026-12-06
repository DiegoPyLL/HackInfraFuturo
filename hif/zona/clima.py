"""Clima por comuna: pronóstico de 7 días (lluvia, temperatura, viento, nieve, UV) para las 346 comunas de Chile, para
pintarlas en el globo como filtro (botón «Clima»).

Fuente: Open-Meteo (https://open-meteo.com), gratis y sin llave para uso no comercial, datos CC BY 4.0. Combina los
modelos que mejor cubren cada punto (ECMWF, GFS, ICON y otros). Se pide un punto por comuna: su lugar poblado principal,
el mismo centro de su lente (data/lentes/<slug>/resumen.json); si la comuna no tiene lente (Antártica), el centro de
su polígono. Un pronóstico en el centro poblado no dice qué pasa en la cordillera de la misma comuna.

Una sola consulta por tanda de 100 puntos y un caché de 3 horas en memoria y en disco (data/cache/clima/), así la
cuota gratuita (10.000 llamadas al día) alcanza de sobra. Sin red, se sirve el último pronóstico guardado con su fecha;
si no hay ninguno, el globo dice que no hay pronóstico. Nunca se inventa un valor: lo que falta va como None.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from hif.http import USER_AGENT
from hif.zona import cercanos, comunas, lentes

log = logging.getLogger(__name__)

URL = "https://api.open-meteo.com/v1/forecast"
CACHE = Path(__file__).resolve().parents[2] / "data" / "cache" / "clima" / "pronostico.json"
VIGENCIA_S = 3 * 3600
TANDA = 100
DIAS = 7
FUENTE = {"fuente": "Open-Meteo (ECMWF, GFS, ICON y otros modelos)", "url": "https://open-meteo.com/",
          "licencia": "CC BY 4.0"}

# Lo que se pide a Open-Meteo (máximo 10 variables: más cuenta como varias llamadas de la cuota).
VARIABLES_API = ["weather_code", "temperature_2m_max", "temperature_2m_min", "precipitation_sum",
                 "precipitation_probability_max", "snowfall_sum", "wind_gusts_10m_max", "uv_index_max"]

# Lo que el globo puede pintar: id, nombre, unidad, variable de Open-Meteo y cortes de la escala (5 clases).
VARIABLES: list[dict[str, Any]] = [
    {"id": "lluvia_prob", "nombre": "Probabilidad de lluvia", "unidad": "%", "api": "precipitation_probability_max",
     "cortes": [10, 30, 50, 70], "escala": "lluvia"},
    {"id": "lluvia_mm", "nombre": "Lluvia acumulada", "unidad": "mm", "api": "precipitation_sum",
     "cortes": [0.1, 2, 10, 30], "escala": "lluvia"},
    {"id": "temp_max", "nombre": "Temperatura máxima", "unidad": "°C", "api": "temperature_2m_max",
     "cortes": [10, 18, 25, 32], "escala": "temperatura"},
    {"id": "temp_min", "nombre": "Temperatura mínima", "unidad": "°C", "api": "temperature_2m_min",
     "cortes": [0, 5, 10, 15], "escala": "temperatura"},
    {"id": "rafagas", "nombre": "Ráfagas de viento", "unidad": "km/h", "api": "wind_gusts_10m_max",
     "cortes": [30, 50, 70, 90], "escala": "viento"},
    {"id": "nieve", "nombre": "Nieve", "unidad": "cm", "api": "snowfall_sum",
     "cortes": [0.1, 2, 10, 30], "escala": "nieve"},
    {"id": "uv", "nombre": "Índice UV máximo", "unidad": "", "api": "uv_index_max",
     "cortes": [3, 6, 8, 11], "escala": "uv"},
]

# Códigos WMO del estado del cielo, en palabras.
CIELO = {0: "Despejado", 1: "Mayormente despejado", 2: "Parcialmente nublado", 3: "Nublado", 45: "Niebla",
         48: "Niebla con escarcha", 51: "Llovizna débil", 53: "Llovizna", 55: "Llovizna intensa",
         56: "Llovizna helada", 57: "Llovizna helada intensa", 61: "Lluvia débil", 63: "Lluvia", 65: "Lluvia intensa",
         66: "Lluvia helada", 67: "Lluvia helada intensa", 71: "Nieve débil", 73: "Nieve", 75: "Nieve intensa",
         77: "Granizo fino", 80: "Chubascos débiles", 81: "Chubascos", 82: "Chubascos violentos",
         85: "Chubascos de nieve", 86: "Chubascos de nieve intensos", 95: "Tormenta eléctrica",
         96: "Tormenta con granizo", 99: "Tormenta con granizo intenso"}

_candado = threading.Lock()
_memoria: dict[str, Any] | None = None


def _centro_poligono(geometria: dict[str, Any]) -> tuple[float, float] | None:
    """Promedio de los vértices del anillo exterior de la parte más grande: basta para un punto de pronóstico."""
    partes = [geometria["coordinates"]] if geometria["type"] == "Polygon" else geometria["coordinates"]
    if not partes:
        return None
    anillo = max((p[0] for p in partes), key=len)
    return (sum(c[1] for c in anillo) / len(anillo), sum(c[0] for c in anillo) / len(anillo))


def puntos() -> dict[str, dict[str, Any]]:
    """{cut: {comuna, lat, lon, origen}}: el lugar poblado de su lente o, si no tiene, el centro de su polígono."""
    datos = comunas._indice().get("comunas") or {}
    por_clave = {cercanos.clave(p["comuna"]): p["centroide"] for p in lentes.precargas().values() if p.get("centroide")}
    geometrias = {f["properties"]["cut"]: f["geometry"]
                  for r in comunas.regiones() for f in comunas._limites(r["cut_reg"])}
    salida: dict[str, dict[str, Any]] = {}
    for cut, d in datos.items():
        c = por_clave.get(cercanos.clave(d["comuna"]))
        origen = "lugar poblado"
        if not c and cut in geometrias:
            c, origen = _centro_poligono(geometrias[cut]), "centro del polígono"
        if c:
            salida[cut] = {"comuna": d["comuna"], "lat": round(c[0], 4), "lon": round(c[1], 4), "origen": origen}
    return salida


def _pedir(lista: list[tuple[str, dict[str, Any]]], cliente: httpx.Client) -> dict[str, dict[str, Any]]:
    """Una consulta a Open-Meteo con varios puntos; devuelve {cut: {fechas, variable: [valores]}}."""
    r = cliente.get(URL, params={
        "latitude": ",".join(str(p["lat"]) for _, p in lista), "longitude": ",".join(str(p["lon"]) for _, p in lista),
        "daily": ",".join(VARIABLES_API), "timezone": "America/Santiago", "forecast_days": DIAS})
    r.raise_for_status()
    cuerpo = r.json()
    respuestas = cuerpo if isinstance(cuerpo, list) else [cuerpo]
    if len(respuestas) != len(lista):
        raise ValueError(f"Open-Meteo devolvió {len(respuestas)} puntos de {len(lista)}")
    return {cut: dict(resp["daily"]) for (cut, _), resp in zip(lista, respuestas)}


def descargar() -> dict[str, Any]:
    """Pide el pronóstico de todas las comunas a Open-Meteo, en tandas. Lanza httpx.HTTPError o ValueError si falla."""
    pts = puntos()
    lista = list(pts.items())
    diarios: dict[str, dict[str, Any]] = {}
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=httpx.Timeout(30.0, connect=8.0)) as c:
        for i in range(0, len(lista), TANDA):
            diarios.update(_pedir(lista[i:i + TANDA], c))
    fechas = next(iter(diarios.values()))["time"] if diarios else []
    return {"generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fechas": fechas,
            "comunas": {cut: {**pts[cut], **{k: diarios[cut].get(k) for k in VARIABLES_API}} for cut in diarios}}


def _leer_disco() -> dict[str, Any] | None:
    try:
        return json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.is_file() else None
    except (OSError, ValueError):
        return None


def _edad_s(datos: dict[str, Any]) -> float:
    try:
        return time.time() - datetime.fromisoformat(datos["generado"]).timestamp()
    except (KeyError, ValueError, TypeError):
        return float("inf")


def pronostico(forzar: bool = False) -> dict[str, Any]:
    """El pronóstico vigente: de memoria, de disco o recién pedido. Si la red falla, el último guardado (con aviso)."""
    global _memoria
    with _candado:
        datos = _memoria or _leer_disco()
        if datos and not forzar and _edad_s(datos) < VIGENCIA_S:
            _memoria = datos
            return {**datos, "desactualizado": False}
        try:
            nuevo = descargar()
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            log.warning("Open-Meteo no respondió: %s", exc)
            if datos:
                _memoria = datos
                return {**datos, "desactualizado": True,
                        "aviso": "Sin conexión con Open-Meteo: se muestra el último pronóstico guardado."}
            return {"generado": "", "fechas": [], "comunas": {}, "desactualizado": True,
                    "aviso": f"No se pudo obtener el pronóstico ({type(exc).__name__})."}
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(nuevo, ensure_ascii=False), encoding="utf-8")
        _memoria = nuevo
        return {**nuevo, "desactualizado": False}


def mapa() -> dict[str, Any]:
    """Lo que el globo necesita: fechas, variables pintables, fuente y, por comuna (CUT), cada variable día a día."""
    p = pronostico()
    salida: dict[str, Any] = {}
    for cut, c in p["comunas"].items():
        codigos = c.get("weather_code") or []
        salida[cut] = {"comuna": c["comuna"], "lat": c["lat"], "lon": c["lon"], "origen": c["origen"],
                       "cielo": [CIELO.get(int(x), "") if x is not None else None for x in codigos],
                       **{v["id"]: c.get(v["api"]) for v in VARIABLES}}
    return {"disponible": bool(salida), "generado": p["generado"], "fechas": p["fechas"],
            "desactualizado": p.get("desactualizado", False), "aviso": p.get("aviso", ""),
            "variables": [{k: v[k] for k in ("id", "nombre", "unidad", "cortes", "escala")} for v in VARIABLES],
            **FUENTE, "nota": "Pronóstico en el lugar poblado principal de cada comuna; en cordillera puede diferir.",
            "comunas": salida}
