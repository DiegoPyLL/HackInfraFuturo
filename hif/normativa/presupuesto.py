"""Presupuesto diario y tope por IP del servidor MCP público (chile-law).

El servidor es público con límites: cualquiera puede conectarlo, así que cada llamada que gasta (créditos de Croma o
tokens de Claude) pasa por aquí. Topes por día (se reinician a medianoche UTC):

- MCP_TOPE_CREDITOS (por defecto 500): créditos de Croma. Se cuentan las llamadas reales a Croma (hif.mcp.llamadas);
  el extractor de páginas cuesta 10, todo lo demás que usamos (datasets) cuesta 1.
- MCP_TOPE_USD (por defecto 10): gasto en Claude de ask_chile_law.

Pasado un tope, las herramientas responden un error estructurado `budget_exceeded` (en inglés y español) y el
servidor sigue arriba. El estado se guarda en data/mcp/presupuesto.json (MCP_PRESUPUESTO_ARCHIVO).

El tope por IP (MCP_TOPE_IP_HORA, por defecto 300 peticiones HTTP por hora) es un middleware del modo HTTP.
"""
from __future__ import annotations

import json
import os
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

from hif import mcp

_lock = threading.Lock()
COSTO_CROMA = {"extract_markdown": 10, "extract_json": 10, "generate_json": 10, "web_search": 10, "research": 10}


def _archivo() -> Path:
    raiz = Path(__file__).resolve().parents[2]
    return Path(os.getenv("MCP_PRESUPUESTO_ARCHIVO") or raiz / "data" / "mcp" / "presupuesto.json")


def topes() -> dict:
    return {"creditos": float(os.getenv("MCP_TOPE_CREDITOS", "500")), "usd": float(os.getenv("MCP_TOPE_USD", "10"))}


def _hoy() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _reinicio() -> str:
    manana = datetime.now(timezone.utc).date() + timedelta(days=1)
    return datetime(manana.year, manana.month, manana.day, tzinfo=timezone.utc).isoformat()


def estado() -> dict:
    ruta = _archivo()
    datos = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    if datos.get("fecha") != _hoy():
        datos = {"fecha": _hoy(), "creditos": 0.0, "usd": 0.0, "llamadas": 0}
    return datos


def _guardar(datos: dict) -> None:
    ruta = _archivo()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos), encoding="utf-8")


def excedido(necesita_ia: bool = False) -> dict | None:
    """El error `budget_exceeded` si hoy ya se alcanzó un tope, o None."""
    e, t = estado(), topes()
    motivo = None
    if e["creditos"] >= t["creditos"]:
        motivo = "Croma credits"
    elif necesita_ia and e["usd"] >= t["usd"]:
        motivo = "Claude spend"
    if not motivo:
        return None
    return {"error": {
        "code": "budget_exceeded",
        "message": f"Daily public budget reached ({motivo}). Try again after {_reinicio()}.",
        "mensaje": f"Se alcanzó el presupuesto público diario ({'créditos de Croma' if motivo.startswith('Croma') else 'gasto en Claude'}). "
                   f"Vuelve a intentar después de {_reinicio()}.",
        "resets_at": _reinicio()}}


def _creditos_croma() -> float:
    total = 0.0
    for clave, n in mcp.llamadas.items():
        if clave.startswith("croma:"):
            total += n * COSTO_CROMA.get(clave.split(":", 1)[1], 1)
    return total


class Gasto:
    """`with Gasto() as g: ...; g.usd += costo` registra los créditos de Croma usados dentro del bloque y el USD."""

    def __enter__(self):
        self._antes, self.usd = _creditos_croma(), 0.0
        return self

    def __exit__(self, *exc):
        creditos = _creditos_croma() - self._antes
        with _lock:
            e = estado()
            e["creditos"] += creditos
            e["usd"] = round(e["usd"] + self.usd, 4)
            e["llamadas"] += 1
            _guardar(e)
        return False


# ---------- tope por IP (modo HTTP) ----------

class TopePorIP:
    """Middleware ASGI: máximo `por_hora` peticiones HTTP por IP en una ventana móvil de una hora. Responde 429."""

    def __init__(self, app, por_hora: int | None = None):
        self.app = app
        self.por_hora = por_hora or int(os.getenv("MCP_TOPE_IP_HORA", "300"))
        self.vistas: dict[str, deque] = defaultdict(deque)

    def _ip(self, scope) -> str:
        cabeceras = {k.decode().lower(): v.decode() for k, v in scope.get("headers") or []}
        reenviada = cabeceras.get("x-forwarded-for", "")  # detrás de ngrok la IP real viene aquí
        return reenviada.split(",")[0].strip() or (scope.get("client") or ("?", 0))[0]

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("hif.llave"):  # quien trae llave tiene su propio tope (hif/llaves.py)
            return await self.app(scope, receive, send)
        ip, ahora = self._ip(scope), time.time()
        cola = self.vistas[ip]
        while cola and ahora - cola[0] > 3600:
            cola.popleft()
        if len(cola) >= self.por_hora:
            cuerpo = json.dumps({"error": {"code": "rate_limited", "message": "Too many requests from this IP. Try again later.",
                                           "mensaje": "Demasiadas peticiones desde esta IP. Intenta más tarde."}}).encode()
            await send({"type": "http.response.start", "status": 429,
                        "headers": [(b"content-type", b"application/json"), (b"retry-after", b"600")]})
            await send({"type": "http.response.body", "body": cuerpo})
            return
        cola.append(ahora)
        return await self.app(scope, receive, send)
