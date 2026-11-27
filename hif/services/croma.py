"""Croma: datos de gobierno para agentes (Ley Chile, PJUD, CMF, SII, Contraloría…).

Todo endpoint es un `POST https://api.croma.run/<path>` con `Authorization: Bearer`.
Costos: un endpoint *dataset* gasta 1 crédito y uno *live* gasta 10. Las respuestas
cacheadas y las fallidas no gastan. El saldo llega en los headers `X-RateLimit-*`,
que se guardan en `last_quota`.

Catálogo completo (público): docs/vendor/croma/catalog.json · Docs: https://docs.usecroma.com
"""

from __future__ import annotations

from typing import Any

import httpx

from hif import config
from hif.http import ServiceError, client
from hif.services.base import CheckResult

BASE_URL = "https://api.croma.run"
PJUD_COURTS = (
    "supreme-court",
    "appeals-court",
    "civil-court",
    "criminal-court",
    "family-court",
    "labor-court",
    "labor-collection-court",
)

last_quota: dict[str, str] = {}


def _http() -> httpx.Client:
    return client(BASE_URL, {"Authorization": f"Bearer {config.get('croma')['CROMA_API_KEY']}"})


def _raise_for_error(resp: httpx.Response) -> None:
    if not resp.is_error:
        return
    try:
        err = resp.json().get("error", {})
        message = f"{err.get('code')}: {err.get('message')}"
    except (ValueError, AttributeError):
        message = resp.text[:300]
    raise ServiceError("croma", f"HTTP {resp.status_code} {message}", resp.status_code)


def call(path: str, body: dict[str, Any] | None = None) -> Any:
    """Llama a cualquier endpoint del catálogo y devuelve el contenido de `data`.

    Las búsquedas largas pueden volver como *async job* (HTTP 202); en ese caso se
    devuelve el JSON tal cual, con la info del job.
    """
    with _http() as h:
        resp = h.post(path, json=body or {})
    _raise_for_error(resp)
    for header in ("X-RateLimit-Remaining", "X-RateLimit-Limit", "X-RateLimit-Reset"):
        if header in resp.headers:
            last_quota[header] = resp.headers[header]
    payload = resp.json()
    return payload.get("data", payload) if resp.status_code == 200 else payload


def laws_search(query: str = "", **filters: Any) -> Any:
    """Leyes, códigos, DFL, DL y decretos de Ley Chile (dataset). Filtros: type, number, year, status…"""
    return call("/cl/leychile/norms-search/v1", {"query": query, **filters})


def law(norm_id: str, offset: int = 0, limit: int = 100) -> Any:
    """Una norma completa, artículo por artículo. `norm_id` acepta '1176603' o 'Ley 21450'."""
    return call("/cl/leychile/norm/v1", {"norm_id": norm_id, "offset": offset, "limit": limit})


def law_articles_search(query: str, norm_id: str | None = None) -> Any:
    body: dict[str, Any] = {"query": query}
    if norm_id:
        body["norm_id"] = norm_id
    return call("/cl/leychile/articles-search/v1", body)


def cmf_sanctions_search(query: str = "", **filters: Any) -> Any:
    """Resoluciones sancionatorias de la CMF (dataset)."""
    return call("/cl/cmf/sanctions-search/v1", {"query": query, **filters})


def pjud_search(court: str, query: str = "", **filters: Any) -> Any:
    """Fallos del Poder Judicial. `court` es uno de PJUD_COURTS."""
    if court not in PJUD_COURTS:
        raise ValueError(f"court debe ser uno de {PJUD_COURTS}")
    return call(f"/cl/pjud/{court}-rulings-search/v1", {"query": query, **filters})


def web_search(query: str, limit: int = 10) -> Any:
    """Búsqueda web (live: 10 créditos)."""
    return call("/global/web-search/v1", {"query": query, "limit": limit})


def extract_markdown(url: str, scope: str = "main") -> Any:
    """Página web convertida a markdown (live: 10 créditos)."""
    return call("/global/extract/markdown/v1", {"url": url, "scope": scope})


def check() -> CheckResult:
    """Valida la llave con la búsqueda más barata (dataset, 1 crédito) y muestra el saldo."""
    call("/cl/leychile/norms-search/v1", {"query": "", "per_page": 1})
    remaining = last_quota.get("X-RateLimit-Remaining", "?")
    limit = last_quota.get("X-RateLimit-Limit", "?")
    return CheckResult("ok", quota=f"{remaining}/{limit} créditos", detail=f"renueva {last_quota.get('X-RateLimit-Reset', '?')}")


def catalog_chile_global() -> list[dict[str, Any]]:
    """Endpoints de Chile y globales del catálogo público (`GET /catalog`, no gasta créditos)."""
    with client(BASE_URL) as h:
        resp = h.get("/catalog")
    _raise_for_error(resp)
    endpoints = resp.json()["data"]["endpoints"]
    keep = ("/cl/", "/global/")
    fields = ("id", "name", "path", "served_from", "description", "required", "request_schema", "example_request", "docs_url")
    return [{k: e.get(k) for k in fields} for e in endpoints if e["path"].startswith(keep) and not e.get("deprecated")]


def fetch() -> dict[str, Any]:
    return {"endpoints": catalog_chile_global()}
