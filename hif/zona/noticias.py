"""Noticias recientes de un lugar, buscadas con Firecrawl en los diarios (no con una IA).

    pista(pregunta, comuna)  ─▶ las noticias sobre lo que la persona preguntó («¿qué pasó con el agua en Vitacura?»),
                                con sus palabras clave; si en el último mes hay poco, mira el último año
    del_radar(comuna)        ─▶ las de la comuna sobre los temas del radar: agua, incendios, inundaciones, vertederos…

Cada búsqueda trae los titulares de los diarios del último tiempo, con su enlace y cuándo se publicaron, y cuesta 2
créditos de Firecrawl: una investigación hace de tres a seis (la pregunta, hasta tres palabras sueltas si hace falta,
lo último de la comuna y sus emergencias del año), de 6 a 12 créditos. Lo que se muestra es **el titular tal
como lo escribió el medio**, con su bajada si viene: aquí no
redacta ninguna IA, así que no hay frase que no esté en la fuente. La prensa nunca se presenta como dato oficial
(hif/zona/radar.py): va con su medio, su fecha y su enlace.

Reemplaza a la búsqueda web de Mistral (hif/zona/llm.py · `buscar_web`) cuando hay Firecrawl; aquella queda de
respaldo. Una misma búsqueda no se paga dos veces en una hora.
"""
from __future__ import annotations

import logging
import os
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
_VEHICULO = re.compile(r"\b(bus|micro|auto|autom[oó]vil|veh[ií]culo|cami[oó]n|moto)\b", re.I)

log = logging.getLogger(__name__)

_cache: dict[tuple[str, str], tuple[float, list[dict[str, Any]]]] = {}
_candado = threading.Lock()


CREDITOS_POR_BUSQUEDA = 2
_gasto: dict[str, int] = {}  # créditos gastados por día en el sitio público


def disponible() -> bool:
    """Hay Firecrawl y no es el sitio público, o es el sitio público con las noticias encendidas
    (ZONA_PUBLICO_NOTICIAS=1) y le queda cupo del día."""
    if paginas.disponible():
        return True
    from hif import config
    from hif.zona import publico
    return (publico.noticias() and not config.missing("firecrawl") and os.environ.get("ZONA_FIRECRAWL", "1") != "0"
            and _gasto.get(date.today().isoformat(), 0) < publico.tope_noticias_dia())


def _cobrar(creditos: int = CREDITOS_POR_BUSQUEDA) -> bool:
    """En el sitio público, anota los créditos de una búsqueda o una lectura. False si no caben en el tope del día."""
    from hif.zona import publico
    if not publico.activo():
        return True
    hoy = date.today().isoformat()
    with _candado:
        if _gasto.get(hoy, 0) + creditos > publico.tope_noticias_dia():
            return False
        _gasto[hoy] = _gasto.get(hoy, 0) + creditos
        for dia in [d for d in _gasto if d != hoy]:
            del _gasto[dia]
    return True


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


ESPERA_MAX_S = 25  # lo más que se espera a que Firecrawl libere el minuto
_REINTENTAR_EN = re.compile(r"retry after (\d+)\s*s", re.I)


def _con_espera(llamada):
    """Firecrawl limita las búsquedas por minuto según el plan (unas 10 en el actual: probado el 8-dic-2026). Si responde
    429 y dice en cuántos segundos se libera, espera ese tiempo una vez y reintenta; si no, el error sigue su curso."""
    from hif.http import ServiceError
    try:
        return llamada()
    except ServiceError as exc:
        m = _REINTENTAR_EN.search(str(exc))
        if exc.status != 429 or not m or int(m.group(1)) > ESPERA_MAX_S:
            raise
        log.info("Noticias: Firecrawl pidió esperar %s s (límite por minuto).", m.group(1))
        time.sleep(int(m.group(1)) + 1)
        return llamada()


