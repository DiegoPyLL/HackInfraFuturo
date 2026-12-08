"""chile-law: la ley chilena lista para agentes, como servidor MCP. Cualquier agente (claude.ai, Claude Code, el de otro
equipo) consulta normas chilenas y nunca cita algo que no esté en el texto oficial vigente.

    python -m hif.servidor_mcp                  # stdio (Claude Desktop / Claude Code)
    python -m hif.servidor_mcp --http           # streamable HTTP en http://127.0.0.1:8000/mcp (para ngrok)
    python -m hif.servidor_mcp --http --port 9000 --host 0.0.0.0

Claude Code:   claude mcp add chile-law -- python -m hif.servidor_mcp        (desde la raíz del repo)
claude.ai:     Settings → Connectors → Add custom connector → https://<dominio-ngrok>/mcp

Herramientas (nombres en inglés, descripciones en inglés y español, contenido en español):
- chile_law_search            buscar normas (Ley Chile vía Croma + normas precargadas como el Código del Trabajo)
- chile_law_read              leer artículos con su versión, advertencias y transitorios que gradúan su aplicación
- chile_law_search_articles   buscar dentro de los artículos
- verify_citation             verificar una cita sin IA; si falla, devuelve el pasaje oficial más cercano
- chile_law_history           qué leyes la modificaron, desde cuándo y qué artículos tocaron
- chile_law_current_version   versión vigente y si cambió desde una fecha
- chile_law_in_practice       fallos y dictámenes que la mencionan (Corte Suprema, TC, Contraloría, DT, SUSESO)
- ask_chile_law               respuesta completa con citas verificadas (usa nuestro Claude; con tope diario)

Lo que viene (#33), las herramientas del agente de zonas (lentes ciudad, industria y mar; datos de data/lentes/):
- buscar_proyectos            proyectos, concesiones y permisos cerca de un punto, con su estado
- indicadores                 tablero de calidad de vida y escenarios (hoy, con aprobados, con en trámite)
- fiscalizacion               lo que prometió un proyecto (RCA) frente a fiscalizaciones y sanciones de la SMA
- imagen_satelital            Sentinel-2 antes y después del sitio de una lente, con índice de cambio (indicativo)
- investigar_zona             la investigación completa de una zona, en el contrato de respuesta (usa Mistral)
- reportes_vecinos            reportes de vecinos por voz (capa Calle, #38): anonimizados y NO verificados

Público con límites: tope diario de créditos de Croma y de gasto en Claude (hif/normativa/presupuesto.py) y, en HTTP,
tope de peticiones por IP. Ver docs/TECNICO.md.
"""

from __future__ import annotations

import argparse
import contextlib
import re
from typing import Any

from mcp.server.fastmcp import FastMCP

from hif import agente, mcp
from hif.http import ServiceError
from hif.normativa import contexto, fuentes, historial, indice, presupuesto, verificacion

INSTRUCCIONES_LEY = """\
Chilean law, agent-ready. Official texts from Ley Chile (Biblioteca del Congreso Nacional) via Croma, plus preloaded
codes (e.g. Código del Trabajo). Workflow: chile_law_search → chile_law_read (read `warnings` and
`related_transitory_provisions`: a later law may phase in or postpone what an article says) → verify_citation before
quoting any text to the user. Never present a quote that verify_citation did not accept. chile_law_history,
chile_law_current_version and chile_law_in_practice (rulings and opinions) add context. ask_chile_law answers a whole
question with our own model: it costs, so prefer doing the steps yourself.

Ley chilena lista para agentes. Flujo: chile_law_search → chile_law_read (lee `warnings` y
`related_transitory_provisions`) → verify_citation antes de citar. Nunca muestres una cita que verify_citation no
haya aceptado. Las respuestas van en español."""

INSTRUCCIONES_LUGARES = """\
Places in Chile («Lo que viene»): official data for the 346 communes, with sources, dates and certainty. Start from
what you have:
- A point (lat, lon): cerca(lat, lon) says which commune it falls in; cerca(lat, lon, recurso) lists one resource
  around it, across commune borders; tu_cuadra(lat, lon) summarizes everything around it in one call;
  interpretar_cuadra adds what it means and where to complain.
- A commune name: comuna(comuna) first (what resources it has), then consultar(comuna, recurso) per topic.
- A project id ("seia:308", "sma:17971"): proyecto(id) → fiscalizacion(id) (promise vs. record) → imagen_satelital.
- What to do about it: plan_de_accion (steps, channel, legal deadline) or reclamar (agency and a draft; sends nothing).
- More: comparar_con (communes side by side), afectacion (air), simular_edificio (a new building at a point),
  reportes_vecinos (NOT verified), inventario (what data exists), buscar_paginas → leer_pagina and cambios_paginas
  (web pages we collected and what changed in them).
Cost and speed are in each tool's annotations and description. Everything reads preloaded data and answers in about
a second, except: tu_cuadra, interpretar_cuadra, simular_edificio, afectacion and imagen_satelital query live public
services (seconds); encargo and investigar_zona use our model (tokens, 30 s to 2 min). Do the research yourself with
the free tools; use encargo only when you want our report with every finding checked by code.
Every answer carries `fuentes`, dates, `certeza` (oficial · aproximado · sin_confirmar) and `avisos`: show them with
the data. Preloaded data is a snapshot: `comuna.datos_al` and `antiguedad_dias` say how old it is; say so
when it matters (a project's status may have changed since). A titular that is not a company or public body comes as «titular persona natural»: never try to identify
them, and never search for a person.

Lugares de Chile: un punto → cerca / tu_cuadra; una comuna → comuna → consultar; un proyecto → proyecto →
fiscalizacion; qué hacer → plan_de_accion o reclamar. Muestra fuentes, certeza y avisos junto con los datos."""

INSTRUCCIONES = INSTRUCCIONES_LEY + "\n\n" + INSTRUCCIONES_LUGARES

servidor = FastMCP("lo-que-viene", instructions=INSTRUCCIONES)  # ley chilena (chile_law_*) y lugares
MAX_ARTICULOS_LECTURA = 25
MAX_CARACTERES_LECTURA = 40_000


def _no_encontrada(ley: str) -> dict:
    return {"error": {"code": "law_not_found", "message": f"Law {ley!r} not found. Use chile_law_search.",
                      "mensaje": f"No encontramos la norma {ley!r}. Búscala con chile_law_search."}}


def _fuente_caida(exc: Exception) -> dict:
    return {"error": {"code": "source_unavailable", "message": "The source did not respond. Try again in a moment.",
                      "mensaje": "La fuente no respondió. Intenta en un momento.", "detail": str(exc)[:200]}}


def _publico(resultado: Any) -> Any:
    """En el sitio público (ZONA_PUBLICO=1, hif/zona/publico.py), los titulares personas naturales salen sin nombre,
    igual que en la API."""
    from hif.zona import publico
    return publico.anonimizar(resultado) if publico.activo() else resultado


