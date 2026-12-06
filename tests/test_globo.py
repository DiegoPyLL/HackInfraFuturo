"""Globo 3D de Diego dentro del chat (chatbot/globo.py): rutas en /globo y el botón en Mejillones."""

from starlette.testclient import TestClient

from chatbot import globo
from chatbot.servidor import crear_app


def cliente():
    return TestClient(crear_app(modo_demo=True))


def test_api_del_agente_de_zonas_en_globo():
    c = cliente()
    r = c.get("/globo/api/salud")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert c.get("/globo/api/mapa/config").status_code == 200
    # la API del chat sigue en su lugar, sin chocar con la del dashboard
    assert c.get("/api/estado").json()["ok"] is True


def test_globo_compilado_o_instrucciones():
    r = cliente().get("/globo/")
    if globo.compilado():
        assert r.status_code == 200 and "/globo/assets/" in r.text
    else:
        assert r.status_code == 503 and "build:globo" in r.text


def test_boton_solo_en_mejillones():
    c = cliente()
    mej = c.post("/api/preguntar", json={"pregunta": "Vivo en Mejillones, ¿qué proyectos vienen?", "perfil": "vecino"}).json()
    [e] = mej["enlaces"]
    assert "afectación del aire" in e["titulo"]
    assert "lugar=Mejillones" in e["url"] and "lente=industria" in e["url"]
    assert e["url"].startswith("/globo/" if globo.compilado() else globo.DESARROLLO)
    cal = c.post("/api/preguntar", json={"pregunta": "¿Qué le hacen las salmoneras al mar de Calbuco?",
                                         "perfil": "vecino"}).json()
    assert "enlaces" not in cal


def test_con_enlaces_no_pisa_enlaces_previos():
    r = globo.con_enlaces("Mejillones", {"respuesta": "x", "enlaces": [{"titulo": "otro", "url": "/x"}]})
    assert [e["titulo"] for e in r["enlaces"]] == ["otro", "Ver la afectación del aire en 3D"]
