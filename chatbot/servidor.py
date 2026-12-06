"""Servidor del chatbot: sirve la interfaz (static/) y responde preguntas con `hif.agente`.

    python -m chatbot.servidor            # usa el agente real (Claude + Croma; gasta créditos)
    python -m chatbot.servidor --demo     # respuestas de ejemplo, sin llaves ni créditos (para trabajar la interfaz)

Abre http://localhost:8080. Usa Starlette y uvicorn, que ya vienen con `mcp`: no hay dependencias nuevas.

Contrato de POST /api/preguntar  {"pregunta": str, "perfil": "vecino" | "municipio" | "profesional"}
Responde un JSON con: respuesta, citas[], advertencias[], fuentes[], costo_usd, y opcionalmente
ficha {capas[]}, mapa {lat, lon, etiqueta, puntos[]} y accion {titulo, destinatario, borrador}. La interfaz dibuja
ficha, mapa y acción solo si vienen: así el agente puede sumarlos de a poco sin tocar el front.

Capa Calle de «Lo que viene» (issue #38), página /calle:
  GET  /api/proyectos?lat&lon[&lente&radio_m&limite]   proyectos ✔ cercanos (motor del #33, vía calle.proyectos_cercanos)
  GET  /api/reportes[?lat&lon&radio_m&lente&proyecto]   herramienta reportes_vecinos: reportes y resumen
  POST /api/reportes                multipart: audio o texto; lat+lon, direccion o proyecto; lente opcional
El audio y la dirección no se guardan. En --demo no se llama a ElevenLabs: un audio sin texto recibe una
transcripción de ejemplo.

Cuentas opcionales (chatbot/cuentas_web.py, hif/cuentas.py): nada pide iniciar sesión. Con sesión, cada pregunta
del chat y del globo queda en «Mis consultas» (data/cuentas.sqlite); sin sesión no se guarda nada. Arrancar no sale
a la red: solo el botón de Google habla con Google.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from chatbot import cuentas_web, demo, globo, mapa
from hif import calle, cuentas
from hif.calle import LENTES

log = logging.getLogger("chatbot")
STATIC = Path(__file__).parent / "static"
MAX_PREGUNTA = 2000
LIMITE_PROYECTOS = 300  # por respuesta: Calbuco y Mejillones tienen cientos
MAX_AUDIO = 15 * 1024 * 1024  # ~10 minutos de webm/opus; un reporte dura menos de uno
TEXTO_DEMO = ("Ejemplo de transcripción: la obra de al lado lleva tres semanas sin trabajadores y "
              "cerraron la vereda, así que no se puede pasar.")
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


def _numero(v) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _anotar(registro: cuentas.Cuentas, usuario: cuentas.Usuario | None, pregunta: str, perfil: str, lente: str,
            r: dict) -> None:
    """Guarda la consulta del chat en el historial, solo con sesión vigente. Un fallo aquí no afecta la respuesta."""
    # Se vuelve a comprobar la generación: las credenciales pudieron cambiar mientras el agente respondía.
    if not usuario or not registro.sesion(usuario.id, usuario.gen):
        return
    try:
        lente = str((r.get("mapa") or {}).get("lente") or lente or "")
        registro.guardar_consulta(usuario.id, pregunta, origen="chat", lente=lente, perfil=perfil,
                                  resumen=str(r.get("respuesta") or ""))
    except Exception:
        log.exception("no se pudo guardar la consulta en el historial")


def crear_app(modo_demo: bool = False, ruta_cuentas: Path | str | None = None) -> Starlette:
    registro = cuentas.Cuentas(ruta_cuentas or cuentas.RUTA_DB)
    registro.iniciar()  # crea data/cuentas.sqlite si no existe; local, sin red
    firmador = cuentas.Firmador()

    async def inicio(request: Request):
        return FileResponse(STATIC / "index.html")

    async def pagina_calle(request: Request):
        return FileResponse(STATIC / "calle.html")

    async def proyectos(request: Request):
        lente = request.query_params.get("lente") or None
        if lente is not None and lente not in LENTES:
            return JSONResponse({"error": "La lente debe ser ciudad, industria o mar."}, status_code=400)
        q = request.query_params
        lat, lon = _numero(q.get("lat")), _numero(q.get("lon"))
        if lat is None or lon is None:
            return JSONResponse({"error": "Falta lat y lon."}, status_code=400)
        limite = max(1, min(int(_numero(q.get("limite")) or LIMITE_PROYECTOS), LIMITE_PROYECTOS))
        cerca = await run_in_threadpool(calle.proyectos_cercanos, lat, lon, _numero(q.get("radio_m")), lente)
        return JSONResponse({"proyectos": cerca[:limite]})

    async def listar_reportes(request: Request):
        q = request.query_params
        lente = q.get("lente") or None
        if lente is not None and lente not in LENTES:
            return JSONResponse({"error": "La lente debe ser ciudad, industria o mar."}, status_code=400)
        radio = _numero(q.get("radio_m"))
        return JSONResponse(await run_in_threadpool(lambda: calle.reportes_vecinos(
            lat=_numero(q.get("lat")), lon=_numero(q.get("lon")), radio_m=radio or calle.RADIO_M,
            lente=lente, id_proyecto=q.get("proyecto") or None)))

    async def crear_reporte(request: Request):
        try:
            form = await request.form(max_files=1, max_fields=10)
        except Exception:
            return JSONResponse({"error": "El reporte debe enviarse como formulario."}, status_code=400)
        audio, nombre = None, "audio.webm"
        archivo = form.get("audio")
        if archivo is not None and hasattr(archivo, "read"):
            try:
                audio = await archivo.read(MAX_AUDIO + 1)
            finally:
                await archivo.close()  # Starlette lo deja en un archivo temporal: se borra ya, no al final
            nombre = archivo.filename or nombre
            if len(audio) > MAX_AUDIO:
                return JSONResponse({"error": "El audio es muy largo. Graba un mensaje de menos de un minuto."},
                                    status_code=413)
        texto = str(form.get("texto") or "").strip()
        if modo_demo and audio and not texto:
            texto = TEXTO_DEMO
        try:
            reporte = await run_in_threadpool(lambda: calle.procesar_reporte(
                audio=audio or None, nombre_archivo=nombre, texto=texto or None,
                lat=_numero(form.get("lat")), lon=_numero(form.get("lon")),
                direccion=str(form.get("direccion") or ""), id_proyecto=str(form.get("proyecto") or "") or None,
                lente=str(form.get("lente") or "") or None,
                ejemplo=modo_demo))
        except calle.ReporteInvalido as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        except Exception:
            log.exception("falló el reporte")
            return JSONResponse({"error": "No pudimos guardar tu reporte ahora. Intenta de nuevo en un momento."},
                                status_code=502)
        return JSONResponse(reporte, status_code=201)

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
        lente = str(datos.get("lente") or "")
        if modo_demo:  # `lente`: la de la respuesta anterior, para las preguntas de seguimiento
            r = globo.con_enlaces(pregunta, demo.responder(pregunta, perfil, lente))
        else:
            try:
                r = globo.con_enlaces(pregunta, await run_in_threadpool(_respuesta_agente, pregunta, perfil))
            except Exception:  # el detalle va al log, no a la persona
                log.exception("falló el agente")
                return JSONResponse({"error": "No pudimos responder ahora. Intenta de nuevo en un momento."},
                                    status_code=502)
        usuario = await run_in_threadpool(cuentas_web.usuario_sesion, request, firmador, registro)
        if usuario:
            await run_in_threadpool(_anotar, registro, usuario, pregunta, perfil, lente, r)
        return JSONResponse(r)

    async def cielo_imagen(request: Request):
        """Miniaturas de la capa Cielo (#39), desde la caché del repo: funcionan sin red."""
        from hif.lentes import cielo
        ruta = cielo.ruta_imagen(request.path_params["lugar"], request.path_params["archivo"])
        if not ruta:
            return JSONResponse({"error": "No hay esa imagen."}, status_code=404)
        return FileResponse(ruta, media_type="image/png")

    return Starlette(routes=[
        Route("/", inicio),
        Route("/api/cielo/{lugar}/{archivo}", cielo_imagen),
        Route("/api/estado", estado),
        Route("/api/preguntar", preguntar, methods=["POST"]),
        *mapa.rutas(modo_demo),
        Route("/calle", pagina_calle),
        Route("/api/proyectos", proyectos),
        Route("/api/reportes", listar_reportes, methods=["GET"]),
        Route("/api/reportes", crear_reporte, methods=["POST"]),
        Mount("/static", StaticFiles(directory=STATIC), name="static"),
        *cuentas_web.rutas(registro, firmador),
        *globo.rutas(),  # globo 3D de Diego en /globo y su API en /globo/api
    ], middleware=[Middleware(cuentas_web.HistorialGlobo, cuentas=registro, firmador=firmador)])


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
