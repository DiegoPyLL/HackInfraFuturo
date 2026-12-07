"""Carga al almacén (hif/almacen.py) las páginas que ya están en disco, y muestra qué hay guardado.

    uv run python scripts/importar_almacen.py                       # las fichas de SNIFA de data/cache/snifa
    uv run python scripts/importar_almacen.py --snifa otra/carpeta
    uv run python scripts/importar_almacen.py --estado              # solo lo que hay
    uv run python scripts/importar_almacen.py --db otro.sqlite      # otro archivo (por defecto data/almacen.sqlite)

Las fichas de SNIFA se bajaron con Firecrawl antes de que existiera el almacén (`hif/lentes/snifa.py` las deja en
`<id>.md` con la fecha en `<id>.leido`). Importarlas no gasta nada ni sale a la red. Se puede correr las veces que
haga falta: lo que no cambió no se duplica, y una ficha que cambió queda como versión nueva.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))


def comunas_de_sancionatorios(lentes: Path) -> dict[str, str]:
    """id del sancionatorio ▶ slug de la comuna, según data/lentes/<comuna>/sancionatorios_snifa.json."""
    donde: dict[str, str] = {}
    for archivo in sorted(lentes.glob("*/sancionatorios_snifa.json")):
        try:
            for i in json.loads(archivo.read_text(encoding="utf-8")):
                donde.setdefault(str(i), archivo.parent.name)
        except (OSError, ValueError):
            continue
    return donde


def importar_snifa(carpeta: Path, lentes: Path) -> dict[str, int]:
    from hif import almacen
    from hif.lentes import snifa

    donde = comunas_de_sancionatorios(lentes)
    cuenta = {"nueva": 0, "igual": 0, "cambio": 0, "ignorada": 0}
    archivos = sorted(carpeta.glob("*.md"), key=lambda a: int(a.stem) if a.stem.isdigit() else 0)
    with almacen.lote():  # una sola transacción: segundos en vez de minutos
        for n, archivo in enumerate(archivos, 1):
            leido = archivo.with_suffix(".leido")
            fecha = leido.read_text(encoding="utf-8").strip() if leido.is_file() else ""
            texto = archivo.read_text(encoding="utf-8")
            ficha = snifa.parsear_ficha(texto)
            r = almacen.guardar(snifa.URL_FICHA.format(archivo.stem), texto, fuente="snifa",
                                comuna=donde.get(archivo.stem, ""), entidad=f"snifa:{archivo.stem}",
                                titulo=f"Sancionatorio {ficha.get('expediente') or archivo.stem}",
                                leido=f"{fecha}T00:00:00Z" if fecha else "")
            cuenta[r["estado"]] += 1
            if n % 1000 == 0:
                print(f"  {n} de {len(archivos)}…", flush=True)
    return cuenta


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--snifa", type=Path, default=RAIZ / "data" / "cache" / "snifa")
    p.add_argument("--lentes", type=Path, default=RAIZ / "data" / "lentes")
    p.add_argument("--db", type=Path, help="archivo SQLite (por defecto data/almacen.sqlite)")
    p.add_argument("--estado", action="store_true", help="solo mostrar lo que hay guardado")
    a = p.parse_args()
    if a.db:
        os.environ["ALMACEN_DB"] = str(a.db)
    from hif import almacen

    if not a.estado:
        if not a.snifa.is_dir():
            sys.exit(f"No existe {a.snifa}. Las fichas se bajan con scripts/precargar_snifa.py.")
        print(f"Importando las fichas de {a.snifa}…")
        print("  ", importar_snifa(a.snifa, a.lentes))
    e = almacen.estado()
    print(f"Almacén: {e['ruta']} · {e.get('megas', 0)} MB · {e['paginas']} páginas · {e['versiones']} versiones · "
          f"{e.get('con_cambios', 0)} con cambios")
    for f in e["fuentes"]:
        print(f"  {f['fuente']:28} {f['paginas']:6} páginas  {f['versiones']:6} versiones  "
              f"{f['desde'][:10]} → {f['hasta'][:10]}")


if __name__ == "__main__":
    main()
