"""Servidor del chatbot en modo demo: rutas, validación y forma de la respuesta (sin llaves ni red)."""

from starlette.testclient import TestClient

from chatbot.servidor import crear_app


def cliente():
    return TestClient(crear_app(modo_demo=True))


def test_portada_y_estaticos():
    c = cliente()
    assert c.get("/").status_code == 200
    assert "Hola, Chile" in c.get("/").text
    for f in ("estilo.css", "app.js", "mapa.js", "marca/volutus.svg", "marca/Geist-Regular.otf"):
        assert c.get(f"/static/{f}").status_code == 200


def test_pregunta_con_ficha():
    r = cliente().post("/api/preguntar", json={"pregunta": "¿Pueden construir 30 pisos en Estación Central?",
                                               "perfil": "vecino"})
    assert r.status_code == 200
    d = r.json()
    assert d["respuesta"] and d["citas"][0]["texto"]
    assert {"mapa", "ficha", "accion", "fuentes", "advertencias"} <= d.keys()


def test_validacion():
    c = cliente()
    assert c.post("/api/preguntar", json={"pregunta": "  "}).status_code == 400
    assert c.post("/api/preguntar", json={"pregunta": "x" * 2001}).status_code == 400
    assert c.post("/api/preguntar", content=b"no es json").status_code == 400
