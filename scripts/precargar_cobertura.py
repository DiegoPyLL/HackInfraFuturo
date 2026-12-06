"""Precarga la cobertura móvil 4G y 5G que declaran las operadoras ante SUBTEL, recortada a la comuna de cada lente (#111).

    uv run --with shapely python scripts/precargar_cobertura.py                # las lentes precargadas
    uv run --with shapely python scripts/precargar_cobertura.py mejillones     # solo una

Escribe data/lentes/<slug>/cobertura_movil.geojson, que lee hif/zona/temas/cobertura_movil.py (sin red).

De dónde sale:
- El visor «Coberturas Operadoras Móviles» de SUBTEL (ArcGIS Enterprise en licancabur.subtel.gob.cl) dibuja una capa
  por operador y tecnología: Claro_4G, Entel_5G, Movistar_4G, Wom_5G... Cada capa es un MapServer público con
  consulta (`query`, f=geojson). Lo que se probó:
  * consulta por rectángulo (geometry=envelope, esriSpatialRelIntersects): responde, pero cada capa tiene UN solo
    polígono para todo Chile y el servicio no lo recorta: devuelve el polígono nacional completo (~34 MB).
  * `quantizationParameters` con `extent` (modo view): generaliza, pero tampoco recorta.
  Por eso se baja una vez cada capa nacional, generalizada en el servidor (`maxAllowableOffset`, ~50 m), y se recorta
  aquí a la comuna con shapely. El límite comunal sale del mismo servidor (DPA_2019).
- Presencia en el centro de la comuna: se le pregunta al servicio con un punto (sin generalizar).
- Fecha: SUBTEL no publica la fecha de corte de cada declaración. Se guarda la fecha de modificación del ítem de cada
  servicio en el portal de SUBTEL y se dice así.
- Es cobertura DECLARADA por las operadoras, no medida: certeza ≈. Nunca «señal garantizada».
- El Registro Nacional de Conectividad (rnc.subtel.gob.cl) tiene captcha: no se automatiza, solo se enlaza.
- Solo se lee (query). `shapely` solo se usa aquí (`uv run --with shapely`), para no sumarlo a uv.lock.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.lentes.capitales import PRECARGAS  # noqa: E402

SERVIDOR = "https://licancabur.subtel.gob.cl/server/rest/services"
PORTAL = "https://licancabur.subtel.gob.cl/portal/sharing/rest/content/items"
VISOR = ("https://licancabur.subtel.gob.cl/portal/apps/webappviewer/index.html"
         "?id=a37e8753e4c149b39e6d1cab8379e9d5&locale=es")
RNC = "https://rnc.subtel.gob.cl"
UA = {"User-Agent": "HackInfraFuturo-lo-que-viene/1.0 (precarga de una demo; una consulta por capa)"}

OPERADORES = {"Claro": "Claro", "Entel": "Entel", "Movistar": "Movistar", "WOM": "Wom"}  # nombre → prefijo del servicio
TECNOLOGIAS = ("4G", "5G")
# Código único territorial de las comunas de las lentes (DPA_2019 de SUBTEL); otra comuna se busca por nombre.
CUT = {"estacion-central": "13106", "mejillones": "02102", "calbuco": "10102", "colina": "13301"}
CUT |= {s: c["cut"] for s, c in PRECARGAS.items()}  # capitales y Gran Santiago (hif/lentes/capitales.py)
GENERALIZAR = 0.0005   # ~50 m: lo que el servidor simplifica al entregar la capa nacional
SIMPLIFICAR = 0.0005   # ~50 m: lo que se simplifica aquí, ya recortado; deja archivos chicos y alcanza para el globo
MIN_PARTE = 2e-5       # ~0,2 km²: islotes de cobertura más chicos que esto no se guardan (sí cuentan en el %)
MIN_HUECO = 2e-5       # ~0,2 km²: huecos más chicos que esto se rellenan al dibujar


def pedir(url: str, **params) -> dict:
    """GET con reintentos. ArcGIS responde 200 con {"error": ...} cuando falla: eso también es error."""
    for intento in range(3):
        try:
            r = httpx.get(url, params=params, headers=UA, timeout=300)
            r.raise_for_status()
            datos = r.json()
            if "error" in datos:
                raise RuntimeError(f"{url}: {datos['error']}")
            return datos
        except (httpx.HTTPError, RuntimeError):
            if intento == 2:
                raise
            time.sleep(10 * (intento + 1))
    raise RuntimeError(url)


def servicio(operador: str, tecnologia: str) -> str:
    return f"{SERVIDOR}/{OPERADORES[operador]}_{tecnologia}/MapServer"


def publicado(operador: str, tecnologia: str) -> str:
    """Fecha (ISO) de la última modificación del ítem del servicio en el portal de SUBTEL."""
    item = pedir(servicio(operador, tecnologia), f="json").get("serviceItemId")
    ms = pedir(f"{PORTAL}/{item}", f="json")["modified"]
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date().isoformat()


def limite_comunal(slug: str, comuna: str) -> dict:
    """La comuna en DPA_2019 (SUBTEL): {cut, comuna, region, geometry}."""
    donde = f"cut_com = '{CUT[slug]}'" if slug in CUT else f"comuna = '{comuna.replace(chr(39), '')}'"
    datos = pedir(f"{SERVIDOR}/DPA_2019/MapServer/0/query", where=donde, outFields="cut_com,comuna,region",
                  outSR=4326, returnGeometry="true", geometryPrecision=5, f="geojson")
    if not datos.get("features"):
        raise SystemExit(f"No encontré la comuna {comuna} ({donde}) en DPA_2019.")
    f = datos["features"][0]
    p = f["properties"]
    return {"cut": p["cut_com"], "comuna": p["comuna"], "region": p["region"], "geometry": f["geometry"]}


CACHE = RAIZ / "data" / "cache" / "subtel_cobertura"
CACHE_HORAS = 12  # la capa nacional es la misma para toda comuna: una precarga de muchas lentes la baja una vez


def nacional_en_cache(operador: str, tecnologia: str) -> tuple[list, str, bool]:
    """(polígonos, fecha de publicación, ¿se bajó?) de la capa nacional, reusando la copia de data/cache/ si tiene
    menos de CACHE_HORAS. Cada comuna corre en un proceso aparte, así que la copia en memoria no alcanza."""
    ruta = CACHE / f"{operador}_{tecnologia}.json"
    if ruta.is_file() and time.time() - ruta.stat().st_mtime < CACHE_HORAS * 3600:
        d = json.loads(ruta.read_text(encoding="utf-8"))
        return d["poligonos"], d["fecha"], False
    poligonos, fecha = cobertura_nacional(operador, tecnologia), publicado(operador, tecnologia)
    CACHE.mkdir(parents=True, exist_ok=True)
    parcial = ruta.with_suffix(".parcial")  # otro proceso nunca lee una copia a medias
    parcial.write_text(json.dumps({"poligonos": poligonos, "fecha": fecha}), encoding="utf-8")
    parcial.replace(ruta)
    return poligonos, fecha, True


def cobertura_nacional(operador: str, tecnologia: str) -> list:
    """Los polígonos (coordenadas GeoJSON) de la capa nacional, generalizados en el servidor."""
    datos = pedir(f"{servicio(operador, tecnologia)}/0/query", where="1=1", outFields="objectid", outSR=4326,
                  returnGeometry="true", maxAllowableOffset=GENERALIZAR, geometryPrecision=5, f="geojson")
    poligonos = []
    for f in datos.get("features") or []:
        g = f.get("geometry") or {}
        poligonos += g["coordinates"] if g.get("type") == "MultiPolygon" else [g["coordinates"]] if g else []
    return poligonos


def en_punto(operador: str, tecnologia: str, lat: float, lon: float) -> bool:
    """¿El polígono declarado (sin generalizar) cubre el punto? Lo responde el servicio de SUBTEL."""
    datos = pedir(f"{servicio(operador, tecnologia)}/0/query", geometry=f"{lon},{lat}",
                  geometryType="esriGeometryPoint", inSR=4326, spatialRel="esriSpatialRelIntersects",
                  returnCountOnly="true", f="json")
    return (datos.get("count") or 0) > 0


def caja(anillo: list) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in anillo], [p[1] for p in anillo]
    return min(xs), min(ys), max(xs), max(ys)


def se_tocan(a: tuple, b: tuple) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def recortar(poligonos: list, limite):
    """La parte de la cobertura nacional que cae en la comuna (shapely), y su fracción de la superficie comunal."""
    from shapely.geometry import shape
    from shapely.validation import make_valid

    marco = limite.bounds
    cerca = [p for p in poligonos if p and se_tocan(caja(p[0]), marco)]  # filtro barato antes de armar geometrías
    if not cerca:
        return None, 0.0
    cobertura = make_valid(shape({"type": "MultiPolygon", "coordinates": cerca}))
    dentro = make_valid(cobertura.intersection(limite))
    # la razón de áreas en grados vale dentro de una comuna: la deformación es casi la misma en toda ella
    return dentro, (dentro.area / limite.area if limite.area else 0.0)


def para_dibujar(geometria):
    """Sin islotes ni huecos diminutos, simplificada: lo que el globo dibuja sin trabarse."""
    from shapely.geometry import MultiPolygon, Polygon

    partes = getattr(geometria, "geoms", [geometria])
    limpias = []
    for p in partes:
        if not isinstance(p, Polygon) or p.area < MIN_PARTE:
            continue
        huecos = [h for h in p.interiors if Polygon(h).area >= MIN_HUECO]
        s = Polygon(p.exterior, huecos).simplify(SIMPLIFICAR, preserve_topology=True)
        if not s.is_empty and s.area >= MIN_PARTE:
            limpias += list(getattr(s, "geoms", [s]))
    return MultiPolygon(limpias) if limpias else None


def redondear(geometria: dict, decimales: int = 5) -> dict:
    texto = json.dumps(geometria)
    return json.loads(texto, parse_float=lambda x: round(float(x), decimales))


def armar(slug: str, nacionales: dict, fechas: dict) -> Path:
    from shapely.geometry import mapping, shape
    from shapely.validation import make_valid

    resumen = json.loads((RAIZ / "data" / "lentes" / slug / "resumen.json").read_text(encoding="utf-8"))
    lat, lon = resumen["centroide"]
    comuna = limite_comunal(slug, resumen.get("comuna") or slug)
    limite = make_valid(shape(comuna["geometry"]))
    features, por_tecnologia = [], {}
    for tecnologia in TECNOLOGIAS:
        por_tecnologia[tecnologia] = {}
        for operador in OPERADORES:
            dentro, fraccion = recortar(nacionales[operador, tecnologia], limite)
            centro = en_punto(operador, tecnologia, lat, lon)
            pct = round(fraccion * 100, 1)
            por_tecnologia[tecnologia][operador] = {"pct_comuna": pct, "en_centro": centro}
            dibujo = para_dibujar(dentro) if dentro is not None and not dentro.is_empty else None
            if dibujo is None:
                continue
            features.append({"type": "Feature", "geometry": redondear(mapping(dibujo)),
                             "properties": {"operador": operador, "tecnologia": tecnologia, "pct_comuna": pct,
                                            "en_centro": centro, "publicado": fechas[operador, tecnologia],
                                            "servicio": servicio(operador, tecnologia)}})
            time.sleep(1)
    salida = {
        "type": "FeatureCollection",
        "fuente": "SUBTEL · Coberturas Operadoras Móviles (visor ArcGIS)",
        "url": VISOR,
        "responsable": "Subsecretaría de Telecomunicaciones (SUBTEL)",
        "servidor": SERVIDOR,
        "fecha_corte": max(fechas.values()),
        "nota_fecha": "SUBTEL no publica la fecha de corte de cada declaración: es la fecha de modificación de los "
                      "servicios en su portal (ítems ArcGIS).",
        "leido": date.today().isoformat(),
        "certeza": "aproximado",
        "que_es": "Cobertura declarada por cada operadora ante SUBTEL, no medida. No es señal garantizada.",
        "metodo": f"Capa nacional generalizada en el servidor (maxAllowableOffset {GENERALIZAR}°, ~50 m), recortada "
                  f"al límite comunal DPA_2019 de SUBTEL y simplificada ({SIMPLIFICAR}°). El % de la comuna se "
                  f"calcula antes de simplificar; «en_centro» lo responde el servicio con un punto, sin generalizar.",
        "consulta_direccion": RNC,
        "comuna": comuna["comuna"], "cut": comuna["cut"], "region": comuna["region"],
        "centro": {"lat": lat, "lon": lon, "origen": "centroide de la precarga (resumen.json)"},
        "limite": redondear(mapping(limite.simplify(SIMPLIFICAR, preserve_topology=True))),
        "tecnologias": list(TECNOLOGIAS),
        "resumen": por_tecnologia,
        "features": features,
    }
    ruta = RAIZ / "data" / "lentes" / slug / "cobertura_movil.geojson"
    ruta.write_text(json.dumps(salida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    lineas = [f"{t}: " + ", ".join(f"{o} {v['pct_comuna']}%{' (centro)' if v['en_centro'] else ''}"
                                   for o, v in por_tecnologia[t].items()) for t in TECNOLOGIAS]
    print(f"  {slug} ({comuna['comuna']}): {len(features)} polígonos · {ruta.stat().st_size // 1024} KB")
    for linea in lineas:
        print(f"    {linea}")
    return ruta


def main() -> None:
    from hif.zona.lentes import LENTE_DE_PRECARGA

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lentes", nargs="*", help="slugs de data/lentes/ (por defecto, las lentes precargadas)")
    args = ap.parse_args()
    slugs = args.lentes or list(LENTE_DE_PRECARGA)
    for slug in slugs:
        if not (RAIZ / "data" / "lentes" / slug / "resumen.json").is_file():
            sys.exit(f"Lente sin precarga: {slug} (falta data/lentes/{slug}/resumen.json)")
    nacionales, fechas = {}, {}
    for tecnologia in TECNOLOGIAS:  # cada capa nacional se baja una sola vez para todas las lentes
        for operador in OPERADORES:
            print(f"Bajando {OPERADORES[operador]}_{tecnologia} (polígono nacional)…", flush=True)
            poligonos, fecha, bajada = nacional_en_cache(operador, tecnologia)
            nacionales[operador, tecnologia], fechas[operador, tecnologia] = poligonos, fecha
            if bajada:
                time.sleep(2)  # servicio público compartido: una capa a la vez, con pausa
    for slug in slugs:
        armar(slug, nacionales, fechas)


if __name__ == "__main__":
    main()
