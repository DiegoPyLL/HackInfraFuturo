"""Precarga las capitales regionales y el Gran Santiago como lentes, de la más poblada a la menos.

    uv run python scripts/precargar_capitales.py                       # las capitales que faltan, por población
    uv run python scripts/precargar_capitales.py --grupo gran-santiago # las comunas del Gran Santiago
    uv run python scripts/precargar_capitales.py temuco maipu          # solo esas (de cualquier grupo)
    uv run python scripts/precargar_capitales.py --rehacer santiago    # vuelve a armar la lente base

Las tablas están en hif/lentes/capitales.py. En el Gran Santiago el mapa base sin red es una copia del de Santiago
(cubre 40 km a la redonda; git guarda una sola vez el archivo repetido) y no se pide a Overpass.

Corre, por cada capital, los mismos scripts que las lentes de la demo, en tres carriles para no esperar:

1. Lente base (scripts/precargar_lente.py): SEIA, SMA, SINCA, Censo 2024, relaves y DGA. No usa Firecrawl.
2. En cuanto su lente base está lista, las fichas SNIFA con Firecrawl (scripts/precargar_snifa.py, 1 crédito por
   ficha nueva; lo ya leído sale de data/cache/snifa/). Es el carril lento: ~10 s por ficha.
3. En paralelo con el 2: el mapa base sin red (Overpass) y las capas del globo (salud, comisarías, seguridad,
   cobertura móvil, áreas verdes, calidad del agua, territorio sanitario, internet fija y luz nocturna).

Un paso que falla no detiene a los demás: queda anotado y el resumen final lo lista. Un paso que ya salió bien no se
repite (marca `<slug>.<paso>.ok` en la bitácora; --rehacer lo ignora). La bitácora de cada paso va a --bitacora
(por defecto data/cache/capitales/, fuera del repo).

Para dejarla corriendo sola (sin terminal ni sesión que la sostenga), con --log: escribe ahí el avance, ignora Ctrl+C
y cada paso corre en su propia consola sin ventana, así que un Ctrl+C de otra consola no la corta.
"""
from __future__ import annotations

import argparse
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.lentes.capitales import GRAN_SANTIAGO, GRUPOS, PRECARGAS, RESTO  # noqa: E402

PY = ["uv", "run", "python"]
PY_SHAPELY = ["uv", "run", "--with", "shapely", "python"]
RADIO_AIRE_KM = 10   # en la ciudad las estaciones de SINCA están cerca; 25 km bajaría media región
MAX_KM = 15          # una unidad SMA más lejos que esto del centro no ubica al proyecto (en ciudad, ~10)
# overpass-api.de no respondía el 6-dic; maps.mail.ru sí (overpass.kumi.systems tenía la base caída)
OVERPASS = "https://maps.mail.ru/osm/tools/overpass/api/interpreter"
# En Windows, cada paso en su consola (sin ventana) y su grupo: un Ctrl+C de otra consola no lo corta.
AISLADO = (subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP) if sys.platform == "win32" else 0


Paso = tuple[str, list[str]]  # (nombre en la bitácora, comando)


def paso(cmd: list[str]) -> Paso:
    return Path(cmd[cmd.index("python") + 1]).stem.removeprefix("precargar_"), cmd


def lente_base(slug: str) -> list[Paso]:
    c = PRECARGAS[slug]
    max_km = 10 if slug in GRAN_SANTIAGO else MAX_KM  # comunas contiguas: una unidad SMA a 15 km es de otra comuna
    return [paso(PY + ["scripts/precargar_lente.py", slug, "--comuna", c["comuna"], "--seia-comuna", str(c["seia"]),
                       "--max-km", str(max_km), "--sinca-region", c["sinca"], "--dga-region", c["dga"],
                       "--radio-aire", str(RADIO_AIRE_KM)]
                      # comuna chica sin unidades SMA ubicables: sin esto no hay centro y el paso falla
                      + (["--centro", f"{c['lat']},{c['lon']}"] if slug in RESTO else []))]


def snifa(slug: str) -> list[Paso]:
    return [paso(PY + ["scripts/precargar_snifa.py", slug])]


def mapa_base(slug: str, overpass: str) -> Paso:
    if slug in GRAN_SANTIAGO:
        origen, destino = RAIZ / "data/lentes/santiago/base.geojson", RAIZ / "data/lentes" / slug / "base.geojson"
        return "base_offline", PY + ["-c", "import shutil, sys; shutil.copyfile(sys.argv[1], sys.argv[2])",
                                     str(origen), str(destino)]
    return paso(PY_SHAPELY + ["scripts/precargar_base_offline.py", slug, "--overpass", overpass])


