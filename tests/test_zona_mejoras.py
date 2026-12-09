"""`/mejoras`: sugerencias para el equipo (hif/zona/mejoras.py) y su ruta. Sin red."""

import json
from pathlib import Path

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


def test_pedir_que_aprendamos_guarda_el_motivo_y_la_consulta(archivo):
    f = mejoras.guardar("Aprender a responder: «¿en qué calle de Las Condes hubo conejos?»", lugar="Las Condes",
                        pregunta="¿en qué calle de Las Condes hubo conejos?", motivo="sin_respuesta",
                        consulta="20261209-000338.930-14d562<script>")
    # el id real de la bitácora lleva un punto: se conserva; lo demás se limpia
    assert (f["motivo"], f["consulta"]) == ("sin_respuesta", "20261209-000338.930-14d562script")
    assert mejoras.guardar("otra idea", motivo="inventado")["motivo"] == "sugerencia"


def test_la_ruta_acepta_el_motivo_y_la_consulta(archivo):
    c = TestClient(api.app)
    r = c.post("/api/mejoras", json={"texto": "Aprender a responder: «calle de los conejos»", "pregunta": "calle de los conejos",
                                     "motivo": "sin_respuesta", "consulta": "abc123"})
    assert r.status_code == 200
    assert mejoras.listar()[0]["motivo"] == "sin_respuesta" and mejoras.listar()[0]["consulta"] == "abc123"


def test_las_preguntas_pendientes_quedan_documentadas_en_markdown(archivo, tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("ver_mejoras", Path(__file__).parents[1] / "scripts" / "ver_mejoras.py")
    ver = importlib.util.module_from_spec(spec); spec.loader.exec_module(ver)
    for consulta in ("a1", "a2"):
        mejoras.guardar("Aprender a responder", pregunta="¿En qué calle hubo conejos?", lugar="Las Condes",
                        motivo="sin_respuesta", consulta=consulta)
    mejoras.guardar("Aprender a responder", pregunta="¿Cuándo pasa el camión?", lugar="Ñuñoa", motivo="sin_respuesta")
    mejoras.guardar("más contraste")  # una sugerencia común no es una pregunta pendiente
    destino = tmp_path / "PENDIENTES.md"
    assert ver.escribir_pendientes(destino) == 0
    texto = destino.read_text(encoding="utf-8")
    assert "2 preguntas distintas" in texto and "3 pedidos" in texto
    assert texto.index("conejos") < texto.index("camión")  # la más pedida primero
    assert "`a2`, `a1`" in texto and "más contraste" not in texto  # la traza más nueva primero
