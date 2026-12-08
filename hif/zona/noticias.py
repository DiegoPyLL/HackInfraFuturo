"""Noticias recientes de un lugar, buscadas con Firecrawl en los diarios (no con una IA).

    pista(pregunta, comuna)  ─▶ las noticias sobre lo que la persona preguntó («¿qué pasó con el agua en Vitacura?»)
    del_radar(comuna)        ─▶ las de la comuna sobre los temas del radar: agua, incendios, inundaciones, vertederos…

Cada búsqueda trae los titulares de los diarios del último tiempo, con su enlace y cuándo se publicaron, y cuesta 2
créditos de Firecrawl: una investigación hace tres (la pregunta, lo último de la comuna y sus emergencias del año),
6 créditos en total. Lo que se muestra es **el titular tal como lo escribió el medio**, con su bajada si viene: aquí no
redacta ninguna IA, así que no hay frase que no esté en la fuente. La prensa nunca se presenta como dato oficial
(hif/zona/radar.py): va con su medio, su fecha y su enlace.

Reemplaza a la búsqueda web de Mistral (hif/zona/llm.py · `buscar_web`) cuando hay Firecrawl; aquella queda de
respaldo. Una misma búsqueda no se paga dos veces en una hora.
"""
from __future__ import annotations

import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

import httpx

from hif.http import USER_AGENT
from hif.zona import paginas, radar
from hif.zona.tipos import Hecho, Referencia

MAX_HECHOS = 6
MAX_BAJADA = 220
VENTANA = "qdr:m"       # el último mes: lo que está pasando ahora
VENTANA_RADAR = "qdr:y"  # el radar mira 12 meses, como hif/zona/radar.py
CACHE_S = 3600
# Las búsquedas van con palabras sueltas. Con «OR» o paréntesis el buscador devuelve enlaces de paso de Google en vez
# del enlace del diario, y muchos no se pueden resolver (probado el 7-dic-2026).
PALABRA_RADAR = "emergencia"
# Redes sociales y video: no son diarios.
NO_SON_MEDIOS = ("instagram.com", "facebook.com", "x.com", "twitter.com", "tiktok.com", "youtube.com", "linkedin.com")

_UNIDAD = {"minute": 0, "min": 0, "hour": 0, "hora": 0, "day": 1, "dia": 1, "week": 7, "semana": 7,
           "month": 30, "mes": 30, "year": 365, "año": 365}  # en días
_RELATIVA = re.compile(r"(?:hace\s+)?(\d+|an?|una?)\s+(minute|min|hour|hora|day|d[ií]a|week|semana|month|mes|year|año)", re.I)
_EN_URL = re.compile(r"/(20\d\d)/(\d{1,2})/(\d{1,2})(?:/|$)")
_MESES = {m: i for i, nombres in enumerate((("jan", "ene"), ("feb",), ("mar",), ("apr", "abr"), ("may",), ("jun",),
                                            ("jul",), ("aug", "ago"), ("sep", "set"), ("oct",), ("nov",), ("dec", "dic")),
                                           start=1) for m in nombres}
_ABSOLUTA = re.compile(r"(?:(\d{1,2})\s+(?:de\s+)?([a-záéí]{3})[a-z]*\.?,?\s+(?:de\s+)?(20\d\d))|"
                       r"(?:([a-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(20\d\d))", re.I)
_COLA_MEDIO = re.compile(r"\s+[-|–—]\s+[^-|–—]{2,40}$")
# El clasificador del radar mira primero «planta» (industrial): una planta de agua potable es un tema de agua.
_AGUA = re.compile(r"agua potable|suministro de agua|cortes? de agua|aguas andinas|sanitaria|calidad de(?:l| las)? aguas?|"
                   r"aguas del|r[ií]o mapocho", re.I)
# Un bus o un auto que se quema no es un incendio forestal ni de interfaz.
_VEHICULO = re.compile(r"(bus|micro|auto|autom[oó]vil|veh[ií]culo|cami[oó]n|moto)", re.I)

_cache: dict[tuple[str, str], tuple[float, list[dict[str, Any]]]] = {}
_candado = threading.Lock()


def disponible() -> bool:
    """Hay Firecrawl y no es el sitio público."""
    return paginas.disponible()


# ---------- la fecha y el texto de cada noticia ----------

