"""El globo 3D de Diego (dashboard, PR #84) dentro del chat «Lo que viene».

- `/globo/`: el dashboard compilado con base /globo/ (`cd dashboard && pnpm build:globo`, sale en
  dashboard/dist-globo, que no va al repo). Su API (`hif/zona/api.py`) queda en `/globo/api/...`,
  separada del `/api/...` del chat. Sin compilar, `/globo/` explica cómo compilarlo.
- Botón en el chat: cuando la respuesta es de Mejillones, `con_enlaces` agrega a `enlaces[]` «Ver la
  afectación del aire en 3D». Apunta a `/globo/` si está compilado; si no, al dashboard en modo
  desarrollo (`pnpm dev` en dashboard/, http://localhost:5173).
"""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlencode

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

RAIZ = Path(__file__).resolve().parent.parent
DIST = RAIZ / "dashboard" / "dist-globo"
DESARROLLO = "http://localhost:5173/"
# Por ahora la pluma de afectación del aire solo está para Mejillones (lente industria).
CONSULTA = {"lugar": "Mejillones", "lente": "industria", "perfil": "vivo_aqui",
            "pregunta": "¿Cómo afectan al aire de Mejillones las chimeneas que hay y los proyectos que vienen?"}

SIN_COMPILAR = """<!doctype html><html lang="es"><meta charset="utf-8"><title>Globo 3D sin compilar</title>
<body style="font-family:system-ui;max-width:640px;margin:48px auto;line-height:1.5">
<h1>El globo 3D todavía no está compilado</h1>
<p>Desde la raíz del repo:</p>
<pre>cd dashboard
npx pnpm install
npx pnpm build:globo</pre>
<p>Después reinicia el servidor del chat. Mientras tanto, el globo funciona en modo desarrollo con
<code>pnpm dev</code> dentro de <code>dashboard/</code> (http://localhost:5173).</p>
</body></html>"""


def compilado() -> bool:
    return (DIST / "index.html").is_file()


async def _sin_compilar(_: Request) -> HTMLResponse:
    return HTMLResponse(SIN_COMPILAR, status_code=503)


def rutas() -> list:
    """`/globo`: la API del agente de zonas y, si está compilado, el dashboard."""
    from hif.zona import api as zona_api

    hijos = list(zona_api.app.routes)
    hijos.append(Mount("/", StaticFiles(directory=DIST, html=True)) if compilado() else Route("/", _sin_compilar))
    return [Mount("/globo", app=Starlette(routes=hijos))]


def enlace(pregunta: str, respuesta: dict) -> dict | None:
    """El botón del globo, solo si la conversación es de Mejillones."""
    texto = f"{pregunta} {respuesta.get('respuesta') or ''}".lower()
    if "mejillones" not in texto:
        return None
    q = urlencode(CONSULTA)
    return {
        "titulo": "Ver la afectación del aire en 3D",
        "descripcion": "Globo con las chimeneas fiscalizadas, el viento de hoy y las estaciones de calidad del aire. "
                       "La pluma es una simulación (≈), no una medición.",
        "url": f"/globo/?{q}" if compilado() else f"{DESARROLLO}?{q}",
    }


def con_enlaces(pregunta: str, respuesta: dict) -> dict:
    e = enlace(pregunta, respuesta)
    if not e:
        return respuesta
    return {**respuesta, "enlaces": [*respuesta.get("enlaces", []), e]}
