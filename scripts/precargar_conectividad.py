"""Precarga la internet fija en el hogar (SUBTEL, #99) en una o más lentes.

    python scripts/precargar_conectividad.py estacion-central mejillones calbuco colina
    python scripts/precargar_conectividad.py mejillones --desde 1_SERIES_CONEXIONES_INTERNET_FIJA_SEP26.xlsx

Baja (o usa con --desde) el XLSX «Series de conexiones de internet fija» de SUBTEL y escribe
data/lentes/<slug>/conectividad.json, suma resumen.json["conectividad"] y la fuente en fuentes.json (URL, fecha de
corte, fecha de consulta y certeza). El XLSX queda en data/cache/subtel/ (fuera del repo).

Las conexiones residenciales son por comuna (✔). Los proveedores salen por región (≈): SUBTEL no publica empresas
por comuna. Para una dirección exacta, el Registro Nacional de Conectividad (rnc.subtel.gob.cl) tiene captcha: la
ficha solo lo enlaza.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.lentes import conectividad  # noqa: E402
from hif.zona.cercanos import clave  # noqa: E402


def _regiones() -> dict[str, str]:
    """Región de cada comuna según el Censo (data/nacional), o vacío si no está precargado."""
    ruta = RAIZ / "data" / "nacional" / "censo2024_comunas.csv"
    if not ruta.is_file():
        return {}
    with ruta.open(encoding="utf-8") as f:
        return {clave(c["comuna"]): c["region"] for c in csv.DictReader(f)}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("slugs", nargs="+", help="carpetas de lente, ej. mejillones calbuco")
    p.add_argument("--desde", type=Path, help="XLSX de SUBTEL descargado a mano")
    p.add_argument("--cache", type=Path, default=RAIZ / "data" / "cache" / "subtel")
    args = p.parse_args()

    ruta = args.desde or conectividad.descargar(args.cache)
    datos = conectividad.leer(ruta)
    regiones = _regiones()
    for slug in args.slugs:
        destino = RAIZ / "data" / "lentes" / slug
        nombre = json.loads((destino / "resumen.json").read_text(encoding="utf-8"))["comuna"]
        c = conectividad.comuna(datos, nombre, region_nombre=regiones.get(clave(nombre), ""))
        if not c:
            print(f"{slug}: {nombre} no aparece en la hoja de SUBTEL")
            continue
        conectividad.escribir(destino, c)
        print(f"{slug}: {conectividad.frase_conexiones(c)}")
        if c["advertencia"]:
            print(f"  ⚠ {c['advertencia']}")
        print(f"  {conectividad.frase_proveedores(c)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