def _con_presupuesto(funcion, *args, ia: bool = False, **kwargs) -> Any:
    """Ejecuta una herramienta dentro del presupuesto diario; errores de la fuente vuelven como error estructurado."""
    tope = presupuesto.excedido(necesita_ia=ia)
    if tope:
        return tope
    try:
        with presupuesto.Gasto() as gasto:
            resultado = funcion(*args, **kwargs)
            if isinstance(resultado, dict) and "_costo_usd" in resultado:
                gasto.usd += resultado.pop("_costo_usd") or 0.0
            return _publico(resultado)
    except ServiceError as exc:
        return _fuente_caida(exc)


def _articulo_dict(norma: fuentes.Norma, a: fuentes.Articulo, con_transitorios: bool = True) -> dict:
    d = {"article": a.articulo, "text": a.texto, "transitory": a.transitorio, "repealed": a.derogado,
         "version_date": a.version_fecha or norma.version_fecha}
    if a.modificaciones:
        d["amended_by"] = a.modificaciones
    if con_transitorios:
        relacionados = fuentes.transitorios_relacionados(norma, a)
        if relacionados:
            d["related_transitory_provisions"] = relacionados
    return d


def _cabecera(norma: fuentes.Norma) -> dict:
    return {"law": norma.nombre, "title": norma.titulo, "norm_id": norma.norm_id, "official_url": norma.url,
            "source": norma.origen, "version_date": norma.version_fecha, "read_date": norma.leido,
            "repealed": norma.derogada, "warnings": list(norma.advertencias)}


# ---------- herramientas ----------

@servidor.tool()
def chile_law_search(query: str = "", number: str = "", type: str = "") -> dict[str, Any]:
    """Search Chilean laws, codes, DFL, DL and decrees. / Busca leyes, códigos, DFL, DL y decretos chilenos.

    `query`: words in Spanish (e.g. "jornada de trabajo", "Código del Trabajo"); `number`: e.g. "21561";
    `type`: ley | codigo | dfl | dl | decreto | tratado | auto_acordado. Returns norm_id (use it in the other tools),
    name, title, current version date and whether it is repealed. Also matches preloaded codes by name.
    """
    def buscar():
        resultados = []
        for n in indice.disponibles():
            nombres = " ".join([n["nombre"], *n.get("nombres_comunes", [])])
            if query and all(p in indice.normalizar(nombres) for p in indice.normalizar(query).split()):
                resultados.append({"norm_id": n["norm_id"], "name": n["nombre"], "title": n.get("titulo"),
                                   "source": "precargada", "read_date": n.get("leido"), "version_date": None})
        if mcp.disponible("croma"):
            datos = mcp.croma_laws_search(query, per_page=8, number=number, type=type)
            for r in datos.get("results") or []:
                resultados.append({"norm_id": str(r.get("norm_id")), "name": agente._nombre(r.get("name")),
                                   "title": r.get("title"), "source": "croma", "version_date": r.get("current_version_date"),
                                   "published": r.get("publication_date"), "repealed": bool(r.get("repealed"))})
        return {"results": resultados, "count": len(resultados)}
    return _con_presupuesto(buscar)


@servidor.tool()
def chile_law_read(law: str, article: str = "", offset: int = 0, limit: int = 10) -> dict[str, Any]:
    """Read the official text of a Chilean law, by article. / Lee el texto oficial de una norma, por artículo.

    `law`: norm_id, "Ley 21.561", "21561" or a preloaded name ("Código del Trabajo"). `article`: e.g. "22",
    "Artículo 152 quáter G", "1 transitorio"; empty = read articles in order from `offset` (`limit` up to 25).
    Each article comes with its version date, the laws that amended it and `related_transitory_provisions`:
    transitory articles of later laws that phase in or postpone it (e.g. Ley 21.561 phases the 40-hour week in by
    stages). Always read `warnings` before answering what applies today.
    """
    def leer():
        norma = fuentes.resolver(law)
        if norma is None:
            return _no_encontrada(law)
        salida = _cabecera(norma)
        if article:
            a = fuentes.articulo(norma, article)
            if a is None:
                return {**salida, "error": {"code": "article_not_found",
                                            "message": f"{article!r} not found in {norma.nombre}.",
                                            "mensaje": f"No encontramos {article!r} en {norma.nombre}. Prueba chile_law_search_articles."}}
            d = _articulo_dict(norma, a)
            if d.get("related_transitory_provisions"):
                salida["warnings"].append(
                    f"{a.articulo} fue modificado por una ley con artículos transitorios que regulan cuándo y cómo se "
                    "aplica (ver related_transitory_provisions). Lo que dice el texto refundido puede no regir todavía.")
            return {**salida, "articles": [d]}
        inicio, cuantos = max(0, int(offset)), max(1, min(int(limit), MAX_ARTICULOS_LECTURA))
        articulos, total = [], 0
        for a in norma.articulos[inicio:inicio + cuantos]:
            total += len(a.texto)
            if total > MAX_CARACTERES_LECTURA and articulos:
                break
            articulos.append(_articulo_dict(norma, a))  # transitorios: precalculados en el índice o [] (sin costo)
        siguiente = inicio + len(articulos)
        return {**salida, "articles": articulos, "offset": inicio, "total_articles": len(norma.articulos),
                "next_offset": siguiente if siguiente < len(norma.articulos) else None}
    return _con_presupuesto(leer)


@servidor.tool()
def chile_law_search_articles(query: str, law: str = "") -> dict[str, Any]:
    """Find the articles that say something. / Busca los artículos que dicen algo.

    `query`: words in Spanish, all must appear (e.g. "horas extraordinarias"). `law` (optional): limit to one law.
    Without `law`, searches every law in Ley Chile (via Croma) and the preloaded codes.
    """
    def buscar():
        items = []
        objetivo = fuentes.resolver(law) if law else None
        if law and objetivo is None:
            return _no_encontrada(law)
        locales = [objetivo] if objetivo and objetivo.origen == "precargada" else (
            [] if objetivo else [fuentes.resolver(n["norm_id"]) for n in indice.disponibles()])
        for norma in filter(None, locales):
            for a in fuentes.buscar_en(norma, query, limite=8):
                items.append({"law": norma.nombre, "norm_id": norma.norm_id, "article": a.articulo,
                              "text": a.texto[:1500], "source": norma.origen, "official_url": norma.url})
        if (not objetivo or objetivo.origen == "croma") and mcp.disponible("croma"):
            datos = mcp.croma_articles_search(query, norm_id=objetivo.norm_id if objetivo else "", per_page=8)
            for r in datos.get("results") or []:
                items.append({"law": agente._nombre(r.get("norm_name")), "norm_id": str(r.get("norm_id")),
                              "article": agente._etiqueta(r), "text": (r.get("text") or "")[:1500], "source": "croma",
                              "version_date": r.get("version_date"), "official_url": agente._url_bcn(r.get("norm_id"))})
        return {"results": items, "count": len(items)}
    return _con_presupuesto(buscar)


@servidor.tool()
def verify_citation(law: str, article: str, quoted_text: str) -> dict[str, Any]:
    """Check, without AI, that a quote is literally in the official article. / Verifica sin IA que una cita esté literal.

    Accents, case and spacing do not matter; light typos are tolerated except in numbers, deadlines and negations
    ("cuarenta" never passes for "cuarenta y cinco"). If it fails, returns `closest_official_passage` (the most similar
    official passage and its article) so you can correct the quote. If it passes, it may include
    `related_transitory_provisions` when a later law phases the article in. Use it before showing any legal quote.
    """
    return _con_presupuesto(verificacion.verificar, law, article, quoted_text)