def fecha_de(cuando: str, url: str, hoy: date) -> str:
    """La fecha de publicación (aaaa-mm-dd). Primero la que trae el enlace, que es exacta; si no, lo que dice el
    buscador («3 days ago», «hace 2 semanas», «1 dic 2026»). '' si no se puede saber."""
    if m := _EN_URL.search(url or ""):
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
        except ValueError:
            pass
    t = (cuando or "").strip().lower()
    if not t:
        return ""
    if t in ("yesterday", "ayer"):
        return (hoy - timedelta(days=1)).isoformat()
    if m := _RELATIVA.search(t):
        n = int(m.group(1)) if m.group(1).isdigit() else 1  # «a day ago», «hace una semana»
        return (hoy - timedelta(days=n * _UNIDAD[m.group(2).lower().replace("í", "i")])).isoformat()
    if m := _ABSOLUTA.search(t):
        dia, mes, anio = (m.group(1), m.group(2), m.group(3)) if m.group(1) else (m.group(5), m.group(4), m.group(6))
        try:
            return date(int(anio), _MESES[mes.lower()[:3]], int(dia)).isoformat()
        except (KeyError, ValueError):
            return ""
    return radar._fecha(t)


def tema_de(texto: str) -> str:
    """El tema del radar de una noticia, con dos ajustes para titulares: el agua potable y los vehículos."""
    if _AGUA.search(texto):
        return "agua"
    tema = radar.tema_de(texto)
    return "" if tema == "incendios" and _VEHICULO.search(texto) else tema


def _frase(texto: str) -> str:
    limpio = " ".join((texto or "").replace("**", "").split())
    return limpio if limpio.rstrip("\"”»'")[-1:] in ("", ".", "?", "!", "…") else limpio + "."


def _bajada(texto: str) -> str:
    """La bajada del medio, hasta la última frase que cabe; si viene cortada («…»), solo sus frases completas."""
    limpio = " ".join((texto or "").split())
    if not limpio:
        return ""
    corte = limpio[:MAX_BAJADA]
    fin = max(corte.rfind(". "), corte.rfind("? "), corte.rfind("! "))
    if len(limpio) <= MAX_BAJADA and limpio[-1] in ".?!":
        return limpio
    return corte[:fin + 1] if fin > 40 else ""


def hechos(filas: list[dict[str, Any]], busqueda: str, hoy: date, *, comuna: str = "", solo_comuna: bool = False,
           con_tema: bool = False, tema_pregunta: str | None = None) -> list[Hecho]:
    """Resultados de la búsqueda de noticias ▸ hechos con su enlace. El texto es el titular del medio, literal.

    Las que nombran la comuna van primero; con `solo_comuna`, las demás se descartan (el radar no cuenta lo que pasó
    en otra comuna). `con_tema` deja solo las que tocan un tema del radar. `tema_pregunta` (el tema de lo que preguntó
    la persona, '' si no tiene) deja pasar una noticia que no nombra la comuna solo si es de ese mismo tema: así entra
    «Aguas Andinas detuvo seis plantas» a una pregunta por el agua en Vitacura, y no «Cortes de luz en Osorno»."""
    clave = radar._sin_tildes(comuna).lower()
    propias: list[Hecho] = []
    otras: list[Hecho] = []
    vistos: set[str] = set()
    for f in filas:
        url, titulo = str(f.get("url") or "").strip(), _COLA_MEDIO.sub("", " ".join(str(f.get("title") or "").split()))
        if not url.startswith("http") or len(titulo) < 15 or url in vistos or titulo.lower() in vistos:
            continue
        if radar._medio(url).endswith(NO_SON_MEDIOS):
            continue
        bajada = _bajada(str(f.get("snippet") or f.get("description") or ""))
        todo = f"{titulo} {bajada}"
        tema = tema_de(todo)
        if con_tema and not tema:
            continue
        nombra = bool(clave) and clave in radar._sin_tildes(todo).lower()
        if not nombra and (solo_comuna or (tema_pregunta is not None and (not tema or tema != tema_pregunta))):
            continue
        vistos.update((url, titulo.lower()))
        hecho = Hecho(_frase(titulo) + (f" {bajada}" if bajada else ""), fecha_de(str(f.get("date") or ""), url, hoy),
                      tema, busqueda, [Referencia(titulo[:200], url, radar._medio(url))])
        (propias if nombra else otras).append(hecho)
    orden = sorted(propias, key=lambda h: h.fecha, reverse=True) + sorted(otras, key=lambda h: h.fecha, reverse=True)
    return orden[:MAX_HECHOS]


