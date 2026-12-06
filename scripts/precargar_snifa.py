"""Precarga el detalle de los procedimientos sancionatorios de la SMA (fichas SNIFA) en una o más lentes.

    uv run python scripts/precargar_snifa.py mejillones calbuco
    uv run python scripts/precargar_snifa.py mejillones --sin-red     # solo reprocesa la caché, 0 créditos
    uv run python scripts/precargar_snifa.py calbuco --refrescar      # vuelve a leer todas las fichas

Lee con Firecrawl (FIRECRAWL_API_KEY; 1 crédito por ficha) cada ficha citada en «promesa vs. historial»
(resumen.json) y guarda el markdown crudo en data/cache/snifa/ (lo ya leído no se vuelve a cobrar). Escribe
data/lentes/<slug>/sancionatorios_snifa.json, suma los hechos a resumen.json y proyectos.geojson, registra la
fuente en fuentes.json y regenera demo.json. Correr después de precargar_lente.py (que también re-aplica el
detalle guardado, sin red, cada vez que regenera la lente).
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.lentes import demo, snifa  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("slugs", nargs="+", help="carpetas de lente, ej. mejillones calbuco")
    p.add_argument("--cache", type=Path, default=RAIZ / "data" / "cache" / "snifa")
    p.add_argument("--sin-red", action="store_true", help="no leer fichas nuevas: solo reprocesar la caché")
    p.add_argument("--refrescar", action="store_true", help="volver a leer todas las fichas (gasta créditos)")
    args = p.parse_args()

    for slug in args.slugs:
        destino = RAIZ / "data" / "lentes" / slug
        ids = snifa.ids_lente(destino)
        print(f"{slug}: {len(ids)} procedimientos sancionatorios citados en la lente "
              "(«promesa vs. historial» y concesiones de acuicultura)", flush=True)
        if not args.sin_red:
            snifa.descargar(ids, args.cache, refrescar=args.refrescar)
        fichas = snifa.leer_cache(ids, args.cache)
        if faltan := [i for i in ids if i not in fichas]:
            print(f"  sin ficha en caché (corre sin --sin-red): {', '.join(faltan)}")
        snifa.guardar(destino, fichas)
        r = snifa.enriquecer(destino)
        print(f"  {r['hechos']} hechos · {r['por_clasificacion']} · {r['hechos_que_infringen_rca']} infringen una RCA")
        cumplen = demo.respuestas(destino, date.today().year)[1]
        print(f"  {cumplen['pregunta']}\n    {cumplen['texto']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
