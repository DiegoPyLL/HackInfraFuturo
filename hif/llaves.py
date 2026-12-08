"""Llaves de la API: quién usa `/v1` y `/mcp`, con un tope diario por llave.

Sin esto, cualquiera con el enlace usa la API y lo único que lo frena es un tope por IP, que a un agente en la nube
(cambia de IP) no le dice nada. Con una llave se sabe quién llama, cuánto, y se le puede cortar.

    python scripts/llaves.py crear --nombre "Agente de Diego" --tope-dia 2000 --tope-ia 10
    python scripts/llaves.py listar | uso | revocar <id>

**Cómo se manda** (cualquiera de las tres):

    Authorization: Bearer lqv_ab12cd34_…        # lo normal en un agente o en un script
    X-API-Key: lqv_ab12cd34_…
    https://…/mcp/lugares?llave=lqv_ab12cd34_…   # para los clientes MCP que solo dejan pegar una URL (claude.ai)

**Cuándo se exige** (`API_LLAVES`):

- `opcional` (por defecto): sin llave se entra igual, con los topes por IP de siempre. Una llave que se manda tiene
  que ser válida (si no, 401), se cuenta, y no pasa por el tope por IP.
- `exigir`: `/v1` y `/mcp*` responden 401 sin una llave válida. Es lo que va en un sitio abierto a agentes de otros.

**Topes por llave, por día** (hora de Chile; cada llave tiene los suyos):

- `tope_dia`: peticiones en total (por defecto 5.000).
- `tope_ia`: llamadas que gastan nuestro modelo (por defecto 20): `preguntar` y `encargo` en `/v1`; `ask_chile_law`,
  `investigar_zona` y `encargo` en el MCP. Con 0, esa llave no puede usar la IA.

Pasado un tope: 429 con `Retry-After` hasta la medianoche. Cada respuesta dice cuánto queda (`X-Cupo-Restante`,
`X-Cupo-IA-Restante`).

**Dónde se guardan.** En `data/llaves.sqlite` (fuera de git) va el id, el nombre, los topes y el SHA-256 de la llave:
la llave entera se muestra una sola vez, al crearla, y no se puede recuperar. En un servidor sin disco que dure
(Render gratis), las llaves van en la variable `API_LLAVES_FIJAS`, un JSON con lo mismo (`scripts/llaves.py fijas` lo
imprime); ahí el uso del día se cuenta en memoria y parte de cero en cada despliegue.

En la bitácora (hif/consultas.py) quien llama con llave queda como `llave:<id>` en vez del seudónimo de su IP, y la
llave nunca se guarda: ni la de la cabecera ni la de la URL.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from hif import config

PREFIJO = "lqv"
TOPE_DIA, TOPE_IA = 5000, 20
RUTAS = ("/v1", "/mcp")
IA_V1 = re.compile(r"^/v1/comunas/[^/]+/(preguntar|encargo)/?$")
IA_MCP = frozenset({"ask_chile_law", "investigar_zona", "encargo"})
_FORMA = re.compile(rf"^{PREFIJO}_([0-9a-f]{{8}})_[A-Za-z0-9_-]{{20,64}}$")
_EN_URL = re.compile(r"(^|&)(llave|api_key|key)=[^&]*")
_CHILE = ZoneInfo("America/Santiago")
_candado = threading.Lock()
_uso_memoria: dict[tuple[str, str], list[int]] = {}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS llaves (
    id       TEXT PRIMARY KEY,
    hash     TEXT NOT NULL,
    nombre   TEXT NOT NULL DEFAULT '',
    creada   TEXT NOT NULL,
    activa   INTEGER NOT NULL DEFAULT 1,
    tope_dia INTEGER NOT NULL,
    tope_ia  INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS uso (
    id      TEXT NOT NULL,
    dia     TEXT NOT NULL,
    pedidos INTEGER NOT NULL DEFAULT 0,
    ia      INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (id, dia)
);
"""


def modo() -> str:
    """`exigir` u `opcional` (API_LLAVES)."""
    return "exigir" if os.environ.get("API_LLAVES", "").strip().lower() in ("exigir", "1", "si", "sí", "true") \
        else "opcional"


def archivo() -> Path:
    return Path(os.environ.get("LLAVES_DB") or config.ROOT / "data" / "llaves.sqlite")


def _conectar() -> sqlite3.Connection:
    ruta = archivo()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ruta, timeout=5)
    con.row_factory = sqlite3.Row
    con.executescript(ESQUEMA)
    return con


def _hash(llave: str) -> str:
    return hashlib.sha256(llave.encode()).hexdigest()


