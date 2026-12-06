"""Las rutas `/v1`: la API por comuna y recurso (hif/zona/recursos.py), pensada para personas y agentes.

    GET  /v1/comunas                                  las 346 y su cobertura
    GET  /v1/comunas/{comuna}                         ficha: índice, recursos y acciones disponibles
    GET  /v1/comunas/{comuna}/{recurso}               hospitales, proyectos, sanciones, derechos-agua…
    POST /v1/comunas/{comuna}/preguntar               investigación con IA (Mistral)
    POST /v1/comunas/{comuna}/reclamar                a quién acudir y el borrador
    POST /v1/comunas/{comuna}/plan-de-accion          pasos con plazo legal
    POST /v1/comunas/{comuna}/comparar                frente a otras comunas, con el índice
    GET  /v1/proyectos/{id}                           seia:891 o sma:10522
    GET  /v1/proyectos/{id}/fiscalizacion             promesa (RCA) vs. historial (SMA)
    GET  /v1/proyectos/{id}/satelite                  Sentinel-2 antes y después (indicativo)

Las rutas `/api/*` que usa el globo no cambian.
"""

from __future__ import annotations

import logging
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from hif.zona import recursos

log = logging.getLogger("hif.zona.api_v1")
LARGO_MAXIMO = 500


def _no_encontrado(exc: LookupError, que: str) -> JSONResponse:
    sugerencias = getattr(exc, "sugerencias", [])
    texto = f"No conozco {que} «{getattr(exc, 'nombre', exc)}»."
    if sugerencias:
        texto += " ¿Quisiste decir " + " o ".join(f"«{s}»" for s in sugerencias) + "?"
    return JSONResponse({"error": texto, "sugerencias": sugerencias}, status_code=404)


def _numero(valor: str | None) -> float | None:
    try:
        return float(valor) if valor not in (None, "") else None
    except ValueError:
        return None


async def _cuerpo(request: Request) -> dict[str, Any] | JSONResponse:
    try:
        cuerpo = await request.json()
    except ValueError:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    if not isinstance(cuerpo, dict):
        return JSONResponse({"error": "Se espera un objeto JSON."}, status_code=400)
    return cuerpo


async def comunas_lista(_: Request) -> JSONResponse:
    filas = await run_in_threadpool(recursos.listar)
    return JSONResponse({"total": len(filas), "completas": sum(1 for f in filas if f["cobertura"] == "completa"),
                         "comunas": filas, "recursos": list(recursos.CATALOGO), "acciones": list(recursos.ACCIONES)})


async def comuna_ficha(request: Request) -> JSONResponse:
    try:
        return JSONResponse(await run_in_threadpool(recursos.ficha, request.path_params["comuna"]))
    except recursos.ComunaDesconocida as exc:
        return _no_encontrado(exc, "la comuna")


async def comuna_recurso(request: Request) -> JSONResponse:
    q = request.query_params
    nombre = request.path_params["recurso"]
    rec = recursos.CATALOGO.get(nombre)
    filtros = {k: q[k] for k in (rec.filtros if rec else ()) if q.get(k)}
    try:
        r = await run_in_threadpool(
            lambda: recursos.consultar(request.path_params["comuna"], nombre, filtros=filtros,
                                       cercanos_=q.get("cercanos", "").lower() in ("1", "true", "si", "sí"),
                                       q=q.get("q", "")[:100], lat=_numero(q.get("lat")), lon=_numero(q.get("lon")),
                                       radio_m=_numero(q.get("radio")) or 0,
                                       limite=int(_numero(q.get("limite")) or recursos.LIMITE_DEFECTO),
                                       desde=int(_numero(q.get("desde")) or 0)))
    except recursos.ComunaDesconocida as exc:
        return _no_encontrado(exc, "la comuna")
    except recursos.RecursoDesconocido as exc:
        return _no_encontrado(exc, "el recurso")
    if q.get("formato") == "geojson":
        return JSONResponse(recursos.geojson(r), media_type="application/geo+json")
    return JSONResponse(r)


def _comuna_o_404(request: Request) -> dict[str, Any] | JSONResponse:
    try:
        return recursos.resolver(request.path_params["comuna"])
    except recursos.ComunaDesconocida as exc:
        return _no_encontrado(exc, "la comuna")


