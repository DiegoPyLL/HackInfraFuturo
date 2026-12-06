"""Clima por comuna (filtro «Clima» del globo): hif/zona/clima.py y GET /api/clima. Sin red: Open-Meteo simulado."""
import json

import httpx
import pytest
from starlette.testclient import TestClient

from hif.zona import clima


def _respuesta_falsa(request: httpx.Request) -> httpx.Response:
    lats = request.url.params["latitude"].split(",")
    dia = {"time": [f"2026-12-{6 + i:02d}" for i in range(7)], "weather_code": [61, 0, 3, 95, 71, 2, 1],
           "temperature_2m_max": [20.5] * 7, "temperature_2m_min": [8.0] * 7, "precipitation_sum": [12.0] + [0.0] * 6,
           "precipitation_probability_max": [90, 0, 10, 60, 40, 5, 0], "snowfall_sum": [0.0] * 7,
           "wind_gusts_10m_max": [40.0] * 7, "uv_index_max": [9.0] * 7}
    assert set(request.url.params["daily"].split(",")) == set(clima.VARIABLES_API)
    return httpx.Response(200, json=[{"latitude": float(x), "daily": dia} for x in lats])


@pytest.fixture
def sin_red(monkeypatch, tmp_path):
    """Open-Meteo simulado, caché en una carpeta temporal y memoria vacía."""
    llamadas = []
    transporte = httpx.MockTransport(lambda r: llamadas.append(r) or _respuesta_falsa(r))
    original = httpx.Client

    def cliente(*a, **k):
        return original(*a, **{**k, "transport": transporte})

    monkeypatch.setattr(clima.httpx, "Client", cliente)
    monkeypatch.setattr(clima, "CACHE", tmp_path / "pronostico.json")
    monkeypatch.setattr(clima, "_memoria", None)
    return llamadas


def test_cada_comuna_con_limite_tiene_un_punto_y_casi_todas_son_su_lugar_poblado():
    pts = clima.puntos()
    assert len(pts) >= 345
    assert pts["02102"]["comuna"] == "Mejillones" and pts["02102"]["origen"] == "lugar poblado"
    for p in pts.values():
        assert -56 < p["lat"] < -17 and -110 < p["lon"] < -66
    assert sum(p["origen"] == "lugar poblado" for p in pts.values()) >= 340


def test_pide_en_tandas_de_100_y_guarda_el_pronostico(sin_red):
    m = clima.mapa()
    n = len(clima.puntos())
    assert len(sin_red) == -(-n // clima.TANDA)
    assert m["disponible"] and len(m["comunas"]) == n and len(m["fechas"]) == 7
    mej = m["comunas"]["02102"]
    assert mej["lluvia_prob"][0] == 90 and mej["lluvia_mm"][0] == 12.0 and mej["cielo"][0] == "Lluvia débil"
    assert mej["cielo"][3] == "Tormenta eléctrica"
    assert {v["id"] for v in m["variables"]} >= {"lluvia_prob", "lluvia_mm", "temp_max", "temp_min", "rafagas", "nieve"}
    assert m["fuente"].startswith("Open-Meteo") and m["licencia"] == "CC BY 4.0"
    assert json.loads(clima.CACHE.read_text(encoding="utf-8"))["comunas"]["02102"]["comuna"] == "Mejillones"


def test_el_cache_vigente_no_vuelve_a_salir_a_la_red(sin_red):
    clima.mapa()
    antes = len(sin_red)
    clima.mapa()
    assert len(sin_red) == antes


def test_sin_red_sirve_el_ultimo_pronostico_con_aviso(sin_red, monkeypatch):
    clima.mapa()
    viejo = json.loads(clima.CACHE.read_text(encoding="utf-8"))
    viejo["generado"] = "2020-01-01T00:00:00+00:00"
    clima.CACHE.write_text(json.dumps(viejo), encoding="utf-8")
    monkeypatch.setattr(clima, "_memoria", None)

    def caida(*a, **k):
        raise httpx.ConnectError("sin red")

    monkeypatch.setattr(clima, "descargar", caida)
    m = clima.mapa()
    assert m["disponible"] and m["desactualizado"] and "último pronóstico" in m["aviso"]


def test_sin_red_y_sin_cache_no_inventa_nada(sin_red, monkeypatch):
    def caida(*a, **k):
        raise httpx.ConnectError("sin red")

    monkeypatch.setattr(clima, "descargar", caida)
    m = clima.mapa()
    assert m["disponible"] is False and m["comunas"] == {} and m["aviso"]


def test_api_clima(sin_red):
    from hif.zona import api
    r = TestClient(api.app).get("/api/clima")
    assert r.status_code == 200 and r.json()["comunas"]["02102"]["temp_max"][0] == 20.5
