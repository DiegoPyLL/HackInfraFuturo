"""Google Maps (#43) y Nominatim: clientes de geocoding y Street View. Sin red ni llaves reales."""

import httpx
import pytest

from hif.http import ServiceError
from hif.services import google_maps, nominatim

MONEDA = {
    "formatted_address": "Moneda S/N, Santiago, Región Metropolitana, Chile",
    "place_id": "abc",
    "geometry": {"location": {"lat": -33.4429, "lng": -70.6539}, "location_type": "ROOFTOP"},
    "address_components": [
        {"long_name": "Santiago", "types": ["administrative_area_level_3", "political"]},
        {"long_name": "Región Metropolitana", "types": ["administrative_area_level_1", "political"]},
    ],
}
LEJOS = {**MONEDA, "geometry": {"location": {"lat": 40.4, "lng": -3.7}, "location_type": "ROOFTOP"}}


@pytest.fixture(autouse=True)
def osm(monkeypatch):
    """Simula nominatim.openstreetmap.org en todos los tests: ninguno sale a la red."""
    llamadas, respuestas = [], {"/search": []}

    def manejar(req: httpx.Request) -> httpx.Response:
        llamadas.append(req)
        r = respuestas[req.url.path]
        return r if isinstance(r, httpx.Response) else httpx.Response(200, json=r)

    monkeypatch.setattr(nominatim, "_http", lambda: httpx.Client(
        base_url=nominatim.BASE_URL, transport=httpx.MockTransport(manejar)))
    monkeypatch.setattr(nominatim, "INTERVALO_S", 0.0)
    return llamadas, respuestas


@pytest.fixture
def google(monkeypatch):
    """Simula maps.googleapis.com. `respuestas[path]` es un dict (JSON) o bytes (imagen)."""
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "llave-servidor-de-prueba")
    llamadas, respuestas = [], {}

    def manejar(req: httpx.Request) -> httpx.Response:
        llamadas.append(req)
        r = respuestas[req.url.path]
        if isinstance(r, bytes):
            return httpx.Response(200, content=r, headers={"content-type": "image/jpeg"})
        return httpx.Response(200, json=r)

    monkeypatch.setattr(google_maps, "_http", lambda: httpx.Client(
        base_url=google_maps.BASE_URL, transport=httpx.MockTransport(manejar)))
    return llamadas, respuestas


def test_geocodificar_acota_a_chile(google):
    llamadas, respuestas = google
    respuestas["/maps/api/geocode/json"] = {"status": "OK", "results": [LEJOS, MONEDA]}
    lugares = google_maps.geocodificar("La Moneda")
    assert [l.comuna for l in lugares] == ["Santiago"]  # el resultado fuera de Chile se descarta
    assert lugares[0].precision == "ROOFTOP" and lugares[0].region == "Región Metropolitana"
    p = llamadas[0].url.params
    assert p["components"] == "country:CL" and p["region"] == "cl" and p["key"] == "llave-servidor-de-prueba"


def test_geocodificar_errores(google):
    _, respuestas = google
    respuestas["/maps/api/geocode/json"] = {"status": "ZERO_RESULTS", "results": []}
    assert google_maps.geocodificar("asdfgh") == []
    assert google_maps.geocodificar("   ") == []
    respuestas["/maps/api/geocode/json"] = {"status": "REQUEST_DENIED", "error_message": "API key no válida"}
    with pytest.raises(ServiceError, match="REQUEST_DENIED"):
        google_maps.geocodificar("La Moneda")


def test_street_view_revisa_metadata_antes_de_pagar(google):
    llamadas, respuestas = google
    respuestas["/maps/api/streetview/metadata"] = {"status": "ZERO_RESULTS"}
    assert google_maps.street_view_imagen(-33.45, -70.69) is None
    assert [r.url.path for r in llamadas] == ["/maps/api/streetview/metadata"]  # no pidió la imagen

    respuestas["/maps/api/streetview/metadata"] = {"status": "OK", "pano_id": "p1", "date": "2024-03",
                                                   "location": {"lat": -33.45, "lng": -70.69}}
    respuestas["/maps/api/streetview"] = b"\xff\xd8jpeg"
    assert google_maps.street_view_imagen(-33.45, -70.69, ancho=2000) == b"\xff\xd8jpeg"
    assert llamadas[-1].url.params["size"] == "640x320"  # tope del plan estándar


# ---------- Nominatim: buscador gratuito cuando no hay llave de Google ----------
ALAMEDA = {"lat": "-33.4533", "lon": "-70.6889", "display_name": "Avenida Libertador Bernardo O'Higgins, Estación Central",
           "osm_type": "way", "osm_id": 123, "addresstype": "road",
           "address": {"suburb": "Estación Central", "city": "Santiago", "state": "Región Metropolitana de Santiago",
                       "country_code": "cl"}}  # así responde Nominatim en Gran Santiago
MADRID = {**ALAMEDA, "lat": "40.4", "lon": "-3.7"}


def test_nominatim_acota_a_chile(osm):
    llamadas, respuestas = osm
    respuestas["/search"] = [MADRID, ALAMEDA]
    lugares = nominatim.geocodificar("Alameda 3000")
    assert [(l.comuna, l.precision) for l in lugares] == [("Estación Central", "road")]
    p = llamadas[0].url.params
    assert p["countrycodes"] == "cl" and p["format"] == "jsonv2"
    assert llamadas[0].headers["user-agent"]  # la política de uso exige identificar la aplicación


def test_nominatim_respeta_una_consulta_por_segundo(monkeypatch):
    monkeypatch.setattr(nominatim, "INTERVALO_S", 1.0)
    esperas = []
    monkeypatch.setattr(nominatim.time, "sleep", esperas.append)
    nominatim._esperar_turno()
    nominatim._esperar_turno()
    assert esperas and 0 < esperas[-1] <= 1.0
