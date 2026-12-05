"""Los sponsors por MCP: un cliente local que habla con el servidor MCP de cada uno.

| Sponsor    | Servidor MCP                                   | Dónde corre                              |
|------------|------------------------------------------------|------------------------------------------|
| Firecrawl  | `npx -y firecrawl-mcp` (stdio)                 | En tu computador (Node)                  |
| ElevenLabs | `uvx --from elevenlabs-mcp elevenlabs-mcp`     | En tu computador (uv, entorno aislado)   |
| Croma      | https://api.croma.run/mcp (streamable HTTP)    | Alojado por Croma: no publica uno local  |
| Bóveda     | `python -m hif.servidor_boveda --escritura`    | En tu computador (nuestro, sin llave)    |

Los servidores locales igual llaman a la nube de cada sponsor con su llave: MCP cambia el protocolo, no elimina la
red. Las llaves salen de `hif.config` (el `.env` de la raíz) y se pasan como variables de entorno solo al proceso
de su servidor.

Cada servidor se abre una vez y queda vivo en un hilo propio con su event loop (stdio y HTTP necesitan que el
`async with` se abra y cierre en la misma tarea). `call()` es síncrona: sirve desde Streamlit, scripts o tests.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import shutil
import sys
import threading
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

from hif import config
from hif.http import ServiceError

CROMA_MCP_URL = os.environ.get("CROMA_MCP_URL", "https://api.croma.run/mcp")
FIRECRAWL_MCP = ("npx", "-y", "firecrawl-mcp@3.42.0")
ELEVENLABS_MCP = ("uvx", "--from", "elevenlabs-mcp==0.12.2", "elevenlabs-mcp")
# Carpeta de trabajo de ElevenLabs MCP: solo lee audios de aquí (su límite de seguridad). Está en .gitignore.
ELEVENLABS_DIR = config.ROOT / "out" / "mcp-elevenlabs"
ARRANQUE = 120.0  # segundos para levantar un servidor (la primera vez npx/uvx descargan el paquete)
LLAMADA = 180.0
# Variables del proceso que pasan a los servidores locales: rutas, idioma, proxy y certificados (sin ellos npx/uvx no
# descargan nada detrás de un proxy). Ninguna otra: así un servidor no ve las llaves de los demás sponsors.
_RED = re.compile(r"^(PATH|HOME|USER|LANG|LC_\w+|TMPDIR|TEMP|TMP|SYSTEMROOT|APPDATA|LOCALAPPDATA|USERPROFILE|"
                  r"\w*_?PROXY|\w*proxy|\w*(CERT|CA_BUNDLE|CA_CERTS)\w*|npm_config_\w+|NPM_CONFIG_\w+|UV_\w+|NODE_\w+)$")


@dataclass(frozen=True)
class Servidor:
    nombre: str
    comando: tuple[str, ...] = ()  # stdio local
    url: str = ""  # HTTP remoto
    entorno: dict[str, str] = field(default_factory=dict)
    cabeceras: dict[str, str] = field(default_factory=dict)
    cwd: str = ""  # carpeta de trabajo del proceso local


def servidor(nombre: str) -> Servidor:
    """Cómo se levanta cada servidor. Lanza `config.MissingKey` si falta la llave."""
    if nombre == "croma":
        llave = config.get("croma")["CROMA_API_KEY"]
        return Servidor("croma", url=CROMA_MCP_URL, cabeceras={"Authorization": f"Bearer {llave}"})
    if nombre == "firecrawl":
        return Servidor("firecrawl", FIRECRAWL_MCP, entorno={"FIRECRAWL_API_KEY": config.get("firecrawl")["FIRECRAWL_API_KEY"]})
    if nombre == "boveda":  # la bóveda de investigaciones (hif/servidor_boveda.py): nuestra, local y sin llave
        from hif.boveda import raiz_por_defecto
        return Servidor("boveda", (sys.executable, "-m", "hif.servidor_boveda", "--escritura"),
                        entorno={"HIF_BOVEDA": str(raiz_por_defecto())}, cwd=str(config.ROOT))
    if nombre == "elevenlabs":
        ELEVENLABS_DIR.mkdir(parents=True, exist_ok=True)
        return Servidor("elevenlabs", ELEVENLABS_MCP, entorno={
            "ELEVENLABS_API_KEY": config.get("elevenlabs")["ELEVENLABS_API_KEY"],
            "ELEVENLABS_MCP_BASE_PATH": str(ELEVENLABS_DIR),
            "ELEVENLABS_MCP_OUTPUT_MODE": "resources",  # el audio vuelve en la respuesta, no queda en disco
        })
    raise KeyError(f"No hay servidor MCP para {nombre!r}")


def disponible(nombre: str) -> bool:
    """Tiene llave y, si corre local, el comando existe. No toca la red ni levanta nada."""
    if nombre == "boveda":
        return True
    if config.missing(nombre):
        return False
    comando = {"firecrawl": FIRECRAWL_MCP, "elevenlabs": ELEVENLABS_MCP}.get(nombre)
    return comando is None or shutil.which(comando[0]) is not None


# ---------- conexiones persistentes ----------

class _Conexion:
    def __init__(self, srv: Servidor):
        self.srv = srv
        self.cola: asyncio.Queue = asyncio.Queue()
        self.lista: asyncio.Future = asyncio.get_running_loop().create_future()
        self.viva = True
        self.herramientas: dict[str, Any] = {}

    def _transporte(self):
        if self.srv.url:
            from mcp.client.streamable_http import streamablehttp_client
            return streamablehttp_client(self.srv.url, headers=self.srv.cabeceras)
        from mcp import StdioServerParameters
        from mcp.client.stdio import stdio_client
        base = {k: v for k, v in os.environ.items() if _RED.match(k)}
        return stdio_client(StdioServerParameters(command=self.srv.comando[0], args=list(self.srv.comando[1:]),
                                                  env={**base, **self.srv.entorno}, cwd=self.srv.cwd or None))

    async def correr(self) -> None:
        from mcp import ClientSession
        try:
            async with self._transporte() as streams:
                async with ClientSession(streams[0], streams[1]) as sesion:
                    await sesion.initialize()
                    self.herramientas = {t.name: t for t in (await sesion.list_tools()).tools}
                    self.lista.set_result(True)
                    while True:
                        nombre, args, futuro = await self.cola.get()
                        try:
                            r = await sesion.call_tool(nombre, args, read_timeout_seconds=timedelta(seconds=LLAMADA))
                            futuro.set_result(r)
                        except Exception as exc:  # noqa: BLE001  (se entrega a quien llamó)
                            futuro.set_exception(exc)
        except BaseException as exc:  # noqa: BLE001
            if not self.lista.done():
                self.lista.set_exception(ServiceError(self.srv.nombre, f"no se pudo abrir el servidor MCP: {exc}"))
        finally:
            self.viva = False
            while not self.cola.empty():
                _, _, futuro = self.cola.get_nowait()
                if not futuro.done():
                    futuro.set_exception(ServiceError(self.srv.nombre, "el servidor MCP se cerró"))


class _Hub:
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        self.conexiones: dict[str, _Conexion] = {}
        threading.Thread(target=self.loop.run_forever, name="hif-mcp", daemon=True).start()

    async def _conexion(self, nombre: str) -> _Conexion:
        con = self.conexiones.get(nombre)
        if con is None or not con.viva:
            con = _Conexion(servidor(nombre))
            self.conexiones[nombre] = con
            asyncio.ensure_future(con.correr())
        await asyncio.wait_for(asyncio.shield(con.lista), ARRANQUE)
        return con

    async def herramientas(self, nombre: str) -> dict[str, Any]:
        return (await self._conexion(nombre)).herramientas

    async def llamar(self, nombre: str, herramienta: str, args: dict[str, Any]):
        con = await self._conexion(nombre)
        futuro = self.loop.create_future()
        await con.cola.put((herramienta, args, futuro))
        return await futuro

    def correr(self, corrutina, espera: float):
        return asyncio.run_coroutine_threadsafe(corrutina, self.loop).result(espera)


_hub: _Hub | None = None
_candado = threading.Lock()


def _central() -> _Hub:
    global _hub
    with _candado:
        if _hub is None:
            _hub = _Hub()
    return _hub


def herramientas(nombre: str) -> list[str]:
    """Nombres de las herramientas que publica el servidor (lo levanta si hace falta)."""
    try:
        return sorted(_central().correr(_central().herramientas(nombre), ARRANQUE + 5))
    except ServiceError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ServiceError(nombre, f"MCP: {exc}") from exc


def buscar_herramienta(nombre: str, requiere: Iterable[str], excluye: Iterable[str] = ()) -> str:
    """La herramienta cuyo nombre contiene todas las palabras de `requiere` y ninguna de `excluye`.

    Croma publica cada endpoint como herramienta, pero sus nombres exactos no están en docs/vendor: así no dependemos
    de ellos. Si hay varias, gana la de nombre más corto.
    """
    requiere, excluye = [p.lower() for p in requiere], [p.lower() for p in excluye]
    candidatas = [h for h in herramientas(nombre)
                  if all(p in h.lower() for p in requiere) and not any(p in h.lower() for p in excluye)]
    if not candidatas:
        raise ServiceError(nombre, f"el servidor MCP no tiene una herramienta con {requiere}")
    return min(candidatas, key=len)


def call(nombre: str, herramienta: str, args: dict[str, Any] | None = None):
    """Llama una herramienta y devuelve el `CallToolResult`. Lanza ServiceError si falla."""
    try:
        r = _central().correr(_central().llamar(nombre, herramienta, args or {}), ARRANQUE + LLAMADA + 5)
    except ServiceError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ServiceError(nombre, f"MCP {herramienta}: {exc}") from exc
    if getattr(r, "isError", False):
        raise ServiceError(nombre, f"MCP {herramienta}: {texto(r)[:300]}")
    return r


# ---------- lectura de resultados ----------

def texto(r) -> str:
    return "\n".join(c.text for c in r.content if getattr(c, "type", "") == "text")


def datos(r) -> Any:
    """JSON del resultado: `structuredContent` si viene, si no el texto parseado. Quita el sobre `{"data": …}` de Croma."""
    d = getattr(r, "structuredContent", None)
    if d is None:
        try:
            d = json.loads(texto(r))
        except ValueError as exc:
            raise ServiceError("mcp", f"respuesta no es JSON: {texto(r)[:200]}") from exc
    while isinstance(d, dict) and set(d) <= {"data", "result", "meta"} and isinstance(d.get("data", d.get("result")), dict):
        d = d.get("data", d.get("result"))
    return d


def binario(r) -> bytes:
    for c in r.content:
        blob = getattr(getattr(c, "resource", None), "blob", None)
        if blob:
            return base64.b64decode(blob)
    raise ServiceError("mcp", f"la respuesta no trae un archivo: {texto(r)[:200]}")


# ---------- lo que usan las apps ----------

def croma_laws_search(query: str, per_page: int = 8, **filtros: Any) -> dict[str, Any]:
    """Filtros de Croma: type (ley, codigo, dfl, dl, decreto…), number, year, status (in_force, repealed)."""
    h = buscar_herramienta("croma", ("leychile", "norms", "search"))
    return datos(call("croma", h, {"query": query, "per_page": per_page, **{k: v for k, v in filtros.items() if v}}))


def croma_articles_search(query: str, norm_id: str = "", per_page: int = 10) -> dict[str, Any]:
    h = buscar_herramienta("croma", ("leychile", "articles", "search"))
    args: dict[str, Any] = {"query": query, "per_page": per_page}
    if norm_id:
        args["norm_id"] = norm_id
    return datos(call("croma", h, args))


def croma_law(norm_id: str, offset: int = 0, limit: int = 500) -> dict[str, Any]:
    h = buscar_herramienta("croma", ("leychile", "norm"), excluye=("search", "monitor"))
    return datos(call("croma", h, {"norm_id": norm_id, "offset": offset, "limit": limit}))


def firecrawl_scrape(url: str) -> dict[str, Any]:
    return datos(call("firecrawl", "firecrawl_scrape", {"url": url, "formats": ["markdown"], "onlyMainContent": True}))


def firecrawl_search(query: str, limit: int = 6, location: str = "") -> list[dict[str, Any]]:
    """Resultados web de Firecrawl: [{url, title, description}]. Solo la fuente `web` (sin proveedores Alexandria)."""
    args: dict[str, Any] = {"query": query, "limit": limit, "sources": ["web"]}
    if location:
        args["location"] = location
    try:
        d = datos(call("firecrawl", "firecrawl_search", args))
    except ServiceError:
        if not location:
            raise
        args.pop("location")  # una ubicación que Firecrawl no reconoce no debe dejar la búsqueda sin resultados
        d = datos(call("firecrawl", "firecrawl_search", args))
    d = d.get("data", d) if isinstance(d, dict) else d
    web = d.get("web", []) if isinstance(d, dict) else d  # v3 agrupa por fuente; las versiones antiguas, lista plana
    return [r for r in web or [] if isinstance(r, dict) and r.get("url")]


def elevenlabs_tts(text: str, voice_id: str = "", language: str = "es", model_id: str = "", **voz: float) -> bytes:
    """`voz` acepta los ajustes del servidor: stability, similarity_boost, style, speed."""
    args: dict[str, Any] = {"text": text, "language": language}
    if voice_id:
        args["voice_id"] = voice_id
    if model_id:
        args["model_id"] = model_id
    args.update({k: v for k, v in voz.items() if k in ("stability", "similarity_boost", "style", "speed")})
    return binario(call("elevenlabs", "text_to_speech", args))


def elevenlabs_stt(audio: bytes, filename: str = "dictado.wav", language_code: str = "spa") -> str:
    """El servidor solo lee archivos dentro de ELEVENLABS_DIR: el audio se escribe ahí y se borra al terminar."""
    ELEVENLABS_DIR.mkdir(parents=True, exist_ok=True)
    ruta = ELEVENLABS_DIR / f"dictado-{uuid.uuid4().hex}{Path(filename).suffix or '.wav'}"
    ruta.write_bytes(audio)
    try:
        return texto(call("elevenlabs", "speech_to_text", {
            "input_file_path": str(ruta), "language_code": language_code,
            "save_transcript_to_file": False, "return_transcript_to_client_directly": True})).strip()
    finally:
        ruta.unlink(missing_ok=True)
