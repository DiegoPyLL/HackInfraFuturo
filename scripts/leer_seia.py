"""Lee con Firecrawl la ficha y el expediente de los proyectos del SEIA y los guarda en el almacén.

    uv run python scripts/leer_seia.py --ver                      # qué leería y cuántos créditos, sin gastar nada
    uv run python scripts/leer_seia.py --tope 100                 # los proyectos en trámite de todo el país
    uv run python scripts/leer_seia.py --comuna estacion-central --desde 2024 --tope 60
    uv run python scripts/leer_seia.py --ids 2168781721 --tope 2  # proyectos puntuales
    uv run python scripts/leer_seia.py --solo expediente --dias 1 --tope 400   # releer las listas de documentos

Cada página cuesta 1 crédito de Firecrawl (FIRECRAWL_API_KEY): dos por proyecto. `--tope` es lo máximo que se puede
gastar en la corrida, y es obligatorio. Se puede cortar y volver a correr: lo leído en los últimos `--dias` no se
vuelve a pedir. Los proyectos salen de la precarga (`data/lentes/*/seia_proyectos.json`); el orden es en trámite
primero, estudios (EIA) antes que declaraciones (DIA) y lo más nuevo primero.

Antes de escribir deja un respaldo del almacén en `data/respaldos/` (uno por día, los tres últimos). Qué se guarda y
qué se quita de cada página: hif/lentes/seia_expediente.py.

La llave: se usa la FIRECRAWL_API_KEY del `.env` del proyecto, aunque haya otra exportada en la shell
(hif/services/firecrawl.py).
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif import almacen, config  # noqa: E402
from hif.lentes import seia_expediente as se  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--lentes", type=Path, default=RAIZ / "data" / "lentes")
    p.add_argument("--comuna", action="append", default=[], help="carpeta de lente (se puede repetir)")
    p.add_argument("--desde", type=int, default=0, help="además, los presentados desde este año, en cualquier estado")
    p.add_argument("--ids", nargs="*", default=[], help="id_expediente de proyectos puntuales")
    p.add_argument("--solo", choices=se.PAGINAS, help="solo ese tipo de página")
    p.add_argument("--dias", type=int, default=7, help="no volver a leer lo leído hace menos de estos días (0: todo)")
    p.add_argument("--tope", type=int, default=0, help="máximo de créditos de Firecrawl para esta corrida")
    p.add_argument("--hilos", type=int, default=2, help="lecturas a la vez")
    p.add_argument("--ver", action="store_true", help="solo mostrar qué se leería")
    a = p.parse_args()

    elegidos = se.elegir(se.proyectos(a.lentes), desde=a.desde, comunas=a.comuna, ids=a.ids)
    solo = (a.solo,) if a.solo else se.PAGINAS
    cola = se.pendientes(elegidos, dias=a.dias, solo=solo)
    estados = Counter(str(x.get("estado") or "sin estado") for x in elegidos)
    print(f"{len(elegidos)} proyectos elegidos ({', '.join(f'{n} {e}' for e, n in estados.most_common())})")
    print(f"{len(cola)} páginas por leer = {len(cola)} créditos · {len(elegidos) * len(solo) - len(cola)} ya leídas "
          f"en los últimos {a.dias} días")
    if a.ver or not cola:
        for x, tipo, _ in cola[:12]:
            print(f"  {tipo:10} {x['id']:>11} {str(x.get('estado') or ''):16} {str(x.get('nombre') or '')[:80]}")
        if len(cola) > 12:
            print(f"  … y {len(cola) - 12} más")
        return 0
    if a.tope <= 0:
        print("Falta --tope: el máximo de créditos que puede gastar esta corrida.", file=sys.stderr)
        return 2
    if config.missing("firecrawl"):
        print("Falta FIRECRAWL_API_KEY en .env.", file=sys.stderr)
        return 1
    from hif.services import firecrawl
    saldo = firecrawl.credit_usage().get("remainingCredits")
    print(f"Saldo de Firecrawl: {saldo} créditos · tope de esta corrida: {a.tope}")
    if isinstance(saldo, (int, float)) and saldo < min(a.tope, len(cola)):
        print("El saldo no alcanza para ese tope. Baja --tope, o revisa la llave del .env (es la que se usa, aunque "
              "haya otra exportada en la shell).", file=sys.stderr)
        return 1
    if respaldo := almacen.respaldar():
        print(f"Respaldo del almacén: {respaldo}")
    cuenta = se.leer(elegidos, tope=a.tope, dias=a.dias, solo=solo, hilos=a.hilos)
    print(f"\n{cuenta['nuevas']} nuevas · {cuenta['cambios']} con cambios · {cuenta['iguales']} iguales · "
          f"{cuenta['vacias']} vacías (no guardadas) · {cuenta['fallidas']} fallidas · "
          f"{cuenta['sin_cupo']} quedaron fuera por el tope · {cuenta['creditos']} créditos usados")
    e = almacen.estado()
    print(f"Almacén: {e['ruta']} · {e.get('megas', 0)} MB · {e['paginas']} páginas")
    for f in e["fuentes"]:
        print(f"  {f['fuente']:28} {f['paginas']:6} páginas  {f['versiones']:6} versiones")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