def hoy() -> str:
    return datetime.now(_CHILE).date().isoformat()


def segundos_a_medianoche() -> int:
    ahora = datetime.now(_CHILE)
    manana = (ahora + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return max(60, int((manana - ahora).total_seconds()))


# ---------- crear, listar, revocar ----------

def crear(nombre: str, tope_dia: int = TOPE_DIA, tope_ia: int = TOPE_IA) -> dict[str, Any]:
    """Crea una llave y la devuelve entera en `llave`: es la única vez que se ve."""
    id_ = secrets.token_hex(4)
    llave = f"{PREFIJO}_{id_}_{secrets.token_urlsafe(24)}"
    fila = {"id": id_, "hash": _hash(llave), "nombre": " ".join(nombre.split())[:80],
            "creada": datetime.now(_CHILE).isoformat(timespec="seconds"), "activa": 1,
            "tope_dia": max(1, int(tope_dia)), "tope_ia": max(0, int(tope_ia))}
    with _conectar() as con:
        con.execute("INSERT INTO llaves VALUES (:id, :hash, :nombre, :creada, :activa, :tope_dia, :tope_ia)", fila)
    return {**{k: v for k, v in fila.items() if k != "hash"}, "llave": llave}


def _fijas() -> dict[str, dict[str, Any]]:
    """Las llaves de `API_LLAVES_FIJAS` (JSON: lista de {id, hash, nombre, tope_dia, tope_ia}), por id."""
    crudo = os.environ.get("API_LLAVES_FIJAS", "").strip()
    if not crudo:
        return {}
    try:
        filas = json.loads(crudo)
    except ValueError:
        return {}
    return {str(f["id"]): {"id": str(f["id"]), "hash": str(f["hash"]), "nombre": str(f.get("nombre", "")),
                           "creada": str(f.get("creada", "")), "activa": 1,
                           "tope_dia": int(f.get("tope_dia", TOPE_DIA)), "tope_ia": int(f.get("tope_ia", TOPE_IA)),
                           "fija": True}
            for f in filas if isinstance(f, dict) and f.get("id") and f.get("hash")}


def _fila(id_: str) -> dict[str, Any] | None:
    fija = _fijas().get(id_)
    if fija:
        return fija
    if not archivo().is_file():
        return None
    with _conectar() as con:
        f = con.execute("SELECT * FROM llaves WHERE id = ?", (id_,)).fetchone()
    return dict(f) if f else None


def listar() -> list[dict[str, Any]]:
    """Todas las llaves (sin el hash), con su uso de hoy."""
    filas = list(_fijas().values())
    if archivo().is_file():
        with _conectar() as con:
            filas += [dict(f) for f in con.execute("SELECT * FROM llaves ORDER BY creada")]
    return [{**{k: v for k, v in f.items() if k != "hash"}, "hoy": uso(f["id"])} for f in filas]


def revocar(id_: str) -> bool:
    with _conectar() as con:
        return con.execute("UPDATE llaves SET activa = 0 WHERE id = ?", (id_,)).rowcount > 0


def fijas_json() -> str:
    """Las llaves activas del archivo, como va en `API_LLAVES_FIJAS` (ids y hashes: no sirve para entrar)."""
    with _conectar() as con:
        filas = [dict(f) for f in con.execute("SELECT id, hash, nombre, creada, tope_dia, tope_ia FROM llaves "
                                              "WHERE activa = 1 ORDER BY creada")]
    return json.dumps(filas, ensure_ascii=False, separators=(",", ":"))


# ---------- validar y contar ----------

def validar(llave: str) -> dict[str, Any] | None:
    """La fila de una llave válida y activa, o None."""
    m = _FORMA.match(llave or "")
    if not m:
        return None
    fila = _fila(m.group(1))
    if not fila or not fila["activa"] or not hmac.compare_digest(fila["hash"], _hash(llave)):
        return None
    return fila


def uso(id_: str, dia: str = "") -> dict[str, int]:
    dia = dia or hoy()
    if id_ in _fijas() or not archivo().is_file():
        p, i = _uso_memoria.get((id_, dia), [0, 0])
        return {"pedidos": p, "ia": i}
    with _conectar() as con:
        f = con.execute("SELECT pedidos, ia FROM uso WHERE id = ? AND dia = ?", (id_, dia)).fetchone()
    return {"pedidos": f["pedidos"], "ia": f["ia"]} if f else {"pedidos": 0, "ia": 0}


def gastar(fila: dict[str, Any], ia: bool = False) -> dict[str, Any]:
    """Cuenta una petición de esta llave si le queda cupo. Devuelve `{"ok", "motivo", "restante", "restante_ia"}`;
    con `ok` falso no se contó nada."""
    id_, dia = fila["id"], hoy()
    with _candado:
        u = uso(id_, dia)
        if u["pedidos"] >= fila["tope_dia"]:
            return {"ok": False, "motivo": "dia", "restante": 0, "restante_ia": max(0, fila["tope_ia"] - u["ia"])}
        if ia and u["ia"] >= fila["tope_ia"]:
            return {"ok": False, "motivo": "ia", "restante": fila["tope_dia"] - u["pedidos"], "restante_ia": 0}
        u = {"pedidos": u["pedidos"] + 1, "ia": u["ia"] + int(ia)}
        if fila.get("fija") or not archivo().is_file():
            _uso_memoria[(id_, dia)] = [u["pedidos"], u["ia"]]
            for clave in [c for c in _uso_memoria if c[1] != dia]:
                del _uso_memoria[clave]
        else:
            with _conectar() as con:
                con.execute("INSERT INTO uso (id, dia, pedidos, ia) VALUES (?, ?, ?, ?) ON CONFLICT (id, dia) DO "
                            "UPDATE SET pedidos = excluded.pedidos, ia = excluded.ia",
                            (id_, dia, u["pedidos"], u["ia"]))
    return {"ok": True, "motivo": "", "restante": fila["tope_dia"] - u["pedidos"],
            "restante_ia": max(0, fila["tope_ia"] - u["ia"])}


def reiniciar() -> None:
    """Para las pruebas: olvida el uso que se lleva en memoria."""
    with _candado:
        _uso_memoria.clear()


# ---------- el middleware ----------

SIN_LLAVE = {"error": "Esta API pide una llave. Mándala en la cabecera «Authorization: Bearer <llave>» o "
                      "«X-API-Key», o en la URL como ?llave=<llave>. Pídesela al equipo de Lo que viene.",
             "error_en": "This API needs a key: send it as «Authorization: Bearer <key>», «X-API-Key» or ?llave=<key>.",
             "codigo": "sin_llave"}
LLAVE_INVALIDA = {"error": "La llave no es válida o fue revocada.", "error_en": "Invalid or revoked API key.",
                  "codigo": "llave_invalida"}
TOPES = {"dia": {"error": "Esta llave ya usó sus peticiones de hoy. El cupo vuelve a medianoche (hora de Chile).",
                 "error_en": "Daily request quota used up for this key. It resets at midnight, Chile time.",
                 "codigo": "tope_dia"},
         "ia": {"error": "Esta llave ya usó sus consultas con IA de hoy. Las demás herramientas siguen disponibles; "
                         "el cupo vuelve a medianoche (hora de Chile).",
                "error_en": "Daily AI quota used up for this key. The other tools still work; it resets at midnight, "
                            "Chile time.", "codigo": "tope_ia"}}


def _cabecera(scope: dict[str, Any], nombre: bytes) -> str:
    for k, v in scope.get("headers") or []:
        if k == nombre:
            return v.decode("latin-1")
    return ""


def llave_de(scope: dict[str, Any]) -> str | None:
    """La llave que viene en la petición: `Authorization: Bearer`, `X-API-Key` o `?llave=` (o `?api_key=`, `?key=`).
    None si no viene ninguna; si viene alguna, aunque esté vacía o mal escrita, se devuelve para validarla: en estas
    rutas, mandar una credencial que no sirve es un 401, no una entrada sin llave."""
    from urllib.parse import parse_qs
    cabeceras = {k: v.decode("latin-1") for k, v in scope.get("headers") or []}
    if b"authorization" in cabeceras:
        valor = cabeceras[b"authorization"].strip()
        return valor[7:].strip() if valor.lower().startswith("bearer ") else valor
    if b"x-api-key" in cabeceras:
        return cabeceras[b"x-api-key"].strip()
    q = parse_qs(scope.get("query_string", b"").decode("latin-1"), keep_blank_values=True)
    for nombre in ("llave", "api_key", "key"):
        if nombre in q:
            return q[nombre][0].strip()
    return None


def _sin_llave_en_url(consulta: str) -> str:
    return _EN_URL.sub(lambda m: f"{m.group(1)}{m.group(2)}=…", consulta)


async def _responder(send: Any, estado: int, cuerpo: dict[str, Any], cabeceras: list[tuple[bytes, bytes]]) -> None:
    datos = json.dumps(cuerpo, ensure_ascii=False).encode()
    await send({"type": "http.response.start", "status": estado,
                "headers": [(b"content-type", b"application/json; charset=utf-8"),
                            (b"content-length", str(len(datos)).encode()), *cabeceras]})
    await send({"type": "http.response.body", "body": datos})


async def _cuerpo(receive: Any) -> tuple[bytes, Any]:
    """Lee el cuerpo entero y devuelve, además, un `receive` que lo vuelve a entregar a la app."""
    trozos, mas = [], True
    while mas:
        m = await receive()
        if m["type"] != "http.request":
            break
        trozos.append(m.get("body") or b"")
        mas = bool(m.get("more_body"))
    cuerpo = b"".join(trozos)
    entregado = False

    async def de_nuevo() -> dict[str, Any]:
        nonlocal entregado
        if not entregado:
            entregado = True
            return {"type": "http.request", "body": cuerpo, "more_body": False}
        return await receive()
    return cuerpo, de_nuevo


def _usa_ia_mcp(cuerpo: bytes) -> bool:
    """¿Este mensaje JSON-RPC (o lote) llama a una herramienta que gasta nuestro modelo?"""
    try:
        datos = json.loads(cuerpo or b"null")
    except ValueError:
        return False
    for m in datos if isinstance(datos, list) else [datos]:
        if isinstance(m, dict) and m.get("method") == "tools/call" \
                and (m.get("params") or {}).get("name") in IA_MCP:
            return True
    return False


class _SinLlaveEnElRegistro(logging.Filter):
    """El registro de accesos de uvicorn escribe la URL entera: la llave que viene en `?llave=` sale como `llave=…`."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(_EN_URL_REGISTRO.sub(lambda m: f"{m.group(1)}=…", a) if isinstance(a, str) else a
                                for a in record.args)
        return True


_EN_URL_REGISTRO = re.compile(r"\b(llave|api_key|key)=[^&\s\"]*")


def proteger_registro() -> None:
    registro = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, _SinLlaveEnElRegistro) for f in registro.filters):
        registro.addFilter(_SinLlaveEnElRegistro())


class Llaves:
    """Middleware ASGI de `/v1` y `/mcp*`: valida la llave, cuenta su uso y corta al pasar su tope. Deja el id en
    `scope["hif.llave"]` (los topes por IP no corren para quien trae llave) y en la bitácora."""

    def __init__(self, app: Any) -> None:
        self.app = app
        proteger_registro()  # se arma al partir la app, con el registro de uvicorn ya configurado

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        ruta = scope.get("path", "")
        if scope.get("type") != "http" or not ruta.startswith(RUTAS) or scope.get("method") == "OPTIONS":
            await self.app(scope, receive, send)
            return
        from hif import consultas
        anotada = consultas.solicitud_actual()
        if anotada is not None:  # la llave de la URL no se guarda en la bitácora
            anotada["parametros"] = _sin_llave_en_url(anotada.get("parametros", ""))
        llave = llave_de(scope)
        if llave is None:
            if modo() == "exigir":
                await _responder(send, 401, SIN_LLAVE, [(b"www-authenticate", b"Bearer")])
                return
            await self.app(scope, receive, send)
            return
        fila = validar(llave)
        if fila is None:
            await _responder(send, 401, LLAVE_INVALIDA, [(b"www-authenticate", b"Bearer")])
            return
        if anotada is not None:
            anotada["visitante"] = f"llave:{fila['id']}"
        ia = bool(IA_V1.match(ruta)) and scope.get("method") == "POST"
        if ruta.startswith("/mcp") and scope.get("method") == "POST":
            cuerpo, receive = await _cuerpo(receive)
            ia = _usa_ia_mcp(cuerpo)
        cuenta = gastar(fila, ia=ia)
        cupo = [(b"x-cupo-restante", str(cuenta["restante"]).encode()),
                (b"x-cupo-ia-restante", str(cuenta["restante_ia"]).encode())]
        if not cuenta["ok"]:
            await _responder(send, 429, TOPES[cuenta["motivo"]],
                             [(b"retry-after", str(segundos_a_medianoche()).encode()), *cupo])
            return
        # la app no ve la llave: ni en la URL ni en las cabeceras
        scope = {**scope, "hif.llave": fila["id"],
                 "query_string": _EN_URL.sub("", scope.get("query_string", b"").decode("latin-1")).lstrip("&").encode(
                     "latin-1"),
                 "headers": [(k, v) for k, v in scope.get("headers") or [] if k not in (b"x-api-key", b"authorization")]}

        async def enviar(m: dict[str, Any]) -> None:
            if m["type"] == "http.response.start":
                m = {**m, "headers": [*m.get("headers", []), *cupo]}
            await send(m)
        await self.app(scope, receive, enviar)
