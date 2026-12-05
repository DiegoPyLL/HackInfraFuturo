"""Resuelve cualquier ley chilena a un formato único: artículos con texto oficial, versión o fecha de lectura y advertencias.

Orden: normas precargadas (hif/normas/, ej. el Código del Trabajo, que Croma no tiene) → Ley Chile vía Croma.
Una ley se pide por idNorma ("1191554"), por tipo y número ("Ley 21.561", "ley 21561"), por número solo ("21561")
o por un nombre común precargado ("Código del Trabajo").

Además, `transitorios_relacionados` resuelve el caso que más engaña a un agente: un artículo cuyo texto refundido dice
una cosa ("cuarenta horas", art. 22 del Código del Trabajo) mientras una ley posterior gradúa su aplicación en sus
artículos transitorios (Ley 21.561: 44, 42 y 40 horas por etapas). Busca esos transitorios y los devuelve junto al
artículo, para que el agente no responda con un texto que todavía no rige.
"""
from __future__ import annotations

import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any

from hif import mcp
from hif.agente import _etiqueta as _etiqueta_croma
from hif.agente import _nombre, _url_bcn
from hif.http import ServiceError
from hif.normativa import indice

LIMITE_PARTES = 500
MAX_LLAMADAS = 6           # hasta 3.000 partes por norma
CACHE_SEGUNDOS = 6 * 3600
MAX_TRANSITORIO = 4000     # caracteres de un artículo transitorio relacionado (el de la Ley 21.561 tiene ~2.500)
_cache: dict[str, tuple[float, "Norma | None"]] = {}
creditos_gastados = 0      # lo lee el presupuesto del servidor MCP


@dataclass
class Articulo:
    articulo: str
    texto: str
    transitorio: bool = False
    derogado: bool = False
    version_fecha: str | None = None        # fecha de la versión de la que viene este texto (Croma)
    modificaciones: list[str] = field(default_factory=list)  # leyes que lo tocaron (notas al margen de la BCN)
    transitorios: list[dict] | None = None  # transitorios relacionados precalculados en el índice (None = calcular)


