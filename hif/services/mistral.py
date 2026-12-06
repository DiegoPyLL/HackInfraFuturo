"""Mistral AI: modelos de lenguaje y embeddings.

API nativa: `https://api.mistral.ai/v1`, `Authorization: Bearer <llave>`. Basta httpx; no hace falta el SDK
`mistralai`. Toda la mecánica (planes, límites, errores, razonamiento, JSON) está en docs/mistral/como-funciona.md
y los modelos con su precio en docs/mistral/modelos.md.
"""

from __future__ import annotations

from typing import Any

import httpx

from hif import config
from hif.http import ServiceError, client, json_or_raise
from hif.services.base import CheckResult

BASE_URL = "https://api.mistral.ai/v1"
EMBED_MODEL = "mistral-embed"


def _http() -> httpx.Client:
    return client(BASE_URL, {"Authorization": f"Bearer {config.get('mistral')['MISTRAL_API_KEY']}"})


def default_model() -> str:
    return config.value("MISTRAL_MODEL")


def chat(messages: list[dict[str, Any]], *, model: str | None = None, **options: Any) -> dict[str, Any]:
    """`POST /chat/completions` tal cual. `options`: temperature, max_tokens, response_format, tools…"""
    body = {"model": model or default_model(), "messages": messages, **options}
    with _http() as h:
        return json_or_raise("mistral", h.post("/chat/completions", json=body))


def ask(
    prompt: str,
    *,
    system: str | None = None,
    model: str | None = None,
    json_mode: bool = False,
    max_tokens: int = 4000,
    **options: Any,
) -> str:
    """Una pregunta, una respuesta en texto (sin el razonamiento).

    Con `json_mode=True` el modelo responde un objeto JSON válido; igual hay que pedirle JSON en el prompt,
    o puede quedarse emitiendo espacios. `reasoning_effort` ("none", "high"…) va en `options`.
    """
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    if json_mode:
        options["response_format"] = {"type": "json_object"}
    data = chat(messages, model=model, max_tokens=max_tokens, **options)
    choice = data["choices"][0]
    if choice.get("finish_reason") == "error":
        raise ServiceError("mistral", f"el modelo terminó con error: {choice}")
    return text_of(choice["message"].get("content"))


def text_of(content: str | list[dict[str, Any]] | None) -> str:
    """Texto de la respuesta. Con razonamiento, `content` es una lista de bloques `thinking` y `text`:
    se devuelven solo los `text`."""
    if isinstance(content, list):
        return "".join(c.get("text", "") for c in content if c.get("type") == "text")
    return content or ""


def embed(texts: list[str], *, model: str = EMBED_MODEL) -> list[list[float]]:
    """Un vector por texto, en el mismo orden."""
    with _http() as h:
        data = json_or_raise("mistral", h.post("/embeddings", json={"model": model, "input": texts}))
    return [item["embedding"] for item in sorted(data["data"], key=lambda d: d["index"])]


def models() -> list[dict[str, Any]]:
    with _http() as h:
        return json_or_raise("mistral", h.get("/models"))["data"]


def _error_detail(exc: ServiceError) -> str:
    """Explica los errores frecuentes con el `code` de Mistral (docs/mistral/como-funciona.md, «Errores»)."""
    text = str(exc)
    if exc.status == 401:
        return "llave inválida, vencida o revocada"
    if exc.status == 402:
        if "2314" in text:
            return "la cuenta está en modo gratis, que no incluye API: activa pay-as-you-go con créditos"
        if "2308" in text:
            return "sin créditos: recarga el saldo"
        return f"bloqueo de facturación: {text[:200]}"
    if exc.status == 429:
        if "3505" in text or "3801" in text:
            return "el modelo está sin capacidad; reintenta o usa otro"
        return "rate limit; reintenta en un rato (si persiste, el plan tiene límite 0)"
    return text[:300]


def check() -> CheckResult:
    """Valida llave, facturación y modelo con una respuesta de 1 token.

    `GET /models` no basta: en modo gratis responde bien, pero el chat falla con 402 (código 2314).
    La llamada cuesta del orden de USD 0,000003.
    """
    model = default_model()
    try:
        chat([{"role": "user", "content": "ok"}], model=model, max_tokens=1)
    except ServiceError as exc:
        return CheckResult("error", detail=_error_detail(exc))
    return CheckResult("ok", detail=f"{model} responde")


def fetch() -> dict[str, Any]:
    """Modelos disponibles para la cuenta."""
    return {
        "default_model": default_model(),
        "models": [{"id": m["id"], "max_context_length": m.get("max_context_length")} for m in models()],
    }
