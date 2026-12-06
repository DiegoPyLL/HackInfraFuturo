"""Capa Cielo de «Lo que viene» (#39): Sentinel-2 antes y después de un sitio por lente.

Las imágenes salen de Earth Search (Element 84): catálogo STAC sobre AWS Open Data, colección `sentinel-2-c1-l2a`,
en COG. No pide cuenta ni credenciales, así que el jurado puede usar la herramienta por MCP. La lectura en vivo está
en `cielo_stac.py` (extra opcional `cielo`); este módulo es Python puro y lee la caché de data/lentes/<lugar>/cielo/:

    sitio.json       qué proyecto es, de dónde sale su polígono, las ventanas de fecha y el índice (lo escribe una persona)
    resultado.json   escenas elegidas, % de nube, índice y URL STAC (lo escribe cielo_stac / scripts/preparar_cielo.py)
    antes.png        miniaturas en color natural, para el chat y la demo sin red
    despues.png

`imagen_satelital` lee la caché y solo consulta en vivo si falta. Todo lo que sale de aquí es
**inferencia satelital, indicativa** (certeza ≈): nunca un dato oficial.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
from pathlib import Path

from hif.fuentes import normalizar

log = logging.getLogger(__name__)

TIPO_DATO = "inferencia satelital, indicativa"
CERTEZA = "≈"
BASE = Path(__file__).resolve().parents[2] / "data" / "lentes"
URL_IMAGENES = "/api/cielo"  # la API de zonas (hif/zona/api.py) sirve las miniaturas aquí
FUENTE = {
    "organismo": "Programa Copernicus (Unión Europea / ESA), vía Earth Search de Element 84 en AWS Open Data",
    "producto": "Sentinel-2 L2A, colección 1 (sentinel-2-c1-l2a)",
    "resolucion_m": 10,
    "url": "https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a",
    "licencia": "Datos Sentinel de Copernicus: uso libre con atribución",
}
# Umbral por píxel desde el que se cuenta como «cambió». Reflectancia L2A en 0–1; NDVI en −1–1.
UMBRALES = {"brillo": 0.05, "ndvi": 0.15}
BANDAS = {"brillo": ["blue", "green", "red"], "ndvi": ["nir", "red"]}  # nombres de los assets STAC
PIXELES_MINIMOS = 25  # 25 píxeles de 10 m = 0,25 ha; menos que eso es ruido
HA_LOCALIZADO = 1.0  # bajo el 10% del polígono, igual se informa si cambió al menos 1 ha (p. ej. balsas en el mar)
ADVERTENCIA_BASE = ("Inferencia satelital, indicativa: compara dos imágenes de 10 m. No es un dato oficial, no "
                    "prueba avance ni incumplimiento y puede confundirse con nubes, sombras, mareas o estaciones.")

Rejilla = list[list[float | None]]


# ---------- geometría ----------

def _en_anillo(x: float, y: float, anillo: list[list[float]]) -> bool:
    """Rayo hacia el este (par-impar). El anillo va en [x, y] como en GeoJSON."""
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

    `transformada` = {"oeste", "norte", "paso_x", "paso_y", "unidades"} con norte arriba, en las mismas unidades que
    la geometría: grados (EPSG:4326, por defecto) o metros (UTM, `"unidades": "m"`).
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
    brillo: promedio de `bandas` (por defecto blue, green, red). ndvi: `bandas` = [NIR, rojo] (por defecto nir, red).
    """
    if indice not in BANDAS:
        raise ValueError(f"Índice desconocido: {indice} (usa brillo o ndvi)")
    bandas = bandas or BANDAS[indice]
    if indice == "ndvi" and len(bandas) != 2:
        raise ValueError("ndvi necesita dos bandas: [NIR, rojo]")
    umbral = UMBRALES[indice] if umbral is None else umbral
    ref = antes[bandas[0]]
    alto, ancho = len(ref), len(ref[0])
    for juego in (antes, despues):
        for b in bandas:
            if len(juego[b]) != alto or any(len(fila) != ancho for fila in juego[b]):
                raise ValueError(f"La banda {b} no calza con la malla {alto}×{ancho}: ambas fechas deben ir igual")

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
    """Área de un píxel en hectáreas. En grados se aproxima a la latitud del borde norte de la malla."""
    if t.get("unidades") == "m":
        return t["paso_x"] * t["paso_y"] / 10_000
    lat = math.radians(t["norte"])
    return (t["paso_x"] * 111_320 * math.cos(lat)) * (t["paso_y"] * 110_574) / 10_000


