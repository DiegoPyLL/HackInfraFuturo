"""Precarga las estaciones de calidad del agua (DGA y, en el mar, POAL de DIRECTEMAR) de una o más lentes (#106).

    uv run python scripts/precargar_calidad_agua.py estacion-central mejillones calbuco colina

Escribe data/lentes/<slug>/calidad_agua.geojson: un punto por estación, con sus mediciones y la comparación con la
norma cuando hay resultados abiertos, y en `metadatos` la fuente, la URL, la fecha de corte, la de consulta y la
certeza. La caja de búsqueda es la de base.geojson (o ±0,2° del centro de la comuna) agrandada en --margen grados,
para que aparezca la estación más cercana aunque esté fuera de la comuna. Las planillas POAL quedan en data/cache/.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.http import USER_AGENT  # noqa: E402
from hif.lentes import calidad_agua as ca  # noqa: E402


def _poal(slug: str, cache: Path) -> list[dict]:
    url = ca.POAL.get(slug)
    if not url:
        return []
    ruta = cache / url.rsplit("/", 1)[-1]
    if not ruta.exists() or ruta.stat().st_size == 0:
        cache.mkdir(parents=True, exist_ok=True)
        r = httpx.get(url, headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=120)
        r.raise_for_status()
        ruta.write_bytes(r.content)
    return ca.estaciones_poal(ruta, url)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("slugs", nargs="+", help="carpetas de lente, ej. calbuco colina")
    p.add_argument("--margen", type=float, default=0.05, help="grados que se agrandan la caja de la comuna")
    p.add_argument("--cache", type=Path, default=RAIZ / "data" / "cache" / "calidad_agua")
    args = p.parse_args()
    hoy = date.today().isoformat()
    for slug in args.slugs:
        destino = RAIZ / "data" / "lentes" / slug
        resumen = json.loads((destino / "resumen.json").read_text(encoding="utf-8"))
        base = destino / "base.geojson"
        caja = ca.caja_de(json.loads(base.read_text(encoding="utf-8")) if base.is_file() else None,
                          resumen.get("centroide"), args.margen, puntos=ca.puntos_sma(destino))
        dga = ca.estaciones_dga(ca.consultar_dga(caja))
        poal = _poal(slug, args.cache)
        geo = {"type": "FeatureCollection", "metadatos": ca.metadatos(slug, caja, dga, poal, hoy),
               "features": dga + poal}
        (destino / "calidad_agua.geojson").write_text(json.dumps(geo, ensure_ascii=False, indent=1) + "\n",
                                                      encoding="utf-8")
        vigentes = sum(1 for f in dga if f["properties"]["vigente"])
        print(f"{slug}: {len(dga)} estaciones DGA ({vigentes} vigentes) y {len(poal)} estaciones POAL en {caja}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
