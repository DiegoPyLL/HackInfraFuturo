"""Las dos llamadas a Mistral del agente de zonas: JSON (clasificar, explicar) y búsqueda web (Conversations API).

Modelos por defecto (se cambian con ZONA_MODELO y ZONA_MODELO_RAPIDO en el entorno):
- rápido, para clasificar la consulta: `mistral-small-latest`;
- principal, para buscar en la web y explicar en simple: `mistral-medium-latest`.
"""

from __future__ import annotations

import json
import os
import random
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

from hif import config
from hif.http import ServiceError, json_or_raise
from hif.services import mistral
from hif.zona import publico

MODELO = os.environ.get("ZONA_MODELO", "mistral-medium-latest")
MODELO_RAPIDO = os.environ.get("ZONA_MODELO_RAPIDO", "mistral-small-latest")
# Con varias investigaciones a la vez se comparte el cupo de Mistral (por organización y por modelo). Ante un 429
# (límite de velocidad) o un 5xx pasajero se reintenta con espera exponencial, como recomienda la documentación
# (docs/mistral/como-funciona.md). Si la cuenta está en modo gratis (límite 0), reintentar no sirve y se ve el error.
REINTENTOS = 2
T = TypeVar("T")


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


def disponible() -> bool:
    """En el sitio público (hif/zona/publico.py) no se llama a Mistral, aunque esté la llave."""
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


def json_chat(system: str, user: str, *, modelo: str = MODELO, max_tokens: int = 3000,
              uso: Uso | None = None, nombre: str = "json") -> dict[str, Any]:
    datos = _con_reintentos(lambda: mistral.chat(
        [{"role": "system", "content": system}, {"role": "user", "content": user}], model=modelo,
        response_format={"type": "json_object"}, max_tokens=max_tokens, temperature=0.1))
    if uso is not None:
        uso.sumar(datos.get("usage"), nombre)
    eleccion = datos["choices"][0]
    if eleccion.get("finish_reason") == "length":
        raise ServiceError("mistral", "la respuesta se cortó por largo")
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
