"""Precarga las capitales regionales como lentes, de la más poblada a la menos (hif/lentes/capitales.py).

    uv run python scripts/precargar_capitales.py                       # las que faltan, en orden de población
    uv run python scripts/precargar_capitales.py temuco valparaiso     # solo esas
    uv run python scripts/precargar_capitales.py --rehacer santiago    # vuelve a armar la lente base

Corre, por cada capital, los mismos scripts que las lentes de la demo, en dos carriles para no esperar:

1. Lente base (scripts/precargar_lente.py): SEIA, SMA, SINCA, Censo 2024, relaves y DGA. No usa Firecrawl.
2. Detrás, en cuanto su lente base está lista: las fichas SNIFA con Firecrawl (scripts/precargar_snifa.py, 1 crédito
   por ficha nueva; lo ya leído sale de data/cache/snifa/), el mapa base sin red (Overpass) y las capas del globo
   (salud, comisarías, seguridad, cobertura móvil, áreas verdes, calidad del agua, territorio sanitario, internet fija
   y luz nocturna).

Un paso que falla no detiene a los demás: queda anotado y el resumen final lo lista. La bitácora de cada paso va a
--bitacora (por defecto data/cache/capitales/, fuera del repo).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import threading
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.lentes.capitales import CAPITALES  # noqa: E402

PY = ["uv", "run", "python"]
PY_SHAPELY = ["uv", "run", "--with", "shapely", "python"]
RADIO_AIRE_KM = 10   # en la ciudad las estaciones de SINCA están cerca; 25 km bajaría media región
MAX_KM = 15          # una unidad SMA más lejos que esto del centro no ubica al proyecto (en ciudad, ~10)


def lente_base(slug: str) -> list[list[str]]:
    c = CAPITALES[slug]
    return [PY + ["scripts/precargar_lente.py", slug, "--comuna", c["comuna"], "--seia-comuna", str(c["seia"]),
                  "--max-km", str(MAX_KM), "--sinca-region", c["sinca"], "--dga-region", c["dga"],
                  "--radio-aire", str(RADIO_AIRE_KM)]]


def capas(slug: str) -> list[list[str]]:
    return [PY + ["scripts/precargar_snifa.py", slug],
            PY_SHAPELY + ["scripts/precargar_base_offline.py", slug],
            PY + ["scripts/precargar_salud.py", slug],
            PY + ["scripts/precargar_comisarias.py", slug],
            PY + ["scripts/precargar_seguridad.py", slug],
            PY_SHAPELY + ["scripts/precargar_cobertura.py", slug],
            PY + ["scripts/precargar_areas_verdes.py", slug, "--fuentes"],
            PY + ["scripts/precargar_calidad_agua.py", slug],
            PY + ["scripts/precargar_territorio_sanitario.py", slug],
            PY + ["scripts/precargar_conectividad.py", slug],
            PY + ["scripts/precargar_luz.py", slug]]


def correr(slug: str, pasos: list[list[str]], bitacora: Path, fallas: list[str]) -> None:
    for cmd in pasos:
        nombre = Path(cmd[cmd.index("python") + 1]).stem.removeprefix("precargar_")
        log = bitacora / f"{slug}.{nombre}.log"
        t0 = time.time()
        with log.open("w", encoding="utf-8") as f:
            r = subprocess.run(cmd, cwd=RAIZ, stdout=f, stderr=subprocess.STDOUT)
        estado = "ok" if r.returncode == 0 else f"FALLÓ ({r.returncode})"
        print(f"[{time.strftime('%H:%M')}] {slug} · {nombre}: {estado} en {time.time() - t0:.0f} s", flush=True)
        if r.returncode:
            fallas.append(f"{slug} · {nombre} (ver {log})")
            if nombre == "lente":
                return  # sin lente base no hay sobre qué poner capas


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("slugs", nargs="*", help=", ".join(CAPITALES))
    p.add_argument("--rehacer", action="store_true", help="volver a armar la lente base aunque ya exista")
    p.add_argument("--sin-capas", action="store_true", help="solo la lente base (sin Firecrawl ni capas)")
    p.add_argument("--bitacora", type=Path, default=RAIZ / "data" / "cache" / "capitales")
    args = p.parse_args()
    if desconocidas := [s for s in args.slugs if s not in CAPITALES]:
        p.error(f"no son capitales: {', '.join(desconocidas)}")
    slugs = args.slugs or list(CAPITALES)
    args.bitacora.mkdir(parents=True, exist_ok=True)

    listas = {s: threading.Event() for s in slugs}
    fallas: list[str] = []

    def carril_base() -> None:
        for s in slugs:
            if args.rehacer or not (RAIZ / "data" / "lentes" / s / "resumen.json").is_file():
                correr(s, lente_base(s), args.bitacora, fallas)
            listas[s].set()

    def carril_capas() -> None:
        for s in slugs:
            listas[s].wait()
            if (RAIZ / "data" / "lentes" / s / "resumen.json").is_file():
                correr(s, capas(s), args.bitacora, fallas)

    hilos = [threading.Thread(target=carril_base)]
    if not args.sin_capas:
        hilos.append(threading.Thread(target=carril_capas))
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    print("Listo." if not fallas else "Pasos que fallaron:\n  " + "\n  ".join(fallas))
    return 1 if fallas else 0


if __name__ == "__main__":
    raise SystemExit(main())
