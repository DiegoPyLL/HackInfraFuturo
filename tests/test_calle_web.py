"""Página y rutas de la capa Calle en el chatbot (modo demo, sin llaves ni red)."""

import pytest
from starlette.testclient import TestClient

from chatbot.servidor import crear_app
from hif import calle


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setattr(calle, "REPORTES", tmp_path / "reportes.jsonl")
    return TestClient(crear_app(modo_demo=True))


def test_pagina(c):
    assert c.get("/calle").status_code == 200
    assert c.get("/static/calle.js").status_code == 200
    assert 'href="/calle"' in c.get("/").text


def test_proyectos(c):
    for lente in ("ciudad", "industria", "mar"):
        ps = c.get(f"/api/proyectos?lente={lente}").json()["proyectos"]
        assert ps and all(p["lente"] == lente for p in ps)
    cerca = c.get("/api/proyectos?lat=-41.78&lon=-73.158&radio_m=3000&limite=10").json()["proyectos"]
    assert len(cerca) == 10 and all(p["lente"] == "mar" and not p["ejemplo"] for p in cerca)
    assert len(c.get("/api/proyectos?limite=999999").json()["proyectos"]) <= 300  # tope por respuesta
    assert c.get("/api/proyectos?lente=luna").status_code == 400


def test_reporte_con_audio_en_demo(c, tmp_path):
    p = c.get("/api/proyectos?lente=ciudad").json()["proyectos"][0]
    r = c.post("/api/reportes", files={"audio": ("r.webm", b"\x1aE\xdf\xa3", "audio/webm")},
               data={"proyecto": p["id"]})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["ejemplo"] and d["proyecto"]["id"] == p["id"] and d["lente"] == "ciudad"
    assert d["texto"].startswith("Ejemplo")  # transcripción de ejemplo: no se llamó a ElevenLabs
    assert list(tmp_path.iterdir()) == [tmp_path / "reportes.jsonl"]  # el audio no quedó en disco

    listado = c.get(f"/api/reportes?proyecto={p['id']}").json()
    assert listado["total"] == 1 and listado["reportes"][0]["id"] == d["id"] and listado["aviso"]


def test_validacion(c):
    assert c.post("/api/reportes", data={"texto": "hola"}).status_code == 400  # sin ubicación
    assert c.post("/api/reportes", data={"lat": "x", "lon": "y", "texto": "hola"}).status_code == 400
    assert c.post("/api/reportes", data={"lat": "-33.4", "lon": "-70.6", "texto": "hola",
                                         "lente": "luna"}).status_code == 400
    assert c.get("/api/reportes?lente=luna").status_code == 400
