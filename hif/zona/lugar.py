"""Consultas por lugar (`/v1/lugar`): un punto o un rectángulo del mapa, sin saber de antemano en qué comuna cae.

    GET /v1/lugar?lat=-33.45&lon=-70.6                    en qué comuna está el punto y qué se puede pedir ahí
    GET /v1/lugar/hospitales?lat=…&lon=…&radio=3000       los hospitales a 3 km, crucen o no el límite comunal
    GET /v1/lugar/proyectos?bbox=-70.65,-33.47,-70.58,-33.42    lo que cae en el rectángulo (oeste,sur,este,norte)

Lo que otro proyecto tiene casi siempre es una coordenada o lo que se ve en su mapa, no el nombre de una comuna. Esto
busca la comuna con los límites oficiales precargados (data/comunas/limites/, sin red), junta lo de todas las comunas
que toca la zona, quita lo repetido (las precargas traen también lo de las comunas vecinas) y ordena por distancia.
Cada fila dice en qué comuna cae. La envoltura es la misma de `/v1/comunas/{comuna}/{recurso}`: fuentes, certeza,
`no_sabemos` y `avisos` siempre.

Solo los recursos que son puntos en el mapa (`recursos.PUNTUALES`); los que son de toda la comuna (censo, índice,
delitos…) se piden por comuna, y el error lo dice. La zona tiene tope (`RADIO_MAXIMO_M`) para que una consulta no lea
medio país: el servidor público tiene 512 MB.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

from hif.zona import comunas, recursos
from hif.zona.recolectar import distancia_m

RADIO_MAXIMO_M = 20_000
MAX_COMUNAS = 40
METROS_POR_GRADO = 111_320
_CLAVES = ("id", "codigo", "osm_id", "key", "expediente")


class FueraDeChile(LookupError):
    """El punto no cae en ninguna comuna precargada (mar, otro país o un borde mal trazado)."""


class ZonaMuyGrande(ValueError):
    pass


class RecursoNoPuntual(ValueError):
    def __init__(self, recurso: str) -> None:
        super().__init__(recurso)
        self.recurso = recurso


# ---------- geometría (sin dependencias: los polígonos son chicos) ----------

def _en_anillo(lon: float, lat: float, anillo: list[list[float]]) -> bool:
    dentro = False
    j = len(anillo) - 1
    for i in range(len(anillo)):
        xi, yi = anillo[i][0], anillo[i][1]
        xj, yj = anillo[j][0], anillo[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            dentro = not dentro
        j = i
    return dentro


def _en_poligono(lon: float, lat: float, anillos: list[list[list[float]]]) -> bool:
    return bool(anillos) and _en_anillo(lon, lat, anillos[0]) and not any(_en_anillo(lon, lat, h) for h in anillos[1:])


def contiene(geometria: dict[str, Any], lat: float, lon: float) -> bool:
    tipo, coords = geometria.get("type"), geometria.get("coordinates") or []
    if tipo == "Polygon":
        return _en_poligono(lon, lat, coords)
    if tipo == "MultiPolygon":
        return any(_en_poligono(lon, lat, p) for p in coords)
    return False


def _caja_geometria(geometria: dict[str, Any]) -> tuple[float, float, float, float]:
    coords = geometria.get("coordinates") or []
    poligonos = coords if geometria.get("type") == "MultiPolygon" else [coords]
    xs = [p[0] for pol in poligonos for anillo in pol[:1] for p in anillo]
    ys = [p[1] for pol in poligonos for anillo in pol[:1] for p in anillo]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else (0.0, 0.0, 0.0, 0.0)


def caja_de_circulo(lat: float, lon: float, radio_m: float) -> tuple[float, float, float, float]:
    """(oeste, sur, este, norte) del cuadrado que encierra el círculo."""
    dlat = radio_m / METROS_POR_GRADO
    dlon = radio_m / (METROS_POR_GRADO * max(math.cos(math.radians(lat)), 0.01))
    return lon - dlon, lat - dlat, lon + dlon, lat + dlat


def _se_tocan(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


@lru_cache(maxsize=1)
def _limites() -> tuple[tuple[dict[str, Any], dict[str, Any], tuple[float, float, float, float]], ...]:
    """(propiedades, geometría, caja) de las 346 comunas. Unos 1,5 MB: se leen una vez."""
    salida = []
    for r in comunas.regiones():
        for f in comunas._limites(r["cut_reg"]):
            g = f.get("geometry") or {}
            if g.get("type") in ("Polygon", "MultiPolygon"):
                salida.append((f.get("properties") or {}, g, _caja_geometria(g)))
    return tuple(salida)


def _comuna_de_cut(cut: str) -> dict[str, Any] | None:
    try:
        return recursos.resolver(cut)
    except recursos.ComunaDesconocida:
        return None


def comuna_en(lat: float, lon: float) -> dict[str, Any] | None:
    """La comuna que contiene el punto (la del índice de `recursos`), o None."""
    for props, g, caja in _limites():
        if caja[0] <= lon <= caja[2] and caja[1] <= lat <= caja[3] and contiene(g, lat, lon):
            return _comuna_de_cut(str(props.get("cut") or "")) or {"slug": "", "nombre": props.get("comuna", ""),
                                                                   "cut": props.get("cut"), "precargada": False}
    return None


def comunas_en_caja(caja: tuple[float, float, float, float]) -> list[dict[str, Any]]:
    """Las comunas cuyo límite toca la caja (por su rectángulo: puede sumar alguna de más, nunca dejar una fuera)."""
    salida = []
    for props, _g, c in _limites():
        if _se_tocan(caja, c) and (comuna := _comuna_de_cut(str(props.get("cut") or ""))):
            salida.append(comuna)
    return salida


def _comuna_de_fila(lat: float, lon: float, candidatas: list[tuple[dict[str, Any], dict[str, Any]]]) -> str:
    return next((props.get("comuna", "") for props, g in candidatas if contiene(g, lat, lon)), "")


# ---------- consultas ----------

def donde(lat: float, lon: float) -> dict[str, Any]:
    """En qué comuna cae el punto y qué se puede pedir ahí."""
    c = comuna_en(lat, lon)
    if c is None:
        raise FueraDeChile(f"{lat},{lon}")
    publica = recursos._comuna_publica(c) if c.get("slug") else {"slug": "", "nombre": c["nombre"], "cut": c["cut"]}
    hay = set(recursos.disponibles(c)) if c.get("slug") else set()
    return {
        "punto": {"lat": lat, "lon": lon},
        "comuna": publica,
        "cobertura": "completa" if c.get("precargada") else "parcial",
        "ficha": f"/v1/comunas/{c['slug']}" if c.get("slug") else None,
        "cerca": [{"id": r, "titulo": recursos.CATALOGO[r].titulo,
                   "url": f"/v1/lugar/{r}?lat={lat}&lon={lon}&radio=1000", "disponible": r in hay}
                  for r in recursos.PUNTUALES],
        "fuentes": [{"fuente": "Límites comunales oficiales (precargados en data/comunas/limites)",
                     "certeza": "oficial"}],
        "avisos": ["Un punto justo en el límite entre dos comunas puede quedar en cualquiera de las dos."],
    }


def _clave_fila(recurso: str, f: dict[str, Any]) -> tuple:
    for k in _CLAVES:
        if f.get(k) not in (None, ""):
            return (recurso, k, str(f[k]))
    return (recurso, str(f.get("nombre") or ""), round(float(f["lat"]), 5), round(float(f["lon"]), 5))


def _todas_las_filas(slug: str, recurso: str, filtros: dict[str, str] | None, q: str,
                     fuentes: dict[tuple, dict[str, Any]], consultados: list[str]) -> list[dict[str, Any]]:
    """Todas las filas de la comuna y sus vecinas (lo que trae su precarga), página por página."""
    filas: list[dict[str, Any]] = []
    desde = 0
    while True:
        parte = recursos.consultar(slug, recurso, filtros=filtros, cercanos_=True, q=q,
                                   limite=recursos.LIMITE_MAXIMO, desde=desde)
        for f in parte["fuentes"]:
            fuentes.setdefault((f.get("fuente"), f.get("url")), f)
        if parte.get("consultado"):
            consultados.append(parte["consultado"])
        filas += parte["datos"]
        desde += recursos.LIMITE_MAXIMO
        if desde >= parte["total"]:
            return filas


def _caja_valida(caja: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    oeste, sur, este, norte = caja
    if not (oeste < este and sur < norte):
        raise ZonaMuyGrande("bbox va como oeste,sur,este,norte: el oeste menor que el este y el sur menor que el norte.")
    centro_lat = (sur + norte) / 2
    medio = distancia_m(centro_lat, (oeste + este) / 2, norte, este)
    if medio > RADIO_MAXIMO_M * 1.5:
        raise ZonaMuyGrande(f"El rectángulo es muy grande: su media diagonal mide {round(medio / 1000, 1)} km y el "
                            f"tope es {RADIO_MAXIMO_M * 1.5 / 1000:g} km. Para más, usa la descarga por comuna.")
    return caja


def consultar(recurso: str, *, lat: float | None = None, lon: float | None = None, radio_m: float = 1000,
              bbox: tuple[float, float, float, float] | None = None, filtros: dict[str, str] | None = None,
              q: str = "", limite: int = recursos.LIMITE_DEFECTO, desde: int = 0) -> dict[str, Any]:
    """Lo de un recurso en un círculo (lat, lon, radio_m) o en un rectángulo (bbox), juntando todas las comunas."""
    r = recursos.CATALOGO.get(recurso)
    if r is None:
        raise recursos.RecursoDesconocido(recurso, recursos._sugerir(recurso))
    if recurso not in recursos.PUNTUALES:
        raise RecursoNoPuntual(recurso)
    if bbox is not None:
        caja = _caja_valida(bbox)
        centro = ((caja[1] + caja[3]) / 2, (caja[0] + caja[2]) / 2)
        zona: dict[str, Any] = {"tipo": "rectangulo", "bbox": list(caja)}
    elif lat is not None and lon is not None:
        radio_m = float(radio_m or 1000)
        if radio_m > RADIO_MAXIMO_M:
            raise ZonaMuyGrande(f"El radio máximo es {RADIO_MAXIMO_M} m.")
        caja = caja_de_circulo(lat, lon, radio_m)
        centro = (lat, lon)
        zona = {"tipo": "circulo", "centro": {"lat": lat, "lon": lon}, "radio_m": radio_m}
    else:
        raise ZonaMuyGrande("Falta la zona: lat y lon (con radio), o bbox.")

    tocadas = comunas_en_caja(caja)
    avisos: list[str] = []
    no_sabemos: list[dict[str, str]] = []
    if len(tocadas) > MAX_COMUNAS:
        tocadas.sort(key=lambda c: distancia_m(centro[0], centro[1], *(c.get("centroide") or [0, 0])[::-1])
                     if c.get("centroide") else 1e12)
        avisos.append(f"La zona toca {len(tocadas)} comunas: se leyeron las {MAX_COMUNAS} más cercanas al centro.")
        tocadas = tocadas[:MAX_COMUNAS]
    sin_precarga = [c["nombre"] for c in tocadas if not c.get("precargada")]
    if sin_precarga:
        no_sabemos.append({"que": f"{r.titulo} de {', '.join(sin_precarga)}",
                           "por_que": "Esas comunas no están entre las precargadas.",
                           "como": "Agregarlas a hif/lentes/capitales.py y correr la precarga."})

    poligonos = {str(p.get("cut")): (p, g) for p, g, _ in _limites()}
    candidatas = [poligonos[c["cut"]] for c in tocadas if c.get("cut") in poligonos]
    vistas: set[tuple] = set()
    filas: list[dict[str, Any]] = []
    fuentes: dict[tuple, dict[str, Any]] = {}
    consultados: list[str] = []
    sin_punto = 0
    for c in tocadas:
        if not c.get("precargada"):
            continue
        for f in _todas_las_filas(c["slug"], recurso, filtros, q, fuentes, consultados):
            if not (isinstance(f.get("lat"), (int, float)) and isinstance(f.get("lon"), (int, float))):
                sin_punto += 1
                continue
            if bbox is not None:
                if not (caja[0] <= f["lon"] <= caja[2] and caja[1] <= f["lat"] <= caja[3]):
                    continue
            k = _clave_fila(recurso, f)
            if k in vistas:
                continue
            d = distancia_m(centro[0], centro[1], f["lat"], f["lon"])
            if bbox is None and d > radio_m:
                continue
            vistas.add(k)
            fila = {key: v for key, v in f.items() if key not in ("en_comuna", "distancia_m")}
            fila["comuna"] = _comuna_de_fila(f["lat"], f["lon"], candidatas) or f.get("comuna") or ""
            fila["distancia_m"] = round(d)
            filas.append(fila)
    if sin_punto:
        avisos.append(f"{sin_punto} filas sin coordenadas no se pueden ubicar y quedaron fuera.")
    filas.sort(key=lambda f: f["distancia_m"])

    limite = max(1, min(int(limite or recursos.LIMITE_DEFECTO), recursos.LIMITE_MAXIMO))
    desde = max(0, int(desde or 0))
    pagina = filas[desde:desde + limite]
    certezas = {f.get("certeza") for f in filas if f.get("certeza")}
    por_comuna: dict[str, int] = {}
    for f in filas:
        por_comuna[f["comuna"] or "sin comuna"] = por_comuna.get(f["comuna"] or "sin comuna", 0) + 1
    return {
        "zona": zona, "recurso": r.id, "titulo": r.titulo, "descripcion": r.descripcion,
        "comunas": [{"slug": c["slug"], "nombre": c["nombre"], "cut": c.get("cut"), "precargada": c["precargada"]}
                    for c in tocadas],
        "total": len(filas), "desde": desde, "mostrados": len(pagina), "datos": pagina,
        "resumen": {"por_comuna": dict(sorted(por_comuna.items(), key=lambda x: -x[1]))},
        "fuentes": list(fuentes.values()),
        "certeza": certezas.pop() if len(certezas) == 1 else ("mixta" if certezas else None),
        "consultado": max(consultados, default=None), "no_sabemos": no_sabemos, "avisos": avisos,
        "filtros_posibles": list(r.filtros),
        "hay_mas": desde + limite < len(filas),
    }
