"""Valida cada texto de la búsqueda contra la base real y el índice comparativo contra el ICVU.

    python scripts/validar_textos.py            # resumen
    python scripts/validar_textos.py --detalle  # además, cada comuna con lo que le falta

1. Por cada comuna del Censo 2024, arma las frases de la ficha que salen de archivos nacionales (Censo 2024, CEAD,
   SINIM, ICVU, norma lumínica, índice comparativo) y comprueba que cada número de cada frase salga de su fila
   (`hif.zona.validar`). Sale con código 1 si alguna falla.
2. Compara el índice comparativo con el ICVU 2025 (`hif.zona.indice.validar_icvu`).
3. Lista lo que no hay: comunas sin casos policiales, sin áreas verdes confiables o fuera del ICVU.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from hif.zona import indice, validar  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--detalle", action="store_true", help="lista, comuna por comuna, lo que no tiene dato")
    a = p.parse_args()

    informe = validar.todas()
    print(f"1. Textos: {informe['frases']} frases revisadas contra su base · {len(informe['fallas'])} con números que "
          f"no salen de la base.")
    for f in informe["fallas"][:20]:
        print(f"   ✗ {f['comuna']} · {f['clave']}: {', '.join(f['sobran'])} → {f['texto'][:160]}")

    v = indice.validar_icvu()
    if not v["disponible"]:
        print(f"2. Índice vs. ICVU: {v['motivo']}")
    else:
        print(f"2. Índice comparativo vs. ICVU 2025 ({v['comunas_comparadas']} comunas): Spearman = {v['spearman']}")
        for nivel, x in v["por_nivel"].items():
            print(f"   ICVU {nivel:10} · {x['comunas']:2} comunas · puntaje promedio {x['puntaje_promedio']}")
        if v["discrepancias"]:
            print("   Discrepancias fuertes: " + "; ".join(f"{d['comuna']} (ICVU {d['icvu'].lower()}, índice "
                                                          f"{d['puntaje']:.0f})" for d in v["discrepancias"]))

    faltan = Counter(x for xs in informe["sin_dato"].values() for x in xs)
    print(f"3. Lo que no hay ({len(informe['sin_dato'])} comunas con algún «sin dato»): "
          + "; ".join(f"{k}: {n} comunas" for k, n in faltan.most_common()))
    if a.detalle:
        for comuna, xs in sorted(informe["sin_dato"].items()):
            print(f"   {comuna}: {', '.join(xs)}")
    return 1 if informe["fallas"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
