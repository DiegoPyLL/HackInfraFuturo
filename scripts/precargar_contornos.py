"""El contorno exterior de cada región, uniendo los límites de sus comunas (data/comunas/contornos.json).

    uv run --with shapely python scripts/precargar_contornos.py

Al comparar comunas, el globo pinta cada comuna con su borde. Para que se vea dónde termina la región entera hace
falta una sola línea por fuera, y eso no sale de juntar los bordes: los límites de cada comuna vienen simplificados
por separado y entre dos vecinas quedan rendijas. Aquí se unen con shapely, sin red, desde data/comunas/limites/:

- se cierran las rendijas de hasta unos 200 m (se engorda y se adelgaza la unión);
- de cada trozo queda solo el anillo de afuera (los hoyos de adentro son restos de esas rendijas);
- se descartan los islotes de menos de 5 km², salvo que la región quede sin nada (en el sur hay miles);
- las coordenadas van con 4 decimales (unos 10 m).

`shapely` solo se usa aquí (`uv run --with shapely`), igual que en precargar_grupos.py, para no sumarlo a uv.lock.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from shapely.geometry import shape
from shapely.ops import unary_union

RAIZ = Path(__file__).resolve().parents[1]
LIMITES = RAIZ / "data" / "comunas" / "limites"
SALIDA = RAIZ / "data" / "comunas" / "contornos.json"
RENDIJA = 0.002        # grados: unos 200 m
ISLOTE_MIN = 0.0005    # grados²: unos 5 km²
SUAVIZAR = 0.0015      # grados: unos 150 m


def contorno(ruta: Path) -> list[list[list[float]]]:
    comunas = [shape(f["geometry"]).buffer(0) for f in json.loads(ruta.read_text(encoding="utf-8"))["features"]]
    union = unary_union(comunas).buffer(RENDIJA).buffer(-RENDIJA)
    trozos = list(union.geoms) if union.geom_type == "MultiPolygon" else [union]
    trozos.sort(key=lambda t: t.area, reverse=True)
    grandes = [t for t in trozos if t.area >= ISLOTE_MIN] or trozos[:1]
    anillos = []
    for t in grandes:
        linea = t.exterior.simplify(SUAVIZAR, preserve_topology=True)
        anillos.append([[round(x, 4), round(y, 4)] for x, y in linea.coords])
    return anillos


def main() -> None:
    regiones = {ruta.stem: contorno(ruta) for ruta in sorted(LIMITES.glob("*.geojson"))}
    SALIDA.write_text(json.dumps({
        "generado": date.today().isoformat(),
        "nota": "Contorno exterior de cada región: unión de los límites comunales de data/comunas/limites/. "
                "Es para dibujar, no para medir: cierra rendijas de hasta 200 m y omite islotes de menos de 5 km².",
        "regiones": regiones,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for codigo, anillos in regiones.items():
        print(f"{codigo}: {len(anillos)} anillos, {sum(len(a) for a in anillos)} vértices")
    print(f"{SALIDA.relative_to(RAIZ)}: {SALIDA.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
