"""Firecrawl en la recolección de datos: leer las páginas que no tienen API.

Dos recolectores, que corren en paralelo con los demás solo si hay `FIRECRAWL_API_KEY` (y `ZONA_FIRECRAWL` no es 0):

- `plan_web(lugar)`: lo que dice la web municipal sobre el plan regulador comunal. Usa la página conocida en
  `planes.csv` o la que encuentre la búsqueda. A la ficha entra **el extracto literal** de la página, no un resumen,
  para que la explicación lo cite tal cual y el verificador lo compruebe. La fecha es la que dice el texto.
- `seia_web(lugar)`: en comunas sin precarga, las fichas del SEIA que encuentra la búsqueda. El nombre, el titular,
  el estado y la fecha se extraen de la propia ficha (Firecrawl ejecuta el JavaScript que bloquea las peticiones
  directas). Van como ≈: confírmalos en el enlace.

El gasto está acotado: una búsqueda por recolector, hasta 3 fichas del SEIA por consulta y caché de un día (`maxAge`).
"""

from __future__ import annotations

import functools
import os
import re
from typing import Any
from urllib.parse import urlparse

from hif import almacen, config
from hif.http import ServiceError
from hif.services import firecrawl
from hif.zona import lentes, publico, territorio
from hif.zona.tipos import Dato, Lugar

CACHE_MS = 24 * 3600 * 1000  # una página leída hace menos de un día sale de la caché de Firecrawl (no gasta)
MAX_FICHAS = 3
MAX_EXTRACTO = 420
TIMEOUT_MS = 45000
URL_FICHA_SEIA = "https://seia.sea.gob.cl/expediente/ficha/fichaPrincipal.php?id_expediente={id}"
SEA = "Servicio de Evaluación Ambiental (SEA)"
PATRON_PLAN = re.compile(r"plan(es)? regulador(es)?|\bPRC\b", re.I)
# La oración que sigue a una del plan entra si habla de su avance (etapa, fechas, participación).
CONTEXTO_PLAN = re.compile(r"anteproyecto|imagen objetivo|consulta|participaci|audiencia|aprob|etapa|"
                           r"promulga|publica|vigen|\b20\d\d\b", re.I)

ESQUEMA_SEIA = {
    "type": "object",
    "properties": {
        "nombre": {"type": "string", "description": "Nombre del proyecto, tal como aparece en la ficha"},
        "titular": {"type": "string", "description": "Titular del proyecto"},
        "estado": {"type": "string", "description": "Estado actual en el SEIA, tal como aparece (ej. «En Calificación»)"},
        "fecha_presentacion": {"type": "string", "description": "Fecha de presentación, dd/mm/aaaa"},
        "tipo": {"type": "string", "description": "DIA o EIA"},
        "comuna": {"type": "string", "description": "Comuna o comunas donde se ubica el proyecto"},
    },
    "required": ["nombre", "estado"],
}

_MESES = {m: i for i, m in enumerate(("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                                      "septiembre", "octubre", "noviembre", "diciembre"), start=1)}


def disponible() -> bool:
    return not config.missing("firecrawl") and os.environ.get("ZONA_FIRECRAWL", "1") != "0" and not publico.activo()


# ---------- lectura ----------

def leer(url: str, *, esquema: dict[str, Any] | None = None) -> dict[str, Any]:
    """Una página en markdown (y, con `esquema`, también como JSON extraído de la página)."""
    formatos: list[Any] = ["markdown"]
    opciones: dict[str, Any] = {"onlyMainContent": True, "maxAge": CACHE_MS, "timeout": TIMEOUT_MS, "blockAds": True}
    if esquema:
        formatos.append({"type": "json", "schema": esquema})
        opciones["checkPromptInjection"] = True  # el JSON lo arma un modelo leyendo la página
    return firecrawl.scrape(url, tuple(formatos), **opciones)


def buscar(consulta: str, *, dominios: tuple[str, ...] = (), limite: int = 5, contenido: bool = True,
           tbs: str = "") -> list[dict[str, Any]]:
    """Búsqueda web en Chile. Con `contenido`, cada resultado trae su página en markdown."""
    opciones: dict[str, Any] = {"country": "CL", "timeout": TIMEOUT_MS, "ignoreInvalidURLs": True}
    if dominios:
        opciones["includeDomains"] = list(dominios)
    if tbs:
        opciones["tbs"] = tbs
    if contenido:
        opciones["scrapeOptions"] = {"formats": ["markdown"], "onlyMainContent": True, "maxAge": CACHE_MS}
    datos = firecrawl.search(consulta, limite, **opciones)
    return (datos.get("web") if isinstance(datos, dict) else datos) or []


# ---------- extractos literales ----------

def texto_plano(markdown: str) -> str:
    """Markdown a texto: sin imágenes, con el texto de los enlaces y sin marcas. Las palabras quedan tal cual."""
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", markdown or "")
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"[#>*_`|]+", " ", t)
    return re.sub(r"[ \t ]+", " ", t)


def _oraciones(texto: str) -> list[str]:
    partes = re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])|\n+", texto)
    return [p.strip(" -•·") for p in partes if len(p.strip()) >= 30]


