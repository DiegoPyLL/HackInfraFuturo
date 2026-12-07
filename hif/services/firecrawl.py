"""Firecrawl: búsqueda web y extracción de sitios a datos estructurados.

API v2: `https://api.firecrawl.dev/v2`, `Authorization: Bearer fc-…`.
OpenAPI: docs/vendor/firecrawl/v2-openapi.json
"""

from __future__ import annotations

from typing import Any

import httpx

from hif import almacen, config
from hif.http import client, json_or_raise
from hif.services.base import CheckResult

BASE_URL = "https://api.firecrawl.dev/v2"


def _http() -> httpx.Client:
    return client(BASE_URL, {"Authorization": f"Bearer {config.get('firecrawl')['FIRECRAWL_API_KEY']}"})


def scrape(url: str, formats: tuple[str, ...] = ("markdown",), **options: Any) -> dict[str, Any]:
    """Una página a markdown (u otros formatos: html, links, summary, json…)."""
    with _http() as h:
        datos = json_or_raise("firecrawl", h.post("/scrape", json={"url": url, "formats": list(formats), **options}))["data"]
    almacen.capturar(datos, url)  # toda página leída queda guardada, con sus versiones (hif/almacen.py)
    return datos


def search(query: str, limit: int = 5, **options: Any) -> dict[str, Any]:
    """Búsqueda web. Con `scrapeOptions={"formats": ["markdown"]}` también trae el contenido."""
    with _http() as h:
        datos = json_or_raise("firecrawl", h.post("/search", json={"query": query, "limit": limit, **options}))["data"]
    almacen.capturar(datos.get("web") if isinstance(datos, dict) else datos)  # los resultados que traen contenido
    return datos


def credit_usage() -> dict[str, Any]:
    with _http() as h:
        return json_or_raise("firecrawl", h.get("/team/credit-usage"))["data"]


def check() -> CheckResult:
    """Valida la llave leyendo el saldo (gratis)."""
    usage = credit_usage()
    remaining, plan = usage.get("remainingCredits"), usage.get("planCredits")
    if isinstance(remaining, (int, float)) and isinstance(plan, (int, float)) and plan:
        return CheckResult("ok", quota=f"{remaining:,.0f}/{plan:,.0f} créditos")
    return CheckResult("ok", quota=f"{remaining} créditos")


def fetch() -> dict[str, Any]:
    return {"credit_usage": credit_usage()}