def buscar(consulta: str, ventana: str = VENTANA, limite: int = 10) -> list[dict[str, Any]]:
    """Los titulares de los diarios para una consulta, en Chile. Con caché de una hora."""
    from hif.services import firecrawl
    clave = (consulta, ventana)
    with _candado:
        if (guardado := _cache.get(clave)) and time.monotonic() - guardado[0] < CACHE_S:
            return guardado[1]
    filas: list[dict[str, Any]] = []
    for _ in range(2):  # a veces el buscador responde vacío: se pregunta una vez más
        if not _cobrar():  # el tope diario del sitio público
            log.warning("Noticias: se acabó el cupo de créditos del día en el sitio público.")
            break
        datos = _con_espera(lambda: firecrawl.search(consulta, limite, sources=["news"], country="CL", tbs=ventana,
                                                     timeout=paginas.TIMEOUT_MS))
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


# Palabras que no dicen de qué trata la pregunta. El buscador exige todas las palabras de la consulta: con la pregunta
# entera («qué pasó con la infestación de conejos en Las Condes») no encontraba nada (probado el 8-dic-2026).
_RELLENO = frozenset("""
a al ante bajo cerca como con contra cual cuales cuando cuanto cuantos de del desde donde el ella ellas ellos en entre
era es esa ese eso esta estan este esto fue ha han hay la las le les lo los mas me mi mis muy nos o para pero por que
quien se sea ser si sido sin sobre son su sus te tiene tienen tu tus un una unas uno unos va van y ya yo
paso pasa pasara pasado ocurre ocurrio sucede sucedio queda quedo dicen dice sabe saber saben puedo puede podria
noticia noticias ultimo ultima ultimos ultimas reciente recientes hoy ayer ahora vez algo alguna alguno mucho mucha
barrio comuna sector zona vivo vive aqui alla ahi caso tema hace hacer hizo cosa cosas
hubo habia habra calle calles direccion ubicacion lugar fecha nombre quienes exactamente exacta exacto
""".split())
MAX_CLAVES_SUELTAS = 3  # en la segunda vuelta, cuántas palabras se buscan una por una
MIN_NOTICIAS = 2        # con menos que esto en el último mes, se mira el último año


def palabras_clave(pregunta: str, comuna: str = "") -> list[str]:
    """Las palabras que dicen de qué trata la pregunta, sin relleno ni la comuna, en su orden."""
    sin_comuna = set(radar._sin_tildes(comuna).lower().split())
    claves: list[str] = []
    for palabra in re.findall(r"[0-9a-záéíóúüñ]+", (pregunta or "").lower()):
        llana = radar._sin_tildes(palabra)
        if len(llana) < 3 or llana in _RELLENO or llana in sin_comuna or palabra in claves:
            continue
        claves.append(palabra)
    return claves[:8]


def _raiz(palabra: str) -> str:
    llana = radar._sin_tildes(palabra).lower()
    return llana[:5] if len(llana) > 5 else llana.rstrip("s") or llana


def _sobre_la_pregunta(hs: list[Hecho], claves: list[str]) -> list[Hecho]:
    """Solo las noticias que nombran algo de lo preguntado: «conejos» deja fuera la ola de calor del mismo canal."""
    if not claves:
        return hs
    raices = {_raiz(c) for c in claves}
    return [h for h in hs if any(r in radar._sin_tildes(h.texto).lower() for r in raices)]


def pista(pregunta: str, comuna: str, hoy: date | None = None) -> list[Hecho]:
    """Las noticias sobre lo que la persona preguntó, en su comuna.

    Primero todas las palabras clave con la comuna, en el último mes. Si eso trae menos de MIN_NOTICIAS sobre el tema,
    cada palabra clave sola con la comuna, en el último año: una historia de febrero a agosto («los conejos de Las
    Condes») se encuentra aunque este mes no haya salido nada. Cada búsqueda cuesta 2 créditos y no se repite en una
    hora (caché de `buscar`)."""
    hoy = hoy or datetime.now().date()
    claves = palabras_clave(pregunta, comuna)
    if not claves and not comuna:
        return []
    tema = tema_de(" ".join(claves))

    def consulta(*palabras: str) -> str:
        return " ".join([*palabras, comuna]).strip()

    def sobre(filas: list[dict[str, Any]]) -> list[Hecho]:
        return _sobre_la_pregunta(hechos(filas, "pista", hoy, comuna=comuna, tema_pregunta=tema), claves)

    filas = buscar(consulta(*claves))
    encontradas = sobre(filas)
    if len(encontradas) >= MIN_NOTICIAS or not claves:
        return encontradas
    sueltas = claves[:MAX_CLAVES_SUELTAS] if len(claves) > 1 else claves
    with ThreadPoolExecutor(max_workers=len(sueltas)) as grupo:
        del_anio = list(grupo.map(lambda c: buscar(consulta(c), VENTANA_RADAR), sueltas))
    return sobre(filas + [f for lote in del_anio for f in lote])