def capas(slug: str, overpass: str = OVERPASS) -> list[Paso]:
    return [mapa_base(slug, overpass)] + [paso(c) for c in (
        PY + ["scripts/precargar_salud.py", slug],
        PY + ["scripts/precargar_comisarias.py", slug],
        PY + ["scripts/precargar_seguridad.py", slug],
        PY_SHAPELY + ["scripts/precargar_cobertura.py", slug],
        PY + ["scripts/precargar_areas_verdes.py", slug, "--fuentes"],
        PY + ["scripts/precargar_calidad_agua.py", slug],
        PY + ["scripts/precargar_territorio_sanitario.py", slug],
        PY + ["scripts/precargar_conectividad.py", slug],
        PY + ["scripts/precargar_luz.py", slug])]


def correr(slug: str, pasos: list[Paso], bitacora: Path, fallas: list[str], rehacer: bool = False) -> None:
    for nombre, cmd in pasos:
        log, hecho = bitacora / f"{slug}.{nombre}.log", bitacora / f"{slug}.{nombre}.ok"
        if hecho.exists() and not rehacer:
            continue
        t0 = time.time()
        with log.open("w", encoding="utf-8") as f:
            r = subprocess.run(cmd, cwd=RAIZ, stdout=f, stderr=subprocess.STDOUT, creationflags=AISLADO)
        estado = "ok" if r.returncode == 0 else f"FALLÓ ({r.returncode})"
        print(f"[{time.strftime('%H:%M')}] {slug} · {nombre}: {estado} en {time.time() - t0:.0f} s", flush=True)
        if not r.returncode:
            hecho.write_text(time.strftime("%Y-%m-%d %H:%M"), encoding="utf-8")
        if r.returncode:
            fallas.append(f"{slug} · {nombre} (ver {log})")
            if nombre == "lente":
                return  # sin lente base no hay sobre qué poner capas


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("slugs", nargs="*", help="slugs de hif/lentes/capitales.py (por defecto, todo el --grupo)")
    p.add_argument("--grupo", choices=list(GRUPOS), default="capitales", help="qué tabla correr si no se dan slugs")
    p.add_argument("--rehacer", action="store_true", help="volver a armar la lente base aunque ya exista")
    p.add_argument("--sin-capas", action="store_true", help="solo la lente base (sin Firecrawl ni capas)")
    p.add_argument("--overpass", default=OVERPASS, help="servidor Overpass para el mapa base sin red")
    p.add_argument("--bitacora", type=Path, default=RAIZ / "data" / "cache" / "capitales")
    p.add_argument("--log", type=Path, help="escribir el avance en este archivo e ignorar Ctrl+C (para dejarla sola)")
    args = p.parse_args()
    if args.log:
        sys.stdout = sys.stderr = args.log.open("a", encoding="utf-8", buffering=1)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        print(f"--- {time.strftime('%H:%M')}: corrida sola (--log), pid {__import__('os').getpid()}", flush=True)
    if desconocidas := [s for s in args.slugs if s not in PRECARGAS]:
        p.error(f"no están en hif/lentes/capitales.py: {', '.join(desconocidas)}")
    slugs = args.slugs or list(GRUPOS[args.grupo])
    args.bitacora.mkdir(parents=True, exist_ok=True)

    listas = {s: threading.Event() for s in slugs}
    # SNIFA y las capas reescriben resumen.json y fuentes.json de la ciudad: nunca dos pasos a la vez en la misma.
    candados = {s: threading.Lock() for s in slugs}
    fallas: list[str] = []

    def base_entera(s: str) -> bool:
        # La marca .ok (no resumen.json, que se escribe al principio) dice que la lente base terminó entera.
        return (args.bitacora / f"{s}.lente.ok").exists()

    def carril_base() -> None:
        for s in slugs:
            correr(s, lente_base(s), args.bitacora, fallas, args.rehacer)
            listas[s].set()

    def carril_snifa() -> None:  # el lento: en cada ciudad espera su turno
        for s in slugs:
            listas[s].wait()
            if base_entera(s) and (args.rehacer or not (args.bitacora / f"{s}.snifa.ok").exists()):
                with candados[s]:
                    correr(s, snifa(s), args.bitacora, fallas, args.rehacer)

    def carril_capas() -> None:  # si SNIFA ocupa la ciudad, sigue con la próxima lista y vuelve después
        pendientes = list(slugs)
        while pendientes:
            libre = None
            for s in pendientes:
                if listas[s].is_set() and (not base_entera(s) or candados[s].acquire(blocking=False)):
                    libre = s
                    break
            if libre is None:
                time.sleep(5)
                continue
            pendientes.remove(libre)
            if base_entera(libre):
                try:
                    correr(libre, capas(libre, args.overpass), args.bitacora, fallas, args.rehacer)
                finally:
                    candados[libre].release()

    hilos = [threading.Thread(target=carril_base)]
    if not args.sin_capas:
        hilos += [threading.Thread(target=carril_snifa), threading.Thread(target=carril_capas)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    print("Listo." if not fallas else "Pasos que fallaron:\n  " + "\n  ".join(fallas))
    return 1 if fallas else 0


if __name__ == "__main__":
    raise SystemExit(main())
