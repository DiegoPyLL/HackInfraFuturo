"""El almacén: cada página que leemos de la web queda guardada, con sus versiones, y se puede buscar.

Antes, lo que traía Firecrawl en una investigación se usaba y se perdía. Ahora toda lectura pasa por aquí
(`hif/services/firecrawl.py` llama a `capturar`), y queda:

- **la página** (`paginas`): url, fuente, comuna, entidad (`snifa:2491`, `seia:308`), cuándo se leyó por primera y
  por última vez, y cuándo cambió;
- **sus versiones** (`versiones`): el texto de cada versión distinta, por hash y comprimido. Leer dos veces lo mismo
  no duplica;
- **un índice de texto** (`texto`, FTS5): búsqueda por palabras sin tildes ni mayúsculas, sobre la versión vigente;
- **la bitácora de cambios** (`novedades`): una fila por cambio visto, sea porque volvimos a leer la página o porque
  lo detectó un monitor de Firecrawl (hif/monitores.py), que además dice si importa y qué líneas cambiaron.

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
import json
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
    origen TEXT NOT NULL DEFAULT '',
    UNIQUE (url, hash)
);
CREATE VIRTUAL TABLE IF NOT EXISTS texto USING fts5 (url UNINDEXED, titulo, cuerpo,
                                                      tokenize = 'unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS novedades (
    id        INTEGER PRIMARY KEY,
    clave     TEXT NOT NULL UNIQUE,
    url       TEXT NOT NULL,
    visto     TEXT NOT NULL,
    origen    TEXT NOT NULL DEFAULT '',
    monitor   TEXT NOT NULL DEFAULT '',
    estado    TEXT NOT NULL,
    fuente    TEXT NOT NULL DEFAULT '',
    comuna    TEXT NOT NULL DEFAULT '',
    entidad   TEXT NOT NULL DEFAULT '',
    menciona  TEXT NOT NULL DEFAULT '',
    titulo    TEXT NOT NULL DEFAULT '',
    de        TEXT NOT NULL DEFAULT '',
    a         TEXT NOT NULL DEFAULT '',
    importa   INTEGER,
    confianza TEXT NOT NULL DEFAULT '',
    razon     TEXT NOT NULL DEFAULT '',
    fondo     TEXT NOT NULL DEFAULT '',
    lineas    TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS novedades_visto ON novedades (visto);
CREATE INDEX IF NOT EXISTS novedades_url ON novedades (url);
CREATE TABLE IF NOT EXISTS revisiones (
    id        TEXT PRIMARY KEY,
    monitor   TEXT NOT NULL,
    nombre    TEXT NOT NULL DEFAULT '',
    terminada TEXT NOT NULL DEFAULT '',
    traida    TEXT NOT NULL,
    paginas   INTEGER NOT NULL DEFAULT 0,
    novedades INTEGER NOT NULL DEFAULT 0,
    con_texto INTEGER NOT NULL DEFAULT 0
);
"""
# `novedades` es la bitácora de «qué cambió»: una fila por cambio visto, sea porque nosotros volvimos a leer la página
# (origen '') o porque lo detectó un monitor de Firecrawl (origen 'monitor', con su juicio: `importa`, `razon`).
# `revisiones` anota qué revisiones de los monitores ya se trajeron (hif/monitores.py), para no repetirlas.
# `versiones.origen` dice qué lector produjo el texto: dos lectores (la app y un monitor, con opciones distintas)
# entregan textos distintos de la misma página, y esa diferencia no es un cambio de la fuente.
MAX_TEXTO = 400_000       # una página más larga se corta: es casi siempre un PDF entero o un listado
MAX_DIFERENCIA = 200      # líneas de diferencia que se devuelven
MAX_LINEAS = 40           # líneas que se guardan de un cambio detectado por un monitor
MAX_LINEA = 700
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
    viejo = con.execute("SELECT 1 FROM sqlite_master WHERE name = 'versiones'").fetchone() is not None and \
        "origen" not in {c[1] for c in con.execute("PRAGMA table_info(versiones)")}
    con.executescript(ESQUEMA)
    if viejo:  # un almacén de antes de los monitores: le faltan el lector de cada versión y la bitácora
        with contextlib.suppress(sqlite3.OperationalError):  # otro proceso lo migró recién
            con.execute("ALTER TABLE versiones ADD COLUMN origen TEXT NOT NULL DEFAULT ''")
        con.execute("INSERT OR IGNORE INTO novedades (clave, url, visto, estado, fuente, comuna, entidad, titulo, a) "
                    "SELECT 'lectura|' || url || '|' || hash || '|' || cambio, url, cambio, 'cambio', fuente, comuna, "
                    "entidad, titulo, hash FROM paginas WHERE versiones > 1")
        con.commit()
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
            leido: str = "", origen: str = "", anotar_cambio: bool = True) -> dict[str, Any]:
    """Guarda una lectura. Devuelve `estado`:

    - `nueva`: no teníamos la página;
    - `igual`: mismo texto que la última vez;
    - `cambio`: este lector (`origen`: '' la app, 'monitor' un monitor de Firecrawl) ve un texto distinto del que vio
      la vez anterior. Queda anotado en la bitácora (`cambios`), salvo `anotar_cambio=False` (quien llama lo anota
      con más detalle);
    - `base`: es la primera lectura de este lector y el texto difiere del que guardó otro. Se guarda como versión,
      pero no es un cambio de la fuente: dos lectores entregan la misma página con formato distinto.
    """
    url = (url or "").strip()
    cuerpo = _normal(markdown)
    if not url.startswith(("http://", "https://")) or not cuerpo:
        return {"estado": "ignorada", "url": url}
    ctx = _contexto.get()
    fuente = fuente or ctx.get("fuente") or fuente_de(url)
    comuna = _slug(comuna or ctx.get("comuna", ""))
    entidad = entidad or ctx.get("entidad") or entidad_de(url)
    origen = origen or ctx.get("origen", "")
    titulo = " ".join(ocultar_datos(titulo or "").split())[:300]
    leido = leido or _ahora()
    marca = hashlib.sha256(cuerpo.encode("utf-8")).hexdigest()[:16]
    antes = ""
    with _db() as con:
        fila = con.execute("SELECT hash, versiones, fuente, comuna, entidad, titulo FROM paginas WHERE url = ?",
                           (url,)).fetchone()
        if fila is None:
            con.execute("INSERT INTO paginas (url, fuente, comuna, entidad, titulo, hash, primera, ultima, cambio) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (url, fuente, comuna, entidad, titulo, marca, leido, leido, leido))
            estado, versiones = "nueva", 1
        else:
            previa = con.execute("SELECT hash FROM versiones WHERE url = ? AND origen = ? ORDER BY leido DESC, id DESC "
                                 "LIMIT 1", (url, origen)).fetchone()
            if fila["hash"] == marca or (previa is not None and previa["hash"] == marca):
                # Lo mismo que la última vez (o lo mismo que este lector vio la última vez, aunque el texto vigente
                # sea de otro lector).
                con.execute("UPDATE paginas SET ultima = max(ultima, ?), lecturas = lecturas + 1, "
                            "comuna = CASE WHEN comuna = '' THEN ? ELSE comuna END, "
                            "entidad = CASE WHEN entidad = '' THEN ? ELSE entidad END WHERE url = ?",
                            (leido, comuna, entidad, url))
                return {"estado": "igual", "url": url, "hash": marca, "versiones": fila["versiones"]}
            ya = con.execute("SELECT 1 FROM versiones WHERE url = ? AND hash = ?", (url, marca)).fetchone()
            versiones = fila["versiones"] + (0 if ya else 1)
            # El cambio se mide contra lo que vio este mismo lector la vez anterior, no contra el texto de otro.
            estado, antes = ("base", fila["hash"]) if previa is None else ("cambio", previa["hash"])
            con.execute("UPDATE paginas SET hash = ?, ultima = max(ultima, ?), lecturas = lecturas + 1, "
                        "cambio = CASE WHEN ? THEN ? ELSE cambio END, "
                        "versiones = ?, titulo = CASE WHEN ? = '' THEN titulo ELSE ? END, "
                        "comuna = CASE WHEN comuna = '' THEN ? ELSE comuna END, "
                        "entidad = CASE WHEN entidad = '' THEN ? ELSE entidad END WHERE url = ?",
                        (marca, leido, estado == "cambio", leido, versiones, titulo, titulo, comuna, entidad, url))
            if estado == "cambio" and anotar_cambio:
                _anotar(con, clave=f"lectura|{url}|{marca}|{leido}", url=url, visto=leido, estado="cambio",
                        origen=origen, fuente=fila["fuente"], comuna=fila["comuna"] or comuna,
                        entidad=fila["entidad"] or entidad, titulo=titulo or fila["titulo"], de=antes, a=marca)
        con.execute("INSERT OR IGNORE INTO versiones (url, hash, leido, cuerpo, origen) VALUES (?, ?, ?, ?, ?)",
                    (url, marca, leido, _comprimir(cuerpo), origen))
        con.execute("DELETE FROM texto WHERE url = ?", (url,))
        con.execute("INSERT INTO texto (url, titulo, cuerpo) VALUES (?, ?, ?)",
                    (url, titulo or (fila["titulo"] if fila else ""), cuerpo))
    return {"estado": estado, "url": url, "hash": marca, "versiones": versiones, "antes": antes}


def _anotar(con: sqlite3.Connection, **f: Any) -> bool:
    campos = list(f)
    antes = con.total_changes
    con.execute(f"INSERT OR IGNORE INTO novedades ({', '.join(campos)}) VALUES ({', '.join('?' * len(campos))})",
                [f[c] for c in campos])
    return con.total_changes > antes


_ENLACE = re.compile(r"https?://[^\s)\]>\"']+")
_IMAGEN = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_VINCULO = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def _linea(texto: str) -> str:
    """Una línea de un cambio, legible: sin imágenes, con los enlaces reducidos a su texto y sin datos de contacto."""
    limpia = _VINCULO.sub(r"\1", _IMAGEN.sub("", texto))
    return " ".join(ocultar_datos(limpia).split())[:MAX_LINEA]


def anotar(url: str, *, clave: str, visto: str = "", estado: str = "cambio", origen: str = "monitor", monitor: str = "",
           comuna: str = "", titulo: str = "", de: str = "", a: str = "", importa: bool | None = None,
           confianza: str = "", razon: str = "", fondo: list[dict[str, Any]] | None = None,
           lineas: list[str] | None = None) -> bool:
    """Anota en la bitácora un cambio que detectó otro (un monitor de Firecrawl), con su juicio y las líneas que
    cambiaron. `clave` lo identifica: anotar dos veces lo mismo no duplica. Devuelve si era nuevo.

    `estado`: `cambio`, `nueva` (una página que apareció) o `quitada`. `importa`: lo que juzgó el monitor contra su
    objetivo (None si nadie lo juzgó). De las líneas se sacan las entidades que nombran (`seia:<id>`…), para poder
    preguntar «qué cambió de este proyecto» aunque el cambio se haya visto en un listado.
    """
    crudas = [ln for ln in (lineas or []) if ln.strip()]
    nombradas = sorted({e for ln in crudas for u in _ENLACE.findall(ln) if (e := entidad_de(u))})
    limpias = [_linea(ln) for ln in crudas[:MAX_LINEAS]]
    hechos = [{"tipo": str(h.get("type") or h.get("tipo") or ""), "antes": _linea(str(h.get("before") or h.get("antes") or "")),
               "despues": _linea(str(h.get("after") or h.get("despues") or "")),
               "razon": _linea(str(h.get("reason") or h.get("razon") or ""))}
              for h in (fondo or [])[:20] if isinstance(h, dict)]
    with _db() as con:
        p = con.execute("SELECT fuente, comuna, entidad, titulo FROM paginas WHERE url = ?", (url,)).fetchone()
        return _anotar(
            con, clave=clave, url=url, visto=visto or _ahora(), estado=estado, origen=origen, monitor=monitor[:200],
            fuente=p["fuente"] if p else fuente_de(url), comuna=(p["comuna"] if p else "") or _slug(comuna),
            entidad=(p["entidad"] if p else "") or entidad_de(url),
            menciona=(" " + " ".join(nombradas) + " ") if nombradas else "",
            titulo=(p["titulo"] if p else "") or " ".join(ocultar_datos(titulo or "").split())[:300], de=de, a=a,
            importa=None if importa is None else int(bool(importa)), confianza=confianza[:20], razon=_linea(razon),
            fondo=json.dumps(hechos, ensure_ascii=False) if hechos else "",
            lineas=json.dumps(limpias, ensure_ascii=False) if limpias else "")


def visto(url: str, leido: str = "") -> bool:
    """Alguien volvió a mirar la página y estaba igual: solo se anota la fecha. Devuelve si la teníamos."""
    if not ruta().is_file():
        return False
    with _db() as con:
        antes = con.total_changes
        con.execute("UPDATE paginas SET ultima = max(ultima, ?), lecturas = lecturas + 1 WHERE url = ?",
                    (leido or _ahora(), url))
        return con.total_changes > antes


def tiene(url: str, origen: str | None = None) -> bool:
    """Si hay alguna versión guardada de la página (de ese lector, si se indica)."""
    if not ruta().is_file():
        return False
    with _db() as con:
        if origen is None:
            return con.execute("SELECT 1 FROM versiones WHERE url = ? LIMIT 1", (url,)).fetchone() is not None
        return con.execute("SELECT 1 FROM versiones WHERE url = ? AND origen = ? LIMIT 1",
                           (url, origen)).fetchone() is not None


def revisada(revision: str) -> bool:
    """Si esa revisión de un monitor ya se trajo."""
    if not ruta().is_file():
        return False
    with _db() as con:
        return con.execute("SELECT 1 FROM revisiones WHERE id = ?", (revision,)).fetchone() is not None


def registrar_revision(revision: str, *, monitor: str, nombre: str = "", terminada: str = "", paginas: int = 0,
                       novedades: int = 0, con_texto: int = 0) -> None:
    with _db() as con:
        con.execute("INSERT OR REPLACE INTO revisiones (id, monitor, nombre, terminada, traida, paginas, novedades, "
                    "con_texto) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (revision, monitor, nombre[:200], terminada, _ahora(), paginas, novedades, con_texto))


@contextlib.contextmanager
def sin_capturar():
    """Dentro, lo que lea Firecrawl no se guarda solo: quien llama lo guarda a su manera (hif/monitores.py)."""
    marca = _contexto.set({**_contexto.get(), "capturar": "no"})
    try:
        yield
    finally:
        _contexto.reset(marca)


def capturar(datos: Any, url: str = "") -> None:
    """Lo que devuelve Firecrawl (una página, o los resultados de una búsqueda con contenido). Nunca lanza."""
    if not activo() or _contexto.get().get("capturar") == "no":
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


def cambios(desde: str = "", *, fuente: str = "", comuna: str = "", entidad: str = "", limite: int = 50,
            importantes: bool = False) -> dict[str, Any]:
    """La bitácora de cambios (desde una fecha ISO, si se indica), lo más reciente primero: una fila por cambio visto.

    Un cambio lo ve una lectura nuestra (`detectado_por: "lectura"`) o un monitor de Firecrawl (`"monitor"`), que
    además lo juzga contra su objetivo: `importa` (true, false, o null si nadie lo juzgó), `razon`, los cambios de
    fondo y las líneas quitadas (-) y agregadas (+). `importantes=True` deja fuera lo que un monitor descartó como
    ruido (`descartados` dice cuántos). `entidad` también encuentra los cambios que nombran esa entidad en sus líneas.
    """
    if not ruta().is_file():
        return {"desde": desde, "total": 0, "descartados": 0, "cambios": []}
    donde, args = ["n.visto >= ?"], [desde or ""]
    if fuente:
        donde.append("(n.fuente = ? OR n.fuente LIKE ?)")
        args += [fuente, fuente + ":%"]
    if comuna:
        donde.append("n.comuna = ?")
        args.append(_slug(comuna))
    if entidad:
        donde.append("(n.entidad = ? OR n.menciona LIKE ?)")
        args += [entidad, f"% {entidad} %"]
    filtro = " AND ".join(donde)
    with _db() as con:
        ruido = con.execute(f"SELECT count(*) FROM novedades n WHERE {filtro} AND n.importa = 0", args).fetchone()[0]
        filas = con.execute(
            "SELECT n.url, n.fuente, n.comuna, n.entidad, n.titulo, coalesce(p.primera, '') AS primera, "
            "n.visto AS cambio, coalesce(p.versiones, 0) AS versiones, n.estado, n.origen, n.monitor, n.importa, "
            "n.confianza, n.razon, n.fondo, n.lineas, n.menciona, n.de, n.a "
            f"FROM novedades n LEFT JOIN paginas p ON p.url = n.url WHERE {filtro}"
            + (" AND (n.importa IS NULL OR n.importa = 1)" if importantes else "")
            + " ORDER BY n.visto DESC, n.id DESC LIMIT ?", [*args, max(1, min(int(limite), 200))]).fetchall()
    salida = []
    for f in filas:
        d = _fila(f)
        d["detectado_por"] = "monitor" if d.pop("origen") == "monitor" else "lectura"
        d["importa"] = None if d["importa"] is None else bool(d["importa"])
        d["cambios_de_fondo"] = json.loads(d.pop("fondo") or "[]")
        d["lineas"] = json.loads(d["lineas"] or "[]")
        d["menciona"] = d["menciona"].split()
        d["con_texto"] = bool(d.pop("a"))  # si guardamos el texto de esa versión (se puede ver con `diferencia`)
        d.pop("de")
        salida.append(d)
    return {"desde": desde, "total": len(salida), "descartados": ruido if importantes else 0, "cambios": salida}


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
    """Qué cambió entre dos versiones: líneas quitadas (-) y agregadas (+). Sin indicar cuáles, las del último cambio
    anotado; si no hay ninguno, las dos últimas versiones del mismo lector (dos lectores distintos no se comparan:
    entregan la misma página con otro formato)."""
    if not ruta().is_file():
        return None
    with _db() as con:
        vs = con.execute("SELECT hash, leido, cuerpo, origen FROM versiones WHERE url = ? ORDER BY leido, id",
                         (url,)).fetchall()
        ultimo = con.execute("SELECT de, a FROM novedades WHERE url = ? AND estado = 'cambio' AND de != '' AND a != '' "
                             "ORDER BY visto DESC, id DESC LIMIT 1", (url,)).fetchone()
    if not vs:
        return None
    por_hash = {v["hash"]: v for v in vs}
    if not de and not a and ultimo and ultimo["de"] in por_hash and ultimo["a"] in por_hash:
        de, a = ultimo["de"], ultimo["a"]
    nueva = por_hash.get(a) or vs[-1]
    if de:
        vieja = por_hash.get(de)
    else:
        anteriores = [v for v in vs if v["origen"] == nueva["origen"] and (v["leido"], v["hash"]) <
                      (nueva["leido"], nueva["hash"]) and v["hash"] != nueva["hash"]]
        vieja = anteriores[-1] if anteriores else None
    if vieja is None:
        return {"url": url, "versiones": len(vs), "cambios": [],
                "nota": "Solo hay una versión guardada." if len(vs) == 1 else
                        "Las versiones guardadas vienen de lectores distintos (la app y un monitor): tienen otro "
                        "formato y no muestran un cambio de la fuente."}
    lineas = [ln for ln in difflib.unified_diff(_texto(vieja["cuerpo"]).splitlines(),
                                                _texto(nueva["cuerpo"]).splitlines(),
                                                lineterm="", n=0) if not ln.startswith(("---", "+++", "@@"))]
    return {"url": url, "versiones": len(vs),
            "de": {"hash": vieja["hash"], "leido": vieja["leido"]}, "a": {"hash": nueva["hash"], "leido": nueva["leido"]},
            "quitadas": sum(1 for ln in lineas if ln.startswith("-")),
            "agregadas": sum(1 for ln in lineas if ln.startswith("+")),
            "cambios": lineas[:MAX_DIFERENCIA], "cortado": len(lineas) > MAX_DIFERENCIA}


def respaldar(carpeta: Path | None = None, conservar: int = 3) -> Path | None:
    """Copia el almacén a `<carpeta>/almacen-AAAAMMDD.sqlite` (por defecto `data/respaldos/`, fuera de git). Una copia
    por día: si la de hoy ya existe, no hace nada. Se quedan las `conservar` más nuevas; las anteriores se borran.

    Es una copia en el mismo disco: protege de un archivo dañado o borrado por error, no de perder el computador.
    Devuelve la ruta de la copia de hoy (None si todavía no hay almacén)."""
    origen = ruta()
    if not origen.is_file():
        return None
    carpeta = carpeta or origen.parent / "respaldos"
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{origen.stem}-{datetime.now().strftime('%Y%m%d')}.sqlite"
    if not destino.exists():
        parcial = destino.with_suffix(".parcial")
        desde, hacia = sqlite3.connect(origen), sqlite3.connect(parcial)
        try:
            desde.backup(hacia)  # copia consistente aunque otro proceso esté escribiendo
        finally:
            hacia.close()
            desde.close()
        parcial.replace(destino)
        for vieja in sorted(carpeta.glob(f"{origen.stem}-????????.sqlite"))[:-max(1, conservar)]:
            vieja.unlink()
    return destino


def estado() -> dict[str, Any]:
    """Cuánto hay guardado: páginas, versiones y lecturas por fuente."""
    r = ruta()
    if not r.is_file():
        return {"existe": False, "ruta": str(r), "paginas": 0, "versiones": 0, "fuentes": []}
    with _db() as con:
        fuentes = con.execute("SELECT fuente, count(*) AS paginas, sum(versiones) AS versiones, sum(lecturas) AS lecturas, "
                              "(SELECT count(DISTINCT n.url) FROM novedades n WHERE n.fuente = paginas.fuente) "
                              "AS con_cambios, min(primera) AS desde, max(ultima) AS hasta "
                              "FROM paginas GROUP BY fuente ORDER BY paginas DESC").fetchall()
        m = con.execute("SELECT count(*) AS revisiones, coalesce(max(terminada), '') AS ultima_revision, "
                        "coalesce(max(traida), '') AS traida FROM revisiones").fetchone()
        n = con.execute("SELECT count(*) AS novedades, coalesce(sum(importa = 1), 0) AS importantes, "
                        "coalesce(sum(importa = 0), 0) AS descartadas FROM novedades WHERE origen = 'monitor'").fetchone()
    filas = [_fila(f) for f in fuentes]
    return {"existe": True, "ruta": str(r), "megas": round(r.stat().st_size / 1e6, 1),
            "paginas": sum(f["paginas"] for f in filas), "versiones": sum(f["versiones"] for f in filas),
            "con_cambios": sum(f["con_cambios"] for f in filas), "fuentes": filas,
            "monitores": {**_fila(m), **_fila(n)}}
