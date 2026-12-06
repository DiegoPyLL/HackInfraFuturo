"""Arma el mapa base sin red de cada lente: tierra y mar, rutas principales y nombres de localidades (#72).

    uv run --with shapely python scripts/precargar_base_offline.py              # las tres lentes
    uv run --with shapely python scripts/precargar_base_offline.py calbuco      # solo una

Por qué: en el evento puede fallar el wifi, y el fondo del mapa (las teselas de OpenStreetMap) viene de internet.
La política de uso de tile.openstreetmap.org prohíbe descargar teselas en masa para usarlas sin conexión, así que
no se copian. En cambio, se piden a la API Overpass los datos de OpenStreetMap del área de cada lente (una consulta
por lente) y se guardan como GeoJSON en data/lentes/<slug>/base.geojson. Hoy lo leen los temas de agua: la caja de
búsqueda (hif/lentes/calidad_agua.py, scripts/precargar_territorio_sanitario.py) y si la comuna tiene costa
(hif/zona/temas/calidad_agua.py).

- Área: los proyectos de la lente a menos de 40 km de su centro (lo que encuadra el mapa) más un margen.
- Tierra: la costa (`natural=coastline`) parte el área en caras. En OpenStreetMap la costa deja la tierra a su
  izquierda, así que cada cara es tierra si su punto interior queda a la izquierda del tramo de costa más cercano.
  Sin costa en el área (Estación Central), todo es tierra.
- Datos © OpenStreetMap contribuidores, licencia ODbL: la atribución va en el archivo y en el mapa.
`shapely` solo se usa aquí (`uv run --with shapely`), para no sumarlo a uv.lock.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from datetime import date
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.lentes.capitales import PRECARGAS  # noqa: E402

OVERPASS = "https://overpass-api.de/api/interpreter"
UA = {"User-Agent": "HackInfraFuturo-lo-que-viene/1.0 (mapa base sin red de una demo; una consulta por lente)"}
ATRIBUCION = "© OpenStreetMap contribuidores (ODbL)"
RADIO_KM = 40          # el radio con que el mapa encuadraba la vista inicial de cada lente (#69)
MARGEN_GRADOS = 0.04   # ~4 km alrededor de los proyectos
SIMPLIFICAR = 0.00025  # ~25 m: suficiente para zoom 10 a 15 y deja archivos chicos
URBANA_KM = 20         # un área más chica que esto se trata como ciudad: suma calles terciarias y barrios
# Centro de cada lente precargada (data/lentes/<slug>/).
LENTES = {
    "estacion-central": {"lat": -33.4535, "lon": -70.6905},
    "mejillones": {"lat": -23.0910, "lon": -70.4114},
    "calbuco": {"lat": -41.7730, "lon": -73.1300},
    "colina": {"lat": -33.2900, "lon": -70.7000},
}
# Capitales regionales y Gran Santiago (hif/lentes/capitales.py, scripts/precargar_capitales.py): se piden por
# nombre; sin argumentos siguen corriendo solo las cuatro de arriba.
CENTROS = LENTES | {s: {"lat": c["lat"], "lon": c["lon"]} for s, c in PRECARGAS.items()}


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = math.pi / 180
    h = math.sin((lat2 - lat1) * r / 2) ** 2 + math.cos(lat1 * r) * math.cos(lat2 * r) * math.sin((lon2 - lon1) * r / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def area_de_la_lente(slug: str, centro: tuple[float, float]) -> tuple[float, float, float, float]:
    """(sur, oeste, norte, este) de los proyectos a menos de RADIO_KM del centro, con margen."""
    datos = json.loads((RAIZ / "data" / "lentes" / slug / "proyectos.geojson").read_text(encoding="utf-8"))
    puntos = []
    for f in datos["features"]:
        p, g = f.get("properties") or {}, f.get("geometry") or {}
        lat = p.get("lat", (g.get("coordinates") or [None, None])[1])
        lon = p.get("lon", (g.get("coordinates") or [None, None])[0])
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and km(*centro, lat, lon) <= RADIO_KM:
            puntos.append((lat, lon))
    if not puntos:
        puntos = [centro]
    lats, lons = [p[0] for p in puntos], [p[1] for p in puntos]
    return (min(lats) - MARGEN_GRADOS, min(lons) - MARGEN_GRADOS, max(lats) + MARGEN_GRADOS, max(lons) + MARGEN_GRADOS)


def es_urbana(area: tuple[float, float, float, float]) -> bool:
    s, o, n, e = area
    return km(s, o, n, e) < URBANA_KM


def consulta(area: tuple[float, float, float, float], urbana: bool) -> str:
    s, o, n, e = area
    caja = f"{s},{o},{n},{e}"
    rutas = "motorway|trunk|primary|secondary" + ("|tertiary" if urbana else "")
    lugares = "city|town|village" + ("|suburb" if urbana else "")  # sin neighbourhood: en ciudad son condominios y se enciman
    return (f'[out:json][timeout:120];('
            f'way["natural"="coastline"]({caja});'
            f'way["highway"~"^({rutas})$"]({caja});'
            f'node["place"~"^({lugares})$"]["name"]({caja});'
            f');out geom;')


def a_la_izquierda(punto: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> bool:
    """True si `punto` (lon, lat) queda a la izquierda del tramo a→b, mirando de a hacia b."""
    return (b[0] - a[0]) * (punto[1] - a[1]) - (b[1] - a[1]) * (punto[0] - a[0]) > 0


def tramo_mas_cercano(punto: tuple[float, float], lineas: list[list[tuple[float, float]]]):
    mejor, tramo = math.inf, None
    px, py = punto
    for linea in lineas:
        for a, b in zip(linea, linea[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - a[0]) * dx + (py - a[1]) * dy) / (dx * dx + dy * dy)))
            d = (a[0] + t * dx - px) ** 2 + (a[1] + t * dy - py) ** 2
            if d < mejor:
                mejor, tramo = d, (a, b)
    return tramo


def tierra(area, costas: list[list[tuple[float, float]]]):
    """Polígonos de tierra dentro del área. Sin costa, el área completa es tierra."""
    from shapely.geometry import LineString, box
    from shapely.ops import polygonize, unary_union

    s, o, n, e = area
    marco = box(o, s, e, n)
    if not costas:
        return [marco]
    recortes = [LineString(c).intersection(marco) for c in costas if len(c) >= 2]
    red = unary_union([r for r in recortes if not r.is_empty] + [marco.boundary])
    caras = list(polygonize(red))
    salida = []
    for cara in caras:
        p = cara.representative_point()
        tramo = tramo_mas_cercano((p.x, p.y), costas)
        if tramo and a_la_izquierda((p.x, p.y), *tramo):
            salida.append(cara)
    return salida


def pedir(q: str, servidor: str = OVERPASS) -> dict:
    for intento in range(3):
        r = httpx.post(servidor, data={"data": q}, headers=UA, timeout=180)
        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 504) and intento < 2:  # ocupado: esperar y reintentar, sin insistir de más
            time.sleep(20 * (intento + 1))
            continue
        r.raise_for_status()
    raise RuntimeError("Overpass no respondió")


def armar(slug: str, centro: tuple[float, float], servidor: str = OVERPASS) -> Path:
    from shapely.geometry import LineString, box, mapping

    area = area_de_la_lente(slug, centro)
    urbana = es_urbana(area)
    datos = pedir(consulta(area, urbana), servidor)
    costas, rutas, lugares = [], [], []
    for el in datos.get("elements", []):
        t = el.get("tags", {})
        if el["type"] == "way" and el.get("geometry"):
            linea = [(g["lon"], g["lat"]) for g in el["geometry"]]
            if t.get("natural") == "coastline":
                costas.append(linea)
            elif "highway" in t and len(linea) >= 2:
                rutas.append((t["highway"], t.get("ref") or t.get("name") or "", linea))
        elif el["type"] == "node" and t.get("name"):
            lugares.append((t["place"], t["name"], el["lon"], el["lat"]))

    features = []
    for pol in tierra(area, costas):
        features.append({"type": "Feature", "properties": {"tipo": "tierra"},
                         "geometry": mapping(pol.simplify(SIMPLIFICAR, preserve_topology=True))})
    marco = box(area[1], area[0], area[3], area[2])
    for clase, nombre, linea in rutas:
        # recortada al área: fuera de ella no hay tierra ni mar dibujados y la ruta quedaría suelta sobre el gris
        g = LineString(linea).intersection(marco).simplify(SIMPLIFICAR)
        if g.is_empty:
            continue
        features.append({"type": "Feature", "properties": {"tipo": "ruta", "clase": clase, "nombre": nombre},
                         "geometry": mapping(g)})
    for clase, nombre, lon, lat in lugares:
        features.append({"type": "Feature", "properties": {"tipo": "lugar", "clase": clase, "nombre": nombre},
                         "geometry": {"type": "Point", "coordinates": [lon, lat]}})

    s, o, n, e = area
    salida = {"type": "FeatureCollection", "bbox": [o, s, e, n], "atribucion": ATRIBUCION,
              "fuente": "OpenStreetMap vía API Overpass", "leido": date.today().isoformat(),
              "costa": bool(costas), "features": features}
    ruta = RAIZ / "data" / "lentes" / slug / "base.geojson"
    # 5 decimales (~1 m) bastan para un mapa base y achican el archivo
    texto = json.dumps(salida, ensure_ascii=False, separators=(",", ":"))
    texto = json.dumps(json.loads(texto, parse_float=lambda x: round(float(x), 5)), ensure_ascii=False, separators=(",", ":"))
    ruta.write_text(texto, encoding="utf-8")
    n_tierra = sum(1 for f in features if f["properties"]["tipo"] == "tierra")
    print(f"  {slug}: {'urbana' if urbana else 'costera'} · {n_tierra} polígonos de tierra · {len(rutas)} rutas · "
          f"{len(lugares)} lugares · {ruta.stat().st_size // 1024} KB → {ruta.relative_to(RAIZ)}")
    return ruta


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lentes", nargs="*", help="slugs (por defecto, todas las de LENTES)")
    ap.add_argument("--overpass", default=OVERPASS,
                    help="servidor Overpass (si el principal no responde, por ejemplo https://maps.mail.ru/osm/tools/overpass/api/interpreter)")
    args = ap.parse_args()
    for i, slug in enumerate(args.lentes or list(LENTES)):
        if slug not in CENTROS:
            sys.exit(f"Lente desconocida: {slug}. Hay: {', '.join(CENTROS)}")
        if i:
            time.sleep(5)  # Overpass es un servicio compartido: una consulta a la vez, con pausa
        armar(slug, (CENTROS[slug]["lat"], CENTROS[slug]["lon"]), args.overpass)


if __name__ == "__main__":
    main()
