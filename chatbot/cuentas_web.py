"""Rutas de las cuentas opcionales (`hif/cuentas.py`) y el registro del historial del globo.

  GET    /api/cuenta                    {sesion, usuario?, google}: si hay sesión y si se muestra el botón de Google
  POST   /api/cuenta/registro           {correo, contrasena, nombre?}  crea la cuenta y deja la sesión iniciada
  POST   /api/cuenta/entrar             {correo, contrasena}
  POST   /api/cuenta/salir
  DELETE /api/cuenta                    {confirmar: true}  elimina la cuenta y todas sus consultas
  GET    /api/cuenta/consultas          «Mis consultas», de la más nueva a la más antigua
  DELETE /api/cuenta/consultas          borra todas
  DELETE /api/cuenta/consultas/{id}     borra una
  GET    /auth/google                   lleva a Google (solo si GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET existen)
  GET    /auth/google/callback          vuelve de Google, verifica el ID token y deja la sesión iniciada

Las rutas que cambian algo piden JSON: un formulario de otro sitio no puede enviarlo sin permiso del navegador, y
la cookie va con SameSite=Lax.
"""

from __future__ import annotations

import hmac
import logging
import secrets

from starlette.concurrency import run_in_threadpool
from starlette.requests import HTTPConnection, Request
from starlette.responses import JSONResponse, RedirectResponse, Response
from starlette.routing import Route

from hif import cuentas as c

log = logging.getLogger("chatbot.cuentas")
RUTAS_GLOBO = {"/globo/api/preguntar", "/globo/api/investigar"}
MAX_CUERPO_GLOBO = 64 * 1024


def _seguro(conexion: HTTPConnection) -> bool:
    return conexion.url.scheme == "https" or conexion.headers.get("x-forwarded-proto") == "https"


def usuario_sesion(conexion: HTTPConnection, firmador: c.Firmador, cuentas: c.Cuentas) -> c.Usuario | None:
    """El usuario de la cookie, solo si la firma es válida y su generación coincide con la base."""
    datos = firmador.leer("sesion", conexion.cookies.get(c.COOKIE_SESION))
    if not datos or not isinstance(datos.get("u"), int) or not isinstance(datos.get("g"), int):
        return None
    return cuentas.sesion(datos["u"], datos["g"])


def _iniciar_sesion(resp: Response, conexion: HTTPConnection, firmador: c.Firmador, usuario: c.Usuario) -> Response:
    resp.set_cookie(c.COOKIE_SESION, firmador.firmar("sesion", {"u": usuario.id, "g": usuario.gen}, c.DURACION_SESION),
                    max_age=c.DURACION_SESION, httponly=True, samesite="lax", secure=_seguro(conexion), path="/")
    return resp


def _cerrar_sesion(resp: Response, conexion: HTTPConnection) -> Response:
    resp.delete_cookie(c.COOKIE_SESION, path="/", httponly=True, samesite="lax", secure=_seguro(conexion))
    return resp


async def _json(request: Request) -> dict | None:
    if not request.headers.get("content-type", "").startswith("application/json"):
        return None
    try:
        datos = await request.json()
    except ValueError:
        return None
    return datos if isinstance(datos, dict) else None


