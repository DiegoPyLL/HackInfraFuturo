"""Trae al almacén (hif/almacen.py) lo que detectaron los monitores de Firecrawl, y muestra qué cambió.

    uv run python scripts/traer_monitores.py                # las revisiones que faltan (no gasta créditos)
    uv run python scripts/traer_monitores.py --cambios      # además, los cambios anotados (los que importan)
    uv run python scripts/traer_monitores.py --cambios --todos   # también lo que el monitor descartó como ruido
    uv run python scripts/traer_monitores.py --releer       # si el texto ya no está en Firecrawl, lee la página de
                                                            # nuevo (un crédito por página que cambió)
    uv run python scripts/traer_monitores.py --solo ""      # los monitores de toda la cuenta, no solo «Lo que viene»
    uv run python scripts/traer_monitores.py --db otro.sqlite

La app hace esto sola al partir y cada `MONITORES_CADA_H` horas (hif/monitores.py). Este script sirve para correrlo a
mano o con el programador de tareas. Firecrawl conserva el texto de cada lectura cerca de un día: conviene que corra
al menos una vez al día. Se puede correr las veces que haga falta: lo ya traído no se repite.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--solo", help="prefijo del nombre de los monitores (por defecto «Lo que viene»; \"\" para todos)")
    p.add_argument("--releer", action="store_true", help="leer de nuevo las páginas cuyo texto ya no está (gasta créditos)")
    p.add_argument("--cambios", action="store_true", help="mostrar los cambios anotados")
    p.add_argument("--todos", action="store_true", help="con --cambios: también lo que el monitor juzgó como ruido")
    p.add_argument("--desde", default="", help="con --cambios: desde esta fecha (AAAA-MM-DD)")
    p.add_argument("--db", type=Path, help="archivo SQLite (por defecto data/almacen.sqlite)")
    a = p.parse_args()
    if a.db:
        os.environ["ALMACEN_DB"] = str(a.db)
    from hif import almacen, config, monitores

    try:
        r = monitores.traer(solo=a.solo, releer=a.releer)
    except config.MissingKey as exc:
        sys.exit(f"Falta la llave de Firecrawl ({exc}).")
    print(monitores.resumen(r))
    for m in r.get("monitores") or []:
        print(f"  {m['monitor']}\n      horario {m['horario']} · próxima {m['proxima'][:16].replace('T', ' ')} UTC · "
              f"{m['revisiones']} revisiones nuevas · {m['guardadas']} textos · {m['cambios']} cambios "
              f"({m['importantes']} importan)" + (f" · {m['sin_texto']} sin texto" if m["sin_texto"] else ""))
    e = almacen.estado().get("monitores") or {}
    print(f"En el almacén: {e.get('revisiones', 0)} revisiones traídas · {e.get('novedades', 0)} cambios de monitores "
          f"({e.get('importantes', 0)} importan, {e.get('descartadas', 0)} son ruido)")
    if a.cambios:
        c = almacen.cambios(a.desde, importantes=not a.todos, limite=50)
        print(f"\nCambios{' desde ' + a.desde if a.desde else ''}: {c['total']}"
              + (f" (más {c['descartados']} descartados como ruido; --todos los muestra)" if c["descartados"] else ""))
        for f in c["cambios"]:
            marca = {True: "IMPORTA", False: "ruido", None: "sin juzgar"}[f["importa"]]
            print(f"  {f['cambio'][:16].replace('T', ' ')}  {marca:10}  {f['estado']:8} {f['url']}")
            if f["razon"]:
                print(f"      {f['razon'][:300]}")
            for ln in f["lineas"][:4]:
                print(f"      {ln[:200]}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
