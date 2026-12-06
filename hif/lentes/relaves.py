"""SERNAGEOMIN · Catastro Nacional de Depósitos de Relaves 2026, desde el servicio ArcGIS público que usa
https://www.sernageomin.cl/catastro-relaves.html (capa CD_R2026, con lat/lon WGS84 y estado 2026)."""
from __future__ import annotations

import httpx

from hif.http import USER_AGENT
from hif.lentes.sma import normalizar

FUENTE = "SERNAGEOMIN · Catastro Nacional de Depósitos de Relaves 2026 (https://www.sernageomin.cl/catastro-relaves.html)"
URL = ("https://services1.arcgis.com/OyjvVdFTl5hfSdX3/arcgis/rest/services/Catastro_Relaves_Dashboard/"
       "FeatureServer/31/query")
CAMPOS = {
    "ID": "id", "NOMBRE_EMPRESA_O_PRODUCTOR_MINE": "empresa", "NOMBRE_FAENA": "faena",
    "NOMBRE_INSTALACION": "instalacion", "TIPO_DEPOSITO": "tipo_deposito", "RECURSO": "recurso",
    "TIPO_MINERIA": "mineria", "COMUNA": "comuna", "ESTADO_INSTALACION_2026": "estado",
    "METODO_CONSTRUCTIVO_MURO": "metodo_muro", "VOL_AUTORIZADO": "volumen_autorizado_m3",
    "TONELAJE_AUTORIZADO": "tonelaje_autorizado_t", "RES_APRUEBA": "resolucion",
    "LATITUD": "lat", "LONGITUD": "lon",
}


def _consulta(c: httpx.Client, params: dict) -> list[dict]:
    d = c.get(URL, params={"outFields": ",".join(CAMPOS), "returnGeometry": "false", "f": "json", **params}).json()
    if "error" in d:
        raise RuntimeError(f"[relaves] {d['error']}")
    if d.get("exceededTransferLimit"):
        raise RuntimeError("[relaves] la consulta superó el máximo de registros del servicio: paginar")
    return [{CAMPOS[k]: v for k, v in f["attributes"].items() if k in CAMPOS} for f in d.get("features", [])]


def depositos(comuna: str, centro: tuple[float, float] | None = None, radio_km: float = 25) -> dict:
    """Depósitos de la comuna y, si hay centro, los que están a menos de `radio_km`."""
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=60, follow_redirects=True) as c:
        todos = {d["id"]: d | {"en_comuna": True}
                 for d in _consulta(c, {"where": "1=1"}) if normalizar(d["comuna"] or "") == normalizar(comuna)}
        if centro:
            cerca = _consulta(c, {"where": "1=1", "geometry": f"{centro[1]},{centro[0]}",
                                  "geometryType": "esriGeometryPoint", "inSR": "4326", "distance": str(radio_km),
                                  "units": "esriSRUnit_Kilometer", "spatialRel": "esriSpatialRelIntersects"})
            for d in cerca:
                todos.setdefault(d["id"], d | {"en_comuna": False})
    lista = sorted(todos.values(), key=lambda d: (not d["en_comuna"], d["estado"] or "", d["instalacion"] or ""))
    for d in lista:
        d["certeza"] = "✔" if d["lat"] and d["lon"] else "?"
    estados: dict[str, int] = {}
    for d in lista:
        estados[d["estado"] or "?"] = estados.get(d["estado"] or "?", 0) + 1
    return {"comuna": comuna, "radio_km": radio_km if centro else None, "depositos": lista,
            "en_comuna": sum(d["en_comuna"] for d in lista), "por_estado": estados}
