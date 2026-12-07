"""Los monitores de Firecrawl ▸ el almacén: lo que detectan deja de vivir solo en la cuenta de Firecrawl.

Un monitor es una lista de páginas que Firecrawl vuelve a leer con un horario (hoy: el buscador del SEIA de Calbuco y
Mejillones, todos los días; siete sancionatorios graves del SNIFA, cada semana). En cada revisión dice qué páginas
cambiaron y, contra el objetivo que le escribimos, si el cambio importa. `traer()` baja las revisiones que faltan y
deja en el almacén (hif/almacen.py):

- **el texto** que leyó el monitor, como una versión más de la página (con su fecha), y
- **el cambio**, en la bitácora: qué líneas cambiaron, si importa y por qué.

Es solo lectura de lo que el monitor ya hizo: **no gasta créditos**. Traer dos veces lo mismo no duplica.

Un límite que conviene saber: Firecrawl conserva el *texto* de cada lectura cerca de un día, y el *cambio* (las líneas
y el juicio) lo que dure la retención del monitor (30 a 90 días). Por eso `traer()` corre solo mientras la app está
arriba (`vigilar`, cada `MONITORES_CADA_H` horas): si pasa más de un día sin correr, el cambio se anota igual, pero
sin el texto completo de esa versión. `releer=True` lo recupera leyendo la página de nuevo (un crédito por página).

    uv run python scripts/traer_monitores.py
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs, urlparse

from hif import almacen, config

log = logging.getLogger("hif.monitores")

PREFIJO = "Lo que viene"   # los monitores de este proyecto se llaman así; la cuenta puede tener otros
CADA_H = 6.0
ESPERA_INICIAL_S = 20      # que la app termine de arrancar antes de salir a la red
TERMINADAS = ("completed", "partial")


def prefijo() -> str:
    return os.environ.get("MONITORES_PREFIJO", PREFIJO)


def cada_horas() -> float:
    """Cada cuántas horas se traen los monitores mientras la app está arriba. 0: no se traen solos.

    No se traen en el sitio público (no tiene llaves ni almacén consultable), ni con el almacén apagado, ni sin la
    llave de Firecrawl."""
    try:
        horas = float(os.environ.get("MONITORES_CADA_H", str(CADA_H)))
    except ValueError:
        horas = CADA_H
    if horas <= 0 or not almacen.consultable() or config.missing("firecrawl"):
        return 0.0
    return max(horas, 0.25)


def _fecha(valor: Any) -> str:
    """`2026-12-07 11:09:24.99+00` (como lo entrega Firecrawl) ▸ `2026-12-07T11:09:24Z` (como guarda el almacén)."""
    try:
        d = datetime.fromisoformat(str(valor))
    except ValueError:
        return ""
    return (d if d.tzinfo else d.replace(tzinfo=UTC)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def comuna_de(url: str) -> str:
    """La comuna de una página vigilada, cuando la URL la dice: el buscador del SEIA lleva `selectComuna[]=<id>`.
    Las fichas del SNIFA ya tienen su comuna en el almacén (scripts/importar_almacen.py)."""
    u = urlparse(url)
    if (u.hostname or "").lower() == "seia.sea.gob.cl":
        from hif.lentes import seia
        ids = parse_qs(u.query).get("selectComuna[]") or parse_qs(u.query).get("selectComuna") or []
        if ids and ids[0].isdigit():
            return next((nombre for nombre, i in seia.COMUNAS.items() if i == int(ids[0])), "")
    return ""


def _lineas(diff: Any) -> list[str]:
    """Las líneas quitadas (-) y agregadas (+) de la diferencia que entrega el monitor. Un monitor de texto trae un
    diff unificado (`text`); uno de datos, un mapa `campo ▸ {previous, current}` (`json`)."""
    if not isinstance(diff, dict):
        return []
    if isinstance(diff.get("text"), str) and diff["text"].strip():
        return [ln for ln in diff["text"].splitlines()
                if ln[:1] in "-+" and not ln.startswith(("---", "+++")) and ln[1:].strip()]
    campos = diff.get("json")
    if isinstance(campos, dict) and "files" not in campos:
        salida: list[str] = []
        for campo, v in campos.items():
            if isinstance(v, dict) and ("previous" in v or "current" in v):
                salida += [f"-{campo}: {v.get('previous')}", f"+{campo}: {v.get('current')}"]
        return salida
    return []


def _traer_revision(fc: Any, monitor: dict[str, Any], resumen_revision: dict[str, Any], *, releer: bool,
                    ultima: bool) -> dict[str, int]:
    """Una revisión ▸ el almacén. Primero baja todo (la red es lenta) y recién después escribe, en una transacción."""
    detalle = fc.revision(monitor["id"], resumen_revision["id"])
    tipos = {t.get("id"): t.get("type") for t in monitor.get("targets") or [] if isinstance(t, dict)}
    opciones = {t.get("id"): t.get("scrapeOptions") or {} for t in monitor.get("targets") or [] if isinstance(t, dict)}
    terminada = _fecha(detalle.get("finishedAt") or resumen_revision.get("finishedAt"))
    cuenta = {"paginas": 0, "guardadas": 0, "cambios": 0, "importantes": 0, "sin_texto": 0, "releidas": 0}
    listas: list[tuple[dict[str, Any], str, dict[str, Any] | None]] = []
    for p in detalle.get("pages") or []:
        estado, url = p.get("status"), str(p.get("url") or "")
        if estado in (None, "error") or not url.startswith(("http://", "https://")):
            continue
        cuando = _fecha(p.get("createdAt")) or terminada
        datos = None
        # El texto hace falta si la página es nueva o cambió, o si el monitor nunca nos dejó una versión suya.
        if estado in ("new", "changed") or (estado == "same" and not almacen.tiene(url, "monitor")):
            if p.get("currentScrapeId"):
                datos = fc.lectura(p["currentScrapeId"])
            if not (datos or {}).get("markdown") and releer and ultima and estado != "same":
                with almacen.sin_capturar():  # se guarda más abajo, como lectura del monitor
                    datos = fc.scrape(url, formats=("markdown",), **opciones.get(p.get("targetId"), {}))
                cuando = almacen._ahora()
                cuenta["releidas"] += 1
        listas.append((p, cuando, datos))

    with almacen.lote():
        for p, cuando, datos in listas:
            estado, url = p["status"], str(p["url"])
            meta = p.get("metadata") if isinstance(p.get("metadata"), dict) else {}
            titulo = str(meta.get("title") or "")
            cuenta["paginas"] += 1
            guardada: dict[str, Any] = {}
            if (datos or {}).get("markdown"):
                guardada = almacen.guardar(url, str(datos["markdown"]), titulo=titulo, comuna=comuna_de(url),
                                           leido=cuando, origen="monitor", anotar_cambio=False)
                cuenta["guardadas"] += guardada.get("estado") in ("nueva", "base", "cambio")
            elif estado == "same":
                almacen.visto(url, cuando)
            elif estado in ("new", "changed"):
                cuenta["sin_texto"] += 1
            # A la bitácora va lo que es noticia: un cambio, una página que desapareció, o una página que apareció en
            # un rastreo o una búsqueda. Que un monitor de páginas fijas vea una por primera vez no es noticia.
            anotado = {"changed": "cambio", "removed": "quitada",
                       "new": "nueva" if tipos.get(p.get("targetId"), "scrape") != "scrape" else ""}.get(estado, "")
            if not anotado:
                continue
            juicio = p.get("judgment") if isinstance(p.get("judgment"), dict) else {}
            importa = juicio.get("meaningful") if isinstance(juicio.get("meaningful"), bool) else None
            es_cambio = guardada.get("estado") == "cambio"
            if almacen.anotar(url, clave=f"monitor|{p.get('id') or resumen_revision['id'] + '|' + url}", visto=cuando,
                              estado=anotado, monitor=str(monitor.get("name") or ""), comuna=comuna_de(url),
                              titulo=titulo, de=guardada.get("antes", "") if es_cambio else "",
                              a=guardada.get("hash", "") if es_cambio else "", importa=importa,
                              confianza=str(juicio.get("confidence") or ""), razon=str(juicio.get("reason") or ""),
                              fondo=juicio.get("meaningfulChanges") if isinstance(juicio.get("meaningfulChanges"), list)
                              else None, lineas=_lineas(p.get("diff"))):
                cuenta["cambios"] += 1
                cuenta["importantes"] += importa is True
        almacen.registrar_revision(resumen_revision["id"], monitor=monitor["id"], nombre=str(monitor.get("name") or ""),
                                   terminada=terminada, paginas=cuenta["paginas"], novedades=cuenta["cambios"],
                                   con_texto=cuenta["guardadas"])
    return cuenta


def traer(*, solo: str | None = None, releer: bool = False, max_revisiones: int = 30,
          cliente: Any = None) -> dict[str, Any]:
    """Baja al almacén las revisiones de los monitores que todavía no se habían traído, de la más antigua a la más
    nueva. No gasta créditos, salvo `releer=True`: si el texto de la última revisión ya no está en Firecrawl, lee de
    nuevo las páginas que cambiaron (un crédito por página).

    `solo`: prefijo del nombre de los monitores a traer (por defecto `MONITORES_PREFIJO`, «Lo que viene»; "" trae
    todos los de la cuenta). Devuelve el resumen: revisiones traídas, páginas, textos guardados, cambios anotados y
    cuántos importan según el monitor.
    """
    if not almacen.activo():
        return {"activo": False, "monitores": [], "revisiones": 0, "nota": "El almacén está apagado (ALMACEN=0)."}
    if cliente is None:
        from hif.services import firecrawl as cliente
    solo = prefijo() if solo is None else solo
    total = {"paginas": 0, "guardadas": 0, "cambios": 0, "importantes": 0, "sin_texto": 0, "releidas": 0}
    salida: dict[str, Any] = {"activo": True, "solo": solo, "monitores": [], "revisiones": 0, **total}
    for m in cliente.monitores():
        nombre = str(m.get("name") or "")
        if m.get("status") == "deleted" or (solo and not nombre.startswith(solo)):
            continue
        pendientes = [c for c in cliente.revisiones(m["id"], limite=max_revisiones)
                      if c.get("status") in TERMINADAS and not almacen.revisada(c["id"])]
        pendientes.sort(key=lambda c: str(c.get("finishedAt") or c.get("createdAt") or ""))
        fila = {"monitor": nombre, "horario": (m.get("schedule") or {}).get("cron", ""),
                "proxima": _fecha(m.get("nextRunAt")), "revisiones": 0, **total}
        for i, c in enumerate(pendientes):
            try:
                cuenta = _traer_revision(cliente, m, c, releer=releer, ultima=i == len(pendientes) - 1)
            except Exception:  # una revisión que falla no bota las demás; se vuelve a intentar la próxima vez
                log.exception("no se pudo traer la revisión %s del monitor «%s»", c.get("id"), nombre)
                break
            fila["revisiones"] += 1
            for k, v in cuenta.items():
                fila[k] += v
        salida["monitores"].append(fila)
        salida["revisiones"] += fila["revisiones"]
        for k in total:
            salida[k] += fila[k]
    return salida


def resumen(r: dict[str, Any]) -> str:
    """El resultado de `traer()` en una línea, para el log."""
    if not r.get("activo", True):
        return str(r.get("nota") or "almacén apagado")
    if not r.get("monitores"):
        # Los monitores viven en la cuenta de Firecrawl que los creó: con la llave de otra cuenta no aparece ninguno.
        return (f"la cuenta de Firecrawl de esta llave no tiene monitores «{r.get('solo', '')}…»: están en la cuenta "
                "que los creó (FIRECRAWL_API_KEY)")
    if not r.get("revisiones"):
        return f"sin revisiones nuevas ({len(r.get('monitores') or [])} monitores)"
    return (f"{r['revisiones']} revisiones nuevas de {len(r['monitores'])} monitores: {r['paginas']} páginas, "
            f"{r['guardadas']} textos guardados, {r['cambios']} cambios ({r['importantes']} importan)"
            + (f", {r['sin_texto']} sin texto" if r.get("sin_texto") else ""))


async def vigilar(horas: float, *, espera_inicial: float = ESPERA_INICIAL_S) -> None:
    """Mientras la app está arriba: trae los monitores al partir y después cada `horas`. Nunca bota la app."""
    await asyncio.sleep(espera_inicial)
    while True:
        try:
            log.info("monitores: %s", resumen(await asyncio.to_thread(traer)))
        except Exception as exc:  # sin red, sin llave válida, Firecrawl caído: se reintenta en la próxima vuelta
            log.warning("monitores: no se pudieron traer (%s)", type(exc).__name__)
        await asyncio.sleep(horas * 3600)