_RE_NOTA = re.compile(r"(?:\bLey|\bLEY|\bL\.)\s*N?[°º]?\s*(\d{1,2}\.?\d{3})(?:.*?D\.O\.\s*(\d{2})\.(\d{2})\.(\d{4}))?")


def _historial_desde_notas(norma: fuentes.Norma) -> dict:
    """Para normas precargadas: qué leyes modificaron qué artículos, desde las notas al margen de la BCN."""
    leyes: dict[str, dict] = {}
    for a in norma.articulos:
        for nota in a.modificaciones:
            m = _RE_NOTA.search(nota)
            if not m:
                continue
            numero = m.group(1).replace(".", "")
            d = leyes.setdefault(numero, {"law": agente._nombre(f"Ley {numero}"), "published": None, "articles": []})
            if m.group(2) and not d["published"]:
                d["published"] = f"{m.group(4)}-{m.group(3)}-{m.group(2)}"
            if a.articulo not in d["articles"]:
                d["articles"].append(a.articulo)
    cambios = sorted(leyes.values(), key=lambda d: d["published"] or "0000", reverse=True)
    return {"changes": cambios, "note": "Desde las notas al margen de Ley Chile: qué ley tocó cada artículo y su fecha "
                                        "de publicación en el Diario Oficial (las más antiguas no traen fecha)."}


@servidor.tool()
def chile_law_history(law: str) -> dict[str, Any]:
    """Which laws amended this one, since when, and which articles they touched. / Historial de modificaciones.

    For laws in Croma: every version with the amending law, effective date and the articles whose current text comes
    from it. For preloaded codes: the amending laws and articles, from the official margin notes.
    """
    def armar():
        norma = fuentes.resolver(law)
        if norma is None:
            return _no_encontrada(law)
        if norma.origen == "precargada":
            return {**_cabecera(norma), **_historial_desde_notas(norma)}
        datos = mcp.croma_law(norma.norm_id, offset=0, limit=500)
        h = historial.armar(datos["norm"])
        return {**_cabecera(norma), "published": h["publicacion"], "versions": h["versiones"],
                "changes": [{"since": c["desde"], "law": c["ley"], "type": c["tipo"], "title": c["titulo"],
                             "articles": c["articulos"], "official_url": c["url"]} for c in h["cambios"]],
                "unchanged_articles": len(h["originales"])}
    return _con_presupuesto(armar)


@servidor.tool()
def chile_law_current_version(law: str, since: str = "") -> dict[str, Any]:
    """Current version date of a law and whether it changed after `since` (YYYY-MM-DD). / Versión vigente.

    Use it to know if a text you already have is outdated.
    """
    def version():
        norma = fuentes.resolver(law)
        if norma is None:
            return _no_encontrada(law)
        salida = _cabecera(norma)
        if norma.origen == "precargada":
            fechas = [c["published"] for c in _historial_desde_notas(norma)["changes"] if c["published"]]
            salida["latest_amendment_published"] = max(fechas) if fechas else None
            salida["changed_since"] = bool(since and fechas and max(fechas) > since)
        else:
            salida["changed_since"] = bool(since and norma.version_fecha and norma.version_fecha > since)
        return salida
    return _con_presupuesto(version)


@servidor.tool()
def chile_law_in_practice(law: str) -> dict[str, Any]:
    """How courts and agencies apply a law: rulings and opinions that cite it. / Cómo se aplica: fallos y dictámenes.

    Supreme Court, Constitutional Court, Contraloría, Dirección del Trabajo and SUSESO (official records via Croma,
    up to 3 per source with the total). Works for numbered laws ("Ley 21.643").
    """
    def buscar():
        clave = fuentes.clave_ley(law)
        m = re.fullmatch(r"Ley (\d+)", clave)
        numero = m.group(1) if m else contexto.numero_ley({"titulo": (fuentes.resolver(law) or fuentes.Norma(
            "", "", "", "", "", [])).nombre})
        if not numero:
            return {"error": {"code": "not_a_numbered_law", "message": "Works for numbered laws, e.g. 'Ley 21.643'.",
                              "mensaje": "Funciona con leyes numeradas, por ejemplo 'Ley 21.643'."}}
        if not mcp.disponible("croma"):
            return _fuente_caida(ServiceError("croma", "sin llave"))
        r = contexto.buscar_por_numero(numero)
        return {"law": agente._nombre(f"Ley {numero}"), "sources": [
            {"source": f["nombre"], "what": f["que_es"], "total": f["total"], "total_is_exact": f["exacto"],
             "items": f["items"], "error": f["error"]} for f in r["fuentes"]],
            "note": "Registros oficiales tal como los publica cada organismo."}
    return _con_presupuesto(buscar)


@servidor.tool()
def ask_chile_law(question: str) -> dict[str, Any]:
    """Full answer to a question about Chilean law, with every quote verified by code. / Respuesta completa verificada.

    Uses our own Claude (slower, daily spend cap). Prefer the data tools above if you can reason yourself.
    """
    def preguntar():
        try:
            r = agente.consultar(question, modos=("busqueda",))
        except agente.ErrorAgente as exc:
            return {"error": {"code": "agent_error", "message": str(exc), "mensaje": str(exc)}}
        d = r.a_dict()
        d.pop("pasos", None)
        d["_costo_usd"] = d.get("costo_usd", 0.0)
        return d
    return _con_presupuesto(preguntar, ia=True)


# ---------- Lo que viene (#33): herramientas del agente de zonas ----------

def _sin_geometria(capas: list[dict]) -> list[dict]:
    """Sin el GeoJSON ni el PNG de las capas de imagen (luz nocturna, #105): al agente le basta saber que están."""
    return [{k: v for k, v in c.items() if k != "geojson"}
            | ({"imagen": {k: v for k, v in c["imagen"].items() if k != "url"}} if c.get("imagen") else {})
            for c in capas]


@servidor.tool()
def buscar_proyectos(lente: str, lat: float, lon: float, radio: int = 0) -> dict[str, Any]:
    """Projects near a point in Chile, each with its status (approved, under review, sanctioned). / Proyectos cerca.

    lente: ciudad | industria | mar. radio in meters (0 = whole preloaded commune). Reads SEIA, SMA, SUBPESCA and MMA
    data preloaded in data/lentes/<place>/ (today: Mejillones, Calbuco) and, for ciudad, INE building permits live.
    Items with approximate location (≈) are counted but not filtered by radius. Lo que falta vuelve en `no_sabemos`.
    """
    from hif.zona import herramientas

    def buscar():
        r = herramientas.buscar_proyectos(lente, lat, lon, radio)
        return {**r, "capas": _sin_geometria(r["capas"])}
    return _con_presupuesto(buscar)


@servidor.tool()
def indicadores(lente: str, zona: str) -> dict[str, Any]:
    """Quality-of-life dashboard and scenarios for a commune. / Tablero de calidad de vida y escenarios de una comuna.

    Dimensions (one or more rows each): Aire, Agua, Verde y ecosistema, Servicios, Seguridad, Conectividad, Ruido y luz,
    Calidad de vida urbana, Trabajo, Fiscalización, Riesgos. Every value has source and date; missing data says
    «Sin dato» with a suggested transparency request (never «no hay»). Escenarios: hoy, con aprobados, con en trámite,
    estándar y fuente.
    """
    from hif.zona import herramientas
    return _con_presupuesto(herramientas.indicadores, lente, zona)