def lectura(r: dict, fecha_antes: str = "", fecha_despues: str = "") -> str:
    """Una frase simple para el chat. Siempre dice que es indicativa."""
    periodo = f"Entre {fecha_antes} y {fecha_despues}" if fecha_antes and fecha_despues else "Entre las dos fechas"
    if not r.get("pixeles_validos"):
        return f"{periodo} no hay píxeles despejados dentro del polígono: sin lectura satelital."
    nombre = "el brillo" if r["indice"] == "brillo" else "la vegetación (NDVI)"
    pct = r["pct_cambio"]
    ha = pct / 100 * (r.get("area_ha") or 0)
    if pct >= 30:
        nivel = "cambio extenso"
    elif pct >= 10:
        nivel = "cambio parcial"
    elif ha >= HA_LOCALIZADO:
        nivel = "cambio localizado"
    else:
        return f"{periodo}, no se ve un cambio apreciable. Es una inferencia satelital, indicativa."
    # Cada sentido con su propio %: sumarlos y decir «subió» exageraría lo que subió.
    sube = r["pct_sube"] >= r["pct_baja"]
    principal, otro = (r["pct_sube"], r["pct_baja"]) if sube else (r["pct_baja"], r["pct_sube"])
    ha_principal = principal / 100 * (r.get("area_ha") or 0)
    superficie = f", unas {ha_principal:.1f} ha".replace(".", ",") if ha_principal else ""
    resto = f", y {'bajó' if sube else 'subió'} en otro {otro:.0f}%" if otro >= 5 else ""
    return (f"{periodo}, {nombre} {'subió' if sube else 'bajó'} en el {principal:.0f}% del polígono{superficie}"
            f"{resto} ({nivel}). Es una inferencia satelital, indicativa.")


# ---------- la herramienta del chat ----------

def ruta_imagen(lugar: str, archivo: str, base: Path | None = None) -> Path | None:
    """La miniatura de un sitio, solo si existe y es antes.png o despues.png (sin rutas arbitrarias)."""
    base = base or BASE
    if archivo not in ("antes.png", "despues.png") or not lugar.replace("-", "").isalnum():
        return None
    ruta = base / lugar / "cielo" / archivo
    return ruta if ruta.is_file() else None


CLAVES_SITIO = ("poligono", "indice", "bandas", "umbral", "max_nubes_escena", "margen_m")


