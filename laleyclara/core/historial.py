"""«¿Qué cambió en esta ley?»: el historial de versiones de una norma, desde Ley Chile vía Croma.

Croma entrega por cada versión del texto las normas que la modificaron (`versions[].modified_by`) y, por cada artículo,
la fecha de la versión de la que viene su texto (`articles[].version_date`), es decir, cuándo cambió por última vez.
Con eso se arma una línea de tiempo: qué ley cambió esta, desde cuándo rige el cambio y qué artículos tienen hoy el
texto de ese cambio. No hay texto antiguo para comparar: se dice qué se tocó, no cómo era antes.

Para un PDF guardado, además avisa si la ley cambió después de la versión del PDF (fecha en `fuente_nombre`).

Cuesta 1 crédito (la norma) o 2 (búsqueda por número + norma) cuando el documento no vino de Croma.
"""
import re
from datetime import date

from core import contexto, metricas, servicios
from core.ley_chile import CROMA, _etiqueta, _nombre
from hif.normativa import historial as _historial
from hif.normativa.historial import TIPOS, TOLERANCIA_DIAS  # noqa: F401

MESES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12}
RE_VERSION_PDF = re.compile(r"versi[óo]n del (\d{1,2})-([a-z]{3})-(\d{4})", re.IGNORECASE)


class ErrorHistorial(Exception):
    """No se pudo armar el historial. El mensaje se puede mostrar tal cual."""


def fecha_pdf(doc):
    """"…(versión del 09-may-2023)" -> "2023-05-09". None si no la indica."""
    m = RE_VERSION_PDF.search(doc.get("fuente_nombre") or "")
    if not m or m.group(2).lower() not in MESES:
        return None
    return date(int(m.group(3)), MESES[m.group(2).lower()], int(m.group(1))).isoformat()


def _norma(doc):
    """La norma completa en Croma: por su id si el documento vino de Croma, si no buscándola por número."""
    archivo = str(doc.get("archivo", ""))
    if archivo.startswith(CROMA):
        norm_id = archivo[len(CROMA):]
    else:
        numero = contexto.numero_ley(doc)
        if not numero:
            raise ErrorHistorial("Este documento no es una ley numerada.")
        with metricas.medir("croma", "historial_buscar", creditos=1):
            rs = servicios.mcp.croma_laws_search("", per_page=1, type="ley", number=numero).get("results") or []
        if not rs:
            raise ErrorHistorial("Ley Chile vía Croma todavía no tiene el historial de esta ley.")
        norm_id = rs[0]["norm_id"]
    with metricas.medir("croma", "historial_norma", creditos=1):
        datos = servicios.mcp.croma_law(norm_id, offset=0, limit=500)
    norma = datos.get("norm") if isinstance(datos, dict) else None
    if not norma:
        raise ErrorHistorial("Ley Chile vía Croma todavía no tiene el historial de esta ley.")
    return norma


def armar(norma, fecha_documento=None):
    """Historial a partir de la respuesta de `leychile_norm` (lógica compartida en hif/normativa/historial.py)."""
    return _historial.armar(norma, fecha_documento, etiqueta=_etiqueta, nombre=_nombre)


def de_documento(doc):
    """Historial de la ley del documento. Lanza ErrorHistorial con un mensaje para la persona."""
    if not servicios.disponible("croma"):
        raise ErrorHistorial("El historial necesita la conexión con Ley Chile vía Croma.")
    try:
        return armar(_norma(doc), fecha_pdf(doc))
    except servicios.ServiceError as e:
        raise ErrorHistorial("Ley Chile no respondió. Intenta en un rato.") from e
