"""Cuentas de usuario opcionales de «Lo que viene»: registro, sesión e historial de consultas.

Todo el producto funciona sin cuenta. Con sesión iniciada, el servidor guarda cada consulta del chat y del globo
para que la persona la vuelva a abrir. Sin sesión no se guarda nada.

- Base: SQLite en `data/cuentas.sqlite` (ignorada por git). Se crea sola con `iniciar()`.
- Contraseñas: `hashlib.scrypt` con sal aleatoria por usuario. Nunca se guardan en texto.
- Sesión: cookie firmada con HMAC-SHA256 (`SESION_SECRETO`). No guarda datos, solo el id del usuario, su
  generación de sesión (`sesion_gen`) y el vencimiento. Cada pedido compara la generación con la base: cuando
  cambian las credenciales (por ejemplo, al vincular Google), la generación sube y las cookies anteriores dejan de
  valer. Si la cuenta se elimina, la cookie tampoco vale.
- Google: OpenID Connect con código de autorización. `state` y `nonce` viajan en una cookie firmada de corta
  vida. El ID token se verifica con las llaves públicas de Google (firma, audiencia, emisor y vencimiento) usando
  PyJWT. Solo sale a la red cuando alguien pulsa el botón de Google: importar este módulo no hace llamadas.

Variables de entorno: GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, SESION_SECRETO y URL_BASE_PUBLICA.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode

from hif import config  # noqa: F401  (carga .env y .env.local)

log = logging.getLogger("cuentas")

RUTA_DB = config.ROOT / "data" / "cuentas.sqlite"
LARGO_MINIMO = 10
LARGO_MAXIMO = 256
MAX_CONSULTAS = 500  # por usuario: al pasar el tope se borran las más antiguas
LARGO_RESUMEN = 300
DURACION_SESION = 30 * 24 * 3600  # 30 días
DURACION_ESTADO = 10 * 60  # el viaje a Google y de vuelta
COOKIE_SESION = "lqv_sesion"
COOKIE_GOOGLE = "lqv_google"
ORIGENES = ("chat", "globo")

GOOGLE_AUTORIZAR = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_LLAVES = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_EMISORES = ("https://accounts.google.com", "accounts.google.com")
RUTA_CALLBACK = "/auth/google/callback"

_CORREO = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$")
_SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    correo TEXT NOT NULL UNIQUE,
    hash_contrasena TEXT,
    google_sub TEXT UNIQUE,
    nombre TEXT NOT NULL DEFAULT '',
    sesion_gen INTEGER NOT NULL DEFAULT 0,
    creado TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE TABLE IF NOT EXISTS consultas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    fecha TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    lente TEXT NOT NULL DEFAULT '',
    perfil TEXT NOT NULL DEFAULT '',
    pregunta TEXT NOT NULL,
    resumen TEXT NOT NULL DEFAULT '',
    origen TEXT NOT NULL CHECK (origen IN ('chat', 'globo'))
);
CREATE INDEX IF NOT EXISTS consultas_usuario ON consultas(usuario_id, id);
"""


class CuentaInvalida(ValueError):
    """Datos de registro o de entrada que no sirven. El mensaje se puede mostrar a la persona."""


class GoogleInvalido(RuntimeError):
    """El regreso desde Google no se pudo verificar. El detalle va al log, no a la persona."""


@dataclass(frozen=True)
class Usuario:
    id: int
    correo: str
    nombre: str
    con_contrasena: bool
    con_google: bool
    gen: int = 0  # generación de sesión: va en la cookie y no se muestra

    def a_dict(self) -> dict:
        return {"correo": self.correo, "nombre": self.nombre,
                "con_contrasena": self.con_contrasena, "con_google": self.con_google}


# ---------- base de datos ----------

