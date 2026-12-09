"""Las dos llamadas a la IA del agente de zonas: JSON (clasificar, explicar) y búsqueda web (Conversations API).

Modelos por defecto (se cambian con ZONA_MODELO y ZONA_MODELO_RAPIDO en el entorno):
- rápido, para clasificar la consulta: `mistral-small-latest`;
- principal, para buscar en la web y explicar en simple: `mistral-medium-latest`.

**Respaldo para redactar: Gemini.** Si Mistral no responde a `json_chat` (sin llave, sin plan, llave vencida o sin
cupo), se redacta con Gemini (`GOOGLE_API_KEY`, modelo `ZONA_MODELO_RESPALDO`, por defecto `gemini-2.5-flash`), por
su endpoint con el formato de OpenAI. Las reglas no cambian: el prompt es el mismo y el código revisa igual cada cifra
y cada cita. Si el problema de Mistral es de la cuenta (401, 402, 403), las llamadas siguientes van directo a Gemini.
La búsqueda web sigue siendo solo de Mistral.
"""

from __future__ import annotations

import json
import os
import random
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

import logging

from hif import config
from hif.http import ServiceError, json_or_raise
from hif.services import mistral
from hif.zona import publico

MODELO = os.environ.get("ZONA_MODELO", "mistral-medium-latest")
MODELO_RAPIDO = os.environ.get("ZONA_MODELO_RAPIDO", "mistral-small-latest")
MODELO_RESPALDO = os.environ.get("ZONA_MODELO_RESPALDO", "gemini-2.5-flash")
# Si ese modelo está saturado (503) o deja de existir (404), uno más nuevo: el 9-dic-2026 gemini-2.5-flash respondió
# 503 a una de cada pocas preguntas y la respuesta salía sin explicación.
MODELO_RESPALDO_2 = os.environ.get("ZONA_MODELO_RESPALDO_2", "gemini-3.5-flash")
GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai"
# Mistral respondió con un error de la cuenta (sin plan, llave vencida): no se le vuelve a preguntar hasta reiniciar.
_mistral_caido = ""
# Con varias investigaciones a la vez se comparte el cupo de Mistral (por organización y por modelo). Ante un 429
# (límite de velocidad) o un 5xx pasajero se reintenta con espera exponencial, como recomienda la documentación
# (docs/mistral/como-funciona.md). Si la cuenta está en modo gratis (límite 0), reintentar no sirve y se ve el error.
REINTENTOS = 2
T = TypeVar("T")
log = logging.getLogger("hif.zona.llm")


def _esperar(segundos: float) -> None:
    time.sleep(segundos)


def _con_reintentos(llamada: Callable[[], T]) -> T:
    for intento in range(REINTENTOS + 1):
        try:
            return llamada()
        except ServiceError as exc:
            pasajero = exc.status == 429 or (exc.status or 0) >= 500
            if not pasajero or intento == REINTENTOS:
                raise
            _esperar(2 ** (intento + 1) + random.random())
    raise AssertionError("inalcanzable")


def con_mistral() -> bool:
    return not config.missing("mistral") and not _mistral_caido


def con_respaldo() -> bool:
    return bool(config.value("GOOGLE_API_KEY"))


# Llamadas hechas hoy en el sitio público, para el tope diario (publico.tope_ia_dia).
_gasto = {"dia": "", "llamadas": 0}
_candado_gasto = threading.Lock()


def _hoy() -> dict[str, Any]:
    from datetime import date
    dia = date.today().isoformat()
    if _gasto["dia"] != dia:
        _gasto.update(dia=dia, llamadas=0)
    return _gasto


def _queda_cupo() -> bool:
    with _candado_gasto:
        return _hoy()["llamadas"] < publico.tope_ia_dia()


def cobrar() -> bool:
    """Anota una llamada en el sitio público. False si ya se hicieron las del día. Fuera del sitio público, siempre."""
    if not publico.activo():
        return True
    with _candado_gasto:
        g = _hoy()
        if g["llamadas"] >= publico.tope_ia_dia():
            return False
        g["llamadas"] += 1
        return True


def disponible() -> bool:
    """Hay con qué redactar: Mistral o Gemini. En el sitio público (hif/zona/publico.py), solo con ZONA_PUBLICO_IA=1 y
    mientras quede cupo del día; si no, no se llama a ninguna IA, aunque estén las llaves."""
    if not (not config.missing("mistral") or con_respaldo()):
        return False
    return not publico.activo() or (publico.ia() and _queda_cupo())


def busqueda_web_disponible() -> bool:
    """La búsqueda web es solo de Mistral."""
    return not config.missing("mistral") and not publico.activo()


