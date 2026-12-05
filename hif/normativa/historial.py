"""Historial de versiones de una norma (Ley Chile vía Croma): qué ley la cambió, desde cuándo y qué artículos tocó.

Croma entrega por cada versión las normas que la modificaron (`versions[].modified_by`) y, por cada artículo, la fecha
de la versión de la que viene su texto (`articles[].version_date`). Con eso se arma una línea de tiempo. No hay texto
antiguo para comparar: se dice qué se tocó, no cómo era antes. Lo usan el MCP (chile_law_history) y La Ley Clara.
"""
from __future__ import annotations

from datetime import date
from typing import Callable

from hif.agente import _etiqueta as _etiqueta_croma
from hif.agente import _nombre, _url_bcn

TOLERANCIA_DIAS = 3  # Croma a veces fecha la parte un día antes o después que la versión
TIPOS = {"MODIFICACION": "Modificación", "DEROGACION": "Derogación", "DEROGACION PARCIAL": "Derogación parcial",
         "TEXTO REFUNDIDO": "Texto refundido", "INTERPRETACION": "Interpretación"}


def _dias(a: str, b: str) -> int:
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)


def _titulo(texto) -> str:
    texto = " ".join(str(texto or "").split())
    return texto.capitalize() if texto.isupper() else texto


def armar(norma: dict, fecha_documento: str | None = None, etiqueta: Callable[[dict], str] | None = None,
          nombre: Callable[[str], str] | None = None) -> dict:
    """Historial a partir de la respuesta de `leychile_norm`. Función pura: se prueba sin red.

    `etiqueta` y `nombre` permiten que cada cliente use su forma de nombrar artículos y leyes."""
    etiqueta, nombre = etiqueta or _etiqueta_croma, nombre or _nombre
    articulos = [a for a in norma.get("articles") or [] if a.get("kind") in ("Artículo", "Disposición Transitoria", "Anexo")]
    publicacion = norma.get("publication_date")
    cambios = []
    for v in norma.get("versions") or []:
        for m in v.get("modified_by") or []:
            desde = m.get("effective_date") or m.get("publication_date")
            if not desde:
                continue
            cambios.append({"desde": desde, "publicada": m.get("publication_date"), "norm_id": m.get("norm_id"),
                            "ley": nombre(f"{(m.get('type') or 'Ley').capitalize()} {m.get('number') or ''}".strip()),
                            "titulo": _titulo(m.get("title")) or None,
                            "tipo": TIPOS.get((m.get("change") or "").upper(), (m.get("change") or "").capitalize()),
                            "url": _url_bcn(m["norm_id"]) if m.get("norm_id") else None, "articulos": []})
    cambios.sort(key=lambda c: c["desde"], reverse=True)
    # cada artículo va al cambio cuya fecha calza con la de su texto; el resto es texto original (o sin cambio conocido)
    originales, sin_calce = [], {}
    for a in articulos:
        fecha = a.get("version_date")
        e = etiqueta(a)
        cambio = next((c for c in cambios if fecha and _dias(c["desde"], fecha) <= TOLERANCIA_DIAS), None)
        if cambio:
            cambio["articulos"].append(e)
        elif not fecha or (publicacion and _dias(fecha, publicacion) <= TOLERANCIA_DIAS):
            originales.append(e)
        else:
            sin_calce.setdefault(fecha, []).append(e)
    vigente = norma.get("current_version_date")
    return {
        "norm_id": norma.get("norm_id"), "nombre": nombre(norma.get("name")), "publicacion": publicacion,
        "vigente_desde": vigente, "versiones": norma.get("version_count") or len(norma.get("versions") or []),
        "derogada": bool(norma.get("repealed")), "cambios": cambios, "originales": originales,
        "otras_fechas": [{"desde": f, "articulos": arts} for f, arts in sorted(sin_calce.items(), reverse=True)],
        "fecha_documento": fecha_documento,
        "documento_desactualizado": bool(fecha_documento and vigente and vigente > fecha_documento),
        "cambios_posteriores": [c for c in cambios if fecha_documento and c["desde"] > fecha_documento],
        "parcial": bool(norma.get("has_more")),
        "url": norma.get("official_url") or (_url_bcn(norma["norm_id"]) if norma.get("norm_id") else None),
    }