class Cuentas:
    """Acceso a `cuentas.sqlite`. Una conexión por operación: SQLite es rápido y así no hay estado compartido."""

    def __init__(self, ruta: Path | str = RUTA_DB):
        self.ruta = Path(ruta)
        self._candado = threading.Lock()

    def iniciar(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        with self._con() as con:
            con.executescript(ESQUEMA)
            # Bases creadas antes de `sesion_gen`: se agrega la columna sin tocar los datos.
            columnas = {f["name"] for f in con.execute("PRAGMA table_info(usuarios)")}
            if "sesion_gen" not in columnas:
                con.execute("ALTER TABLE usuarios ADD COLUMN sesion_gen INTEGER NOT NULL DEFAULT 0")

    def _con(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.ruta, timeout=10)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        return con

    def _ejecutar(self, sql: str, args: tuple = ()) -> sqlite3.Cursor:
        with self._candado, self._con() as con:
            return con.execute(sql, args)

    @staticmethod
    def _usuario(fila: sqlite3.Row | None) -> Usuario | None:
        if fila is None:
            return None
        return Usuario(id=fila["id"], correo=fila["correo"], nombre=fila["nombre"],
                       con_contrasena=bool(fila["hash_contrasena"]), con_google=bool(fila["google_sub"]),
                       gen=fila["sesion_gen"])

    def usuario(self, usuario_id: int) -> Usuario | None:
        with self._con() as con:
            return self._usuario(con.execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,)).fetchone())

    def sesion(self, usuario_id: int, gen: int) -> Usuario | None:
        """El usuario solo si existe y la generación de la cookie es la actual (las credenciales no cambiaron)."""
        u = self.usuario(usuario_id)
        return u if u and u.gen == gen else None

    # --- correo y contraseña ---

    def registrar(self, correo: str, contrasena: str, nombre: str = "") -> Usuario:
        correo = normalizar_correo(correo)
        validar_contrasena(contrasena)
        try:
            with self._candado, self._con() as con:
                cur = con.execute("INSERT INTO usuarios (correo, hash_contrasena, nombre) VALUES (?, ?, ?)",
                                  (correo, hash_contrasena(contrasena), nombre.strip()[:80]))
                usuario_id = cur.lastrowid
        except sqlite3.IntegrityError:
            # Mismo mensaje que cualquier otro fallo: no revela si el correo ya tiene cuenta.
            raise CuentaInvalida(MENSAJE_REGISTRO) from None
        return self.usuario(usuario_id)

    def entrar(self, correo: str, contrasena: str) -> Usuario | None:
        """El usuario si el correo y la contraseña calzan; si no, None (sin decir qué falló)."""
        try:
            correo = normalizar_correo(correo)
        except CuentaInvalida:
            correo = ""
        with self._con() as con:
            fila = con.execute("SELECT * FROM usuarios WHERE correo = ?", (correo,)).fetchone()
        guardado = fila["hash_contrasena"] if fila else None
        # Sin cuenta o con cuenta solo de Google, igual se calcula un hash: el tiempo de respuesta no delata nada.
        if not verificar_contrasena(contrasena or "", guardado or _HASH_SENUELO) or not guardado:
            return None
        return self._usuario(fila)

    # --- Google ---

    def entrar_con_google(self, sub: str, correo: str, correo_verificado: bool, nombre: str = "") -> Usuario:
        """Busca por `sub`; si no, vincula por correo verificado (y borra la contraseña, que nadie verificó);
        si no, crea la cuenta sin contraseña."""
        if not sub:
            raise GoogleInvalido("token sin sub")
        with self._candado, self._con() as con:
            fila = con.execute("SELECT * FROM usuarios WHERE google_sub = ?", (sub,)).fetchone()
            if fila:
                return self._usuario(fila)
            if not correo_verificado:
                raise GoogleInvalido("correo de Google sin verificar")
            correo = normalizar_correo(correo)
            fila = con.execute("SELECT * FROM usuarios WHERE correo = ?", (correo,)).fetchone()
            if fila:
                if fila["google_sub"]:  # el correo ya está ligado a otra cuenta de Google
                    raise GoogleInvalido("correo ligado a otro sub")
                # Google demostró quién es dueño del correo; la contraseña nunca se verificó y pudo crearla otra
                # persona («toma de cuenta anticipada»). Se borra: desde ahora la cuenta entra solo con Google.
                con.execute("UPDATE usuarios SET google_sub = ?, hash_contrasena = NULL, sesion_gen = sesion_gen + 1, "
                            "nombre = CASE WHEN nombre = '' THEN ? ELSE nombre END WHERE id = ?",
                            (sub, nombre.strip()[:80], fila["id"]))
                usuario_id = fila["id"]
            else:
                usuario_id = con.execute("INSERT INTO usuarios (correo, google_sub, nombre) VALUES (?, ?, ?)",
                                         (correo, sub, nombre.strip()[:80])).lastrowid
        return self.usuario(usuario_id)

    def eliminar_usuario(self, usuario_id: int) -> None:
        """Borra la cuenta y, por la llave foránea en cascada, todas sus consultas."""
        with self._candado, self._con() as con:
            con.execute("DELETE FROM consultas WHERE usuario_id = ?", (usuario_id,))
            con.execute("DELETE FROM usuarios WHERE id = ?", (usuario_id,))

    # --- historial ---

    def guardar_consulta(self, usuario_id: int, pregunta: str, *, origen: str, lente: str = "",
                         perfil: str = "", resumen: str = "") -> int:
        if origen not in ORIGENES:
            raise ValueError(f"origen inválido: {origen}")
        pregunta = pregunta.strip()[:2000]
        if not pregunta:
            raise ValueError("pregunta vacía")
        with self._candado, self._con() as con:
            nuevo = con.execute(
                "INSERT INTO consultas (usuario_id, lente, perfil, pregunta, resumen, origen) VALUES (?, ?, ?, ?, ?, ?)",
                (usuario_id, lente[:80], perfil[:40], pregunta, resumir(resumen), origen)).lastrowid
            con.execute("DELETE FROM consultas WHERE usuario_id = ? AND id NOT IN "
                        "(SELECT id FROM consultas WHERE usuario_id = ? ORDER BY id DESC LIMIT ?)",
                        (usuario_id, usuario_id, MAX_CONSULTAS))
        return nuevo

    def consultas(self, usuario_id: int, limite: int = 200) -> list[dict]:
        with self._con() as con:
            filas = con.execute("SELECT id, fecha, lente, perfil, pregunta, resumen, origen FROM consultas "
                                "WHERE usuario_id = ? ORDER BY id DESC LIMIT ?", (usuario_id, limite)).fetchall()
        return [dict(f) for f in filas]

    def borrar_consulta(self, usuario_id: int, consulta_id: int) -> bool:
        return self._ejecutar("DELETE FROM consultas WHERE id = ? AND usuario_id = ?",
                              (consulta_id, usuario_id)).rowcount > 0

    def borrar_consultas(self, usuario_id: int) -> int:
        return self._ejecutar("DELETE FROM consultas WHERE usuario_id = ?", (usuario_id,)).rowcount