@dataclass
class Uso:
    """Tokens y búsquedas de una investigación, para mostrar el costo."""
    entrada: int = 0
    salida: int = 0
    busquedas: int = 0
    llamadas: list[str] = field(default_factory=list)

    def sumar(self, usage: dict[str, Any] | None, nombre: str) -> None:
        u = usage or {}
        self.entrada += int(u.get("prompt_tokens") or 0) + int(u.get("connector_tokens") or 0)
        self.salida += int(u.get("completion_tokens") or 0)
        self.busquedas += int((u.get("connectors") or {}).get("web_search") or 0)
        self.llamadas.append(nombre)


def _json(texto: str) -> dict[str, Any]:
    try:
        return json.loads(texto)
    except ValueError:
        m = re.search(r"\{.*\}", texto, flags=re.S)
        if not m:
            raise ServiceError("mistral", f"la respuesta no es JSON: {texto[:200]}")
        return json.loads(m.group(0))


def _gemini(mensajes: list[dict[str, str]], max_tokens: int, modelo: str = "") -> dict[str, Any]:
    """Una respuesta JSON de Gemini, por su endpoint con el formato de OpenAI."""
    from hif.http import client

    with client(GEMINI, {"Authorization": f"Bearer {config.value('GOOGLE_API_KEY')}"}) as h:
        h.timeout = 120.0
        return json_or_raise("gemini", h.post("/chat/completions", json={
            "model": modelo or MODELO_RESPALDO, "messages": mensajes, "response_format": {"type": "json_object"},
            "max_tokens": max_tokens, "temperature": 0.1, "reasoning_effort": "none"}))


def json_chat(system: str, user: str, *, modelo: str = MODELO, max_tokens: int = 3000,
              uso: Uso | None = None, nombre: str = "json") -> dict[str, Any]:
    """JSON de la IA: Mistral y, si no responde, Gemini (ver el encabezado)."""
    global _mistral_caido
    if publico.activo() and not (publico.ia() and cobrar()):
        raise ServiceError("ia", "el sitio público ya usó las llamadas a la IA de hoy")
    mensajes = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    servicio = "mistral"
    try:
        if not con_mistral():
            raise ServiceError("mistral", _mistral_caido or "sin llave")
        datos = _con_reintentos(lambda: mistral.chat(mensajes, model=modelo, response_format={"type": "json_object"},
                                                     max_tokens=max_tokens, temperature=0.1))
    except ServiceError as exc:
        if not con_respaldo():
            raise
        if exc.status in (401, 402, 403) and not _mistral_caido:
            log.warning("Mistral no responde por la cuenta (%s): se redacta con Gemini.", exc)
            _mistral_caido = str(exc)[:200]
        servicio = "gemini"
        try:
            datos = _con_reintentos(lambda: _gemini(mensajes, max_tokens))
        except ServiceError as exc_gemini:
            if exc_gemini.status not in (404, 429, 500, 502, 503, 504) or not MODELO_RESPALDO_2:
                raise
            log.warning("%s no respondió (%s): se redacta con %s.", MODELO_RESPALDO, exc_gemini.status, MODELO_RESPALDO_2)
            datos = _gemini(mensajes, max_tokens, MODELO_RESPALDO_2)
    if uso is not None:
        uso.sumar(datos.get("usage"), nombre if servicio == "mistral" else f"{nombre} (gemini)")
    eleccion = datos["choices"][0]
    if eleccion.get("finish_reason") == "length":
        raise ServiceError(servicio, "la respuesta se cortó por largo")
    return _json(mistral.text_of(eleccion["message"].get("content")))


def buscar_web(instrucciones: str, consulta: str, *, modelo: str = MODELO, uso: Uso | None = None,
               nombre: str = "web") -> list[dict[str, Any]]:
    """Conversación de un turno con la herramienta `web_search` de Mistral, sin guardarla (`store: false`).

    Devuelve los bloques de la respuesta: `text` y `tool_reference` (título, url y origen de cada resultado).
    """
    body = {"model": modelo, "store": False, "instructions": instrucciones, "inputs": consulta,
            "tools": [{"type": "web_search"}], "completion_args": {"temperature": 0.2}}
    def llamar() -> dict[str, Any]:
        with mistral._http() as h:
            h.timeout = 120.0
            return json_or_raise("mistral", h.post("/conversations", json=body))
    datos = _con_reintentos(llamar)
    if uso is not None:
        uso.sumar(datos.get("usage"), nombre)
    bloques: list[dict[str, Any]] = []
    for salida in datos.get("outputs") or []:
        if salida.get("type") != "message.output":
            continue
        contenido = salida.get("content")
        bloques += contenido if isinstance(contenido, list) else [{"type": "text", "text": contenido or ""}]
    return bloques
