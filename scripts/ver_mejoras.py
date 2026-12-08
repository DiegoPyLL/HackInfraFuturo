"""Las sugerencias que dejó la gente con `/mejoras` en el chat (hif/zona/mejoras.py), la más nueva primero.

    uv run python scripts/ver_mejoras.py          # las últimas 50
    uv run python scripts/ver_mejoras.py --todas
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.zona import mejoras  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--todas", action="store_true")
    a = p.parse_args()
    filas = mejoras.listar(100_000 if a.todas else 50)
    print(f"{len(filas)} sugerencias en {mejoras.ruta()}\n")
    for f in filas:
        donde = " · ".join(x for x in (f.get("lugar"), f"«{f['pregunta']}»" if f.get("pregunta") else "") if x)
        print(f"[{f.get('fecha', '')[:16].replace('T', ' ')}] {f.get('texto', '')}")
        if donde:
            print(f"    mirando: {donde}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
