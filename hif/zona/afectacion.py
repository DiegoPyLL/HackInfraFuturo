"""Afectación (#45): de dónde sale lo que se respira, hacia dónde lo lleva el viento y qué miden las estaciones.

- `fuentes(slug, lat, lon, radio_m)`: proyectos con ubicación exacta (✔) que emiten al aire, agrupados por chimenea
  (varios proyectos SEIA son modificaciones de la misma central). Cada fuente trae un preset de emisión según su
  tipología del DS 40 (`afectacion.csv`) y su intensidad en cada escenario:
  `hoy` (la SMA ya la fiscalizó: existe), `aprobado` (RCA sin fiscalizaciones: puede no estar construida) y
  `en_tramite`. Lo que está en trámite casi nunca tiene coordenadas en el SEIA: se cuenta, no se simula.
- `viento(lat, lon)`: viento a 10 m cada hora, de ayer a mañana (Open-Meteo, modelo). Si no responde, un respaldo
  rotulado «sin dato».
- `estaciones_aire(slug)`: lo que miden las estaciones SINCA (✔ oficial) contra la norma, y lo que dejó de medirse.

La pluma que dibuja el dashboard es un modelo ilustrativo (≈): no hay emisiones por proyecto publicadas.
"""

from __future__ import annotations

import csv
import math
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from hif.http import USER_AGENT
from hif.zona import herramientas, lentes

CSV = Path(__file__).with_name("afectacion.csv")
OPEN_METEO = "https://api.open-meteo.com/v1/forecast"
try:
    ZONA_HORARIA = ZoneInfo("America/Santiago")
except ZoneInfoNotFoundError:
    # Windows no trae la base de zonas horarias y el paquete tzdata no está en las dependencias: sin este respaldo,
    # importar el módulo falla (el dashboard, el modo real del chat y los tests de hif/zona). Chile continental
    # está en UTC−3 en diciembre (horario de verano), que es cuando corre la demo.
    ZONA_HORARIA = timezone(timedelta(hours=-3), "America/Santiago")
ESCENARIOS = ("hoy", "aprobado", "en_tramite")

VIENTO = {"fuente": "Open-Meteo · pronóstico del tiempo (modelos meteorológicos)",
          "url": "https://open-meteo.com/en/docs", "responsable": "Open-Meteo"}
SINCA = {"fuente": "SINCA · Sistema de Información Nacional de Calidad del Aire", "url": "https://sinca.mma.gob.cl",
         "responsable": "Ministerio del Medio Ambiente (MMA)"}
# Si Open-Meteo no responde: una brisa del suroeste (la típica de la costa del norte), solo para ilustrar.
VIENTO_RESPALDO = {"vel_ms": 4.0, "dir_grados": 225}

NOTA = ("La pluma es un modelo ilustrativo (≈): ningún servicio público informa cuánto emite cada proyecto. "
        "Usa el viento del modelo, la altura típica de cada tipo de fuente y el tamaño declarado al SEIA. "
        "Lo medido son las estaciones SINCA (✔).")


# ---------- presets de emisión ----------

@lru_cache(maxsize=1)
def presets() -> tuple[dict[str, Any], ...]:
    with CSV.open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    for p in filas:
        p["prefijos"] = tuple(p["prefijos"].split("|"))
        for campo in ("altura_m", "ascenso_m", "intensidad"):
            p[campo] = float(p[campo])
    return tuple(filas)


def preset_de(props: dict[str, Any]) -> dict[str, Any] | None:
    """El preset de un proyecto SEIA (por la letra de su tipología) o de una unidad SMA (por su categoría)."""
    if props.get("tipo") == "proyecto_seia":
        letra = str(props.get("tipologia") or "").strip().lower()[:1]
        preset = next((p for p in presets() if letra and letra in p["prefijos"]), None)
        texto = lentes._sin_tildes(f"{props.get('nombre') or ''} {props.get('tipologia_descripcion') or ''}")
    else:
        categoria = lentes._sin_tildes(f"{props.get('categoria') or ''} {props.get('subcategoria') or ''}")
        preset = next((p for p in presets() if p["palabras"] and re.search(p["palabras"], categoria)), None)
        texto = f"{lentes._sin_tildes(props.get('nombre') or '')} {categoria}"
    if preset and preset["excluir"] and re.search(preset["excluir"], texto):
        return None  # una central solar o una prospección no tienen chimenea
    return preset


def _tamano(inversion_mmusd: float) -> float:
    """Factor de tamaño por la inversión declarada al SEIA (escala log): 0,4 sin dato, ~1,1 para 800 MMUSD."""
    return min(1.4, 0.4 + 0.25 * math.log10(1 + max(inversion_mmusd, 0)))


