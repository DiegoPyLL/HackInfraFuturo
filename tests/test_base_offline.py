"""Mapa base sin red (#72): ruta /api/mapa/base/<slug>, Leaflet local y reglas del script, sin red ni shapely."""
import importlib.util
from pathlib import Path

from starlette.testclient import TestClient

from chatbot import mapa
from chatbot.servidor import crear_app

RAIZ = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("precargar_base_offline", RAIZ / "scripts" / "precargar_base_offline.py")
pb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pb)


def test_base_se_sirve_tal_cual_y_404_si_no_hay(tmp_path, monkeypatch):
    (tmp_path / "calbuco").mkdir()
    geo = '{"type": "FeatureCollection", "bbox": [-73.6, -41.9, -72.8, -41.5], "costa": true, "features": []}'
    (tmp_path / "calbuco" / "base.geojson").write_text(geo, encoding="utf-8")
    monkeypatch.setattr(mapa, "DATOS_LENTES", tmp_path)
    c = TestClient(crear_app(modo_demo=True))
    r = c.get("/api/mapa/base/calbuco")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/geo+json")
    assert r.json()["costa"] is True
    assert c.get("/api/mapa/base/mejillones").status_code == 404           # sin archivo
    assert c.get("/api/mapa/base/..%2F..%2Fpyproject.toml").status_code == 404  # slug inválido


def test_paginas_usan_leaflet_local_no_unpkg():
    for pagina in ("index.html", "calle.html"):
        html = (RAIZ / "chatbot" / "static" / pagina).read_text(encoding="utf-8")
        assert "unpkg.com" not in html
        assert "/static/vendor/leaflet/leaflet.js" in html and "/static/vendor/leaflet/leaflet.css" in html
    assert (RAIZ / "chatbot" / "static" / "vendor" / "leaflet" / "leaflet.js").stat().st_size > 100_000


def test_tierra_a_la_izquierda_de_la_costa():
    # Costa que va de oeste a este: lo que queda al norte (izquierda) es tierra; al sur, mar.
    a, b = (-73.0, -41.8), (-72.9, -41.8)
    assert pb.a_la_izquierda((-72.95, -41.7), a, b)
    assert not pb.a_la_izquierda((-72.95, -41.9), a, b)


def test_tramo_mas_cercano():
    lineas = [[(0.0, 0.0), (1.0, 0.0)], [(0.0, 5.0), (1.0, 5.0), (2.0, 5.0)]]
    assert pb.tramo_mas_cercano((1.5, 4.0), lineas) == ((1.0, 5.0), (2.0, 5.0))
    assert pb.tramo_mas_cercano((0.5, 0.2), lineas) == ((0.0, 0.0), (1.0, 0.0))


def test_consulta_urbana_suma_calles_y_barrios():
    ciudad = (-33.50, -70.76, -33.42, -70.64)   # ~15 km de diagonal
    costa = (-41.92, -73.60, -41.53, -72.83)     # ~78 km
    assert pb.es_urbana(ciudad) and not pb.es_urbana(costa)
    q_ciudad, q_costa = pb.consulta(ciudad, True), pb.consulta(costa, False)
    assert "tertiary" in q_ciudad and "suburb" in q_ciudad and "neighbourhood" not in q_ciudad
    assert "tertiary" not in q_costa and "coastline" in q_costa
    assert "(-41.92,-73.6,-41.53,-72.83)" in q_costa  # Overpass: sur, oeste, norte, este
