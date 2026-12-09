"""La bitácora de consultas: cada pregunta que se le hace al sistema queda guardada, indexada y se puede consultar.

Antes, una consulta se respondía y se perdía: no se sabía qué pregunta la gente, qué no sabemos responder ni qué
fuente falla. Ahora queda todo, en dos niveles:

- **cada request** a la API (`solicitudes`): ruta, método, código, milisegundos, bytes, canal (web, api_v1, mcp),
  quién (un seudónimo, nunca la IP) y la versión del código. Lo anota el middleware `Bitacora`;
- **cada consulta** al motor (`consultas`), con su trazabilidad completa:
  - lo que se pidió: la pregunta (sin datos personales), el lugar, el perfil y la lente;
  - lo que entendió el motor: tipo de consulta, motivo, lugar ubicado (comuna, región, coordenadas), lente y precarga;
  - lo que respondió: estado final, la respuesta, cuántos puntos y citas, qué no sabe, el modelo;
  - cómo lo hizo: cada fuente consultada con su estado y sus milisegundos (`consulta_fuentes`), tokens, búsquedas
    y llamadas al modelo, y **la traza entera** (`trazas`: cada evento que vio la pantalla, comprimido): con ella se
    puede reproducir qué pasó, paso a paso;
  - de dónde vino: canal, origen (pantalla, AnIA, enlace), seudónimo de quien pregunta, sesión del navegador, el
    id del request que la trajo (`solicitud`) y la versión del código.
- **un índice de texto** (`indice`, FTS5) sobre la pregunta, el lugar, la comuna, el tipo y la respuesta: búsqueda
  por palabras sin tildes ni mayúsculas;
- **una huella** por pregunta (`huella`): la misma pregunta escrita distinto («¿Qué van a construir?» / «que van a
  construir») cae en el mismo grupo, para contar las preguntas frecuentes;
- **la opinión de quien preguntó** (`valoraciones`): «¿te sirvió?», sí o no, y qué le faltó. Así cada persona
  alimenta el sistema: lo que no sirvió y lo que no se sabe responder sale primero en `resumen()`.

    from hif import consultas
    consultas.buscar("sol", comuna="Las Condes")
    consultas.detalle("20261208-031522.123-a1b2c3", traza=True)
    consultas.resumen(dias=30)          # frecuentes, sin respuesta, fuentes que fallan, valoraciones, latencias
    consultas.exportar(formato="csv")

Es un archivo SQLite (`data/consultas.sqlite`, fuera de git; `CONSULTAS_DB` lo cambia y `CONSULTAS=0` lo apaga).
Se escribe en un hilo aparte, en tandas: guardar nunca demora ni interrumpe una consulta, y si falla queda en el log.

**Privacidad** (docs/PRIVACIDAD.md, Ley 21.719): la IP nunca se guarda; queda un seudónimo (HMAC con una sal secreta,
`CONSULTAS_SAL` o `data/consultas.sal`) que permite saber que dos consultas vienen de la misma persona sin saber
quién es. A la pregunta, al lugar, a los comentarios y a la traza se les quitan RUT, correos, teléfonos y nombres de
personas (`hif.privacidad`). Las coordenadas se redondean a ~10 m. Las consultas se borran a los `CONSULTAS_DIAS`
días (365) y los requests a los `SOLICITUDES_DIAS` (90). Leerlas pide estar en el computador del servidor o la
llave `CONSULTAS_TOKEN` (hif/zona/api_consultas.py): por el túnel o en el sitio público, sin llave, no se leen.
"""

from __future__ import annotations

import contextlib
import contextvars
import csv
import functools
import hashlib
import hmac
import io
import json
import logging
import os
import queue
import re
import secrets
import sqlite3
import subprocess
import threading
import time
import unicodedata
import zlib
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from hif import config
from hif.privacidad import ocultar_datos, ocultar_nombres

