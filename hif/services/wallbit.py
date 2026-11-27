"""Wallbit: neobanco con API pública. **Este cliente es de solo lectura a propósito.**

La API mueve dinero real y no tiene sandbox. Por eso aquí no hay trades
(`POST /trades`), transferencias (`POST /operations/internal`), cambios de
tarjeta ni `DELETE /api-key`, que revoca la llave para siempre. Si el agente
llega a necesitar escribir, hay que hacerlo con confirmación humana y una
llave aparte con scope `trade`.

`https://api.wallbit.io/api/public/v1`, header `X-API-Key`.
Referencia: docs/vendor/wallbit/
"""

from __future__ import annotations

from typing import Any

from hif import config
from hif.http import client, json_or_raise
from hif.services.base import CheckResult

BASE_URL = "https://api.wallbit.io/api/public/v1"


def _get(path: str, params: dict[str, Any] | None = None) -> Any:
    with client(BASE_URL, {"X-API-Key": config.get("wallbit")["WALLBIT_API_KEY"]}) as h:
        return json_or_raise("wallbit", h.get(path, params=params)).get("data")


def balance_checking() -> Any:
    return _get("/balance/checking")


def stocks() -> Any:
    return _get("/balance/stocks")


def assets(search: str | None = None, category: str | None = None, page: int = 1, limit: int = 50) -> Any:
    params = {"page": page, "limit": limit, "search": search, "category": category}
    return _get("/assets", {k: v for k, v in params.items() if v is not None})


def asset(symbol: str) -> Any:
    return _get(f"/assets/{symbol}")


def rate(source_currency: str, dest_currency: str) -> Any:
    return _get("/rates", {"source_currency": source_currency, "dest_currency": dest_currency})


def check() -> CheckResult:
    """Valida la llave con el saldo de la cuenta corriente. No muestra montos."""
    balances = balance_checking() or []
    return CheckResult("ok", detail=f"lectura OK · {len(balances)} moneda(s) con saldo")


def fetch() -> dict[str, Any]:
    """Solo datos de mercado; los saldos no se guardan en disco."""
    return {"assets_page_1": assets(limit=50)}
