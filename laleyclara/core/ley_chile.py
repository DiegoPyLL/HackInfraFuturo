"""Leyes en vivo desde Ley Chile (BCN), además de los PDF precargados de data/documentos.

Todo pasa por los servidores MCP de los sponsors (hif/mcp.py), nunca por sus APIs directas.

- Croma (sponsor, MCP): busca normas y trae su texto vigente artículo por artículo. Es la fuente principal.
- Firecrawl (sponsor, MCP local): respaldo cuando Croma no responde o no hay llave. Solo lee dominios oficiales
  (DOMINIOS_OFICIALES): cualquier otra página podría traer instrucciones escondidas para la IA.

Devuelve documentos con la misma forma que core.documento.cargar, así los tres módulos, la verificación de citas,
el guardrail y la jueza funcionan igual. La diferencia: estos documentos no tienen páginas (`pagina` es None).
"""
import re
from urllib.parse import urlparse

from core import documento, metricas, servicios
from core.citas import normalizar

CROMA, WEB, NORMA = "croma:", "web:", "ley:"  # ley:<norma> = vía chile-law (MCP o la capa hif/normativa)
LIMITE_PAGINAS = 60             # páginas de chile_law_read (25 artículos c/u): alcanza para el Código del Trabajo
LIMITE_PARTES = 500             # partes por llamada a Croma (máximo de la API); cada llamada cuesta 1 crédito
MAX_LLAMADAS = 4                # hasta 2.000 partes: alcanza para casi todas las leyes, no para un código completo
MAX_CARACTERES = 350_000        # ~90 mil tokens: el documento entero va en el contexto del modelo
DOMINIOS_OFICIALES = ("bcn.cl", "leychile.cl", "diariooficial.interior.gob.cl", "camara.cl", "senado.cl", "gob.cl")


class ErrorLey(Exception):
    """No se pudo traer la norma. El mensaje se puede mostrar tal cual."""


def es_externa(archivo):
    return str(archivo).startswith((CROMA, WEB, NORMA))


def oficial(url):
    host = (urlparse(url).hostname or "").lower()
    return urlparse(url).scheme == "https" and any(host == d or host.endswith("." + d) for d in DOMINIOS_OFICIALES)


def url_bcn(norm_id):
    return f"https://www.bcn.cl/leychile/navegar?idNorma={norm_id}"


def _nombre(nombre):
    """"Ley 21450" -> "Ley 21.450"."""
    return re.sub(r"\b(\d{4,})\b", lambda m: f"{int(m.group(1)):,}".replace(",", "."), nombre or "")


def _titulo(texto):
    texto = " ".join(str(texto or "").split())
    return texto.capitalize() if texto.isupper() else texto


# ---------- búsqueda ----------

def buscar(consulta, cantidad=8):
    """Normas de Ley Chile que calzan con `consulta` (1 crédito de Croma)."""
    with metricas.medir("croma", "buscar", creditos=1):
        datos = servicios.mcp.croma_laws_search(consulta.strip(), per_page=cantidad)
    return [{"id": f"{CROMA}{r['norm_id']}", "nombre": _nombre(r.get("name")), "titulo": _titulo(r.get("title")),
             "fecha": r.get("publication_date") or "", "derogada": bool(r.get("repealed"))}
            for r in datos.get("results") or []]


# ---------- Croma ----------

def _etiqueta(parte):
    tipo, nombre = parte.get("kind") or "", " ".join(str(parte.get("name") or "").split())
    if tipo == "Artículo" and nombre:
        palabras = [p if re.search(r"\d|^[A-ZÑ]$", p) else p.lower() for p in nombre.split()]
        etiqueta = " ".join(["Artículo", *palabras])
        if parte.get("transitory") and "transitori" not in etiqueta:
            etiqueta += " transitorio"
    else:
        etiqueta = _titulo(parte.get("heading")) or tipo or "Texto"
    return etiqueta + (" (derogado)" if parte.get("repealed") else "")


def _recortar(fragmentos):
    total, salida = 0, []
    for f in fragmentos:
        total += len(f["texto"])
        if total > MAX_CARACTERES:
            return salida, True
        salida.append(f)
    return salida, False


