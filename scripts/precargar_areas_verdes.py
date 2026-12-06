"""Precarga las plazas y parques de OpenStreetMap de una lente de Lo que viene, para la capa del globo (#113).

    uv run python scripts/precargar_areas_verdes.py estacion-central
    uv run python scripts/precargar_areas_verdes.py colina --fuentes         # además anota la fuente en fuentes.json
    uv run python scripts/precargar_areas_verdes.py calbuco --carpeta DIR    # con las capas ya bajadas en DIR

De dónde: el extracto de Chile de OpenStreetMap que publica Geofabrik en shapefile
(https://download.geofabrik.de/south-america/chile/; datos © OpenStreetMap contribuidores, licencia ODbL).
El zip pesa unos 730 MB: el script lee con HTTP Range solo dos capas, unos 50 MB, y las guarda en data/geofabrik/
(no se versiona) para no bajarlas de nuevo:

- `gis_osm_pois_a_free_1`: polígonos de interés. `park` es leisure=park y `playground` es leisure=playground.
  `leisure=garden` no viene en el extracto (muchos jardines son privados): quedan fuera.
- `gis_osm_adminareas_a_free_1`: el límite de la comuna (admin_level=8).

Por qué no la API Overpass: el 6-dic-2026 los servidores públicos respondían «at capacity» o no respondían, y su
política pide no usarlos para descargas automatizadas. El extracto de Geofabrik trae las mismas etiquetas de OSM.

Se queda con las plazas y parques cuyo centro cae dentro de la comuna, simplifica cada polígono (~3 m) y guarda
data/lentes/<slug>/areas_verdes.geojson. La fuente, la fecha del extracto, la fecha de consulta y la certeza van en
`metadata` del mismo archivo. Certeza ≈: OpenStreetMap lo mapean voluntarios; no es el catastro municipal ni el del
SIEDU, puede faltar o sobrar alguna plaza y no dice si es pública ni si tiene mantenimiento.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import re
import sys
import unicodedata
import zipfile
from datetime import date
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8")

from precargar_acuicultura import geometria  # noqa: E402  (ArcGIS/shapefile ▶ GeoJSON, anillos horarios = exterior)
from precargar_areas_protegidas import dentro, leer_dbf, leer_shp  # noqa: E402  (lector de shapefile propio)

ZIP = "https://download.geofabrik.de/south-america/chile/chile-latest-free.shp.zip"
PAGINA = "https://download.geofabrik.de/south-america/chile/"
FUENTE = "OpenStreetMap · plazas y parques (extracto de Chile de Geofabrik)"
LICENCIA = "© OpenStreetMap contribuidores, licencia ODbL"
UA = {"User-Agent": "HackInfraFuturo-lo-que-viene/1.0 (plazas y parques de una demo; lee dos capas por HTTP Range)"}
CAPAS = ("gis_osm_pois_a_free_1", "gis_osm_adminareas_a_free_1")
CLASES = {"park": "leisure=park", "playground": "leisure=playground"}
TOLERANCIA_M = 3.0   # simplificación de Douglas-Peucker: invisible en el globo y deja el archivo chico
DECIMALES = 6        # ~0,1 m


# ---------- descarga: solo las capas que hacen falta del zip remoto ----------

class _RangoHTTP(io.RawIOBase):
    """Archivo remoto de solo lectura con HTTP Range, para que zipfile lea el índice y dos capas sin bajar el resto."""

    def __init__(self, url: str):
        self.cliente = httpx.Client(headers=UA, timeout=180, follow_redirects=True)
        r = self.cliente.head(url)
        r.raise_for_status()
        self.url = str(r.url)  # Geofabrik redirige «latest» al archivo con fecha (chile-AAMMDD-free.shp.zip)
        if not self.url.endswith(".zip"):
            raise SystemExit(f"Geofabrik no entregó un zip: {url} lleva a {self.url}")
        self.largo = int(r.headers["content-length"])
        self.pos = 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, desplazamiento: int, desde: int = 0) -> int:
        self.pos = (desplazamiento if desde == 0 else self.pos + desplazamiento if desde == 1
                    else self.largo + desplazamiento)
        return self.pos

    def readinto(self, buffer) -> int:
        if self.pos >= self.largo or not len(buffer):
            return 0
        fin = min(self.pos + len(buffer), self.largo) - 1
        r = self.cliente.get(self.url, headers={"Range": f"bytes={self.pos}-{fin}"})
        r.raise_for_status()
        buffer[:len(r.content)] = r.content
        self.pos += len(r.content)
        return len(r.content)


def fecha_extracto(nombre: str) -> str:
    """«chile-261130-free.shp.zip» ▶ «2026-11-30»; "" si el nombre no trae fecha."""
    m = re.search(r"-(\d{2})(\d{2})(\d{2})-free", nombre)
    return f"20{m[1]}-{m[2]}-{m[3]}" if m else ""


def bajar_capas(carpeta: Path, url: str = ZIP) -> str:
    """Baja a `carpeta` las capas de CAPAS (si no están) y devuelve la fecha del extracto."""
    carpeta.mkdir(parents=True, exist_ok=True)
    registro = carpeta / "extracto.json"
    if all((carpeta / f"{c}.{e}").is_file() for c in CAPAS for e in ("shp", "shx", "dbf")) and registro.is_file():
        return json.loads(registro.read_text(encoding="utf-8"))["fecha"]
    remoto = _RangoHTTP(url)
    with zipfile.ZipFile(io.BufferedReader(remoto, buffer_size=1 << 20)) as z:
        for info in z.infolist():
            if info.filename.rsplit(".", 1)[0] in CAPAS:
                print(f"  {info.filename} ({info.compress_size / 1e6:.1f} MB)")
                (carpeta / info.filename).write_bytes(z.read(info))
    fecha = fecha_extracto(remoto.url)
    registro.write_text(json.dumps({"url": remoto.url, "fecha": fecha}, ensure_ascii=False), encoding="utf-8")
    return fecha


# ---------- shapefile por índice (.shx): solo los registros que se usan ----------

def registro(shp: bytes, shx: bytes, i: int) -> dict | None:
    """El registro `i` del .shp en formato ArcGIS JSON, leyendo su posición en el .shx."""
    desplazamiento = int.from_bytes(shx[100 + 8 * i:104 + 8 * i], "big") * 2
    largo = int.from_bytes(shx[104 + 8 * i:108 + 8 * i], "big") * 2
    return leer_shp(b"\0" * 100 + shp[desplazamiento:desplazamiento + 8 + largo])[0]


def _capa(carpeta: Path, nombre: str) -> tuple[list[dict], bytes, bytes]:
    cpg = carpeta / f"{nombre}.cpg"
    codificacion = cpg.read_text().strip() if cpg.is_file() else "utf-8"
    return (leer_dbf((carpeta / f"{nombre}.dbf").read_bytes(), codificacion),
            (carpeta / f"{nombre}.shp").read_bytes(), (carpeta / f"{nombre}.shx").read_bytes())


def normal(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", str(texto).lower()) if not unicodedata.combining(c)).strip()


# ---------- geometría plana local (suficiente para plazas de cientos de metros) ----------

def _plano(anillo: list, lat0: float) -> list[tuple[float, float]]:
    kx = 111_320.0 * math.cos(math.radians(lat0))
    return [(x * kx, y * 110_540.0) for x, y in anillo]


def _area_anillo(puntos: list[tuple[float, float]]) -> float:
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(puntos, puntos[1:]))) / 2


def superficie_m2(geo: dict) -> float:
    """Superficie del polígono en m² (exterior menos hoyos), en una proyección plana local."""
    poligonos = [geo["coordinates"]] if geo["type"] == "Polygon" else geo["coordinates"]
    lat0 = poligonos[0][0][0][1]
    return sum(_area_anillo(_plano(p[0], lat0)) - sum(_area_anillo(_plano(h, lat0)) for h in p[1:]) for p in poligonos)


def _douglas_peucker(puntos: list[tuple[float, float]], tol: float) -> list[int]:
    """Índices de los puntos que quedan (siempre el primero y el último)."""
    quedan, pila = {0, len(puntos) - 1}, [(0, len(puntos) - 1)]
    while pila:
        a, b = pila.pop()
        (ax, ay), (bx, by) = puntos[a], puntos[b]
        dx, dy = bx - ax, by - ay
        largo = math.hypot(dx, dy)
        lejos, idx = 0.0, None
        for i in range(a + 1, b):
            px, py = puntos[i]
            d = abs(dy * (px - ax) - dx * (py - ay)) / largo if largo else math.hypot(px - ax, py - ay)
            if d > lejos:
                lejos, idx = d, i
        if idx is not None and lejos > tol:
            quedan.add(idx)
            pila += [(a, idx), (idx, b)]
    return sorted(quedan)


def simplificar(geo: dict, tol_m: float = TOLERANCIA_M) -> dict:
    """Douglas-Peucker por anillo en metros; un anillo que quedaría con menos de 4 puntos se deja como estaba."""
    poligonos = [geo["coordinates"]] if geo["type"] == "Polygon" else geo["coordinates"]
    lat0 = poligonos[0][0][0][1]
    salida = []
    for pol in poligonos:
        anillos = []
        for anillo in pol:
            idx = _douglas_peucker(_plano(anillo, lat0), tol_m)
            elegido = [anillo[i] for i in idx] if len(idx) >= 4 else anillo
            anillos.append([[round(x, DECIMALES), round(y, DECIMALES)] for x, y in elegido])
        salida.append(anillos)
    return {"type": "Polygon", "coordinates": salida[0]} if geo["type"] == "Polygon" else \
        {"type": "MultiPolygon", "coordinates": salida}


def centro(geo: dict) -> tuple[float, float]:
    """(lat, lon): promedio del anillo exterior del polígono más grande (sin repetir el punto de cierre)."""
    poligonos = [geo["coordinates"]] if geo["type"] == "Polygon" else geo["coordinates"]
    exterior = max((p[0] for p in poligonos), key=lambda a: _area_anillo(_plano(a, a[0][1])))[:-1] or poligonos[0][0]
    return sum(p[1] for p in exterior) / len(exterior), sum(p[0] for p in exterior) / len(exterior)


# ---------- armar la precarga ----------

# Nombre de la comuna (INE) ▶ como la escribe OpenStreetMap, cuando no coinciden
NOMBRE_OSM = {"calera": "La Calera", "san vicente": "San Vicente de Tagua Tagua", "llaillay": "Llay-Llay",
              "marchihue": "Marchigüe", "trehuaco": "Treguaco", "o'higgins": "O’Higgins"}


def limite_comuna(carpeta: Path, comuna: str) -> tuple[dict, str]:
    """(GeoJSON del límite comunal, osm_id) desde adminareas (admin_level=8)."""
    filas, shp, shx = _capa(carpeta, "gis_osm_adminareas_a_free_1")
    buscada = normal(NOMBRE_OSM.get(normal(comuna), comuna))
    for i, f in enumerate(filas):
        if f.get("fclass") == "admin_level8" and normal(f.get("name")) == buscada:
            geo, _, _ = geometria(registro(shp, shx, i))
            if geo:
                return geo, str(f.get("osm_id"))
    raise SystemExit(f"OpenStreetMap no trae el límite de la comuna «{comuna}» (admin_level=8) en el extracto.")


def plazas_y_parques(carpeta: Path, limite: dict) -> list[dict]:
    """Features compactas (osm_id, nombre, clase, m², lat, lon) de las plazas y parques con centro en la comuna."""
    filas, shp, shx = _capa(carpeta, "gis_osm_pois_a_free_1")
    poligonos = [limite["coordinates"]] if limite["type"] == "Polygon" else limite["coordinates"]
    xs = [x for pol in poligonos for x, _ in pol[0]]
    ys = [y for pol in poligonos for _, y in pol[0]]
    caja = (min(xs), min(ys), max(xs), max(ys))
    salida = []
    for i, f in enumerate(filas):
        if f.get("fclass") not in CLASES:
            continue
        geo, _, _ = geometria(registro(shp, shx, i))
        if not geo:
            continue
        lat, lon = centro(geo)
        if not (caja[0] <= lon <= caja[2] and caja[1] <= lat <= caja[3]) or not dentro(lon, lat, limite):
            continue
        salida.append({"type": "Feature", "geometry": simplificar(geo),
                       "properties": {"osm_id": str(f.get("osm_id")), "nombre": f.get("name") or "",
                                      "clase": f["fclass"], "superficie_m2": round(superficie_m2(geo)),
                                      "lat": round(lat, DECIMALES), "lon": round(lon, DECIMALES)}})
    salida.sort(key=lambda x: -x["properties"]["superficie_m2"])
    return salida


def armar(slug: str, carpeta: Path, fecha: str, url_extracto: str = "", hoy: str = "") -> dict:
    resumen = json.loads((RAIZ / "data" / "lentes" / slug / "resumen.json").read_text(encoding="utf-8"))
    comuna = resumen.get("comuna") or slug
    limite, osm_comuna = limite_comuna(carpeta, comuna)
    feats = plazas_y_parques(carpeta, limite)
    por_clase = {c: sum(1 for f in feats if f["properties"]["clase"] == c) for c in CLASES}
    return {"type": "FeatureCollection", "metadata": {
        "fuente": FUENTE, "url": PAGINA, "archivo": url_extracto or ZIP, "licencia": LICENCIA,
        "fecha_corte": fecha, "fecha_consulta": hoy or date.today().isoformat(), "certeza": "aproximado",
        "comuna": comuna, "limite_osm": f"https://www.openstreetmap.org/relation/{osm_comuna}",
        "etiquetas": CLASES, "total": len(feats), "por_clase": por_clase,
        "superficie_m2": sum(f["properties"]["superficie_m2"] for f in feats), "simplificacion_m": TOLERANCIA_M,
        "nota": "Mapeado por voluntarios de OpenStreetMap: puede faltar o sobrar alguna plaza y no dice si es "
                "pública ni si tiene mantenimiento. No es el catastro municipal ni el del SIEDU. leisure=garden no "
                "viene en el extracto de Geofabrik. Se cuentan las áreas con su centro dentro de la comuna."},
        "features": feats}


def anotar_fuente(slug: str, datos: dict) -> None:
    """Suma (o reemplaza) la entrada «areas_verdes» en data/lentes/<slug>/fuentes.json."""
    ruta = RAIZ / "data" / "lentes" / slug / "fuentes.json"
    original = ruta.read_text(encoding="utf-8")
    fuentes = [f for f in json.loads(original) if f.get("id") != "areas_verdes"]
    m = datos["metadata"]
    fuentes.append({"id": "areas_verdes", "nombre": f"{FUENTE} ({PAGINA})", "leido": m["fecha_consulta"],
                    "archivo": "areas_verdes.geojson", "registros": m["total"], "fecha_corte": m["fecha_corte"],
                    "certeza": "≈"})
    fin = "\n" if original.endswith("\n") else ""  # respeta el final del archivo, para no ensuciar el diff
    ruta.write_text(json.dumps(fuentes, ensure_ascii=False, indent=1) + fin, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("slugs", nargs="+", help="lentes de data/lentes/ (estacion-central, mejillones, calbuco, colina)")
    ap.add_argument("--carpeta", type=Path, default=RAIZ / "data" / "geofabrik",
                    help="dónde quedan las capas del extracto (se reutilizan)")
    ap.add_argument("--fuentes", action="store_true", help="anota la fuente en data/lentes/<slug>/fuentes.json")
    args = ap.parse_args()
    print(f"Extracto de OpenStreetMap (Geofabrik) en {args.carpeta}")
    fecha = bajar_capas(args.carpeta)
    registro_extracto = json.loads((args.carpeta / "extracto.json").read_text(encoding="utf-8"))
    for slug in args.slugs:
        datos = armar(slug, args.carpeta, fecha, registro_extracto.get("url", ""))
        ruta = RAIZ / "data" / "lentes" / slug / "areas_verdes.geojson"
        ruta.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        m = datos["metadata"]
        print(f"{slug}: {m['total']} áreas ({m['por_clase']}), {m['superficie_m2']:,} m² · "
              f"{ruta.stat().st_size / 1024:.0f} KB · extracto del {fecha}")
        if args.fuentes:
            anotar_fuente(slug, datos)


if __name__ == "__main__":
    main()