def fecha_en(texto: str) -> str:
    """La fecha más reciente que aparece en el texto, en ISO («13 de junio de 2026», «13/06/2026», «2026-06-13»)."""
    fechas = []
    for d, m, a in re.findall(r"(\d{1,2})\s+de\s+(" + "|".join(_MESES) + r")\s+(?:de|del)?\s*(\d{4})", texto, re.I):
        fechas.append(f"{a}-{_MESES[m.lower()]:02d}-{int(d):02d}")
    for d, m, a in re.findall(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", texto):
        if 1 <= int(m) <= 12:
            fechas.append(f"{a}-{int(m):02d}-{int(d):02d}")
    fechas += [f"{a}-{m}-{d}" for a, m, d in re.findall(r"\b(\d{4})-(\d{2})-(\d{2})\b", texto)]
    return max(fechas) if fechas else ""


def extracto(markdown: str, patron: re.Pattern[str], contexto: re.Pattern[str] | None = None,
             maximo: int = 2) -> tuple[str, str]:
    """Las primeras oraciones que calzan con `patron` (y la contigua que calza con `contexto`), literales, hasta
    MAX_EXTRACTO caracteres; y la fecha más reciente que mencionan."""
    elegidas: list[str] = []
    previa = False
    for o in _oraciones(texto_plano(markdown)):
        sirve = bool(patron.search(o)) or (previa and contexto is not None and bool(contexto.search(o)))
        previa = sirve
        if sirve and o not in elegidas:
            if elegidas and len(" ".join(elegidas + [o])) > MAX_EXTRACTO:
                break
            elegidas.append(o[:MAX_EXTRACTO])
            if len(elegidas) >= maximo:
                break
    texto = " ".join(elegidas)
    return texto, fecha_en(texto)


def _dominio(url: str) -> str:
    return (urlparse(url).hostname or "").removeprefix("www.")


def _iso(texto: str) -> str:
    return fecha_en(texto or "")


# ---------- recolectores ----------

def _municipal(url: str, comuna: str) -> int:
    """Orden de preferencia: sitio de la municipalidad o del Estado primero, prensa después."""
    d = _dominio(url)
    return 0 if (territorio.clave(comuna).replace("-", "") in d.replace("-", "") or "muni" in d
                 or d.endswith("gob.cl")) else 1


def _con_comuna(funcion):
    """Lo que se lea adentro queda en el almacén (hif/almacen.py) con la comuna del lugar."""
    @functools.wraps(funcion)
    def envuelta(lugar: Lugar, *args: Any, **kwargs: Any):
        with almacen.contexto(comuna=lugar.comuna or ""):
            return funcion(lugar, *args, **kwargs)
    return envuelta


@_con_comuna
def plan_web(lugar: Lugar) -> list[Dato]:
    plan = territorio.plan_conocido(lugar.comuna)
    if plan and plan.url and not plan.url.lower().endswith(".pdf"):
        pagina = leer(plan.url)
        paginas = [{**pagina, "url": plan.url, "title": (pagina.get("metadata") or {}).get("title", "")}]
    else:
        paginas = buscar(f"plan regulador comunal {lugar.comuna} actualización", limite=4, tbs="qdr:y")
        paginas = sorted((p for p in paginas if lugar.comuna.lower() in (p.get("markdown") or "").lower()),
                         key=lambda p: _municipal(p.get("url", ""), lugar.comuna))
    datos: list[Dato] = []
    for p in paginas:
        texto, fecha = extracto(p.get("markdown") or "", PATRON_PLAN, CONTEXTO_PLAN)
        if not texto:
            continue
        url = p.get("url") or ""
        titulo = (p.get("title") or "").strip() or _dominio(url)
        datos.append(Dato(f"plan_web.{len(datos)}", capa="norma", etiqueta="Plan regulador en la web",
                          valor=texto, fuente=f"{titulo} · {_dominio(url)} (leído con Firecrawl)", url=url, fecha=fecha,
                          responsable=plan.responsable if plan else _dominio(url), certeza="aproximado",
                          advertencia="Texto de una página web, no del Diario Oficial: confírmalo con la municipalidad.",
                          extra={"lector": "firecrawl"}))
        if len(datos) >= 2:
            break
    if not datos:
        return [Dato("plan_web.0", capa="norma", etiqueta="Plan regulador en la web", certeza="sin_dato",
                     valor=f"No encontramos en la web una página que hable del plan regulador de {lugar.comuna}.",
                     fuente="Búsqueda web con Firecrawl", url="https://www.firecrawl.dev")]
    return datos


def _id_expediente(url: str) -> str:
    m = re.search(r"id_expediente=(\d+)", url or "")
    return m.group(1) if m else ""


@_con_comuna
def seia_web(lugar: Lugar) -> list[Dato]:
    """Fichas del SEIA de la comuna (solo donde no hay precarga: ahí ya está el SEIA completo)."""
    if lentes.precarga_para(lugar.comuna):
        return []
    resultados = buscar(f"{lugar.comuna} proyecto evaluación ambiental", dominios=("seia.sea.gob.cl",), limite=8,
                        contenido=False)
    ids = list(dict.fromkeys(i for r in resultados if (i := _id_expediente(r.get("url", "")))))
    titulos = {_id_expediente(r.get("url", "")): r.get("title") or "" for r in resultados}
    datos: list[Dato] = []
    for id_ in ids[:MAX_FICHAS]:
        url = URL_FICHA_SEIA.format(id=id_)
        try:
            j = leer(url, esquema=ESQUEMA_SEIA).get("json") or {}
        except ServiceError:
            j = {}
        comuna_ficha = str(j.get("comuna") or "")
        if comuna_ficha and territorio.clave(lugar.comuna) not in territorio.clave(comuna_ficha):
            continue  # la búsqueda trajo un proyecto de otra comuna
        nombre = str(j.get("nombre") or titulos.get(id_) or f"Expediente {id_}").strip()
        estado = str(j.get("estado") or "").strip()
        titular = str(j.get("titular") or "").strip()
        fecha = _iso(str(j.get("fecha_presentacion") or ""))
        valor = (f"«{nombre}»" + (f", de {titular}," if titular else "") +
                 (f" figura «{estado}» en el SEIA" if estado else " tiene ficha en el SEIA") +
                 (f", presentado el {fecha}" if fecha else "") + ".")
        datos.append(Dato(f"seia_web.{id_}", capa="construccion", etiqueta="Proyecto en el SEIA", valor=valor,
                          fuente="SEIA · ficha del proyecto (leída con Firecrawl)", url=url, fecha=fecha,
                          responsable=SEA, certeza="aproximado",
                          advertencia="Encontrado por búsqueda y leído con Firecrawl: confirma el estado en la ficha.",
                          extra={"id_seia": id_, "estado": estado, "tipo": j.get("tipo") or "", "lector": "firecrawl"}))
    if not datos:
        return [Dato("seia_web.0", capa="construccion", etiqueta="Proyectos en el SEIA", certeza="sin_dato",
                     valor=f"La búsqueda no encontró fichas del SEIA de {lugar.comuna}. Búscalas por comuna en "
                           f"seia.sea.gob.cl.", fuente="Búsqueda web con Firecrawl",
                     url="https://seia.sea.gob.cl/busqueda/buscarProyecto.php")]
    return datos
