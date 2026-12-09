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


# Leer y buscar gastan créditos, y se hacen con **la llave del proyecto**: la de `.env.local` o `.env`. Para el resto de
# las llaves manda lo exportado en la shell (hif/config.py); aquí no, porque una FIRECRAWL_API_KEY de la cuenta
# personal de quien desarrolla (la que usa su editor) le quitaba el lugar a la del proyecto, y esa era la que tenía los
# créditos. Sin llave en el archivo (un servidor que solo tiene variables de entorno) se usa la exportada.
# Si la llave en uso responde 402 «sin créditos», se sigue con la siguiente: FIRECRAWL_API_KEY_RESPALDO (otra cuenta,
# opcional) y, al final, la exportada en la shell. Solo si todas están agotadas llega el error.
# Los monitores no entran aquí: viven en una cuenta y solo esa los ve, así que siguen con `_http()`.
_de_respaldo = ""


def _llaves() -> list[str]:
    """Las llaves con que se puede leer y buscar, en el orden en que se prueban: la del archivo del proyecto, la de
    respaldo y la exportada en la shell."""
    from dotenv import dotenv_values
    del_archivo = [str(dotenv_values(a).get("FIRECRAWL_API_KEY") or "").strip().strip("'\"")
                   for a in (config.ENV_LOCAL, config.ENV_FILE) if a.is_file()]
    todas = (*del_archivo, config.value("FIRECRAWL_API_KEY_RESPALDO"), config.value("FIRECRAWL_API_KEY"))
    return list(dict.fromkeys(k for k in todas if k))


def _llave() -> str:
    """La llave en uso para leer y buscar: la que quedó tras un cambio por falta de créditos; si no, la primera."""
    return _de_respaldo or next(iter(_llaves()), "")


def _cliente(llave: str) -> httpx.Client:
    # con la llave que da `config` no se pasa argumento: es el camino de siempre (y el que cambian las pruebas)
    return _http(llave) if llave and llave != config.value("FIRECRAWL_API_KEY") else _http()


def _pagar(ruta: str, cuerpo: dict[str, Any]) -> Any:
    """POST que gasta créditos. Si la llave en uso responde 402 «sin créditos», sigue con la siguiente hasta que una
    responda o se acaben.

    Varias lecturas corren a la vez (hif/zona/investigar.py): cada una lleva la cuenta de las llaves que le fallaron,
    para que la que llega tarde use la que otra ya encontró."""
    global _de_respaldo
    agotadas: list[str] = []
    while True:
        usada = next((k for k in ([_de_respaldo] if _de_respaldo else []) + _llaves() if k not in agotadas), "")
        try:
            with _cliente(usada) as h:
                return json_or_raise("firecrawl", h.post(ruta, json=cuerpo))
        except ServiceError as e:
            if e.status != 402:
                raise
            agotadas.append(usada)
            otra = next((k for k in ([_de_respaldo] if _de_respaldo else []) + _llaves() if k not in agotadas), "")
            if not otra:
                raise
            if _de_respaldo != otra:
                log.warning("La llave de Firecrawl en uso no tiene créditos: se sigue con la siguiente configurada.")
                _de_respaldo = otra


def scrape(url: str, formats: tuple[Any, ...] = ("markdown",), **options: Any) -> dict[str, Any]:
    """Una página a markdown (u otros formatos: html, links, summary, json…)."""
    datos = _pagar("/scrape", {"url": url, "formats": list(formats), **options})["data"]
    almacen.capturar(datos, url)  # toda página leída queda guardada, con sus versiones (hif/almacen.py)
    return datos


def preguntar_pagina(url: str, pregunta: str, modo: str = "directQuote") -> tuple[str, str]:
    """Lee una página y le hace una pregunta (formato `query` de Firecrawl, 5 créditos). Con `directQuote` la respuesta
    es texto copiado de la página, o "" si la página no lo dice. Devuelve (respuesta, markdown de la página), para que
    quien llama compruebe que la respuesta está tal cual en la página."""
    datos = scrape(url, formats=("markdown", {"type": "query", "prompt": pregunta[:500], "mode": modo}),
                   onlyMainContent=True)
    return str(datos.get("answer") or "").strip(), str(datos.get("markdown") or "")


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
    with _cliente(_llave()) as h:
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
