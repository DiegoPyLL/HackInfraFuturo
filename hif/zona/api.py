"""API local del agente de zonas, para el dashboard (`dashboard/`, `pnpm dev`).

    python -m hif.zona.api            # http://127.0.0.1:8765
    curl -N -X POST localhost:8765/api/investigar -H 'content-type: application/json' \
         -d '{"lugar": "Buin", "pregunta": "¿Qué van a construir cerca de mi casa?"}'

`POST /api/investigar` responde un evento JSON por línea (NDJSON) a medida que avanza cada etapa, así la pantalla
muestra el progreso en vivo. `POST /api/preguntar` responde lo mismo de una vez, en el contrato del chat «Lo que viene»
(#33). Las herramientas del agente también se pueden llamar sueltas:

    GET /api/herramientas/proyectos?lente=mar&lat=-41.77&lon=-73.13&radio=10000
    GET /api/herramientas/indicadores?lente=industria&zona=Mejillones
    GET /api/herramientas/fiscalizacion?proyecto=seia:891
    GET /api/herramientas/imagen_satelital?zona=Calbuco      (o ?proyecto=seia:2131976603)
    GET /api/cielo/calbuco/antes.png                         (miniaturas de la capa Cielo, #39)
    GET /api/herramientas/afectacion?lente=industria&zona=Mejillones
    GET /api/herramientas/reportes?lente=mar&zona=Calbuco      (reportes de vecinos, no verificados: capa Calle)
    GET /api/mapa/config                → {proveedor: google3d | ion | osm, cesium_token, google_key}

Solo escucha en 127.0.0.1: es para uso local.
"""

from __future__ import annotations

import argparse
import json
import logging
from typing import Any

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, StreamingResponse
from starlette.routing import Route

from hif import config
from hif.zona import afectacion, contrato, herramientas, investigar, lentes, llm, paginas, plan

log = logging.getLogger("hif.zona.api")
LARGO_MAXIMO = 500

EJEMPLOS = [
    {"lugar": "Buin", "pregunta": "¿Qué van a construir cerca de mi casa?", "perfil": "vivo_aqui"},
    {"lugar": "Alto Jahuel, Buin", "pregunta": "¿Hay riesgo de incendios, inundaciones o relaves cerca?",
     "perfil": "busco_vivir"},
    {"lugar": "Avenida Libertador Bernardo O'Higgins 3500, Estación Central",
     "pregunta": "¿Cuántos pisos pueden construir al lado?", "perfil": "vivo_aqui"},
    {"lugar": "Mejillones", "pregunta": "¿Qué proyectos industriales vienen y qué han cumplido los que ya están?",
     "perfil": "vivo_aqui", "lente": "industria"},
    {"lugar": "Calbuco", "pregunta": "Soy pescador: ¿cuántas concesiones de acuicultura nuevas vienen y quién ha sido "
                                     "sancionado?", "perfil": "trabajo_aqui", "lente": "mar"},
    {"lugar": "Buin", "pregunta": "¿Cuándo puedo opinar sobre el nuevo plan regulador?", "perfil": "vivo_aqui"},
]


def _linea(evento: dict[str, Any]) -> bytes:
    return (json.dumps(evento, ensure_ascii=False, default=str) + "\n").encode()


def configuracion_mapa() -> dict[str, Any]:
    """Solo llaves de NAVEGADOR (restringidas por dominio): Google 3D si hay llave, si no Cesium ion, si no OSM."""
    google = config.value("GOOGLE_MAPS_BROWSER_KEY")
    ion = config.value("CESIUM_ION_TOKEN")
    return {"proveedor": "google3d" if google else "ion" if ion else "osm",
            "google_key": google or None, "cesium_token": ion or None}


async def salud(_: Request) -> JSONResponse:
    return JSONResponse({"ok": True, "ia": llm.disponible(), "firecrawl": paginas.disponible(),
                         "globo": configuracion_mapa()["proveedor"],
                         "modelo": llm.MODELO, "modelo_rapido": llm.MODELO_RAPIDO,
                         "tipos": plan.NOMBRES, "perfiles": plan.PERFILES, "lentes": lentes.LENTES,
                         "precargas": lentes.precargas(), "estados": herramientas.ESTADOS, "ejemplos": EJEMPLOS})


