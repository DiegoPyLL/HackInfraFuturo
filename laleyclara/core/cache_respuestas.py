"""Caché de respuestas por versión de la ley: preguntas frecuentes para el modelo (issue #13).

Si alguien pregunta lo mismo sobre la MISMA versión de un documento, se entrega la respuesta guardada sin llamar al
modelo. La clave incluye la versión del texto, así que cuando la ley cambia la clave cambia sola: la pregunta se
vuelve a consultar y la respuesta nueva queda guardada. No hay que borrar nada a mano.

Clave = módulo + documento + versión + versión de los prompts + argumentos (perfil…) + pregunta normalizada.
- Versión del documento: la fecha de la versión vigente cuando la fuente la informa (Croma: `current_version_date`)
  más un hash del texto normalizado. El hash cubre los PDF locales y cualquier cambio que la fecha no refleje.
- Pregunta normalizada: minúsculas, sin tildes, sin signos ni espacios repetidos ("¿Qué es un dato personal?" y
  "que es un dato personal" son la misma).

Las citas no se vuelven a verificar al servir: la clave amarra el texto exacto contra el que se verificaron.

Se guarda en SQLite (CACHE_RESPUESTAS_ARCHIVO, por defecto data/cache/respuestas.db). CACHE_RESPUESTAS=0 lo apaga.
"""
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from pathlib import Path

from core import prompts
from core.citas import normalizar

_POR_DEFECTO = Path(__file__).resolve().parents[1] / "data" / "cache" / "respuestas.db"
_lock = threading.Lock()
_contadores = {"aciertos": 0, "fallos": 0, "guardadas": 0}


def activo():
    return os.getenv("CACHE_RESPUESTAS", "1") != "0"


def _archivo():
    return Path(os.getenv("CACHE_RESPUESTAS_ARCHIVO") or _POR_DEFECTO)


def _conexion():
    ruta = _archivo()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ruta, timeout=5)
    con.execute("""CREATE TABLE IF NOT EXISTS respuestas (
        clave TEXT PRIMARY KEY, modulo TEXT, documento TEXT, version TEXT, pregunta TEXT,
        respuesta TEXT, creada REAL, aciertos INTEGER DEFAULT 0, ultimo_acierto REAL)""")
    return con


def normalizar_pregunta(texto):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", normalizar(texto))).strip()


def version(doc):
    """Identifica la versión exacta del texto: fecha de la fuente (si la hay) + hash del texto normalizado."""
    huella = hashlib.sha256(doc.get("texto_norm", "").encode("utf-8")).hexdigest()[:16]
    fecha = doc.get("version_fecha") or ""
    return f"{fecha}:{huella}" if fecha else huella


def clave(modulo, pregunta, doc, extras=()):
    partes = [modulo, doc.get("archivo", ""), version(doc), prompts.VERSION,
              *[str(e) for e in extras], normalizar_pregunta(pregunta)]
    return hashlib.sha256("\x1f".join(partes).encode("utf-8")).hexdigest()


def leer(k):
    """La respuesta guardada para la clave, o None. Cuenta el acierto."""
    if not activo():
        return None
    with _lock, _conexion() as con:
        fila = con.execute("SELECT respuesta FROM respuestas WHERE clave = ?", (k,)).fetchone()
        if fila:
            con.execute("UPDATE respuestas SET aciertos = aciertos + 1, ultimo_acierto = ? WHERE clave = ?",
                        (time.time(), k))
    _contadores["aciertos" if fila else "fallos"] += 1
    return json.loads(fila[0]) if fila else None


def guardar(k, modulo, pregunta, doc, respuesta):
    if not activo():
        return
    with _lock, _conexion() as con:
        con.execute("INSERT OR REPLACE INTO respuestas (clave, modulo, documento, version, pregunta, respuesta, creada) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (k, modulo, doc.get("archivo", ""), version(doc), str(pregunta),
                     json.dumps(respuesta, ensure_ascii=False, default=str), time.time()))
    _contadores["guardadas"] += 1


def purgar_versiones_viejas(doc):
    """Borra las respuestas de versiones anteriores de este documento. Devuelve cuántas borró."""
    with _lock, _conexion() as con:
        return con.execute("DELETE FROM respuestas WHERE documento = ? AND version != ?",
                           (doc.get("archivo", ""), version(doc))).rowcount


def purgar_documento(archivo):
    """Borra todas las respuestas guardadas de un documento (la ley cambió). Devuelve cuántas borró."""
    with _lock, _conexion() as con:
        return con.execute("DELETE FROM respuestas WHERE documento = ?", (archivo,)).rowcount


def estadisticas():
    """Para el panel y la demo: aciertos y fallos de este proceso, y lo guardado en disco."""
    with _lock, _conexion() as con:
        total, aciertos = con.execute("SELECT COUNT(*), COALESCE(SUM(aciertos), 0) FROM respuestas").fetchone()
        top = con.execute("SELECT documento, pregunta, aciertos FROM respuestas ORDER BY aciertos DESC LIMIT 10").fetchall()
    consultas = _contadores["aciertos"] + _contadores["fallos"]
    return {**_contadores, "tasa_aciertos": _contadores["aciertos"] / consultas if consultas else 0.0,
            "guardadas_en_disco": total, "aciertos_historicos": aciertos,
            "mas_preguntadas": [{"documento": d, "pregunta": p, "aciertos": a} for d, p, a in top]}
