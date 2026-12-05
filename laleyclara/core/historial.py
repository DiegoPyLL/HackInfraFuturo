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
from core.ley_chile import CROMA, _etiqueta, _nombre, _titulo, url_bcn

MESES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12}
RE_VERSION_PDF = re.compile(r"versi[óo]n del (\d{1,2})-([a-z]{3})-(\d{4})", re.IGNORECASE)
TOLERANCIA_DIAS = 3  # Croma a veces fecha la parte un día antes o después que la versión
TIPOS = {"MODIFICACION": "Modificación", "DEROGACION": "Derogación", "DEROGACION PARCIAL": "Derogación parcial",
         "TEXTO REFUNDIDO": "Texto refundido", "INTERPRETACION": "Interpretación"}


class ErrorHistorial(Exception):
    """No se pudo armar el historial. El mensaje se puede mostrar tal cual."""


def fecha_pdf(doc):
    """"…(versión del 09-may-2023)" -> "2023-05-09". None si no la indica."""
    m = RE_VERSION_PDF.search(doc.get("fuente_nombre") or "")
    if not m or m.group(2).lower() not in MESES:
        return None
    return date(int(m.group(3)), MESES[m.group(2).lower()], int(m.group(1))).isoformat()


def _dias(a, b):
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)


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
    """Historial a partir de la respuesta de `leychile_norm`. Función pura: se prueba sin red."""
    articulos = [a for a in norma.get("articles") or [] if a.get("kind") in ("Artículo", "Disposición Transitoria", "Anexo")]
    publicacion = norma.get("publication_date")
    cambios = []
    for v in norma.get("versions") or []:
        for m in v.get("modified_by") or []:
            desde = m.get("effective_date") or m.get("publication_date")
            if not desde:
                continue
            cambios.append({"desde": desde, "publicada": m.get("publication_date"), "norm_id": m.get("norm_id"),
                            "ley": _nombre(f"{(m.get('type') or 'Ley').capitalize()} {m.get('number') or ''}".strip()),
                            "titulo": _titulo(m.get("title")) or None, "tipo": TIPOS.get((m.get("change") or "").upper(),
                                                                       (m.get("change") or "").capitalize()),
                            "url": url_bcn(m["norm_id"]) if m.get("norm_id") else None, "articulos": []})
    cambios.sort(key=lambda c: c["desde"], reverse=True)
    # cada artículo va al cambio cuya fecha calza con la de su texto; el resto es texto original (o sin cambio conocido)
    originales, sin_calce = [], {}
    for a in articulos:
        fecha = a.get("version_date")
        etiqueta = _etiqueta(a)
        cambio = next((c for c in cambios if fecha and _dias(c["desde"], fecha) <= TOLERANCIA_DIAS), None)
        if cambio:
            cambio["articulos"].append(etiqueta)
        elif not fecha or (publicacion and _dias(fecha, publicacion) <= TOLERANCIA_DIAS):
            originales.append(etiqueta)
        else:
            sin_calce.setdefault(fecha, []).append(etiqueta)
    vigente = norma.get("current_version_date")
    return {
        "norm_id": norma.get("norm_id"), "nombre": _nombre(norma.get("name")), "publicacion": publicacion,
        "vigente_desde": vigente, "versiones": norma.get("version_count") or len(norma.get("versions") or []),
        "derogada": bool(norma.get("repealed")), "cambios": cambios, "originales": originales,
        "otras_fechas": [{"desde": f, "articulos": arts} for f, arts in sorted(sin_calce.items(), reverse=True)],
        "fecha_documento": fecha_documento,
        "documento_desactualizado": bool(fecha_documento and vigente and vigente > fecha_documento),
        "cambios_posteriores": [c for c in cambios if fecha_documento and c["desde"] > fecha_documento],
        "parcial": bool(norma.get("has_more")),
        "url": norma.get("official_url") or (url_bcn(norma["norm_id"]) if norma.get("norm_id") else None),
    }


def de_documento(doc):
    """Historial de la ley del documento. Lanza ErrorHistorial con un mensaje para la persona."""
    if not servicios.disponible("croma"):
        raise ErrorHistorial("El historial necesita la conexión con Ley Chile vía Croma.")
    try:
        return armar(_norma(doc), fecha_pdf(doc))
    except servicios.ServiceError as e:
        raise ErrorHistorial("Ley Chile no respondió. Intenta en un rato.") from e
