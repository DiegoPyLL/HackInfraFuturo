"""Firecrawl: búsqueda web y extracción de sitios a datos estructurados.

API v2: `https://api.firecrawl.dev/v2`, `Authorization: Bearer fc-…`.
OpenAPI: docs/vendor/firecrawl/v2-openapi.json
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from hif import almacen, config
from hif.http import ServiceError, client, json_or_raise
from hif.services.base import CheckResult

log = logging.getLogger("hif.firecrawl")

BASE_URL = "https://api.firecrawl.dev/v2"


def _http(llave: str = "") -> httpx.Client:
    return client(BASE_URL, {"Authorization": f"Bearer {llave or config.get('firecrawl')['FIRECRAWL_API_KEY']}"})


# Leer y buscar gastan créditos. Una llave exportada en la shell gana sobre la de `.env` (hif/config.py); si esa llave
# se quedó sin créditos y la del archivo es otra, se sigue con la del archivo en vez de fallar. Los monitores no
# cambian de llave: viven en una cuenta y solo esa los ve.
_de_respaldo = ""


def _otra_llave(usada: str) -> str:
    """Otra llave que probar cuando `usada` no tiene créditos: la que ya quedó de respaldo, o la de `.env.local` o
    `.env` ('' si no hay ninguna distinta)."""
    from dotenv import dotenv_values
    if _de_respaldo and _de_respaldo != usada:
        return _de_respaldo
    for archivo in (config.ENV_LOCAL, config.ENV_FILE):
        llave = str(dotenv_values(archivo).get("FIRECRAWL_API_KEY") or "").strip() if archivo.is_file() else ""
        if llave and llave != usada:
            return llave
    return ""


def _pagar(ruta: str, cuerpo: dict[str, Any]) -> Any:
    """POST que gasta créditos, con el cambio de llave si la que está en uso responde 402 «sin créditos».

    Varias lecturas corren a la vez (hif/zona/investigar.py): cada una recuerda con qué llave falló, para que la que
    llega tarde use la de respaldo que otra ya encontró."""
    global _de_respaldo
    usada = _de_respaldo
    try:
        with (_http(usada) if usada else _http()) as h:
            return json_or_raise("firecrawl", h.post(ruta, json=cuerpo))
    except ServiceError as e:
        otra = _otra_llave(usada or config.value("FIRECRAWL_API_KEY")) if e.status == 402 else ""
        if not otra:
            raise
        if _de_respaldo != otra:
            log.warning("La llave de Firecrawl en uso no tiene créditos: se sigue con la del archivo .env.")
            _de_respaldo = otra
        with _http(otra) as h:
            return json_or_raise("firecrawl", h.post(ruta, json=cuerpo))


def scrape(url: str, formats: tuple[str, ...] = ("markdown",), **options: Any) -> dict[str, Any]:
    """Una página a markdown (u otros formatos: html, links, summary, json…)."""
    datos = _pagar("/scrape", {"url": url, "formats": list(formats), **options})["data"]
    almacen.capturar(datos, url)  # toda página leída queda guardada, con sus versiones (hif/almacen.py)
    return datos


def search(query: str, limit: int = 5, **options: Any) -> dict[str, Any]:
    """Búsqueda web. Con `scrapeOptions={"formats": ["markdown"]}` también trae el contenido."""
    datos = _pagar("/search", {"query": query, "limit": limit, **options})["data"]
    almacen.capturar(datos.get("web") if isinstance(datos, dict) else datos)  # los resultados que traen contenido
    return datos


# ---------- monitores: páginas que Firecrawl vuelve a leer con un horario y avisa si cambiaron ----------
# Todo esto es lectura de lo que ya hizo el monitor: no gasta créditos. hif/monitores.py lo lleva al almacén.

def monitores() -> list[dict[str, Any]]:
    """Los monitores de la cuenta, con sus páginas (`targets`), su horario y su objetivo (`goal`)."""
    salida: list[dict[str, Any]] = []
    with _http() as h:
        while True:
            pagina = json_or_raise("firecrawl", h.get("/monitor", params={"limit": 100, "offset": len(salida)}))
            datos = pagina.get("data") or []
            salida += datos
            if len(datos) < 100:
                return salida


def revisiones(monitor_id: str, limite: int = 30) -> list[dict[str, Any]]:
    """Las últimas revisiones de un monitor (la más reciente primero), con el resumen de cada una."""
    with _http() as h:
        return json_or_raise("firecrawl", h.get(f"/monitor/{monitor_id}/checks",
                                                params={"limit": max(1, min(limite, 100))})).get("data") or []


def revision(monitor_id: str, revision_id: str) -> dict[str, Any]:
    """Una revisión con todas sus páginas (`pages`): estado (`same`, `new`, `changed`, `removed`, `error`), el juicio
    (`judgment`) y la diferencia (`diff`) de las que cambiaron."""
    paginas: list[dict[str, Any]] = []
    with _http() as h:
        while True:
            datos = json_or_raise("firecrawl", h.get(f"/monitor/{monitor_id}/checks/{revision_id}",
                                                     params={"limit": 100, "skip": len(paginas)})).get("data") or {}
            tanda = datos.get("pages") or []
            paginas += tanda
            if len(tanda) < 100:
                return {**datos, "pages": paginas}


def lectura(scrape_id: str) -> dict[str, Any] | None:
    """El texto que leyó un monitor en una revisión (`currentScrapeId`). Firecrawl lo conserva cerca de un día:
    después devuelve 404 y aquí None. No se guarda sola en el almacén: la guarda hif/monitores.py con su fecha."""
    with _http() as h:
        r = h.get(f"/scrape/{scrape_id}")
        if r.status_code == 404:
            return None
        return json_or_raise("firecrawl", r).get("data") or None


def credit_usage() -> dict[str, Any]:
    """El saldo de la llave con la que se está leyendo y buscando."""
    with (_http(_de_respaldo) if _de_respaldo else _http()) as h:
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
