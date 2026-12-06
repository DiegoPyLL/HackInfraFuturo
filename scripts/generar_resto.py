"""Arma hif/lentes/comunas_resto.json: las comunas de Chile que no son capital ni Gran Santiago, por población.

    uv run --with shapely python scripts/generar_resto.py

- Nombre, región y población (Censo 2024): data/comunas/indice.json.
- Centro: el lugar poblado con el nombre de la comuna en OpenStreetMap (capa places del extracto de Geofabrik),
  dentro del límite comunal; si no lo encuentra, el
  punto interior del límite (data/comunas/limites/), que en comunas grandes puede caer lejos del pueblo.
- Id del SEIA: la lista de comunas que trae buscarProyecto.php (gratis, sin Firecrawl).
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

import httpx
from shapely.geometry import Point, shape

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


DEMO = {"estacion-central", "colina", "mejillones", "calbuco"}  # lentes de la demo, armadas a mano


def pueblos() -> list[tuple[str, str, float, float]]:
    """(nombre normalizado, clase, lat, lon) de los lugares poblados del extracto de Geofabrik (capa places)."""
    import struct
    sys.path.insert(0, str(RAIZ / "scripts"))
    import precargar_areas_verdes as av
    carpeta, capa = RAIZ / "data/geofabrik", "gis_osm_places_free_1"
    if not (carpeta / f"{capa}.shp").is_file():
        av.CAPAS = (capa,)
        (carpeta / "extracto.json").unlink(missing_ok=True)
        av.bajar_capas(carpeta)
    filas, shp, shx = av._capa(carpeta, capa)
    salida = []
    for i, f in enumerate(filas):
        if f.get("fclass") in ORDEN_PUEBLO and f.get("name"):
            pos = int.from_bytes(shx[100 + 8 * i:104 + 8 * i], "big") * 2
            x, y = struct.unpack("<2d", shp[pos + 12:pos + 28])
            salida.append((av.normal(f["name"]), f["fclass"], y, x))
    return salida


ORDEN_PUEBLO = ("city", "town", "village", "hamlet", "suburb", "locality")
# Comunas cuya cabecera no lleva el nombre de la comuna
CABECERA = {"natales": "Puerto Natales", "aysen": "Puerto Aysén", "cisnes": "Puerto Cisnes", "mostazal":
            "San Francisco de Mostazal", "mariquina": "San José de la Mariquina", "rio-claro": "Cumpeo",
            "olivar": "Olivar Alto", "saavedra": "Puerto Saavedra", "puyehue": "Entre Lagos", "tolten": "Nueva Toltén",
            "canela": "Canela Baja", "hualaihue": "Hornopirén", "san-juan-de-la-costa": "Puaucho",
            "alhue": "Villa Alhué", "ranquil": "Ñipas", "alto-biobio": "Ralco", "san-fabian": "San Fabián de Alico",
            "isla-de-pascua": "Hanga Roa", "rio-hurtado": "Samo Alto", "rio-ibanez": "Puerto Ingeniero Ibáñez",
            "cabo-de-hornos": "Puerto Williams", "guaitecas": "Melinka", "juan-fernandez": "San Juan Bautista",
            "general-lagos": "Visviri", "tortel": "Caleta Tortel", "primavera": "Cerro Sombrero",
            "laguna-blanca": "Villa Tehuelches", "san-gregorio": "Punta Delgada", "torres-del-paine": "Cerro Castillo",
            "timaukel": "Cameron"}


def centro_pueblo(lugares, comuna: str, limite) -> tuple[float, float] | None:
    """El lugar poblado con el nombre de la comuna dentro de su límite (el de mayor rango: ciudad > pueblo > aldea)."""
    import precargar_areas_verdes as av
    nombres = {av.normal(comuna), av.normal(av.NOMBRE_OSM.get(av.normal(comuna), comuna)),
               av.normal(CABECERA.get(clave(comuna), comuna))}
    hallados = [(ORDEN_PUEBLO.index(c), la, lo) for n, c, la, lo in lugares
                if n in nombres and limite.contains(Point(lo, la))]
    return (round(min(hallados)[1], 4), round(min(hallados)[2], 4)) if hallados else None


def ids_seia() -> dict[str, int]:
    t = httpx.get(BASE + "buscarProyecto.php", headers={"User-Agent": USER_AGENT}, timeout=60,
                  follow_redirects=True).text
    return {clave(n): int(i) for n, i in re.findall(r'NombreComuna:\s*"([^"]+)",\s*IdComuna:\s*"(\d+)"', t)}


def main() -> int:
    indice = json.loads((RAIZ / "data/comunas/indice.json").read_text(encoding="utf-8"))["comunas"]
    centros = {}
    for f in sorted((RAIZ / "data/comunas/limites").glob("*.geojson")):
        for feat in json.loads(f.read_text(encoding="utf-8"))["features"]:
            centros[feat["properties"]["cut"]] = shape(feat["geometry"])
    seia = ids_seia()
    if len(seia) < 300:  # el firewall del SEIA a veces devuelve una página de bloqueo: no pisar la tabla
        raise SystemExit(f"El SEIA devolvió {len(seia)} comunas: no se escribe nada (reintentar más tarde).")
    hechos = {c["cut"] for c in {**CAPITALES, **GRAN_SANTIAGO}.values()}
    resto, sin_seia = {}, []
    lugares = pueblos()
    for cut, c in sorted(indice.items(), key=lambda kv: -(kv[1].get("poblacion") or 0)):
        if cut in hechos:
            continue
        slug = clave(c["comuna"])
        if slug in DEMO:
            continue
        id_seia = seia.get(ALIAS_SEIA.get(slug, slug))
        if id_seia is None:
            sin_seia.append(c["comuna"])
            continue
        if cut not in centros:
            print("sin límite:", c["comuna"])
            continue
        region, sinca, dga = REGIONES[c["cut_reg"]]
        limite = centros[cut]
        p = limite.representative_point()
        lat, lon = centro_pueblo(lugares, c["comuna"], limite) or (round(p.y, 4), round(p.x, 4))
        resto[slug] = {"comuna": c["comuna"], "region": region, "seia": id_seia, "cut": cut, "sinca": sinca,
                       "dga": dga, "lat": lat, "lon": lon, "poblacion": int(c.get("poblacion") or 0)}
    salida = RAIZ / "hif/lentes/comunas_resto.json"
    salida.write_text(json.dumps(resto, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(resto)} comunas en {salida.relative_to(RAIZ)}; sin id SEIA: {sin_seia or 'ninguna'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
