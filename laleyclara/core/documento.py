"""Carga un documento oficial (PDF o TXT) y lo segmenta por artículo, conservando la página."""
import math
import re
from collections import Counter
from pathlib import Path

import yaml
from pypdf import PdfReader

from core.citas import donde, normalizar

CARPETA = Path(__file__).resolve().parents[1] / "data" / "documentos"
# "Artículo 1.-", "Artículo 2°.-", "ARTÍCULO ÚNICO.", "Artículo primero transitorio.-", '"Artículo 10 bis.-',
# "Artículo 211-A.-", "Artículo 273 A.-", "Artículo 3° bis.-".
# Para no confundir con referencias ("el artículo 5 de la ley...", "artículo precedente."), exige mayúscula inicial,
# puntuación después del número y, si no hay número, un ordinal.
_ORDINAL = (r"(?i:[úu]nico|transitorio|(?:(?:d[ée]cimo|vig[ée]simo|trig[ée]simo)\s*)?(?:primero|segundo|tercero|cuarto|"
            r"quinto|sexto|s[ée]ptimo|octavo|noveno)|d[ée]cimo|und[ée]cimo|duod[ée]cimo|vig[ée]simo|trig[ée]simo)")
RE_ARTICULO = re.compile(
    r"(?m)^[ \t]*[\"“«]?[ \t]*((?:Art[íi]culo|ART[ÍI]CULO)\s+(?:\d+(?:\s*-?\s*[A-ZÑ]\b)?|" + _ORDINAL + r")\s*[°º]?"
    r"(?:\s+(?i:bis|ter|qu[áa]ter|quinquies|sexies|transitorio))?)\s*[°º]?\s*(?:\.-|\.|:|-|–)")
# Numerales de una ley que modifica otra: "4. Reemplázase…", "2. En el artículo 10:".
RE_NUMERAL = re.compile(
    r"(?m)^[ \t]*(\d+)\.[ \t]+(?:Agr[ée]g|Reempl[áa]z|Sustit[úu]y|Incorp[óo]r|Introd[úu]c|Interc[áa]l|"
    r"Elim[íi]n|Supr[íi]m|Modif[íi]c|Der[óo]g|En (?:el|la|los|las) )")
# En los TXT, una línea "--- Página N ---" o un salto de página (\f) marca el inicio de una página nueva.
RE_PAGINA_TXT = re.compile(r"(?im)^-{3,}\s*p[áa]gina\s*\d*\s*-{3,}[ \t]*$|\f")


def listar():
    """Documentos registrados en catalogo.yaml (con su fuente oficial) cuyo archivo existe, más las normas servidas por
    chile-law (`norma:`), que quedan con `archivo` = "ley:<norma>"."""
    catalogo = yaml.safe_load((CARPETA / "catalogo.yaml").read_text(encoding="utf-8")) or {}
    salida = []
    for d in catalogo.get("documentos") or []:
        if d.get("norma"):
            salida.append({**d, "archivo": f"ley:{d['norma']}"})
        elif (CARPETA / d["archivo"]).exists():
            salida.append(d)
    return salida


def _sin_repetidas(paginas):
    """Quita encabezados y pies que se repiten en casi todas las páginas (ej. "página 2 de 4")."""
    if len(paginas) < 3:
        return paginas
    clave = lambda linea: re.sub(r"\d+", "#", linea.strip())  # noqa: E731
    veces = Counter(k for p in paginas for k in {clave(linea) for linea in p.splitlines()} if k)
    repetidas = {k for k, n in veces.items() if n >= 0.6 * len(paginas)}
    return ["\n".join(linea for linea in p.splitlines() if clave(linea) not in repetidas) for p in paginas]


def _paginas(ruta):
    if ruta.suffix.lower() == ".pdf":
        textos = [p.extract_text() or "" for p in PdfReader(ruta).pages]
        return _sin_repetidas([re.sub(r"(\w)-\n(\w)", r"\1\2", t) for t in textos])  # une palabras cortadas
    return RE_PAGINA_TXT.split(ruta.read_text(encoding="utf-8"))


