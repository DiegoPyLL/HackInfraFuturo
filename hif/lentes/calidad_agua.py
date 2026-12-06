"""Calidad del agua (#106): dónde se mide y, si hay resultados abiertos, si cumple la norma.

- DGA · Red Hidrométrica Nacional, estaciones de «Calidad de Aguas» (servicio ArcGIS público del MOP, sin llave):
  ubicación, código BNA, vigencia. Los resultados están en el Banco Nacional de Aguas (snia.mop.gob.cl/BNAConsultas),
  que pide un captcha: no se descargan en automático. Se piden a la DGA por transparencia.
- DIRECTEMAR · POAL (Programa de Observación del Ambiente Litoral): planillas .xls publicadas por bahía, con
  coordenadas, parámetro, valor y fecha de muestreo. Para Calbuco está Pargua (canal de Chacao).

Escribe `data/lentes/<slug>/calidad_agua.geojson` con sus metadatos de fuente (`scripts/precargar_calidad_agua.py`).
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx

from hif.http import USER_AGENT

RED_DGA = "https://rest-sit.mop.gob.cl/arcgis/rest/services/DGA/Red_Hidrometrica/MapServer/0"
BNA = "https://snia.mop.gob.cl/BNAConsultas/reportes"
FUENTE_DGA = "DGA · Red Hidrométrica Nacional, estaciones de calidad de aguas"
R_DGA = "Dirección General de Aguas (DGA, MOP)"
POAL_PAGINA = "https://www.directemar.cl/directemar/site/tax/port/fid_adjunto/taxport_33___3.html"
FUENTE_POAL = "DIRECTEMAR · POAL, Programa de Observación del Ambiente Litoral"
R_POAL = "Dirección General del Territorio Marítimo y de Marina Mercante (DIRECTEMAR)"
# Planillas POAL de agua de mar de cada lente (la más reciente publicada).
POAL = {"calbuco": "https://www.directemar.cl/directemar/site/docs/20170302/20170302003608/a_pargua_2006.xls"}
# Límites con que se compara cada parámetro. NCh 1333 (requisitos de calidad del agua para diferentes usos), agua
# para recreación con contacto directo: coliformes fecales hasta 1.000 NMP/100 ml.
NORMAS = {"coliformes fecales": {"limite": 1000.0, "unidad": "NMP/100 ml",
                                 "norma": "NCh 1333 (recreación con contacto directo)"}}


def _ms(ms: Any) -> str:
    try:
        return (datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=int(ms))).date().isoformat()
    except (TypeError, ValueError, OverflowError):
        return ""


def medio(nombre: str) -> str:
    n = (nombre or "").lower()
    if n.startswith("apr"):
        return "fuente de agua potable rural (APR)"
    if n.startswith("pozo"):
        return "pozo de agua subterránea"
    return "cauce de agua superficial"


def consultar_dga(caja: tuple[float, float, float, float]) -> list[dict[str, Any]]:
    """Atributos de las estaciones de calidad de aguas de la DGA dentro de la caja (oeste, sur, este, norte)."""
    x0, y0, x1, y1 = caja
    r = httpx.get(f"{RED_DGA}/query", headers={"User-Agent": USER_AGENT}, timeout=60, params={
        "where": "TIPO_ESTACION='Calidad de Aguas'", "geometryType": "esriGeometryEnvelope", "inSR": 4326,
        "geometry": json.dumps({"xmin": x0, "ymin": y0, "xmax": x1, "ymax": y1}),
        "spatialRel": "esriSpatialRelIntersects", "returnGeometry": "false", "f": "json",
        "outFields": "COD_BNA,NOM_ESTACION,COMUNA,VIGENCIA,FECHA_INSTALACION,FECHA_SUSPENSION,LATITUD,LONGITUD,"
                     "NOM_SUBC,FECHA_ACTUALIZACION"})
    r.raise_for_status()
    datos = r.json()
    if datos.get("error"):
        raise RuntimeError(f"DGA: {datos['error']}")
    return [f["attributes"] for f in datos.get("features") or []]


def estaciones_dga(filas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Features GeoJSON de las estaciones DGA (sin resultados: el BNA pide captcha)."""
    feats = []
    for a in filas:
        if a.get("LATITUD") is None or a.get("LONGITUD") is None:
            continue
        nombre = " ".join(str(a.get("NOM_ESTACION") or "").replace('"', "'").split())
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [a["LONGITUD"], a["LATITUD"]]},
                      "properties": {
                          "id": f"dga:{a['COD_BNA']}", "red": "DGA", "cod_bna": a["COD_BNA"], "nombre": nombre,
                          "medio": medio(nombre), "comuna": str(a.get("COMUNA") or "").removeprefix("Comuna de "),
                          "vigente": str(a.get("VIGENCIA") or "").lower().startswith("vigente"),
                          "desde": _ms(a.get("FECHA_INSTALACION")), "hasta": _ms(a.get("FECHA_SUSPENSION")),
                          "subcuenca": a.get("NOM_SUBC") or "", "actualizado": _ms(a.get("FECHA_ACTUALIZACION")),
                          "lat": a["LATITUD"], "lon": a["LONGITUD"], "mediciones": [], "razon_norma": None,
                          "fuente": FUENTE_DGA, "url": BNA, "certeza": "✔"}})
    return sorted(feats, key=lambda f: f["properties"]["cod_bna"])


