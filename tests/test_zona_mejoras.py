"""`/mejoras`: sugerencias para el equipo (hif/zona/mejoras.py) y su ruta. Sin red."""

import json

import pytest
from starlette.testclient import TestClient

from hif.zona import api, mejoras


@pytest.fixture(autouse=True)
def archivo(tmp_path, monkeypatch):
    monkeypatch.setenv("MEJORAS_ARCHIVO", str(tmp_path / "mejoras.jsonl"))
    monkeypatch.delenv("ZONA_PUBLICO", raising=False)
    return tmp_path / "mejoras.jsonl"


def test_guardar_quita_datos_personales_y_guarda_el_contexto(archivo):
    f = mejoras.guardar("  que se pueda   descargar el mapa; escríbanme a ana@correo.cl o al 912345678, soy don Juan Pérez ",
                        lugar="Vitacura", pregunta="¿Qué pasó con el agua?", pantalla="chat")
    assert f["texto"].startswith("que se pueda descargar el mapa;") and "ana@correo.cl" not in f["texto"]
    assert "912345678" not in f["texto"] and "Juan Pérez" not in f["texto"]
    assert (f["lugar"], f["pregunta"], f["estado"]) == ("Vitacura", "¿Qué pasó con el agua?", "nueva")
    guardada = json.loads(archivo.read_text(encoding="utf-8").splitlines()[0])
    assert guardada == f and "ip" not in guardada


def test_una_sugerencia_vacia_no_se_guarda(archivo):
    with pytest.raises(mejoras.MejoraInvalida):
        mejoras.guardar(" ok ")
    assert not archivo.exists()


def test_listar_la_mas_nueva_primero_y_salta_lineas_danadas(archivo):
    mejoras.guardar("primera idea")
    with archivo.open("a", encoding="utf-8") as f:
        f.write("{esto no es json\n")
    mejoras.guardar("segunda idea")
    assert [x["texto"] for x in mejoras.listar()] == ["segunda idea", "primera idea"]


def test_ruta_guardar_y_listar(monkeypatch):
    c = TestClient(api.app)
    r = c.post("/api/mejoras", json={"texto": "más contraste en el mapa", "lugar": "Ñuñoa"})
    assert r.status_code == 200 and r.json()["guardada"] is True
    assert c.post("/api/mejoras", json={"texto": ""}).status_code == 400
    assert c.post("/api/mejoras", content=b"no").status_code == 400
    assert c.get("/api/mejoras").json()["mejoras"][0]["texto"] == "más contraste en el mapa"
    # en el sitio público se pueden dejar, pero no leer
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    assert c.post("/api/mejoras", json={"texto": "otra idea más"}).status_code == 200
    assert c.get("/api/mejoras").status_code == 403