# ---------- buscar ----------

def _es_de_google(url: str) -> bool:
    u = urlparse(url)
    return (u.hostname or "").removeprefix("www.") == "google.com" and u.path == "/url"


def _destino(url: str) -> str:
    """El enlace del diario detrás de un enlace de paso de Google ('' si Google no lo entrega)."""
    try:
        r = httpx.get(url, headers={"User-Agent": USER_AGENT}, follow_redirects=False, timeout=6)
    except httpx.HTTPError:
        return ""
    destino = r.headers.get("location", "") if r.status_code in (301, 302, 303, 307, 308) else ""
    return destino if destino.startswith("http") and "google." not in (urlparse(destino).hostname or "") else ""


def _con_enlace_propio(filas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Algunos resultados traen un enlace de paso de Google en vez del enlace del diario: se resuelve, y el que no se
    puede resolver se descarta, porque una noticia sin su medio no se puede citar."""
    de_paso = [f for f in filas if _es_de_google(str(f.get("url") or ""))]
    if not de_paso:
        return filas
    with ThreadPoolExecutor(max_workers=min(8, len(de_paso))) as grupo:
        destinos = dict(zip((f["url"] for f in de_paso), grupo.map(_destino, (f["url"] for f in de_paso)), strict=True))
    return [({**f, "url": destinos[f["url"]]} if f.get("url") in destinos else f) for f in filas
            if f.get("url") not in destinos or destinos[f["url"]]]


def buscar(consulta: str, ventana: str = VENTANA, limite: int = 10) -> list[dict[str, Any]]:
    """Los titulares de los diarios para una consulta, en Chile. Con caché de una hora."""
    from hif.services import firecrawl
    clave = (consulta, ventana)
    with _candado:
        if (guardado := _cache.get(clave)) and time.monotonic() - guardado[0] < CACHE_S:
            return guardado[1]
    filas: list[dict[str, Any]] = []
    for _ in range(2):  # a veces el buscador responde vacío: se pregunta una vez más
        datos = firecrawl.search(consulta, limite, sources=["news"], country="CL", tbs=ventana, timeout=paginas.TIMEOUT_MS)
        filas = _con_enlace_propio([f for f in ((datos.get("news") if isinstance(datos, dict) else None) or [])
                                    if isinstance(f, dict)])
        if filas:
            break
    if filas:  # un resultado vacío no se guarda: la próxima consulta vuelve a preguntar
        with _candado:
            _cache[clave] = (time.monotonic(), filas)
            if len(_cache) > 200:
                _cache.pop(next(iter(_cache)))
    return filas


def pista(pregunta: str, comuna: str, hoy: date | None = None) -> list[Hecho]:
    """Las noticias del último mes sobre lo que la persona preguntó, en su comuna."""
    hoy = hoy or datetime.now().date()
    consulta = " ".join(re.sub(r"[¿?¡!«»\"]", " ", pregunta or "").split())[:200]
    if comuna and radar._sin_tildes(comuna).lower() not in radar._sin_tildes(consulta).lower():
        consulta = f"{consulta} {comuna}".strip()
    return hechos(buscar(consulta), "pista", hoy, comuna=comuna, tema_pregunta=tema_de(consulta)) if consulta else []


def del_radar(comuna: str, hoy: date | None = None) -> list[Hecho]:
    """Las noticias de la comuna que tocan un tema del radar (agua, incendios, inundaciones, residuos…): lo último que
    se publicó de la comuna en un mes y sus emergencias de 12 meses. Dos búsquedas, a la vez."""
    hoy = hoy or datetime.now().date()
    if not comuna:
        return []
    with ThreadPoolExecutor(max_workers=2) as grupo:
        ahora, del_anio = grupo.map(lambda b: buscar(*b), ((comuna, VENTANA), (f"{comuna} {PALABRA_RADAR}", VENTANA_RADAR)))
    return hechos(ahora + del_anio, "radar", hoy, comuna=comuna, solo_comuna=True, con_tema=True)
