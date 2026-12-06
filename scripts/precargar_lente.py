"""Precarga los datos de una lente de «Lo que viene» (#42): proyectos SEIA + historial SMA de una comuna.

    uv run python scripts/precargar_lente.py mejillones --comuna Mejillones --seia-comuna 1158
    uv run python scripts/precargar_lente.py calbuco --comuna Calbuco --seia-comuna 1146
    uv run python scripts/precargar_lente.py estacion-central --comuna "Estación Central" --seia-comuna 1361

Baja los CSV de la SMA a data/cache/sma/ (una vez, ~38 MB; `--sma-dir` usa otros ya bajados) y consulta el
buscador del SEIA (`--seia-json` reutiliza un volcado). Escribe en data/lentes/<slug>/:
seia_proyectos.json, sma_unidades.json, proyectos.geojson (certeza ✔/≈), resumen.json y fuentes.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.lentes import precarga, seia, sma  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("slug", help="carpeta de la lente, ej. mejillones")
    p.add_argument("--comuna", required=True, help="nombre de la comuna como en la SMA (tildes opcionales)")
    p.add_argument("--seia-comuna", type=int, help="id de comuna del buscador SEIA (Mejillones 1158, Calbuco 1146…)")
    p.add_argument("--seia-json", type=Path, help="volcado crudo del buscador SEIA (lista de registros)")
    p.add_argument("--sma-dir", type=Path, default=RAIZ / "data" / "cache" / "sma",
                   help="carpeta con UF_Instrumentos.csv, Sancionatorios.csv y Fiscalizaciones.csv")
    p.add_argument("--centro", help="lat,lon para los proyectos sin coordenadas (por defecto, mediana de la SMA)")
    p.add_argument("--destino", type=Path, help="por defecto data/lentes/<slug>/")
    args = p.parse_args()

    destino = args.destino or RAIZ / "data" / "lentes" / args.slug
    if args.seia_json:
        crudos = seia.leer_volcado(json.loads(args.seia_json.read_text(encoding="utf-8")))
    else:
        cid = args.seia_comuna or seia.COMUNAS.get(sma.normalizar(args.comuna))
        if not cid:
            p.error("falta --seia-comuna (o --seia-json)")
        print(f"SEIA: comuna {cid}…", flush=True)
        crudos = seia.descargar(cid)
        destino.mkdir(parents=True, exist_ok=True)
        (destino / "seia_crudo.json").write_text(json.dumps(crudos, ensure_ascii=False), encoding="utf-8")
    print(f"SEIA: {len(crudos)} registros")

    print(f"SMA: CSV en {args.sma_dir}…", flush=True)
    rutas = sma.descargar(args.sma_dir)
    centro = tuple(float(x) for x in args.centro.split(",")) if args.centro else None

    res = precarga.escribir(destino, args.slug, args.comuna, crudos, rutas, centro)
    print(json.dumps({k: res[k] for k in ("seia", "sma", "centroide")}, ensure_ascii=False, indent=1))
    print("Promesa vs. historial (unidades SMA con sancionatorios):")
    for u in res["promesa_vs_historial"]:
        exps = ", ".join(f"{s['expediente']} ({s['estado']})" for s in u["sancionatorios"])
        print(f"  · {u['unidad'][:50]} · {len(u['proyectos_seia'])} proyectos SEIA · {exps}")
    print(f"→ {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
