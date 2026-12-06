"""Google Maps Platform: geocoding (dirección ↔ coordenadas) y Street View, siempre acotado a Chile.

`https://maps.googleapis.com`, la llave va en el parámetro `key`. Usa `GOOGLE_MAPS_API_KEY`, la llave
de servidor: restríngela por API (Geocoding y Street View Static) y nunca la mandes al navegador.
El mapa interactivo usa otra llave, `GOOGLE_MAPS_BROWSER_KEY`, restringida por dominio (ver chatbot/mapa.py).

Google responde HTTP 200 incluso cuando falla: el error viene en el campo `status` del JSON.
Precios y cuota gratuita: https://developers.google.com/maps/billing-and-pricing/pricing
La metadata de Street View es gratis: se consulta antes de pedir la imagen, que sí se cobra.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import httpx

from hif import config
from hif.http import ServiceError, client, json_or_raise
from hif.services.base import CheckResult

BASE_URL = "https://maps.googleapis.com"
SERVICIO = "google_maps"
# Sesgo a Chile: `region` prioriza resultados chilenos y `components` los restringe al país.
PARAMS_CHILE = {"region": "cl", "language": "es", "components": "country:CL"}
# Límites de Chile continental e insular cercano (sin Antártica): descarta coordenadas fuera del país.
LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = -56.0, -17.4, -110.0, -66.0


@dataclass(frozen=True)
class Lugar:
    lat: float
    lon: float
    direccion: str
    place_id: str
    precision: str  # ROOFTOP, RANGE_INTERPOLATED, GEOMETRIC_CENTER o APPROXIMATE (de Google)
    comuna: str = ""
    region: str = ""

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)


def en_chile(lat: float, lon: float) -> bool:
    return LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX


def _http() -> httpx.Client:
    return client(BASE_URL)


def _llave() -> str:
    return config.get(SERVICIO)["GOOGLE_MAPS_API_KEY"]


def _estado(datos: dict[str, Any]) -> None:
    """Convierte el `status` de Google en `ServiceError`; ZERO_RESULTS no es error."""
    estado = datos.get("status", "")
    if estado in ("OK", "ZERO_RESULTS"):
        return
    detalle = datos.get("error_message", "")
    raise ServiceError(SERVICIO, f"{estado}: {detalle}".strip(": "), 403 if estado == "REQUEST_DENIED" else None)


def _componente(r: dict[str, Any], tipo: str) -> str:
    for c in r.get("address_components", []):
        if tipo in c.get("types", []):
            return c.get("long_name", "")
    return ""


def _lugar(r: dict[str, Any]) -> Lugar:
    geo = r["geometry"]
    return Lugar(
        lat=geo["location"]["lat"],
        lon=geo["location"]["lng"],
        direccion=r.get("formatted_address", ""),
        place_id=r.get("place_id", ""),
        precision=geo.get("location_type", ""),
        comuna=_componente(r, "administrative_area_level_3") or _componente(r, "locality"),
        region=_componente(r, "administrative_area_level_1"),
    )


def geocodificar(direccion: str, limite: int = 5) -> list[Lugar]:
    """Dirección escrita por una persona → lugares en Chile, el más probable primero."""
    direccion = direccion.strip()
    if not direccion:
        return []
    with _http() as h:
        datos = json_or_raise(SERVICIO, h.get(
            "/maps/api/geocode/json", params={"address": direccion, "key": _llave(), **PARAMS_CHILE}))
    _estado(datos)
    lugares = [_lugar(r) for r in datos.get("results", [])]
    return [l for l in lugares if en_chile(l.lat, l.lon)][:limite]


def direccion_de(lat: float, lon: float) -> Lugar | None:
    """Coordenadas → la dirección más cercana (geocoding inverso)."""
    with _http() as h:
        datos = json_or_raise(SERVICIO, h.get(
            "/maps/api/geocode/json",
            params={"latlng": f"{lat},{lon}", "key": _llave(), "language": "es"}))
    _estado(datos)
    resultados = datos.get("results", [])
    return _lugar(resultados[0]) if resultados else None


def _params_street_view(lat: float, lon: float) -> dict[str, Any]:
    # outdoor: evita fotos de interiores subidas por usuarios; radius en metros.
    return {"location": f"{lat},{lon}", "source": "outdoor", "radius": 60, "key": _llave()}


def street_view_disponible(lat: float, lon: float) -> dict[str, Any] | None:
    """Metadata del panorama más cercano (gratis): `{pano_id, fecha, lat, lon}` o None si no hay."""
    with _http() as h:
        datos = json_or_raise(SERVICIO, h.get("/maps/api/streetview/metadata", params=_params_street_view(lat, lon)))
    if datos.get("status") == "ZERO_RESULTS" or datos.get("status") == "NOT_FOUND":
        return None
    _estado(datos)
    loc = datos.get("location", {})
    return {"pano_id": datos.get("pano_id", ""), "fecha": datos.get("date", ""),
            "lat": loc.get("lat", lat), "lon": loc.get("lng", lon)}


def street_view_imagen(lat: float, lon: float, ancho: int = 640, alto: int = 320, fov: int = 80) -> bytes | None:
    """Foto de Street View (JPEG). Revisa la metadata primero para no pagar por la imagen gris de "sin foto"."""
    if not street_view_disponible(lat, lon):
        return None
    ancho, alto = max(100, min(ancho, 640)), max(100, min(alto, 640))  # tope del plan estándar: 640x640
    with _http() as h:
        resp = h.get("/maps/api/streetview",
                     params={**_params_street_view(lat, lon), "size": f"{ancho}x{alto}", "fov": fov})
    if resp.is_error or not resp.headers.get("content-type", "").startswith("image/"):
        raise ServiceError(SERVICIO, f"Street View HTTP {resp.status_code}: {resp.text[:200]}", resp.status_code)
    return resp.content


def check() -> CheckResult:
    """Valida la llave geocodificando una dirección conocida (1 llamada de Geocoding)."""
    lugares = geocodificar("Palacio de La Moneda, Santiago", limite=1)
    if not lugares:
        return CheckResult("error", detail="la llave responde, pero no encontró La Moneda")
    return CheckResult("ok", detail=f"geocoding ok ({lugares[0].comuna or lugares[0].direccion})")


def fetch() -> dict[str, Any]:
    return {"ejemplo": [l.a_dict() for l in geocodificar("Metro San Alberto Hurtado, Estación Central", limite=1)]}
