"""Métricas por fuente: cuánto demora y cuánto cuesta cada llamada (issue #12).

Cada llamada a una fuente (Croma, Firecrawl, BCN, el modelo) o al caché de respuestas deja una línea JSON con
`fuente, operacion, ms, ok` y, si aplica, `creditos` y `acierto`. Nunca guarda el texto de la persona ni la respuesta.

Con estos datos se comparan las fuentes y se ajusta qué fuente usar según el contexto: `scripts/metricas.py`
resume p50/p95, tasa de error, créditos y tasa de aciertos del caché.

Archivo: METRICAS_ARCHIVO (por defecto data/metricas/llamadas.jsonl). METRICAS=0 lo apaga.
"""
import json
import os
import threading
import time
from contextlib import contextmanager
from pathlib import Path

_POR_DEFECTO = Path(__file__).resolve().parents[1] / "data" / "metricas" / "llamadas.jsonl"
_lock = threading.Lock()


def activo():
    return os.getenv("METRICAS", "1") != "0"


def archivo():
    return Path(os.getenv("METRICAS_ARCHIVO") or _POR_DEFECTO)


def registrar(fuente, operacion, ms, ok=True, **extra):
    if not activo():
        return
    linea = {"ts": round(time.time(), 3), "fuente": fuente, "operacion": operacion, "ms": round(ms, 1), "ok": ok,
             **{k: v for k, v in extra.items() if v is not None}}
    ruta = archivo()
    try:
        with _lock:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            with ruta.open("a", encoding="utf-8") as f:
                f.write(json.dumps(linea, ensure_ascii=False) + "\n")
    except OSError:
        pass  # medir nunca debe botar la app


@contextmanager
def medir(fuente, operacion, **extra):
    """`with medir("croma", "norma", creditos=1): ...` registra la duración y si terminó sin excepción."""
    inicio = time.perf_counter()
    try:
        yield
    except BaseException:
        registrar(fuente, operacion, (time.perf_counter() - inicio) * 1000, ok=False, **extra)
        raise
    registrar(fuente, operacion, (time.perf_counter() - inicio) * 1000, ok=True, **extra)


def leer(ruta=None):
    ruta = Path(ruta) if ruta else archivo()
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf-8") as f:
        return [json.loads(linea) for linea in f if linea.strip()]


def _percentil(valores, p):
    if not valores:
        return None
    valores = sorted(valores)
    i = min(len(valores) - 1, max(0, round(p / 100 * (len(valores) - 1))))
    return valores[i]


def resumen(registros):
    """Por (fuente, operación): llamadas, % de error, p50 y p95 en ms, créditos y aciertos de caché."""
    grupos = {}
    for r in registros:
        grupos.setdefault((r["fuente"], r["operacion"]), []).append(r)
    filas = []
    for (fuente, operacion), rs in sorted(grupos.items()):
        ms = [r["ms"] for r in rs if r.get("ok")]
        filas.append({"fuente": fuente, "operacion": operacion, "llamadas": len(rs),
                      "error_pct": round(100 * sum(not r.get("ok") for r in rs) / len(rs), 1),
                      "p50_ms": _percentil(ms, 50), "p95_ms": _percentil(ms, 95),
                      "creditos": sum(r.get("creditos", 0) for r in rs if r.get("ok")),
                      "aciertos": sum(1 for r in rs if r.get("acierto"))})
    return filas