@servidor.tool()
def comparar_comunas(comunas: list[str]) -> dict[str, Any]:
    """Compare communes with an index built from official data, validated against the ICVU 2025. / Compara comunas.

    For each commune: score 0–100 and rank among the 346 communes, percentile per dimension (servicios básicos,
    seguridad, medio ambiente, salud y educación cercanas, conectividad digital), the raw value of each indicator
    (Censo 2024, CEAD 2025, RETC 2025, SINIM, MINSAL, MINEDUC) and what is missing («faltan»). «validacion» says how
    well the index orders the 99 ICVU communes (Spearman rho, mean score per ICVU level) and where they disagree.
    The index does not measure jobs, income, business or housing, which the ICVU does. «precio» is a separate axis,
    not part of the score: price per m² in listings (Aguila, CC BY 4.0), % of tax-exempt properties (SII) and quality
    of life against price (index percentile minus price percentile).
    """
    from hif.zona import indice, precios

    def comparar():
        filas = []
        for nombre in comunas[:10]:
            r = indice.de_comuna(nombre)
            filas.append({"comuna": nombre, "sin_dato": True} if r is None else
                         {k: v for k, v in r.items() if k != "valores"} | {
                             "valores": {k: (round(v, 2) if isinstance(v, float) else v)
                                         for k, v in r["valores"].items()}} | {
                             "precio": precios.texto_comuna(nombre) or "sin dato"})
        return {"comunas": filas, "indicadores": [{"id": i, "nombre": n, "dimension": d, "icvu": e}
                                                  for i, n, d, _, e in indice.INDICADORES],
                "validacion": indice.validar_icvu()}
    return _con_presupuesto(comparar)


@servidor.tool()
def fiscalizacion(proyecto: str, zona: str = "") -> dict[str, Any]:
    """What a project promised (its RCA) vs. SMA inspections and sanctions. / Promesa vs. historial de un proyecto.

    proyecto: SEIA id ("seia:891"), SMA unit id ("sma:10522") or part of the name. zona: optional preloaded commune.
    The RCA conditions themselves are in the resolution PDF (link included); this tool does not summarize them.
    """
    from hif.zona import herramientas
    return _con_presupuesto(herramientas.fiscalizacion, proyecto, zona)


MAX_REPORTES_MCP = 50


@servidor.tool()
def reportes_vecinos(lat: float | None = None, lon: float | None = None, radio: int = 1000, lente: str = "",
                     proyecto: str = "") -> dict[str, Any]:
    """Neighbor reports near a point or a project: anonymized and NOT verified. / Reportes de vecinos, no verificados.

    What people told by voice (Calle layer): topic, severity (alta | media | baja), date and an approximate point
    (~100 m in cities, ~500 m in industry and sea), with a summary by topic and severity. No names, RUT, emails or
    phones; kept 90 days. lente: ciudad | industria | mar. proyecto: id from buscar_proyectos ("seia:891", "subpesca:…"). All filters are optional. Present them as reports, never as facts: contrast them with
    the official data. Lo que cuentan los vecinos no está comprobado: preséntalo como reporte, nunca como hecho.
    """
    from hif import calle

    if lente and lente not in calle.LENTES:
        return {"error": {"code": "invalid_lens", "message": "lente must be ciudad, industria or mar.",
                          "mensaje": "La lente debe ser ciudad, industria o mar."}}
    if (lat is None) != (lon is None):
        return {"error": {"code": "invalid_point", "message": "Give both lat and lon, or neither.",
                          "mensaje": "Indica lat y lon juntas, o ninguna."}}
    r = calle.reportes_vecinos(lat, lon, radio, lente or None, proyecto or None)
    capa = calle.capa_reportes({**r, "reportes": r["reportes"][:MAX_REPORTES_MCP]})
    return {**r, "reportes": r["reportes"][:MAX_REPORTES_MCP], "mostrados": min(r["total"], MAX_REPORTES_MCP),
            "capas": [{k: v for k, v in capa.items() if k != "geojson"}]}  # como buscar_proyectos: sin geometría


@servidor.tool()
def imagen_satelital(proyecto: str = "", zona: str = "") -> dict[str, Any]:
    """Sentinel-2 before/after of a project site, with a simple change index. / Imagen satelital antes y después.

    SATELLITE INFERENCE, INDICATIVE ONLY (certeza ≈): present it apart from official data, never as proof of progress
    or non-compliance. If estado is «pendiente» or «sin_sitio», say there is no image, not that nothing changed.
    proyecto: SEIA id ("seia:2131976603"), project name, place (mejillones, calbuco, estacion-central) or lens
    (industria, mar, ciudad). zona: a preloaded commune, if proyecto is empty. Images come from Earth Search (Element 84,
    AWS Open Data, collection sentinel-2-c1-l2a, no account needed): cached in the repo; queried live if missing.
    Each scene includes its date, cloud % inside the polygon and its STAC URL, so anyone can check it.
    """
    from hif.zona import herramientas
    if not (proyecto or zona):
        return {"error": {"code": "missing_argument", "message": "Give proyecto or zona.",
                          "mensaje": "Indica proyecto o zona."}}
    return _con_presupuesto(herramientas.imagen_satelital, proyecto, zona)


@servidor.tool()
def investigar_zona(pregunta: str, lugar: str = "", perfil: str = "") -> dict[str, Any]:
    """Full zone investigation in the «Lo que viene» chat contract. / Investigación completa de una zona.

    perfil: vecino | municipio | profesional (or busco_vivir, vivo_aqui, trabajo_aqui, construyo). Uses Mistral for
    classification and the plain-language answer; every citation is verified by code against the collected data.
    """
    from hif.zona import contrato

    def investigar():
        r = contrato.preguntar(pregunta, perfil, lugar)
        if r.get("mapa"):
            r["mapa"] = {**r["mapa"], "capas": _sin_geometria(r["mapa"]["capas"])}
        return r
    return _con_presupuesto(investigar)


# ---------- por comuna y recurso (hif/zona/recursos.py, la API /v1) ----------

def _recursos_o_error(funcion, *args, **kwargs) -> Any:
    from hif.zona import recursos
    try:
        return _con_presupuesto(funcion, *args, **kwargs)
    except recursos.ComunaDesconocida as exc:
        return {"error": {"code": "unknown_commune", "message": f"Unknown commune «{exc.nombre}».",
                          "mensaje": f"No conozco la comuna «{exc.nombre}».", "sugerencias": exc.sugerencias}}
    except recursos.RecursoDesconocido as exc:
        return {"error": {"code": "unknown_resource", "message": f"Unknown resource «{exc.nombre}».",
                          "mensaje": f"No conozco el recurso «{exc.nombre}».", "sugerencias": exc.sugerencias,
                          "recursos": list(recursos.CATALOGO)}}