def _armar(archivo, titulo, fuente_nombre, fuente_url, origen, fragmentos, **extra):
    fragmentos, recortado = _recortar([f for f in fragmentos if f["texto"].strip()])
    if not fragmentos:
        raise ErrorLey("La norma llegó sin texto. Ábrela en la fuente oficial.")
    return {"archivo": archivo, "titulo": titulo, "fuente_nombre": fuente_nombre, "fuente_url": fuente_url,
            "ficticio": False, "origen": origen, "recortado": recortado, **extra,
            "fragmentos": fragmentos, "texto_norm": " ".join(f["norm"] for f in fragmentos)}


def cargar_croma(norm_id):
    partes, offset, norma = [], 0, None
    for _ in range(MAX_LLAMADAS):
        with metricas.medir("croma", "norma", creditos=1):
            datos = servicios.mcp.croma_law(norm_id, offset=offset, limit=LIMITE_PARTES)
        norma = datos.get("norm") if isinstance(datos, dict) else None
        if not norma:
            raise ErrorLey("Ley Chile no tiene esa norma.")
        partes += norma.get("articles") or []
        if not norma.get("has_more") or norma.get("next_offset") is None:
            break
        offset = norma["next_offset"]
    fragmentos = [{"articulo": _etiqueta(p), "pagina": None, "texto": (p.get("text") or "").strip(),
                   "norm": normalizar(p.get("text") or "")} for p in partes]
    version = norma.get("current_version_date")
    doc = _armar(f"{CROMA}{norma['norm_id']}", f"{_nombre(norma.get('name'))} · {_titulo(norma.get('title'))}",
                 "Biblioteca del Congreso Nacional · Ley Chile, vía Croma" + (f" (versión del {version})" if version else ""),
                 norma.get("official_url") or url_bcn(norma["norm_id"]), "Croma", fragmentos,
                 derogada=bool(norma.get("repealed")), version_fecha=version, trata_de=_titulo(norma.get("title")).rstrip(".").lower() or None)
    doc["recortado"] = doc["recortado"] or bool(norma.get("has_more"))
    return doc


# ---------- Firecrawl ----------

def _markdown_a_texto(md):
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md)              # imágenes
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)            # enlaces: queda su texto
    t = re.sub(r"\*\*|__", "", t)                             # negritas: si no, "**Artículo 1.-**" no se reconoce
    return re.sub(r"(?m)^[ \t>#*-]+(?=\S)", "", t)


def cargar_web(url, titulo=None):
    if not oficial(url):
        raise ErrorLey("Solo leemos sitios oficiales del Estado (por ejemplo, bcn.cl).")
    with metricas.medir("firecrawl", "pagina"):
        datos = servicios.mcp.firecrawl_scrape(url)
    texto = _markdown_a_texto(datos.get("markdown") or "")
    if len(texto) < 300:
        raise ErrorLey("La página oficial no trajo el texto de la norma.")
    fragmentos = [{**f, "pagina": None} for f in documento.fragmentar([texto])]
    titulo = titulo or _titulo((datos.get("metadata") or {}).get("title")) or url
    return _armar(f"{WEB}{url}", titulo, f"{urlparse(url).hostname}, vía Firecrawl", url, "Firecrawl", fragmentos)



# ---------- chile-law (nuestro MCP) ----------

def _via_mcp(ley):
    """Cabecera y artículos de la norma leídos con chile_law_read del MCP chile-law, página por página."""
    cabecera, articulos, offset = None, [], 0
    for _ in range(LIMITE_PAGINAS):
        with metricas.medir("chile-law", "leer"):
            datos = servicios.mcp.chile_law("chile_law_read", law=ley, offset=offset, limit=25)
        if datos.get("error"):
            raise ErrorLey(datos["error"].get("mensaje") or "Ley Chile no tiene esa norma.")
        cabecera = cabecera or datos
        articulos += datos.get("articles") or []
        if datos.get("next_offset") is None:
            break
        offset = datos["next_offset"]
    return cabecera, articulos


def _directo(ley):
    """Lo mismo, sin MCP: la capa compartida hif/normativa en este proceso (modo sin red para normas precargadas)."""
    from hif.normativa import fuentes
    norma = fuentes.resolver(ley)
    if norma is None:
        raise ErrorLey("Ley Chile no tiene esa norma.")
    cabecera = {"law": norma.nombre, "title": norma.titulo, "norm_id": norma.norm_id, "official_url": norma.url,
                "source": norma.origen, "version_date": norma.version_fecha, "read_date": norma.leido,
                "repealed": norma.derogada, "warnings": list(norma.advertencias)}
    articulos = [{"article": a.articulo, "text": a.texto, "transitory": a.transitorio, "repealed": a.derogado,
                  "version_date": a.version_fecha, "related_transitory_provisions": fuentes.transitorios_relacionados(norma, a)}
                 for a in norma.articulos]
    return cabecera, articulos


