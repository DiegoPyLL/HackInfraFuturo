"""Capa Cielo (#39): Sentinel-2 en vivo desde Earth Search (STAC + COG en AWS Open Data, sin cuenta).

Necesita el extra opcional `cielo` (pystac-client, rasterio): `uv sync --extra cielo`.

Por cada momento (antes, después) busca escenas en su ventana de fechas, mide con la banda SCL cuánta nube o sombra
cae **dentro del polígono** y se queda con la más despejada. Lee solo la ventana del polígono de cada COG (no la escena
entera), enmascara las nubes, calcula el índice con `cielo.indice_cambio` y escribe la caché en
data/lentes/<lugar>/cielo/ (antes.png, despues.png, resultado.json).
"""
from __future__ import annotations

import json
import math
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import rasterio
from pystac_client import Client
from rasterio.enums import Resampling
from rasterio.errors import NotGeoreferencedWarning
from rasterio.warp import transform_bounds, transform_geom
from rasterio.windows import from_bounds

from hif.lentes import cielo

STAC = "https://earth-search.aws.element84.com/v1"
COLECCION = "sentinel-2-c1-l2a"
PASO_M = 10
# SCL: 0 sin dato, 1 saturado, 3 sombra de nube, 8 y 9 nube, 10 cirro
SCL_MALOS = (0, 1, 3, 8, 9, 10)
TIMEOUT_S = 30  # por petición (STAC y cada lectura de COG): una consulta en vivo desde el MCP no puede colgarse
GDAL = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES": "YES",
        "GDAL_HTTP_MULTIPLEX": "YES", "AWS_NO_SIGN_REQUEST": "YES", "GDAL_PAM_ENABLED": "NO",
        "GDAL_HTTP_TIMEOUT": str(TIMEOUT_S), "GDAL_HTTP_MAX_RETRY": "2", "GDAL_HTTP_RETRY_DELAY": "1"}
# Una escena con hasta este % del polígono nublado se acepta si su fecha calza mejor con la del «antes».
NUBE_TOLERABLE = 5.0


def _crs(item) -> str:
    p = item.properties
    return p.get("proj:code") or f"EPSG:{p['proj:epsg']}"


class Malla:
    """Ventana común (en metros, en el UTM de la escena) que cubre el polígono más un margen."""

    def __init__(self, geometria: dict, crs: str, margen_m: float):
        self.crs = crs
        self.geom = transform_geom("EPSG:4326", crs, geometria)
        xs, ys = zip(*(pt for anillo in _anillos(self.geom) for pt in anillo))
        self.oeste = math.floor((min(xs) - margen_m) / PASO_M) * PASO_M
        self.sur = math.floor((min(ys) - margen_m) / PASO_M) * PASO_M
        self.este = math.ceil((max(xs) + margen_m) / PASO_M) * PASO_M
        self.norte = math.ceil((max(ys) + margen_m) / PASO_M) * PASO_M
        self.ancho = int((self.este - self.oeste) / PASO_M)
        self.alto = int((self.norte - self.sur) / PASO_M)

    @property
    def transformada(self) -> dict:
        return {"oeste": self.oeste, "norte": self.norte, "paso_x": PASO_M, "paso_y": PASO_M, "unidades": "m"}

    def limites_wgs84(self) -> list[list[float]]:
        o, s, e, n = transform_bounds(self.crs, "EPSG:4326", self.oeste, self.sur, self.este, self.norte)
        return [[round(s, 6), round(o, 6)], [round(n, 6), round(e, 6)]]  # [[sur, oeste], [norte, este]] (Leaflet)

    def leer(self, href: str, bandas: int = 1, resampling=Resampling.nearest) -> np.ndarray:
        with rasterio.Env(**GDAL), rasterio.open(href) as src:
            if str(src.crs) != self.crs and src.crs.to_string() != self.crs:
                raise ValueError(f"{href} está en {src.crs}, no en {self.crs}")
            ventana = from_bounds(self.oeste, self.sur, self.este, self.norte, src.transform)
            return src.read(list(range(1, bandas + 1)), window=ventana, out_shape=(bandas, self.alto, self.ancho),
                            boundless=True, fill_value=0, resampling=resampling)


def _anillos(geom: dict):
    polis = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    for p in polis:
        yield from p


def _mascara_poligono(malla: Malla) -> np.ndarray:
    m = np.zeros((malla.alto, malla.ancho), dtype=bool)
    for f, c in cielo.pixeles_dentro(malla.geom, malla.ancho, malla.alto, malla.transformada):
        m[f, c] = True
    return m


def buscar(cliente, bbox: list[float], ventana: list[str], max_nubes: float, maximo: int = 12) -> list:
    """Escenas de la ventana de fechas, de menos a más nube en la escena entera."""
    busqueda = cliente.search(collections=[COLECCION], bbox=bbox, datetime=f"{ventana[0]}/{ventana[1]}",
                              query={"eo:cloud_cover": {"lt": max_nubes}}, max_items=200)
    items = sorted(busqueda.items(), key=lambda i: i.properties.get("eo:cloud_cover", 100))
    return items[:maximo]


def nubes_en_poligono(item, malla: Malla, dentro: np.ndarray) -> tuple[float, np.ndarray]:
    """% del polígono con nube, sombra o sin dato según SCL (20 m, remuestreada a la malla de 10 m)."""
    scl = malla.leer(item.assets["scl"].href)[0]
    malos = np.isin(scl, SCL_MALOS)
    return round(100 * float(malos[dentro].mean()), 1), malos