async def investigar_ruta(request: Request) -> StreamingResponse | JSONResponse:
    try:
        cuerpo = await request.json()
    except ValueError:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    pregunta = str(cuerpo.get("pregunta") or "").strip()[:LARGO_MAXIMO]
    lugar = str(cuerpo.get("lugar") or "").strip()[:200]
    perfil = str(cuerpo.get("perfil") or "").strip()
    lente = str(cuerpo.get("lente") or "").strip()
    if not pregunta:
        return JSONResponse({"error": "Escribe una pregunta."}, status_code=400)

    def eventos():
        try:
            for e in investigar.investigar(pregunta, lugar, perfil, lente=lente):
                yield _linea(e)
        except Exception as exc:  # noqa: BLE001  (el error llega a la pantalla como evento)
            log.exception("investigación falló")
            yield _linea({"evento": "error", "mensaje": f"Algo falló en la investigación: {exc}"})

    return StreamingResponse(eventos(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


async def preguntar_ruta(request: Request) -> JSONResponse:
    """Contrato del chatbot: {"pregunta", "perfil": vecino|municipio|profesional|<perfil del motor>, "lugar"?, "lente"?}."""
    try:
        cuerpo = await request.json()
    except ValueError:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    pregunta = str(cuerpo.get("pregunta") or "").strip()[:LARGO_MAXIMO]
    if not pregunta:
        return JSONResponse({"error": "Escribe una pregunta."}, status_code=400)
    try:
        r = await run_in_threadpool(contrato.preguntar, pregunta, str(cuerpo.get("perfil") or ""),
                                    str(cuerpo.get("lugar") or "")[:200], str(cuerpo.get("lente") or ""))
    except Exception as exc:  # noqa: BLE001
        log.exception("preguntar falló")
        return JSONResponse({"error": f"Algo falló en la investigación: {exc}"}, status_code=500)
    return JSONResponse(r)


def _numero(request: Request, nombre: str, defecto: float | None = None) -> float | None:
    valor = request.query_params.get(nombre)
    try:
        return float(valor) if valor not in (None, "") else defecto
    except ValueError:
        return defecto


async def proyectos_ruta(request: Request) -> JSONResponse:
    lat, lon = _numero(request, "lat"), _numero(request, "lon")
    zona = request.query_params.get("zona", "")
    if (lat is None or lon is None) and zona and (p := lentes.precarga_para(zona)):
        lat, lon = p["centroide"]
    if lat is None or lon is None:
        return JSONResponse({"error": "Falta lat y lon (o una zona precargada)."}, status_code=400)
    r = await run_in_threadpool(herramientas.buscar_proyectos, request.query_params.get("lente", "ciudad"), lat, lon,
                                int(_numero(request, "radio", 0) or 0), comuna=zona)
    return JSONResponse(r)


async def indicadores_ruta(request: Request) -> JSONResponse:
    return JSONResponse(herramientas.indicadores(request.query_params.get("lente", "ciudad"),
                                                 request.query_params.get("zona", ""),
                                                 lat=_numero(request, "lat"), lon=_numero(request, "lon")))


async def afectacion_ruta(request: Request) -> JSONResponse:
    lat, lon = _numero(request, "lat"), _numero(request, "lon")
    zona = request.query_params.get("zona", "")
    if (lat is None or lon is None) and zona and (p := lentes.precarga_para(zona)):
        lat, lon = p["centroide"]
    if lat is None or lon is None:
        return JSONResponse({"error": "Falta lat y lon (o una zona precargada)."}, status_code=400)
    r = await run_in_threadpool(afectacion.afectacion, request.query_params.get("lente", "industria"), lat, lon,
                                int(_numero(request, "radio", 0) or 0), comuna=zona)
    return JSONResponse(r)


async def mapa_config(_: Request) -> JSONResponse:
    return JSONResponse(configuracion_mapa(), headers={"Cache-Control": "no-store"})


async def fiscalizacion_ruta(request: Request) -> JSONResponse:
    proyecto = request.query_params.get("proyecto", "").strip()
    if not proyecto:
        return JSONResponse({"error": "Falta proyecto (id SEIA, id SMA o nombre)."}, status_code=400)
    return JSONResponse(herramientas.fiscalizacion(proyecto, request.query_params.get("zona", "")))


async def reportes_ruta(request: Request) -> JSONResponse:
    """Reportes de vecinos (capa Calle, #38): resumen, lista y la capa GeoJSON del mapa. No verificados."""
    from hif import calle

    lente = request.query_params.get("lente") or None
    if lente is not None and lente not in calle.LENTES:
        return JSONResponse({"error": "La lente debe ser ciudad, industria o mar."}, status_code=400)
    lat, lon = _numero(request, "lat"), _numero(request, "lon")
    zona = request.query_params.get("zona", "")
    if (lat is None or lon is None) and zona and (p := lentes.precarga_para(zona)):
        lat, lon = p["centroide"]
    r = await run_in_threadpool(calle.reportes_vecinos, lat, lon, _numero(request, "radio") or calle.RADIO_M, lente,
                                request.query_params.get("proyecto") or None)
    return JSONResponse({**r, "capa": calle.capa_reportes(r)})


async def imagen_satelital_ruta(request: Request) -> JSONResponse:
    proyecto, zona = request.query_params.get("proyecto", "").strip(), request.query_params.get("zona", "").strip()
    if not (proyecto or zona):
        return JSONResponse({"error": "Falta proyecto (id SEIA, nombre o lugar) o zona."}, status_code=400)
    return JSONResponse(await run_in_threadpool(herramientas.imagen_satelital, proyecto, zona))


async def cielo_imagen(request: Request):
    from hif.lentes import cielo
    ruta = cielo.ruta_imagen(request.path_params["lugar"], request.path_params["archivo"])
    if not ruta:
        return JSONResponse({"error": "No hay esa imagen."}, status_code=404)
    return FileResponse(ruta, media_type="image/png")


app = Starlette(routes=[
    Route("/api/salud", salud),
    Route("/api/investigar", investigar_ruta, methods=["POST"]),
    Route("/api/preguntar", preguntar_ruta, methods=["POST"]),
    Route("/api/herramientas/proyectos", proyectos_ruta),
    Route("/api/herramientas/indicadores", indicadores_ruta),
    Route("/api/herramientas/fiscalizacion", fiscalizacion_ruta),
    Route("/api/herramientas/imagen_satelital", imagen_satelital_ruta),
    Route("/api/cielo/{lugar}/{archivo}", cielo_imagen),
    Route("/api/herramientas/afectacion", afectacion_ruta),
    Route("/api/herramientas/reportes", reportes_ruta),
    Route("/api/mapa/config", mapa_config),
])


def main() -> None:
    import uvicorn
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8765)
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="info")


if __name__ == "__main__":
    main()
