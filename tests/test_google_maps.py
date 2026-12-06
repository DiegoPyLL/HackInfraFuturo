"""Google Maps (#43): cliente de geocoding y Street View, y rutas del mapa del chatbot. Sin red ni llaves reales."""

import httpx
import pytest
from starlette.testclient import TestClient

from chatbot import mapa
from chatbot.servidor import crear_app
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
    mapa._buscar.cache_clear()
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
    mapa._buscar.cache_clear()
    mapa._foto.cache_clear()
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


def test_config_no_expone_la_llave_de_servidor(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "secreta-servidor")
    monkeypatch.delenv("GOOGLE_MAPS_BROWSER_KEY", raising=False)
    c = TestClient(crear_app(modo_demo=False))
    d = c.get("/api/mapa/config").json()
    assert d["proveedor"] == "osm" and d["clave"] is None and d["streetview"] is True
    assert "secreta-servidor" not in c.get("/api/mapa/config").text

    monkeypatch.setenv("GOOGLE_MAPS_BROWSER_KEY", "llave-navegador")
    d = c.get("/api/mapa/config").json()
    assert d["proveedor"] == "google" and d["clave"] == "llave-navegador" and d["map_id"] == "DEMO_MAP_ID"
    demo = {"estacion-central", "mejillones", "calbuco", "colina"}  # slugs de data/lentes/
    assert demo <= set(d["lentes"])
    assert all(d["lentes"][s].get("grupo") in ("capital", "gran-santiago")  # capitales y Gran Santiago
               for s in set(d["lentes"]) - demo)


