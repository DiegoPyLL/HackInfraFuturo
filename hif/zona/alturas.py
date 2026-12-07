"""Altura estimada de cada edificio y desde qué año se ve, donde OpenStreetMap no lo dice.

    estimar(lat, lon, radio_m)  → {id del edificio: altura estimada en 2023, y el año en que aparece o crece}

Fuente: **Open Buildings 2.5D Temporal** de Google Research (CC BY 4.0): para cada año de 2016 a 2023, un mapa con la
presencia de edificios y su altura, estimadas desde imágenes Sentinel-2 con un modelo. Cubre América Latina. Los
archivos son GeoTIFF en la nube: se lee solo la ventana del lugar, sin llave.

**Es una estimación, no una medición** (certeza ≈). Comparada con los pisos anotados en OpenStreetMap en el centro de
Estación Central (20 edificios, 7-dic-2026), 10 quedaron a menos de 4 m y 1 a más de 15. Por eso:
- la altura estimada se usa solo donde OpenStreetMap no trae pisos ni altura, y siempre marcada como estimada;
- «aparece en 2019» significa que ese año el modelo empieza a ver un edificio ahí, no la fecha de su permiso;
- un edificio que el modelo no ve con claridad queda sin altura: no se rellena.

Necesita `rasterio` (extra opcional `cielo`: `uv sync --extra cielo`). Sin él, `disponible()` es False y la app sigue
con lo de OpenStreetMap. La respuesta queda en `data/cache/cuadra/alturas/` por 30 días.
"""

from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx

from hif.zona import cuadra, edificios
from hif.zona.simular import ALTURA_PISO_M

log = logging.getLogger(__name__)

BUCKET = "open-buildings-temporal-data"
LISTAR = f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o"
ANIOS = tuple(range(2016, 2024))
ULTIMO = ANIOS[-1]
FUENTE = {"fuente": "Google Research · Open Buildings 2.5D Temporal", "licencia": "CC BY 4.0",
          "url": "https://sites.research.google/gr/open-buildings/temporal/"}
VIGENCIA_S = 30 * 24 * 3600
REDUCCION = 4          # los archivos vienen a 0,5 m por píxel; el modelo distingue unos 4 m: se lee a 2 m
PRESENTE, AUSENTE = 0.5, 0.3   # presencia media dentro de la planta para decir «hay edificio» o «no había nada»
SALTO_M = 9.0          # unos 3 pisos: menos que eso no se cuenta como «creció»
RADIO_MAXIMO = edificios.RADIO_MAXIMO


def disponible() -> bool:
    try:
        import rasterio  # noqa: F401
    except ImportError:
        return False
    return True


def _json(url: str, params: dict[str, Any] | None = None) -> Any:
    """Los tests reemplazan esta función."""
    with httpx.Client(headers={"User-Agent": edificios.USER_AGENT}, timeout=httpx.Timeout(60.0, connect=8.0)) as h:
        r = h.get(url, params=params)
    r.raise_for_status()
    return r.json()


def epsg_utm(lon: float) -> int:
    """La zona UTM del hemisferio sur que usa Google para ese lugar (Chile continental: 32718 y 32719)."""
    return 32700 + int((lon + 180) // 6) + 1


def _indice(epsg: int) -> list[list[Any]]:
    """[x del borde oeste, y del borde norte, ancho, alto (m), URL del archivo de 2023] de cada tesela de esa zona.
    Se arma una vez leyendo los índices que publica Google y queda guardado."""
    ruta: Path = cuadra.CACHE / "alturas" / f"indice_{epsg}.json"
    if ruta.is_file():
        try:
            return json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    teselas: list[list[Any]] = []
    pagina = None
    for _ in range(20):
        lista = _json(LISTAR, {"matchGlob": f"v1/manifests/*EPSG_{epsg}_{ULTIMO}_06_30.json", "maxResults": 200,
                               **({"pageToken": pagina} if pagina else {})})
        for objeto in lista.get("items") or []:
            m = _json(f"https://storage.googleapis.com/{BUCKET}/{objeto['name']}")
            prefijo = str(m.get("uriPrefix") or "").replace("gs://", "https://storage.googleapis.com/")
            for t in (m.get("tilesets") or [{}])[0].get("sources") or []:
                a, d = t.get("affineTransform") or {}, t.get("dimensions") or {}
                if not t.get("uris") or "translateX" not in a:
                    continue
                teselas.append([a["translateX"], a["translateY"], d.get("width", 0) * a.get("scaleX", 0.5),
                                d.get("height", 0) * abs(a.get("scaleY", 0.5)), prefijo + t["uris"][0]])
        pagina = lista.get("nextPageToken")
        if not pagina:
            break
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(teselas), encoding="utf-8")
    except OSError:
        log.warning("No se pudo guardar el índice de teselas en %s", ruta)
    return teselas


