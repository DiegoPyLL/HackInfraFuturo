"""Precarga las áreas protegidas oficiales del Ministerio del Medio Ambiente alrededor de una lente de Lo que viene.

    python scripts/precargar_areas_protegidas.py calbuco --centro -41.77,-73.13 --radio-km 30

Descarga del centro de descargas de la IDE del MMA (https://ide.mma.gob.cl/centro-de-descargas, sin clave) las
capas en shapefile WGS84, se queda con las que tocan el cuadrado de `--radio-km` alrededor de `--centro` y guarda
en data/lentes/<slug>/:

- areas_protegidas.geojson: una feature por área, con `tipo`, `nombre`, `lat`, `lon`, `certeza` y, si la lente
  tiene concesiones de acuicultura (scripts/precargar_acuicultura.py), cuántas quedan dentro o a menos de 2 km;
- fuentes_areas_protegidas.json: de dónde sale cada capa y cuántas áreas aportó (0 = «sin dato», no «no hay»).

`--zips CARPETA` reutiliza zips ya descargados (con el nombre que da el MMA, l_<n>_v1_<capa>.zip).
El lector de shapefile es propio (Python puro) para no sumar dependencias geográficas al proyecto.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import struct
import sys
import zipfile
from datetime import date
from pathlib import Path

import httpx

from precargar_acuicultura import geometria  # mismo directorio scripts/: ArcGIS ▶ GeoJSON con anillos Esri

RAIZ = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")

DESCARGAS = "https://ide.mma.gob.cl/centro-de-descargas/{}"
UA = {"User-Agent": "Mozilla/5.0 (HackInfraFuturo lo-que-viene)"}
# (id de descarga, tipo legible, capa). Las capas de SNASPE, parques y reservas nacionales pesan 20 a 90 MB: se suman
# con --con-snaspe cuando la lente es terrestre.
CAPAS = [
    (27, "Área marina costera protegida", "l_55_v1_areas_marinas_costeras_protegidas"),
    (24, "Parque marino", "l_34_v1_parques_marinos"),
    (25, "Reserva marina", "l_44_v1_reservas_marinas"),
    (57, "Santuario de la naturaleza", "l_47_v1_santuarios_de_la_naturaleza"),
    (58, "Sitio prioritario (Ley 19.300)", "l_48_v1_sitios_prioritarios_ley_n19300"),
    (19, "Humedal (inventario nacional)", "l_25_v1_localizacion_humedales"),
    (62, "Humedal urbano declarado (Ley 21.202)", "l_77_v1_humedales_urbanos_declarados"),
]
SNASPE = [(56, "SNASPE (parque, reserva o monumento nacional)", "l_x_v1_snaspe")]
CAMPOS_NOMBRE = ("NOMBRE_AP", "NOMBRE", "Nombre", "nombre", "NOM_SITIO", "NOMBRE_HUM")
CAMPOS_URL = ("URL_SIMBIO", "URL_FUENTE", "URL_RES_BC")
CERCA_KM = 2.0


# ---------- shapefile mínimo: .shp (puntos, líneas, polígonos; también Z/M) y .dbf ----------

def leer_shp(datos: bytes) -> list[dict | None]:
    """Geometrías en formato ArcGIS JSON ({"x","y"} o {"rings": [...]}) para reutilizar `geometria`."""
    salida, pos = [], 100
    while pos + 8 <= len(datos):
        largo = struct.unpack(">i", datos[pos + 4:pos + 8])[0] * 2
        rec = datos[pos + 8:pos + 8 + largo]
        pos += 8 + largo
        tipo = struct.unpack("<i", rec[:4])[0] if rec else 0
        if tipo in (1, 11, 21):
            x, y = struct.unpack("<2d", rec[4:20])
            salida.append({"x": x, "y": y})
        elif tipo in (3, 5, 13, 15, 23, 25):
            n_partes, n_puntos = struct.unpack("<2i", rec[36:44])
            partes = list(struct.unpack(f"<{n_partes}i", rec[44:44 + 4 * n_partes])) + [n_puntos]
            base = 44 + 4 * n_partes
            puntos = [list(struct.unpack("<2d", rec[base + 16 * i:base + 16 * i + 16])) for i in range(n_puntos)]
            salida.append({"rings": [puntos[partes[i]:partes[i + 1]] for i in range(n_partes)]})
        else:
            salida.append(None)
    return salida


def leer_dbf(datos: bytes, codificacion: str = "utf-8") -> list[dict]:
    n_reg, largo_cab, largo_reg = struct.unpack("<IHH", datos[4:12])
    campos, pos = [], 32
    while datos[pos] != 0x0D:
        nombre = datos[pos:pos + 11].split(b"\0")[0].decode("ascii", "replace")
        campos.append((nombre, chr(datos[pos + 11]), datos[pos + 16]))
        pos += 32
    filas = []
    for i in range(n_reg):
        reg = datos[largo_cab + i * largo_reg:largo_cab + (i + 1) * largo_reg]
        fila, p = {}, 1  # el primer byte marca registros borrados
        for nombre, tipo, ancho in campos:
            crudo = reg[p:p + ancho].decode(codificacion, "replace").strip()
            p += ancho
            if tipo in "NF" and crudo:
                try:
                    valor = float(crudo)
                    crudo = int(valor) if valor.is_integer() and "." not in crudo else valor
                except ValueError:
                    pass
            fila[nombre] = crudo
        filas.append(fila)
    return filas


def leer_zip(contenido: bytes) -> list[tuple[dict, dict | None]]:
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        nombres = z.namelist()
        def uno(ext: str) -> str:
            return next(n for n in nombres if n.lower().endswith(ext))
        cpg = next((n for n in nombres if n.lower().endswith(".cpg")), None)
        codificacion = z.read(cpg).decode().strip() if cpg else "latin-1"
        prj = z.read(uno(".prj")).decode("ascii", "replace")
        if not prj.startswith("GEOGCS"):
            raise ValueError(f"La capa no viene en coordenadas geográficas (WGS84): {prj[:60]}")
        return list(zip(leer_dbf(z.read(uno(".dbf")), codificacion), leer_shp(z.read(uno(".shp")))))


# ---------- geometría plana local (suficiente para distancias de pocos km) ----------

def _anillos(geo: dict) -> list[list]:
    if geo["type"] == "Polygon":
        return geo["coordinates"]
    if geo["type"] == "MultiPolygon":
        return [a for pol in geo["coordinates"] for a in pol]
    return []


def caja(geo: dict) -> tuple[float, float, float, float]:
    pts = [p for a in _anillos(geo) for p in a] or [geo["coordinates"]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def dentro(lon: float, lat: float, geo: dict) -> bool:
    """Par-impar sobre todos los anillos: los hoyos se descuentan solos."""
    c = False
    for anillo in _anillos(geo):
        for (x1, y1), (x2, y2) in zip(anillo, anillo[1:]):
            if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
                c = not c
    return c


def distancia_km(lon: float, lat: float, geo: dict) -> float:
    if geo["type"] == "Point":
        x, y = geo["coordinates"]
        return math.hypot((x - lon) * 111.32 * math.cos(math.radians(lat)), (y - lat) * 110.57)
    if dentro(lon, lat, geo):
        return 0.0
    kx, ky = 111.32 * math.cos(math.radians(lat)), 110.57
    mejor = math.inf
    for anillo in _anillos(geo):
        for (x1, y1), (x2, y2) in zip(anillo, anillo[1:]):
            ax, ay, bx, by = (x1 - lon) * kx, (y1 - lat) * ky, (x2 - lon) * kx, (y2 - lat) * ky
            dx, dy = bx - ax, by - ay
            t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
            mejor = min(mejor, math.hypot(ax + t * dx, ay + t * dy))
    return mejor


def nombre_de(atributos: dict) -> str:
    for campo in CAMPOS_NOMBRE:
        if atributos.get(campo):
            return str(atributos[campo])
    if atributos.get("ECOTIPO"):
        return f"Humedal sin nombre en el inventario ({atributos['ECOTIPO']})"
    if "ID_ORIG" in atributos:  # inventario nacional de humedales sin nombre ni ecotipo
        return "Humedal sin nombre en el inventario"
    return next((str(v) for k, v in atributos.items() if "NOM" in k.upper() and v), "sin nombre")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    ap.add_argument("--centro", required=True, help="lat,lon del centro de la lente")
    ap.add_argument("--radio-km", type=float, default=30)
    ap.add_argument("--zips", type=Path, help="carpeta con los zips del MMA ya descargados")
    ap.add_argument("--con-snaspe", action="store_true", help="suma SNASPE (86 MB)")
    args = ap.parse_args()

    lat0, lon0 = (float(v) for v in args.centro.split(","))
    dlat = args.radio_km / 110.57
    dlon = args.radio_km / (111.32 * math.cos(math.radians(lat0)))
    cuadro = (lon0 - dlon, lat0 - dlat, lon0 + dlon, lat0 + dlat)
    salida = RAIZ / "data" / "lentes" / args.slug
    salida.mkdir(parents=True, exist_ok=True)
    hoy = date.today().isoformat()

    concesiones = []
    archivo_conc = salida / "concesiones_acuicultura.geojson"
    if archivo_conc.exists():
        concesiones = [f["properties"] for f in json.loads(archivo_conc.read_text(encoding="utf-8"))["features"]
                       if f["properties"].get("lat") is not None]

    features, fuentes = [], []
    with httpx.Client(headers=UA, timeout=300, follow_redirects=True) as cliente:
        for id_descarga, tipo, capa in CAPAS + (SNASPE if args.con_snaspe else []):
            local = next(iter(args.zips.glob(f"{capa}*.zip")), None) if args.zips else None
            if local:
                contenido = local.read_bytes()
            else:
                r = cliente.get(DESCARGAS.format(id_descarga))
                r.raise_for_status()
                contenido = r.content
            n = 0
            for atributos, esri in leer_zip(contenido):
                geo, lat, lon = geometria(esri) if esri else (None, None, None)
                if not geo:
                    continue
                x1, y1, x2, y2 = caja(geo)
                if x2 < cuadro[0] or x1 > cuadro[2] or y2 < cuadro[1] or y1 > cuadro[3]:
                    continue
                al_centro = distancia_km(lon0, lat0, geo)
                if al_centro > args.radio_km:
                    continue
                atributos = {k: v for k, v in atributos.items() if not k.upper().startswith("GEOM")}
                props = {"tipo": tipo, "nombre": nombre_de(atributos), "lat": lat, "lon": lon, "certeza": "✔",
                         "distancia_al_centro_km": round(al_centro, 1),
                         "url": next((atributos[c] for c in CAMPOS_URL if atributos.get(c)), None),
                         "fuente": "MMA, IDE (centro de descargas)", "organismo": "Ministerio del Medio Ambiente",
                         "capa": capa, "fecha_consulta": hoy, "atributos": atributos}
                if concesiones:
                    dist = [(c, distancia_km(c["lon"], c["lat"], geo)) for c in concesiones]
                    cerca = [c for c, d in dist if d <= CERCA_KM]
                    props["concesiones_dentro"] = sum(1 for _, d in dist if d == 0)
                    props[f"concesiones_a_menos_de_{CERCA_KM:g}km"] = len(cerca)
                    props[f"salmonidos_a_menos_de_{CERCA_KM:g}km"] = sum(1 for c in cerca if c.get("salmonidos"))
                    # ≈: la concesión se mide desde su punto representativo, no desde su polígono
                    props["certeza_cruce"] = "≈"
                features.append({"type": "Feature", "geometry": geo, "properties": props})
                n += 1
            fuentes.append({"capa": capa, "tipo": tipo, "organismo": "Ministerio del Medio Ambiente",
                            "descarga": DESCARGAS.format(id_descarga), "areas_en_la_lente": n, "fecha_consulta": hoy,
                            **({"nota": "Sin áreas de esta capa en la lente: la ficha dice «sin dato» (?), no «no hay»."}
                               if n == 0 else {})})
            print(f"  {tipo}: {n}")

    (salida / "areas_protegidas.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False), encoding="utf-8")
    (salida / "fuentes_areas_protegidas.json").write_text(
        json.dumps({"centro": [lat0, lon0], "radio_km": args.radio_km, "capas": fuentes}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print(f"\n{salida.relative_to(RAIZ)}/areas_protegidas.geojson: {len(features)} áreas en {args.radio_km:g} km")
    clave = f"salmonidos_a_menos_de_{CERCA_KM:g}km"
    for f in sorted(features, key=lambda f: -f["properties"].get(clave, 0))[:8]:
        p = f["properties"]
        if p.get(clave):
            print(f"  {p['tipo']} · {p['nombre']} · {p[clave]} concesiones de salmón a menos de {CERCA_KM:g} km")


if __name__ == "__main__":
    main()
