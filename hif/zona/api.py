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
    GET /api/comunas?comuna=Mejillones  (o ?region=02 | ?region=todas) → comunas comparadas, para el globo (#128)
    GET /api/clima                      → pronóstico de 7 días por comuna (Open-Meteo, caché 3 h), filtro «Clima»
    GET /api/indice/metodo?comuna=Calbuco → cómo se calcula el índice, su validación con el ICVU y el ejemplo (/indice)

«Tu cuadra» (hif/zona/cuadra.py): un punto exacto del mapa en vez de toda la comuna, con datos abiertos y sin gasto:

    GET  /api/cuadra?lat=-33.452&lon=-70.683&radio=500   → población del Censo 2024 por manzana, proyectos y servicios
    GET  /api/cuadra/edificios?lat=…&lon=…&radio=300     → edificios de OpenStreetMap con sus pisos, para verlos en 3D
    GET  /api/cuadra/alturas?lat=…&lon=…&radio=300       → altura estimada desde satélite y año en que aparece cada uno
    GET  /api/cuadra/norma?lat=…&lon=…&radio=300         → altura que permite el plan regulador, donde el MINVU la publica
    GET  /api/proyecto/expediente?id=seia:2168781721     → lo guardado del expediente del SEIA: estado, inversión,
                                                           descripción y los últimos documentos (del almacén, sin red)
    POST /api/cuadra/simular  {lat, lon, pisos, viviendas, frente_m?, fondo_m?, altura_m?, radio?}
                                                         → sombra el 21 de junio, gente que llega, traslados y plazas
    POST /api/cuadra/interpretar  {lat, lon, radio?, simulacion?, permiso?}
                                                         → qué significa lo encontrado y qué pasos dar (denuncia,
                                                           observación, solicitud), con su canal, plazo y borrador

El agente de ElevenLabs (hif/zona/voz.py) conversa desde el navegador; estas rutas le dan lo que necesita:

    GET  /api/voz/sesion   → {signed_url}  (503 si falta ELEVENLABS_API_KEY o ELEVENLABS_AGENT_ID)
    POST /api/voz/leer     {frases: [{tono, texto}]} → audio/mpeg (voz a7NxsR5B1mpwgpVa10g3, eleven_v4)
    POST /api/hallazgo     {tipo, descripcion, lugar?, guardar?} → tarjeta con a quién acudir y el borrador
    POST /api/comparar     {lugares: [...]} → {resumen, con_ia}  (reporte conjunto de 2 a 6 lugares)

Después del reporte, «Toma acción» (hif/zona/actuar.py):

    POST /api/actuar       {lugar, datos, proyectos, hallazgos, sugerido, acciones} → {pasos, emergencias, aviso}
    POST /api/mensaje      {texto, lat?, lon?, lugar?} → mensaje anónimo a los vecinos (capa Calle, no verificado)

Documentación (OpenAPI 3.1: FastAPI para /v1, hif/zona/openapi.py para /api):

    GET  /api/openapi.json → la especificación
    GET  /api/docs         → Swagger UI   ·   GET /api/redoc → ReDoc

La API por comuna y recurso, para personas y agentes (hif/zona/api_v1.py):

    GET  /v1/comunas/ñuñoa/hospitales     (y proyectos, sanciones, derechos-agua, comisarias…)
    POST /v1/comunas/ñuñoa/preguntar      (y reclamar, plan-de-accion, comparar)

El servidor MCP (hif/servidor_mcp.py: ley chilena y las herramientas por comuna) en la misma app, por HTTP:

    POST /mcp                              (streamable HTTP, sin sesiones, con tope por IP): todo
    POST /mcp/ley                          solo la ley chilena (8 herramientas)
    POST /mcp/lugares                      solo lugares de Chile (19 herramientas, sin las antiguas por lente)

Por defecto escucha solo en 127.0.0.1 (uso local). En un servidor: `--host 0.0.0.0`, el puerto sale de `--port` o de
`PORT`, y `ZONA_PUBLICO=1` deja el sitio sin gasto: solo lo precargado, sin servicios pagados y con tope por IP
(hif/zona/publico.py, docs/DESPLIEGUE.md).
"""

from __future__ import annotations

import argparse
import contextlib
import json
import logging
import os
from typing import Any

from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, Response, StreamingResponse
from starlette.responses import JSONResponse as _JSONResponse
from starlette.routing import Route

from hif import config, consultas, llaves
from hif.zona import (actuar, afectacion, alturas, api_consultas, api_v1, cerebros, clima, comparar, comunas, contrato, cuadra,
                      edificios, hallazgos, herramientas, interpretar, investigar, lentes, llm, metodo, metricas, norma,
                      noticias, openapi, paginas, plan, publico, salud_datos, simular, voz)

log = logging.getLogger("hif.zona.api")


class JSONResponse(_JSONResponse):
    """En el sitio público, los titulares personas naturales no salen con nombre (hif/zona/publico.py)."""

    def render(self, content: Any) -> bytes:
        return super().render(publico.anonimizar(content) if publico.activo() else content)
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
    if publico.activo():
        evento = publico.anonimizar(evento)
    return (json.dumps(evento, ensure_ascii=False, default=str) + "\n").encode()


def _demasiadas() -> JSONResponse:
    return JSONResponse({"error": publico.DEMASIADAS}, status_code=429, headers={"Retry-After": str(publico.VENTANA_S)})


def configuracion_mapa() -> dict[str, Any]:
    """Solo llaves de NAVEGADOR (restringidas por dominio): Google 3D si hay llave, si no Cesium ion, si no OSM."""
    google = config.value("GOOGLE_MAPS_BROWSER_KEY")
    ion = config.value("CESIUM_ION_TOKEN")
    return {"proveedor": "google3d" if google else "ion" if ion else "osm",
            "google_key": google or None, "cesium_token": ion or None}


async def salud(_: Request) -> JSONResponse:
    return JSONResponse({"ok": True, "publico": publico.activo(), "ia": llm.disponible(), "firecrawl": paginas.disponible(), "noticias": noticias.disponible(),
                         "globo": configuracion_mapa()["proveedor"], "voz": voz.disponible(),
                         "narrar": voz.puede_narrar(), "narrar_solo": not publico.activo(), "donar": _enlace_donar(),
                         "agente": {"nombre": voz.NOMBRE_AGENTE, "saludo": voz.PRIMER_MENSAJE},
                         "investigador": cerebros.disponible(),  # qué modelo mueve el agente: claude, mistral o ""
                         "modelo": llm.MODELO, "modelo_rapido": llm.MODELO_RAPIDO,
                         "tipos": plan.NOMBRES, "perfiles": plan.PERFILES, "lentes": lentes.LENTES,
                         "precargas": lentes.precargas(), "estados": herramientas.ESTADOS, "ejemplos": EJEMPLOS})


async def investigar_ruta(request: Request) -> StreamingResponse | JSONResponse:
    if publico.limitado(request):
        return _demasiadas()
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
    """Contrato de respuesta (hif/zona/contrato.py): {"pregunta", "perfil": vecino|municipio|profesional|<perfil del motor>, "lugar"?, "lente"?}."""
    if publico.limitado(request):
        return _demasiadas()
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


async def comunas_ruta(request: Request) -> JSONResponse:
    q = request.query_params
    return JSONResponse(await run_in_threadpool(comunas.mapa, q.get("region", ""), q.get("comuna", "")))


async def clima_ruta(request: Request) -> JSONResponse:
    return JSONResponse(await run_in_threadpool(clima.mapa))


# ---------- «Tu cuadra»: un punto exacto del mapa ----------

VECES_CUADRA = 4  # datos abiertos y con caché: cuatro veces el tope de las preguntas, en una cuenta aparte


async def cuadra_ruta(request: Request) -> JSONResponse:
    """Lo que hay alrededor de un punto: manzanas del Censo 2024, proyectos, salud, Carabineros y plazas."""
    if publico.limitado(request, "cuadra", VECES_CUADRA):
        return _demasiadas()
    q = request.query_params
    try:
        lat, lon, radio = cuadra.validar(q.get("lat"), q.get("lon"), q.get("radio"))
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse(await run_in_threadpool(cuadra.resumen, lat, lon, radio))


async def cuadra_edificios(request: Request) -> JSONResponse:
    """Edificios de OpenStreetMap alrededor de un punto, con pisos o altura cuando están anotados."""
    if publico.limitado(request, "cuadra", VECES_CUADRA):
        return _demasiadas()
    q = request.query_params
    try:
        lat, lon, radio = cuadra.validar(q.get("lat"), q.get("lon"), q.get("radio") or 300)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    try:
        return JSONResponse(await run_in_threadpool(edificios.edificios, lat, lon, radio))
    except edificios.SinServicio:
        log.warning("Overpass no respondió para %s,%s", lat, lon)
        return JSONResponse({"error": "OpenStreetMap no respondió ahora. Prueba de nuevo en un momento."}, status_code=502)


async def cuadra_alturas(request: Request) -> JSONResponse:
    """Altura estimada desde satélite (Google Open Buildings 2.5D) y año en que aparece cada edificio. Es ≈."""
    if publico.limitado(request, "cuadra", VECES_CUADRA):
        return _demasiadas()
    q = request.query_params
    try:
        lat, lon, radio = cuadra.validar(q.get("lat"), q.get("lon"), q.get("radio") or 300)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    try:
        return JSONResponse(await run_in_threadpool(alturas.estimar, lat, lon, radio))
    except cuadra.SinServicio:
        log.warning("No se pudieron estimar alturas para %s,%s", lat, lon)
        return JSONResponse({"error": "No pudimos leer las alturas estimadas ahora. Prueba de nuevo en un momento."},
                            status_code=502)


async def cuadra_norma(request: Request) -> JSONResponse:
    """La zona del plan regulador en el punto y su altura máxima, donde el MINVU la publica."""
    if publico.limitado(request, "cuadra", VECES_CUADRA):
        return _demasiadas()
    q = request.query_params
    try:
        lat, lon, radio = cuadra.validar(q.get("lat"), q.get("lon"), q.get("radio") or 300)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    try:
        return JSONResponse(await run_in_threadpool(norma.norma, lat, lon, min(radio, edificios.RADIO_MAXIMO)))
    except cuadra.SinServicio:
        log.warning("GeoIDE no respondió para %s,%s", lat, lon)
        return JSONResponse({"error": "GeoIDE (MINVU) no respondió ahora. Prueba de nuevo en un momento."}, status_code=502)


async def cuadra_simular(request: Request) -> JSONResponse:
    """Simula un edificio en un punto: sombra, gente que llega, traslados y plazas. No es un dato del proyecto."""
    if publico.limitado(request, "cuadra", VECES_CUADRA):
        return _demasiadas()
    try:
        cuerpo = await request.json()
    except ValueError:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    try:
        entrada = simular.normalizar(cuerpo)
    except simular.EntradaInvalida as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse(await run_in_threadpool(simular.simular, entrada))


async def cuadra_interpretar(request: Request) -> JSONResponse:
    """Qué significa lo recolectado en el punto y qué puede hacer la persona: señales, pasos con borrador y una
    explicación en simple (con IA si hay; si no, armada con las señales). Nunca se envía nada por ella."""
    if publico.limitado(request, "cuadra", VECES_CUADRA):
        return _demasiadas()
    try:
        cuerpo = await request.json()
    except ValueError:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    try:
        entrada = interpretar.normalizar(cuerpo)
    except interpretar.EntradaInvalida as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse(await run_in_threadpool(interpretar.interpretar, entrada))


async def metodo_ruta(request: Request) -> JSONResponse:
    """Cómo se calcula el índice comparativo (página /indice), con el ejemplo de `?comuna=`. Sin red."""
    return JSONResponse(await run_in_threadpool(metodo.metodo, request.query_params.get("comuna", "")))


async def proyecto_expediente(request: Request) -> JSONResponse:
    """Lo que el almacén tiene del expediente de un proyecto del SEIA (hif/lentes/seia_expediente.py). Sin red."""
    from hif.lentes import seia_expediente
    try:
        return JSONResponse(await run_in_threadpool(seia_expediente.resumen, request.query_params.get("id", "")))
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


async def metricas_ruta(_: Request) -> JSONResponse:
    """Métricas de todo lo precargado (hif/zona/metricas.py): sin red, recalculadas como mucho una vez por minuto."""
    return JSONResponse(await run_in_threadpool(metricas.metricas))


async def salud_datos_ruta(_: Request) -> JSONResponse:
    """Salud de los datos (hif/zona/salud_datos.py): la última medición guardada en data/salud/estado.json."""
    return JSONResponse(await run_in_threadpool(salud_datos.estado))


async def salud_datos_limites(_: Request) -> JSONResponse:
    """Polígonos de las 345 comunas con su código, para pintar el mapa de la salud de los datos."""
    return JSONResponse(await run_in_threadpool(salud_datos.limites))


async def salud_datos_historial(_: Request) -> JSONResponse:
    """Una línea por medición (data/salud/historial.jsonl): cómo avanza lo que sabemos."""
    return JSONResponse({"mediciones": await run_in_threadpool(salud_datos.historial)})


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


SIN_CUPO_VOZ = "La voz se usó mucho hoy y está apagada hasta mañana. Puedes seguir preguntando por escrito."


def _enlace_donar() -> str:
    """El enlace para donar (BARRIOSCOPIO_DONAR_URL): la portada lo muestra en «Ayúdanos a mantener Barrioscopio».
    Solo https, para que una variable mal puesta no termine como un enlace raro en la pantalla."""
    url = os.environ.get("BARRIOSCOPIO_DONAR_URL", "").strip()
    return url if url.startswith("https://") else ""


async def voz_sesion(request: Request) -> JSONResponse:
    if not voz.disponible():
        return JSONResponse({"error": SIN_CUPO_VOZ if publico.voz() else
                             "El agente de voz no está configurado (ELEVENLABS_API_KEY y ELEVENLABS_AGENT_ID "
                             "en .env.local; el agente se crea con scripts/crear_agente_voz.py)."},
                            status_code=503)
    if publico.limitado(request, "voz"):
        return _demasiadas()
    if not voz.cobrar_sesion():  # el cupo diario del sitio público
        return JSONResponse({"error": SIN_CUPO_VOZ}, status_code=503)
    try:
        url = await run_in_threadpool(voz.sesion)
    except Exception as exc:  # noqa: BLE001
        log.exception("no se pudo abrir la sesión del agente")
        return JSONResponse({"error": f"ElevenLabs no abrió la conversación: {exc}"}, status_code=502)
    return JSONResponse({"signed_url": url}, headers={"Cache-Control": "no-store"})


async def voz_leer(request: Request) -> Response:
    if not voz.puede_narrar():
        return JSONResponse({"error": SIN_CUPO_VOZ if publico.voz() else
                             "Falta ELEVENLABS_API_KEY para leer en voz alta."}, status_code=503)
    if publico.limitado(request, "voz"):
        return _demasiadas()
    try:
        cuerpo = await request.json()
    except ValueError:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    frases = cuerpo.get("frases") if isinstance(cuerpo, dict) else None
    if not isinstance(frases, list) or not voz.texto_narrado([f for f in frases if isinstance(f, dict)]):
        return JSONResponse({"error": "No hay nada que leer."}, status_code=400)
    if not voz.cobrar_caracteres(len(voz.texto_narrado([f for f in frases if isinstance(f, dict)]))):
        return JSONResponse({"error": SIN_CUPO_VOZ}, status_code=503)
    try:
        audio = await run_in_threadpool(voz.narrar, [f for f in frases if isinstance(f, dict)])
    except Exception as exc:  # noqa: BLE001  (por ejemplo, el modelo eleven_v4 no está en la cuenta)
        log.exception("no se pudo narrar")
        return JSONResponse({"error": f"ElevenLabs no pudo leer el reporte: {exc}"}, status_code=502)
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})


async def comparar_ruta(request: Request) -> JSONResponse:
    """Resumen comparativo del reporte conjunto: {lugares: [{nombre, pregunta, respuesta, metricas, puntos, hallazgos,
    accion}]} → {resumen, con_ia, motivo?}. Las cifras del resumen se revisan con código (hif/zona/comparar.py)."""
    if publico.limitado(request):
        return _demasiadas()
    try:
        cuerpo = await request.json()
    except ValueError:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    try:
        lugares = comparar.normalizar(cuerpo)
    except comparar.EntradaInvalida as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse(await run_in_threadpool(comparar.comparar, lugares))


async def hallazgo_ruta(request: Request) -> JSONResponse:
    try:
        cuerpo = await request.json()
    except ValueError:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    descripcion = str(cuerpo.get("descripcion") or "").strip()
    if not descripcion:
        return JSONResponse({"error": "Falta la descripción del hallazgo."}, status_code=400)
    lugar = str(cuerpo.get("lugar") or "").strip()[:200]
    h = hallazgos.hallazgo(str(cuerpo.get("tipo") or ""), descripcion, comuna=lugar)
    if cuerpo.get("guardar") is True and publico.activo():
        h["error_guardar"] = publico.SIN_GUARDAR
    elif cuerpo.get("guardar") is True:  # solo si la persona lo pidió: reporte de vecino anónimo (capa Calle)
        from hif import calle
        lat, lon = cuerpo.get("lat"), cuerpo.get("lon")
        try:
            r = await run_in_threadpool(lambda: calle.procesar_reporte(
                texto=f"{h['etiqueta']}: {h['descripcion']}",
                lat=float(lat) if isinstance(lat, (int, float)) else None,
                lon=float(lon) if isinstance(lon, (int, float)) else None,
                direccion=lugar))
            h["guardado"] = r.get("id")
        except calle.ReporteInvalido as exc:
            h["error_guardar"] = str(exc)
        except Exception:  # noqa: BLE001
            log.exception("no se pudo guardar el hallazgo")
            h["error_guardar"] = "No pudimos guardarlo ahora. Intenta de nuevo en un momento."
    return JSONResponse(h)


async def actuar_ruta(request: Request) -> JSONResponse:
    """«Toma acción»: el plan de pasos del reporte. Sin datos personales: la carta se firma en el navegador."""
    try:
        cuerpo = await request.json()
    except ValueError:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    try:
        entrada = actuar.normalizar(cuerpo)
    except actuar.EntradaInvalida as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse(actuar.plan(entrada))


async def mejoras_ruta(request: Request) -> JSONResponse:
    """`/mejoras` en el chat (hif/zona/mejoras.py). POST guarda una sugerencia para el equipo; GET las lista, solo
    fuera del sitio público."""
    from hif.zona import mejoras
    if request.method == "GET":
        if publico.activo():
            return JSONResponse({"error": "Las sugerencias solo las lee el equipo."}, status_code=403)
        return JSONResponse({"mejoras": await run_in_threadpool(mejoras.listar), "archivo": str(mejoras.ruta())})
    if publico.limitado(request, "mejoras"):
        return _demasiadas()
    try:
        cuerpo = await request.json()
    except ValueError:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    if not isinstance(cuerpo, dict):
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    try:
        fila = await run_in_threadpool(lambda: mejoras.guardar(
            str(cuerpo.get("texto") or ""), lugar=str(cuerpo.get("lugar") or ""),
            pregunta=str(cuerpo.get("pregunta") or ""), pantalla=str(cuerpo.get("pantalla") or ""),
            motivo=str(cuerpo.get("motivo") or "sugerencia"), consulta=str(cuerpo.get("consulta") or "")))
    except mejoras.MejoraInvalida as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse({"id": fila["id"], "texto": fila["texto"], "guardada": True})


async def mensaje_ruta(request: Request) -> JSONResponse:
    """Un mensaje anónimo a los vecinos: queda en el mapa como reporte de la capa Calle, sin RUT, correos ni teléfonos."""
    if publico.activo():
        return JSONResponse({"error": publico.SIN_GUARDAR}, status_code=403)
    from hif import calle
    try:
        cuerpo = await request.json()
    except ValueError:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    texto = str(cuerpo.get("texto") or "").strip() if isinstance(cuerpo, dict) else ""
    if not texto:
        return JSONResponse({"error": "Escribe el mensaje."}, status_code=400)
    lat, lon = cuerpo.get("lat"), cuerpo.get("lon")
    try:
        r = await run_in_threadpool(lambda: calle.procesar_reporte(
            texto=texto, lat=float(lat) if isinstance(lat, (int, float)) else None,
            lon=float(lon) if isinstance(lon, (int, float)) else None,
            direccion=str(cuerpo.get("lugar") or "").strip()[:200] or None))
    except calle.ReporteInvalido as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except Exception:  # noqa: BLE001
        log.exception("no se pudo guardar el mensaje")
        return JSONResponse({"error": "No pudimos guardarlo ahora. Intenta de nuevo en un momento."}, status_code=502)
    return JSONResponse({"id": r["id"], "texto": r["texto"], "verificado": False})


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


@contextlib.asynccontextmanager
async def _ciclo(_app):
    """Arranca el servidor MCP montado en /mcp (hif/servidor_mcp.py) junto con la API y, si hay llave de Firecrawl,
    trae al almacén lo que detectan los monitores (hif/monitores.py): al partir y cada `MONITORES_CADA_H` horas."""
    import asyncio
    import contextlib

    from hif import monitores, servidor_mcp
    horas = monitores.cada_horas()
    vigia = asyncio.create_task(monitores.vigilar(horas)) if horas else None
    try:
        async with servidor_mcp.ciclo_http():
            yield
    finally:
        if vigia is not None:
            vigia.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await vigia


def _rutas_mcp():
    """/mcp (todo), /mcp/ley (solo ley chilena) y /mcp/lugares (solo lugares): hif/servidor_mcp.py."""
    from hif import servidor_mcp
    return servidor_mcp.rutas_http()


app = FastAPI(title="Lo que viene · API", version=openapi.VERSION, openapi_url="/api/openapi.json",
              docs_url="/api/docs", redoc_url="/api/redoc", swagger_ui_oauth2_redirect_url=None, lifespan=_ciclo,
              routes=[
    *_rutas_mcp(),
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
    Route("/api/comunas", comunas_ruta),
    Route("/api/clima", clima_ruta),
    Route("/api/cuadra", cuadra_ruta),
    Route("/api/cuadra/edificios", cuadra_edificios),
    Route("/api/cuadra/alturas", cuadra_alturas),
    Route("/api/cuadra/norma", cuadra_norma),
    Route("/api/cuadra/simular", cuadra_simular, methods=["POST"]),
    Route("/api/cuadra/interpretar", cuadra_interpretar, methods=["POST"]),
    Route("/api/proyecto/expediente", proyecto_expediente),
    Route("/api/metricas", metricas_ruta),
    Route("/api/indice/metodo", metodo_ruta),
    Route("/api/salud-datos", salud_datos_ruta),
    Route("/api/salud-datos/limites", salud_datos_limites),
    Route("/api/salud-datos/historial", salud_datos_historial),
    Route("/api/voz/sesion", voz_sesion),
    Route("/api/voz/leer", voz_leer, methods=["POST"]),
    Route("/api/hallazgo", hallazgo_ruta, methods=["POST"]),
    Route("/api/comparar", comparar_ruta, methods=["POST"]),
    Route("/api/actuar", actuar_ruta, methods=["POST"]),
    Route("/api/mensaje", mensaje_ruta, methods=["POST"]),
    *api_consultas.RUTAS,
    Route("/api/mejoras", mejoras_ruta, methods=["GET", "POST"]),
])
api_v1.instalar(app)
# cada request a /api, /v1 y /mcp queda en la bitácora (hif/consultas.py), con su id en la cabecera X-Solicitud-Id
# la llave de quien llama a /v1 y /mcp (hif/llaves.py): opcional, o exigida con API_LLAVES=exigir. Va por dentro
# de la bitácora, para que un 401 o un 429 por tope también queden anotados
app.add_middleware(llaves.Llaves)
app.add_middleware(consultas.Bitacora)


def _especificacion() -> dict[str, Any]:
    if app.openapi_schema is None:
        app.openapi_schema = openapi.combinar(app)
    return app.openapi_schema


app.openapi = _especificacion


def main() -> None:
    import uvicorn
    p = argparse.ArgumentParser()
    p.add_argument("--host", default=os.environ.get("ZONA_API_HOST", "127.0.0.1"),
                   help="0.0.0.0 para atender desde afuera (servidor); por defecto solo este computador")
    p.add_argument("--port", type=int, default=int(os.environ.get("PORT") or 8765))
    p.add_argument("--recargar", action="store_true",
                   help="reinicia la API cuando cambia el código de hif/ y vuelve a leer el .env (lo usa pnpm dev)")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    if a.recargar:  # sin esto, una API levantada antes de un cambio sigue con el código viejo hasta reiniciarla
        uvicorn.run("hif.zona.api:app", host=a.host, port=a.port, log_level="info", reload=True,
                    reload_dirs=[str(config.ROOT / "hif")])
    else:
        uvicorn.run(app, host=a.host, port=a.port, log_level="info", proxy_headers=True, forwarded_allow_ips="*")


if __name__ == "__main__":
    main()