@dataclass
class Norma:
    norm_id: str
    nombre: str
    titulo: str
    url: str
    origen: str                             # "croma" | "precargada"
    articulos: list[Articulo]
    version_fecha: str | None = None        # versión vigente según la fuente (None si no la informa)
    leido: str | None = None                # fecha de lectura de una norma precargada
    derogada: bool = False
    parcial: bool = False                   # la norma es más larga que lo leído
    advertencias: list[str] = field(default_factory=list)

    def resumen(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("articulos")
        d["total_articulos"] = len(self.articulos)
        return d


def clave_ley(ley: str) -> str:
    """"Ley 21.561" / "ley 21561" / "21561" -> "Ley 21561"; "1191554" -> "1191554"; otro texto, tal cual."""
    t = " ".join(str(ley).split())
    m = re.fullmatch(r"(?i)(?:ley\s*(?:n[°º.]?\s*)?)?(\d{1,2}\.?\d{3})", t)
    if m and (t.lower().startswith("ley") or len(m.group(1).replace(".", "")) <= 5):
        return f"Ley {m.group(1).replace('.', '')}"
    return t


def _desde_indice(datos: dict) -> Norma:
    return Norma(
        norm_id=datos["norm_id"], nombre=datos["nombre"], titulo=datos.get("titulo") or datos["nombre"],
        url=datos["fuente_url"], origen="precargada", leido=datos.get("leido"), version_fecha=datos.get("version_fecha"),
        articulos=[Articulo(a["articulo"], a["texto"], transitorio=a.get("transitorio", False),
                            modificaciones=a.get("modificaciones", []),
                            transitorios=a.get("transitorios_relacionados")) for a in datos["articulos"]],
        advertencias=[datos["advertencia"]] if datos.get("advertencia") else [])


def _desde_croma(ley: str) -> Norma | None:
    global creditos_gastados
    partes, offset, norma = [], 0, None
    for _ in range(MAX_LLAMADAS):
        creditos_gastados += 1
        datos = mcp.croma_law(ley, offset=offset, limit=LIMITE_PARTES)
        norma = (datos or {}).get("norm")
        if not norma:
            return None
        partes += norma.get("articles") or []
        if not norma.get("has_more") or norma.get("next_offset") is None:
            break
        offset = norma["next_offset"]
    articulos = [Articulo(_etiqueta_croma(p), (p.get("text") or "").strip(), transitorio=bool(p.get("transitory")),
                          derogado=bool(p.get("repealed")), version_fecha=p.get("version_date"))
                 for p in partes if (p.get("text") or "").strip() and p.get("kind") not in ("Encabezado", "Promulgación")]
    advertencias = ["La norma está derogada."] if norma.get("repealed") else []
    return Norma(
        norm_id=str(norma["norm_id"]), nombre=_nombre(norma.get("name")), titulo=norma.get("title") or "",
        url=norma.get("official_url") or _url_bcn(norma["norm_id"]), origen="croma", articulos=articulos,
        version_fecha=norma.get("current_version_date"), derogada=bool(norma.get("repealed")),
        parcial=bool(norma.get("has_more")), advertencias=advertencias)


def resolver(ley: str) -> Norma | None:
    """La norma, o None si ni el índice ni Croma la tienen. Lanza ServiceError si Croma falla."""
    clave = clave_ley(ley)
    guardada = _cache.get(clave.lower())
    if guardada and time.time() - guardada[0] < CACHE_SEGUNDOS:
        return guardada[1]
    datos = indice.cargar(ley) or indice.cargar(clave)
    norma = _desde_indice(datos) if datos else (_desde_croma(clave) if mcp.disponible("croma") else None)
    _cache[clave.lower()] = (time.time(), norma)
    return norma


def articulo(norma: Norma, etiqueta: str) -> Articulo | None:
    clave = indice._clave_articulo(etiqueta)
    return next((a for a in norma.articulos if indice._clave_articulo(a.articulo) == clave), None)


def buscar_en(norma: Norma, consulta: str, limite: int = 10) -> list[Articulo]:
    palabras = [p for p in indice.normalizar(consulta).split() if len(p) > 2]
    return [a for a in norma.articulos if palabras and all(p in indice.normalizar(a.texto) for p in palabras)][:limite]


_RE_LEY_NOTA = re.compile(r"(?:\bLey|\bLEY|\bL\.)\s*N?[°º]?\s*(\d{1,2}\.?\d{3})")


def transitorios_relacionados(norma: Norma, art: Articulo, max_leyes: int = 3) -> list[dict]:
    """Artículos transitorios de las leyes que modificaron `art` y que lo mencionan: pueden graduar o postergar su
    aplicación. Solo para normas precargadas (sus notas al margen dicen qué ley tocó cada artículo).
    Cada ley consultada gasta 1 crédito de Croma la primera vez (queda en caché)."""
    if art.transitorios is not None:  # precalculados con scripts/precargar_transitorios.py: no gastan créditos
        return art.transitorios
    if norma.origen != "precargada" or not art.modificaciones:
        return []
    numeros = list(dict.fromkeys(m.replace(".", "") for nota in art.modificaciones for m in _RE_LEY_NOTA.findall(nota)))
    numeros = [n for n in numeros if int(n) >= 20000][::-1][:max_leyes]  # las más recientes; Croma no tiene las antiguas
    base = re.match(r"\d+(?:\s*(?:bis|ter|qu[áa]ter|quinquies)\b)?(?:\s*[-\s]\s*[A-ZÑ]{1,2}\b)?", art.articulo.split(" ", 1)[1])
    if not base:
        return []
    numero_art = re.escape(base.group(0)).replace(r"\ ", r"\s+")
    patron = re.compile(r"art[íi]culos?\s+(?:[\w°º,]+\s+(?:y|e)\s+)?" + numero_art + r"(?![\w-])", re.IGNORECASE)
    salida = []
    for n in numeros:
        try:
            ley = resolver(f"Ley {n}")
        except ServiceError:
            continue
        if not ley:
            continue
        for t in ley.articulos:
            if t.transitorio and patron.search(t.texto):
                texto = t.texto if len(t.texto) <= MAX_TRANSITORIO else t.texto[:MAX_TRANSITORIO] + "…"
                salida.append({"ley": ley.nombre, "norm_id": ley.norm_id, "articulo": t.articulo, "texto": texto,
                               "url": ley.url, "version_fecha": ley.version_fecha})
    return salida


def limpiar_cache() -> None:
    _cache.clear()
