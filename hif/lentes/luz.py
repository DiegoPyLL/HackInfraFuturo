"""Luz nocturna de «Lo que viene» (#105): radiancia VIIRS de NASA Black Marble, leída de NASA GIBS sin cuenta.

NASA GIBS publica por WMS abierto (sin login ni llave) la capa `VIIRS_SNPP_GapFilled_BRDF_Corrected_DayNightBand_
Radiance`: el producto diario VNP46A2 de Black Marble (radiancia corregida por la Luna y con los huecos de nubes
rellenados), pintado con una paleta gris documentada en 180 tramos de 0 a 38,2 nW/cm²/sr. Como la paleta es pública,
cada color se vuelve a leer como su tramo de radiancia. El producto anual (VNP46A4) y el compuesto del Earth
Observation Group piden cuenta: aquí no se usan.

`scripts/precargar_luz.py <slug>` promedia 12 noches del año (una por mes) en un rectángulo alrededor de la comuna y
escribe en data/lentes/<slug>/:

    luz.png    la radiancia media pintada con una rampa cálida y transparencia (para el globo, sin red)
    luz.json   rectángulo, año, fechas, fuente, licencia y la radiancia media de la comuna y de su región

Este módulo es Python puro (PNG con zlib, sin Pillow ni numpy) para que las pruebas corran sin red y sin extras.
Lo que sale de aquí es aproximado (≈): la paleta agrupa la radiancia en tramos, satura en 38,2 y 12 noches no son
el promedio oficial del año. Y el satélite mide la luz que sale hacia arriba, no el brillo del cielo desde el suelo.
"""
from __future__ import annotations

import math
import re
import struct
import time
import zlib
from datetime import date
from typing import Any, Iterable

CAPA_GIBS = "VIIRS_SNPP_GapFilled_BRDF_Corrected_DayNightBand_Radiance"
WMS = "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
PALETA = "https://gibs.earthdata.nasa.gov/colormaps/v1.3/VIIRS_DayNightBand_At_Sensor_Radiance.xml"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
UA = {"User-Agent": "HackInfraFuturo-lo-que-viene/1.0 (precarga de luz nocturna de una demo; pocas consultas)"}

PASO = 0.5625 / 128  # grados por píxel del nivel nativo de GIBS (~490 m); la grilla parte en (-180, 90)
TOPE = 38.2          # el último tramo de la paleta es [38,2, ∞): más brillo que eso no se distingue
UNIDAD = "nW/cm²/sr"
CERTEZA = "≈"

FUENTE = {
    "fuente": "NASA Black Marble (VNP46A2, VIIRS Suomi NPP) vía NASA GIBS",
    "producto": "VNP46A2 v2: VIIRS/NPP Gap-Filled Lunar BRDF-Adjusted Nighttime Lights Daily L3 Global 15 arc-second",
    "capa_gibs": CAPA_GIBS,
    "servicio": WMS,
    "paleta": PALETA,
    "responsable": "NASA (equipo Black Marble; GIBS, ESDIS)",
    "licencia": "Datos abiertos de NASA Earth Science: uso libre, se pide citar a NASA "
                "(https://www.earthdata.nasa.gov/engage/open-data-services-software-policies)",
}
LIMITES = "Límites de comuna y región: © OpenStreetMap contribuidores (ODbL), vía Nominatim"
ADVERTENCIA = ("Aproximado: el satélite mide la luz que sale hacia arriba, promediada en 12 noches del año (una por "
               "mes); no es el brillo del cielo que ve una persona desde el suelo. Los valores se leen de la paleta de "
               "la imagen de GIBS (tramos de 0,1 a 0,6) y la paleta satura en 38,2 nW/cm²/sr.")

# Rampa de la imagen (y de la leyenda del globo): radiancia ▶ color y opacidad. Bajo el primer paso es transparente.
RAMPA: list[tuple[float, str, float]] = [
    (0.5, "#3b0f70", 0.0), (1.0, "#3b0f70", 0.45), (3.0, "#8c2981", 0.6), (10.0, "#de4968", 0.75),
    (25.0, "#fe9f6d", 0.88), (TOPE, "#fcfdbf", 0.95),
]
MARGEN = 0.03       # grados alrededor de la comuna
LADO_MINIMO = 0.4   # grados: una comuna chica (Estación Central) se ve con su entorno
LADO_REGION = 800   # píxeles del lado mayor de la grilla de la región (se muestrea más grueso que la imagen)