def _etiqueta(texto):
    """"ARTÍCULO ÚNICO" -> "Artículo único"; "Artículo 3° bis" -> "Artículo 3 bis". Conserva la letra de "211-A" y "273 A"."""
    partes = re.sub(r"\s*[°º]", "", texto).split()[1:]
    return " ".join(["Artículo"] + [p if re.search(r"\d|^[A-ZÑ]$", p) else p.lower() for p in partes])


def _fragmentos(paginas):
    """Corta por artículo y, en leyes modificatorias, por numeral. Un trozo que cruza de página se divide."""
    fragmentos, etiqueta, articulo, base = [], "Encabezado", "Encabezado", None
    for numero, texto in enumerate(paginas, start=1):
        marcas = sorted([(m.start(), "", _etiqueta(m.group(1))) for m in RE_ARTICULO.finditer(texto)]
                        + [(m.start(), m.group(1), "") for m in RE_NUMERAL.finditer(texto)])
        cortes = [(0, etiqueta)]
        for inicio, numeral, nombre in marcas:
            if nombre:
                articulo = etiqueta = nombre
            else:  # el numeral 1 fija el artículo que contiene la lista de modificaciones
                base = articulo if numeral == "1" or base is None else base
                etiqueta = f"{base}, numeral {numeral}"
            cortes.append((inicio, etiqueta))
        for i, (inicio, etq) in enumerate(cortes):
            fin = cortes[i + 1][0] if i + 1 < len(cortes) else len(texto)
            trozo = texto[inicio:fin].strip()
            if trozo:
                fragmentos.append({"articulo": etq, "pagina": numero, "texto": trozo, "norm": normalizar(trozo)})
    return fragmentos


fragmentar = _fragmentos  # lo usa core/ley_chile.py para páginas web oficiales


def cargar(archivo):
    """Devuelve los metadatos del catálogo más los fragmentos del documento."""
    if str(archivo).startswith("ley:"):  # norma servida por chile-law
        from core import ley_chile
        return ley_chile.cargar(archivo)
    meta = next(d for d in listar() if d["archivo"] == archivo)
    fragmentos = _fragmentos(_paginas(CARPETA / archivo))
    return {**meta, "fragmentos": fragmentos, "texto_norm": " ".join(f["norm"] for f in fragmentos)}


LIMITE_COMPLETO = 150_000   # caracteres: hasta aquí el documento va entero al modelo (todas las leyes del catálogo)
LIMITE_EXTRACTO = 60_000    # para normas enormes (el Código del Trabajo, ~600 mil): solo los artículos relevantes
MAX_ARTICULOS_EXTRACTO = 30
_VACIAS = set("que de la el en y a los las del se por con no una un para es al lo como mas pero sus le ya o este "
              "si porque esta entre cuando muy sin sobre tambien me hasta hay donde quien desde todo nos durante "
              "puedo puede pueden mi mis tu cual cuales cuanto cuanta cuantos cuantas hoy debe deben ley chile".split())


def _raiz(p):
    """Raíz tosca para buscar: sin plural y truncada a 5 letras ("aportar"/"aporte" → "aport", "horas" → "hora")."""
    p = p[:-2] if p.endswith("es") and len(p) > 5 else p[:-1] if p.endswith("s") and len(p) > 4 else p
    return p[:5]


def _palabras(texto):
    """Raíces de las palabras con contenido, sin tildes (ver _raiz)."""
    return [_raiz(p) for p in re.findall(r"\w+", normalizar(texto)) if len(p) > 2 and p not in _VACIAS]


def _raices(texto):
    return set(_palabras(texto))


# Cómo pregunta la gente → cómo lo dice la ley (raíces de _palabras). Ayuda al extracto de normas enormes.
_SINONIMOS = {
    "vacacione": "feriado", "vacacion": "feriado", "sueldo": "remuneracion", "salario": "remuneracion",
    "despedir": "despido termino indemnizacion", "despido": "termino indemnizacion", "echar": "despido termino",
    "pagan": "indemnizacion remuneracion", "finiquito": "finiquito termino indemnizacion",
    "casa": "distancia teletrabajo", "remoto": "distancia teletrabajo", "teletrabajo": "distancia",
    "extra": "extraordinaria", "permiso": "permiso licencia", "embarazo": "maternidad fuero", "embarazada": "maternidad fuero",
    "renunciar": "renuncia", "jefe": "empleador", "sindicato": "sindical",
    # urbanismo
    "inmobiliario": "densificacion proyecto", "inmobiliaria": "densificacion proyecto", "edificio": "edificacion",
    "construyo": "construccion permiso multa", "ampliar": "ampliacion permiso", "vivienda": "vivienda edificacion",
    "barrio": "espacio publico", "plaza": "espacio publico", "multa": "multa infraccion", "terreno": "predio terreno",
}


