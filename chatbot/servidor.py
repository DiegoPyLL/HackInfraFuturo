"""Servidor del chatbot: sirve la interfaz (static/) y responde preguntas con `hif.agente`.

    python -m chatbot.servidor            # usa el agente real (Claude + Croma; gasta créditos)
    python -m chatbot.servidor --demo     # respuestas de ejemplo, sin llaves ni créditos (para trabajar la interfaz)

Abre http://localhost:8080. Usa Starlette y uvicorn, que ya vienen con `mcp`: no hay dependencias nuevas.

Contrato de POST /api/preguntar  {"pregunta": str, "perfil": "vecino" | "municipio" | "profesional"}
Responde un JSON con: respuesta, citas[], advertencias[], fuentes[], costo_usd, y opcionalmente
ficha {capas[]}, mapa {lat, lon, etiqueta, puntos[]} y accion {titulo, destinatario, borrador}. La interfaz dibuja
ficha, mapa y acción solo si vienen: así el agente puede sumarlos de a poco sin tocar el front.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from chatbot import demo, mapa

log = logging.getLogger("chatbot")
STATIC = Path(__file__).parent / "static"
MAX_PREGUNTA = 2000
PERFILES = {
    "vecino": "Responde para un vecino o vecina sin formación legal: simple, concreto y con qué puede hacer.",
    "municipio": "Responde para un funcionario municipal (DOM, SECPLAN): preciso, con la norma y el procedimiento.",
    "profesional": "Responde para un arquitecto o una inmobiliaria: técnico, con la norma aplicable y sus límites.",
}


def _con_perfil(pregunta: str, perfil: str) -> str:
    return f"{PERFILES.get(perfil, PERFILES['vecino'])}\n\n{pregunta}"


def _respuesta_agente(pregunta: str, perfil: str) -> dict:
    from hif import agente  # importación tardía: el modo demo no necesita llaves

    r = agente.consultar(_con_perfil(pregunta, perfil))
    d = r.a_dict()
    return {
        "respuesta": d["respuesta"],
        "citas": [{"norma": c.get("norma", ""), "articulo": c.get("articulo", ""),
                   "texto": c.get("texto_citado", ""), "url": c.get("url", ""), "oficial": c.get("oficial", True)}
                  for c in d["citas"]],
        "advertencias": d["advertencias"] + ([f"Se descartaron {len(d['descartadas'])} citas que no estaban "
                                              "literales en el texto oficial."] if d["descartadas"] else []),
        "fuentes": [{"titulo": f["titulo"], "url": f["url"], "oficial": f["oficial"], "vigencia": f["vigencia"]}
                    for f in d["fuentes"]],
        "costo_usd": d["costo_usd"],
    }


def crear_app(modo_demo: bool = False) -> Starlette:
    async def inicio(request: Request):
        return FileResponse(STATIC / "index.html")

    async def estado(request: Request):
        return JSONResponse({"ok": True, "demo": modo_demo})

    async def preguntar(request: Request):
        try:
            datos = await request.json()
        except ValueError:
            return JSONResponse({"error": "El cuerpo debe ser JSON."}, status_code=400)
        pregunta = str(datos.get("pregunta", "")).strip()
        perfil = str(datos.get("perfil", "vecino"))
        if not pregunta:
            return JSONResponse({"error": "Escribe una pregunta."}, status_code=400)
        if len(pregunta) > MAX_PREGUNTA:
            return JSONResponse({"error": f"La pregunta es muy larga (máximo {MAX_PREGUNTA} caracteres)."},
                                status_code=400)
        if modo_demo:  # `lente`: la de la respuesta anterior, para las preguntas de seguimiento
            return JSONResponse(demo.responder(pregunta, perfil, str(datos.get("lente") or "")))
        try:
            return JSONResponse(await run_in_threadpool(_respuesta_agente, pregunta, perfil))
        except Exception:  # el detalle va al log, no a la persona
            log.exception("falló el agente")
            return JSONResponse({"error": "No pudimos responder ahora. Intenta de nuevo en un momento."},
                                status_code=502)

    return Starlette(routes=[
        Route("/", inicio),
        Route("/api/estado", estado),
        Route("/api/preguntar", preguntar, methods=["POST"]),
        *mapa.rutas(modo_demo),
        Mount("/static", StaticFiles(directory=STATIC), name="static"),
    ])


def main() -> None:
    import uvicorn

    p = argparse.ArgumentParser(description="Chatbot estilo America.gov")
    p.add_argument("--demo", action="store_true", help="respuestas de ejemplo, sin llaves ni créditos")
    p.add_argument("--puerto", type=int, default=8080)
    p.add_argument("--host", default="127.0.0.1", help="usa 0.0.0.0 para abrirlo en la red local")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    print(f"Chatbot {'(DEMO) ' if a.demo else ''}en http://{a.host}:{a.puerto}")
    uvicorn.run(crear_app(a.demo), host=a.host, port=a.puerto, log_level="warning")


if __name__ == "__main__":
    main()
