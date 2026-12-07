"""¿Alcanzan los colegios y el consultorio? Lo que sí se puede saber con datos abiertos, alrededor de un punto.

    colegios(lat, lon, radio_m)  → colegios con aporte del Estado dentro del radio, con sus cupos y sus vacantes
    consultorio(lat, lon)        → el consultorio a cuyo territorio pertenece el punto, con sus personas inscritas

**Colegios:** oferta de la etapa regular del Sistema de Admisión Escolar (MINEDUC), precargada en
`data/comunas/sae.csv` por `scripts/precargar_sae.py`. Sin red. Son las vacantes que se ofrecieron al empezar el
proceso, no los cupos que quedan hoy, y no incluyen los colegios particulares pagados.

**Consultorio:** territorios operacionales de la atención primaria (MINSAL, Sistema de Información Territorial en
Salud), consultados en vivo y sin llave; la respuesta queda en `data/cache/cuadra/consultorio/`. Dice cuántas personas
están inscritas, no cuántas más caben: la capacidad máxima de un consultorio no es un dato abierto.
"""

from __future__ import annotations

import csv
import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

from hif import config
from hif.zona import cuadra
from hif.zona.recolectar import distancia_m

log = logging.getLogger(__name__)

CARPETA = config.ROOT / "data" / "comunas"
TERRITORIOS = ("https://services3.arcgis.com/CNzkI2T3GmfwkaAR/arcgis/rest/services/"
               "TERRITORIOS_OPERACIONALES_APS_2023_vista/FeatureServer/0")
MINSAL = {"fuente": "MINSAL · Territorios operacionales de la atención primaria (SITS)",
          "url": "https://sits-esri-minsal.hub.arcgis.com", "fecha": "2023",
          "responsable": "Ministerio de Salud (MINSAL)"}
RADIO_COLEGIOS_M = 1000


# ---------- colegios ----------

@lru_cache(maxsize=1)
def _sae() -> tuple[tuple[dict[str, Any], ...], dict[str, Any]]:
    ruta = CARPETA / "sae.csv"
    if not ruta.is_file():
        return (), {}
    with ruta.open(encoding="utf-8") as f:
        filas = tuple({**r, "lat": float(r["lat"]), "lon": float(r["lon"]),
                       **{k: int(r[k] or 0) for k in ("cupos", "vacantes", "vac_parvularia", "vac_basica", "vac_media")}}
                      for r in csv.DictReader(f))
    meta = CARPETA / "sae.json"
    return filas, (json.loads(meta.read_text(encoding="utf-8")) if meta.is_file() else {})


def colegios(lat: float, lon: float, radio_m: int = RADIO_COLEGIOS_M) -> dict[str, Any] | None:
    """Colegios del SAE dentro del radio, del más cercano al más lejano. None si falta la precarga."""
    filas, meta = _sae()
    if not filas:
        return None
    margen = radio_m / 100000 + 0.005
    cerca = []
    for f in filas:
        if abs(f["lat"] - lat) > margen or abs(f["lon"] - lon) > margen * 2:
            continue
        d = distancia_m(lat, lon, f["lat"], f["lon"])
        if d <= radio_m:
            cerca.append({**f, "distancia_m": round(d)})
    cerca.sort(key=lambda f: f["distancia_m"])
    return {"radio_m": radio_m, "total": len(cerca), "cupos": sum(f["cupos"] for f in cerca),
            "vacantes": sum(f["vacantes"] for f in cerca),
            "vac_parvularia": sum(f["vac_parvularia"] for f in cerca), "vac_basica": sum(f["vac_basica"] for f in cerca),
            "vac_media": sum(f["vac_media"] for f in cerca), "lista": cerca[:12], "admision": meta.get("admision", ""),
            "fuente": {"fuente": meta.get("fuente") or "MINEDUC · Sistema de Admisión Escolar",
                       "url": meta.get("url", ""), "fecha": meta.get("leido", "")},
            "nota": meta.get("nota", "")}