def sitio_clave(sitio: dict) -> str:
    """Huella de lo que define el cálculo: si cambia sitio.json (polígono, fechas, índice…), la caché ya no sirve."""
    datos = {k: sitio.get(k) for k in CLAVES_SITIO}
    datos["ventanas"] = [(sitio.get("antes") or {}).get("ventana"), (sitio.get("despues") or {}).get("ventana")]
    return hashlib.sha1(json.dumps(datos, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def centro(sitio: dict) -> tuple[float, float] | None:
    """(lat, lon) del sitio: su punto si lo tiene, o el centro del recuadro de su polígono."""
    if (p := sitio.get("punto")) and p.get("lat") is not None:
        return p["lat"], p["lon"]
    g = sitio.get("poligono")
    if not g:
        return None
    polis = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    xs = [pt[0] for poli in polis for pt in poli[0]]
    ys = [pt[1] for poli in polis for pt in poli[0]]
    return (min(ys) + max(ys)) / 2, (min(xs) + max(xs)) / 2


def atribucion(*fechas: str | None) -> str:
    """La que exige la licencia de los datos Sentinel, con los años de las escenas usadas."""
    anios = sorted({f[:4] for f in fechas if f})
    rango = f" {anios[0]}–{anios[-1]}" if len(anios) > 1 else f" {anios[0]}" if anios else ""
    return f"Contiene datos modificados de Copernicus Sentinel{rango}."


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


def _calcular_en_vivo(carpeta: Path, sitio: dict) -> dict | None:
    """Consulta Earth Search y escribe la caché. None si falta el extra `cielo` o la red no responde."""
    try:
        from hif.lentes import cielo_stac
    except ImportError:
        log.warning("Cielo: falta el extra opcional (uv sync --extra cielo); no se consulta en vivo")
        return None
    try:
        return cielo_stac.preparar(carpeta, sitio)
    except Exception as exc:  # red, STAC o COG: la demo sigue sin la capa
        log.warning("Cielo: la consulta en vivo falló (%s)", exc)
        return None


def imagen_satelital(proyecto: str, base: Path | None = None, en_vivo: bool = True) -> dict:
    """Las dos imágenes y el índice de cambio de un proyecto (por id SEIA, nombre, lugar o lente).

    Lee la caché de data/lentes/<lugar>/cielo/; si falta y el sitio tiene polígono, consulta en vivo (con `en_vivo`).
    Siempre devuelve `tipo_dato` = «inferencia satelital, indicativa» y certeza ≈, también cuando no hay imagen.
    """
    base = base or BASE
    sitios = _sitios(base) if base.exists() else []
    hallado = next(((lugar, carpeta, s) for lugar, carpeta, s in sitios if _calza(proyecto, lugar, s)), None)
    comun = {"tipo_dato": TIPO_DATO, "certeza": CERTEZA, "fuente": FUENTE}
    if not hallado:
        disponibles = [f"{lugar}: {(s.get('proyecto') or {}).get('nombre') or 'pendiente'}" for lugar, _, s in sitios]
        return comun | {"estado": "sin_sitio", "proyecto": proyecto,
                        "mensaje": "No hay imagen satelital para ese proyecto. Dilo así: «sin dato» no es "
                                   "«sin cambios».", "sitios_disponibles": disponibles}

    lugar, carpeta, sitio = hallado
    c = centro(sitio)
    salida = comun | {"lugar": lugar, "lente": sitio.get("lente"), "proyecto": sitio.get("proyecto"),
                      "certeza_poligono": sitio.get("certeza_poligono"), "origen_poligono": sitio.get("origen_poligono"),
                      "centro": {"lat": c[0], "lon": c[1]} if c else None, "poligono": sitio.get("poligono")}
    resultado_json = carpeta / "resultado.json"
    r, vieja = None, False
    if resultado_json.exists():
        try:
            r = json.loads(resultado_json.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            log.warning("Cielo: caché ilegible en %s (%s)", resultado_json, exc)
        vieja = bool(r) and r.get("sitio_clave") != sitio_clave(sitio)
    if (not r or vieja) and sitio.get("poligono") and en_vivo:
        r = _calcular_en_vivo(carpeta, sitio) or r
        vieja = bool(r) and r.get("sitio_clave") != sitio_clave(sitio)
    if not r:
        return salida | {"estado": "pendiente", "pendiente": sitio.get("pendiente") or [],
                         "mensaje": "La imagen satelital de este sitio no está disponible. Dilo así: «sin dato» no "
                                    "es «sin cambios»."}

    rel = Path("data", "lentes", lugar, "cielo")  # ruta que sirve la API (/api/cielo/<lugar>/…)
    indice = r["indice"]
    advertencias = [ADVERTENCIA_BASE] + list(sitio.get("advertencias") or [])
    if vieja:
        advertencias.append("La imagen se calculó con otra versión de sitio.json: hay que recalcularla "
                            "(scripts/preparar_cielo.py).")
    if sitio.get("certeza_poligono") == "≈":
        advertencias.append("El área es aproximada (recuadro alrededor del punto del proyecto), no su polígono oficial.")
    if indice.get("pixeles_validos", 0) < PIXELES_MINIMOS:
        advertencias.append(f"Solo {indice.get('pixeles_validos', 0)} píxeles despejados en el polígono: lectura débil.")
    imagenes = {}
    for momento in ("antes", "despues"):
        e = (r.get("escenas") or {}).get(momento) or {}
        png = f"{momento}.png"
        if not (carpeta / png).exists():
            advertencias.append(f"Falta la miniatura {png}.")
        if (e.get("nubes_poligono_pct") or 0) > 0:
            advertencias.append(f"La escena «{momento}» tiene {e['nubes_poligono_pct']}% del polígono con nube o "
                                "sombra; esos píxeles no se cuentan.")
        imagenes[momento] = {"fecha": e.get("fecha"), "imagen": (rel / png).as_posix(),
                             "url": f"{URL_IMAGENES}/{lugar}/{png}", "escena": e.get("id"),
                             "nubes_escena_pct": e.get("nubes_escena_pct"),
                             "nubes_poligono_pct": e.get("nubes_poligono_pct"), "stac": e.get("stac")}
    return salida | imagenes | {
        "estado": "listo",
        "indice": indice,
        "limites_imagen": r.get("limites_imagen"),
        "calculado": r.get("calculado"),
        "lectura": lectura(indice, imagenes["antes"]["fecha"] or "", imagenes["despues"]["fecha"] or ""),
        "atribucion": atribucion(imagenes["antes"]["fecha"], imagenes["despues"]["fecha"]),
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
