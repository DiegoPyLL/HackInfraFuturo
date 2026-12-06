"""Lo mismo que scripts/ensayo_lo_que_viene.py (issue #40), con el cliente de Starlette: sin puertos ni red.

Cada pregunta precalculada de data/lentes/<slug>/demo.json (y demo_mar.json de Calbuco) debe responder con su
texto, sus fuentes y el mapa de la lente, sin que el servidor intente salir a internet.
"""
import importlib.util
import json
import socket
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from chatbot import demo
from chatbot.servidor import crear_app

RAIZ = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ensayo_lo_que_viene", RAIZ / "scripts" / "ensayo_lo_que_viene.py")
ensayo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ensayo)

PREGUNTAS = ensayo.preguntas()


@pytest.fixture
def sin_red(monkeypatch):
    """Toda conexión o resolución de nombres fuera de la máquina falla y queda anotada."""
    intentos = []
    local = {"127.0.0.1", "::1", "localhost", "testserver", None, ""}
    getaddrinfo, connect = socket.getaddrinfo, socket.socket.connect

    def _getaddrinfo(host, *a, **k):
        if host not in local:
            intentos.append(host)
            raise socket.gaierror(-2, f"sin red: {host}")
        return getaddrinfo(host, *a, **k)

    def _connect(self, direccion):
        host = direccion[0] if isinstance(direccion, tuple) else direccion
        if self.family in (socket.AF_INET, socket.AF_INET6) and host not in local:
            intentos.append(host)
            raise OSError(f"sin red: {host}")
        return connect(self, direccion)

    monkeypatch.setattr(socket, "getaddrinfo", _getaddrinfo)
    monkeypatch.setattr(socket.socket, "connect", _connect)
    return intentos


@pytest.fixture
def cliente():
    return TestClient(crear_app(modo_demo=True))


def test_hay_preguntas_de_las_tres_lentes():
    assert {slug for slug, _, _ in PREGUNTAS} == {"estacion-central", "mejillones", "calbuco"}
    assert any(archivo == "demo_mar.json" for _, archivo, _ in PREGUNTAS)


@pytest.mark.parametrize("slug,archivo,entrada", PREGUNTAS,
                         ids=[f"{s}-{a}-{i}" for i, (s, a, _) in enumerate(PREGUNTAS)])
def test_pregunta_precalculada_sin_red(cliente, sin_red, slug, archivo, entrada):
    r = cliente.post("/api/preguntar", json={"pregunta": entrada["pregunta"], "perfil": "vecino", "lente": slug})
    assert r.status_code == 200
    geojson = cliente.get(f"/api/mapa/lente/{slug}")
    geojson_ok = geojson.status_code == 200 and len(json.loads(geojson.content)["features"]) > 0
    checks = ensayo.revisar(r.json(), entrada, slug, geojson_ok)
    assert all(checks.values()), checks
    assert sin_red == []


def test_la_comuna_nombrada_gana_a_la_lente_del_mapa(sin_red):
    r = demo.responder("¿Cómo está el aire en Mejillones?", "vecino", lente="calbuco")
    assert r["mapa"]["lente"] == "mejillones"


def test_sin_lente_ni_comuna_responde_la_ayuda(sin_red):
    r = demo.responder("¿Y el agua? ¿Quién la usa?", "vecino")
    assert "mapa" not in r and r["respuesta"]  # sin historial ni lente no adivina el lugar


def test_lente_invalida_se_ignora(cliente, sin_red):
    r = cliente.post("/api/preguntar", json={"pregunta": "¿Y el agua?", "lente": {"x": 1}})
    assert r.status_code == 200 and "mapa" not in r.json()


def test_capas_que_el_mapa_no_dibuja():
    entrada = {"mapa": "concesiones_acuicultura.geojson + solicitudes_acuicultura.geojson (filtrar salmonidos)"}
    capas = ensayo.capas_sin_dibujar("calbuco", entrada)
    assert all(c.endswith(".geojson") for c in capas) and "proyectos.geojson" not in capas
    assert ensayo.capas_sin_dibujar("calbuco", {"mapa": None}) == []


@pytest.mark.parametrize("pagina", ["/", "/calle"])
def test_la_pagina_no_carga_scripts_ni_estilos_de_internet(cliente, pagina):
    import re
    html = cliente.get(pagina).text
    externos = re.findall(r'<(?:script|link)[^>]+(?:src|href)="(https?://[^"]+)"', html)
    assert externos == []  # Leaflet va en /static/vendor/leaflet (sin red, el mapa igual dibuja los puntos)
    assert cliente.get("/static/vendor/leaflet/leaflet.js").status_code == 200
