"""Corta por artículo el texto de una norma leída desde la página de Ley Chile (bcn.cl) y le quita las notas al margen.

La página de la BCN intercala en el texto las notas al margen que dicen qué ley introdujo o modificó cada parte:

    Art. 1.o Las relaciones laborales entre L. 18620 ART. PRIMERO Art. 1º los empleadores y los trabajadores…
    Artículo 22.- Ley 21561 Art. 1 N° 1 a) D.O. 26.04.2023 La duración de la jornada ordinaria…

Si se dejan, ninguna cita textual real calza. Aquí se separan: el texto queda limpio (es lo que se cita y se verifica)
y las notas quedan aparte, en `modificaciones`, porque dicen qué ley tocó el artículo y cuándo. A veces la nota parte
una palabra ("Queda[nota]rán"): se vuelve a unir si la palabra completa aparece en el resto del documento.

También se separan los bloques «NOTA:» de la BCN (aclaraciones editoriales, no son texto legal) y los títulos de
LIBRO/TÍTULO/Capítulo/Párrafo, que quedan como `seccion` del artículo. Los artículos transitorios se reconocen porque la
numeración vuelve a empezar después del articulado permanente.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field

_ORDINAL = (r"(?i:(?:(?:d[ée]cimo|vig[ée]simo|trig[ée]simo)\s+)?(?:primero|segundo|tercero|cuarto|quinto|sexto|"
            r"s[ée]ptimo|octavo|noveno)|d[ée]cimo|und[ée]cimo|duod[ée]cimo|vig[ée]simo|trig[ée]simo|[úu]nico)"
            r"|[A-ZÁÉÍÓÚ]{5,}")
_ROMANO = r"(?:[a-z]|i{1,3}|iv|vi{0,3}|ix|x)(?:\.\d+)?"
_FECHA_DO = r"D\.O\.\s*\d{2}\.\d{2}\.\d{4}"

# Una nota al margen: ley + artículo + (número, letras, incisos) + D.O. + en las antiguas, la numeración original.
NOTA_MARGEN = re.compile(
    r"(?:\bL\.|\bLey|\bLEY|\bD\.?F\.?L\.?|\bD\.?L\.?)\s*N?[°º]?\s*\d{1,3}(?:\.\d{3}|\d{3})"
    r"\s*,?\s+(?:ART(?:ICULO)?|Art(?:[íi]culo)?)\.?\s*(?:\d+\s*[°º]?(?:\s*(?:bis|ter|(?i:transitorio)))*|" + _ORDINAL + r")"
    r"(?:[\s,]*(?:N[°ºoª]s?\.?|Nos\.?)\s*\d+(?:\s*bis)?(?:\s*(?:,|y)\s*\d+)*"
    r"|[\s,]*(?:y\s+)?(?:letras?\s+)?" + _ROMANO + r"\.?\)"
    r"|[\s,]*" + _ROMANO + r"\.?(?=\s*(?:,|y\s|" + _FECHA_DO + r")))*"
    r"(?:\s*" + _FECHA_DO + r")?"
    r"(?:\s+Art\.\s*\d+\s*[°º]?(?:\s*(?:bis|ter))?)?"
)
# Restos que quedan antes de un «D.O. fecha» (listas de letras o números sueltos) y las notas de aviso.
NOTA_RESTO = re.compile(
    r"(?:(?:,|\by\b|N[°ºoª]s?\.?|Nos\.?|\b" + _ROMANO + r"\.?\)?|\d+)\s*)*" + _FECHA_DO
    + r"|AVI\s+S/N,\s*TRABAJO\s+" + _FECHA_DO
    # notas truncas: "L. 19.250" sola o "L. 19.069 Art. Nº 5" ("L." con punto es siempre nota; el texto dice "ley")
    + r"|\bL\.\s*\d{1,2}\.\d{3}(?:\s+Art\.?(?:\s*N[°ºo]\s*\d+)?)?"
)
# "161-A", "183-AA", "183-Ñ", "211-B bis", "9 bis", "23 Bis", "145 bis A", "152 quáter G", "152 quinquies A"
_LATIN = (r"(?i:bis|ter|qu[áa]ter|quinquies|sexies|septies|octies|nonies|decies|undecies|duodecies|terdecies|"
          r"quaterdecies|quindecies)")
_SUFIJO = (r"(?:\s*-\s*[A-ZÑ]{1,2}\b(?:\s+" + _LATIN + r"\b)?"
           r"|\s+" + _LATIN + r"\b(?:\s+[A-ZÑ]{1,2}\b(?:\s+" + _LATIN + r"\b)?)?)")
ENCABEZADO = re.compile(
    r"^\s*(?:Art[íi]culo|ARTICULO|ARTÍCULO|Art\.)\s*(\d+)(?:\s*(?:\.o\b|o\b|[°º]))?(" + _SUFIJO + r")?"
    r"\s*(?:\.o\b|[°º])?\s*(?:\.-|\.|-|–)?\s*"
)
SECCION = re.compile(r"^\s*(LIBRO|T[ÍI]TULO|Cap[íi]tulo|CAP[ÍI]TULO|P[áa]rrafo|PÁRRAFO)\b")
CIERRE = re.compile(r"^\s*(An[óo]tese|T[óo]mese raz[óo]n|Lo que transcribo)", re.IGNORECASE)
MARCA = "⁣"  # separador invisible donde estaba una nota; después se decide si va un espacio o se une la palabra


@dataclass
class Articulo:
    articulo: str                  # "Artículo 22", "Artículo 161-A", "Artículo 9 bis", "Artículo 3 transitorio"
    numero: str                    # "22", "161-A", "9 bis"
    texto: str                     # texto limpio, sin notas al margen: es lo que se cita
    transitorio: bool = False
    seccion: str = ""              # último LIBRO/TÍTULO/Capítulo/Párrafo visto
    modificaciones: list[str] = field(default_factory=list)  # notas al margen: qué ley tocó el artículo
    notas_bcn: list[str] = field(default_factory=list)       # bloques «NOTA:» de la BCN


def _marcar(texto: str, marca: str = MARCA) -> tuple[str, list[str]]:
    """Reemplaza cada nota por `marca` (un solo carácter, así no cambian las posiciones del resto)."""
    notas = [m.group(0).strip() for m in NOTA_MARGEN.finditer(texto)]
    texto = NOTA_MARGEN.sub(marca, texto)
    notas += [m.group(0).strip() for m in NOTA_RESTO.finditer(texto)]
    return NOTA_RESTO.sub(marca, texto), notas


def limpiar(texto: str, marca: str = " ") -> tuple[str, list[str]]:
    """Quita las notas al margen. Devuelve (texto limpio, notas encontradas en orden)."""
    limpio, notas = _marcar(texto, marca)
    limpio = re.sub(r" +([,.;:])", r"\1", limpio)
    return re.sub(r"[ \t]+", " ", limpio).strip(), notas


def _unir_palabras(articulos: list[Articulo]) -> None:
    """Une "Queda" + "rán" si "quedarán" aparece en el documento y alguna de las mitades no. Si no, deja un espacio."""
    patron = re.compile(r"(\w+)[ \t]*" + MARCA + r"[ \t]*(\w+)")
    # el vocabulario sale del texto sin las mitades pegadas a una marca: si no, "rán" contaría como palabra conocida
    vocab = {w.lower() for a in articulos for w in re.findall(r"\w+", patron.sub(" ", a.texto).replace(MARCA, " "))}

    def decidir(m: re.Match) -> str:
        izq, der = m.group(1), m.group(2)
        suelta = any(len(p) == 1 and p.lower() not in "aeouy" for p in (izq, der))  # "La[nota]s", "E[nota]n"
        if (izq + der).lower() in vocab and (izq.lower() not in vocab or der.lower() not in vocab or suelta):
            return izq + der
        return f"{izq} {der}"

    for a in articulos:
        texto = patron.sub(decidir, a.texto)
        texto = re.sub(r"[ \t]*" + MARCA + r"[ \t]*", " ", texto)
        a.texto = re.sub(r" +([,.;:])", r"\1", re.sub(r"[ \t]+", " ", texto)).strip()


def _etiqueta(numero: str, sufijo: str | None) -> str:
    sufijo = " ".join((sufijo or "").split())
    if sufijo.startswith("-"):
        return f"{numero}-{sufijo[1:].strip()}"
    return f"{numero} {sufijo}" if sufijo else numero


def parsear(markdown: str) -> list[Articulo]:
    """Artículos de la norma en el orden del texto. El encabezado y la promulgación no se incluyen."""
    articulos: list[Articulo] = []
    actual: Articulo | None = None
    seccion, maximo, transitorio, en_nota = "", 0, False, False
    lineas: list[str] = []

    def cerrar() -> None:
        nonlocal actual, lineas
        if actual is not None:
            texto, notas = limpiar("\n".join(lineas), marca=MARCA)
            actual.texto = re.sub(r"\n{3,}", "\n\n", texto).strip()
            actual.modificaciones += [n for n in notas if n not in actual.modificaciones]
            if actual.texto:
                articulos.append(actual)
        actual, lineas = None, []

    markdown = unicodedata.normalize("NFC", markdown)  # "quáter" puede venir con la tilde como carácter aparte
    for linea in markdown.splitlines():
        if CIERRE.match(linea):
            break
        if not linea.strip():
            en_nota = False
            if actual is not None:
                lineas.append("")
            continue
        if re.match(r"^\s*NOTA\b", linea) or en_nota:  # bloque editorial de la BCN, hasta la próxima línea en blanco
            en_nota = True
            if actual is not None:
                actual.notas_bcn.append(linea.strip())
            continue
        if SECCION.match(linea) and len(linea) < 200:
            seccion = limpiar(linea)[0]
            continue
        sin_notas = limpiar(linea)[0]
        if len(sin_notas) < 200 and re.search(r"[A-ZÁÉÍÓÚÑ]{3}", sin_notas) and not re.search(r"[a-záéíóúñ]", sin_notas):
            seccion = f"{seccion} · {sin_notas}" if seccion else sin_notas  # "DE LA JORNADA DE TRABAJO": título, no texto
            continue
        # una nota puede ir entre el número y el sufijo: "Artículo 152 [Ley 21220 Art. Único N° 2] quáter G.-"
        marcada, notas_linea = _marcar(linea)
        m = ENCABEZADO.match(marcada.replace(MARCA, " "))
        junta = re.sub(r"[ \t]*" + MARCA + r"[ \t]*", "", marcada)  # o la nota parte el sufijo: "152 quinqu[nota]ies A.-"
        m_junta = ENCABEZADO.match(junta)
        if m_junta and m_junta.group(2) and not (m and m.group(2)):
            m, marcada = m_junta, junta
        if m:
            numero_base = int(m.group(1))
            if maximo > 100 and numero_base < 50 and not transitorio:  # la numeración volvió a empezar
                transitorio = True
            if not transitorio:
                maximo = max(maximo, numero_base)
            cerrar()
            numero = _etiqueta(m.group(1), m.group(2))
            actual = Articulo(articulo=f"Artículo {numero}" + (" transitorio" if transitorio else ""),
                              numero=numero, texto="", transitorio=transitorio, seccion=seccion,
                              modificaciones=[n for n in notas_linea if NOTA_MARGEN.fullmatch(n) or "D.O." in n])
            lineas = [marcada[m.end():]]  # el resto ya va con marcas; limpiar() no las vuelve a encontrar como notas
            continue
        if actual is not None:
            lineas.append(linea)
    cerrar()
    _unir_palabras(articulos)
    return articulos


_MESES = {"ENE": 1, "FEB": 2, "MAR": 3, "ABR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AGO": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DIC": 12}


def _fecha_bcn(texto: str) -> str | None:
    m = re.search(r"(\d{1,2})-([A-Z]{3})-(\d{4})", texto or "")
    if not m or m.group(2) not in _MESES:
        return None
    return f"{m.group(3)}-{_MESES[m.group(2)]:02d}-{int(m.group(1)):02d}"


def version(markdown: str) -> dict:
    """La versión que muestra la cabecera de la página de Ley Chile: «Versión: Última Versión - 02-OCT-2026» y
    «Última modificación: 02-OCT-2026 - Decreto 68». Campos None si la página no los trae."""
    cabecera = markdown[:5000]
    v = re.search(r"Versi[óo]n:\s*([^\n]*)", cabecera)
    u = re.search(r"[ÚU]ltima modificaci[óo]n:\s*([^\n]*)", cabecera)
    modificadora = None
    if u and " - " in u.group(1):
        modificadora = u.group(1).split(" - ", 1)[1].strip() or None
    return {"version_fecha": _fecha_bcn(v.group(1)) if v else None,
            "ultima_modificacion": modificadora}


def como_dicts(articulos: list[Articulo]) -> list[dict]:
    return [asdict(a) for a in articulos]
