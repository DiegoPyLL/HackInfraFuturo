"""Las rutas de la bitácora de consultas (hif/consultas.py): buscar, ver, resumir y exportar lo que se ha preguntado,
y «¿te sirvió?».

Leer pide estar en el computador del servidor (sin pasar por un proxy ni un túnel) o la llave `CONSULTAS_TOKEN`
(cabecera `Authorization: Bearer <llave>`). Las preguntas pueden decir dónde vive alguien: por el túnel o en el sitio
público, sin llave, no se leen. Valorar una consulta no pide llave: basta saber su id, que solo tiene quien la hizo.
"""

from __future__ import annotations

import hmac
import os
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route

from hif import consultas
from hif.zona import publico

SIN_PERMISO = ("Para leer las consultas hay que estar en el computador del servidor o tener la llave "
               "(CONSULTAS_TOKEN, en la cabecera Authorization: Bearer).")
LOCALES = ("127.0.0.1", "::1", "localhost", "testclient")
FILTROS = ("estado", "canal", "origen", "tipo", "comuna", "lente", "sesion", "visitante", "huella", "desde", "hasta",
           "valorada", "antes")


def puede_leer(request: Request) -> bool:
    llave = os.environ.get("CONSULTAS_TOKEN", "").strip()
    dada = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if llave:
        return bool(dada) and hmac.compare_digest(dada, llave)
    if publico.activo():
        return False
    # sin llave, solo desde este mismo computador: ngrok y los proxies agregan X-Forwarded-For
    host = request.client.host if request.client else ""
    return host in LOCALES and not request.headers.get("x-forwarded-for")


def _no() -> JSONResponse:
    return JSONResponse({"error": SIN_PERMISO}, status_code=403)


def _filtros(request: Request) -> dict[str, Any]:
    return {k: request.query_params.get(k, "") for k in FILTROS if request.query_params.get(k)}


def _entero(texto: str | None, defecto: int) -> int:
    try:
        return int(texto) if texto else defecto
    except ValueError:
        return defecto


async def listar(request: Request) -> JSONResponse:
    if not puede_leer(request):
        return _no()
    r = await run_in_threadpool(lambda: consultas.buscar(request.query_params.get("q", ""),
                                                         limite=_entero(request.query_params.get("limite"), 50),
                                                         **_filtros(request)))
    return JSONResponse(r, headers={"Cache-Control": "no-store"})


async def resumen(request: Request) -> JSONResponse:
    if not puede_leer(request):
        return _no()
    r = await run_in_threadpool(consultas.resumen, _entero(request.query_params.get("dias"), 30))
    return JSONResponse({**r, "estados": consultas.ESTADOS, "almacen": await run_in_threadpool(consultas.estado)},
                        headers={"Cache-Control": "no-store"})


async def exportar(request: Request) -> Response:
    if not puede_leer(request):
        return _no()
    formato = "csv" if request.query_params.get("formato") == "csv" else "jsonl"
    lineas = await run_in_threadpool(lambda: list(consultas.exportar(formato, request.query_params.get("q", ""),
                                                                     **_filtros(request))))
    tipo = "text/csv; charset=utf-8" if formato == "csv" else "application/x-ndjson"
    return StreamingResponse(iter(lineas), media_type=tipo, headers={
        "Content-Disposition": f'attachment; filename="consultas.{"csv" if formato == "csv" else "jsonl"}"',
        "Cache-Control": "no-store"})


async def ver(request: Request) -> JSONResponse:
    if not puede_leer(request):
        return _no()
    traza = request.query_params.get("traza", "") in ("1", "true", "si")
    r = await run_in_threadpool(lambda: consultas.detalle(request.path_params["id"], traza=traza))
    if r is None:
        return JSONResponse({"error": "No hay una consulta con ese id."}, status_code=404)
    return JSONResponse(r, headers={"Cache-Control": "no-store"})


async def valorar(request: Request) -> JSONResponse:
    if publico.limitado(request, grupo="valoracion"):
        return JSONResponse({"error": publico.DEMASIADAS}, status_code=429)
    try:
        cuerpo = await request.json()
    except ValueError:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    if not isinstance(cuerpo, dict) or not isinstance(cuerpo.get("util"), bool):
        return JSONResponse({"error": "Falta «util»: true o false."}, status_code=400)
    # en el sitio público no se guarda texto libre de nadie (publico.SIN_GUARDAR): solo el sí o el no
    comentario = "" if publico.activo() else str(cuerpo.get("comentario") or "")
    ok = await run_in_threadpool(consultas.valorar, request.path_params["id"], cuerpo["util"], comentario)
    if not ok:
        return JSONResponse({"error": "No hay una consulta con ese id."}, status_code=404)
    return JSONResponse({"ok": True, "comentario_guardado": bool(comentario.strip())})


async def listar_solicitudes(request: Request) -> JSONResponse:
    if not puede_leer(request):
        return _no()
    q = request.query_params
    r = await run_in_threadpool(lambda: consultas.solicitudes(
        ruta_http=q.get("ruta", ""), estado=_entero(q.get("estado"), 0) or None, visitante=q.get("visitante", ""),
        desde=q.get("desde", ""), limite=_entero(q.get("limite"), 100)))
    return JSONResponse({"solicitudes": r}, headers={"Cache-Control": "no-store"})


async def solicitud_interna(request: Request) -> Response:
    """La API en Rust (api-rust/) avisa aquí cada solicitud que atendió, para anotarla en la bitácora. Solo con la
    llave compartida `INTERNO_LLAVE` (cabecera X-Interno-Llave): sin ella la ruta no existe. Rust nunca reenvía
    /interno desde afuera."""
    llave = os.environ.get("INTERNO_LLAVE", "").strip()
    dada = request.headers.get("x-interno-llave", "").strip()
    if not llave or not dada or not hmac.compare_digest(dada, llave):
        return JSONResponse({"error": "No existe."}, status_code=404)
    try:
        datos = await request.json()
    except ValueError:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    if not isinstance(datos, dict):
        return JSONResponse({"error": "Se espera un objeto."}, status_code=400)
    await run_in_threadpool(consultas.anotar_externa, datos)
    return Response(status_code=204)


RUTAS = [
    Route("/interno/solicitud", solicitud_interna, methods=["POST"]),
    Route("/api/consultas", listar),
    Route("/api/consultas/resumen", resumen),
    Route("/api/consultas/exportar", exportar),
    Route("/api/consultas/{id}", ver),
    Route("/api/consultas/{id}/valoracion", valorar, methods=["POST"]),
    Route("/api/solicitudes", listar_solicitudes),
]