Rejilla = list[list[float | None]]


# ---------- PNG (8 bits, sin entrelazar) ----------

def leer_png(datos: bytes) -> tuple[int, int, list[list[tuple[int, int, int, int]]]]:
    """(ancho, alto, filas de píxeles RGBA). Gris, RGB, paleta y sus variantes con alfa, de 8 bits."""
    if datos[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("No es un PNG")
    i, idat, paleta, trns = 8, b"", b"", b""
    ancho = alto = tipo = 0
    while i < len(datos):
        n, = struct.unpack(">I", datos[i:i + 4])
        clase, cuerpo = datos[i + 4:i + 8], datos[i + 8:i + 8 + n]
        if clase == b"IHDR":
            ancho, alto, bits, tipo, _, _, entrelazado = struct.unpack(">IIBBBBB", cuerpo)
            if bits != 8 or entrelazado:
                raise ValueError(f"PNG no soportado: {bits} bits, entrelazado={entrelazado}")
        elif clase == b"IDAT":
            idat += cuerpo
        elif clase == b"PLTE":
            paleta = cuerpo
        elif clase == b"tRNS":
            trns = cuerpo
        i += 12 + n
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[tipo]
    crudo, paso, previa, filas, p = zlib.decompress(idat), ancho * bpp, bytearray(ancho * bpp), [], 0
    for _ in range(alto):
        filtro, linea = crudo[p], bytearray(crudo[p + 1:p + 1 + paso])
        p += 1 + paso
        for x in range(paso):
            a = linea[x - bpp] if x >= bpp else 0
            b = previa[x]
            c = previa[x - bpp] if x >= bpp else 0
            if filtro == 1:
                linea[x] = (linea[x] + a) & 255
            elif filtro == 2:
                linea[x] = (linea[x] + b) & 255
            elif filtro == 3:
                linea[x] = (linea[x] + ((a + b) >> 1)) & 255
            elif filtro == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                linea[x] = (linea[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        filas.append(_rgba(linea, tipo, paleta, trns))
        previa = linea
    return ancho, alto, filas


def _rgba(linea: bytearray, tipo: int, paleta: bytes, trns: bytes) -> list[tuple[int, int, int, int]]:
    if tipo == 6:
        return [tuple(linea[k:k + 4]) for k in range(0, len(linea), 4)]  # type: ignore[misc]
    if tipo == 2:
        return [(*linea[k:k + 3], 255) for k in range(0, len(linea), 3)]  # type: ignore[misc]
    if tipo == 0:
        return [(g, g, g, 255) for g in linea]
    if tipo == 4:
        return [(linea[k], linea[k], linea[k], linea[k + 1]) for k in range(0, len(linea), 2)]
    return [(*paleta[3 * k:3 * k + 3], trns[k] if k < len(trns) else 255) for k in linea]  # type: ignore[misc]


def escribir_png(filas: list[list[tuple[int, int, int, int]]]) -> bytes:
    """PNG RGBA de 8 bits."""
    alto, ancho = len(filas), len(filas[0])

    def trozo(clase: bytes, cuerpo: bytes) -> bytes:
        return struct.pack(">I", len(cuerpo)) + clase + cuerpo + struct.pack(">I", zlib.crc32(clase + cuerpo))

    crudo = b"".join(b"\x00" + bytes(v for px in fila for v in px) for fila in filas)
    return (b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 6, 0, 0, 0))
            + trozo(b"IDAT", zlib.compress(crudo, 9)) + trozo(b"IEND", b""))


# ---------- paleta de GIBS ▶ radiancia ----------

def leer_paleta(xml: str) -> dict[tuple[int, int, int], tuple[float, float]]:
    """{(r, g, b): (desde, hasta)} de la paleta «Radiance». Usa `value`: el `sourceValue` de un tramo trae una errata
    ([9.8,100) en vez de [9.8,10))."""
    tramos = {}
    for e in re.findall(r"<ColorMapEntry [^>]*>", xml):
        if 'transparent="true"' in e or 'nodata="true"' in e:
            continue
        rgb = re.search(r'rgb="(\d+),(\d+),(\d+)"', e)
        valor = re.search(r'\svalue="\[([-\d.]+),([-\d.]+)[)\]]"', e)
        if rgb and valor:
            tramos[(int(rgb[1]), int(rgb[2]), int(rgb[3]))] = (float(valor[1]), float(valor[2]))
    if not tramos:
        raise ValueError("La paleta no trae tramos de radiancia")
    return tramos


def radiancia(px: tuple[int, int, int, int], paleta: dict[tuple[int, int, int], tuple[float, float]]) -> float | None:
    """El centro del tramo del color; el último tramo (abierto) vale su piso. None si es transparente (sin dato)."""
    if px[3] == 0:
        return None
    tramo = paleta.get(px[:3])
    if tramo is None:  # un color fuera de la paleta: el servidor remuestreó mezclando colores y el valor no se puede leer
        raise ValueError(f"Color {px[:3]} fuera de la paleta de GIBS: pide la imagen en la grilla nativa")
    desde, hasta = tramo
    return desde if hasta > 1000 else round((desde + hasta) / 2, 3)


# ---------- grilla y geometría ----------

def grilla(oeste: float, sur: float, este: float, norte: float, paso: float = PASO) -> dict[str, Any]:
    """Rectángulo ajustado a la grilla de GIBS (múltiplos de `paso` desde -180, 90), para que cada píxel pedido sea un
    píxel de la paleta y no una mezcla."""
    o = -180 + math.floor((oeste + 180) / paso) * paso
    e = -180 + math.ceil((este + 180) / paso) * paso
    n = 90 - math.floor((90 - norte) / paso) * paso
    s = 90 - math.ceil((90 - sur) / paso) * paso
    return {"oeste": round(o, 6), "sur": round(s, 6), "este": round(e, 6), "norte": round(n, 6), "paso": paso,
            "ancho": round((e - o) / paso), "alto": round((n - s) / paso)}


def rectangulo_lente(bbox: tuple[float, float, float, float], margen: float = MARGEN,
                     lado_minimo: float = LADO_MINIMO) -> dict[str, Any]:
    """La grilla nativa de la imagen: la caja de la comuna (oeste, sur, este, norte) con margen y un lado mínimo."""
    o, s, e, n = bbox[0] - margen, bbox[1] - margen, bbox[2] + margen, bbox[3] + margen
    cx, cy = (o + e) / 2, (s + n) / 2
    medio_x, medio_y = max(e - o, lado_minimo) / 2, max(n - s, lado_minimo) / 2
    return grilla(cx - medio_x, cy - medio_y, cx + medio_x, cy + medio_y)


def rectangulo_region(bbox: tuple[float, float, float, float], lado: int = LADO_REGION) -> dict[str, Any]:
    """La grilla de la región, en un múltiplo entero del paso nativo para no pasar de `lado` píxeles por lado."""
    k = max(1, math.ceil(max(bbox[2] - bbox[0], bbox[3] - bbox[1]) / PASO / lado))
    return grilla(*bbox, paso=PASO * k)


def anillos(geometria: dict[str, Any]) -> list[list[list[float]]]:
    if geometria["type"] == "Polygon":
        return list(geometria["coordinates"])
    if geometria["type"] == "MultiPolygon":
        return [a for poligono in geometria["coordinates"] for a in poligono]
    raise ValueError(f"Se espera Polygon o MultiPolygon, no {geometria['type']}")


def caja(geometria: dict[str, Any]) -> tuple[float, float, float, float]:
    xs = [p[0] for a in anillos(geometria) for p in a]
    ys = [p[1] for a in anillos(geometria) for p in a]
    return min(xs), min(ys), max(xs), max(ys)


def mascara(geometria: dict[str, Any], g: dict[str, Any]) -> list[list[bool]]:
    """Qué píxeles tienen su centro dentro del polígono (par-impar por fila: los agujeros quedan fuera)."""
    lados = [(a[i], a[(i + 1) % len(a)]) for a in anillos(geometria) for i in range(len(a))]
    salida = []
    for f in range(g["alto"]):
        y = g["norte"] - (f + 0.5) * g["paso"]
        cortes = sorted(x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                        for (x1, y1), (x2, y2) in ((p[:2], q[:2]) for p, q in lados) if (y1 > y) != (y2 > y))
        fila = [False] * g["ancho"]
        for x_desde, x_hasta in zip(cortes[::2], cortes[1::2]):
            c0 = max(0, math.ceil((x_desde - g["oeste"]) / g["paso"] - 0.5))
            c1 = min(g["ancho"] - 1, math.floor((x_hasta - g["oeste"]) / g["paso"] - 0.5))
            for c in range(c0, c1 + 1):
                fila[c] = True
        salida.append(fila)
    return salida


# ---------- promedio y resumen ----------

def promediar(imagenes: Iterable[list[list[tuple[int, int, int, int]]]],
              paleta: dict[tuple[int, int, int], tuple[float, float]]) -> tuple[Rejilla, list[list[bool]], int]:
    """Radiancia media por píxel de varias noches, qué píxeles tocaron el tope alguna noche y cuántas noches sirvieron."""
    suma: list[list[float]] | None = None
    cuenta: list[list[int]] = []
    tope: list[list[bool]] = []
    noches = 0
    for filas in imagenes:
        if suma is None:
            suma = [[0.0] * len(f) for f in filas]
            cuenta = [[0] * len(f) for f in filas]
            tope = [[False] * len(f) for f in filas]
        validos = 0
        for i, fila in enumerate(filas):
            for j, px in enumerate(fila):
                v = radiancia(px, paleta)
                if v is not None:
                    suma[i][j] += v
                    cuenta[i][j] += 1
                    tope[i][j] |= v >= TOPE
                    validos += 1
        noches += validos > 0
    if suma is None:
        raise ValueError("Sin imágenes")
    media = [[round(s / n, 3) if n else None for s, n in zip(fs, fn)] for fs, fn in zip(suma, cuenta)]
    return media, tope, noches


def resumir(media: Rejilla, tope: list[list[bool]], dentro: list[list[bool]] | None = None) -> dict[str, Any]:
    """Media, mínima y máxima de la radiancia media en los píxeles de `dentro` (todos si no se da)."""
    vals, topes = [], 0
    for i, fila in enumerate(media):
        for j, v in enumerate(fila):
            if v is not None and (dentro is None or dentro[i][j]):
                vals.append(v)
                topes += tope[i][j]
    if not vals:
        return {"pixeles": 0, "media": None, "minima": None, "maxima": None, "sobre_tope_pct": None}
    return {"pixeles": len(vals), "media": round(sum(vals) / len(vals), 2), "minima": round(min(vals), 2),
            "maxima": round(max(vals), 2), "sobre_tope_pct": round(100 * topes / len(vals), 1)}


# ---------- la imagen ----------

def _hex(c: str) -> tuple[int, int, int]:
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


def color(v: float | None) -> tuple[int, int, int, int]:
    """Radiancia ▶ RGBA con la rampa (interpolada en escala logarítmica)."""
    if v is None or v < RAMPA[0][0]:
        return 0, 0, 0, 0
    for (v0, c0, a0), (v1, c1, a1) in zip(RAMPA, RAMPA[1:]):
        if v <= v1:
            t = math.log(v / v0) / math.log(v1 / v0)
            r0, r1 = _hex(c0), _hex(c1)
            return (*(round(x + (y - x) * t) for x, y in zip(r0, r1)), round(255 * (a0 + (a1 - a0) * t)))  # type: ignore[return-value]
    return (*_hex(RAMPA[-1][1]), round(255 * RAMPA[-1][2]))  # type: ignore[return-value]


def pintar(media: Rejilla) -> bytes:
    return escribir_png([[color(v) for v in fila] for fila in media])


def leyenda() -> list[dict[str, Any]]:
    """Los pasos de la rampa para la leyenda del globo (sin el primero, que es transparente)."""
    return [{"valor": v, "color": c} for v, c, _ in RAMPA[1:]]


# ---------- el archivo de la lente ----------

def visor(g: dict[str, Any], fecha: str) -> str:
    """El mismo rectángulo y capa en NASA Worldview, para mirarlo con los propios ojos."""
    return (f"https://worldview.earthdata.nasa.gov/?v={g['oeste']},{g['sur']},{g['este']},{g['norte']}"
            f"&l={CAPA_GIBS}&t={fecha}-T00:00:00Z")


def armar(*, comuna: str, region: str, anio: int, fechas: list[str], g: dict[str, Any], media: Rejilla,
          tope: list[list[bool]], dentro_comuna: list[list[bool]], resumen_region: dict[str, Any],
          paso_region: float, osm: dict[str, Any], consultado: str | None = None) -> dict[str, Any]:
    """El contenido de luz.json: de dónde sale, el rectángulo de la imagen y los resúmenes de comuna y región."""
    return {
        **FUENTE, "url": visor(g, fechas[len(fechas) // 2]), "anio": anio, "fechas": fechas,
        "fecha_corte": max(fechas), "fecha_consulta": consultado or date.today().isoformat(), "certeza": CERTEZA,
        "unidad": UNIDAD, "tope": TOPE, "imagen": "luz.png",
        "rectangulo": {k: g[k] for k in ("oeste", "sur", "este", "norte")}, "paso_grados": g["paso"],
        "pixeles": {"ancho": g["ancho"], "alto": g["alto"]}, "rampa": leyenda(),
        "comuna": {"nombre": comuna, **resumir(media, tope, dentro_comuna), "limite": osm.get("comuna", "")},
        "region": {"nombre": region, **resumen_region, "paso_grados": paso_region, "limite": osm.get("region", "")},
        "rectangulo_resumen": resumir(media, tope),
        "limites": LIMITES, "advertencia": ADVERTENCIA,
    }


# ---------- en vivo (solo la precarga sale a la red) ----------

def fechas_del_anio(anio: int) -> list[str]:
    """Una noche por mes, el día 15."""
    return [f"{anio}-{m:02d}-15" for m in range(1, 13)]


def descargar_paleta(cliente) -> dict[tuple[int, int, int], tuple[float, float]]:
    r = cliente.get(PALETA)
    r.raise_for_status()
    return leer_paleta(r.text)


def descargar_noche(cliente, g: dict[str, Any], fecha: str, intentos: int = 3) -> list[list[tuple[int, int, int, int]]]:
    """Una noche del rectángulo, en su grilla, por WMS 1.3.0 (en EPSG:4326 el BBOX va sur, oeste, norte, este)."""
    params = {"SERVICE": "WMS", "REQUEST": "GetMap", "VERSION": "1.3.0", "LAYERS": CAPA_GIBS, "STYLES": "",
              "CRS": "EPSG:4326", "BBOX": f"{g['sur']},{g['oeste']},{g['norte']},{g['este']}",
              "WIDTH": g["ancho"], "HEIGHT": g["alto"], "FORMAT": "image/png", "TIME": fecha}
    for intento in range(intentos):
        try:
            r = cliente.get(WMS, params=params)
            r.raise_for_status()
            if not r.headers.get("content-type", "").startswith("image/png"):
                raise ValueError(f"GIBS no devolvió un PNG para {fecha}: {r.text[:200]}")
            ancho, alto, filas = leer_png(r.content)
            if (ancho, alto) != (g["ancho"], g["alto"]):
                raise ValueError(f"GIBS devolvió {ancho}×{alto} y se pidió {g['ancho']}×{g['alto']}")
            return filas
        except Exception:  # noqa: BLE001  (reintenta y, a la tercera, sube el error)
            if intento == intentos - 1:
                raise
            time.sleep(2 * (intento + 1))
    raise AssertionError("inalcanzable")


def limite(cliente, consulta: str, tipos: tuple[str, ...]) -> dict[str, Any]:
    """El polígono administrativo de OpenStreetMap más relevante para la consulta (Nominatim, simplificado)."""
    r = cliente.get(NOMINATIM, params={"q": consulta, "format": "jsonv2", "polygon_geojson": 1,
                                       "polygon_threshold": 0.002, "addressdetails": 1, "limit": 5})
    r.raise_for_status()
    for d in r.json():
        g = d.get("geojson") or {}
        if d.get("category") == "boundary" and d.get("type") == "administrative" and \
                d.get("addresstype") in tipos and g.get("type") in ("Polygon", "MultiPolygon"):
            return {"geometria": g, "nombre": d.get("name") or consulta, "region": (d.get("address") or {}).get("state"),
                    "osm": f"{d['osm_type']} {d['osm_id']}"}
    raise LookupError(f"Nominatim no trae un límite administrativo para «{consulta}»")
