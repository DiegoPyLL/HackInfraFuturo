"""Prepara la caché de la capa Cielo (#39): data/lentes/<lugar>/cielo/{antes,despues}.png y resultado.json.

Consulta Earth Search (STAC + COG en AWS Open Data, sin cuenta) con el polígono y las ventanas de sitio.json:

    uv sync --extra cielo
    uv run python scripts/preparar_cielo.py calbuco mejillones
    uv run python scripts/preparar_cielo.py --todos            # los que faltan o cuyo sitio.json cambió
    uv run python scripts/preparar_cielo.py --todos --forzar   # todos

Pasos y decisiones en docs/CIELO.md.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hif.lentes import cielo, cielo_stac  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("lugares", nargs="*", help="carpetas en data/lentes (estacion-central, mejillones, calbuco)")
    ap.add_argument("--todos", action="store_true", help="todos los sitios con polígono")
    ap.add_argument("--forzar", action="store_true", help="recalcular aunque ya haya caché")
    ap.add_argument("--base", type=Path, default=cielo.BASE)
    args = ap.parse_args()

    lugares = args.lugares or ([p.parent.parent.name for p in sorted(args.base.glob("*/cielo/sitio.json"))]
                               if args.todos else [])
    if not lugares:
        ap.error("indica uno o más lugares, o --todos")
    for lugar in lugares:
        carpeta = args.base / lugar / "cielo"
        sitio = json.loads((carpeta / "sitio.json").read_text(encoding="utf-8"))
        if not sitio.get("poligono"):
            print(f"{lugar}: pendiente (sin polígono)")
            continue
        cache = carpeta / "resultado.json"
        if cache.exists() and not args.forzar:
            if json.loads(cache.read_text(encoding="utf-8")).get("sitio_clave") == cielo.sitio_clave(sitio):
                print(f"{lugar}: la caché está al día (usa --forzar para recalcular)")
                continue
            print(f"{lugar}: sitio.json cambió desde el último cálculo; se recalcula")
        t0 = time.monotonic()
        r = cielo_stac.preparar(carpeta, sitio)
        e, i = r["escenas"], r["indice"]
        print(f"{lugar} ({time.monotonic() - t0:.0f} s): antes {e['antes']['fecha']} "
              f"(nube polígono {e['antes']['nubes_poligono_pct']}%), después {e['despues']['fecha']} "
              f"(nube polígono {e['despues']['nubes_poligono_pct']}%)")
        print("  ", json.dumps(i, ensure_ascii=False))
        print("  ", cielo.lectura(i, e["antes"]["fecha"], e["despues"]["fecha"]))


if __name__ == "__main__":
    main()