def dato_colegios(lat: float, lon: float, radio_m: int = RADIO_COLEGIOS_M) -> tuple[dict[str, str] | None, dict[str, Any] | None]:
    """La fila de «Tu cuadra» con las vacantes de los colegios cercanos, y el detalle para la simulación."""
    c = colegios(lat, lon, radio_m)
    if c is None:
        return None, None
    m = cuadra._miles
    if not c["total"]:
        return cuadra._dato("colegios", "Vacantes en colegios cercanos", "0", fuente=c["fuente"],
                            detalle=f"No hay colegios con aporte del Estado a menos de {cuadra._distancia(radio_m)}.",
                            nota=c["nota"]), c
    ciclos = [f"{m(c[k])} en {nombre}" for k, nombre in (("vac_parvularia", "prekínder y kínder"), ("vac_basica", "básica"),
                                                         ("vac_media", "media")) if c[k]]
    return cuadra._dato(
        "colegios", "Vacantes en colegios cercanos", m(c["vacantes"]), fuente=c["fuente"],
        detalle=(f"ofrecidas para la admisión {c['admision']} por {m(c['total'])} colegios con aporte del Estado a menos de "
                 f"{cuadra._distancia(radio_m)}" + (f": {', '.join(ciclos)}" if ciclos else "")),
        nota=c["nota"]), c


# ---------- consultorio ----------

def _get(url: str, params: dict[str, Any]) -> Any:
    """Los tests reemplazan esta función."""
    from hif.zona import recolectar
    return recolectar._get("minsal", url, params)


def consultorio(lat: float, lon: float) -> dict[str, Any] | None:
    """El consultorio cuyo territorio contiene el punto: nombre, tipo y personas inscritas. None si el punto no cae en
    ningún territorio publicado. Lanza `cuadra.SinServicio` si el MINSAL no responde."""
    ruta: Path = cuadra.CACHE / "consultorio" / f"{lat:.4f}_{lon:.4f}.json"
    if ruta.is_file():
        try:
            return json.loads(ruta.read_text(encoding="utf-8")) or None
        except (OSError, ValueError):
            pass
    try:
        datos = _get(f"{TERRITORIOS}/query", {
            "geometry": f"{lon},{lat}", "geometryType": "esriGeometryPoint", "inSR": 4326,
            "spatialRel": "esriSpatialRelIntersects", "returnGeometry": "false", "f": "json",
            "outFields": "Código_Vi,Nombre_Ofi,Tipo_Estab,Nombre_Com,Nombre_Dep,Hombres,Mujeres,Inscritos"})
    except Exception as exc:  # noqa: BLE001
        raise cuadra.SinServicio(str(exc)[:200]) from exc
    salida: dict[str, Any] = {}
    for f in datos.get("features") or []:
        a = f.get("attributes") or {}
        inscritos = a.get("Inscritos")
        if isinstance(inscritos, (int, float)) and inscritos > 0:
            salida = {"codigo": str(a.get("Código_Vi") or ""), "nombre": str(a.get("Nombre_Ofi") or "").strip(),
                      "tipo": str(a.get("Tipo_Estab") or "").strip(), "comuna": str(a.get("Nombre_Com") or "").strip(),
                      "servicio": str(a.get("Nombre_Dep") or "").strip(), "inscritos": int(inscritos)}
            break
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(salida, ensure_ascii=False), encoding="utf-8")
    except OSError:
        log.warning("No se pudo guardar la caché del consultorio en %s", ruta)
    return salida or None


def dato_consultorio(lat: float, lon: float) -> tuple[dict[str, str] | None, dict[str, Any] | None]:
    """La fila de «Tu cuadra» con las personas inscritas en el consultorio del punto. (None, None) si no se sabe."""
    try:
        c = consultorio(lat, lon)
    except cuadra.SinServicio:
        return None, None
    if not c:
        return None, None
    return cuadra._dato(
        "consultorio", "Personas inscritas en tu consultorio", cuadra._miles(c["inscritos"]), fuente=MINSAL,
        detalle=f"{c['nombre']}: este punto está dentro de su territorio",
        nota="Son las personas inscritas, no las que caben: la capacidad de un consultorio no es un dato abierto."), c