MENSAJE_REGISTRO = "No pudimos crear la cuenta con esos datos. Si ya tienes una, entra con tu correo o con Google."
MENSAJE_ENTRAR = "El correo o la contraseña no son correctos."


def normalizar_correo(correo: str) -> str:
    correo = (correo or "").strip().lower()
    if not _CORREO.match(correo) or len(correo) > 254:
        raise CuentaInvalida("Escribe un correo válido.")
    return correo


def validar_contrasena(contrasena: str) -> None:
    if not isinstance(contrasena, str) or len(contrasena) < LARGO_MINIMO:
        raise CuentaInvalida(f"La contraseña debe tener al menos {LARGO_MINIMO} caracteres.")
    if len(contrasena) > LARGO_MAXIMO:
        raise CuentaInvalida(f"La contraseña puede tener hasta {LARGO_MAXIMO} caracteres.")


def resumir(texto: str) -> str:
    texto = re.sub(r"\s+", " ", (texto or "").replace("**", "")).strip()
    return texto if len(texto) <= LARGO_RESUMEN else texto[: LARGO_RESUMEN - 1].rstrip() + "…"


# ---------- contraseñas ----------

def hash_contrasena(contrasena: str) -> str:
    sal = secrets.token_bytes(16)
    h = hashlib.scrypt(contrasena.encode(), salt=sal, **_SCRYPT)
    return f"scrypt${_SCRYPT['n']}${_SCRYPT['r']}${_SCRYPT['p']}${sal.hex()}${h.hex()}"


def verificar_contrasena(contrasena: str, guardado: str) -> bool:
    try:
        _, n, r, p, sal, h = guardado.split("$")
        calculado = hashlib.scrypt(contrasena[:LARGO_MAXIMO].encode(), salt=bytes.fromhex(sal), n=int(n), r=int(r),
                                   p=int(p), dklen=len(bytes.fromhex(h)))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(calculado.hex(), h)


_HASH_SENUELO = hash_contrasena(secrets.token_urlsafe(16))


# ---------- cookies firmadas ----------

def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode()


def _de_b64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


