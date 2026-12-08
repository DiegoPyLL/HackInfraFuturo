"""Respaldo para redactar: si Mistral no responde, json_chat usa Gemini (hif/zona/llm.py). Sin red."""

import pytest

from hif.http import ServiceError
from hif.services import mistral
from hif.zona import llm


@pytest.fixture(autouse=True)
def limpio(monkeypatch):
    monkeypatch.setattr(llm, "_mistral_caido", "")
    monkeypatch.setenv("MISTRAL_API_KEY", "m-llave")
    monkeypatch.setenv("GOOGLE_API_KEY", "g-llave")
    monkeypatch.delenv("ZONA_PUBLICO", raising=False)
    monkeypatch.setattr(llm, "_esperar", lambda s: None)


def respuesta(texto, usage=None):
    return {"choices": [{"message": {"content": texto}, "finish_reason": "stop"}],
            "usage": usage or {"prompt_tokens": 10, "completion_tokens": 3}}


def test_con_mistral_no_se_toca_gemini(monkeypatch):
    monkeypatch.setattr(mistral, "chat", lambda *a, **k: respuesta('{"a": 1}'))
    monkeypatch.setattr(llm, "_gemini", lambda *a: pytest.fail("no debía llamar a Gemini"))
    assert llm.json_chat("s", "u") == {"a": 1}


def test_mistral_sin_plan_pasa_a_gemini_y_no_vuelve_a_intentar(monkeypatch):
    llamadas = []

    def chat(*a, **k):
        llamadas.append("mistral")
        raise ServiceError("mistral", "HTTP 402: billing_no_api_budget_configured", 402)

    monkeypatch.setattr(mistral, "chat", chat)
    monkeypatch.setattr(llm, "_gemini", lambda mensajes, max_tokens: respuesta('{"respuesta": "ok"}'))
    uso = llm.Uso()
    assert llm.json_chat("s", "u", uso=uso, nombre="explicar") == {"respuesta": "ok"}
    assert uso.llamadas == ["explicar (gemini)"] and uso.entrada == 10
    assert llm.json_chat("s", "u") == {"respuesta": "ok"}
    assert llamadas == ["mistral"]  # la segunda va directo a Gemini


def test_un_429_de_mistral_usa_gemini_esa_vez_pero_no_lo_marca_caido(monkeypatch):
    monkeypatch.setattr(mistral, "chat", lambda *a, **k: (_ for _ in ()).throw(ServiceError("mistral", "HTTP 429", 429)))
    monkeypatch.setattr(llm, "_gemini", lambda mensajes, max_tokens: respuesta('{"x": 2}'))
    assert llm.json_chat("s", "u") == {"x": 2} and llm._mistral_caido == ""


def test_sin_llave_de_mistral_redacta_con_gemini(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "")
    monkeypatch.setattr(llm, "_gemini", lambda mensajes, max_tokens: respuesta('{"x": 3}'))
    assert llm.disponible() and not llm.busqueda_web_disponible()
    assert llm.json_chat("s", "u") == {"x": 3}


def test_sin_respaldo_el_error_de_mistral_llega_tal_cual(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setattr(mistral, "chat", lambda *a, **k: (_ for _ in ()).throw(ServiceError("mistral", "HTTP 402", 402)))
    with pytest.raises(ServiceError):
        llm.json_chat("s", "u")


def test_en_el_sitio_publico_no_hay_ia_aunque_esten_las_llaves(monkeypatch):
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    assert not llm.disponible() and not llm.busqueda_web_disponible()


def test_gemini_se_pide_en_json_y_sin_razonamiento(monkeypatch):
    enviado = {}

    class Cliente:
        timeout = 0

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def post(self, ruta, json):
            enviado.update(ruta=ruta, **json)

            class R:
                is_error, status_code, text = False, 200, ""

                def json(self):
                    return respuesta('{"ok": true}')
            return R()

    import hif.http
    monkeypatch.setattr(hif.http, "client", lambda base, headers: Cliente())
    llm._gemini([{"role": "user", "content": "hola"}], 300)
    assert enviado["ruta"] == "/chat/completions" and enviado["model"] == llm.MODELO_RESPALDO
    assert enviado["response_format"] == {"type": "json_object"} and enviado["reasoning_effort"] == "none"