@servidor.tool()
def comuna(comuna: str) -> dict[str, Any]:
    """Start here for any Chilean commune: population, comparative index and the resources available. / Ficha.

    comuna: name with or without accents ("ñuñoa", "Ñuñoa", "nunoa"), slug or CUT code ("13120"). Returns the list of
    resources you can pass to `consultar` and whether each has data, plus actions. Unknown names return suggestions.
    """
    from hif.zona import recursos
    return _recursos_o_error(recursos.ficha, comuna)


@servidor.tool()
def consultar(comuna: str, recurso: str, filtros: dict[str, str] | None = None, q: str = "", cercanos: bool = False,
              lat: float | None = None, lon: float | None = None, radio: float = 0, limite: int = 50,
              desde: int = 0) -> dict[str, Any]:
    """One topic of a commune, from preloaded official data, with sources and certainty. / Un recurso de la comuna.

    recurso: salud, hospitales, cesfam, urgencias, clinicas, comisarias, delitos, proyectos, unidades-fiscalizables,
    sanciones, derechos-agua, calidad-agua, sanitario, aire, areas-verdes, relaves, luz, internet, cobertura-movil,
    censo, indicadores, indice, vivienda, reportes. filtros: exact matches on the fields listed in `filtros_posibles`
    (e.g. {"estado": "en_tramite"} for proyectos). cercanos: include what the preload has from neighboring communes.
    lat/lon: sort by distance (radio in meters limits it). Paginate with limite/desde. Titulares that are not a company
    or public body come as «titular persona natural»: never try to identify them. Show `avisos` with the data.
    """
    from hif.zona import recursos
    return _recursos_o_error(recursos.consultar, comuna, recurso, filtros=filtros or {}, cercanos_=cercanos, q=q,
                             lat=lat, lon=lon, radio_m=radio, limite=min(max(limite, 1), 200), desde=desde)


@servidor.tool()
def cerca(lat: float, lon: float, recurso: str = "", radio: float = 1000, bbox: list[float] | None = None,
          filtros: dict[str, str] | None = None, q: str = "", limite: int = 50, desde: int = 0) -> dict[str, Any]:
    """What is around a point or inside a map rectangle, across commune borders. / Lo que hay en un lugar.

    Without `recurso`: which commune the point falls in (official boundaries) and what can be asked there. With
    `recurso` (a point resource: salud, hospitales, cesfam, urgencias, clinicas, comisarias, proyectos,
    unidades-fiscalizables, derechos-agua, calidad-agua, aire, areas-verdes, relaves, reportes): the rows within
    `radio` meters (max 20000), or inside `bbox` = [west, south, east, north], nearest first, each with its commune
    and distance. Titulares that are not a company or public body come as «titular persona natural».
    """
    from hif.zona import lugar, recursos
    if not recurso:
        try:
            return lugar.donde(lat, lon)
        except lugar.FueraDeChile:
            return {"error": {"code": "outside_chile", "message": f"{lat}, {lon} is not inside any commune.",
                              "mensaje": f"El punto {lat}, {lon} no cae en ninguna comuna."}}
    caja = tuple(float(x) for x in bbox) if bbox else None
    if caja is not None and len(caja) != 4:
        return {"error": {"code": "bad_bbox", "message": "bbox is [west, south, east, north].",
                          "mensaje": "bbox va como [oeste, sur, este, norte]."}}
    try:
        r = _recursos_o_error(lugar.consultar, recurso, lat=lat, lon=lon, radio_m=radio, bbox=caja,
                              filtros=filtros or {}, q=q, limite=min(max(limite, 1), 200), desde=desde)
    except lugar.RecursoNoPuntual:
        return {"error": {"code": "not_a_point_resource", "message": f"«{recurso}» is per commune: use `consultar`.",
                          "mensaje": f"«{recurso}» es de toda la comuna: usa `consultar`.",
                          "recursos": list(recursos.PUNTUALES)}}
    except lugar.ZonaMuyGrande as exc:
        return {"error": {"code": "bad_zone", "message": str(exc), "mensaje": str(exc)}}
    return r


@servidor.tool()
def proyecto(id: str) -> dict[str, Any]:
    """A SEIA project ("seia:308") or SMA unit ("sma:17971"): status, titular, investment, commune. / Un proyecto.

    Then use `fiscalizacion` for promise vs. record and `imagen_satelital` for the before/after.
    """
    from hif.zona import recursos
    r = _recursos_o_error(recursos.proyecto, id)
    return r if r is not None else {"error": {"code": "not_found", "message": f"No preloaded project «{id}».",
                                              "mensaje": f"No encontré «{id}» en lo precargado."}}


@servidor.tool()
def comparar_con(comuna: str, con: list[str]) -> dict[str, Any]:
    """A commune vs. 1 to 9 others on the comparative index (no AI, figures as computed). / Comparar comunas.

    Score 0–100, rank among 346, dimensions, percentiles and raw values. The index does not measure jobs, income or
    housing.
    """
    from hif.zona import recursos
    return _recursos_o_error(recursos.comparar, comuna, con[:9])


@servidor.tool()
def reclamar(comuna: str, descripcion: str, tipo: str = "") -> dict[str, Any]:
    """A concrete problem in a commune ▶ competent agency, channel and a draft. Sends nothing. / A quién acudir.

    tipo: agua, aire, ruido, obra, basura, otro… The draft has no personal data; the person sends it themselves.
    """
    from hif.zona import hallazgos, recursos

    def reclamo():
        return hallazgos.hallazgo(tipo, descripcion[:500], comuna=recursos.resolver(comuna)["nombre"])
    return _recursos_o_error(reclamo)