log = logging.getLogger("hif.consultas")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS solicitudes (
    id        TEXT PRIMARY KEY,
    cuando    TEXT NOT NULL,
    metodo    TEXT NOT NULL,
    ruta      TEXT NOT NULL,
    parametros TEXT NOT NULL DEFAULT '',
    estado    INTEGER NOT NULL DEFAULT 0,
    ms        INTEGER NOT NULL DEFAULT 0,
    bytes     INTEGER NOT NULL DEFAULT 0,
    canal     TEXT NOT NULL DEFAULT '',
    origen    TEXT NOT NULL DEFAULT '',
    visitante TEXT NOT NULL DEFAULT '',
    sesion    TEXT NOT NULL DEFAULT '',
    agente    TEXT NOT NULL DEFAULT '',
    publico   INTEGER NOT NULL DEFAULT 0,
    version   TEXT NOT NULL DEFAULT '',
    error     TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS solicitudes_cuando ON solicitudes (cuando);
CREATE INDEX IF NOT EXISTS solicitudes_ruta ON solicitudes (ruta, cuando);
CREATE INDEX IF NOT EXISTS solicitudes_visitante ON solicitudes (visitante, cuando);
CREATE TABLE IF NOT EXISTS consultas (
    id         TEXT PRIMARY KEY,
    solicitud  TEXT NOT NULL DEFAULT '',
    inicio     TEXT NOT NULL,
    fin        TEXT NOT NULL DEFAULT '',
    estado     TEXT NOT NULL,
    canal      TEXT NOT NULL DEFAULT '',
    origen     TEXT NOT NULL DEFAULT '',
    visitante  TEXT NOT NULL DEFAULT '',
    sesion     TEXT NOT NULL DEFAULT '',
    publico    INTEGER NOT NULL DEFAULT 0,
    version    TEXT NOT NULL DEFAULT '',
    pregunta   TEXT NOT NULL,
    huella     TEXT NOT NULL,
    lugar_pedido TEXT NOT NULL DEFAULT '',
    perfil_pedido TEXT NOT NULL DEFAULT '',
    lente_pedida TEXT NOT NULL DEFAULT '',
    tipo       TEXT NOT NULL DEFAULT '',
    perfil     TEXT NOT NULL DEFAULT '',
    lente      TEXT NOT NULL DEFAULT '',
    horizonte  TEXT NOT NULL DEFAULT '',
    motivo     TEXT NOT NULL DEFAULT '',
    lugar      TEXT NOT NULL DEFAULT '',
    comuna     TEXT NOT NULL DEFAULT '',
    region     TEXT NOT NULL DEFAULT '',
    alcance    TEXT NOT NULL DEFAULT '',
    lat        REAL,
    lon        REAL,
    precarga   TEXT NOT NULL DEFAULT '',
    respuesta  TEXT NOT NULL DEFAULT '',
    con_respuesta INTEGER NOT NULL DEFAULT 0,
    modelo     TEXT NOT NULL DEFAULT '',
    puntos     INTEGER NOT NULL DEFAULT 0,
    citas_descartadas INTEGER NOT NULL DEFAULT 0,
    no_sabemos TEXT NOT NULL DEFAULT '[]',
    aclaracion TEXT NOT NULL DEFAULT '',
    error      TEXT NOT NULL DEFAULT '',
    datos      INTEGER NOT NULL DEFAULT 0,
    hechos     INTEGER NOT NULL DEFAULT 0,
    descartados INTEGER NOT NULL DEFAULT 0,
    proyectos  INTEGER NOT NULL DEFAULT 0,
    fuentes_ok INTEGER NOT NULL DEFAULT 0,
    fuentes_sin_dato INTEGER NOT NULL DEFAULT 0,
    fuentes_error INTEGER NOT NULL DEFAULT 0,
    segundos   REAL,
    tokens_entrada INTEGER NOT NULL DEFAULT 0,
    tokens_salida INTEGER NOT NULL DEFAULT 0,
    busquedas  INTEGER NOT NULL DEFAULT 0,
    llamadas   TEXT NOT NULL DEFAULT '[]',
    eventos    INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS consultas_inicio ON consultas (inicio);
CREATE INDEX IF NOT EXISTS consultas_comuna ON consultas (comuna, inicio);
CREATE INDEX IF NOT EXISTS consultas_tipo ON consultas (tipo, inicio);
CREATE INDEX IF NOT EXISTS consultas_estado ON consultas (estado, inicio);
CREATE INDEX IF NOT EXISTS consultas_huella ON consultas (huella);
CREATE INDEX IF NOT EXISTS consultas_sesion ON consultas (sesion, inicio);
CREATE INDEX IF NOT EXISTS consultas_visitante ON consultas (visitante, inicio);
CREATE TABLE IF NOT EXISTS consulta_fuentes (
    consulta TEXT NOT NULL,
    fuente   TEXT NOT NULL,
    nombre   TEXT NOT NULL DEFAULT '',
    estado   TEXT NOT NULL,
    ms       INTEGER NOT NULL DEFAULT 0,
    detalle  TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (consulta, fuente)
);
CREATE INDEX IF NOT EXISTS consulta_fuentes_fuente ON consulta_fuentes (fuente, estado);
CREATE TABLE IF NOT EXISTS trazas (
    consulta TEXT PRIMARY KEY,
    eventos  BLOB NOT NULL,
    bytes    INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS valoraciones (
    id        INTEGER PRIMARY KEY,
    consulta  TEXT NOT NULL,
    cuando    TEXT NOT NULL,
    util      INTEGER NOT NULL,
    comentario TEXT NOT NULL DEFAULT '',
    sesion    TEXT NOT NULL DEFAULT '',
    visitante TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS valoraciones_consulta ON valoraciones (consulta);
CREATE VIRTUAL TABLE IF NOT EXISTS indice USING fts5 (id UNINDEXED, pregunta, lugar, comuna, tipo, respuesta,
                                                       tokenize = 'unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS meta (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
"""
VERSION_ESQUEMA = "1"

ESTADOS = {
    "en_curso": "Todavía corriendo (o el proceso se cortó antes de terminar)",
    "respondida": "Respondió con citas verificadas",
    "prensa": "Respondió con una frase textual de la prensa (no es dato oficial)",
    "sin_respuesta": "Sacó la ficha, pero sin una respuesta redactada",
    "aclaracion": "Se detuvo a preguntar un dato (casi siempre el lugar)",
    "fuera_de_alcance": "Fuera de lo que el sistema responde (precios, política…)",
    "error": "Falló",
    "cortada": "Quien preguntó se fue antes de que terminara",
}
CANALES = ("web", "api_v1", "mcp", "codigo")
ORIGENES = ("pantalla", "agente", "enlace", "demo")
COLUMNAS_LISTA = ("id", "inicio", "estado", "canal", "origen", "pregunta", "lugar_pedido", "comuna", "tipo", "perfil",
                  "lente", "respuesta", "con_respuesta", "segundos", "fuentes_ok", "fuentes_error", "sesion", "visitante")
MAX_EVENTO = 150_000           # caracteres de un evento en la traza; uno más grande queda resumido
MAX_TRAZA = 4_000_000          # caracteres de la traza entera
MAX_TEXTO = 2000               # pregunta, respuesta, comentario
_SESION = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


# ---------- dónde y si se guarda ----------

def ruta() -> Path:
    return Path(os.environ.get("CONSULTAS_DB") or config.ROOT / "data" / "consultas.sqlite")


def activo() -> bool:
    """Se guarda salvo que `CONSULTAS=0`."""
    return os.environ.get("CONSULTAS", "1").strip().lower() not in ("0", "false", "no")


def _dias(variable: str, defecto: int) -> int:
    try:
        return max(1, int(os.environ.get(variable, defecto)))
    except ValueError:
        return defecto


def _conectar(r: Path | None = None) -> sqlite3.Connection:
    r = r or ruta()
    r.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(r, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.executescript(ESQUEMA)
    con.execute("INSERT OR IGNORE INTO meta (clave, valor) VALUES ('esquema', ?)", (VERSION_ESQUEMA,))
    return con


@contextlib.contextmanager
def _leer() -> Iterator[sqlite3.Connection]:
    vaciar(2.0)  # lo que todavía espera en la cola, adentro antes de leer
    con = _conectar()
    try:
        yield con
    finally:
        con.close()


def _ahora() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def nuevo_id() -> str:
    """Ordenable por fecha y legible: 20261208-031522.123-a1b2c3 (hora UTC, con milisegundos)."""
    t = datetime.now(UTC)
    return f"{t:%Y%m%d-%H%M%S}.{t.microsecond // 1000:03d}-{secrets.token_hex(3)}"


@functools.lru_cache(maxsize=1)
def version() -> str:
    """El commit del código que respondió (para saber qué versión dio cada respuesta)."""
    for var in ("GIT_SHA", "RENDER_GIT_COMMIT", "VERCEL_GIT_COMMIT_SHA", "SOURCE_VERSION"):
        if v := os.environ.get(var, "").strip():
            return v[:12]
    try:
        r = subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], cwd=config.ROOT, capture_output=True, text=True,
                           timeout=3, check=False)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


# ---------- seudónimos y limpieza ----------

@functools.lru_cache(maxsize=4)
def _sal(ruta_db: str) -> bytes:
    if s := os.environ.get("CONSULTAS_SAL", "").strip():
        return s.encode()
    archivo = Path(ruta_db).with_suffix(".sal")
    try:
        if archivo.is_file():
            return archivo.read_bytes()
        archivo.parent.mkdir(parents=True, exist_ok=True)
        nueva = secrets.token_bytes(32)
        archivo.write_bytes(nueva)
        return nueva
    except OSError:
        log.warning("No se pudo guardar la sal de los seudónimos en %s: vale solo mientras corre el proceso", archivo)
        return secrets.token_bytes(32)


def seudonimo(valor: str) -> str:
    """El mismo valor (una IP) da siempre el mismo seudónimo, y del seudónimo no se puede volver a la IP."""
    if not valor:
        return ""
    return hmac.new(_sal(str(ruta())), valor.encode(), hashlib.sha256).hexdigest()[:16]


def limpiar(texto: Any, largo: int = MAX_TEXTO) -> str:
    """Sin RUT, correos, teléfonos ni nombres de personas, y acotado."""
    return ocultar_nombres(ocultar_datos(str(texto or "").strip()))[:largo]


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


def huella(pregunta: str) -> str:
    """La misma pregunta escrita distinto da la misma huella: sin tildes, mayúsculas, signos ni números largos."""
    t = re.sub(r"\d{3,}", "#", _sin_tildes(pregunta))
    t = re.sub(r"[^\w#]+", " ", t)
    return hashlib.sha1(" ".join(t.split()).encode()).hexdigest()[:12]


def agente(ua: str) -> str:
    """De qué tipo de programa viene, sin guardar la cadena entera (que ayuda a identificar a alguien)."""
    u = ua.lower()
    familia = next((n for n, p in (("edge", "edg/"), ("opera", "opr/"), ("chrome", "chrome/"), ("firefox", "firefox/"),
                                   ("safari", "safari/"), ("curl", "curl/"), ("python", "python"), ("node", "node"),
                                   ("bot", "bot")) if p in u), "otro" if u else "")
    return f"{familia}{' · móvil' if 'mobile' in u or 'android' in u else ''}"


# ---------- escritura en segundo plano ----------

_cola: queue.Queue[tuple[str, Callable[[sqlite3.Connection], None]]] = queue.Queue()
_hilo: threading.Thread | None = None
_candado = threading.Lock()


def _encolar(f: Callable[[sqlite3.Connection], None]) -> None:
    """Deja una escritura para el hilo de la bitácora. La ruta se fija ahora: cambia en las pruebas."""
    global _hilo
    if not activo():
        return
    with _candado:
        if _hilo is None or not _hilo.is_alive():
            _hilo = threading.Thread(target=_trabajar, name="bitacora-consultas", daemon=True)
            _hilo.start()
    _cola.put((str(ruta()), f))


def _trabajar() -> None:
    while True:
        tanda = [_cola.get()]
        with contextlib.suppress(queue.Empty):
            while len(tanda) < 500:
                tanda.append(_cola.get_nowait())
        por_ruta: dict[str, list[Callable[[sqlite3.Connection], None]]] = {}
        for r, f in tanda:
            por_ruta.setdefault(r, []).append(f)
        for r, funciones in por_ruta.items():
            try:
                con = _conectar(Path(r))
                try:
                    for f in funciones:
                        try:
                            f(con)
                        except sqlite3.Error:
                            log.exception("Una escritura de la bitácora falló")
                    _purgar_si_toca(con)
                    con.commit()
                finally:
                    con.close()
            except Exception:  # noqa: BLE001  (la bitácora nunca bota la app)
                log.exception("La bitácora de consultas no pudo escribir en %s", r)
        for _ in tanda:
            _cola.task_done()


def vaciar(segundos: float = 10.0) -> bool:
    """Espera a que se escriba lo pendiente (pruebas, scripts, antes de leer). True si alcanzó."""
    fin = time.monotonic() + segundos
    while _cola.unfinished_tasks:
        if time.monotonic() > fin:
            return False
        time.sleep(0.01)
    return True


# ---------- cada request ----------

_solicitud: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar("solicitud", default=None)


def solicitud_actual() -> dict[str, Any] | None:
    return _solicitud.get()


def _canal(ruta_http: str) -> str:
    if ruta_http.startswith("/mcp"):
        return "mcp"
    if ruta_http.startswith("/v1"):
        return "api_v1"
    return "web"


def _cabecera(scope: dict[str, Any], nombre: bytes) -> str:
    for k, v in scope.get("headers") or []:
        if k == nombre:
            return v.decode("latin-1")
    return ""


def _ip(scope: dict[str, Any]) -> str:
    reenviada = _cabecera(scope, b"x-forwarded-for").split(",")[0].strip()
    return reenviada or (scope.get("client") or ("", 0))[0] or ""


class Bitacora:
    """Middleware ASGI: anota cada request a /api, /v1 y /mcp, y le pone `X-Solicitud-Id` a la respuesta."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        ruta_http = scope.get("path", "")
        if scope.get("type") != "http" or not activo() or not ruta_http.startswith(("/api", "/v1", "/mcp")):
            await self.app(scope, receive, send)
            return
        from hif.zona import publico
        origen = _cabecera(scope, b"x-origen").strip().lower()
        sesion = _cabecera(scope, b"x-sesion").strip()
        s: dict[str, Any] = {
            "id": nuevo_id(), "cuando": _ahora(), "metodo": scope.get("method", ""), "ruta": ruta_http,
            "parametros": limpiar(scope.get("query_string", b"").decode("latin-1"), 300),
            "canal": _canal(ruta_http), "origen": origen if origen in ORIGENES else "",
            "visitante": seudonimo(_ip(scope)), "sesion": sesion if _SESION.match(sesion) else "",
            "agente": agente(_cabecera(scope, b"user-agent")), "publico": int(publico.activo()), "version": version(),
            "consulta": "", "error": "",
        }
        t0 = time.monotonic()
        resultado = {"estado": 500, "bytes": 0}

        async def enviar(m: dict[str, Any]) -> None:
            if m["type"] == "http.response.start":
                resultado["estado"] = m["status"]
                m = {**m, "headers": [*m.get("headers", []), (b"x-solicitud-id", s["id"].encode()),
                                      (b"access-control-expose-headers", b"X-Solicitud-Id")]}
            elif m["type"] == "http.response.body":
                resultado["bytes"] += len(m.get("body") or b"")
            await send(m)

        marca = _solicitud.set(s)
        try:
            await self.app(scope, receive, enviar)
        except Exception as exc:
            s["error"] = f"{type(exc).__name__}: {exc}"[:300]
            raise
        finally:
            _solicitud.reset(marca)
            registrar_solicitud(s, resultado["estado"], int((time.monotonic() - t0) * 1000), resultado["bytes"])


def anotar_externa(d: dict[str, Any]) -> None:
    """Una solicitud que atendió la API en Rust (api-rust/): se anota igual que las propias, con el mismo seudónimo y
    la misma limpieza, para que la bitácora tenga un solo dueño mientras las dos APIs conviven."""
    if not activo():
        return
    from hif.zona import publico
    ruta_http = str(d.get("ruta") or "")[:300]
    origen = str(d.get("origen") or "").strip().lower()
    sesion = str(d.get("sesion") or "").strip()
    s = {"id": str(d.get("id") or "")[:40] or nuevo_id(), "cuando": str(d.get("cuando") or "")[:40] or _ahora(),
         "metodo": str(d.get("metodo") or "")[:10], "ruta": ruta_http,
         "parametros": limpiar(str(d.get("parametros") or ""), 300), "canal": _canal(ruta_http),
         "origen": origen if origen in ORIGENES else "", "visitante": seudonimo(str(d.get("ip") or "")),
         "sesion": sesion if _SESION.match(sesion) else "", "agente": agente(str(d.get("agente") or "")),
         "publico": int(publico.activo()), "version": str(d.get("version") or "")[:24],
         "consulta": "", "error": str(d.get("error") or "")[:300]}
    registrar_solicitud(s, int(d.get("estado") or 0), int(d.get("ms") or 0), int(d.get("bytes") or 0))


def registrar_solicitud(s: dict[str, Any], estado: int, ms: int, bytes_: int) -> None:
    fila = (s["id"], s["cuando"], s["metodo"], s["ruta"], s["parametros"], estado, ms, bytes_, s["canal"], s["origen"],
            s["visitante"], s["sesion"], s["agente"], s["publico"], s["version"], s["error"])
    _encolar(lambda con: con.execute("INSERT OR REPLACE INTO solicitudes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", fila))


# ---------- cada consulta al motor ----------

class Registro:
    """Mira pasar los eventos de una investigación y deja la consulta anotada, con su traza."""

    def __init__(self, pregunta: str, lugar: str, perfil: str, lente: str) -> None:
        s = solicitud_actual()
        from hif.zona import publico
        # el id de la consulta es el del request que la trajo: la pantalla lo recibe en X-Solicitud-Id
        propio = s is not None and not s.get("consulta")
        self.id = s["id"] if propio else nuevo_id()
        if s is not None and propio:
            s["consulta"] = self.id
        self.f: dict[str, Any] = {
            "id": self.id, "solicitud": (s or {}).get("id", ""), "inicio": _ahora(), "fin": "", "estado": "en_curso",
            "canal": (s or {}).get("canal", "codigo"), "origen": (s or {}).get("origen", ""),
            "visitante": (s or {}).get("visitante", ""), "sesion": (s or {}).get("sesion", ""),
            "publico": int(publico.activo()), "version": version(), "pregunta": limpiar(pregunta),
            "huella": huella(pregunta), "lugar_pedido": limpiar(lugar, 300), "perfil_pedido": str(perfil or "")[:40],
            "lente_pedida": str(lente or "")[:40],
        }
        self.fuentes: dict[str, dict[str, Any]] = {}
        self.traza: list[str] = []
        self.largo = 0
        self.n = 0
        self.forzado = ""
        self.con_prensa = False  # respondió con una frase textual de la prensa

    # -- los eventos --
    def ver(self, e: dict[str, Any]) -> None:
        self.n += 1
        tipo = e.get("evento")
        f = self.f
        if tipo == "clasificacion":
            f.update(tipo=str(e.get("tipo", "")), perfil=str(e.get("perfil", "")), horizonte=str(e.get("horizonte", "")),
                     motivo=limpiar(e.get("motivo"), 400), lente=str(e.get("lente", "") or f.get("lente", "")))
        elif tipo == "lugar":
            lat, lon = e.get("lat"), e.get("lon")
            f.update(lugar=limpiar(e.get("nombre") or e.get("texto"), 300), comuna=str(e.get("comuna", "")),
                     region=str(e.get("region_nombre") or e.get("region") or ""), alcance=str(e.get("alcance", "")),
                     lat=round(lat, 4) if isinstance(lat, (int, float)) else None,
                     lon=round(lon, 4) if isinstance(lon, (int, float)) else None)
        elif tipo == "lente":
            f.update(lente=str(e.get("lente", "")), precarga=str(e.get("precarga", "")))
        elif tipo == "fuente" and e.get("estado") != "en_curso":
            self.fuentes[str(e.get("id"))] = {"nombre": str(e.get("nombre", ""))[:200], "estado": str(e.get("estado", "")),
                                              "ms": int(e.get("ms") or 0), "detalle": limpiar(e.get("detalle"), 300)}
        elif tipo == "ficha":
            f.update(datos=len(e.get("datos") or []), hechos=len(e.get("hechos") or []),
                     descartados=len(e.get("descartados") or []))
        elif tipo == "proyectos":
            f["proyectos"] = int(e.get("total") or 0)
        elif tipo == "aclaracion":
            if e.get("bloquea"):
                f["aclaracion"] = limpiar(e.get("pregunta"), 400)
        elif tipo == "fuera_de_alcance":
            f["estado"] = "fuera_de_alcance"
        elif tipo == "error":
            f["error"] = limpiar(e.get("mensaje"), 500)
        elif tipo == "respuesta":
            puntos = e.get("puntos") or []
            prensa = e.get("prensa") if not e.get("disponible") and isinstance(e.get("prensa"), dict) else None
            if prensa:  # la frase textual de una noticia (hif/zona/noticias.py · desde_la_prensa)
                self.con_prensa = True
            texto = (f"Según {prensa.get('medio')} ({prensa.get('fecha')}, prensa): «{prensa.get('frase')}» "
                     f"{prensa.get('url')}" if prensa else
                     e.get("respuesta") if e.get("disponible") else e.get("motivo"))
            f.update(respuesta=limpiar(texto),
                     con_respuesta=int(bool(e.get("disponible") and e.get("respuesta") and puntos)),
                     modelo=str(e.get("modelo") or "")[:80], puntos=len(puntos),
                     citas_descartadas=int(e.get("citas_descartadas") or 0),
                     no_sabemos=json.dumps([limpiar(x, 400) for x in e.get("no_sabemos") or []][:5], ensure_ascii=False))
        elif tipo == "fin":
            uso = e.get("uso") or {}
            f.update(segundos=e.get("segundos"), tokens_entrada=int(uso.get("entrada") or 0),
                     tokens_salida=int(uso.get("salida") or 0), busquedas=int(uso.get("busquedas") or 0),
                     llamadas=json.dumps((uso.get("llamadas") or [])[:50], ensure_ascii=False))
        self._trazar(e)

    def _trazar(self, e: dict[str, Any]) -> None:
        if self.largo >= MAX_TRAZA:
            return
        linea = json.dumps(e, ensure_ascii=False, default=str)
        if len(linea) > MAX_EVENTO:  # un mapa de proyectos entero: queda su resumen
            linea = json.dumps({"evento": e.get("evento"), "omitido": "muy grande", "caracteres": len(linea),
                                "claves": sorted(e)[:40]}, ensure_ascii=False)
        linea = ocultar_nombres(ocultar_datos(linea))
        self.traza.append(linea)
        self.largo += len(linea)

    # -- inicio y fin --
    def empezar(self) -> None:
        f = dict(self.f)
        _encolar(lambda con: con.execute(
            f"INSERT OR IGNORE INTO consultas ({', '.join(f)}) VALUES ({', '.join('?' * len(f))})", tuple(f.values())))

    def estado_final(self) -> str:
        f = self.f
        if self.forzado:
            return self.forzado
        if f["estado"] == "fuera_de_alcance":
            return "fuera_de_alcance"
        if f.get("con_respuesta"):
            return "respondida"
        if self.con_prensa:
            return "prensa"
        if f.get("error"):
            return "error"
        if f.get("aclaracion"):
            return "aclaracion"
        return "sin_respuesta" if self.n else "error"

    def terminar(self) -> None:
        f = self.f
        f["estado"] = self.estado_final()
        f["fin"] = _ahora()
        f["eventos"] = self.n
        ok = sum(1 for x in self.fuentes.values() if x["estado"] == "ok")
        error = sum(1 for x in self.fuentes.values() if x["estado"] == "error")
        f.update(fuentes_ok=ok, fuentes_error=error, fuentes_sin_dato=len(self.fuentes) - ok - error)
        fila, fuentes = dict(f), dict(self.fuentes)
        traza = zlib.compress("\n".join(self.traza).encode("utf-8"), 6)

        def escribir(con: sqlite3.Connection) -> None:
            columnas = list(fila)
            con.execute(f"INSERT OR REPLACE INTO consultas ({', '.join(columnas)}) VALUES "
                        f"({', '.join('?' * len(columnas))})", tuple(fila.values()))
            con.execute("DELETE FROM consulta_fuentes WHERE consulta = ?", (fila["id"],))
            con.executemany("INSERT INTO consulta_fuentes VALUES (?,?,?,?,?,?)",
                            [(fila["id"], k, v["nombre"], v["estado"], v["ms"], v["detalle"]) for k, v in fuentes.items()])
            con.execute("INSERT OR REPLACE INTO trazas VALUES (?,?,?)", (fila["id"], traza, len(traza)))
            con.execute("DELETE FROM indice WHERE id = ?", (fila["id"],))
            con.execute("INSERT INTO indice (id, pregunta, lugar, comuna, tipo, respuesta) VALUES (?,?,?,?,?,?)",
                        (fila["id"], fila["pregunta"], f"{fila['lugar_pedido']} {fila.get('lugar', '')}",
                         fila.get("comuna", ""), fila.get("tipo", ""), fila.get("respuesta", "")))
        _encolar(escribir)
        _a_la_nube(fila, fuentes, self.traza)

    def observar(self, eventos: Iterable[dict[str, Any]]) -> Iterator[dict[str, Any]]:
        self.empezar()
        try:
            for e in eventos:
                try:
                    self.ver(e)
                except Exception:  # noqa: BLE001  (anotar nunca corta la consulta)
                    log.exception("La bitácora no pudo leer un evento")
                yield e
        except GeneratorExit:
            self.forzado = "cortada"
            raise
        except Exception as exc:
            self.forzado = "error"
            self.f["error"] = limpiar(f"{type(exc).__name__}: {exc}", 500)
            raise
        finally:
            cerrar = getattr(eventos, "close", None)
            if cerrar:
                with contextlib.suppress(Exception):
                    cerrar()
            try:
                self.terminar()
            except Exception:  # noqa: BLE001
                log.exception("La bitácora no pudo cerrar la consulta %s", self.id)


def registrada(funcion: Callable[..., Iterable[dict[str, Any]]]) -> Callable[..., Iterator[dict[str, Any]]]:
    """Decorador del motor (`hif.zona.investigar.investigar`): cada llamada queda en la bitácora, venga de donde
    venga (la web, AnIA, /v1, el MCP o un script). El contexto del request se toma al llamar, no al iterar."""
    @functools.wraps(funcion)
    def envoltura(pregunta: str, lugar: str = "", perfil: str = "", *args: Any, **kwargs: Any):
        eventos = funcion(pregunta, lugar, perfil, *args, **kwargs)
        if not activo():
            return eventos
        return Registro(pregunta, lugar, perfil, str(kwargs.get("lente") or "")).observar(eventos)
    return envoltura


# ---------- la opinión de quien preguntó ----------

def valorar(consulta: str, util: bool, comentario: str = "") -> bool:
    """«¿Te sirvió?». False si la consulta no existe."""
    with _leer() as con:
        if con.execute("SELECT 1 FROM consultas WHERE id = ?", (consulta,)).fetchone() is None:
            return False
    s = solicitud_actual() or {}
    fila = (consulta, _ahora(), int(bool(util)), limpiar(comentario, 600), s.get("sesion", ""), s.get("visitante", ""))
    _encolar(lambda con: con.execute(
        "INSERT INTO valoraciones (consulta, cuando, util, comentario, sesion, visitante) VALUES (?,?,?,?,?,?)", fila))
    from hif.services import supabase
    supabase.enviar("valoraciones", {"id": f"{consulta}-{fila[1]}", "consulta": consulta, "cuando": fila[1],
                                     "util": bool(util), "comentario": fila[3]})
    return True


# ---------- copia en Supabase (hif/services/supabase.py) ----------

COLUMNAS_NUBE = ("id", "inicio", "fin", "estado", "canal", "origen", "publico", "pregunta", "huella", "lugar_pedido",
                 "tipo", "perfil", "lente", "lugar", "comuna", "region", "alcance", "lat", "lon", "respuesta",
                 "con_respuesta", "modelo", "no_sabemos", "aclaracion", "error", "fuentes_ok", "fuentes_sin_dato",
                 "fuentes_error", "segundos")
MAX_TRAZA_NUBE = 400  # eventos: la traza completa queda en el archivo local


def _a_la_nube(fila: dict[str, Any], fuentes: dict[str, dict[str, Any]], traza: list[str]) -> None:
    """La consulta terminada, ya sin datos personales (lo mismo que va al archivo), a Supabase. Sin el visitante ni la
    sesión: en la nube basta con la pregunta, lo que se respondió y la traza."""
    from hif.services import supabase
    if not supabase.configurado():
        return
    eventos = []
    for linea in traza[:MAX_TRAZA_NUBE]:
        try:
            eventos.append(json.loads(linea))
        except ValueError:
            continue
    nube = {k: fila.get(k) for k in COLUMNAS_NUBE}
    nube.update(publico=bool(fila.get("publico")), con_respuesta=bool(fila.get("con_respuesta")),
                no_sabemos=json.loads(fila["no_sabemos"]) if isinstance(fila.get("no_sabemos"), str) and fila["no_sabemos"] else [],
                fuentes=[{"id": k, **v} for k, v in fuentes.items()], traza=eventos)
    supabase.enviar("consultas", nube)


# ---------- leer ----------

def _fts(q: str) -> str:
    palabras = re.findall(r"\w+", _sin_tildes(q))
    return " ".join(f'"{p}"*' for p in palabras[:12])


def _filtros(f: dict[str, Any], tabla: str = "c") -> tuple[str, list[Any]]:
    donde, args = [], []
    for campo in ("estado", "canal", "origen", "tipo", "sesion", "visitante", "huella", "lente"):
        if v := str(f.get(campo) or "").strip():
            donde.append(f"{tabla}.{campo} = ?")
            args.append(v)
    if v := str(f.get("comuna") or "").strip():
        donde.append(f"lower({tabla}.comuna) = lower(?)")
        args.append(v)
    if v := str(f.get("desde") or "").strip():
        donde.append(f"{tabla}.inicio >= ?")
        args.append(v)
    if v := str(f.get("hasta") or "").strip():
        donde.append(f"{tabla}.inicio < ?")
        args.append(v)
    if v := str(f.get("antes") or "").strip():  # paginación: las anteriores a este id
        donde.append(f"{tabla}.id < ?")
        args.append(v)
    if f.get("valorada") in ("no_util", "util"):
        donde.append(f"EXISTS (SELECT 1 FROM valoraciones v WHERE v.consulta = {tabla}.id AND v.util = ?)")
        args.append(1 if f["valorada"] == "util" else 0)
    return (" AND ".join(donde), args)


def buscar(q: str = "", *, limite: int = 50, **filtros: Any) -> dict[str, Any]:
    """Las consultas, las más nuevas primero. `q` busca por palabras en la pregunta, el lugar, el tipo y la respuesta.
    Filtros: estado, canal, origen, tipo, comuna, lente, sesion, visitante, huella, desde, hasta, valorada, antes."""
    limite = max(1, min(500, int(limite)))
    donde, args = _filtros(filtros)
    columnas = ", ".join(f"c.{x}" for x in COLUMNAS_LISTA)
    if q.strip() and (consulta_fts := _fts(q)):
        sql = (f"SELECT {columnas} FROM indice i JOIN consultas c ON c.id = i.id WHERE indice MATCH ?"
               f"{' AND ' + donde if donde else ''} ORDER BY c.id DESC LIMIT ?")
        args = [consulta_fts, *args]
    else:
        # por id, que es también el orden de llegada: así la paginación (`antes`) corta donde ordena
        sql = f"SELECT {columnas} FROM consultas c{' WHERE ' + donde if donde else ''} ORDER BY c.id DESC LIMIT ?"
    with _leer() as con:
        filas = [dict(r) for r in con.execute(sql, [*args, limite + 1])]
    return {"consultas": filas[:limite], "siguiente": filas[limite - 1]["id"] if len(filas) > limite else ""}


def detalle(consulta: str, *, traza: bool = False) -> dict[str, Any] | None:
    """Todo de una consulta: sus campos, sus fuentes, sus valoraciones, el request que la trajo y, si se pide, la traza."""
    with _leer() as con:
        fila = con.execute("SELECT * FROM consultas WHERE id = ?", (consulta,)).fetchone()
        if fila is None:
            return None
        salida = dict(fila)
        for campo in ("no_sabemos", "llamadas"):
            with contextlib.suppress(ValueError):
                salida[campo] = json.loads(salida[campo] or "[]")
        salida["fuentes"] = [dict(r) for r in con.execute(
            "SELECT fuente, nombre, estado, ms, detalle FROM consulta_fuentes WHERE consulta = ? ORDER BY ms", (consulta,))]
        salida["valoraciones"] = [dict(r) for r in con.execute(
            "SELECT cuando, util, comentario FROM valoraciones WHERE consulta = ? ORDER BY cuando", (consulta,))]
        if salida["solicitud"]:
            r = con.execute("SELECT * FROM solicitudes WHERE id = ?", (salida["solicitud"],)).fetchone()
            salida["request"] = dict(r) if r else None
        salida["misma_pregunta"] = con.execute("SELECT count(*) FROM consultas WHERE huella = ?",
                                               (salida["huella"],)).fetchone()[0]
        if traza:
            t = con.execute("SELECT eventos FROM trazas WHERE consulta = ?", (consulta,)).fetchone()
            salida["traza"] = [json.loads(x) for x in zlib.decompress(t[0]).decode("utf-8").splitlines() if x] if t else []
    return salida


def _percentil(valores: list[float], p: float) -> float | None:
    if not valores:
        return None
    v = sorted(valores)
    return round(v[min(len(v) - 1, int(round(p * (len(v) - 1))))], 2)


def resumen(dias: int = 30) -> dict[str, Any]:
    """Qué pregunta la gente, qué no sabemos responder, qué fuente falla, qué opinan y cuánto demora: de los últimos
    `dias` días."""
    desde = (datetime.now(UTC) - timedelta(days=max(1, int(dias)))).isoformat()
    with _leer() as con:
        filas = [dict(r) for r in con.execute(
            "SELECT id, inicio, estado, canal, origen, tipo, comuna, huella, pregunta, segundos, con_respuesta, "
            "visitante, sesion, tokens_entrada, tokens_salida FROM consultas WHERE inicio >= ?", (desde,))]
        fuentes = [dict(r) for r in con.execute(
            "SELECT f.fuente, max(f.nombre) AS nombre, count(*) AS veces, sum(f.estado = 'ok') AS ok, "
            "sum(f.estado = 'sin_dato') AS sin_dato, sum(f.estado = 'error') AS error, avg(f.ms) AS ms_promedio, "
            "max(f.ms) AS ms_max FROM consulta_fuentes f JOIN consultas c ON c.id = f.consulta WHERE c.inicio >= ? "
            "GROUP BY f.fuente ORDER BY error DESC, veces DESC", (desde,))]
        valoraciones = [dict(r) for r in con.execute(
            "SELECT v.cuando, v.util, v.comentario, v.consulta, c.pregunta, c.comuna FROM valoraciones v "
            "JOIN consultas c ON c.id = v.consulta WHERE v.cuando >= ? ORDER BY v.cuando DESC", (desde,))]
        solicitudes = [dict(r) for r in con.execute(
            "SELECT ruta, estado, ms FROM solicitudes WHERE cuando >= ?", (desde,))]
    terminadas = [f for f in filas if f["estado"] != "en_curso"]
    segundos = [float(f["segundos"]) for f in terminadas if f["segundos"] is not None]
    por_huella: dict[str, list[dict[str, Any]]] = {}
    for f in filas:
        por_huella.setdefault(f["huella"], []).append(f)

    def grupo(lista: list[dict[str, Any]]) -> dict[str, Any]:
        ultima = max(lista, key=lambda x: x["inicio"])
        return {"pregunta": ultima["pregunta"], "huella": ultima["huella"], "veces": len(lista),
                "personas": len({x["visitante"] or x["id"] for x in lista}),
                "respondidas": sum(1 for x in lista if x["estado"] == "respondida"),
                "comunas": [c for c, _ in Counter(x["comuna"] for x in lista if x["comuna"]).most_common(5)],
                "ultima": ultima["inicio"], "ultima_id": ultima["id"]}
    frecuentes = sorted((grupo(v) for v in por_huella.values()), key=lambda g: (-g["veces"], g["ultima"]))
    sin_respuesta = sorted((grupo(v) for v in por_huella.values()
                            if not any(x["estado"] == "respondida" for x in v)
                            and any(x["estado"] in ("sin_respuesta", "error", "aclaracion", "fuera_de_alcance") for x in v)),
                           key=lambda g: (-g["veces"], g["ultima"]), reverse=False)
    por_ruta: dict[str, list[int]] = {}
    for s in solicitudes:
        por_ruta.setdefault(s["ruta"], []).append(s["ms"])
    utiles = sum(1 for v in valoraciones if v["util"])

    def contar(campo: str, n: int = 20) -> list[dict[str, Any]]:
        return [{"valor": k or "(sin dato)", "veces": c} for k, c in Counter(f[campo] for f in filas).most_common(n)]

    dias_lista = Counter(f["inicio"][:10] for f in filas)
    return {
        "desde": desde, "dias": dias,
        "totales": {"consultas": len(filas), "personas": len({f["visitante"] for f in filas if f["visitante"]}),
                    "sesiones": len({f["sesion"] for f in filas if f["sesion"]}),
                    "preguntas_distintas": len(por_huella),
                    "respondidas": sum(1 for f in filas if f["estado"] == "respondida"),
                    "tasa_respuesta": round(sum(1 for f in terminadas if f["estado"] == "respondida") / len(terminadas), 3)
                    if terminadas else None,
                    "segundos_mediana": _percentil(segundos, 0.5), "segundos_p90": _percentil(segundos, 0.9),
                    "tokens_entrada": sum(f["tokens_entrada"] for f in filas),
                    "tokens_salida": sum(f["tokens_salida"] for f in filas),
                    "solicitudes": len(solicitudes),
                    "errores_servidor": sum(1 for s in solicitudes if s["estado"] >= 500)},
        "por_dia": [{"dia": d, "consultas": dias_lista[d]} for d in sorted(dias_lista)],
        "por_estado": contar("estado"), "por_tipo": contar("tipo"), "por_canal": contar("canal"),
        "por_origen": contar("origen"), "por_comuna": contar("comuna"),
        "frecuentes": frecuentes[:20],
        "sin_respuesta": sin_respuesta[:20],
        "fuentes": [{**f, "ms_promedio": round(f["ms_promedio"] or 0), "tasa_error": round((f["error"] or 0) / f["veces"], 3)}
                    for f in fuentes],
        "valoraciones": {"total": len(valoraciones), "utiles": utiles, "no_utiles": len(valoraciones) - utiles,
                         "comentarios": [v for v in valoraciones if v["comentario"]][:20]},
        "rutas": sorted(({"ruta": r, "veces": len(ms), "ms_mediana": _percentil([float(x) for x in ms], 0.5),
                          "ms_p90": _percentil([float(x) for x in ms], 0.9)} for r, ms in por_ruta.items()),
                        key=lambda x: -x["veces"])[:25],
    }


def solicitudes(*, ruta_http: str = "", estado: int | None = None, visitante: str = "", desde: str = "",
                limite: int = 100) -> list[dict[str, Any]]:
    """Los requests, los más nuevos primero."""
    donde, args = [], []
    if ruta_http:
        donde.append("ruta LIKE ?")
        args.append(ruta_http.rstrip("*") + "%")
    if estado is not None:
        donde.append("estado = ?")
        args.append(estado)
    if visitante:
        donde.append("visitante = ?")
        args.append(visitante)
    if desde:
        donde.append("cuando >= ?")
        args.append(desde)
    sql = f"SELECT * FROM solicitudes{' WHERE ' + ' AND '.join(donde) if donde else ''} ORDER BY cuando DESC LIMIT ?"
    with _leer() as con:
        return [dict(r) for r in con.execute(sql, [*args, max(1, min(1000, int(limite)))])]


COLUMNAS_EXPORTAR = ("id", "inicio", "fin", "estado", "canal", "origen", "visitante", "sesion", "version", "pregunta",
                     "huella", "lugar_pedido", "perfil_pedido", "tipo", "perfil", "lente", "lugar", "comuna", "region",
                     "lat", "lon", "respuesta", "con_respuesta", "modelo", "puntos", "fuentes_ok", "fuentes_sin_dato",
                     "fuentes_error", "segundos", "tokens_entrada", "tokens_salida")


def exportar(formato: str = "jsonl", q: str = "", **filtros: Any) -> Iterator[str]:
    """Las consultas en JSON Lines o CSV (para una planilla o para entrenar/evaluar), de a una línea."""
    donde, args = _filtros(filtros)
    if q.strip() and (consulta_fts := _fts(q)):
        donde = f"c.id IN (SELECT id FROM indice WHERE indice MATCH ?){' AND ' + donde if donde else ''}"
        args = [consulta_fts, *args]
    sql = (f"SELECT {', '.join('c.' + x for x in COLUMNAS_EXPORTAR)} FROM consultas c"
           f"{' WHERE ' + donde if donde else ''} ORDER BY c.inicio")
    with _leer() as con:
        filas = con.execute(sql, args).fetchall()
    if formato == "csv":
        salida = io.StringIO()
        escritor = csv.writer(salida)
        escritor.writerow(COLUMNAS_EXPORTAR)
        yield salida.getvalue()
        for f in filas:
            salida.seek(0)
            salida.truncate()
            escritor.writerow(list(f))
            yield salida.getvalue()
        return
    for f in filas:
        yield json.dumps(dict(f), ensure_ascii=False) + "\n"


def estado() -> dict[str, Any]:
    """Cuánto hay guardado."""
    r = ruta()
    if not r.is_file():
        return {"existe": False, "activo": activo(), "ruta": str(r), "consultas": 0, "solicitudes": 0}
    with _leer() as con:
        n = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
             for t in ("consultas", "solicitudes", "valoraciones", "trazas")}
        rango = con.execute("SELECT coalesce(min(inicio), ''), coalesce(max(inicio), '') FROM consultas").fetchone()
    return {"existe": True, "activo": activo(), "ruta": str(r), "megas": round(r.stat().st_size / 1e6, 2), **n,
            "primera": rango[0], "ultima": rango[1], "retencion_dias": {"consultas": _dias("CONSULTAS_DIAS", 365),
                                                                         "solicitudes": _dias("SOLICITUDES_DIAS", 90)}}


# ---------- mantención ----------

def purgar(con: sqlite3.Connection | None = None, *, dias_consultas: int | None = None,
           dias_solicitudes: int | None = None) -> dict[str, int]:
    """Borra lo que pasó el plazo de retención. Devuelve cuánto borró."""
    propia = con is None
    con = con or _conectar()
    try:
        ahora = datetime.now(UTC)
        hasta_c = (ahora - timedelta(days=dias_consultas or _dias("CONSULTAS_DIAS", 365))).isoformat()
        hasta_s = (ahora - timedelta(days=dias_solicitudes or _dias("SOLICITUDES_DIAS", 90))).isoformat()
        viejas = [r[0] for r in con.execute("SELECT id FROM consultas WHERE inicio < ?", (hasta_c,))]
        for tabla, campo in (("consulta_fuentes", "consulta"), ("trazas", "consulta"), ("valoraciones", "consulta"),
                             ("indice", "id"), ("consultas", "id")):
            con.executemany(f"DELETE FROM {tabla} WHERE {campo} = ?", [(i,) for i in viejas])
        borradas_s = con.execute("DELETE FROM solicitudes WHERE cuando < ?", (hasta_s,)).rowcount
        if propia:
            con.commit()
        return {"consultas": len(viejas), "solicitudes": borradas_s}
    finally:
        if propia:
            con.close()


def _purgar_si_toca(con: sqlite3.Connection) -> None:
    """Una vez al día, desde el hilo de la bitácora."""
    hoy = datetime.now(UTC).date().isoformat()
    fila = con.execute("SELECT valor FROM meta WHERE clave = 'purga'").fetchone()
    if fila and fila[0] == hoy:
        return
    purgar(con)
    con.execute("INSERT OR REPLACE INTO meta (clave, valor) VALUES ('purga', ?)", (hoy,))


def respaldar(carpeta: Path | None = None, conservar: int = 7) -> Path | None:
    """Copia de hoy en `data/respaldos/consultas-AAAAMMDD.sqlite` (una por día, quedan las `conservar` más nuevas)."""
    vaciar()
    origen = ruta()
    if not origen.is_file():
        return None
    carpeta = carpeta or origen.parent / "respaldos"
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{origen.stem}-{datetime.now().strftime('%Y%m%d')}.sqlite"
    if not destino.exists():
        parcial = destino.with_suffix(".parcial")
        desde_, hacia = sqlite3.connect(origen), sqlite3.connect(parcial)
        try:
            desde_.backup(hacia)
        finally:
            hacia.close()
            desde_.close()
        parcial.replace(destino)
        for vieja in sorted(carpeta.glob(f"{origen.stem}-????????.sqlite"))[:-max(1, conservar)]:
            vieja.unlink()
    return destino
