"""El almacén: cada página que leemos de la web queda guardada, con sus versiones, y se puede buscar.

Antes, lo que traía Firecrawl en una investigación se usaba y se perdía. Ahora toda lectura pasa por aquí
(`hif/services/firecrawl.py` llama a `capturar`), y queda:

- **la página** (`paginas`): url, fuente, comuna, entidad (`snifa:2491`, `seia:308`), cuándo se leyó por primera y
  por última vez, y cuándo cambió;
- **sus versiones** (`versiones`): el texto de cada versión distinta, por hash y comprimido. Leer dos veces lo mismo
  no duplica;
- **un índice de texto** (`texto`, FTS5): búsqueda por palabras sin tildes ni mayúsculas, sobre la versión vigente.

Es un archivo SQLite (`data/almacen.sqlite`, fuera de git; `ALMACEN_DB` lo cambia y `ALMACEN=0` lo apaga). No necesita
servidor ni dependencias.

    from hif import almacen
    almacen.guardar("https://snifa.sma.gob.cl/Sancionatorio/Ficha/2491", markdown)
    almacen.buscar("ruido maquinaria", fuente="snifa", comuna="nunoa")
    almacen.cambios(desde="2026-12-01")
    almacen.diferencia(url)

Datos personales: al guardar se quitan RUT, correos y teléfonos (`privacidad.ocultar_datos`). Los nombres no se pueden
quitar de forma confiable, así que en el sitio público (`ZONA_PUBLICO=1`) el almacén no se consulta, y la búsqueda es
por tema, lugar o entidad: nunca para ubicar a una persona.

Guardar nunca interrumpe una investigación: si el almacén falla, `capturar` lo anota en el log y sigue.
"""

from __future__ import annotations

import contextlib
import contextvars
import difflib
import hashlib
import logging
import os
import re
import sqlite3
import zlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from hif import config
from hif.privacidad import ocultar_datos