def _meta_catalogo(archivo):
    """Perfiles, ejemplos y título que el catálogo define para esta norma, si está en él."""
    return next((d for d in documento.listar() if d.get("archivo") == archivo), {})


def cargar_ley(ley, archivo=None):
    """Una norma vía chile-law, con la misma forma que los demás documentos. Los transitorios de leyes posteriores que
    gradúan un artículo (ej. Ley 21.561 sobre el art. 22 del Código del Trabajo) se agregan como fragmentos anexos, así
    el modelo los ve junto al artículo y sus citas se pueden verificar."""
    archivo = archivo or f"{NORMA}{ley}"
    origen = "chile-law (MCP)"
    try:
        if not servicios.disponible("chile-law"):
            raise servicios.ServiceError("chile-law", "no está corriendo")
        cabecera, articulos = _via_mcp(ley)
    except (servicios.ServiceError, ErrorLey):  # MCP caído, o un servidor que no conoce una norma recién precargada
        cabecera, articulos, origen = *_directo(ley), "chile-law (directo)"
    fragmentos, relacionados, anexos = [], {}, {}
    for a in articulos:
        texto = (a.get("text") or "").strip()
        if not texto:
            continue
        etiqueta = a["article"] + (" (derogado)" if a.get("repealed") else "")
        fragmentos.append({"articulo": etiqueta, "pagina": None, "texto": texto, "norm": normalizar(texto)})
        for t in a.get("related_transitory_provisions") or []:
            nombre = f"{t['ley']} · {t['articulo']}"
            anexos.setdefault(nombre, t)
            relacionados.setdefault(etiqueta, []).append(nombre)
    for nombre, t in anexos.items():
        fragmentos.append({"articulo": nombre, "pagina": None, "texto": t["texto"], "norm": normalizar(t["texto"])})
    if not fragmentos:
        raise ErrorLey("La norma llegó sin texto. Ábrela en la fuente oficial.")
    version, leido = cabecera.get("version_date"), cabecera.get("read_date")
    titulo = cabecera.get("law") or ley
    if cabecera.get("title") and not str(cabecera["title"]).startswith("Ley Chile"):
        titulo += f" · {_titulo(cabecera['title'])}"
    doc = {"archivo": archivo, "titulo": titulo, "ficticio": False, "origen": origen, "recortado": False,
           "fuente_nombre": "Biblioteca del Congreso Nacional · Ley Chile"
                            + (f" (versión del {version})" if version else f" (leído el {leido})" if leido else "") + ", vía chile-law",
           "fuente_url": cabecera.get("official_url") or url_bcn(cabecera.get("norm_id")),
           "version_fecha": version, "derogada": bool(cabecera.get("repealed")),
           "advertencias": cabecera.get("warnings") or [], "relacionados": relacionados,
           "fragmentos": fragmentos, "texto_norm": " ".join(f["norm"] for f in fragmentos)}
    meta = _meta_catalogo(archivo)
    doc.update({k: v for k, v in meta.items() if k in ("titulo", "perfiles", "ejemplos", "trata_de")})
    return doc


# ---------- entrada única ----------

def cargar(archivo):
    """`ley:<norma>` (chile-law), `croma:<norm_id>` (con Firecrawl de respaldo) o `web:<url oficial>`.
    Lanza ErrorLey con un mensaje para la persona."""
    try:
        if archivo.startswith(NORMA):
            return cargar_ley(archivo[len(NORMA):], archivo)
        if archivo.startswith(WEB):
            return cargar_web(archivo[len(WEB):])
        norm_id = archivo[len(CROMA):]
        try:
            if not servicios.disponible("croma"):
                raise servicios.ServiceError("croma", "sin llave")
            return cargar_croma(norm_id)
        except servicios.ServiceError:
            if not servicios.disponible("firecrawl") or not norm_id.isdigit():
                raise
            return cargar_web(url_bcn(norm_id))
    except servicios.ServiceError as e:
        raise ErrorLey("No pudimos traer la norma desde Ley Chile. Intenta en un rato o usa una ley guardada.") from e
