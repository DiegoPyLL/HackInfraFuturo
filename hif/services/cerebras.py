"""Cerebras Inference: modelos abiertos (gpt-oss-120b, qwen-3.8-27b) servidos muy rápido, con *tool calling*.

API con el formato de OpenAI: `https://api.cerebras.ai/v1`, `Authorization: Bearer <llave>`. Basta httpx.
Lo usa el agente investigador (hif/zona/cerebros.py) cuando no hay Claude.

Lo que conviene saber (documentación de Cerebras, leída el 7 de diciembre de 2026):
- **No hay plan gratis permanente.** La cuenta nueva recibe US$ 5 de crédito al agregar un medio de pago verificado,
  y vencen a los 30 días. Sin medio de pago la API no responde.
- En esa prueba, `gpt-oss-120b` admite 5 consultas por minuto y 1 millón de tokens al día; `qwen-3.8-27b`, 300 por
  minuto sin tope diario. El contexto es de unos 65 mil tokens (131 mil pagando) y la salida de hasta 32 mil.
- Precio: gpt-oss-120b US$ 0,35 / 0,75 por millón de tokens (entrada / salida); qwen-3.8-27b US$ 0,99 / 1,49.
"""

from __future__ import annotations

from typing import Any

import httpx

from hif import config
from hif.http import ServiceError, client, json_or_raise
from hif.services.base import CheckResult

BASE_URL = "https://api.cerebras.ai/v1"


def _http() -> httpx.Client:
    return client(BASE_URL, {"Authorization": f"Bearer {config.get('cerebras')['CEREBRAS_API_KEY']}"})


def default_model() -> str:
    return config.value("CEREBRAS_MODEL")


def chat(messages: list[dict[str, Any]], *, model: str | None = None, **options: Any) -> dict[str, Any]:
    """`POST /chat/completions` tal cual. `options`: max_completion_tokens, tools, tool_choice, reasoning_effort…"""
    body = {"model": model or default_model(), "messages": messages, **options}
    with _http() as h:
        h.timeout = 120.0
        return json_or_raise("cerebras", h.post("/chat/completions", json=body))


def models() -> list[dict[str, Any]]:
    with _http() as h:
        return json_or_raise("cerebras", h.get("/models")).get("data") or []


def check() -> CheckResult:
    """Valida la llave y el medio de pago con una respuesta de pocos tokens (cuesta menos de US$ 0,00001)."""
    model = default_model()
    try:
        chat([{"role": "user", "content": "ok"}], model=model, max_completion_tokens=16)
    except ServiceError as exc:
        detalle = {401: "llave inválida o revocada", 402: "sin crédito o sin medio de pago verificado",
                   403: "la cuenta no tiene acceso (falta el medio de pago)",
                   429: "límite de consultas; reintenta en un minuto"}.get(exc.status or 0, str(exc)[:300])
        return CheckResult("error", detail=detalle)
    return CheckResult("ok", detail=f"{model} responde")


def fetch() -> dict[str, Any]:
    return {"default_model": default_model(), "models": [m.get("id") for m in models()]}
