"""Plazas y parques en el globo (#113): polígonos de OpenStreetMap precargados en data/lentes/<slug>/areas_verdes.geojson.

Solo la capa. El m² de área verde por habitante va en el tablero desde el SINIM (#119, `peritaje.datos_comuna()`).
La precarga la arma `scripts/precargar_areas_verdes.py` (extracto de Chile de Geofabrik, leisure=park|playground):
fuente, fecha del extracto y certeza vienen en `metadata` del mismo archivo. Sin precarga no hay capa.
Certeza ≈: OpenStreetMap lo mapean voluntarios y no dice si cada plaza es pública ni si tiene mantenimiento.
"""
from __future__ import annotations

from typing import Any

from hif.zona import herramientas
from hif.zona.temas import Zona

ARCHIVO = "areas_verdes.geojson"
# Verde hoja: se distingue del verde azulado de las áreas protegidas (COLOR_PROTEGIDA, #00b894 / #00a888)
# y del verde oscuro de «en construcción» (#008a17 / #0aac23).
COLOR = "#8bc34a"
CLASES = {"park": "Parque o plaza", "playground": "Juegos infantiles"}
FUENTE = "OpenStreetMap · plazas y parques (extracto de Chile de Geofabrik)"
URL = "https://download.geofabrik.de/south-america/chile/"
RESPONSABLE = "OpenStreetMap contribuidores (licencia ODbL)"
MARGEN_M = 300  # con radio: entra la plaza cuyo centro queda a menos de radio + 300 m


def _url_osm(lat: float, lon: float) -> str:
    return f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=18/{lat}/{lon}"


def capas(z: Zona) -> list[dict[str, Any]]:
    datos = herramientas._leer(z.slug, ARCHIVO) if z.slug else None
    if not datos or not datos.get("features"):
        return []
    from hif.zona.recolectar import distancia_m
    meta = datos.get("metadata") or {}
    base = {"fuente": meta.get("fuente") or FUENTE, "url": meta.get("url") or URL, "responsable": RESPONSABLE}
    fecha = meta.get("fecha_corte") or meta.get("fecha_consulta") or z.fecha
    feats = []
    for f in datos["features"]:
        p = f.get("properties") or {}
        lat, lon = p.get("lat"), p.get("lon")
        if z.radio_m and z.lat is not None and z.lon is not None and lat is not None and lon is not None \
                and distancia_m(z.lat, z.lon, lat, lon) > z.radio_m + MARGEN_M:
            continue
        clase = CLASES.get(p.get("clase"), "Área verde")
        m2 = p.get("superficie_m2")
        feats.append(herramientas._feature(
            f["geometry"], id=f"areas_verdes:{p.get('osm_id') or len(feats)}", nombre=p.get("nombre") or clase,
            tipo="area_verde", estado=None,
            detalle=f"{clase} · {herramientas._miles(m2)} m²" if m2 else clase, superficie_m2=m2,
            fuente=base["fuente"], fecha=fecha, url=_url_osm(lat, lon) if lat is not None else base["url"],
            certeza="≈", lat=lat, lon=lon))
    if not feats:
        return []
    return [herramientas._capa(
        "areas_verdes", "Plazas y parques", "area_verde", base, fecha, feats, visible=False, certeza="aproximado",
        color=COLOR,
        nota="Mapeadas por voluntarios de OpenStreetMap: puede faltar o sobrar alguna y no dice si es pública ni si "
             "tiene mantenimiento. El m² por habitante del tablero sale del SINIM.")]
