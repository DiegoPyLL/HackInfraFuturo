"""Capa Cielo de «Lo que viene» (#39): Sentinel-2 antes y después de un sitio por lente.

Las imágenes se preparan de antemano (ver docs/CIELO.md) y quedan en data/lentes/<lugar>/cielo/:

    sitio.json       qué proyecto es, su polígono, las fechas, el índice y las bandas (lo escribe una persona)
    antes.png        color natural para mostrar en el chat
    despues.png
    antes.tif        bandas de reflectancia L2A en EPSG:4326 (solo para calcular; no se commitean)
    despues.tif
    resultado.json   el índice ya calculado (lo escribe scripts/preparar_cielo.py)

El cálculo es Python puro sobre rejillas pequeñas (un sitio de ~1 km² a 10 m son ~100 × 100 píxeles), para que la
herramienta del chat no dependa de numpy ni rasterio. Solo el script de preparación lee GeoTIFF.

Todo lo que sale de aquí es **inferencia satelital, indicativa** (certeza ≈): nunca un dato oficial.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from hif.fuentes import normalizar

TIPO_DATO = "inferencia satelital, indicativa"
CERTEZA = "≈"
BASE = Path(__file__).resolve().parents[2] / "data" / "lentes"
FUENTE = {
    "organismo": "Programa Copernicus (Unión Europea / ESA)",
    "producto": "Sentinel-2 L2A (reflectancia de superficie)",
    "resolucion_m": 10,
    "url": "https://browser.dataspace.copernicus.eu",
}
# Umbral por píxel desde el que se cuenta como «cambió». Reflectancia L2A en 0–1; NDVI en −1–1.
UMBRALES = {"brillo": 0.05, "ndvi": 0.15}
PIXELES_MINIMOS = 25  # 25 píxeles de 10 m = 0,25 ha; menos que eso es ruido
ADVERTENCIA_BASE = ("Inferencia satelital, indicativa: compara dos imágenes de 10 m. No es un dato oficial, no "
                    "prueba avance ni incumplimiento y puede confundirse con nubes, sombras, mareas o estaciones.")

Rejilla = list[list[float | None]]


# ---------- geometría ----------

def _en_anillo(x: float, y: float, anillo: list[list[float]]) -> bool:
    """Rayo hacia el este (par-impar). El anillo va en [lon, lat] como en GeoJSON."""
    dentro = False
    n = len(anillo)
    for i in range(n):
        x1, y1 = anillo[i][0], anillo[i][1]
        x2, y2 = anillo[(i + 1) % n][0], anillo[(i + 1) % n][1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            dentro = not dentro
    return dentro


def en_poligono(x: float, y: float, geometria: dict) -> bool:
    """Polygon o MultiPolygon GeoJSON, con agujeros."""
    if geometria["type"] == "Polygon":
        poligonos = [geometria["coordinates"]]
    elif geometria["type"] == "MultiPolygon":
        poligonos = geometria["coordinates"]
    else:
        raise ValueError(f"Se espera Polygon o MultiPolygon, no {geometria['type']}")
    return any(_en_anillo(x, y, p[0]) and not any(_en_anillo(x, y, h) for h in p[1:]) for p in poligonos)


def pixeles_dentro(geometria: dict, ancho: int, alto: int, transformada: dict) -> list[tuple[int, int]]:
    """(fila, columna) de los píxeles cuyo centro cae en el polígono.

    `transformada` = {"oeste", "norte", "paso_x", "paso_y"} en grados (EPSG:4326), norte arriba.
    """
    o, n = transformada["oeste"], transformada["norte"]
    px, py = transformada["paso_x"], transformada["paso_y"]
    return [(f, c) for f in range(alto) for c in range(ancho)
            if en_poligono(o + (c + 0.5) * px, n - (f + 0.5) * py, geometria)]


# ---------- índices ----------

def _valido(v) -> bool:
    return v is not None and not (isinstance(v, float) and math.isnan(v))


def valor(indice: str, bandas: dict[str, Rejilla], f: int, c: int, nombres: list[str]) -> float | None:
    """Valor del índice en un píxel. None si falta alguna banda (nube enmascarada, sin dato)."""
    vals = [bandas[b][f][c] for b in nombres]
    if not all(_valido(v) for v in vals):
        return None
    if indice == "brillo":
        return sum(vals) / len(vals)
    if indice == "ndvi":
        nir, rojo = vals
        return None if nir + rojo == 0 else (nir - rojo) / (nir + rojo)
    raise ValueError(f"Índice desconocido: {indice} (usa brillo o ndvi)")


def indice_cambio(antes: dict[str, Rejilla], despues: dict[str, Rejilla], geometria: dict, transformada: dict,
                  indice: str = "brillo", bandas: list[str] | None = None, umbral: float | None = None) -> dict:
    """Compara el índice dentro del polígono entre dos fechas.

    `antes` y `despues` mapean nombre de banda → rejilla (filas × columnas) en la misma malla.
    brillo: promedio de `bandas` (por defecto B02, B03, B04). ndvi: `bandas` = [NIR, rojo] (por defecto B08, B04).
    """
    bandas = bandas or (["B08", "B04"] if indice == "ndvi" else ["B02", "B03", "B04"])
    if indice == "ndvi" and len(bandas) != 2:
        raise ValueError("ndvi necesita dos bandas: [NIR, rojo]")
    umbral = UMBRALES[indice] if umbral is None else umbral
    ref = antes[bandas[0]]
    alto, ancho = len(ref), len(ref[0])
    for juego in (antes, despues):
        for b in bandas:
            if len(juego[b]) != alto or any(len(fila) != ancho for fila in juego[b]):
                raise ValueError(f"La banda {b} no calza con la malla {alto}×{ancho}: exporta ambas fechas igual")

    dentro = pixeles_dentro(geometria, ancho, alto, transformada)
    pares = []
    for f, c in dentro:
        a, d = valor(indice, antes, f, c, bandas), valor(indice, despues, f, c, bandas)
        if a is not None and d is not None:
            pares.append((a, d))

    res = {"indice": indice, "bandas": bandas, "umbral": umbral, "pixeles_poligono": len(dentro),
           "pixeles_validos": len(pares), "area_ha": round(len(pares) * _area_pixel_ha(transformada), 2)}
    if not pares:
        return res | {"media_antes": None, "media_despues": None, "diferencia": None, "pct_cambio": None,
                      "pct_sube": None, "pct_baja": None}
    n = len(pares)
    sube = sum(1 for a, d in pares if d - a >= umbral)
    baja = sum(1 for a, d in pares if a - d >= umbral)
    media_a, media_d = sum(a for a, _ in pares) / n, sum(d for _, d in pares) / n
    return res | {"media_antes": round(media_a, 4), "media_despues": round(media_d, 4),
                  "diferencia": round(media_d - media_a, 4), "pct_cambio": round(100 * (sube + baja) / n, 1),
                  "pct_sube": round(100 * sube / n, 1), "pct_baja": round(100 * baja / n, 1)}


def _area_pixel_ha(t: dict) -> float:
    """Área de un píxel en hectáreas, aproximada a la latitud central de la malla."""
    lat = math.radians(t["norte"])
    return (t["paso_x"] * 111_320 * math.cos(lat)) * (t["paso_y"] * 110_574) / 10_000


def lectura(r: dict, fecha_antes: str = "", fecha_despues: str = "") -> str:
    """Una frase simple para el chat. Siempre dice que es indicativa."""
    periodo = f"Entre {fecha_antes} y {fecha_despues}" if fecha_antes and fecha_despues else "Entre las dos fechas"
    if not r.get("pixeles_validos"):
        return f"{periodo} no hay píxeles despejados dentro del polígono: sin lectura satelital."
    nombre = "el brillo" if r["indice"] == "brillo" else "la vegetación (NDVI)"
    pct = r["pct_cambio"]
    if pct < 10:
        cuanto = "no se ve un cambio apreciable"
    else:
        sentido = "subió" if r["pct_sube"] >= r["pct_baja"] else "bajó"
        cuanto = (f"{nombre} {sentido} en el {pct:.0f}% del polígono"
                  + (" (cambio extenso)" if pct >= 30 else " (cambio parcial)"))
    return f"{periodo}, {cuanto}. Es una inferencia satelital, indicativa."


# ---------- la herramienta del chat ----------

def _sitios(base: Path) -> list[tuple[str, Path, dict]]:
    out = []
    for archivo in sorted(base.glob("*/cielo/sitio.json")):
        out.append((archivo.parent.parent.name, archivo.parent, json.loads(archivo.read_text(encoding="utf-8"))))
    return out


def _calza(consulta: str, lugar: str, sitio: dict) -> bool:
    q = normalizar(consulta)
    if not q:
        return False
    p = sitio.get("proyecto") or {}
    candidatos = [lugar, p.get("id") or "", p.get("nombre") or "", sitio.get("lente") or ""]
    return any(q == normalizar(c) or (len(q) >= 4 and q in normalizar(c)) for c in candidatos if c)


def imagen_satelital(proyecto: str, base: Path | None = None) -> dict:
    """Las dos imágenes y el índice de cambio de un proyecto (por id SEIA, nombre, lugar o lente).

    Siempre devuelve `tipo_dato` = «inferencia satelital, indicativa» y certeza ≈, también cuando falta el sitio.
    """
    base = base or BASE
    sitios = _sitios(base) if base.exists() else []
    hallado = next(((lugar, carpeta, s) for lugar, carpeta, s in sitios if _calza(proyecto, lugar, s)), None)
    comun = {"tipo_dato": TIPO_DATO, "certeza": CERTEZA, "fuente": FUENTE}
    if not hallado:
        disponibles = [f"{lugar}: {(s.get('proyecto') or {}).get('nombre') or 'pendiente'}" for lugar, _, s in sitios]
        return comun | {"estado": "sin_sitio", "proyecto": proyecto,
                        "mensaje": "No hay imagen satelital preparada para ese proyecto. Dilo así: «sin dato» no "
                                   "es «sin cambios».", "sitios_disponibles": disponibles}

    lugar, carpeta, sitio = hallado
    rel = Path("data", "lentes", lugar, "cielo")  # ruta que sirve el chatbot
    salida = comun | {"lugar": lugar, "lente": sitio.get("lente"), "proyecto": sitio.get("proyecto"),
                      "origen_poligono": sitio.get("origen_poligono")}
    resultado_json = carpeta / "resultado.json"
    if sitio.get("estado") != "listo" or not resultado_json.exists():
        return salida | {"estado": "pendiente", "pendiente": sitio.get("pendiente") or [],
                         "mensaje": "El sitio satelital de esta lente aún no está preparado. Dilo así: «sin dato» "
                                    "no es «sin cambios»."}

    r = json.loads(resultado_json.read_text(encoding="utf-8"))
    advertencias = [ADVERTENCIA_BASE] + list(sitio.get("advertencias") or [])
    if r.get("pixeles_validos", 0) < PIXELES_MINIMOS:
        advertencias.append(f"Solo {r.get('pixeles_validos', 0)} píxeles despejados en el polígono: lectura débil.")
    imagenes = {}
    for momento in ("antes", "despues"):
        m = sitio.get(momento) or {}
        png = m.get("imagen") or f"{momento}.png"
        if not (carpeta / png).exists():
            advertencias.append(f"Falta la imagen {png}.")
        imagenes[momento] = {"fecha": m.get("fecha"), "imagen": (Path(rel) / png).as_posix(),
                             "nubes_pct": m.get("nubes_pct"), "escena": m.get("escena")}
    return salida | imagenes | {
        "estado": "listo",
        "indice": r,
        "lectura": lectura(r, imagenes["antes"]["fecha"] or "", imagenes["despues"]["fecha"] or ""),
        "advertencias": advertencias,
    }


# Definición para la API de Claude (y para publicarla por MCP), a la par de buscar_proyectos, indicadores…
HERRAMIENTA = {
    "name": "imagen_satelital",
    "description": ("Imagen Sentinel-2 de antes y después de un proyecto de la demo, con un índice simple de cambio "
                    "dentro de su polígono. Es inferencia satelital, indicativa (certeza ≈): preséntala siempre así, "
                    "separada de los datos oficiales y de los reportes de vecinos. Si responde «pendiente» o "
                    "«sin_sitio», di que no hay imagen, no que no hubo cambios."),
    "input_schema": {
        "type": "object",
        "properties": {"proyecto": {"type": "string",
                                    "description": "Id SEIA, nombre del proyecto o lugar (estacion-central, "
                                                   "mejillones, calbuco)."}},
        "required": ["proyecto"],
    },
}