def test_demo_usa_osm_y_busquedas_de_ejemplo(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_BROWSER_KEY", "llave-navegador")
    c = TestClient(crear_app(modo_demo=True))
    assert c.get("/api/mapa/config").json()["proveedor"] == "osm"  # el demo no gasta cuota
    d = c.get("/api/mapa/buscar", params={"q": "Metro San Alberto Hurtado"}).json()
    assert d["ejemplo"] and d["lugares"][0]["comuna"] == "Estación Central"
    assert c.get("/api/mapa/streetview", params={"lat": -33.45, "lon": -70.69}).status_code == 404


def test_rutas_con_google(google):
    _, respuestas = google
    respuestas["/maps/api/geocode/json"] = {"status": "OK", "results": [MONEDA]}
    respuestas["/maps/api/streetview/metadata"] = {"status": "OK", "location": {"lat": -33.44, "lng": -70.65}}
    respuestas["/maps/api/streetview"] = b"\xff\xd8jpeg"
    c = TestClient(crear_app(modo_demo=False))
    assert c.get("/api/mapa/buscar", params={"q": "La Moneda"}).json()["lugares"][0]["lat"] == -33.4429
    img = c.get("/api/mapa/streetview", params={"lat": -33.44, "lon": -70.65})
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"


def test_rutas_validan(google):
    c = TestClient(crear_app(modo_demo=False))
    assert c.get("/api/mapa/buscar").status_code == 400
    assert c.get("/api/mapa/buscar", params={"q": "x" * 201}).status_code == 400
    assert c.get("/api/mapa/streetview", params={"lat": 40.4, "lon": -3.7}).status_code == 400  # fuera de Chile
    assert c.get("/api/mapa/streetview", params={"lat": "a", "lon": "b"}).status_code == 400


def test_demo_trae_proyectos_con_certeza(tmp_path, monkeypatch):
    # Con la lente precargada (#34), el mapa pide la capa real; sin datos, usa los proyectos de ejemplo (✔ ≈ ?).
    c = TestClient(crear_app(modo_demo=True))
    pregunta = {"pregunta": "¿Pueden construir 30 pisos en Estación Central?"}
    assert c.post("/api/preguntar", json=pregunta).json()["mapa"]["lente"] == "estacion-central"
    from chatbot import demo
    monkeypatch.setattr(demo, "LENTES", tmp_path)
    puntos = c.post("/api/preguntar", json=pregunta).json()["mapa"]["puntos"]
    assert {p["certeza"] for p in puntos} == {"✔", "≈", "?"}
    assert all(google_maps.en_chile(p["lat"], p["lon"]) for p in puntos)


def test_lente_sirve_el_geojson_tal_cual(tmp_path, monkeypatch):
    # Formato de data/lentes/<slug>/proyectos.geojson (PR #49): properties con lat, lon, certeza y nombre.
    (tmp_path / "mejillones").mkdir()
    geo = ('{"type": "FeatureCollection", "features": [{"type": "Feature", '
           '"geometry": {"type": "Point", "coordinates": [-70.41, -23.09]}, '
           '"properties": {"lat": -23.09, "lon": -70.41, "certeza": "≈", "nombre": "Terminal"}}]}')
    (tmp_path / "mejillones" / "proyectos.geojson").write_text(geo, encoding="utf-8")
    monkeypatch.setattr(mapa, "DATOS_LENTES", tmp_path)
    c = TestClient(crear_app(modo_demo=True))
    r = c.get("/api/mapa/lente/mejillones")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/geo+json")
    assert r.json()["features"][0]["properties"]["nombre"] == "Terminal"
    assert c.get("/api/mapa/lente/calbuco").status_code == 404  # todavía sin datos
    for malo in ("..", "Mejillones", "a_b", "-x"):
        assert c.get(f"/api/mapa/lente/{malo}").status_code == 404


def test_demo_mejillones_pide_la_lente():
    r = TestClient(crear_app(modo_demo=True)).post("/api/preguntar", json={"pregunta": "¿Qué hay en Mejillones?"})
    assert r.json()["mapa"]["lente"] in mapa.LENTES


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


def test_sin_llave_de_google_busca_con_nominatim(osm, monkeypatch):
    llamadas, respuestas = osm
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    respuestas["/search"] = [ALAMEDA]
    c = TestClient(crear_app(modo_demo=False))
    d = c.get("/api/mapa/buscar", params={"q": "Alameda 3000"}).json()
    assert d["fuente"] == "osm" and d["atribucion"] == "© OpenStreetMap"
    assert d["lugares"][0]["comuna"] == "Estación Central"
    c.get("/api/mapa/buscar", params={"q": "  alameda   3000 "})
    assert len(llamadas) == 1  # la misma dirección sale de la caché


def test_demo_busca_con_nominatim_lo_que_no_es_ejemplo(osm):
    llamadas, respuestas = osm
    respuestas["/search"] = [ALAMEDA]
    c = TestClient(crear_app(modo_demo=True))
    assert c.get("/api/mapa/buscar", params={"q": "Mejillones"}).json()["fuente"] == "ejemplo"
    assert c.get("/api/mapa/buscar", params={"q": "Alameda 3000"}).json()["fuente"] == "osm"
    assert len(llamadas) == 1


def test_nominatim_caido_responde_502(osm, monkeypatch):
    _, respuestas = osm
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    respuestas["/search"] = httpx.Response(503, text="Service Unavailable")
    r = TestClient(crear_app(modo_demo=False)).get("/api/mapa/buscar", params={"q": "Alameda 3000"})
    assert r.status_code == 502 and "error" in r.json()


def test_demo_calbuco_usa_los_datos_de_la_lente():
    c = TestClient(crear_app(modo_demo=True))
    d = c.post("/api/preguntar", json={"pregunta": "¿Qué van a construir cerca de las salmoneras de Calbuco?"}).json()
    assert d["mapa"]["lente"] == "calbuco"  # no cae en la respuesta de Estación Central
    if (mapa.DATOS_LENTES / "calbuco" / "demo.json").is_file():
        assert "SEIA" in d["respuesta"] and d["fuentes"]
        assert d["accion"]["destinatario"] and "[TU NOMBRE]" in d["accion"]["borrador"]  # nunca se envía solo
        assert all(f["url"].startswith("https://") for f in d["fuentes"])


def test_demo_calbuco_sin_datos_responde_igual(monkeypatch, tmp_path):
    from chatbot import demo
    monkeypatch.setattr(demo, "LENTES", tmp_path)
    d = demo.responder("Calbuco", "vecino")
    assert d["mapa"]["lente"] == "calbuco" and d["respuesta"] and "accion" not in d