def rutas(cuentas: c.Cuentas, firmador: c.Firmador) -> list[Route]:
    def actual(request: Request) -> c.Usuario | None:
        return usuario_sesion(request, firmador, cuentas)

    def sin_sesion():
        return JSONResponse({"error": "Inicia sesión para ver tus consultas."}, status_code=401)

    def pide_json():
        return JSONResponse({"error": "El cuerpo debe ser JSON."}, status_code=400)

    async def estado(request: Request):
        u = actual(request)
        return JSONResponse({"sesion": bool(u), "usuario": u.a_dict() if u else None,
                             "google": c.google_configurado(), "largo_minimo": c.LARGO_MINIMO},
                            headers={"Cache-Control": "no-store"})

    async def registro(request: Request):
        datos = await _json(request)
        if datos is None:
            return pide_json()
        try:
            u = await run_in_threadpool(cuentas.registrar, str(datos.get("correo") or ""),
                                        str(datos.get("contrasena") or ""), str(datos.get("nombre") or ""))
        except c.CuentaInvalida as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        return _iniciar_sesion(JSONResponse({"usuario": u.a_dict()}, status_code=201), request, firmador, u)

    async def entrar(request: Request):
        datos = await _json(request)
        if datos is None:
            return pide_json()
        u = await run_in_threadpool(cuentas.entrar, str(datos.get("correo") or ""), str(datos.get("contrasena") or ""))
        if not u:
            return JSONResponse({"error": c.MENSAJE_ENTRAR}, status_code=401)
        return _iniciar_sesion(JSONResponse({"usuario": u.a_dict()}), request, firmador, u)

    async def salir(request: Request):
        return _cerrar_sesion(JSONResponse({"ok": True}), request)

    async def eliminar_cuenta(request: Request):
        u = actual(request)
        if not u:
            return sin_sesion()
        datos = await _json(request)
        if not datos or datos.get("confirmar") is not True:
            return JSONResponse({"error": "Confirma que quieres eliminar tu cuenta."}, status_code=400)
        await run_in_threadpool(cuentas.eliminar_usuario, u.id)
        return _cerrar_sesion(JSONResponse({"ok": True}), request)

    async def listar(request: Request):
        u = actual(request)
        if not u:
            return sin_sesion()
        return JSONResponse({"consultas": await run_in_threadpool(cuentas.consultas, u.id)},
                            headers={"Cache-Control": "no-store"})

    async def borrar_todas(request: Request):
        u = actual(request)
        if not u:
            return sin_sesion()
        return JSONResponse({"borradas": await run_in_threadpool(cuentas.borrar_consultas, u.id)})

    async def borrar_una(request: Request):
        u = actual(request)
        if not u:
            return sin_sesion()
        if not await run_in_threadpool(cuentas.borrar_consulta, u.id, request.path_params["id"]):
            return JSONResponse({"error": "No encontramos esa consulta."}, status_code=404)
        return JSONResponse({"ok": True})

    async def google_inicio(request: Request):
        if not c.google_configurado():
            return JSONResponse({"error": "El acceso con Google no está configurado."}, status_code=404)
        state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
        resp = RedirectResponse(c.url_autorizacion(str(request.base_url), state, nonce), status_code=302)
        resp.set_cookie(c.COOKIE_GOOGLE, firmador.firmar("google", {"s": state, "n": nonce}, c.DURACION_ESTADO),
                        max_age=c.DURACION_ESTADO, httponly=True, samesite="lax", secure=_seguro(request),
                        path="/auth/google")
        return resp

    async def google_regreso(request: Request):
        def volver(resultado: str) -> RedirectResponse:
            r = RedirectResponse(f"/?cuenta={resultado}", status_code=302)
            r.delete_cookie(c.COOKIE_GOOGLE, path="/auth/google")
            return r

        if not c.google_configurado():
            return volver("error")
        q = request.query_params
        guardado = firmador.leer("google", request.cookies.get(c.COOKIE_GOOGLE))
        if (q.get("error") or not q.get("code") or not guardado
                or not hmac.compare_digest(str(guardado.get("s", "")), q.get("state", ""))):
            return volver("cancelado" if q.get("error") == "access_denied" else "error")
        try:
            datos = await run_in_threadpool(c.completar_google, q["code"], str(request.base_url), guardado["n"])
            u = await run_in_threadpool(cuentas.entrar_con_google, str(datos.get("sub") or ""),
                                        str(datos.get("email") or ""), datos.get("email_verified") is True,
                                        str(datos.get("name") or ""))
        except (c.GoogleInvalido, c.CuentaInvalida) as e:
            log.warning("Google: no se pudo completar el acceso (%s)", e)
            return volver("error")
        except Exception:  # red caída o respuesta rara de Google: el detalle al log, sin tokens
            log.exception("Google: falló el acceso")
            return volver("error")
        return _iniciar_sesion(volver("google"), request, firmador, u)

    return [
        Route("/api/cuenta", estado, methods=["GET"]),
        Route("/api/cuenta", eliminar_cuenta, methods=["DELETE"]),
        Route("/api/cuenta/registro", registro, methods=["POST"]),
        Route("/api/cuenta/entrar", entrar, methods=["POST"]),
        Route("/api/cuenta/salir", salir, methods=["POST"]),
        Route("/api/cuenta/consultas", listar, methods=["GET"]),
        Route("/api/cuenta/consultas", borrar_todas, methods=["DELETE"]),
        Route("/api/cuenta/consultas/{id:int}", borrar_una, methods=["DELETE"]),
        Route("/auth/google", google_inicio),
        Route(c.RUTA_CALLBACK, google_regreso),
    ]


class HistorialGlobo:
    """Middleware ASGI: con sesión iniciada, anota en el historial las preguntas que llegan a la API del globo.

    Lee el cuerpo, lo vuelve a entregar intacto a la API y guarda la consulta solo si la API responde 200.
    Sin sesión no lee nada y deja pasar el pedido tal cual."""

    def __init__(self, app, cuentas: c.Cuentas, firmador: c.Firmador):
        self.app, self.cuentas, self.firmador = app, cuentas, firmador

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") != "POST" or scope.get("path") not in RUTAS_GLOBO:
            return await self.app(scope, receive, send)
        usuario = await run_in_threadpool(usuario_sesion, HTTPConnection(scope), self.firmador, self.cuentas)
        if not usuario:
            return await self.app(scope, receive, send)

        mensajes, cuerpo = [], b""
        while True:
            m = await receive()
            mensajes.append(m)
            if m["type"] != "http.request":
                break
            cuerpo += m.get("body", b"")
            if not m.get("more_body") or len(cuerpo) > MAX_CUERPO_GLOBO:
                break
        pendientes = list(mensajes)

        async def recibir():
            return pendientes.pop(0) if pendientes else await receive()

        async def enviar(m):
            if m["type"] == "http.response.start" and m.get("status") == 200:
                await run_in_threadpool(self._guardar, usuario, cuerpo)
            await send(m)

        await self.app(scope, recibir, enviar)

    def _guardar(self, usuario: c.Usuario, cuerpo: bytes) -> None:
        import json

        try:
            d = json.loads(cuerpo)
            pregunta = str(d.get("pregunta") or "").strip()
            # Se vuelve a comprobar la sesión: las credenciales pudieron cambiar mientras el globo respondía.
            if pregunta and self.cuentas.sesion(usuario.id, usuario.gen):
                lugar = str(d.get("lugar") or "").strip()[:80]
                self.cuentas.guardar_consulta(usuario.id, pregunta, origen="globo", lente=lugar or str(d.get("lente") or ""),
                                              perfil=str(d.get("perfil") or ""))
        except Exception:  # el historial nunca debe romper el globo
            log.exception("no se pudo guardar la consulta del globo")
