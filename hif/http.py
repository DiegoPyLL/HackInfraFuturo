"""Cliente HTTP compartido y errores comunes de los servicios externos."""

from __future__ import annotations

from typing import Any

import httpx

USER_AGENT = "hif-prototype/0.1"
TIMEOUT = httpx.Timeout(60.0, connect=10.0)


class ServiceError(RuntimeError):
    """Un servicio respondió con error (HTTP o dentro del JSON)."""

    def __init__(self, service: str, message: str, status: int | None = None):
        super().__init__(f"[{service}] {message}")
        self.service = service
        self.status = status


def client(base_url: str, headers: dict[str, str] | None = None) -> httpx.Client:
    return httpx.Client(
        base_url=base_url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})},
        timeout=TIMEOUT,
        follow_redirects=True,
    )


def json_or_raise(service: str, resp: httpx.Response) -> Any:
    """JSON de la respuesta, o `ServiceError` si el código HTTP es de error."""
    if resp.is_error:
        raise ServiceError(service, f"HTTP {resp.status_code}: {resp.text[:300]}", resp.status_code)
    try:
        return resp.json()
    except ValueError as exc:
        raise ServiceError(service, f"respuesta no es JSON: {resp.text[:200]}", resp.status_code) from exc
