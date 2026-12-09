"""Supabase: copia en la nube de la bitácora de consultas y de los pedidos «aprender a responder».

La API sigue escribiendo en sus archivos (hif/consultas.py, hif/zona/mejoras.py), y además manda una copia a Supabase
(Postgres) por su API REST, en un hilo aparte: guardar nunca demora una consulta, y si Supabase falla o no está
configurado, todo sigue igual y queda en el log. Así el equipo ve las preguntas pendientes y cada consulta con su traza
en el panel de Supabase, sin bajar archivos del servidor, y lo guardado no depende del disco de una máquina.

    SUPABASE_URL          https://<proyecto>.supabase.co (Settings ▶ API ▶ Project URL)
    SUPABASE_SECRET_KEY   llave secreta sb_secret_… (Settings ▶ API Keys). Nunca en el navegador ni en el repo.

Las tablas se crean una vez con supabase/migraciones/0001_barrioscopio.sql (SQL Editor de Supabase). Tienen RLS
encendido y ninguna política: solo la llave secreta (que se salta RLS) puede leer o escribir; la llave pública no.
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from typing import Any

import httpx

from hif import config
from hif.http import USER_AGENT
from hif.services.base import CheckResult

log = logging.getLogger(__name__)

TABLAS = ("consultas", "mejoras", "valoraciones")
INTENTOS = 3
_cola: queue.Queue[tuple[str, dict[str, Any]]] = queue.Queue(maxsize=2000)
_hilo: threading.Thread | None = None
_candado = threading.Lock()


def configurado() -> bool:
    return not config.missing("supabase")


def _url(tabla: str) -> str:
    return f"{config.value('SUPABASE_URL').rstrip('/')}/rest/v1/{tabla}"


def _cabeceras(extra: dict[str, str] | None = None) -> dict[str, str]:
    llave = config.value("SUPABASE_SECRET_KEY")
    return {"apikey": llave, "Authorization": f"Bearer {llave}", "User-Agent": USER_AGENT,
            "Content-Type": "application/json", **(extra or {})}


def insertar(tabla: str, fila: dict[str, Any], timeout: float = 15) -> None:
    """Inserta o reemplaza una fila (por su clave primaria). Levanta httpx.HTTPError si Supabase la rechaza."""
    r = httpx.post(_url(tabla), json=fila, timeout=timeout,
                   headers=_cabeceras({"Prefer": "resolution=merge-duplicates,return=minimal"}))
    r.raise_for_status()


def enviar(tabla: str, fila: dict[str, Any]) -> None:
    """Encola una fila para Supabase, sin esperar. Si no está configurado, no hace nada."""
    if tabla not in TABLAS or not configurado():
        return
    global _hilo
    try:
        _cola.put_nowait((tabla, fila))
    except queue.Full:
        log.warning("Supabase: la cola está llena, se pierde la copia de una fila de %s.", tabla)
        return
    with _candado:
        if _hilo is None or not _hilo.is_alive():
            _hilo = threading.Thread(target=_trabajar, name="supabase", daemon=True)
            _hilo.start()


def _trabajar() -> None:
    while True:
        tabla, fila = _cola.get()
        try:
            for intento in range(INTENTOS):
                try:
                    insertar(tabla, fila)
                    break
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code < 500 and exc.response.status_code != 429:
                        log.warning("Supabase rechazó una fila de %s: %s %s", tabla, exc.response.status_code,
                                    exc.response.text[:300])
                        break
                    time.sleep(2 ** intento)
                except httpx.HTTPError as exc:
                    if intento == INTENTOS - 1:
                        log.warning("Supabase no respondió al guardar en %s: %s", tabla, exc)
                    time.sleep(2 ** intento)
        finally:
            _cola.task_done()


def vaciar(segundos: float = 10.0) -> bool:
    """Espera a que la cola se vacíe (pruebas y al apagar). True si alcanzó."""
    fin = time.monotonic() + segundos
    while _cola.unfinished_tasks and time.monotonic() < fin:
        time.sleep(0.05)
    return not _cola.unfinished_tasks


def check() -> CheckResult:
    """Cuenta las filas de cada tabla (una consulta HEAD por tabla, sin traer datos)."""
    if not configurado():
        return CheckResult("missing", detail=", ".join(config.missing("supabase")))
    partes = []
    for tabla in TABLAS:
        r = httpx.head(_url(tabla), params={"select": "*"}, timeout=15,
                       headers=_cabeceras({"Prefer": "count=exact", "Range": "0-0"}))
        if r.status_code == 403:
            return CheckResult("error", detail=f"sin permiso sobre «{tabla}»: corre de nuevo supabase/migraciones/0001_barrioscopio.sql (los GRANT a service_role)")
        if r.status_code == 404 or r.status_code == 400:
            return CheckResult("error", detail=f"falta la tabla «{tabla}»: corre supabase/migraciones/0001_barrioscopio.sql")
        r.raise_for_status()
        partes.append(f"{tabla} {r.headers.get('content-range', '?').split('/')[-1]}")
    return CheckResult("ok", detail=" · ".join(partes))


def fetch() -> dict[str, Any]:
    return {"tablas": check().detail}
