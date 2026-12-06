"""Oculta datos personales (RUT, correos y teléfonos) antes de guardar un texto.

Lo usan los reportes de vecinos de la capa Calle (`hif/calle.py`) y los votos de La Ley Clara
(`laleyclara/core/votos.py`).
"""

from __future__ import annotations

import re

_DATOS_PERSONALES = [
    (re.compile(r"(?<!\d)\d{1,2}\.?\d{3}\.?\d{3}-[\dkK](?![\w])"), "[RUT]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[CORREO]"),
    (re.compile(r"(?:\+?56[\s.-]?)?(?<!\d)[29](?:[\s.-]?\d){8}(?!\d)"), "[TELÉFONO]"),  # celulares y fijos
]


def ocultar_datos(texto: str) -> str:
    for patron, reemplazo in _DATOS_PERSONALES:
        texto = patron.sub(reemplazo, texto)
    return texto