log = logging.getLogger("hif.almacen")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS paginas (
    url       TEXT PRIMARY KEY,
    fuente    TEXT NOT NULL,
    comuna    TEXT NOT NULL DEFAULT '',
    entidad   TEXT NOT NULL DEFAULT '',
    titulo    TEXT NOT NULL DEFAULT '',
    hash      TEXT NOT NULL,
    primera   TEXT NOT NULL,
    ultima    TEXT NOT NULL,
    cambio    TEXT NOT NULL,
    lecturas  INTEGER NOT NULL DEFAULT 1,
    versiones INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS paginas_fuente ON paginas (fuente, comuna);
CREATE INDEX IF NOT EXISTS paginas_entidad ON paginas (entidad);
CREATE INDEX IF NOT EXISTS paginas_cambio ON paginas (cambio);
CREATE TABLE IF NOT EXISTS versiones (
    id    INTEGER PRIMARY KEY,
    url   TEXT NOT NULL REFERENCES paginas (url),
    hash  TEXT NOT NULL,
    leido TEXT NOT NULL,
    cuerpo BLOB NOT NULL,
    UNIQUE (url, hash)
);
CREATE VIRTUAL TABLE IF NOT EXISTS texto USING fts5 (url UNINDEXED, titulo, cuerpo,
                                                      tokenize = 'unicode61 remove_diacritics 2');
"""
MAX_TEXTO = 400_000       # una página más larga se corta: es casi siempre un PDF entero o un listado
MAX_DIFERENCIA = 200      # líneas de diferencia que se devuelven
FUENTES = {"snifa.sma.gob.cl": "snifa", "seia.sea.gob.cl": "seia", "www.sea.gob.cl": "seia",
           "www.bcn.cl": "bcn", "www.leychile.cl": "bcn", "sinca.mma.gob.cl": "sinca", "dga.mop.gob.cl": "dga",
           "www.siss.gob.cl": "siss", "www.sma.gob.cl": "sma", "www.contraloria.cl": "contraloria"}

_contexto: contextvars.ContextVar[dict[str, str]] = contextvars.ContextVar("almacen_contexto", default={})
_abierta: contextvars.ContextVar[sqlite3.Connection | None] = contextvars.ContextVar("almacen_conexion", default=None)


# ---------- configuración ----------

def ruta() -> Path:
    return Path(os.environ.get("ALMACEN_DB") or config.ROOT / "data" / "almacen.sqlite")


def activo() -> bool:
    """Se guarda salvo que `ALMACEN=0`."""
    return os.environ.get("ALMACEN", "1").strip().lower() not in ("0", "false", "no")


def consultable() -> bool:
    """Se puede buscar salvo en el sitio público: el texto guardado puede nombrar personas."""
    from hif.zona import publico
    return activo() and not publico.activo()


def _conectar() -> sqlite3.Connection:
    r = ruta()
    r.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(r, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(ESQUEMA)
    return con


@contextlib.contextmanager
def _db():
    """Una conexión por operación, salvo dentro de `lote()`, que comparte la suya."""
    if (abierta := _abierta.get()) is not None:
        yield abierta
        return
    con = _conectar()
    try:
        yield con
        con.commit()
    finally:
        con.close()


@contextlib.contextmanager
def lote():
    """Muchas escrituras en una sola transacción (una importación): `with almacen.lote(): …`. Mucho más rápido."""
    con = _conectar()
    marca = _abierta.set(con)
    try:
        yield
        con.commit()
    finally:
        _abierta.reset(marca)
        con.close()


def _comprimir(texto: str) -> bytes:
    return zlib.compress(texto.encode("utf-8"), 6)


def _texto(dato: bytes | str) -> str:
    return zlib.decompress(dato).decode("utf-8") if isinstance(dato, bytes) else dato


@contextlib.contextmanager
def contexto(**datos: str):
    """Lo que el llamador sabe de las páginas que va a leer: `with almacen.contexto(comuna="Buin"): …`"""
    marca = _contexto.set({**_contexto.get(), **{k: v for k, v in datos.items() if v}})
    try:
        yield
    finally:
        _contexto.reset(marca)


# ---------- de la url a la fuente y la entidad ----------

def fuente_de(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    if host in FUENTES:
        return FUENTES[host]
    if host.endswith(".gob.cl") or host.endswith(".gov.cl"):
        return "gob:" + host.removeprefix("www.")
    if host.startswith(("muni", "www.muni")) or "municipalidad" in host:
        return "municipio:" + host.removeprefix("www.")
    return "web:" + host.removeprefix("www.")


def entidad_de(url: str) -> str:
    """`snifa:<id>` de una ficha de sancionatorio, `sma:<id>` de una unidad fiscalizable, `seia:<id>` de un expediente."""
    u = urlparse(url)
    host = (u.hostname or "").lower()
    if host == "snifa.sma.gob.cl":
        if m := re.search(r"/Sancionatorio/Ficha/(\d+)", u.path):
            return f"snifa:{m.group(1)}"
        if m := re.search(r"/UnidadFiscalizable/Ficha/(\d+)", u.path):
            return f"sma:{m.group(1)}"
    if host == "seia.sea.gob.cl":
        ids = parse_qs(u.query).get("id_expediente") or []
        if ids and ids[0].isdigit():
            return f"seia:{ids[0]}"
    return ""


def _slug(comuna: str) -> str:
    if not comuna:
        return ""
    from hif.zona import lentes
    return lentes.slug(comuna)


def _normal(texto: str) -> str:
    """El texto como se guarda: sin datos personales de contacto y con los espacios parejos (para que el hash no
    cambie por un salto de línea de más)."""
    lineas = [" ".join(ln.split()) for ln in ocultar_datos(texto or "")[:MAX_TEXTO].splitlines()]
    salida: list[str] = []
    for ln in lineas:
        if ln or (salida and salida[-1]):
            salida.append(ln)
    return "\n".join(salida).strip()


def _ahora() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------- guardar ----------

def guardar(url: str, markdown: str, *, fuente: str = "", comuna: str = "", entidad: str = "", titulo: str = "",
            leido: str = "") -> dict[str, Any]:
    """Guarda una lectura. Devuelve `estado`: `nueva`, `igual` (mismo texto que la última vez) o `cambio`."""
    url = (url or "").strip()
    cuerpo = _normal(markdown)
    if not url.startswith(("http://", "https://")) or not cuerpo:
        return {"estado": "ignorada", "url": url}
    ctx = _contexto.get()
    fuente = fuente or ctx.get("fuente") or fuente_de(url)
    comuna = _slug(comuna or ctx.get("comuna", ""))
    entidad = entidad or ctx.get("entidad") or entidad_de(url)
    titulo = " ".join(ocultar_datos(titulo or "").split())[:300]
    leido = leido or _ahora()
    marca = hashlib.sha256(cuerpo.encode("utf-8")).hexdigest()[:16]
    with _db() as con:
        fila = con.execute("SELECT hash, versiones, comuna, entidad, titulo FROM paginas WHERE url = ?", (url,)).fetchone()
        if fila is None:
            con.execute("INSERT INTO paginas (url, fuente, comuna, entidad, titulo, hash, primera, ultima, cambio) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (url, fuente, comuna, entidad, titulo, marca, leido, leido, leido))
            estado, versiones = "nueva", 1
        elif fila["hash"] == marca:
            con.execute("UPDATE paginas SET ultima = max(ultima, ?), lecturas = lecturas + 1, "
                        "comuna = CASE WHEN comuna = '' THEN ? ELSE comuna END, "
                        "entidad = CASE WHEN entidad = '' THEN ? ELSE entidad END WHERE url = ?",
                        (leido, comuna, entidad, url))
            return {"estado": "igual", "url": url, "hash": marca, "versiones": fila["versiones"]}
        else:
            ya = con.execute("SELECT 1 FROM versiones WHERE url = ? AND hash = ?", (url, marca)).fetchone()
            versiones = fila["versiones"] + (0 if ya else 1)
            con.execute("UPDATE paginas SET hash = ?, ultima = max(ultima, ?), cambio = ?, lecturas = lecturas + 1, "
                        "versiones = ?, titulo = CASE WHEN ? = '' THEN titulo ELSE ? END, "
                        "comuna = CASE WHEN comuna = '' THEN ? ELSE comuna END, "
                        "entidad = CASE WHEN entidad = '' THEN ? ELSE entidad END WHERE url = ?",
                        (marca, leido, leido, versiones, titulo, titulo, comuna, entidad, url))
            estado = "cambio"
        con.execute("INSERT OR IGNORE INTO versiones (url, hash, leido, cuerpo) VALUES (?, ?, ?, ?)",
                    (url, marca, leido, _comprimir(cuerpo)))
        con.execute("DELETE FROM texto WHERE url = ?", (url,))
        con.execute("INSERT INTO texto (url, titulo, cuerpo) VALUES (?, ?, ?)",
                    (url, titulo or (fila["titulo"] if fila else ""), cuerpo))
    return {"estado": estado, "url": url, "hash": marca, "versiones": versiones}


def capturar(datos: Any, url: str = "") -> None:
    """Lo que devuelve Firecrawl (una página, o los resultados de una búsqueda con contenido). Nunca lanza."""
    if not activo():
        return
    try:
        for d in (datos if isinstance(datos, list) else [datos]):
            if not isinstance(d, dict) or not d.get("markdown"):
                continue
            meta = d.get("metadata") if isinstance(d.get("metadata"), dict) else {}
            destino = url or meta.get("sourceURL") or meta.get("url") or d.get("url") or ""
            guardar(str(destino), str(d["markdown"]), titulo=str(meta.get("title") or d.get("title") or ""))
    except Exception:
        log.exception("no se pudo guardar en el almacén")


# ---------- consultar ----------

def _consulta_fts(q: str) -> str:
    """Las palabras de la persona como consulta FTS5: cada una entre comillas (sin operadores) y todas obligatorias.
    Las palabras llevan solo letras, números y guion bajo, así que ninguna contiene un espacio ni una comilla."""
    palabras = re.findall(r"[\w]+", q or "", flags=re.UNICODE)[:12]
    # Desde 4 letras, como prefijo: «ruido» también encuentra «ruidos» y «ruidosa» (FTS5 no conoce el plural).
    return " ".join('"' + p.replace('"', "") + '"' + ("*" if len(p) >= 4 else "") for p in palabras if len(p) > 1)


def _filtros(fuente: str, comuna: str, entidad: str, tabla: str = "p") -> tuple[str, list[str]]:
    donde, args = [], []
    if fuente:
        donde.append(f"({tabla}.fuente = ? OR {tabla}.fuente LIKE ?)")
        args += [fuente, fuente + ":%"]
    if comuna:
        donde.append(f"{tabla}.comuna = ?")
        args.append(_slug(comuna))
    if entidad:
        donde.append(f"{tabla}.entidad = ?")
        args.append(entidad)
    return (" AND " + " AND ".join(donde) if donde else ""), args


def _fila(f: sqlite3.Row) -> dict[str, Any]:
    return {k: f[k] for k in f.keys()}  # noqa: SIM118  (sqlite3.Row no es un dict)


def buscar(q: str, *, fuente: str = "", comuna: str = "", entidad: str = "", limite: int = 10,
           desde: int = 0) -> dict[str, Any]:
    """Páginas guardadas que contienen todas las palabras, las más pertinentes primero, con un extracto literal (si ninguna las
    tiene todas, las que tengan alguna: `palabras` dice `todas` o `alguna`). Sin
    palabras pero con algún filtro, lista lo guardado de esa fuente, comuna o entidad."""
    consulta = _consulta_fts(q)
    limite, desde = max(1, min(int(limite), 50)), max(0, int(desde))
    if not ruta().is_file() or not (consulta or fuente or comuna or entidad):
        return {"consulta": q, "total": 0, "desde": desde, "resultados": []}
    extra, args = _filtros(fuente, comuna, entidad)
    if not consulta:  # sin palabras: lo guardado de esa fuente, comuna o entidad, lo más reciente primero
        with _db() as con:
            total = con.execute(f"SELECT count(*) FROM paginas p WHERE 1 = 1{extra}", args).fetchone()[0]
            filas = con.execute(
                "SELECT p.url, p.fuente, p.comuna, p.entidad, p.titulo, p.ultima AS leido, p.cambio, p.versiones, "
                f"'' AS extracto FROM paginas p WHERE 1 = 1{extra} ORDER BY p.ultima DESC, p.url LIMIT ? OFFSET ?",
                [*args, limite, desde]).fetchall()
        return {"consulta": q, "total": total, "desde": desde, "resultados": [_fila(f) for f in filas]}
    with _db() as con:
        cuenta = f"SELECT count(*) FROM texto JOIN paginas p ON p.url = texto.url WHERE texto MATCH ?{extra}"
        total = con.execute(cuenta, [consulta, *args]).fetchone()[0]
        modo = "todas"
        if not total and " " in consulta:  # ninguna página tiene todas las palabras: las que tengan alguna
            consulta, modo = consulta.replace(" ", " OR "), "alguna"
            total = con.execute(cuenta, [consulta, *args]).fetchone()[0]
        filas = con.execute(
            "SELECT p.url, p.fuente, p.comuna, p.entidad, p.titulo, p.ultima AS leido, p.cambio, p.versiones, "
            "snippet(texto, 2, '«', '»', ' … ', 40) AS extracto "
            f"FROM texto JOIN paginas p ON p.url = texto.url WHERE texto MATCH ?{extra} "
            "ORDER BY bm25(texto, 0.0, 4.0, 1.0) LIMIT ? OFFSET ?", [consulta, *args, limite, desde]).fetchall()
    return {"consulta": q, "total": total, "desde": desde, "palabras": modo,
            "resultados": [_fila(f) for f in filas]}


def cambios(desde: str = "", *, fuente: str = "", comuna: str = "", entidad: str = "",
            limite: int = 50) -> dict[str, Any]:
    """Páginas cuyo texto cambió entre dos lecturas (desde una fecha ISO, si se indica), lo más reciente primero."""
    if not ruta().is_file():
        return {"desde": desde, "total": 0, "cambios": []}
    extra, args = _filtros(fuente, comuna, entidad)
    with _db() as con:
        filas = con.execute(
            "SELECT p.url, p.fuente, p.comuna, p.entidad, p.titulo, p.primera, p.cambio, p.versiones FROM paginas p "
            f"WHERE p.versiones > 1 AND p.cambio >= ?{extra} ORDER BY p.cambio DESC LIMIT ?",
            [desde or "", *args, max(1, min(int(limite), 200))]).fetchall()
    return {"desde": desde, "total": len(filas), "cambios": [_fila(f) for f in filas]}


def pagina(url: str, *, con_texto: bool = True, max_caracteres: int = 20_000) -> dict[str, Any] | None:
    """Una página guardada: sus datos, la lista de versiones y el texto vigente (literal, para citar)."""
    if not ruta().is_file():
        return None
    with _db() as con:
        p = con.execute("SELECT * FROM paginas WHERE url = ?", (url,)).fetchone()
        if p is None:
            return None
        vs = con.execute("SELECT hash, leido FROM versiones WHERE url = ? ORDER BY leido, id", (url,)).fetchall()
        salida = {**_fila(p), "historial": [_fila(v) for v in vs]}
        if con_texto:
            cuerpo = con.execute("SELECT cuerpo FROM versiones WHERE url = ? AND hash = ?", (url, p["hash"])).fetchone()
            texto = _texto(cuerpo["cuerpo"]) if cuerpo else ""
            salida["texto"] = texto[:max_caracteres]
            salida["texto_cortado"] = len(texto) > max_caracteres
    return salida


def de_entidad(entidad: str) -> list[dict[str, Any]]:
    """Las páginas guardadas de un proyecto, una unidad o un sancionatorio."""
    if not ruta().is_file():
        return []
    with _db() as con:
        return [_fila(f) for f in con.execute(
            "SELECT url, fuente, comuna, titulo, primera, ultima, cambio, versiones FROM paginas WHERE entidad = ? "
            "ORDER BY ultima DESC", (entidad,))]


def diferencia(url: str, de: str = "", a: str = "") -> dict[str, Any] | None:
    """Qué cambió entre dos versiones (por defecto, las dos últimas): líneas quitadas (-) y agregadas (+)."""
    if not ruta().is_file():
        return None
    with _db() as con:
        vs = con.execute("SELECT hash, leido, cuerpo FROM versiones WHERE url = ? ORDER BY leido, id", (url,)).fetchall()
    if not vs:
        return None
    por_hash = {v["hash"]: v for v in vs}
    nueva = por_hash.get(a) or vs[-1]
    vieja = por_hash.get(de) or (vs[-2] if len(vs) > 1 else None)
    if vieja is None:
        return {"url": url, "versiones": 1, "cambios": [], "nota": "Solo hay una versión guardada."}
    lineas = [ln for ln in difflib.unified_diff(_texto(vieja["cuerpo"]).splitlines(),
                                                _texto(nueva["cuerpo"]).splitlines(),
                                                lineterm="", n=0) if not ln.startswith(("---", "+++", "@@"))]
    return {"url": url, "versiones": len(vs),
            "de": {"hash": vieja["hash"], "leido": vieja["leido"]}, "a": {"hash": nueva["hash"], "leido": nueva["leido"]},
            "quitadas": sum(1 for ln in lineas if ln.startswith("-")),
            "agregadas": sum(1 for ln in lineas if ln.startswith("+")),
            "cambios": lineas[:MAX_DIFERENCIA], "cortado": len(lineas) > MAX_DIFERENCIA}


def estado() -> dict[str, Any]:
    """Cuánto hay guardado: páginas, versiones y lecturas por fuente."""
    r = ruta()
    if not r.is_file():
        return {"existe": False, "ruta": str(r), "paginas": 0, "versiones": 0, "fuentes": []}
    with _db() as con:
        fuentes = con.execute("SELECT fuente, count(*) AS paginas, sum(versiones) AS versiones, sum(lecturas) AS lecturas, "
                              "sum(versiones > 1) AS con_cambios, min(primera) AS desde, max(ultima) AS hasta "
                              "FROM paginas GROUP BY fuente ORDER BY paginas DESC").fetchall()
    filas = [_fila(f) for f in fuentes]
    return {"existe": True, "ruta": str(r), "megas": round(r.stat().st_size / 1e6, 1),
            "paginas": sum(f["paginas"] for f in filas), "versiones": sum(f["versiones"] for f in filas),
            "con_cambios": sum(f["con_cambios"] for f in filas), "fuentes": filas}
