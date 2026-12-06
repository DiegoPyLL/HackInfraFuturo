"""Rutas del mapa: configuración para el navegador, geocoding y Street View (issue #43).

    GET /api/mapa/config                → {proveedor: "google" | "osm", clave, map_id, lentes}
    GET /api/mapa/buscar?q=dirección    → {lugares: [{lat, lon, direccion, comuna, region, precision}]}
    GET /api/mapa/streetview?lat=&lon=  → JPEG (404 si no hay foto)
    GET /api/mapa/lente/<slug>         → data/lentes/<slug>/proyectos.geojson tal cual (404 si aún no existe)

Las llamadas a Google con la llave de servidor pasan por aquí, así esa llave nunca llega al navegador.
El navegador solo recibe GOOGLE_MAPS_BROWSER_KEY, que debe estar restringida por dominio.
Sin llaves (o en --demo) todo sigue funcionando: el mapa usa OpenStreetMap y la búsqueda, ejemplos.
"""

from __future__ import annotations

import logging
import re
from functools import lru_cache

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

from hif import config
from hif.http import ServiceError
from hif.services import google_maps

log = logging.getLogger("chatbot.mapa")
MAX_CONSULTA = 200

# Lentes de la demo (#34, #35, #36), con los slugs de data/lentes/<slug>/. Centro y zoom de Google/Leaflet.
LENTES = {
    "estacion-central": {"caso": "ciudad", "titulo": "Estación Central", "lat": -33.4535, "lon": -70.6905, "zoom": 15},
    "mejillones": {"caso": "industria", "titulo": "Mejillones", "lat": -23.0910, "lon": -70.4114, "zoom": 12},
    "calbuco": {"caso": "mar", "titulo": "Calbuco", "lat": -41.7730, "lon": -73.1300, "zoom": 12},
}
DATOS_LENTES = config.ROOT / "data" / "lentes"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

# Búsquedas de ejemplo para --demo: sin llave ni red.
_DEMO = [
    {"claves": ("san alberto hurtado", "estación central", "estacion central"),
     "lugar": {"lat": -33.4535, "lon": -70.6905, "direccion": "Metro San Alberto Hurtado, Estación Central (ejemplo)",
               "comuna": "Estación Central", "region": "Región Metropolitana", "precision": "APPROXIMATE",
               "place_id": ""}},
    {"claves": ("mejillones",),
     "lugar": {"lat": -23.1000, "lon": -70.4500, "direccion": "Mejillones, Antofagasta (ejemplo)",
               "comuna": "Mejillones", "region": "Antofagasta", "precision": "APPROXIMATE", "place_id": ""}},
    {"claves": ("calbuco",),
     "lugar": {"lat": -41.7730, "lon": -73.1300, "direccion": "Calbuco, Los Lagos (ejemplo)",
               "comuna": "Calbuco", "region": "Los Lagos", "precision": "APPROXIMATE", "place_id": ""}},
]


def _hay_llave_servidor() -> bool:
    return not config.missing("google_maps")


def configuracion(modo_demo: bool) -> dict:
    clave = config.value("GOOGLE_MAPS_BROWSER_KEY")
    usar_google = bool(clave) and not modo_demo
    return {
        "proveedor": "google" if usar_google else "osm",
        "clave": clave if usar_google else None,
        "map_id": config.value("GOOGLE_MAPS_MAP_ID") if usar_google else None,
        "streetview": _hay_llave_servidor() and not modo_demo,
        "lentes": LENTES,
    }


@lru_cache(maxsize=256)  # la misma dirección no se cobra dos veces en una demo
def _buscar_google(q: str) -> tuple[dict, ...]:
    return tuple(l.a_dict() for l in google_maps.geocodificar(q))


@lru_cache(maxsize=64)  # cada foto se cobra: una sola vez por punto
def _foto(lat: float, lon: float) -> bytes | None:
    return google_maps.street_view_imagen(lat, lon)


def _buscar_demo(q: str) -> list[dict]:
    q = q.lower()
    return [d["lugar"] for d in _DEMO if any(c in q for c in d["claves"])]


def _coordenadas(request: Request) -> tuple[float, float] | None:
    try:
        lat, lon = float(request.query_params["lat"]), float(request.query_params["lon"])
    except (KeyError, ValueError):
        return None
    return (lat, lon) if google_maps.en_chile(lat, lon) else None


def rutas(modo_demo: bool) -> list[Route]:
    async def config_mapa(request: Request):
        return JSONResponse(configuracion(modo_demo))

    async def buscar(request: Request):
        q = request.query_params.get("q", "").strip()
        if not q:
            return JSONResponse({"error": "Escribe una dirección."}, status_code=400)
        if len(q) > MAX_CONSULTA:
            return JSONResponse({"error": "La dirección es muy larga."}, status_code=400)
        if modo_demo or not _hay_llave_servidor():
            return JSONResponse({"lugares": _buscar_demo(q), "ejemplo": True})
        try:
            return JSONResponse({"lugares": list(await run_in_threadpool(_buscar_google, q))})
        except ServiceError:
            log.exception("falló el geocoding")
            return JSONResponse({"error": "No pudimos buscar la dirección ahora."}, status_code=502)

    async def streetview(request: Request):
        coords = _coordenadas(request)
        if coords is None:
            return JSONResponse({"error": "lat y lon deben ser coordenadas en Chile."}, status_code=400)
        if modo_demo or not _hay_llave_servidor():
            return Response(status_code=404)
        try:
            img = await run_in_threadpool(_foto, round(coords[0], 5), round(coords[1], 5))
        except ServiceError:
            log.exception("falló Street View")
            return Response(status_code=502)
        if img is None:
            return Response(status_code=404)
        return Response(img, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})

    async def lente(request: Request):
        slug = request.path_params["slug"]
        ruta = DATOS_LENTES / slug / "proyectos.geojson"
        if not SLUG.fullmatch(slug) or len(slug) > 40 or not ruta.is_file():
            return JSONResponse({"error": "Esa lente todavía no tiene datos."}, status_code=404)
        return FileResponse(ruta, media_type="application/geo+json")

    return [
        Route("/api/mapa/config", config_mapa),
        Route("/api/mapa/lente/{slug}", lente),
        Route("/api/mapa/buscar", buscar),
        Route("/api/mapa/streetview", streetview),
    ]
