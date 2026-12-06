"""Precarga la luz nocturna (radiancia VIIRS de NASA Black Marble, vía NASA GIBS) de una o más lentes (#105).

    uv run python scripts/precargar_luz.py mejillones calbuco      # el año pasado completo
    uv run python scripts/precargar_luz.py colina --anio 2024
    uv run python scripts/precargar_luz.py mejillones --solo-fuentes   # sin red: registra luz.json en fuentes.json

Sin cuenta ni llave: pide a Nominatim (OpenStreetMap) el límite de la comuna y de su región, y al WMS abierto de
NASA GIBS 12 noches del año (el 15 de cada mes) de la capa VNP46A2 en la grilla nativa, en un rectángulo alrededor
de la comuna y, más grueso, en la región. Promedia la radiancia por píxel (leída de la paleta pública de GIBS) y
escribe data/lentes/<slug>/luz.png (la imagen del globo) y luz.json (fuente, fechas, rectángulo y la radiancia media
de la comuna y de la región). Con --sin-fuentes no toca fuentes.json. Ver hif/lentes/luz.py.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.lentes import luz  # noqa: E402

COMUNA = ("municipality", "city", "town", "village", "suburb", "city_district", "hamlet")


def registrar_fuente(destino: Path) -> None:
    """Suma (o actualiza) la entrada «luz» en fuentes.json, con lo que dice luz.json."""
    d = json.loads((destino / "luz.json").read_text(encoding="utf-8"))
    ruta = destino / "fuentes.json"
    fuentes = json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else []
    entrada = {"id": "luz", "nombre": f"{d['fuente']} ({d['servicio']}, capa {d['capa_gibs']})",
               "leido": d["fecha_consulta"], "archivo": "luz.json",
               "registros": {"anio": d["anio"], "noches": len(d["fechas"]), "fecha_corte": d["fecha_corte"],
                             "certeza": d["certeza"], "licencia": d["licencia"], "limites": d["limites"]}}
    fuentes = [f for f in fuentes if f.get("id") != "luz"] + [entrada]
    ruta.write_text(json.dumps(fuentes, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def precargar(slug: str, anio: int) -> dict:
    destino = RAIZ / "data" / "lentes" / slug
    comuna = json.loads((destino / "resumen.json").read_text(encoding="utf-8"))["comuna"]
    comuna = {"Calera": "La Calera"}.get(comuna, comuna)  # como la nombra OpenStreetMap
    fechas = luz.fechas_del_anio(anio)
    with httpx.Client(headers=luz.UA, timeout=120, follow_redirects=True) as c:
        try:
            lim_comuna = luz.limite(c, f"{comuna}, Chile", COMUNA)
        except LookupError:  # Santiago: Nominatim clasifica la comuna (admin_level 8) como «neighbourhood»
            time.sleep(1.1)
            lim_comuna = luz.limite(c, f"{comuna}, Chile", COMUNA + ("neighbourhood",))
        time.sleep(1.1)  # Nominatim: una consulta por segundo como máximo
        lim_region = luz.limite(c, f"{lim_comuna['region']}, Chile", ("state",))
        paleta = luz.descargar_paleta(c)

        g = luz.rectangulo_lente(luz.caja(lim_comuna["geometria"]))
        print(f"{slug}: {comuna} · imagen {g['ancho']}×{g['alto']} px · {len(fechas)} noches de {anio}", flush=True)
        media, tope, noches = luz.promediar((luz.descargar_noche(c, g, f) for f in fechas), paleta)

        gr = luz.rectangulo_region(luz.caja(lim_region["geometria"]))
        print(f"  {lim_region['nombre']} · {gr['ancho']}×{gr['alto']} px (paso {gr['paso']:.4f}°)", flush=True)
        media_r, tope_r, _ = luz.promediar((luz.descargar_noche(c, gr, f) for f in fechas), paleta)
    if noches < len(fechas):
        print(f"  ojo: solo {noches} de {len(fechas)} noches traían datos")

    d = luz.armar(comuna=comuna, region=lim_region["nombre"], anio=anio, fechas=fechas, g=g, media=media, tope=tope,
                  dentro_comuna=luz.mascara(lim_comuna["geometria"], g),
                  resumen_region=luz.resumir(media_r, tope_r, luz.mascara(lim_region["geometria"], gr)),
                  paso_region=round(gr["paso"], 6),
                  osm={"comuna": f"OpenStreetMap, {lim_comuna['osm']}", "region": f"OpenStreetMap, {lim_region['osm']}"})
    png = luz.pintar(media)
    (destino / "luz.png").write_bytes(png)
    (destino / "luz.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    cm, rg = d["comuna"], d["region"]
    print(f"  comuna: media {cm['media']} · máx {cm['maxima']} · {cm['sobre_tope_pct']}% sobre el tope "
          f"({cm['pixeles']} px) | región: media {rg['media']} ({rg['pixeles']} px) | luz.png {len(png) / 1024:.0f} KB")
    return d


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("slugs", nargs="+", help="carpetas de lente, ej. mejillones calbuco")
    p.add_argument("--anio", type=int, default=date.today().year - 1, help="año a promediar (por defecto, el pasado)")
    p.add_argument("--sin-fuentes", action="store_true", help="no tocar fuentes.json")
    p.add_argument("--solo-fuentes", action="store_true", help="sin red: solo registrar luz.json en fuentes.json")
    args = p.parse_args()
    for slug in args.slugs:
        if not args.solo_fuentes:
            precargar(slug, args.anio)
        if not args.sin_fuentes:
            registrar_fuente(RAIZ / "data" / "lentes" / slug)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