@servidor.tool()
def plan_de_accion(comuna: str, hallazgos: list[dict[str, str]] | None = None,
                   proyectos: list[dict[str, Any]] | None = None,
                   datos: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """What a person can do about what was found: who to go to, channel, legal deadline and a draft. / Plan de acción.

    hallazgos: [{tipo, descripcion}] (tipo: agua, aire, ruido, obra, riesgo, alcantarillado, luz, seguridad, otro…).
    proyectos: rows from `consultar(comuna, "proyectos")` or `proyecto` ({nombre, estado, url, titular, multa_uta,
    procedimientos}). datos: [{clave, etiqueta, valor, fuente, url, fecha}]. Returns up to 8 steps ordered by urgency,
    with the agency, the channel, the legal basis and deadline, and drafts with no personal data. Nothing is sent:
    the person reviews and sends it. Los borradores no llevan datos personales y nada se envía.
    """
    from hif.zona import actuar, recursos

    def plan():
        nombre = recursos.resolver(comuna)["nombre"]
        try:
            entrada = actuar.normalizar({"lugar": {"comuna": nombre}, "hallazgos": (hallazgos or [])[:12],
                                         "proyectos": (proyectos or [])[:40], "datos": (datos or [])[:80]})
        except actuar.EntradaInvalida as exc:
            return {"error": {"code": "invalid_input", "message": str(exc), "mensaje": str(exc)}}
        return actuar.plan(entrada)
    return _recursos_o_error(plan)


@servidor.tool()
def afectacion(comuna: str, lat: float | None = None, lon: float | None = None, radio: int = 0) -> dict[str, Any]:
    """Air: where emissions come from, where the wind takes them and what stations measure. / Afectación del aire.

    INDICATIVE MODEL, NOT A MEASUREMENT: emission sources near a point (today, approved, under review) with pollutant
    and intensity, hourly wind (queried live, free) and SINCA stations. lat/lon default to the commune's center; radio
    in meters (0 = whole commune). Present it apart from official measurements. Es un modelo indicativo.
    """
    from hif.zona import afectacion as modulo
    from hif.zona import recursos

    def calcular():
        c = recursos.resolver(comuna)
        centro = c.get("centroide") or (None, None)
        la, lo = (lat, lon) if lat is not None and lon is not None else centro
        if la is None or lo is None:
            return {"error": {"code": "no_data", "message": f"No preloaded data for {c['nombre']}.",
                              "mensaje": f"No hay datos precargados de {c['nombre']}."}}
        r = modulo.afectacion(c.get("lente") or "industria", la, lo, radio, comuna=c["slug"])
        return {**r, "fuentes": [{k: v for k, v in f.items() if k != "geometria"} for f in r.get("fuentes") or []][:60]}
    return _recursos_o_error(calcular)


@servidor.tool()
def inventario(comuna: str = "") -> dict[str, Any]:
    """What data exists: totals for the whole country, sources with record counts and action channels. / Inventario.

    Without comuna: national totals (projects, SMA units, sanctions, fines, population covered), every source with its
    record count and read date, and the 12 action channels with legal deadline and basis. With comuna: that commune's
    row (population, SEIA projects by status, SMA units, sanctions, water rights). No network, no AI.
    """
    from hif.zona import metricas, recursos

    def leer():
        m = metricas.metricas()
        filas = m.get("lentes") or []
        if comuna:
            slug = recursos.resolver(comuna)["slug"]
            fila = next((f for f in filas if f.get("slug") == slug), None)
            return {"comuna": fila, "generado": m.get("generado")} if fila else {
                "error": {"code": "no_data", "message": "No preloaded data for that commune.",
                          "mensaje": "Esa comuna no tiene datos precargados."}}
        claves = ("poblacion", "seia_proyectos", "seia_aprobados", "en_calificacion", "sma_unidades", "sancionatorios",
                  "sancionatorios_en_curso", "fiscalizaciones", "multa_uta", "acciones_abiertas", "registros")
        return {"generado": m.get("generado"), "comunas_con_datos": len(filas),
                "comunas_con_indice": m.get("comunas_con_indice"),
                "totales": {k: round(sum((f.get(k) or 0) for f in filas), 1) for k in claves},
                "fuentes": m.get("fuentes"), "canales": m.get("canales"), "grupos": m.get("grupos")}
    return _recursos_o_error(leer)


# ---------- «Tu cuadra»: un punto exacto, no toda la comuna (hif/zona/cuadra.py y simular.py) ----------

@servidor.tool()
def tu_cuadra(lat: float, lon: float, radio: int = 500) -> dict[str, Any]:
    """What is around an exact point, not the whole commune: people, projects, health, police, parks. / Tu cuadra.

    Sums the 2024 Census blocks (INE, official) whose center falls within `radio` meters (100 to 1500): people,
    dwellings, households, ages and how workers commute. From preloaded data: SEIA/SMA projects with their own
    coordinates, nearest health centers and police station, parks, people enrolled in the health center whose
    territory contains the point (MINSAL), school vacancies within 1 km (MINEDUC), and `norma`: the zoning plan's
    maximum building height where MINVU publishes it (otherwise `sin_dato` with the zone and the decree to read).
    Each figure carries source and certainty. Live sources are free, need no key and are cached; if one does not
    answer, that figure comes as `sin_dato`. Aggregated figures only: never identify a person or a household.
    """
    from hif.zona import cuadra, norma

    def leer():
        la, lo, r = cuadra.validar(lat, lon, radio)
        datos = cuadra.resumen(la, lo, r)
        try:
            regla = norma.norma(la, lo, 0)
            datos["norma"] = {k: regla.get(k) for k in ("certeza", "zona", "decreto", "aviso")}
            datos["datos"] = [*datos["datos"], *regla["datos"]]
        except cuadra.SinServicio:
            datos["norma"] = {"certeza": "sin_dato", "motivo": "GeoIDE (MINVU) no respondió."}
        return {**{k: v for k, v in datos.items() if k != "manzanas"}, "manzanas_contadas": len(datos["manzanas"]["features"])}
    try:
        return leer()
    except ValueError as exc:
        return {"error": {"code": "invalid_input", "message": str(exc), "mensaje": str(exc)}}


@servidor.tool()
def simular_edificio(lat: float, lon: float, pisos: int = 20, viviendas: int = 200, frente_m: float = 30,
                     fondo_m: float = 30, altura_m: float | None = None, radio: int = 500) -> dict[str, Any]:
    """Simulate a new building at a point: winter shadow, people arriving, commutes, park area. / Simular un edificio.

    A SIMULATION, NOT PROJECT DATA (certainty ≈): shadow on June 21 (every 30 min while the sun is above 10°), how
    many people live where that shadow lasts one hour or more, people arriving (dwellings × persons per household of
    the surrounding 2024 Census blocks), their ages and commute modes, park m² per person before and after, growth of
    the local health center's enrolled list, nearby school vacancies and, where MINVU publishes it, whether it exceeds
    the zoning plan's maximum height. Each sentence says how it was computed (`como`). `no_sabemos` lists what open
    data cannot answer. Say it is a simulation and never present it as the project's own study.
    """
    from hif.zona import simular

    try:
        r = simular.simular({"lat": lat, "lon": lon, "pisos": pisos, "viviendas": viviendas, "frente_m": frente_m,
                             "fondo_m": fondo_m, "altura_m": altura_m, "radio": radio})
    except simular.EntradaInvalida as exc:
        return {"error": {"code": "invalid_input", "message": str(exc), "mensaje": str(exc)}}
    sombra = {k: v for k, v in r["sombra"].items() if k not in ("pasos", "planta")}
    sombra["horas"] = [{k: p[k] for k in ("hora", "elevacion", "azimut", "largo_m")} for p in r["sombra"]["pasos"]]
    return {**{k: v for k, v in r.items() if k not in ("manzanas", "sombra")}, "sombra": sombra}


@servidor.tool()
def interpretar_cuadra(lat: float, lon: float, radio: int = 500, pisos: int | None = None,
                       viviendas: int | None = None, permiso: str = "") -> dict[str, Any]:
    """From data to action at an exact point: what it means and where to file a complaint. / Interpretar y canalizar.

    Reads what `tu_cuadra` collects (and a building simulation if `pisos` and `viviendas` are given) and returns:
    `senales` (rule-based findings with source: projects still open to public comment, facilities sanctioned by the
    environmental regulator, a building above the zoning height, little park area per person), `plan.pasos` (for each:
    agency, official channel, legal deadline and a draft the person edits and sends herself: complaint, citizen
    observation or transparency request) and `interpretacion` (plain-language text; written by an LLM when available
    with every figure checked against the data, otherwise built from the findings: see `con_ia`). `permiso`: the INE
    building permit the simulation comes from, which enables the steps before the municipal works office. It never
    says something is illegal and never sends anything on the person's behalf. No es asesoría legal.
    """
    from hif.zona import interpretar

    cuerpo: dict[str, Any] = {"lat": lat, "lon": lon, "radio": radio, "permiso": permiso}
    if pisos and viviendas is not None:
        cuerpo["simulacion"] = {"pisos": pisos, "viviendas": viviendas}
    try:
        return interpretar.interpretar(cuerpo)
    except interpretar.EntradaInvalida as exc:
        return {"error": {"code": "invalid_input", "message": str(exc), "mensaje": str(exc)}}


# ---------- el almacén: lo recolectado de la web (hif/almacen.py) ----------

def _almacen_o_error(funcion, *args, **kwargs) -> Any:
    from hif import almacen
    if not almacen.consultable():
        return {"error": {"code": "not_in_public_site", "message": "The page store is not available on the public site.",
                          "mensaje": "El almacén de páginas no se consulta en el sitio público."}}
    return _con_presupuesto(funcion, *args, **kwargs)


@servidor.tool()
def buscar_paginas(q: str = "", fuente: str = "", comuna: str = "", entidad: str = "", limite: int = 10,
                   desde: int = 0) -> dict[str, Any]:
    """Search the web pages we have collected (SNIFA sanction files, SEIA records, municipal sites). / Buscar páginas.

    q: words, all required, accents and case ignored. fuente: snifa, seia, bcn, municipio, gob, web. comuna: commune
    name. entidad: "seia:308", "sma:17971" or "snifa:2491" (use it with an empty q to list everything stored about a
    project). Each result has a literal excerpt, its URL and the date it was read: quote it with both. Then
    `leer_pagina` for the full text. Search by topic, place or project: NEVER to locate a person.
    """
    from hif import almacen
    return _almacen_o_error(almacen.buscar, q[:200], fuente=fuente, comuna=comuna, entidad=entidad,
                            limite=min(max(limite, 1), 25), desde=max(desde, 0))


@servidor.tool()
def cambios_paginas(desde: str = "", fuente: str = "", comuna: str = "", entidad: str = "", limite: int = 50,
                    importantes: bool = True) -> dict[str, Any]:
    """Change log of the collected pages, most recent first: one row per change seen. / Qué cambió.

    desde: ISO date ("2026-12-01"). A change is seen by one of our own re-reads (`detectado_por: "lectura"`) or by a
    Firecrawl monitor (`"monitor"`: the SEIA project search of Calbuco and Mejillones, daily; seven serious SNIFA
    sanction files, weekly). A monitor also judges the change against its goal: `importa` true/false (null: nobody
    judged it), `razon`, `cambios_de_fondo`, and `lineas`, the literal lines removed (-) and added (+).
    importantes=True (default) leaves out what a monitor judged as noise (a day counter moving, a format change);
    `descartados` says how many. entidad ("seia:2169918270") also matches changes whose lines name that project in a
    listing. If `con_texto` is true, `leer_pagina(url, diferencia=True)` shows the stored difference.
    """
    from hif import almacen
    return _almacen_o_error(almacen.cambios, desde[:25], fuente=fuente, comuna=comuna, entidad=entidad,
                            limite=min(max(limite, 1), 100), importantes=bool(importantes))


@servidor.tool()
def leer_pagina(url: str, diferencia: bool = False) -> dict[str, Any]:
    """A collected page: its current literal text, read dates and versions; or what changed. / Leer una página guardada.

    The text is what the source said on the `ultima` date, not necessarily today. With diferencia=True returns the
    lines removed (-) and added (+) between the two latest versions instead of the text.
    """
    from hif import almacen

    def leer():
        r = almacen.diferencia(url) if diferencia else almacen.pagina(url, max_caracteres=30_000)
        return r or {"error": {"code": "not_found", "message": "That page is not in the store. Use buscar_paginas.",
                               "mensaje": "Esa página no está en el almacén. Búscala con buscar_paginas."}}
    return _almacen_o_error(leer)


# ---------- el agente investigador (hif/zona/agente.py) ----------

@servidor.tool()
def encargo(comuna: str, encargo: str, max_pasos: int = 0) -> dict[str, Any]:
    """Hand a research task about a commune to our investigator agent. / Encargo al agente investigador.

    It chooses among these same tools, follows leads (a project → its inspections → the stored sanction file → the
    article of the law) and returns only findings CHECKED BY CODE: every figure, literal quote and link must be in
    what it read, and certainty never exceeds the source's. `hallazgos[].fuentes` says which tool calls back each
    finding, `descartados` what was removed, `lecturas` everything it read, `costo_usd` what the model spent.
    Costs model tokens and takes 30 s to 2 min; max_pasos (1-15, default 10) bounds it. If you are an agent you can
    do the same with the other tools: use this when you want the verified report. Not available on the public site.
    """
    from hif.zona import agente, cerebros, publico
    if publico.activo():
        return {"error": {"code": "not_in_public_site", "message": "The investigator agent does not run on the "
                          "public site.", "mensaje": "El agente investigador no corre en el sitio público."}}
    try:
        return agente.encargar(encargo[:1000], comuna[:80], max_pasos=min(max(max_pasos, 0), 15) or None)
    except cerebros.SinModelo as exc:
        return {"error": {"code": "no_model", "message": "No model is configured for the agent.", "mensaje": str(exc)}}
    except cerebros.ModeloNoResponde as exc:
        return {"error": {"code": "model_unavailable", "message": "The model did not answer.",
                          "mensaje": f"El modelo no respondió. {exc}"}}


@servidor.resource("comuna://{comuna}/{recurso}", mime_type="application/json",
                   description="Un recurso de una comuna (lo mismo que GET /v1/comunas/{comuna}/{recurso}).")
def recurso_de_comuna(comuna: str, recurso: str) -> str:
    import json

    from hif.zona import recursos
    return json.dumps(_recursos_o_error(recursos.consultar, comuna, recurso, limite=200), ensure_ascii=False,
                      default=str)


# ---------- qué gasta cada herramienta, y los tres servidores (/mcp, /mcp/ley, /mcp/lugares) ----------

# costo: "gratis" (lo precargado, ~1 s) · "en_vivo" (consulta servicios públicos en el momento, segundos) ·
# "creditos" (Croma, con tope diario) · "ia" (nuestro modelo: tokens y hasta 2 min). Va en las anotaciones estándar
# del MCP (readOnlyHint, openWorldHint…), en `_meta` y al final de la descripción, para que un cliente sepa cuáles
# llamar sin pedir permiso y cuáles con cuidado.
COSTOS: dict[str, tuple[str, str]] = {
    "chile_law_search": ("creditos", "Search laws"),
    "chile_law_read": ("creditos", "Read a law"),
    "chile_law_search_articles": ("creditos", "Search articles"),
    "verify_citation": ("creditos", "Verify a quote"),
    "chile_law_history": ("creditos", "Amendment history"),
    "chile_law_current_version": ("creditos", "Current version"),
    "chile_law_in_practice": ("creditos", "Rulings and opinions"),
    "ask_chile_law": ("ia", "Ask about Chilean law (AI)"),
    "buscar_proyectos": ("gratis", "Projects near a point (by lens)"),
    "indicadores": ("gratis", "Quality-of-life dashboard (by lens)"),
    "comparar_comunas": ("gratis", "Compare communes (by lens)"),
    "fiscalizacion": ("gratis", "Promise vs. record of a project"),
    "reportes_vecinos": ("gratis", "Neighbor reports (not verified)"),
    "imagen_satelital": ("en_vivo", "Satellite before/after"),
    "investigar_zona": ("ia", "Investigate a zone (AI)"),
    "comuna": ("gratis", "Commune card"),
    "consultar": ("gratis", "One topic of a commune"),
    "cerca": ("gratis", "Around a point or in a rectangle"),
    "proyecto": ("gratis", "A project"),
    "comparar_con": ("gratis", "Commune vs. others"),
    "reclamar": ("gratis", "Where to complain (draft)"),
    "plan_de_accion": ("gratis", "Action plan"),
    "afectacion": ("en_vivo", "Air: sources, wind and stations"),
    "inventario": ("gratis", "What data exists"),
    "tu_cuadra": ("en_vivo", "Everything around a point"),
    "simular_edificio": ("en_vivo", "Simulate a building"),
    "interpretar_cuadra": ("en_vivo", "What a point means and where to complain"),
    "buscar_paginas": ("gratis", "Search collected pages"),
    "cambios_paginas": ("gratis", "What changed in collected pages"),
    "leer_pagina": ("gratis", "Read a collected page"),
    "encargo": ("ia", "Research task for our agent (AI)"),
}
NOTAS_COSTO = {
    "gratis": "Cost: free, preloaded data, about 1 s. / Gratis: datos precargados, ~1 s.",
    "en_vivo": "Cost: free, but queries live public services: a few seconds. / Gratis, consulta servicios públicos en "
               "vivo: unos segundos.",
    "creditos": "Cost: Croma credits from a daily cap shared by everyone; usually under 3 s. / Gasta créditos de "
                "Croma (tope diario).",
    "ia": "Cost: runs our AI model (tokens) and takes 30 s to 2 min; capped per key and per day. / Usa nuestro modelo: "
          "gasta y tarda.",
}
# solo ley; y las que en /mcp/lugares sobran porque otra hace lo mismo mejor (siguen en /mcp para no romper a nadie)
LEY = {n for n in COSTOS if n.startswith("chile_law_")} | {"verify_citation", "ask_chile_law"}
LUGARES_ANTIGUAS = {"buscar_proyectos": "cerca(lat, lon, recurso='proyectos')", "indicadores": "consultar(comuna, "
                    "'indicadores')", "comparar_comunas": "comparar_con", "investigar_zona": "encargo"}


def _anotar() -> None:
    from mcp.types import ToolAnnotations
    for nombre, herramienta in servidor._tool_manager._tools.items():
        costo, titulo = COSTOS.get(nombre, ("gratis", nombre))
        herramienta.title = titulo
        herramienta.annotations = ToolAnnotations(
            title=titulo, readOnlyHint=True, destructiveHint=False, idempotentHint=costo != "ia",
            openWorldHint=costo != "gratis")
        herramienta.meta = {**(herramienta.meta or {}), "costo": costo}
        nota = NOTAS_COSTO[costo]
        if nota not in (herramienta.description or ""):
            herramienta.description = f"{(herramienta.description or '').rstrip()}\n\n{nota}"


_anotar()


def _subservidor(nombre: str, instrucciones: str, incluir) -> FastMCP:
    """Otro servidor con un subconjunto de las mismas herramientas (los mismos objetos: anotaciones incluidas)."""
    otro = FastMCP(nombre, instructions=instrucciones)
    for n, herramienta in servidor._tool_manager._tools.items():
        if incluir(n):
            otro._tool_manager._tools[n] = herramienta
    return otro


servidor_ley = _subservidor("chile-law", INSTRUCCIONES_LEY, lambda n: n in LEY)
servidor_lugares = _subservidor("lugares-de-chile", INSTRUCCIONES_LUGARES,
                                lambda n: n not in LEY and n not in LUGARES_ANTIGUAS)
servidor_lugares.resource("comuna://{comuna}/{recurso}", mime_type="application/json",
                          description="Un recurso de una comuna (lo mismo que GET /v1/comunas/{comuna}/{recurso}).")(
    recurso_de_comuna)
SERVIDORES = {"/mcp": servidor, "/mcp/ley": servidor_ley, "/mcp/lugares": servidor_lugares}


# ---------- arranque ----------

def _configurar_http(srv: FastMCP | None = None) -> None:
    """Sin sesiones (cada petición es independiente) y sin protección de DNS rebinding: el host es público."""
    from mcp.server.transport_security import TransportSecuritySettings
    for x in ([srv] if srv else SERVIDORES.values()):
        x.settings.transport_security = TransportSecuritySettings(enable_dns_rebinding_protection=False)
        x.settings.stateless_http = True


def app_http(srv: FastMCP | None = None):
    """La app ASGI del modo HTTP solo (`--http`), con el tope por IP."""
    srv = srv or servidor
    _configurar_http(srv)
    return presupuesto.TopePorIP(srv.streamable_http_app())


# ---------- montado en la API (/mcp, /mcp/ley y /mcp/lugares en hif/zona/api.py) ----------

class _ManejadorMcp:
    """ASGI: pasa cada petición al session manager vigente (se crea uno nuevo en cada arranque de la API)."""

    def __init__(self, srv: FastMCP | None = None):
        self.srv = srv or servidor

    async def __call__(self, scope, receive, send) -> None:
        await self.srv.session_manager.handle_request(scope, receive, send)


@contextlib.asynccontextmanager
async def ciclo_http(_app=None):
    """El ciclo de vida que necesitan los tres servidores dentro de otra app. `run()` vale una vez por session manager,
    así que cada arranque (uvicorn --reload, cada TestClient) crea uno nuevo."""
    _configurar_http()
    async with contextlib.AsyncExitStack() as pila:
        for srv in SERVIDORES.values():
            srv._session_manager = None
            srv.streamable_http_app()
            await pila.enter_async_context(srv.session_manager.run())
        yield


def ruta_http(ruta: str = "/mcp"):
    """Una ruta MCP para montar en otra app Starlette o FastAPI, con el mismo tope por IP que el modo --http."""
    from starlette.routing import Route
    return Route(ruta, endpoint=presupuesto.TopePorIP(_ManejadorMcp(SERVIDORES.get(ruta, servidor))),
                 methods=["GET", "POST", "DELETE"])


def rutas_http() -> list:
    """/mcp (todo), /mcp/ley (solo ley chilena) y /mcp/lugares (solo lugares)."""
    return [ruta_http(r) for r in SERVIDORES]

def main() -> None:
    p = argparse.ArgumentParser(description="chile-law: servidor MCP de normativa chilena")
    p.add_argument("--http", action="store_true", help="streamable HTTP en /mcp (por defecto, stdio)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--solo", choices=["ley", "lugares"], help="solo la ley chilena o solo lugares (por defecto, todo)")
    args = p.parse_args()
    srv = {"ley": servidor_ley, "lugares": servidor_lugares}.get(args.solo or "", servidor)
    if not args.http:
        srv.run()
        return
    import uvicorn
    print(f"chile-law en http://{args.host}:{args.port}/mcp  (publicar: ngrok http --url=https://<dominio> {args.port}, ver docs/PUBLICAR_MCP.md)")
    uvicorn.run(app_http(srv), host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
