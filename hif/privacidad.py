"""Oculta datos personales (RUT, correos, teléfonos y nombres de personas) antes de guardar un texto.

Lo usan los reportes de vecinos de la capa Calle (`hif/calle.py`).
"""

from __future__ import annotations

import re
from typing import Any

_DATOS_PERSONALES = [
    (re.compile(r"(?<!\d)\d{1,2}\.?\d{3}\.?\d{3}-[\dkK](?![\w])"), "[RUT]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[CORREO]"),
    # Celulares y fijos. No lo son un número dentro de un enlace (`?id=212345678`) ni lo que empieza como una fecha o
    # un folio (`2026-12-07 9:30`, `2026-01-35-4` en un expediente del SEIA).
    (re.compile(r"(?:\+?56[\s.-]?)?(?<![\d=/])(?!\d{4}-\d{2}-\d{2})[29](?:[\s.-]?\d){8}(?!\d)"), "[TELÉFONO]"),
]


def ocultar_datos(texto: str) -> str:
    for patron, reemplazo in _DATOS_PERSONALES:
        texto = patron.sub(reemplazo, texto)
    return texto


# Nombres de personas (issue #100, Ley 21.719): heurística conservadora. Solo oculta un nombre propio cuando viene
# después de un tratamiento («don», «sra.», «dr.») o de un rol («el capataz», «la vecina»). Así no confunde lugares ni
# empresas («Estación Central», «Calbuco»), a costa de dejar pasar un nombre suelto o escrito en minúsculas: por eso
# el aviso de privacidad pide no nombrar personas.
_MAYUS, _MINUS = "A-ZÁÉÍÓÚÑÜ", "a-záéíóúñü"
_PALABRA = rf"[{_MAYUS}](?:'[{_MAYUS}])?[{_MINUS}]+(?:-[{_MAYUS}][{_MINUS}]+)?"  # Pérez, O'Ryan, Soto-Aguilar
_UNION = r"(?:\s+(?:del|de(?:\s+(?:la|los|las))?|y))?\s+"  # Pedro de la Fuente, María de los Ángeles
_NOMBRE = rf"{_PALABRA}(?:{_UNION}{_PALABRA}){{0,3}}"
_ROLES = ("capataz", "jefe", "jefa", "supervisor", "supervisora", "vecino", "vecina", "gerente", "inspector",
          "inspectora", "dueño", "dueña", "ingeniero", "ingeniera", "trabajador", "trabajadora", "guardia", "chofer",
          "conductor", "conductora", "encargado", "encargada", "alcalde", "alcaldesa", "concejal", "concejala",
          "funcionario", "funcionaria", "administrador", "administradora", "presidente", "presidenta", "profesor",
          "profesora", "doctor", "doctora", "maestro", "obrero", "obrera", "operario", "operaria", "contratista",
          "arquitecto", "arquitecta", "abogado", "abogada", "director", "directora", "dirigente", "carabinero",
          "carabinera", "señor", "señora")
_PREVIO = (r"(?:don|doña|sr\.?|sra\.?|srta\.?|dr\.|dra\.|señor|señora|señorita|"
           r"(?:el|la|al|del|un|una|mi|su|tu|nuestro|nuestra|ese|esa|este|esta)\s+(?:" + "|".join(_ROLES) + "))")
_NOMBRE_PERSONA = re.compile(rf"(?<![\w.])((?i:{_PREVIO}))(\s+)({_NOMBRE})")  # el rol sin importar mayúsculas
# «calle Don Bosco», «Escuela Doña Isabel», «Villa Presidente Ríos»: el tratamiento es parte del nombre de un lugar.
_LUGAR_ANTES = re.compile(r"(?i:\b(?:calle|avenida|av\.|pasaje|psje\.|plaza|villa|población|poblacion|parque|"
                          r"escuela|colegio|liceo|hospital|consultorio|cesfam|estación|estacion|metro|puente|cerro|"
                          r"sector|club|fundo|hacienda|sindicato|junta|calles|esquina))\s+$")
# Palabras con mayúscula que no son nombres: «llamé al guardia. Nadie vino» sin el punto.
_NO_NOMBRES = {"nadie", "nunca", "hoy", "ayer", "mañana", "después", "despues", "ahora", "ahí", "ahi", "aquí",
               "aqui", "también", "tambien", "pero", "porque", "cuando", "entonces", "luego", "siempre", "todos",
               "todas", "nada", "no", "sí", "si", "ya", "y", "que", "dijo", "dice"}


def _reemplazar(m: re.Match[str]) -> str:
    if m.group(3).split()[0].lower() in _NO_NOMBRES or _LUGAR_ANTES.search(m.string[:m.start()]):
        return m.group(0)
    return m.group(1) + m.group(2) + "[NOMBRE]"


def ocultar_nombres(texto: str) -> str:
    """«el capataz Juan Pérez» → «el capataz [NOMBRE]». El rol se mantiene: sirve para entender el reporte."""
    return _NOMBRE_PERSONA.sub(_reemplazar, texto)


# Titulares de proyectos, derechos de agua y sancionatorios (SEIA, DGA, SMA): muchos son personas naturales. La API
# muestra solo los que se reconocen como empresa u organismo; el resto sale como PERSONA_NATURAL. Es deliberadamente
# conservador: una empresa sin forma jurídica reconocible queda oculta, nunca al revés.
PERSONA_NATURAL = "titular persona natural"  # la misma etiqueta que hif.lentes.snifa.PERSONA y el sitio público
_JURIDICA = re.compile(
    r"\b(s\.?\s?a\.?|s\.?p\.?a\.?|spa|ltda\.?|limitada|e\.?i\.?r\.?l\.?|s\.?a\.?c\.?|sociedad|soc\.|empresa|compa[nñ][ií]a|"
    r"cia\.?|corporaci[oó]n|fundaci[oó]n|cooperativa|asociaci[oó]n|comunidad|municipalidad|ilustre|ministerio|"
    r"servicio|serviu|direcci[oó]n|gobierno|fisco|universidad|instituto|colegio|club|iglesia|obispado|arzobispado|"
    r"junta|comit[eé]|sindicato|banco|holding|inversiones|inmobiliaria|constructora|agr[ií]cola|forestal|minera|"
    r"pesquera|aguas|el[eé]ctrica|energ[ií]a|transmisora|generadora|ingenier[ií]a|inc\.?|ltd\.?|corp\.?|llc|gmbh|"
    r"s\.?a\.?s\.?|ej[eé]rcito|armada|fuerza a[eé]rea|carabineros|hospital|codelco|enap|metro)\b", re.IGNORECASE)


def titular_publico(nombre: Any) -> str:
    """El titular si es empresa u organismo; si no, PERSONA_NATURAL (Ley 21.719: datos personales)."""
    texto = str(nombre or "").strip()
    if not texto:
        return ""
    from hif.lentes.snifa import (
        EMPRESA,  # el criterio del sitio público (hif/zona/publico.py): se muestra lo mismo
    )
    return texto if _JURIDICA.search(texto) or EMPRESA.search(texto) else PERSONA_NATURAL
