import json

import httpx
import pytest

from hif.services import mistral


@pytest.fixture
def fake_api(monkeypatch):
    """Reemplaza la red por un transporte que responde como la API de Mistral y guarda las peticiones."""
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key-1234567890")
    monkeypatch.delenv("MISTRAL_MODEL", raising=False)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "mistral-small-2503"}, {"id": "mistral-embed"}]})
        if request.url.path == "/v1/chat/completions":
            return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": "hola"}}]})
        if request.url.path == "/v1/embeddings":
            return httpx.Response(200, json={"data": [{"index": 1, "embedding": [2.0]}, {"index": 0, "embedding": [1.0]}]})
        return httpx.Response(404)

    monkeypatch.setattr(
        mistral, "client",
        lambda base, headers: httpx.Client(base_url=base, headers=headers, transport=httpx.MockTransport(handler)),
    )
    return requests


def test_ask_sends_model_system_and_key(fake_api):
    assert mistral.ask("¿qué es?", system="breve", json_mode=True) == "hola"
    req = fake_api[0]
    body = json.loads(req.content)
    assert req.headers["Authorization"] == "Bearer test-key-1234567890"
    assert body["model"] == "mistral-small-latest"
    assert body["messages"][0] == {"role": "system", "content": "breve"}
    assert body["response_format"] == {"type": "json_object"}


def test_embed_keeps_order(fake_api):
    assert mistral.embed(["a", "b"]) == [[1.0], [2.0]]


def test_check_ok(fake_api):
    result = mistral.check()
    assert result.status == "ok"
    assert "mistral-small-latest" in result.detail


def test_text_of_drops_thinking():
    content = [{"type": "thinking", "thinking": [{"type": "text", "text": "pienso"}]}, {"type": "text", "text": "42"}]
    assert mistral.text_of(content) == "42"
    assert mistral.text_of("hola") == "hola"
    assert mistral.text_of(None) == ""


def test_error_detail_free_mode():
    exc = mistral.ServiceError("mistral", 'HTTP 402: {"code":"2314"}', 402)
    assert "modo gratis" in mistral._error_detail(exc)
