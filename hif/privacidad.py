"""Oculta datos personales (RUT, correos, teléfonos y nombres de personas) antes de guardar un texto.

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


# Nombres de personas (issue #100, Ley 21.719): heurística conservadora. Solo oculta un nombre propio cuando viene
# después de un tratamiento («don», «sra.») o de un rol («el capataz», «la vecina»). Así no confunde lugares ni
# empresas («Estación Central», «Calbuco»), a costa de dejar pasar un nombre suelto: por eso el aviso de privacidad
# pide no nombrar personas.
_NOMBRE = r"[A-ZÁÉÍÓÚÑ][a-záéíóúñü]+(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñü]+){0,3}"
_PREVIO = (r"(?:don|doña|sr\.?|sra\.?|srta\.?|señor|señora|señorita|"
           r"(?:el|la|al|del|un|una|mi|su|nuestro|nuestra)\s+(?:capataz|jefe|jefa|supervisor|supervisora|vecino|vecina|"
           r"gerente|inspector|inspectora|dueño|dueña|ingeniero|ingeniera|trabajador|trabajadora|guardia|chofer|"
           r"conductor|conductora|encargado|encargada|alcalde|alcaldesa|concejal|concejala|funcionario|funcionaria|"
           r"administrador|administradora|presidente|presidenta|profesor|profesora|doctor|doctora))")
_NOMBRE_PERSONA = re.compile(rf"(?<!\w)((?i:{_PREVIO}))(\s+){_NOMBRE}")  # el rol sin importar mayúsculas; el nombre, con mayúscula


def ocultar_nombres(texto: str) -> str:
    """«el capataz Juan Pérez» → «el capataz [NOMBRE]». El rol se mantiene: sirve para entender el reporte."""
    return _NOMBRE_PERSONA.sub(lambda m: m.group(1) + m.group(2) + "[NOMBRE]", texto)
