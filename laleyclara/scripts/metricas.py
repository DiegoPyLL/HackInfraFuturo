"""Resumen de las métricas por fuente y del caché de respuestas (issues #12 y #13).

    python scripts/metricas.py                 # lee data/metricas/llamadas.jsonl
    python scripts/metricas.py otro.jsonl      # o el archivo que se indique

Muestra, por fuente y operación: llamadas, % de error, p50 y p95 en ms y créditos gastados. Al final, la tasa de
aciertos del caché (respuestas entregadas sin llamar al modelo) y las preguntas más repetidas.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import cache_respuestas, metricas  # noqa: E402


def _fmt(v):
    return "—" if v is None else f"{v:,.0f}".replace(",", ".")


def main(argv):
    registros = metricas.leer(argv[1] if len(argv) > 1 else None)
    if not registros:
        print(f"Sin métricas todavía en {metricas.archivo()}. Usa la app y vuelve a correr este script.")
    else:
        filas = metricas.resumen(registros)
        print(f"{'fuente':<10} {'operación':<20} {'llamadas':>8} {'error %':>8} {'p50 ms':>8} {'p95 ms':>8} {'créditos':>9}")
        for f in filas:
            print(f"{f['fuente']:<10} {f['operacion']:<20} {f['llamadas']:>8} {f['error_pct']:>8} "
                  f"{_fmt(f['p50_ms']):>8} {_fmt(f['p95_ms']):>8} {f['creditos']:>9}")
        aciertos = sum(f["aciertos"] for f in filas if f["fuente"] == "cache")
        al_modelo = sum(f["llamadas"] for f in filas if f["fuente"] == "modelo")
        if aciertos + al_modelo:
            print(f"\nCaché: {aciertos} de {aciertos + al_modelo} consultas sin llamar al modelo "
                  f"({100 * aciertos / (aciertos + al_modelo):.0f} %).")
    est = cache_respuestas.estadisticas()
    print(f"\nRespuestas guardadas: {est['guardadas_en_disco']} · aciertos históricos: {est['aciertos_historicos']}")
    for m in est["mas_preguntadas"][:5]:
        if m["aciertos"]:
            print(f"  {m['aciertos']:>4} × {m['pregunta'][:70]}  ({m['documento']})")


if __name__ == "__main__":
    main(sys.argv)
