"""Trae con Croma los dictámenes de la Contraloría sobre permisos, planes reguladores y obras, y los guarda en el almacén.

    uv run python scripts/leer_contraloria.py --tope 300                 # los temas de siempre, desde 2018
    uv run python scripts/leer_contraloria.py --tema "humedal urbano" --tope 40
    uv run python scripts/leer_contraloria.py --desde 2010-01-01 --paginas 10 --tope 1000

Cada búsqueda (20 resultados) cuesta 1 crédito de Croma (CROMA_API_KEY) y cada dictamen nuevo, 1 más. `--tope` es lo
máximo que puede gastar la corrida, y es obligatorio. Se puede cortar y volver a correr: lo guardado en los últimos
`--dias` no se vuelve a pedir. Los temas de siempre y qué se guarda de cada dictamen: hif/lentes/contraloria.py.

Antes de escribir deja un respaldo del almacén en `data/respaldos/` (uno por día, los tres últimos).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif import almacen, config  # noqa: E402
from hif.lentes import contraloria  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--tema", action="append", default=[], help="tema a buscar (se puede repetir); sin esto, los de siempre")
    p.add_argument("--desde", default="2018-01-01", help="dictámenes emitidos desde esta fecha (aaaa-mm-dd)")
    p.add_argument("--paginas", type=int, default=5, help="páginas de 20 resultados por tema")
    p.add_argument("--dias", type=int, default=90, help="no volver a pedir lo guardado hace menos de estos días")
    p.add_argument("--tope", type=int, default=0, help="máximo de créditos de Croma para esta corrida")
    p.add_argument("--hilos", type=int, default=4, help="dictámenes a la vez")
    a = p.parse_args()
    if a.tope <= 0:
        print("Falta --tope: el máximo de créditos de Croma que puede gastar esta corrida.", file=sys.stderr)
        return 2
    if config.missing("croma"):
        print("Falta CROMA_API_KEY en .env.", file=sys.stderr)
        return 1
    temas = a.tema or list(contraloria.TEMAS)
    print(f"{len(temas)} temas · hasta {a.paginas * contraloria.POR_PAGINA} dictámenes por tema · tope: {a.tope} créditos")
    if respaldo := almacen.respaldar():
        print(f"Respaldo del almacén: {respaldo}")
    c = contraloria.traer(temas, tope=a.tope, desde=a.desde, paginas=a.paginas, dias=a.dias, hilos=a.hilos)
    print(f"\n{c['busquedas']} búsquedas · {c['encontrados']} dictámenes distintos · {c['ya_guardados']} ya guardados · "
          f"{c['nuevos']} nuevos · {c['cambios']} con cambios · {c['iguales']} iguales · {c['sin_texto']} sin texto · "
          f"{c['fallidos']} fallidos · {c['sin_cupo']} quedaron fuera por el tope · {c['creditos']} créditos usados")
    from hif.services import croma
    if queda := croma.last_quota.get("X-RateLimit-Remaining"):
        print(f"Saldo de Croma: {queda} créditos")
    e = almacen.estado()
    print(f"Almacén: {e['ruta']} · {e.get('megas', 0)} MB · {e['paginas']} páginas")
    for f in e["fuentes"]:
        print(f"  {f['fuente']:28} {f['paginas']:6} páginas  {f['versiones']:6} versiones")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
