"""Claude (Anthropic): el cerebro del agente.

Usa el SDK oficial. Las credenciales se resuelven solas: primero
`ANTHROPIC_API_KEY` (de `.env`, cargado por `hif.config`), después
`ANTHROPIC_AUTH_TOKEN` y al final un perfil de `ant auth login`.
"""

from __future__ import annotations

from typing import Any

import anthropic

from hif import config  # noqa: F401  (carga .env antes de crear el cliente)
from hif.services.base import CheckResult

MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"

_client: anthropic.Anthropic | None = None


class RefusalError(RuntimeError):
    """El modelo (y su fallback) rechazó la solicitud."""


def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def ask(prompt: str, *, system: str | None = None, effort: str = "medium", max_tokens: int = 16000) -> str:
    """Una pregunta, una respuesta en texto. Es la base sobre la que se armará el agente.

    Usa thinking adaptativo y fallback del lado del servidor si el modelo rechaza la solicitud.
    """
    params: dict[str, Any] = {
        "model": MODEL,
        "max_tokens": max_tokens,
        "thinking": {"type": "adaptive"},
        "output_config": {"effort": effort},
        "betas": [FALLBACK_BETA],
        "fallbacks": "default",
        "messages": [{"role": "user", "content": prompt}],
    }
    if system:
        params["system"] = system
    response = client().beta.messages.create(**params)
    if response.stop_reason == "refusal":
        details = response.stop_details
        category = details.category if details else None
        raise RefusalError(f"rechazado (categoría: {category})")
    return "".join(block.text for block in response.content if block.type == "text")


def _no_credentials(exc: Exception) -> bool:
    return isinstance(exc, TypeError) and "authentication" in str(exc)


def check() -> CheckResult:
    """Valida credenciales y acceso al modelo con `models.retrieve` (no gasta tokens)."""
    try:
        model = client().models.retrieve(MODEL)
    except anthropic.AuthenticationError:
        return CheckResult("error", detail="llave inválida o revocada")
    except anthropic.PermissionDeniedError:
        return CheckResult("error", detail="la llave no tiene permisos")
    except anthropic.NotFoundError:
        return CheckResult("error", detail=f"la cuenta no tiene acceso a {MODEL}")
    except anthropic.RateLimitError:
        return CheckResult("error", detail="rate limit; reintenta en un rato")
    except anthropic.APIStatusError as exc:
        return CheckResult("error", detail=f"HTTP {exc.status_code}: {exc.message}")
    except anthropic.APIConnectionError:
        return CheckResult("error", detail="sin conexión con la API")
    except TypeError as exc:
        if _no_credentials(exc):
            return CheckResult("missing", detail="ANTHROPIC_API_KEY (o `ant auth login`)")
        raise
    return CheckResult("ok", detail=f"{model.display_name} disponible")


def fetch() -> dict[str, Any]:
    """Modelos disponibles para la cuenta."""
    models = [
        {"id": m.id, "display_name": m.display_name, "max_input_tokens": getattr(m, "max_input_tokens", None)}
        for m in client().models.list()
    ]
    return {"default_model": MODEL, "models": models}
