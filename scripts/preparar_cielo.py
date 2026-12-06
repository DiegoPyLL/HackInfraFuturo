"""Calcula el índice de la capa Cielo (#39) de un lugar y escribe data/lentes/<lugar>/cielo/resultado.json.

Lee antes.tif y despues.tif (exportados del Copernicus Browser en EPSG:4326, reflectancia L2A) y el polígono de
sitio.json. rasterio solo se usa aquí, así que no está en las dependencias del proyecto:

    uv run --with rasterio python scripts/preparar_cielo.py calbuco

Pasos completos en docs/CIELO.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hif.lentes import cielo  # noqa: E402


def leer_tif(ruta: Path, nombres: list[str]) -> tuple[dict, dict]:
    """Bandas del GeoTIFF como rejillas (sin dato → None) y su transformada."""
    import rasterio  # solo para preparar

    with rasterio.open(ruta) as src:
        if src.crs is None or src.crs.to_epsg() != 4326:
            raise SystemExit(f"{ruta.name}: exporta en WGS84 (EPSG:4326), no en {src.crs}")
        if src.count != len(nombres):
            raise SystemExit(f"{ruta.name} trae {src.count} bandas y sitio.json declara {nombres}")
        t = src.transform
        if t.b != 0 or t.d != 0:
            raise SystemExit(f"{ruta.name}: la malla viene rotada; exporta norte arriba")
        import numpy as np  # viene con rasterio

        bandas = {}
        for i, nombre in enumerate(nombres, start=1):
            datos = src.read(i, masked=True)
            mascara = np.ma.getmaskarray(datos)
            bandas[nombre] = [[None if m else float(v) for v, m in zip(fila, mfila)]
                              for fila, mfila in zip(datos.data.tolist(), mascara.tolist())]
        return bandas, {"oeste": t.c, "norte": t.f, "paso_x": t.a, "paso_y": -t.e}


def escalar(bandas: dict, factor: float) -> dict:
    """Los TIFF de 16 bits del Browser vienen ×10.000: se llevan a reflectancia 0–1."""
    return {b: [[None if v is None else v / factor for v in fila] for fila in g] for b, g in bandas.items()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("lugar", help="carpeta en data/lentes (estacion-central, mejillones, calbuco)")
    ap.add_argument("--base", type=Path, default=cielo.BASE)
    args = ap.parse_args()

    carpeta = args.base / args.lugar / "cielo"
    sitio = json.loads((carpeta / "sitio.json").read_text(encoding="utf-8"))
    if not sitio.get("poligono"):
        raise SystemExit("sitio.json no tiene polígono: queda pendiente")
    nombres = sitio["bandas_archivo"]
    factor = float(sitio.get("factor_escala", 10_000))

    antes, t_antes = leer_tif(carpeta / (sitio["antes"].get("tif") or "antes.tif"), nombres)
    despues, t_desp = leer_tif(carpeta / (sitio["despues"].get("tif") or "despues.tif"), nombres)
    if any(abs(t_antes[k] - t_desp[k]) > 1e-9 for k in t_antes):
        raise SystemExit("antes.tif y despues.tif no tienen la misma malla: expórtalos con el mismo recuadro")

    r = cielo.indice_cambio(escalar(antes, factor), escalar(despues, factor), sitio["poligono"], t_antes,
                            indice=sitio.get("indice", "brillo"), bandas=sitio.get("bandas"),
                            umbral=sitio.get("umbral"))
    r["tipo_dato"] = cielo.TIPO_DATO
    (carpeta / "resultado.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    print(cielo.lectura(r, sitio["antes"].get("fecha", ""), sitio["despues"].get("fecha", "")))


if __name__ == "__main__":
    main()
