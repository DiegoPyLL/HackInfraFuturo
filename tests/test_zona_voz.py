"""Agente de ElevenLabs del globo (hif/zona/voz.py), hallazgos (hif/zona/hallazgos.py) y sus rutas. Sin red."""

import pytest
from starlette.testclient import TestClient

from hif.zona import api, hallazgos, voz


@pytest.fixture
def sin_llaves(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "")
    monkeypatch.setenv("ELEVENLABS_AGENT_ID", "")


def test_config_del_agente_voz_modelo_y_herramientas():
    c = voz.config_agente()
    tts = c["conversation_config"]["tts"]
    assert tts == {"voice_id": "a7NxsR5B1mpwgpVa10g3", "model_id": "eleven_v4"}
    agente = c["conversation_config"]["agent"]
    assert agente["language"] == "es"
    assert agente["first_message"] == voz.PRIMER_MENSAJE == "¡Hola! Soy AnIA, ¿en qué te puedo ayudar?"
    nombres = {t["name"]: t for t in agente["prompt"]["tools"]}
    assert set(nombres) == {"anotar_hallazgo", "investigar"}
    assert all(t["type"] == "client" and t["expects_response"] for t in nombres.values())
    assert nombres["investigar"]["response_timeout_secs"] <= 120  # el máximo que acepta ElevenLabs
    assert set(nombres["anotar_hallazgo"]["parameters"]["properties"]["tipo"]["enum"]) == set(hallazgos.TIPOS)
    assert "anotar_hallazgo" in agente["prompt"]["prompt"]
    # la pantalla abre en solo texto: el agente tiene que permitir sobrescribirlo
    assert c["platform_settings"]["overrides"]["conversation_config_override"]["conversation"]["text_only"] is True
    assert c["platform_settings"]["privacy"]["record_voice"] is False
    # otra voz para el agente (si la pedida no está en «Mis voces»); la narración no cambia de voz
    assert voz.config_agente("otra")["conversation_config"]["tts"]["voice_id"] == "otra"


def test_hallazgo_servidumbre_con_borrador_y_sin_datos_personales():
    h = hallazgos.hallazgo("servidumbre", "La escritura dice que hay una servidumbre de paso. Mi RUT es 12.345.678-9",
                           comuna="Mejillones")
    assert h["tipo"] == "servidumbre" and "no está verificado" in h["aviso"]
    assert "Conservador de Bienes Raíces de Mejillones" == h["accion"]["destinatario"]
    assert "12.345.678-9" not in h["descripcion"] and "[RUT]" in h["accion"]["borrador"]


def test_hallazgo_tipo_desconocido_queda_como_otro():
    h = hallazgos.hallazgo("ovnis", "luces raras")
    assert h["tipo"] == "otro" and "[comuna]" in h["accion"]["destinatario"]


def test_narracion_solo_admite_tonos_conocidos():
    t = voz.texto_narrado([{"tono": "serio", "texto": "Hay 12 sanciones."},
                           {"tono": "[whisper] inventado", "texto": "Texto con [shout] etiqueta"},
                           {"tono": "cercano", "texto": "  "}])
    assert t == "[serious] Hay 12 sanciones. [calm] Texto con (shout) etiqueta"


def test_narracion_larga_se_corta_entre_frases():
    frases = [{"tono": "calma", "texto": "Primera frase."}] + [{"tono": "serio", "texto": "x" * 600}] * 3
    t = voz.texto_narrado(frases)
    assert t.startswith("[calm] Primera frase.") and len(t) <= voz.MAX_NARRACION
    assert t.endswith("x") and t.count("[serious]") == 2  # la tercera no cabe y no entra cortada


def test_rutas_de_voz_sin_llaves(sin_llaves):
    c = TestClient(api.app)
    salud = c.get("/api/salud").json()
    assert salud["voz"] is False
    assert salud["agente"] == {"nombre": "AnIA", "saludo": voz.PRIMER_MENSAJE}  # la pantalla abre con este saludo
    assert c.get("/api/voz/sesion").status_code == 503
    assert c.post("/api/voz/leer", json={"frases": [{"tono": "calma", "texto": "hola"}]}).status_code == 503


def test_ruta_hallazgo():
    c = TestClient(api.app)
    r = c.post("/api/hallazgo", json={"tipo": "contaminacion", "descripcion": "La pesquera bota olor de noche",
                                      "lugar": "Mejillones"})
    assert r.status_code == 200
    assert r.json()["accion"]["destinatario"].startswith("Superintendencia del Medio Ambiente")
    assert "guardado" not in r.json()  # no se guarda nada si la persona no lo pide
    assert c.post("/api/hallazgo", json={"tipo": "aire"}).status_code == 400