def _excel(v: Any) -> str:
    """Fecha de Excel (número de días desde 1899-12-30) ▶ ISO."""
    try:
        return (date(1899, 12, 30) + timedelta(days=int(float(v)))).isoformat()
    except (TypeError, ValueError):
        return str(v or "")[:10]


def estaciones_poal(ruta: Path, url: str) -> list[dict[str, Any]]:
    """Una feature por estación POAL de agua de mar, con su última campaña y la comparación con la norma."""
    import xlrd  # solo para esta fuente

    hoja = xlrd.open_workbook(str(ruta)).sheet_by_index(0)
    cab = [str(v).strip().upper() for v in hoja.row_values(0)]

    def col(prefijo: str) -> int:
        return next(i for i, c in enumerate(cab) if c.startswith(prefijo))

    c = {k: col(p) for k, p in (("param", "PARAMETRO"), ("informe", "VALOR (INFORME"), ("valor", "VALOR (LUEGO"),
                                 ("unidad", "UNIDAD"), ("fecha", "FECHA MUESTREO"), ("lat", "COORDENADA X"),
                                 ("lon", "COORDENADA Y"), ("matriz", "MATRIZ"), ("toponimo", "TOPONIMO"),
                                 ("cuerpo", "CUERPO DE AGUA"), ("codigo", "CODIGO NUEVO"))}
    por_estacion: dict[str, list[list[Any]]] = {}
    for i in range(1, hoja.nrows):
        f = hoja.row_values(i)
        if str(f[c["codigo"]]).strip() and "agua" in str(f[c["matriz"]]).lower():
            por_estacion.setdefault(str(f[c["codigo"]]).strip(), []).append(f)
    feats = []
    for codigo, filas in sorted(por_estacion.items()):
        ultima = max(_excel(f[c["fecha"]]) for f in filas)
        mediciones = []
        for f in filas:
            if _excel(f[c["fecha"]]) != ultima:
                continue
            parametro = " ".join(str(f[c["param"]]).split())
            m = {"parametro": parametro, "valor": str(f[c["informe"]]).strip(), "unidad": str(f[c["unidad"]]).strip(),
                 "fecha": ultima}
            if (n := NORMAS.get(parametro.lower())) and n["unidad"].lower() == m["unidad"].lower():
                try:
                    m.update(limite=n["limite"], norma=n["norma"],
                             razon_norma=round(float(f[c["valor"]]) / n["limite"], 4))
                except (TypeError, ValueError):
                    pass
            mediciones.append(m)
        f0 = filas[0]
        razones = [m["razon_norma"] for m in mediciones if m.get("razon_norma") is not None]
        lat, lon = float(f0[c["lat"]]), float(f0[c["lon"]])  # la planilla rotula «X» la latitud e «Y» la longitud
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]}, "properties": {
            "id": f"poal:{codigo}", "red": "POAL", "codigo": codigo,
            "nombre": f"{str(f0[c['cuerpo']]).title()} · {str(f0[c['toponimo']]).title()} ({codigo})",
            "medio": "agua de mar", "vigente": None, "desde": "", "hasta": "", "lat": lat, "lon": lon,
            "mediciones": sorted(mediciones, key=lambda m: m["parametro"]),
            "razon_norma": max(razones) if razones else None, "fecha": ultima,
            "fuente": FUENTE_POAL, "url": url, "certeza": "✔"}})
    return feats


