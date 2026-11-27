"""Payku: pasarela de pagos (track de sponsor). Usa sandbox salvo que `PAYKU_ENV=production`.

Autenticación: `Authorization: Bearer <token público>` en cada request. Las
operaciones de suscripción, anulación y mall también exigen el header `Sign`,
un HMAC-SHA256 calculado con el token privado (ver `sign`).

Ojo: Payku responde HTTP 200 incluso cuando falla. Siempre hay que revisar
`status` y `message_error` en el JSON; `_payload` lo hace.

Docs: https://docs.payku.com/cl/introduction/ · Markdown para IA: docs/vendor/payku/
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Any
from urllib.parse import quote, urlencode

import httpx

from hif import config
from hif.http import ServiceError, client
from hif.services.base import CheckResult

BASE_URLS = {"sandbox": "https://des.payku.cl", "production": "https://app.payku.cl"}

# Medios de pago (campo `payment` al crear una transacción).
PAYMENT_WEBPAY = 1
PAYMENT_ALL = 99


def sign(path: str, data: dict[str, Any], private_token: str) -> str:
    """Firma `Sign` de Payku: HMAC-SHA256 de `urlencode(path) & k1=v1&k2=v2…`.

    Las claves van en orden alfabético y los valores que son dict o list se excluyen
    (igual que los ejemplos oficiales en PHP y JS).
    """
    flat = {k: v for k, v in sorted(data.items()) if not isinstance(v, (dict, list))}
    message = quote(path, safe="") + "&" + urlencode(flat)
    return hmac.new(private_token.encode(), message.encode(), hashlib.sha256).hexdigest()


def environment() -> str:
    env = config.value("PAYKU_ENV").lower()
    if env not in BASE_URLS:
        raise ServiceError("payku", f"PAYKU_ENV debe ser sandbox o production, no {env!r}")
    return env


def _http() -> httpx.Client:
    creds = config.get("payku")
    return client(BASE_URLS[environment()], {"Authorization": f"Bearer {creds['PAYKU_PUBLIC_TOKEN']}"})


def _payload(resp: httpx.Response) -> Any:
    try:
        data = resp.json()
    except ValueError as exc:
        raise ServiceError("payku", f"HTTP {resp.status_code}, respuesta no JSON: {resp.text[:200]}", resp.status_code) from exc
    if isinstance(data, dict) and (data.get("status") == "failed" or "message_error" in data):
        message = data.get("message_error") or data.get("message") or data
        raise ServiceError("payku", f"{data.get('type', 'failed')}: {message}", resp.status_code)
    if resp.is_error:
        raise ServiceError("payku", f"HTTP {resp.status_code}: {resp.text[:300]}", resp.status_code)
    return data


def payment_methods(currency: str = "clp") -> list[dict[str, Any]]:
    with _http() as h:
        return _payload(h.get("/api/paymentmethods", params={"currency": currency})).get("payment_methods", [])


def banks(currency: str = "clp") -> Any:
    with _http() as h:
        return _payload(h.get("/api/banks", params={"currency": currency}))


def create_transaction(
    *,
    email: str,
    order: str,
    subject: str,
    amount: int,
    urlreturn: str,
    urlnotify: str,
    currency: str = "CLP",
    payment: int | None = None,
    additional_parameters: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Crea una orden de pago. Devuelve `{"status", "id", "url"}`; `url` es donde paga el cliente.

    El resultado llega por webhook a `urlnotify`; confírmalo después con `get_transaction(id)`.
    """
    body: dict[str, Any] = {
        "email": email,
        "order": order,
        "subject": subject,
        "amount": amount,
        "currency": currency,
        "urlreturn": urlreturn,
        "urlnotify": urlnotify,
    }
    if payment is not None:
        body["payment"] = payment
    if additional_parameters:
        body["additional_parameters"] = additional_parameters
    with _http() as h:
        return _payload(h.post("/api/transaction", json=body))


def get_transaction(transaction_id: str) -> dict[str, Any]:
    """Estado de una transacción (acepta el id `trx…` o el `transaction_key`)."""
    with _http() as h:
        return _payload(h.get(f"/api/transaction/{quote(transaction_id, safe='')}"))


def signed_headers(path: str, data: dict[str, Any]) -> dict[str, str]:
    """Header `Sign` para los endpoints que lo exigen (necesita PAYKU_PRIVATE_TOKEN)."""
    private = config.get("payku")["PAYKU_PRIVATE_TOKEN"]
    if not private:
        raise config.MissingKey("payku", ["PAYKU_PRIVATE_TOKEN"])
    return {"Sign": sign(path, data, private)}


def check() -> CheckResult:
    """Valida el token público consultando una transacción inexistente (solo lectura).

    `paymentmethods` y `banks` no piden token, así que no sirven para validarlo.
    """
    env = environment()
    with _http() as h:
        resp = h.get("/api/transaction/trxhifcheck000000000")
    try:
        data = resp.json()
    except ValueError:
        return CheckResult("error", detail=f"{env}: HTTP {resp.status_code}, respuesta no JSON")
    if isinstance(data, dict) and data.get("type") == "Unauthorized":
        return CheckResult("error", detail=f"{env}: token público inválido ({data.get('message_error')})")
    private = "configurado" if config.value("PAYKU_PRIVATE_TOKEN") else "falta (solo para firmar)"
    return CheckResult("ok", detail=f"{env} · token privado {private}")


def fetch() -> dict[str, Any]:
    return {
        "environment": environment(),
        "payment_methods": payment_methods("clp"),
        "banks": banks("clp"),
    }
