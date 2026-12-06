"""Cesium ion: terreno mundial, edificios OSM 3D e imagen satelital para el globo del dashboard (#45).

El token es de NAVEGADOR (el globo lo usa directo): se restringe por URL en https://ion.cesium.com/tokens.
Aquí solo se valida que el token abre el terreno mundial (asset 1).
"""

from __future__ import annotations

from typing import Any

from hif import config
from hif.http import client, json_or_raise
from hif.services.base import CheckResult

BASE_URL = "https://api.cesium.com"
TERRENO_MUNDIAL = 1


def _endpoint(asset: int) -> dict[str, Any]:
    with client(BASE_URL) as c:
        r = c.get(f"/v1/assets/{asset}/endpoint", params={"access_token": config.value("CESIUM_ION_TOKEN")})
        return json_or_raise("cesium", r)


def check() -> CheckResult:
    """Pide el endpoint del terreno mundial (no descarga teselas)."""
    e = _endpoint(TERRENO_MUNDIAL)
    return CheckResult("ok", detail=f"terreno mundial disponible ({e.get('type', '?')})")


def fetch() -> dict[str, Any]:
    return {"terreno": {k: v for k, v in _endpoint(TERRENO_MUNDIAL).items() if k != "accessToken"}}
