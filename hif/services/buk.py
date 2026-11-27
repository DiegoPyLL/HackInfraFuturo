"""Buk: plataforma de RR.HH. (sponsor). Opcional: necesita el tenant de una empresa cliente.

`https://<tenant>.buk.cl/api/v1/chile`, header `auth_token`.
Swagger de cada empresa: https://<tenant>.buk.cl/apidocs
"""

from __future__ import annotations

import re
from typing import Any

from hif import config
from hif.http import ServiceError, client, json_or_raise
from hif.services.base import CheckResult


def _get(path: str, params: dict[str, Any] | None = None) -> Any:
    creds = config.get("buk")
    tenant = creds["BUK_TENANT"].lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", tenant):
        raise ServiceError("buk", f"BUK_TENANT inválido: {tenant!r} (solo el subdominio, sin .buk.cl)")
    with client(f"https://{tenant}.buk.cl/api/v1/chile", {"auth_token": creds["BUK_AUTH_TOKEN"]}) as h:
        return json_or_raise("buk", h.get(path, params=params))


def roles(page: int = 1, page_size: int = 25) -> Any:
    return _get("/roles", {"page": page, "page_size": page_size})


def areas(page: int = 1, page_size: int = 25) -> Any:
    return _get("/organization/areas", {"status": "both", "page": page, "page_size": page_size})


def employees(page: int = 1, page_size: int = 25) -> Any:
    """Datos personales: no se guardan en `fetch`."""
    return _get("/employees", {"page": page, "page_size": page_size})


def check() -> CheckResult:
    roles(page_size=1)
    return CheckResult("ok", detail=f"tenant {config.value('BUK_TENANT')}")


def fetch() -> dict[str, Any]:
    return {"roles": roles(page_size=100), "areas": areas(page_size=100)}