def _dias_del_anio(a, b) -> int:
    """Distancia en días entre dos fechas dentro del año (circular): 20-dic y 5-ene están a 16 días."""
    d = abs(a.timetuple().tm_yday - b.timetuple().tm_yday)
    return min(d, 365 - d)


def elegir(items: list, malla: Malla, dentro: np.ndarray, crs: str, fecha_ref=None) -> tuple | None:
    """La escena del mismo UTM (para que las mallas calcen) con menos nube dentro del polígono.

    Con `fecha_ref` (la del «antes»), entre las escenas con nube tolerable gana la más cercana en el año: el sol a otra
    altura cambia las sombras y el brillo, y eso no es un cambio del terreno.
    """
    evaluadas = []
    for item in items:
        if _crs(item) != crs:
            continue
        pct, malos = nubes_en_poligono(item, malla, dentro)
        evaluadas.append((item, pct, malos))
        if pct == 0 and fecha_ref is None:
            break
    if not evaluadas:
        return None
    if fecha_ref is None:
        return min(evaluadas, key=lambda e: e[1])
    return min(evaluadas, key=lambda e: (e[1] > NUBE_TOLERABLE, _dias_del_anio(e[0].datetime, fecha_ref), e[1]))


def reflectancia(item, banda: str, malla: Malla, malos: np.ndarray) -> list[list[float | None]]:
    """DN → reflectancia con la escala y el offset del STAC; nube y sin dato → None."""
    asset = item.assets[banda]
    rb = (asset.extra_fields.get("raster:bands") or [{}])[0]
    escala, offset = rb.get("scale", 0.0001), rb.get("offset", 0.0)
    dn = malla.leer(asset.href)[0].astype("float64")
    refl = dn * escala + offset
    invalido = malos | (dn == 0)
    return [[None if inv else float(v) for v, inv in zip(fila, finv)]
            for fila, finv in zip(refl.tolist(), invalido.tolist())]


def _reemplazar(tmp: Path, ruta: Path) -> None:
    tmp.replace(ruta)  # atómico: quien lee la caché nunca ve un archivo a medio escribir


def miniatura(item, malla: Malla, ruta: Path) -> None:
    """PNG en color natural (asset `visual`, 8 bits) de la misma ventana."""
    rgb = malla.leer(item.assets["visual"].href, bandas=3)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", NotGeoreferencedWarning)  # un PNG no lleva georreferencia
        tmp = ruta.with_name(ruta.stem + ".tmp.png")
        with rasterio.Env(**GDAL), rasterio.open(tmp, "w", driver="PNG", width=malla.ancho, height=malla.alto,
                                                 count=3, dtype="uint8") as dst:
            dst.write(rgb.astype("uint8"))
    _reemplazar(tmp, ruta)


def _escena(item, pct: float) -> dict:
    return {"id": item.id, "fecha": item.datetime.date().isoformat(),
            "nubes_escena_pct": round(item.properties.get("eo:cloud_cover", 0), 1), "nubes_poligono_pct": pct,
            "stac": item.get_self_href()}


def preparar(carpeta: Path, sitio: dict, cliente=None) -> dict:
    """Busca, elige, calcula y escribe la caché del sitio. Devuelve el contenido de resultado.json."""
    geometria = sitio["poligono"]
    indice = sitio.get("indice", "brillo")
    bandas = sitio.get("bandas") or cielo.BANDAS[indice]
    max_nubes = float(sitio.get("max_nubes_escena", 60))
    cliente = cliente or Client.open(STAC, timeout=TIMEOUT_S)
    xs, ys = zip(*(pt for anillo in _anillos(geometria) for pt in anillo))
    bbox = [min(xs), min(ys), max(xs), max(ys)]

    candidatos_antes = buscar(cliente, bbox, sitio["antes"]["ventana"], max_nubes)
    if not candidatos_antes:
        raise LookupError(f"Sin escenas en {sitio['antes']['ventana']}")
    crs = _crs(candidatos_antes[0])
    malla = Malla(geometria, crs, float(sitio.get("margen_m", 200)))
    dentro = _mascara_poligono(malla)
    antes = elegir(candidatos_antes, malla, dentro, crs)
    despues = elegir(buscar(cliente, bbox, sitio["despues"]["ventana"], max_nubes), malla, dentro, crs,
                     fecha_ref=antes[0].datetime if antes else None)
    if not antes or not despues:
        raise LookupError("No hay escenas del mismo UTM en las dos ventanas")

    (ia, pa, ma), (idp, pd, md) = antes, despues
    r = cielo.indice_cambio({b: reflectancia(ia, b, malla, ma) for b in bandas},
                            {b: reflectancia(idp, b, malla, md) for b in bandas},
                            malla.geom, malla.transformada, indice=indice, bandas=bandas, umbral=sitio.get("umbral"))
    miniatura(ia, malla, carpeta / "antes.png")
    miniatura(idp, malla, carpeta / "despues.png")
    resultado = {
        "tipo_dato": cielo.TIPO_DATO,
        "sitio_clave": cielo.sitio_clave(sitio),
        "indice": r,
        "escenas": {"antes": _escena(ia, pa), "despues": _escena(idp, pd)},
        "malla": {"crs": crs, **malla.transformada, "ancho": malla.ancho, "alto": malla.alto},
        "limites_imagen": malla.limites_wgs84(),
        "fuente": cielo.FUENTE | {"stac": STAC, "coleccion": COLECCION},
        "calculado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    tmp = carpeta / "resultado.tmp.json"
    tmp.write_text(json.dumps(resultado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    _reemplazar(tmp, carpeta / "resultado.json")
    return resultado
