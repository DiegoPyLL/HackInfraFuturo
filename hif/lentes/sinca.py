"""SINCA (Ministerio del Medio Ambiente): estaciones de calidad del aire de una comuna y sus series diarias.

Flujo: página de la región → estaciones de la comuna → página de cada estación (series de calidad «Cal»,
con su `macropath` y rango) → CSV diario de cada serie (apub.tsindico2.cgi, `outtype=xcl`).
Resume por año (promedio, máximo diario, días sobre la norma diaria) y compara con la norma primaria.
"""
from __future__ import annotations

import html
import math
import re
import statistics
import time
from collections import defaultdict
from datetime import date

import httpx

from hif.http import USER_AGENT
from hif.lentes.sma import normalizar

FUENTE = "SINCA · Sistema de Información Nacional de Calidad del Aire, MMA (https://sinca.mma.gob.cl)"
BASE = "https://sinca.mma.gob.cl"
URL_CSV = (BASE + "/cgi-bin/APUB-MMA/apub.tsindico2.cgi?outtype=xcl&macro={macropath}//{macro}.ic"
           "&from={desde}&to={hasta}&path=/usr/airviro/data/CONAMA/&lang=esp&rsrc=&macropath=")
REGIONES = {"mejillones": "II", "calbuco": "X", "estacion central": "M", "colina": "M"}

# Unidades con que SINCA publica cada parámetro
PARAMETROS = {
    "PM10": ("MP10", "µg/m³N"), "PM25": ("MP2,5", "µg/m³N"), "0001": ("SO₂", "µg/m³N"),
    "0002": ("NO", "ppbv"), "0003": ("NO₂", "ppbv"), "0NOX": ("NOx", "ppbv"),
    "0004": ("CO", "ppmv"), "0008": ("O₃", "ppbv"),
}
# Normas primarias de calidad. Verificadas el 5-dic-2026 en Ley Chile (BCN): MP10 idNorma=1176988,
# MP2,5 idNorma=1025202, SO₂ DS 104/2018; y en normasaire.mma.gob.cl.
NORMAS = {
    "PM10": {"decreto": "DS 12/2021 MMA", "diaria": 130, "anual": 50},
    "PM25": {"decreto": "DS 12/2011 MMA", "diaria": 50, "anual": 20},
    "0001": {"decreto": "DS 104/2018 MMA", "diaria": 150, "anual": 60},
    "0003": {"decreto": "DS 114/2002 MINSEGPRES", "anual": 53},
    "0008": {"decreto": "DS 112/2002 MINSEGPRES", "nota": "norma de 8 horas (61 ppbv): no se evalúa con datos diarios"},
    "0004": {"decreto": "DS 115/2002 MINSEGPRES", "nota": "normas de 1 y 8 horas: no se evalúan con datos diarios"},
}


def _cliente() -> httpx.Client:
    return httpx.Client(base_url=BASE, headers={"User-Agent": USER_AGENT}, follow_redirects=True,
                        timeout=httpx.Timeout(120.0, connect=15.0))


def _texto(fragmento: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragmento)).split())


def estaciones_comuna(c: httpx.Client, region: str, comuna: str) -> list[dict]:
    """[{id, nombre}] de las estaciones de la comuna listadas en la página de la región."""
    t = c.get(f"/index.php/region/index/id/{region}").text
    objetivo, vistas = normalizar(comuna), {}
    for m in re.finditer(r'href="/index.php/estacion/index/id/(\d+)"[^>]*>\s*([^<]+)<', t):
        siguiente = _texto(t[m.end():m.end() + 400])
        if objetivo in normalizar(siguiente)[:80] and m.group(1) not in vistas:
            vistas[m.group(1)] = {"id": m.group(1), "nombre": html.unescape(m.group(2).strip())}
    return list(vistas.values())


