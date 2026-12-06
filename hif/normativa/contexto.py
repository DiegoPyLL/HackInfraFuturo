"""Una ley con su contexto: cómo la aplican los tribunales y los organismos (vía Croma, 1 crédito por búsqueda). Lo usan el MCP y La Ley Clara.

Para la ley que se está leyendo busca, en las fuentes chilenas de Croma, lo que la menciona:
- Corte Suprema (Poder Judicial): fallos que la aplican.
- Tribunal Constitucional: requerimientos sobre sus preceptos (inaplicabilidad, inconstitucionalidad).
- Contraloría: dictámenes que la interpretan para los organismos públicos.
- Dirección del Trabajo y SUSESO: dictámenes laborales y de seguridad social.

Croma busca con "todas las palabras deben aparecer" y cada fuente escribe el número distinto ("Ley 18458" en
Contraloría, "Ley 16.395" en SUSESO, "19.628" en el texto de los fallos). Por eso se prueba primero con puntos y, si no
hay resultados, sin puntos. La variante que encuentra resultados queda en las métricas para ajustar esta tabla.

Las fuentes y sus campos están documentados en docs/croma/chile.md y docs/croma/referencia-chile-global.md.
"""
import re
from contextlib import nullcontext

from hif import mcp
from hif.http import ServiceError

POR_FUENTE = 3  # resultados que se muestran por fuente
RE_LEY = re.compile(r"\bLey\s+(?:N[°º.]?\s*)?(\d{1,3}(?:\.\d{3})+|\d{4,6})\b", re.IGNORECASE)


def numero_ley(doc):
    """"Ley 19.628 · Sobre protección…" -> "19628". None si el documento no es una ley numerada."""
    m = RE_LEY.search((doc or {}).get("titulo") or "")
    return m.group(1).replace(".", "") if m else None


def con_puntos(numero):
    return f"{int(numero):,}".replace(",", ".")


def _primero(*valores):
    return next((v for v in valores if v), None)


def _url(r):
    return _primero(r.get("official_url"), r.get("source_document_url"), r.get("document_url"))


def _corte_suprema(r):
    return {"titulo": _primero(r.get("case_title"), f"Rol {r.get('case_number')}" if r.get("case_number") else None,
                               "Fallo de la Corte Suprema"),
            "fecha": r.get("ruling_date"),
            "detalle": " · ".join(x for x in (r.get("case_number") and f"Rol {r['case_number']}",
                                              ", ".join(r.get("matters") or [])[:120], r.get("outcome")) if x),
            "url": r.get("document_url")}


def _tc(r):
    return {"titulo": _primero(r.get("caption"), f"Rol {r.get('rol')}"),
            "fecha": r.get("sentence_date"),
            "detalle": " · ".join(x for x in (r.get("procedure_name"), r.get("outcome")) if x),
            "url": _url(r)}


def _contraloria(r):
    return {"titulo": f"Dictamen {r.get('number')}/{r.get('year')}" if r.get("number") else "Dictamen",
            "fecha": r.get("issued_date"), "detalle": r.get("subject"), "url": _url(r)}


def _dt(r):
    return {"titulo": _primero(r.get("title"), f"Pronunciamiento {r.get('number')}"),
            "fecha": r.get("issued_at"), "detalle": r.get("summary"), "url": _url(r)}


def _suseso(r):
    return {"titulo": _primero(r.get("title"), f"Dictamen {r.get('number')}"),
            "fecha": r.get("issued_date"), "detalle": r.get("summary"), "url": _url(r)}


# clave, nombre visible, qué es, palabras de la herramienta MCP, argumentos fijos, cómo leer un resultado
FUENTES = [
    ("corte_suprema", "Corte Suprema", "Fallos que aplican la ley",
     ("pjud", "supreme", "rulings", "search"), {}, _corte_suprema),
    ("tribunal_constitucional", "Tribunal Constitucional", "Requerimientos sobre sus artículos",
     ("tc_cl", "rulings", "search"), {}, _tc),
    ("contraloria", "Contraloría", "Dictámenes para los organismos públicos",
     ("contraloria", "dictamenes", "search"), {}, _contraloria),
    ("direccion_trabajo", "Dirección del Trabajo", "Dictámenes laborales",
     ("dt_cl", "pronouncements", "search"), {"type": "dictamen"}, _dt),
    ("suseso", "SUSESO", "Dictámenes de seguridad social",
     ("suseso", "dictamenes", "search"), {}, _suseso),
]


def _buscar(clave, palabras, fijos, numero, medir):
    """Prueba "ley 19.628" y, si no hay nada, "ley 19628". Devuelve (resultados, total, total exacto, variante)."""
    herramienta = mcp.buscar_herramienta("croma", palabras)
    for variante in (f"ley {con_puntos(numero)}", f"ley {numero}"):
        with medir("croma", f"contexto_{clave}", creditos=1):
            datos = mcp.datos(mcp.call(
                "croma", herramienta, {"query": variante, "per_page": POR_FUENTE, **fijos}))
        resultados = (datos or {}).get("results") or []
        if resultados:
            return resultados, datos.get("total") or len(resultados), datos.get("total_is_exact") is not False, variante
    return [], 0, True, None


def buscar_por_numero(numero, fuentes=None, medir=None):
    """Lo que dicen tribunales y organismos sobre la Ley `numero` ("19628"), vía Croma.

    Devuelve {"numero": "19628", "fuentes": [{clave, nombre, que_es, total, exacto, items[], error}]}. Una fuente que
    falla no bota a las demás. `medir(fuente, operacion, creditos=...)` es un context manager opcional (métricas).
    """
    medir = medir or (lambda *a, **k: nullcontext())
    salida = []
    for clave, nombre, que_es, palabras, fijos, leer in FUENTES:
        if fuentes and clave not in fuentes:
            continue
        fila = {"clave": clave, "nombre": nombre, "que_es": que_es, "total": 0, "exacto": True, "items": [], "error": None}
        try:
            resultados, total, exacto, _ = _buscar(clave, palabras, fijos, numero, medir)
            fila.update(total=total, exacto=exacto, items=[leer(r) for r in resultados[:POR_FUENTE] if isinstance(r, dict)])
        except ServiceError as e:
            fila["error"] = "No respondió. Intenta en un rato."
            print(f"[normativa] Contexto {clave}: {e}")
        salida.append(fila)
    return {"numero": str(numero), "fuentes": salida}