async def accion_preguntar(request: Request) -> JSONResponse:
    from hif.zona import contrato
    c = _comuna_o_404(request)
    if isinstance(c, JSONResponse):
        return c
    cuerpo = await _cuerpo(request)
    if isinstance(cuerpo, JSONResponse):
        return cuerpo
    pregunta = str(cuerpo.get("pregunta") or "").strip()[:LARGO_MAXIMO]
    if not pregunta:
        return JSONResponse({"error": "Escribe una pregunta."}, status_code=400)
    direccion = str(cuerpo.get("lugar") or "").strip()[:200]
    lugar = f"{direccion}, {c['nombre']}" if direccion else c["nombre"]
    try:
        r = await run_in_threadpool(contrato.preguntar, pregunta, str(cuerpo.get("perfil") or ""), lugar,
                                    str(cuerpo.get("lente") or c.get("lente") or ""))
    except Exception as exc:
        log.exception("preguntar falló")
        return JSONResponse({"error": f"Algo falló en la investigación: {exc}"}, status_code=500)
    return JSONResponse(r)


async def accion_reclamar(request: Request) -> JSONResponse:
    from hif.zona import hallazgos
    c = _comuna_o_404(request)
    if isinstance(c, JSONResponse):
        return c
    cuerpo = await _cuerpo(request)
    if isinstance(cuerpo, JSONResponse):
        return cuerpo
    descripcion = str(cuerpo.get("descripcion") or "").strip()[:LARGO_MAXIMO]
    if not descripcion:
        return JSONResponse({"error": "Falta la descripción del problema."}, status_code=400)
    return JSONResponse(hallazgos.hallazgo(str(cuerpo.get("tipo") or ""), descripcion, comuna=c["nombre"]))


async def accion_plan(request: Request) -> JSONResponse:
    from hif.zona import actuar
    c = _comuna_o_404(request)
    if isinstance(c, JSONResponse):
        return c
    cuerpo = await _cuerpo(request)
    if isinstance(cuerpo, JSONResponse):
        return cuerpo
    lugar = cuerpo.get("lugar") if isinstance(cuerpo.get("lugar"), dict) else {}
    try:
        entrada = actuar.normalizar({**cuerpo, "lugar": {**lugar, "comuna": c["nombre"]}})
    except actuar.EntradaInvalida as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse(actuar.plan(entrada))


async def accion_comparar(request: Request) -> JSONResponse:
    c = _comuna_o_404(request)
    if isinstance(c, JSONResponse):
        return c
    cuerpo = await _cuerpo(request)
    if isinstance(cuerpo, JSONResponse):
        return cuerpo
    otras = [str(x) for x in cuerpo.get("con") or [] if str(x).strip()] if isinstance(cuerpo.get("con"), list) else []
    if not 1 <= len(otras) <= 9:
        return JSONResponse({"error": "Indica entre 1 y 9 comunas en «con»."}, status_code=400)
    return JSONResponse(await run_in_threadpool(recursos.comparar, c["nombre"], otras))


async def proyecto(request: Request) -> JSONResponse:
    r = await run_in_threadpool(recursos.proyecto, request.path_params["id"])
    if r is None:
        return JSONResponse({"error": f"No encontré el proyecto «{request.path_params['id']}» en lo precargado. "
                                      "Usa seia:<id> o sma:<id>."}, status_code=404)
    return JSONResponse(r)


async def proyecto_fiscalizacion(request: Request) -> JSONResponse:
    from hif.zona import herramientas
    id_ = request.path_params["id"]
    base = await run_in_threadpool(recursos.proyecto, id_)
    zona = base["comuna"]["slug"] if base else ""
    return JSONResponse(await run_in_threadpool(herramientas.fiscalizacion, id_, zona))


async def proyecto_satelite(request: Request) -> JSONResponse:
    from hif.zona import herramientas
    return JSONResponse(await run_in_threadpool(herramientas.imagen_satelital, request.path_params["id"], ""))


RUTAS = [
    Route("/v1/comunas", comunas_lista),
    Route("/v1/comunas/{comuna}", comuna_ficha),
    Route("/v1/comunas/{comuna}/preguntar", accion_preguntar, methods=["POST"]),
    Route("/v1/comunas/{comuna}/reclamar", accion_reclamar, methods=["POST"]),
    Route("/v1/comunas/{comuna}/plan-de-accion", accion_plan, methods=["POST"]),
    Route("/v1/comunas/{comuna}/comparar", accion_comparar, methods=["POST"]),
    Route("/v1/comunas/{comuna}/{recurso}", comuna_recurso),
    Route("/v1/proyectos/{id}", proyecto),
    Route("/v1/proyectos/{id}/fiscalizacion", proyecto_fiscalizacion),
    Route("/v1/proyectos/{id}/satelite", proyecto_satelite),
]
