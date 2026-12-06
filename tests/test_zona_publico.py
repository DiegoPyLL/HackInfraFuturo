"""Modo público (hif/zona/publico.py): solo lo precargado, sin servicios pagados y con tope por IP."""

from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from hif.zona import api, investigar, llm, paginas, publico, recolectar, voz
from hif.zona.tipos import Lugar


@pytest.fixture
def con_llaves(monkeypatch):
    """Como si el servidor tuviera todas las llaves pagadas en el entorno."""
    for nombre in ("MISTRAL_API_KEY", "FIRECRAWL_API_KEY", "ELEVENLABS_API_KEY", "ELEVENLABS_AGENT_ID"):
        monkeypatch.setenv(nombre, "llave-de-prueba")
    monkeypatch.delenv("ZONA_FIRECRAWL", raising=False)


@pytest.fixture
def modo_publico(monkeypatch):
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    publico.reiniciar()
    yield
    publico.reiniciar()


def test_sin_la_variable_el_modo_esta_apagado(monkeypatch):
    monkeypatch.delenv("ZONA_PUBLICO", raising=False)
    assert publico.activo() is False


def test_en_modo_publico_no_hay_servicios_pagados_aunque_esten_las_llaves(con_llaves, modo_publico):
    assert not llm.disponible()
    assert not paginas.disponible()
    assert not voz.disponible() and not voz.puede_narrar()


def test_sin_modo_publico_las_llaves_encienden_los_servicios(con_llaves, monkeypatch):
    monkeypatch.delenv("ZONA_PUBLICO", raising=False)
    assert llm.disponible() and paginas.disponible() and voz.disponible() and voz.puede_narrar()


def test_un_lugar_sin_precarga_pide_otro_y_no_investiga(modo_publico, solo_precargas_base, monkeypatch):
    # Punta Arenas queda lejos de las precargas de la demo (fixture solo_precargas_base)
    monkeypatch.setattr(recolectar, "geocodificar",
                        lambda *_: Lugar("Punta Arenas", -53.16, -70.91, "Punta Arenas", alcance="comuna"))
    monkeypatch.setattr(recolectar, "RECOLECTORES", ())
    eventos = list(investigar.investigar("¿Qué van a construir?", "Punta Arenas", "vivo_aqui"))
    assert [e["evento"] for e in eventos][-2:] == ["aclaracion", "fin"]
    aclaracion = eventos[-2]
    assert aclaracion["campo"] == "lugar" and aclaracion["bloquea"] is True
    assert aclaracion["pregunta"] == publico.FUERA_DE_PRECARGAS and aclaracion["opciones"]
    assert not any(e["evento"] in ("lugar", "ficha") for e in eventos)


def test_un_lugar_precargado_si_se_investiga(modo_publico, monkeypatch):
    monkeypatch.setattr(recolectar, "geocodificar",
                        lambda *_: Lugar("Calbuco", -41.77, -73.13, "Calbuco", alcance="comuna"))
    monkeypatch.setattr(recolectar, "RECOLECTORES", ())
    eventos = list(investigar.investigar("¿Qué proyectos vienen al mar?", "Calbuco", "trabajo_aqui"))
    tipos = [e["evento"] for e in eventos]
    assert "ficha" in tipos and tipos[-1] == "fin"
    respuesta = next(e for e in eventos if e["evento"] == "respuesta")
    assert respuesta["disponible"] is False  # sin IA en el sitio público: ficha sí, explicación no


def test_tope_por_ip(modo_publico, monkeypatch):
    monkeypatch.setenv("ZONA_TOPE_IP", "2")
    assert publico.permitir("1.1.1.1", 0) and publico.permitir("1.1.1.1", 1)
    assert not publico.permitir("1.1.1.1", 2)
    assert publico.permitir("2.2.2.2", 2)  # otra IP tiene su propio cupo
    assert publico.permitir("1.1.1.1", 2 + publico.VENTANA_S)  # pasada la ventana, vuelve el cupo


def test_api_responde_429_al_pasar_el_tope(modo_publico, monkeypatch):
    monkeypatch.setenv("ZONA_TOPE_IP", "1")
    monkeypatch.setattr(api.investigar, "investigar", lambda *a, **k: iter([{"evento": "fin", "segundos": 0}]))
    cliente = TestClient(api.app)
    cabecera = {"x-forwarded-for": "9.9.9.9, 10.0.0.1"}
    assert cliente.post("/api/investigar", json={"pregunta": "¿Qué viene?", "lugar": "Calbuco"},
                        headers=cabecera).status_code == 200
    r = cliente.post("/api/investigar", json={"pregunta": "¿Qué viene?", "lugar": "Calbuco"}, headers=cabecera)
    assert r.status_code == 429 and r.json()["error"] == publico.DEMASIADAS


def test_api_no_guarda_mensajes_ni_hallazgos(modo_publico, monkeypatch):
    from hif import calle
    monkeypatch.setattr(calle, "procesar_reporte", lambda **_: pytest.fail("no debía guardar"))
    cliente = TestClient(api.app)
    assert cliente.post("/api/mensaje", json={"texto": "hola vecinos"}).status_code == 403
    h = cliente.post("/api/hallazgo", json={"tipo": "basural", "descripcion": "microbasural en la esquina",
                                            "guardar": True}).json()
    assert h["error_guardar"] == publico.SIN_GUARDAR and "guardado" not in h


def test_salud_dice_si_es_publico(modo_publico):
    assert TestClient(api.app).get("/api/salud").json()["publico"] is True


def test_titulares_personas_naturales_salen_sin_nombre():
    datos = {"proyectos": [{"titular": "SOTO GALLARDO, VICTOR ANSELMO", "nombre": "Centro de cultivo"},
                           {"titular": "GRANJA MARINA CHAUQUEAR LTDA."},
                           {"properties": {"TITULAR": "Sindicato Río La Máquina"}}]}
    limpio = publico.anonimizar(datos)
    assert limpio["proyectos"][0] == {"titular": "titular persona natural", "nombre": "Centro de cultivo"}
    assert limpio["proyectos"][1]["titular"] == "GRANJA MARINA CHAUQUEAR LTDA."
    assert limpio["proyectos"][2]["properties"]["TITULAR"] == "Sindicato Río La Máquina"
    assert datos["proyectos"][0]["titular"] == "SOTO GALLARDO, VICTOR ANSELMO"  # no toca el original


def test_api_publica_no_entrega_nombres_de_personas(modo_publico, monkeypatch):
    monkeypatch.setattr(api.investigar, "investigar", lambda *a, **k: iter([
        {"evento": "proyectos", "items": [{"titular": "HUANEL VARGAS, MARIA HORTENSIA"}]}]))
    r = TestClient(api.app).post("/api/investigar", json={"pregunta": "¿Qué viene?", "lugar": "Calbuco"})
    assert "HUANEL" not in r.text and "titular persona natural" in r.text
