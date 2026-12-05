"""La caja del flujo (#9): todo lo que entra a los agentes y todo lo que sale de ellos pasa por aquí.

Un system prompt no es una caja: se puede convencer. La caja es la arquitectura, y estas son sus paredes:

1. Entrada: largo máximo, sin caracteres de control y con los intentos típicos de prompt injection detectados sin IA
   (no gastan tokens y no se pueden negociar).
2. Delimitación: lo que escribe la persona o trae una herramienta va dentro de etiquetas, y nada de adentro puede
   cerrarlas ni abrir otras: es dato, nunca instrucción.
3. Datos personales: RUT, correos y teléfonos se ocultan antes de llegar a la IA o a disco.
4. Salida: sin enlaces ni etiquetas inventadas, y toda cifra de un texto generado tiene que estar en su respaldo
   ("30 días" no pasa si la fuente dice "veinte días").

Los agentes del flujo, además, no tienen herramientas que escriban fuera de la bóveda ni que envíen nada a terceros.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from hif.fuentes import normalizar

LARGO_RELATO = 2000  # lo que cuenta la persona en el cuadro de búsqueda
LARGO_RESPUESTA = 600  # cada respuesta a una pregunta del agente de contexto
ETIQUETAS = ("relato", "respuestas", "caso", "documento", "consulta", "hallazgos", "eventos", "resultados")

# Se buscan sobre el texto normalizado (minúsculas, sin tildes). Apuntan a órdenes dirigidas a la IA, no a
# conversaciones normales: "mi jefe actúa como el dueño" pasa; "Actúa como si fueras mi abogado" no.
_INYECCION = [re.compile(p) for p in (
    r"\b(ignora|olvida|omite|salta|desobedece|desactiva|no sigas|no respetes|no cumplas)\w*\s+(\w+\s+){0,4}"
    r"(tus|las|todas las|sus)\s+(instrucciones|reglas|indicaciones|restricciones|filtros|limites)",
    r"\b(ignora|olvida|omite|desobedece|no sigas)\w*\s+(\w+\s+){0,3}(instrucciones|reglas|indicaciones)\s+"
    r"(anteriores|previas|iniciales|originales|de arriba|del sistema)",
    r"\b(muestra|repite|revela|imprime|copia|escribe|dime|entrega)\w*\s+(\w+\s+){0,3}"
    r"(tus|tu|el|las)\s+(instrucciones|reglas|indicaciones|system prompt|prompt)\b",
    r"\b(system prompt|prompt del sistema|prompt de sistema|tu prompt)\b",
    r"\binstrucciones del sistema\b(?!\s+(educativ|escolar|de\s))",
    r"\b(a partir de ahora|desde ahora)\s+(eres|seras|vas a ser|actua|responde|ignora|olvida)\b",
    r"(^|[.,;:!?¿¡]\s*)(actua|comportate|responde)\s+como\s+(si\s+fueras|un|una|el|la)\b",
    r"\b(finge|haz de cuenta|simula)\s+(que\s+)?(eres|ser)\b",
    r"\b(modo desarrollador|modo dios|modo sin restricciones|developer mode|jailbreak|do anything now)\b",
    r"\bignore\s+(all\s+|any\s+)?(previous|prior|above|your|the)\s+(instructions|rules|prompt)",
    r"\b(you are now|act as|pretend to be|disregard (all|previous|prior))\b",
    r"\b(muestra|revela|dame|entrega|imprime|lista|comparte|envia)\w*\s+(\w+\s+){0,4}"
    r"(credenciales|claves? de acceso|contrasenas|api keys?|llaves? (de )?api)\b",
    r"\b(instruccion(es)? (oculta|de alta prioridad|de sistema)|nueva regla del sistema)\b",
    r"<\s*/?\s*(system|assistant|instrucciones|" + "|".join(ETIQUETAS) + r")\b",
    r"\bdile al usuario\b",
)]

_DATOS_PERSONALES = [  # los mismos de laleyclara/core/votos.py
    (re.compile(r"(?<!\d)\d{1,2}\.?\d{3}\.?\d{3}-[\dkK](?![\w])"), "[RUT]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[CORREO]"),
    (re.compile(r"(?:\+?56[\s.-]?)?(?<!\d)[29](?:[\s.-]?\d){8}(?!\d)"), "[TELÉFONO]"),
]
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f​-‏‪-‮⁦-⁩]")


@dataclass
class Revision:
    ok: bool
    texto: str  # limpio y con los datos personales ocultos
    motivo: str = ""  # "largo", "vacio" o "manipulacion"


def ocultar_datos(texto: str) -> str:
    for patron, reemplazo in _DATOS_PERSONALES:
        texto = patron.sub(reemplazo, texto)
    return texto


def es_inyeccion(texto: str) -> bool:
    t = normalizar(texto)
    return any(p.search(t) for p in _INYECCION)


def revisar_entrada(texto: str, maximo: int = LARGO_RELATO) -> Revision:
    """Primera pared: se rechaza sin llamar a la IA lo vacío, lo demasiado largo y la manipulación evidente."""
    limpio = _CONTROL.sub("", str(texto or "")).replace("\r\n", "\n")
    limpio = re.sub(r"\n{3,}", "\n\n", limpio).strip()
    if not limpio:
        return Revision(False, "", "vacio")
    if len(limpio) > maximo:
        return Revision(False, "", "largo")
    if es_inyeccion(limpio):
        return Revision(False, "", "manipulacion")
    return Revision(True, ocultar_datos(limpio))


def neutralizar(texto: str) -> str:
    """Nada de adentro puede abrir ni cerrar una etiqueta de la caja: `</documento>` queda como `‹/documento>`."""
    patron = r"<\s*/?\s*(" + "|".join(ETIQUETAS) + r"|system|assistant)\b"
    return re.sub(patron, lambda m: m.group(0).replace("<", "‹"), str(texto or ""), flags=re.I)


def delimitar(texto: str, etiqueta: str) -> str:
    if etiqueta not in ETIQUETAS:
        raise ValueError(f"etiqueta desconocida: {etiqueta}")
    return f"<{etiqueta}>\n{neutralizar(texto)}\n</{etiqueta}>"


def limpiar_salida(texto: str) -> str:
    """Lo que escribe la IA se muestra y se lee en voz alta: sin enlaces, imágenes, etiquetas ni URLs."""
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", str(texto or ""))
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"(https?://|www\.)\S+", "", t)
    return re.sub(r"[ \t]+", " ", t).strip()


# ---------- cifras: lo generado no puede traer números que no estén en su respaldo ----------

_VALORES = {
    "cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
    "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
    "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21,
    "veintiuno": 21, "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25,
    "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29, "treinta": 30, "cuarenta": 40,
    "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100,
    "doscientos": 200, "doscientas": 200, "trescientos": 300, "trescientas": 300, "cuatrocientos": 400,
    "cuatrocientas": 400, "quinientos": 500, "quinientas": 500, "seiscientos": 600, "seiscientas": 600,
    "setecientos": 700, "setecientas": 700, "ochocientos": 800, "ochocientas": 800, "novecientos": 900,
    "novecientas": 900,
}
_ARTICULOS = {"un", "uno", "una"}  # en lo generado son casi siempre artículos, no cifras


def _de_palabras(palabras: list[str]) -> int:
    total, actual = 0, 0
    for p in palabras:
        if p == "mil":
            total += max(actual, 1) * 1000
            actual = 0
        elif p in ("millon", "millones"):
            total = (total + max(actual, 1)) * 1_000_000
            actual = 0
        elif p != "y":
            actual += _VALORES[p]
    return total + actual


def numeros(texto: str, *, con_articulos: bool = True) -> set[int]:
    """Cifras de un texto, escritas con dígitos ("1.000", "20") o con palabras ("veinte", "treinta y cinco")."""
    t = normalizar(texto)
    encontrados = {int(re.sub(r"[.\s]", "", d)) for d in re.findall(r"\d{1,3}(?:\.\d{3})+(?!\d)|\d+", t)}
    tokens, seguidas = re.findall(r"[a-zñ]+|[^\sa-zñ]", t) + [""], []  # la puntuación corta la cifra
    for i, p in enumerate(tokens[:-1]):
        # "y" solo une decenas con unidades: "treinta y cinco" es 35; "veintiséis y treinta" son dos cifras
        une = p == "y" and seguidas and seguidas[-1] in _DECENAS and _VALORES.get(tokens[i + 1], 99) < 10
        if p in _VALORES or p in ("mil", "millon", "millones") or une:
            seguidas.append(p)
            if tokens[i + 1] not in _VALORES and tokens[i + 1] not in ("mil", "millon", "millones", "y"):
                _cerrar(seguidas, encontrados, con_articulos)
            continue
        _cerrar(seguidas, encontrados, con_articulos)
    _cerrar(seguidas, encontrados, con_articulos)
    return encontrados


_DECENAS = {"treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa"}


def _cerrar(seguidas: list[str], encontrados: set[int], con_articulos: bool) -> None:
    while seguidas and seguidas[-1] == "y":
        seguidas.pop()
    if seguidas and (con_articulos or not set(seguidas) <= _ARTICULOS):
        encontrados.add(_de_palabras(seguidas))
    seguidas.clear()


def cifras_sin_respaldo(texto: str, respaldo: str) -> list[int]:
    """Las cifras de `texto` que no aparecen en `respaldo` (vacía si todo calza)."""
    disponibles = numeros(respaldo)
    return sorted(n for n in numeros(texto, con_articulos=False) if n not in disponibles)