class Firmador:
    """Firma y verifica valores JSON con HMAC-SHA256 y vencimiento. Sin secreto configurado, usa uno al azar
    por proceso: las sesiones se pierden al reiniciar, pero nada queda firmado con un valor conocido."""

    def __init__(self, secreto: str | None = None):
        secreto = secreto or os.environ.get("SESION_SECRETO", "")
        if not secreto:
            log.warning("SESION_SECRETO no está definido: las sesiones se pierden al reiniciar el servidor.")
            secreto = secrets.token_urlsafe(32)
        self._llave = hashlib.sha256(secreto.encode()).digest()

    def _firma(self, proposito: str, cuerpo: str) -> str:
        return _b64(hmac.new(self._llave, f"{proposito}.{cuerpo}".encode(), hashlib.sha256).digest())

    def firmar(self, proposito: str, datos: dict, duracion: int) -> str:
        cuerpo = _b64(json.dumps({**datos, "exp": int(time.time()) + duracion}, separators=(",", ":")).encode())
        return f"{cuerpo}.{self._firma(proposito, cuerpo)}"

    def leer(self, proposito: str, valor: str | None) -> dict | None:
        if not valor or valor.count(".") != 1:
            return None
        cuerpo, firma = valor.split(".")
        if not hmac.compare_digest(firma, self._firma(proposito, cuerpo)):
            return None
        try:
            datos = json.loads(_de_b64(cuerpo))
        except ValueError:
            return None
        if not isinstance(datos, dict) or int(datos.get("exp", 0)) < time.time():
            return None
        return datos


# ---------- Google (OpenID Connect) ----------

def google_configurado() -> bool:
    return bool(os.environ.get("GOOGLE_CLIENT_ID") and os.environ.get("GOOGLE_CLIENT_SECRET"))


def url_base(base_pedido: str) -> str:
    """URL pública del sitio. `URL_BASE_PUBLICA` (por ejemplo, la del túnel https) gana sobre la del pedido."""
    return (os.environ.get("URL_BASE_PUBLICA") or base_pedido).rstrip("/")


def redirect_uri(base_pedido: str) -> str:
    return url_base(base_pedido) + RUTA_CALLBACK


def url_autorizacion(base_pedido: str, state: str, nonce: str) -> str:
    return GOOGLE_AUTORIZAR + "?" + urlencode({
        "client_id": os.environ["GOOGLE_CLIENT_ID"], "redirect_uri": redirect_uri(base_pedido),
        "response_type": "code", "scope": "openid email profile", "state": state, "nonce": nonce,
        "prompt": "select_account",
    })


def _pedir_token(codigo: str, uri: str) -> dict:
    """Cambia el código por los tokens. Única llamada a Google junto con `_llaves_google`."""
    import httpx

    r = httpx.post(GOOGLE_TOKEN, data={
        "code": codigo, "client_id": os.environ["GOOGLE_CLIENT_ID"],
        "client_secret": os.environ["GOOGLE_CLIENT_SECRET"], "redirect_uri": uri, "grant_type": "authorization_code",
    }, timeout=15)
    if r.status_code != 200:
        raise GoogleInvalido(f"el token respondió {r.status_code}")
    return r.json()


_cache_llaves: dict = {"hasta": 0.0, "llaves": None}


def _llaves_google() -> dict:
    """JWKS de Google, con una hora de caché."""
    import httpx

    if _cache_llaves["llaves"] and _cache_llaves["hasta"] > time.time():
        return _cache_llaves["llaves"]
    r = httpx.get(GOOGLE_LLAVES, timeout=15)
    r.raise_for_status()
    _cache_llaves.update(llaves=r.json(), hasta=time.time() + 3600)
    return _cache_llaves["llaves"]


def verificar_id_token(id_token: str, nonce: str) -> dict:
    """Valida firma (RS256 con las llaves de Google), audiencia, emisor, vencimiento y nonce."""
    import jwt

    try:
        kid = jwt.get_unverified_header(id_token).get("kid")
        jwk = next((k for k in _llaves_google().get("keys", []) if k.get("kid") == kid), None)
        if jwk is None:
            raise GoogleInvalido("kid desconocido")
        datos = jwt.decode(id_token, jwt.PyJWK(jwk).key, algorithms=["RS256"],
                           audience=os.environ["GOOGLE_CLIENT_ID"], issuer=list(GOOGLE_EMISORES),
                           options={"require": ["exp", "iat", "iss", "aud", "sub"]}, leeway=60)
    except jwt.PyJWTError as e:
        raise GoogleInvalido(f"id_token inválido: {type(e).__name__}") from None
    if not nonce or not hmac.compare_digest(str(datos.get("nonce", "")), nonce):
        raise GoogleInvalido("nonce no coincide")
    return datos


def completar_google(codigo: str, base_pedido: str, nonce: str) -> dict:
    """Código de Google → datos verificados del ID token."""
    tokens = _pedir_token(codigo, redirect_uri(base_pedido))
    if not tokens.get("id_token"):
        raise GoogleInvalido("respuesta sin id_token")
    return verificar_id_token(tokens["id_token"], nonce)