def _escenario(props: dict[str, Any], estado: str) -> str:
    if estado == "en_tramite":
        return "en_tramite"
    return "hoy" if (props.get("fiscalizaciones") or 0) > 0 else "aprobado"


def fuentes(slug: str, lat: float, lon: float, radio_m: int = 0) -> dict[str, Any]:
    """Las chimeneas de la precarga (agrupadas por coordenada), con su intensidad acumulada por escenario."""
    from hif.zona.recolectar import distancia_m
    grupos: dict[tuple[float, float], list[tuple[dict[str, Any], dict[str, Any], str]]] = {}
    sin_ubicacion: dict[str, int] = {e: 0 for e in ESCENARIOS}
    for f in herramientas._features(slug, "proyectos.geojson"):
        p = f.get("properties") or {}
        preset = preset_de(p)
        if not preset:
            continue
        estado = (herramientas._ESTADO_SEIA.get(str(p.get("estado") or "").lower())
                  if p.get("tipo") == "proyecto_seia" else "fiscalizado")
        if estado is None:  # rechazados, desistidos, caducados: no emiten
            continue
        escenario = _escenario(p, estado)
        if (p.get("certeza_ubicacion") or p.get("certeza")) != "✔" or p.get("lat") is None:
            sin_ubicacion[escenario] += 1
            continue
        if radio_m and distancia_m(lat, lon, p["lat"], p["lon"]) > radio_m:
            continue
        grupos.setdefault((round(p["lat"], 4), round(p["lon"], 4)), []).append((p, preset, escenario))

    salida = []
    for (la, lo), items in grupos.items():
        preset = max((pr for _, pr, _ in items), key=lambda pr: pr["intensidad"])
        intensidad, inversion, alguno = {}, 0.0, False
        for e in ESCENARIOS:  # acumulado: «con aprobados» incluye lo de hoy
            del_escenario = [p for p, _, esc in items if esc == e]
            inversion += sum(p.get("inversion_mmusd") or 0 for p in del_escenario)
            alguno = alguno or bool(del_escenario)
            intensidad[e] = round(preset["intensidad"] * _tamano(inversion), 3) if alguno else 0.0
        principal = max((x for x in items if x[1] is preset),  # el nombre, de un proyecto del tipo que manda
                        key=lambda x: (x[0].get("inversion_mmusd") or 0, x[0].get("tipo") == "proyecto_seia"))[0]
        salida.append({
            "id": f"fuente:{la},{lo}", "nombre": principal.get("nombre") or "", "lat": la, "lon": lo,
            "tipo_fuente": preset["clave"], "tipo_nombre": preset["nombre"], "contaminante": preset["contaminante"],
            "altura_m": preset["altura_m"], "ascenso_m": preset["ascenso_m"], "color": preset["color"],
            "fundamento": preset["fundamento"], "intensidad": intensidad,
            "escenario": next(e for e in ESCENARIOS if intensidad[e]),
            "inversion_mmusd": round(inversion, 1), "total_proyectos": len(items),
            "proyectos": [{"nombre": p.get("nombre") or "", "escenario": esc, "url": p.get("link") or "",
                           "fiscalizaciones": p.get("fiscalizaciones") or 0}
                          for p, _, esc in sorted(items, key=lambda x: -(x[0].get("inversion_mmusd") or 0))[:8]],
            "certeza": "aproximado", "ubicacion": "✔ coordenadas de la SMA",
            "fuente": "SEIA y SMA (ubicación y tipo); emisión modelada (≈)"})
    salida.sort(key=lambda s: (-s["intensidad"]["en_tramite"], s["nombre"]))
    conteo = {e: sum(1 for s in salida if s["intensidad"][e]) for e in ESCENARIOS}
    return {"fuentes": salida, "conteo": conteo, "sin_ubicacion": sin_ubicacion}


# ---------- viento ----------

def _open_meteo(lat: float, lon: float) -> dict[str, Any]:
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=httpx.Timeout(15.0, connect=5.0)) as c:
        r = c.get(OPEN_METEO, params={"latitude": lat, "longitude": lon,
                                      "hourly": "wind_speed_10m,wind_direction_10m", "wind_speed_unit": "ms",
                                      "timezone": "America/Santiago", "past_days": 1, "forecast_days": 2})
        r.raise_for_status()
        return r.json()


