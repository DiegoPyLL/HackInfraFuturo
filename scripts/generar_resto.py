"""Arma hif/lentes/comunas_resto.json: las comunas de Chile que no son capital ni Gran Santiago, por población.

    uv run --with shapely python scripts/generar_resto.py

- Nombre, región y población (Censo 2024): data/comunas/indice.json.
- Centro: punto interior del límite comunal (data/comunas/limites/), no la plaza de armas.
- Id del SEIA: la lista de comunas que trae buscarProyecto.php (gratis, sin Firecrawl).
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

import httpx
from shapely.geometry import shape

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.lentes.capitales import CAPITALES, GRAN_SANTIAGO  # noqa: E402
from hif.lentes.seia import BASE, USER_AGENT  # noqa: E402

# cut_reg ▶ (nombre corto, SINCA, DGA), como en hif/lentes/capitales.py
REGIONES = {
    "01": ("Tarapacá", "I", "I"), "02": ("Antofagasta", "II", "II"), "03": ("Atacama", "III", "III"),
    "04": ("Coquimbo", "IV", "IV"), "05": ("Valparaíso", "V", "V"), "06": ("O'Higgins", "VI", "VI"),
    "07": ("Maule", "VII", "VII"), "08": ("Biobío", "VIII", "VIII"), "09": ("La Araucanía", "IX", "IX"),
    "10": ("Los Lagos", "X", "X"), "11": ("Aysén", "XI", "XI"), "12": ("Magallanes", "XII", "XII"),
    "13": ("Metropolitana", "M", "XIII"), "14": ("Los Ríos", "XIV", "XIV"), "15": ("Arica y Parinacota", "XV", "XV"),
    "16": ("Ñuble", "XVI", "XVI"),
}


# INE ▶ como lo escribe el SEIA
ALIAS_SEIA = {"trehuaco": "treguaco", "paihuano": "paiguano"}


def clave(nombre: str) -> str:
    s = unicodedata.normalize("NFKD", nombre.replace("'", "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def ids_seia() -> dict[str, int]:
    t = httpx.get(BASE + "buscarProyecto.php", headers={"User-Agent": USER_AGENT}, timeout=60,
                  follow_redirects=True).text
    return {clave(n): int(i) for n, i in re.findall(r'NombreComuna:\s*"([^"]+)",\s*IdComuna:\s*"(\d+)"', t)}


def main() -> int:
    indice = json.loads((RAIZ / "data/comunas/indice.json").read_text(encoding="utf-8"))["comunas"]
    centros = {}
    for f in sorted((RAIZ / "data/comunas/limites").glob("*.geojson")):
        for feat in json.loads(f.read_text(encoding="utf-8"))["features"]:
            p = shape(feat["geometry"]).representative_point()
            centros[feat["properties"]["cut"]] = (round(p.y, 4), round(p.x, 4))
    seia = ids_seia()
    hechos = {c["cut"] for c in {**CAPITALES, **GRAN_SANTIAGO}.values()}
    resto, sin_seia = {}, []
    for cut, c in sorted(indice.items(), key=lambda kv: -(kv[1].get("poblacion") or 0)):
        if cut in hechos:
            continue
        slug = clave(c["comuna"])
        if (RAIZ / "data/lentes" / slug).exists():  # lentes de la demo (Estación Central, Colina, Mejillones, Calbuco)
            continue
        id_seia = seia.get(ALIAS_SEIA.get(slug, slug))
        if id_seia is None:
            sin_seia.append(c["comuna"])
            continue
        if cut not in centros:
            print("sin límite:", c["comuna"])
            continue
        region, sinca, dga = REGIONES[c["cut_reg"]]
        lat, lon = centros[cut]
        resto[slug] = {"comuna": c["comuna"], "region": region, "seia": id_seia, "cut": cut, "sinca": sinca,
                       "dga": dga, "lat": lat, "lon": lon, "poblacion": int(c.get("poblacion") or 0)}
    salida = RAIZ / "hif/lentes/comunas_resto.json"
    salida.write_text(json.dumps(resto, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(resto)} comunas en {salida.relative_to(RAIZ)}; sin id SEIA: {sin_seia or 'ninguna'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