def metadatos(slug: str, caja: tuple[float, float, float, float], dga: list[dict[str, Any]],
              poal: list[dict[str, Any]], consultado: str) -> dict[str, Any]:
    fuentes = [{"id": "dga_calidad", "nombre": FUENTE_DGA, "url": RED_DGA, "responsable": R_DGA,
                "fecha_corte": max((f["properties"]["actualizado"] for f in dga), default=""),
                "fecha_consulta": consultado, "certeza": "✔", "registros": len(dga),
                "nota": "Ubicación y vigencia de las estaciones. Los resultados de laboratorio están en el Banco "
                        f"Nacional de Aguas ({BNA}), que pide un captcha: no se descargan; se piden a la DGA."}]
    if poal:
        fuentes.append({"id": "poal", "nombre": FUENTE_POAL, "url": POAL_PAGINA, "responsable": R_POAL,
                        "fecha_corte": max(f["properties"]["fecha"] for f in poal), "fecha_consulta": consultado,
                        "certeza": "✔", "registros": len(poal), "archivo": POAL.get(slug, ""),
                        "nota": "La planilla de agua de mar más reciente que DIRECTEMAR publica para la comuna."})
    return {"slug": slug, "caja": list(caja), "generado": consultado, "fuentes": fuentes,
            "normas": NORMAS}


def caja_de(base: dict[str, Any] | None, centro: tuple[float, float] | None, margen: float,
            puntos: list[tuple[float, float]] | None = None) -> tuple[float, ...]:
    """La caja de `base.geojson`; si no hay, la de las unidades SMA de la comuna (percentiles 5 a 95, para dejar fuera
    las mal ubicadas); si tampoco, ±0,2° del centro. Agrandada en `margen` grados."""
    if base and base.get("bbox"):
        x0, y0, x1, y1 = base["bbox"]
    elif puntos and len(puntos) >= 10:
        la, lo = sorted(p[0] for p in puntos), sorted(p[1] for p in puntos)
        i, j = len(la) // 20, len(la) - 1 - len(la) // 20
        x0, y0, x1, y1 = lo[i], la[i], lo[j], la[j]
    elif centro:
        x0, y0, x1, y1 = centro[1] - 0.2, centro[0] - 0.2, centro[1] + 0.2, centro[0] + 0.2
    else:
        raise ValueError("Sin caja: la lente no tiene base.geojson ni centroide")
    return (round(x0 - margen, 4), round(y0 - margen, 4), round(x1 + margen, 4), round(y1 + margen, 4))


def puntos_sma(destino: Path) -> list[tuple[float, float]]:
    """(lat, lon) de las unidades SMA precargadas de la lente, para la caja cuando no hay base.geojson."""
    ruta = destino / "sma_unidades.json"
    if not ruta.is_file():
        return []
    return [(u["lat"], u["lon"]) for u in json.loads(ruta.read_text(encoding="utf-8")) if u.get("lat") and u.get("lon")]