def utm_a_latlon(este: float, norte: float, huso: int = 19, sur: bool = True) -> tuple[float, float]:
    """UTM (WGS84) → (lat, lon) en grados."""
    a, f, k0 = 6378137.0, 1 / 298.257223563, 0.9996
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    x, y = este - 500000.0, norte - (10000000.0 if sur else 0.0)
    m = y / k0
    mu = m / (a * (1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    phi1 = (mu + (3 * e1 / 2 - 27 * e1**3 / 32) * math.sin(2 * mu) + (21 * e1**2 / 16 - 55 * e1**4 / 32)
            * math.sin(4 * mu) + (151 * e1**3 / 96) * math.sin(6 * mu) + (1097 * e1**4 / 512) * math.sin(8 * mu))
    n1 = a / math.sqrt(1 - e2 * math.sin(phi1) ** 2)
    t1, c1 = math.tan(phi1) ** 2, ep2 * math.cos(phi1) ** 2
    r1 = a * (1 - e2) / (1 - e2 * math.sin(phi1) ** 2) ** 1.5
    d = x / (n1 * k0)
    lat = phi1 - (n1 * math.tan(phi1) / r1) * (d**2 / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1**2 - 9 * ep2) * d**4 / 24
                                              + (61 + 90 * t1 + 298 * c1 + 45 * t1**2 - 252 * ep2 - 3 * c1**2)
                                              * d**6 / 720)
    lon = (d - (1 + 2 * t1 + c1) * d**3 / 6 + (5 - 2 * c1 + 28 * t1 - 3 * c1**2 + 8 * ep2 + 24 * t1**2)
           * d**5 / 120) / math.cos(phi1)
    return round(math.degrees(lat), 6), round(math.degrees(lon) + (huso * 6 - 183), 6)


def mapa(c: httpx.Client) -> dict[str, dict]:
    """Estaciones con datos en línea del mapa de SINCA, por `key` (con lat/lon WGS84)."""
    return {s["key"]: s for s in c.get("/index.php/json/listadomapa2k19/").json()}


def distancia_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def ficha_estacion(c: httpx.Client, ruta: str) -> dict:
    """Propietario, coordenadas y series diarias de calidad del aire de una estación (`ruta` = "id/1" o "key/209")."""
    t = c.get(f"/index.php/estacion/index/{ruta}").text

    def campo(nombre: str) -> str:
        m = re.search(nombre + r"</th>\s*<td[^>]*>(.*?)</td>", t, re.S)
        return _texto(m.group(1)) if m else ""

    utm = re.search(r"(\d{6,7})\s*E\s*(\d{7})\s*N", campo("Coordenadas UTM"))
    huso = int(campo("Huso horario") or 19)
    lat, lon = utm_a_latlon(float(utm.group(1)), float(utm.group(2)), huso) if utm else (None, None)
    series = []
    for mp, macro, desde, hasta in re.findall(r"macropath=(\./[^&]+)&amp;macro=([^&]+)&amp;from=(\d+)&amp;to=(\d+)", t):
        codigo = mp.rsplit("/", 1)[-1]
        if "/Cal/" in mp and macro.endswith(".diario.diario") and codigo in PARAMETROS:
            series.append({"codigo": codigo, "macropath": mp, "macro": macro, "desde": desde, "hasta": hasta})
    key = re.search(r"macropath=\./R\w+/(\w+)/", t)
    return {"key": key.group(1) if key else None, "propietario": campo("Propietario"), "operador": campo("Operador"),
            "lat_utm": lat, "lon_utm": lon, "url": f"{BASE}/index.php/estacion/index/{ruta}", "series": series}


def leer_csv_diario(texto: str) -> list[tuple[str, float, str]]:
    """[(AAAA-MM-DD, valor, estado)] tomando el registro validado, si no el preliminar, si no el no validado."""
    filas = []
    for linea in texto.splitlines()[1:]:
        partes = linea.split(";")
        if len(partes) < 5 or not partes[0].strip().isdigit():
            continue
        f = partes[0].strip()
        siglo = "19" if int(f[:2]) > date.today().year % 100 else "20"  # AAMMDD: hay series desde 1997
        for estado, v in zip(("validado", "preliminar", "no validado"), partes[2:5]):
            if v.strip():
                filas.append((f"{siglo}{f[:2]}-{f[2:4]}-{f[4:6]}", float(v.replace(",", ".")), estado))
                break
    return filas


def resumir(codigo: str, filas: list[tuple[str, float, str]]) -> dict:
    nombre, unidad = PARAMETROS[codigo]
    norma = NORMAS.get(codigo, {})
    por_anio: dict[str, list[float]] = defaultdict(list)
    for f, v, _ in filas:
        por_anio[f[:4]].append(v)
    anios = {}
    for anio, vals in sorted(por_anio.items()):
        a = {"dias": len(vals), "promedio": round(statistics.fmean(vals), 2), "max_diario": round(max(vals), 2)}
        if "diaria" in norma:
            a["dias_sobre_norma_diaria"] = sum(v > norma["diaria"] for v in vals)
        if "anual" in norma:
            a["sobre_norma_anual"] = a["promedio"] > norma["anual"]  # orientativo: la norma usa trienios
        anios[anio] = a
    estados = defaultdict(int)
    for *_, e in filas:
        estados[e] += 1
    return {"codigo": codigo, "parametro": nombre, "unidad": unidad, "norma": norma or None,
            "primer_dato": filas[0][0] if filas else None, "ultimo_dato": filas[-1][0] if filas else None,
            "registros": dict(estados), "por_anio": anios}


def ubicar(estaciones: list[dict], en_mapa: dict[str, dict]) -> None:
    """lat/lon de cada estación: la UTM de su ficha (huso 19, WGS84), que calza con el terreno, es ✔.

    El mapa en línea de SINCA no siempre: en Mejillones corre las cuatro estaciones ~440 m al noreste (dos quedaban en
    el mar), mientras la UTM de la ficha de «Compañía de Bomberos» cae a ~50 m del Cuartel General de Bomberos
    (OpenStreetMap). En Santiago, Calbuco y Colina las dos fuentes difieren menos de 10 m. Por eso la ficha manda, el
    mapa solo se usa si la ficha no trae UTM (≈), y si las dos difieren más de 150 m queda anotado en la estación.
    """
    for e in estaciones:
        m = en_mapa.get(e["key"])
        if e.get("lat_utm") is not None:
            e["lat"], e["lon"] = e["lat_utm"], e["lon_utm"]
            e["certeza"] = "✔"
            if m:
                d = distancia_km((e["lat"], e["lon"]), (m["latitud"], m["longitud"]))
                if d > 0.15:
                    e["nota_ubicacion"] = (f"El mapa en línea de SINCA la ubica a {round(d * 1000):,} m de la "
                                           f"coordenada UTM de su ficha; se usa la de la ficha.").replace(",", ".")
        elif m:
            e["lat"], e["lon"] = m["latitud"], m["longitud"]
            e["certeza"] = "≈"
            e["nota_ubicacion"] = "La ficha de SINCA no trae coordenada UTM: ubicación del mapa en línea, aproximada."
        else:
            e["lat"] = e["lon"] = None
            e["certeza"] = "?"


def aire_comuna(region: str | None, comuna: str, centro: tuple[float, float] | None = None, radio_km: float = 25,
                desde: str = "000101", pausa: float = 0.5) -> dict:
    """Estaciones de la comuna (y las con datos en línea a menos de `radio_km` del centro), con el resumen anual
    de cada parámetro. `desde` en AAMMDD."""
    hasta = date.today().strftime("%y%m%d")
    with _cliente() as c:
        en_mapa = mapa(c)
        rutas = {}
        for e in estaciones_comuna(c, region, comuna) if region else []:
            rutas[f"id/{e['id']}"] = {"nombre": e["nombre"], "en_comuna": True}
        if centro:
            for key, s in en_mapa.items():
                if distancia_km(centro, (s["latitud"], s["longitud"])) <= radio_km:
                    rutas.setdefault(f"key/{key}", {"nombre": s["nombre"], "en_comuna": False})
            if not rutas and en_mapa:  # nada en la comuna ni en el radio: la más cercana, para decir a cuántos km está
                key, s = min(en_mapa.items(), key=lambda kv: distancia_km(centro, (kv[1]["latitud"], kv[1]["longitud"])))
                rutas[f"key/{key}"] = {"nombre": s["nombre"], "en_comuna": False}
        estaciones, keys = [], set()
        for ruta, base in rutas.items():
            ficha = ficha_estacion(c, ruta)
            time.sleep(pausa)
            if ficha["key"] in keys:  # la misma estación por id y por key
                continue
            keys.add(ficha["key"])
            params = []
            for s in ficha.pop("series"):
                r = c.get(URL_CSV.format(macropath=s["macropath"], macro=s["macro"], desde=max(desde, s["desde"]),
                                         hasta=hasta))
                time.sleep(pausa)
                filas = leer_csv_diario(r.text) if r.is_success else []
                if filas:
                    params.append(resumir(s["codigo"], filas))
            ultimo = max((p["ultimo_dato"] or "" for p in params), default="")
            estaciones.append(base | ficha | {"parametros": params,
                                              "activa": ultimo >= f"{date.today().year - 1}-01-01"})
    ubicar(estaciones, en_mapa)
    for e in estaciones:
        e["distancia_km"] = round(distancia_km(centro, (e["lat"], e["lon"])), 1) if centro and e["lat"] else None
    estaciones.sort(key=lambda e: (not e["en_comuna"], e["distancia_km"] or 0))
    anio_corte = f"{date.today().year - 1}-01-01"
    de_la_comuna = [e for e in estaciones if e["en_comuna"]]
    medidos_hoy = sorted({p["parametro"] for e in de_la_comuna for p in e["parametros"]
                          if (p["ultimo_dato"] or "") >= anio_corte})
    alguna_vez = sorted({p["parametro"] for e in de_la_comuna for p in e["parametros"]})
    return {"comuna": comuna, "region_sinca": region, "radio_km": radio_km, "estaciones": estaciones,
            "estaciones_en_comuna": len(de_la_comuna),
            "parametros_medidos_hoy_en_comuna": medidos_hoy,
            "parametros_que_se_dejaron_de_medir_en_comuna": [p for p in alguna_vez if p not in medidos_hoy]}


def resumen_aire(aire: dict) -> dict:
    """Lo esencial para responder «¿cómo está el aire?»: qué se mide, desde cuándo, último año contra la norma."""
    estaciones = []
    for e in aire["estaciones"]:
        params = []
        for p in e["parametros"]:
            anio, ult = max(p["por_anio"].items()) if p["por_anio"] else (None, {})
            norma = p["norma"] or {}
            params.append({"parametro": p["parametro"], "unidad": p["unidad"], "desde": p["primer_dato"],
                           "hasta": p["ultimo_dato"], "ultimo_anio": anio, "promedio_ultimo_anio": ult.get("promedio"),
                           "norma_anual": norma.get("anual"), "norma_diaria": norma.get("diaria"),
                           "decreto": norma.get("decreto"),
                           "dias_sobre_norma_diaria_ultimo_anio": ult.get("dias_sobre_norma_diaria")})
        estaciones.append({"nombre": e["nombre"], "propietario": e["propietario"], "en_comuna": e["en_comuna"],
                           "activa": e["activa"], "distancia_km": e["distancia_km"], "certeza": e["certeza"],
                           "url": e["url"], "parametros": params})
    return {"estaciones_en_comuna": aire["estaciones_en_comuna"],
            "parametros_medidos_hoy_en_comuna": aire["parametros_medidos_hoy_en_comuna"],
            "parametros_que_se_dejaron_de_medir_en_comuna": aire["parametros_que_se_dejaron_de_medir_en_comuna"],
            "estaciones": estaciones,
            "advertencia": "Los promedios anuales son orientativos: se calculan con datos diarios, incluidos los aún no "
                           "validados, y la norma se evalúa con promedios de tres años."}