def _tesela(este: float, norte: float, epsg: int) -> str:
    """La URL (del año más reciente) de la tesela que contiene el punto, o "" si Google no cubre ese lugar."""
    for x, y, ancho, alto, url in _indice(epsg):
        if x <= este < x + ancho and y - alto < norte <= y:
            return url
    return ""


def _leer(url: str, caja: tuple[float, float, float, float]) -> tuple[Any, Any, Any]:
    """(altura, presencia, transformación) de la ventana `caja` (oeste, sur, este, norte en UTM), a 2 m por píxel.
    Los tests reemplazan esta función."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.windows import from_bounds
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                      GDAL_HTTP_TIMEOUT="40", GDAL_HTTP_MAX_RETRY="2"):
        with rasterio.open(url) as src:
            ventana = from_bounds(*caja, src.transform).round_offsets().round_lengths()
            alto, ancho = max(1, int(ventana.height // REDUCCION)), max(1, int(ventana.width // REDUCCION))
            datos = src.read([2, 3], window=ventana, out_shape=(2, alto, ancho), resampling=Resampling.average,
                             boundless=True, fill_value=0)
            escala = rasterio.Affine.scale(ventana.width / ancho, ventana.height / alto)
            return datos[0], datos[1], src.window_transform(ventana) * escala


def _proyectar(epsg: int, lons: list[float], lats: list[float]) -> tuple[list[float], list[float]]:
    from rasterio.warp import transform
    return transform("EPSG:4326", f"EPSG:{epsg}", lons, lats)


def _resumen_edificio(alturas: list[float], presencias: list[float]) -> dict[str, Any]:
    """De la serie por año (2016 a 2023) de un edificio: su altura estimada hoy y, si cambió, desde cuándo."""
    if presencias[-1] < PRESENTE:
        return {"altura_m": None, "desde": None, "cambio": ""}
    altura = round(alturas[-1], 1)
    salida: dict[str, Any] = {"altura_m": altura if altura >= 2 else None, "desde": None, "cambio": ""}
    if presencias[0] < AUSENTE:  # en 2016 no había nada: ¿desde qué año se ve?
        for i in range(1, len(ANIOS)):
            if presencias[i] >= PRESENTE and all(p >= AUSENTE for p in presencias[i:]):
                salida.update(desde=ANIOS[i], cambio="nuevo")
                break
    elif altura - alturas[0] >= SALTO_M and alturas[0] <= 0.5 * altura:  # había algo bajo y hoy es mucho más alto
        for i in range(1, len(ANIOS)):
            if alturas[i] >= 0.7 * altura and all(h >= 0.6 * altura for h in alturas[i:]):
                salida.update(desde=ANIOS[i], cambio="crecio")
                break
    return salida


def _calcular(lat: float, lon: float, radio_m: int) -> dict[str, Any]:
    import numpy as np
    from rasterio.features import rasterize

    feats = edificios.edificios(lat, lon, radio_m)["geojson"]["features"]
    epsg = epsg_utm(lon)
    (este,), (norte,) = _proyectar(epsg, [lon], [lat])
    url = _tesela(este, norte, epsg)
    base = {"disponible": True, "anio": ULTIMO, "anios": [ANIOS[0], ULTIMO], "altura_piso_m": ALTURA_PISO_M, **FUENTE,
            "certeza": "aproximado", "total": len(feats)}
    if not url or not feats:
        return {**base, "estimadas": {}, "con_estimacion": 0, "nuevos": 0,
                "nota": "Google no tiene datos de altura para este lugar." if feats else "No hay edificios en el radio."}
    caja = (este - radio_m - 60, norte - radio_m - 60, este + radio_m + 60, norte + radio_m + 60)

    def de_anio(anio: int) -> tuple[Any, Any, Any]:
        return _leer(url.replace(f"_{ULTIMO}_06_30", f"_{anio}_06_30"), caja)

    with ThreadPoolExecutor(max_workers=len(ANIOS)) as hilos:
        capas = list(hilos.map(de_anio, ANIOS))
    transformacion, forma = capas[-1][2], capas[-1][0].shape
    geometrias = []
    for i, f in enumerate(feats):
        anillo = f["geometry"]["coordinates"][0]
        xs, ys = _proyectar(epsg, [c[0] for c in anillo], [c[1] for c in anillo])
        geometrias.append(({"type": "Polygon", "coordinates": [list(zip(xs, ys))]}, i + 1))
    etiquetas = rasterize(geometrias, out_shape=forma, transform=transformacion, fill=0, all_touched=True, dtype="int32")
    estimadas: dict[str, dict[str, Any]] = {}
    for i, f in enumerate(feats):
        mascara = etiquetas == i + 1
        if not mascara.any():
            continue
        alturas, presencias = [], []
        for h, p, _ in capas:
            if h.shape != forma:  # un año con otra malla (no debiera pasar): ese edificio queda sin serie
                alturas, presencias = [], []
                break
            # promedio sobre toda la planta: fue lo que menos se alejó de los pisos anotados en OpenStreetMap
            presencias.append(float(np.clip(p[mascara], 0, 1).mean()))
            alturas.append(float(np.clip(h[mascara], 0, None).mean()))
        if len(presencias) != len(ANIOS):
            continue
        r = _resumen_edificio(alturas, presencias)
        if r["altura_m"] is None and not r["cambio"]:
            continue
        r["pisos"] = max(1, round(r["altura_m"] / ALTURA_PISO_M)) if r["altura_m"] else None
        estimadas[f["properties"]["id"]] = r
    con = sum(1 for r in estimadas.values() if r["altura_m"])
    nuevos = sum(1 for r in estimadas.values() if r["cambio"])
    return {**base, "estimadas": estimadas, "con_estimacion": con, "nuevos": nuevos,
            "nota": (f"Altura estimada desde satélite para {cuadra._miles(con)} de {cuadra._miles(len(feats))} edificios "
                     f"(imágenes de {ULTIMO}). Es una estimación de un modelo: puede errar en varios metros, y más en "
                     "edificios angostos o muy altos.")}


def estimar(lat: float, lon: float, radio_m: int = 300) -> dict[str, Any]:
    """Altura estimada y año de aparición de los edificios del radio. Con `disponible: False` si falta rasterio.
    Lanza `cuadra.SinServicio` si Google u OpenStreetMap no responden."""
    radio_m = max(50, min(RADIO_MAXIMO, int(radio_m)))
    if not disponible():
        return {"disponible": False, "estimadas": {}, **FUENTE,
                "nota": "Este servidor no tiene instalado el lector de imágenes (rasterio): se muestran solo las "
                        "alturas anotadas en OpenStreetMap."}
    ruta: Path = cuadra.CACHE / "alturas" / f"{lat:.4f}_{lon:.4f}_{radio_m}.json"
    if ruta.is_file() and time.time() - ruta.stat().st_mtime < VIGENCIA_S:
        try:
            return json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    try:
        salida = _calcular(lat, lon, radio_m)
    except edificios.SinServicio as exc:
        raise cuadra.SinServicio(str(exc)[:200]) from exc
    except Exception as exc:  # noqa: BLE001  (red, archivo ilegible, GDAL)
        raise cuadra.SinServicio(str(exc)[:200]) from exc
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(salida, ensure_ascii=False), encoding="utf-8")
    except OSError:
        log.warning("No se pudo guardar la caché de alturas en %s", ruta)
    return salida