def del_radar(comuna: str, hoy: date | None = None) -> list[Hecho]:
    """Las noticias de la comuna que tocan un tema del radar (agua, incendios, inundaciones, residuos…): lo último que
    se publicó de la comuna en un mes y sus emergencias de 12 meses. Dos búsquedas, a la vez."""
    hoy = hoy or datetime.now().date()
    if not comuna:
        return []
    with ThreadPoolExecutor(max_workers=2) as grupo:
        ahora, del_anio = grupo.map(lambda b: buscar(*b), ((comuna, VENTANA), (f"{comuna} {PALABRA_RADAR}", VENTANA_RADAR)))
    return hechos(ahora + del_anio, "radar", hoy, comuna=comuna, solo_comuna=True, con_tema=True)


# ---------- la respuesta desde la prensa: leer la noticia y copiar la frase que responde ----------

CREDITOS_LECTURA = 5   # Firecrawl: leer una página y preguntarle (formato `query`)
MAX_LECTURAS = 3       # cuántas noticias se leen como mucho por pregunta
MAX_FRASE = 400
_lecturas: dict[tuple[str, str], tuple[float, str, str]] = {}


def _normal(texto: str) -> str:
    return " ".join(radar._sin_tildes(texto or "").replace("*", "").replace("_", "").split()).lower()


def _textual(respuesta: str, pagina: str) -> str:
    """Lo de la respuesta que está tal cual en la página, párrafo por párrafo; '' si nada calza. Así ninguna frase que
    no esté en la noticia llega a la pantalla."""
    pagina_n = _normal(pagina)
    buenos = []
    for parrafo in re.split(r"\n", respuesta or ""):
        limpio = parrafo.strip().strip('"«»“”').strip()
        if len(limpio) >= 20 and _normal(limpio) in pagina_n:
            buenos.append(limpio)
        if sum(map(len, buenos)) >= MAX_FRASE:
            break
    frase = " ".join(buenos)
    if len(frase) > MAX_FRASE:  # hasta la última frase completa que cabe
        corte = frase[:MAX_FRASE]
        fin = max(corte.rfind(". "), corte.rfind("? "), corte.rfind("! "))
        frase = corte[:fin + 1] if fin > 60 else corte.rsplit(" ", 1)[0] + "…"
    return frase


# Qué tiene que traer la frase según lo que se pregunta. Firecrawl a veces devuelve una frase textual de la noticia
# que habla del tema pero no responde («¿en qué calle?» ▸ «maquinaria pesada intervino un terreno», T13, 8-dic-2026).
_PIDE = (
    (re.compile(r"\b(calle|calles|direccion|donde|ubicacion|esquina|avenida|sector|lugar)\b"),
     re.compile(r"\b(calle|avenida|av\.|pasaje|esquina|cuadrante|interseccion|ubicad[oa]|frente a|"
                r"altura de|camino|ruta|villa|poblacion|plaza|parque|cerro|rio|calles?)\b")),
    (re.compile(r"\b(cuando|fecha|que dia|que ano|desde cuando|hasta cuando)\b"),
     re.compile(r"\b(\d{1,2} de \w+|enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|"
                r"diciembre|20\d\d|19\d\d|ayer|hoy|lunes|martes|miercoles|jueves|viernes|sabado|domingo|hace \w+)\b")),
    (re.compile(r"\b(cuantos|cuantas|cuanto|cuanta|que cantidad|numero de)\b"),
     re.compile(r"\d|\b(un|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|cien|mil|cientos|miles|decenas)\b")),
)