_SINONIMOS_RAIZ = {}


def _terminos(consulta):
    if not _SINONIMOS_RAIZ:
        for k, v in _SINONIMOS.items():
            _SINONIMOS_RAIZ.setdefault(_raiz(normalizar(k)), set()).update(_palabras(v))
    terminos = _raices(consulta)
    for t in list(terminos):
        terminos |= _SINONIMOS_RAIZ.get(t, set())
    return terminos


def extracto(doc, consulta, limite=LIMITE_EXTRACTO):
    """Los fragmentos más relevantes para `consulta`, en el orden del documento, más los transitorios relacionados de
    los elegidos (doc["relacionados"]: artículo -> etiquetas de fragmentos anexos). Puntaje: palabras de la consulta
    que aparecen en el fragmento, con más peso si están en su etiqueta o son poco frecuentes en el documento."""
    terminos = _terminos(consulta)
    fragmentos = doc["fragmentos"]
    if not terminos:
        return fragmentos[:MAX_ARTICULOS_EXTRACTO]
    # BM25: cuántas veces aparece cada término (con saturación), qué tan raro es en el documento y el largo del
    # fragmento; bono si el término está al comienzo (la primera frase suele decir de qué trata el artículo).
    conteos = [Counter(_palabras(f["texto"])) for f in fragmentos]
    largos = [sum(c.values()) or 1 for c in conteos]
    promedio = sum(largos) / len(largos)
    df = Counter(t for c in conteos for t in terminos if c[t])
    n = len(fragmentos)
    puntajes = []
    for i, (f, c, largo) in enumerate(zip(fragmentos, conteos, largos)):
        inicio = set(_palabras(f["texto"][:180]))
        puntaje = 0.0
        for t in terminos:
            if not c[t]:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            tf = c[t] * 2.2 / (c[t] + 1.2 * (0.25 + 0.75 * largo / promedio))
            puntaje += idf * tf * (1.6 if t in inicio else 1.0)
        if puntaje:
            puntajes.append((-puntaje, i))
    elegidos, total = set(), 0
    for _, i in sorted(puntajes)[:MAX_ARTICULOS_EXTRACTO]:
        total += len(fragmentos[i]["texto"])
        if total > limite and elegidos:
            break
        elegidos.add(i)
    etiquetas = {fragmentos[i]["articulo"] for i in elegidos}
    anexos = {e for a in etiquetas for e in (doc.get("relacionados") or {}).get(a, [])}
    elegidos |= {i for i, f in enumerate(fragmentos) if f["articulo"] in anexos}
    return [fragmentos[i] for i in sorted(elegidos)]


def para_prompt(doc, consulta=""):
    """El documento para el contexto del modelo, con etiquetas de artículo y página.

    Entero si cabe. Si es enorme, solo los artículos relevantes para `consulta` (y sus transitorios relacionados): las
    citas se verifican igual contra el documento completo."""
    fragmentos = doc["fragmentos"]
    nota = ""
    if sum(len(f["texto"]) for f in fragmentos) > LIMITE_COMPLETO:
        fragmentos = extracto(doc, consulta)
        nota = (f"(EXTRACTO: los {len(fragmentos)} fragmentos más relevantes para la consulta, de "
                f"{len(doc['fragmentos'])}. Si la respuesta no está aquí, di que no aparece en el extracto.)")
    partes = [f"TÍTULO: {doc['titulo']}"]
    if doc.get("advertencias"):
        partes.append("ADVERTENCIAS DE LA FUENTE:\n" + "\n".join(f"- {a}" for a in doc["advertencias"]))
    partes += [p for p in (nota, "=== INICIO DEL DOCUMENTO ===") if p]
    partes += [f"[{donde(f, ' | ')}]\n{f['texto']}" for f in fragmentos]
    return "\n\n".join(partes + ["=== FIN DEL DOCUMENTO ==="])
