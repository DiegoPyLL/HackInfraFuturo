"""Una ley con su contexto (La Ley Clara): fallos y dictámenes que la mencionan, vía Croma.

La lógica vive en hif/normativa/contexto.py, compartida con el servidor MCP (chile_law_in_practice). Aquí solo se
saca el número de la ley del documento y se miden las llamadas con las métricas de la app.
"""
from core import metricas, servicios
from hif.normativa import contexto as _contexto
from hif.normativa.contexto import FUENTES, POR_FUENTE, RE_LEY, con_puntos, numero_ley  # noqa: F401


def buscar(doc, fuentes=None):
    """Lo que dicen tribunales y organismos sobre la ley del documento, o None si no es una ley numerada o no hay Croma."""
    numero = numero_ley(doc)
    if not numero or not servicios.disponible("croma"):
        return None
    return _contexto.buscar_por_numero(numero, fuentes, medir=metricas.medir)