def responde_lo_pedido(pregunta: str, frase: str) -> bool:
    """¿La frase trae lo que la pregunta pide? «¿En qué calle…?» pide un lugar; «¿cuándo…?», una fecha; «¿cuántos…?»,
    un número. Una pregunta sin esas palabras acepta cualquier frase textual."""
    p, f = _normal(pregunta), _normal(frase)
    return all(trae.search(f) for pide, trae in _PIDE if pide.search(p))


def _leer(url: str, pregunta: str) -> tuple[str, str]:
    """(respuesta, página) de Firecrawl, con caché de una hora: la misma pregunta a la misma noticia no se paga dos
    veces."""
    from hif.services import firecrawl
    clave = (url, _normal(pregunta))
    with _candado:
        if (g := _lecturas.get(clave)) and time.monotonic() - g[0] < CACHE_S:
            return g[1], g[2]
    if not _cobrar(CREDITOS_LECTURA):
        log.warning("Noticias: no queda cupo del día para leer una noticia en el sitio público.")
        return "", ""
    pedido = (f"{pregunta.strip()} — Copia la frase de la noticia que responde exactamente esto. Si la noticia no lo "
              "dice, no respondas.")
    respuesta, pagina = _con_espera(lambda: firecrawl.preguntar_pagina(url, pedido))
    with _candado:
        _lecturas[clave] = (time.monotonic(), respuesta, pagina)
        if len(_lecturas) > 200:
            _lecturas.pop(next(iter(_lecturas)))
    return respuesta, pagina


def desde_la_prensa(pregunta: str, hs: list[Hecho], comuna: str = "") -> dict[str, Any] | None:
    """Cuando no hay una respuesta escrita: lee las noticias que mejor calzan con la pregunta y devuelve la frase de la
    noticia que la responde, copiada tal cual, con su medio, fecha y enlace. None si ninguna lo dice.

    Firecrawl lee la noticia y elige la frase (modo `directQuote`, 5 créditos por noticia, hasta MAX_LECTURAS). El
    código comprueba que la frase esté textual en la noticia (`_textual`): lo que no calza no se muestra. Es prensa,
    no dato oficial, y así se presenta. Caso real (8-dic-2026): «¿en qué calle de Las Condes hubo una infestación de
    conejos?» ▸ La Tercera: «…un sitio eriazo ubicado en el cuadrante conformado por Visviri, Alonso de Camargo y
    Padre Hurtado»."""
    claves = palabras_clave(pregunta, comuna)
    if not claves or not hs or not disponible():
        return None
    # Solo preguntas que piden algo concreto (un lugar, una fecha, una cantidad): ahí se puede comprobar que la frase
    # lo trae. A una pregunta abierta («¿qué le hacen las salmoneras al mar?») Firecrawl devuelve una frase textual
    # que habla del tema pero no responde (9-dic-2026): para esas quedan los titulares y el botón de pedir.
    p = _normal(pregunta)
    if not any(pide.search(p) for pide, _ in _PIDE):
        return None
    raices = {_raiz(c) for c in claves}

    def calce(h: Hecho) -> tuple[int, str]:
        texto = radar._sin_tildes(h.texto).lower()
        return sum(r in texto for r in raices), h.fecha

    candidatas = sorted((h for h in hs if h.busqueda == "pista" and h.referencias and calce(h)[0]), key=calce,
                        reverse=True)[:MAX_LECTURAS]
    for h in candidatas:
        ref = h.referencias[0]
        try:
            respuesta, pagina = _leer(ref.url, pregunta)
        except Exception as exc:  # noqa: BLE001  (una noticia que no se puede leer no bota la respuesta)
            log.info("Noticias: no se pudo leer %s (%s)", ref.url, exc)
            continue
        frase = _textual(respuesta, pagina)
        if frase and not responde_lo_pedido(pregunta, frase):
            log.info("Noticias: la frase de %s no trae lo que pide la pregunta; se sigue con la siguiente.", ref.medio)
            continue
        if frase:
            return {"frase": frase, "medio": ref.medio, "url": ref.url, "titulo": ref.titulo, "fecha": h.fecha,
                    "fuente": "Prensa, leída con Firecrawl. No es dato oficial."}
    return None