def leer_viento(datos: dict[str, Any], ahora: datetime) -> dict[str, Any]:
    """La respuesta de Open-Meteo ▶ {horas: [{t, vel_ms, dir_grados}], ahora: índice de la hora actual}.
    `dir_grados` es desde dónde sopla (convención meteorológica): 225 = del suroeste."""
    h = datos.get("hourly") or {}
    horas = [{"t": t, "vel_ms": round(float(v), 1), "dir_grados": round(float(d))}
             for t, v, d in zip(h.get("time") or [], h.get("wind_speed_10m") or [], h.get("wind_direction_10m") or [])
             if v is not None and d is not None]
    if not horas:
        raise ValueError("Open-Meteo no trajo viento")
    actual = ahora.strftime("%Y-%m-%dT%H:00")
    return {"horas": horas, "ahora": max((i for i, x in enumerate(horas) if x["t"] <= actual), default=0), **VIENTO,
            "fecha": ahora.date().isoformat(), "certeza": "aproximado",
            "nota": "Viento a 10 m de altura, cada hora, de ayer a mañana. Es un modelo, no una medición."}


@lru_cache(maxsize=64)
def _viento_de_la_hora(lat: float, lon: float, hora: str) -> dict[str, Any]:
    return leer_viento(_open_meteo(lat, lon), datetime.fromisoformat(hora))


def viento(lat: float, lon: float, ahora: datetime | None = None) -> dict[str, Any]:
    ahora = ahora or datetime.now(ZONA_HORARIA)
    hora = ahora.strftime("%Y-%m-%dT%H:00")
    try:
        return _viento_de_la_hora(round(lat, 2), round(lon, 2), hora)
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        return {"horas": [{"t": hora, **VIENTO_RESPALDO}], "ahora": 0, **VIENTO, "fecha": "", "certeza": "sin_dato",
                "nota": f"Open-Meteo no respondió ({str(exc)[:80]}): se usa una brisa del suroeste de 4 m/s, "
                        f"solo para ilustrar."}


# ---------- estaciones SINCA ----------

def estaciones_aire(slug: str) -> dict[str, Any] | None:
    """Lo medido: cada estación con lat/lon y, por parámetro, el promedio del último año frente a la norma anual."""
    aire = herramientas._leer(slug, "aire.json") if slug else None
    if not aire or not aire.get("estaciones"):
        return None
    from hif.lentes import sinca
    resumen = sinca.resumen_aire(aire)
    generado = (lentes.precargas().get(slug) or {}).get("generado", "")
    corte = f"{int(generado[:4]) - 1}-01-01" if generado[:4].isdigit() else ""
    estaciones, hasta = [], {}
    for bruta, e in zip(aire["estaciones"], resumen["estaciones"]):
        params = []
        for p in e["parametros"]:
            norma, prom = p["norma_anual"], p["promedio_ultimo_anio"]
            vigente = (p["hasta"] or "") >= corte
            if e["en_comuna"]:
                hasta[p["parametro"]] = max(hasta.get(p["parametro"], ""), p["hasta"] or "")
            params.append({"parametro": p["parametro"], "unidad": p["unidad"], "anio": p["ultimo_anio"],
                           "promedio": prom, "norma_anual": norma, "decreto": p["decreto"], "desde": p["desde"],
                           "hasta": p["hasta"], "vigente": vigente,
                           "razon_norma": round(prom / norma, 3) if norma and prom is not None else None})
        if bruta.get("lat") is None:
            continue
        estaciones.append({"nombre": e["nombre"], "propietario": e["propietario"], "lat": bruta["lat"],
                           "lon": bruta["lon"], "en_comuna": e["en_comuna"], "activa": e["activa"],
                           "distancia_km": e["distancia_km"], "ubicacion": e["certeza"], "url": e["url"],
                           "parametros": params})
    dejaron = [{"parametro": p, "hasta": hasta.get(p, "")} for p in resumen["parametros_que_se_dejaron_de_medir_en_comuna"]]
    return {"estaciones": estaciones, "estaciones_en_comuna": resumen["estaciones_en_comuna"],
            "medidos_hoy": resumen["parametros_medidos_hoy_en_comuna"], "dejaron_de_medirse": dejaron,
            "advertencia": resumen["advertencia"], **SINCA, "fecha": generado, "certeza": "oficial"}


# ---------- todo junto ----------

def afectacion(lente: str, lat: float, lon: float, radio_m: int = 0, *, comuna: str = "",
               ahora: datetime | None = None) -> dict[str, Any]:
    """Fuentes, viento y estaciones para dibujar la pluma. Sin precarga: sin fuentes (y sin pedir el viento)."""
    precarga = herramientas._zona(comuna, lat, lon)
    slug = precarga["slug"] if precarga else ""
    f = fuentes(slug, lat, lon, radio_m) if slug else {"fuentes": [], "conteo": {e: 0 for e in ESCENARIOS},
                                                        "sin_ubicacion": {e: 0 for e in ESCENARIOS}}
    return {"lente": lente, "precarga": slug, "lat": lat, "lon": lon, "radio_m": radio_m,
            "fecha": precarga["generado"] if precarga else "", **f,
            "viento": viento(lat, lon, ahora) if f["fuentes"] else None,
            "aire": estaciones_aire(slug), "nota": NOTA}
