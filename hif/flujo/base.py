"""Piezas comunes del flujo (#9): eventos, modelos por agente, límites, costo y la llamada a Claude.

Cada agente usa su propio modelo y esfuerzo (#7), configurables por variable de entorno sin tocar código:
HIF_MODELO_CONTEXTO, HIF_MODELO_INVESTIGADOR, HIF_MODELO_REVISOR, HIF_MODELO_ENTREGA y HIF_MODELO_SECRETARIO.
Por defecto razona Claude Opus 5.5 y narra Claude Haiku 5.5 (rápido y barato: es el paso mecánico del #7).
"""

from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

from hif import prompts

log = logging.getLogger("hif.flujo")

FALLBACK_BETA = "server-side-fallback-2026-07-01"
CONTEXTO_BETA = "context-management-2025-06-27"
MODELOS = {"contexto": "claude-opus-5-5", "investigador": "claude-opus-5-5", "revisor": "claude-opus-5-5",
           "entrega": "claude-opus-5-5", "secretario": "claude-haiku-5-5"}
ESFUERZO = {"contexto": "low", "investigador": "medium", "revisor": "low", "entrega": "medium", "secretario": "low"}
# USD por millón de tokens (entrada, salida, escritura y lectura de caché). Estimación para medir, no factura.
PRECIOS = {
    "claude-opus-5-5": (4.00, 20.00, 5.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
}
CON_FALLBACK = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-fable-5-1", "claude-opus-5")


class ErrorFlujo(RuntimeError):
    """Algo impidió terminar. El mensaje se puede mostrar a la persona tal cual."""


def modelo(agente: str) -> str:
    return os.environ.get(f"HIF_MODELO_{agente.upper()}", "").strip() or MODELOS[agente]


def esfuerzo(agente: str) -> str:
    return os.environ.get(f"HIF_ESFUERZO_{agente.upper()}", "").strip() or ESFUERZO[agente]


@dataclass
class Limites:
    """Presupuesto de una investigación: cuida créditos de Firecrawl y Croma, tokens y el tiempo de la demo."""
    busquedas: int = 5
    lecturas: int = 6
    revisiones: int = 2
    pasos: int = 16
    rondas_contexto: int = 2
    max_caracteres_lectura: int = 18_000

    @classmethod
    def desde_entorno(cls) -> "Limites":
        """HIF_LIMITES=demo achica todo para que una corrida en vivo dure menos."""
        if os.environ.get("HIF_LIMITES", "").strip() == "demo":
            return cls(busquedas=3, lecturas=4, revisiones=1, pasos=10)
        return cls()


@dataclass
class Evento:
    """Lo que va pasando. `texto` es para la bitácora en pantalla; `voz`, si viene, el secretario lo dice tal cual;
    si es `hito` sin `voz`, el secretario lo comenta con sus palabras."""
    agente: str  # contexto | investigador | revisor | entrega | flujo
    tipo: str
    texto: str
    datos: dict[str, Any] = field(default_factory=dict)
    voz: str = ""
    hito: bool = False
    momento: float = field(default_factory=time.time)

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)


Escucha = Callable[[Evento], None]


@dataclass
class Uso:
    agente: str
    modelo: str
    entrada: int
    salida: int
    cache_escritura: int
    cache_lectura: int

    @property
    def costo_usd(self) -> float:
        precio = PRECIOS.get(self.modelo, PRECIOS["claude-opus-5-5"])
        return (self.entrada * precio[0] + self.salida * precio[1] + self.cache_escritura * precio[2]
                + self.cache_lectura * precio[3]) / 1e6


def costo(usos: list[Uso]) -> float:
    return round(sum(u.costo_usd for u in usos), 4)


def cliente_por_defecto():
    from hif.services import claude
    return claude.client()


def pedir(cliente: Any, agente: str, mensajes: list[dict], *, esquema: dict | None = None,
          herramientas: list[dict] | None = None, max_tokens: int = 16_000, limpiar_contexto: dict | None = None,
          sistema: str = "") -> tuple[Any, Uso]:
    """Una llamada a Claude con las reglas del flujo: thinking adaptativo, esfuerzo por agente, fallback del lado del
    servidor si el modelo rechaza, caché del system prompt y, si se pide, salida estructurada o limpieza de contexto.

    Lanza ErrorFlujo si el modelo rechaza o se corta: nunca se sigue con una respuesta a medias.
    """
    nombre_modelo = modelo(agente)
    params: dict[str, Any] = {
        "model": nombre_modelo, "max_tokens": max_tokens, "messages": mensajes,
        "system": prompts.agente(sistema or agente), "thinking": {"type": "adaptive"},
        "output_config": {"effort": esfuerzo(agente)}, "cache_control": {"type": "ephemeral"},
    }
    betas = []
    if esquema:
        params["output_config"]["format"] = {"type": "json_schema", "schema": esquema}
    if herramientas:
        params["tools"] = herramientas
    if limpiar_contexto:
        betas.append(CONTEXTO_BETA)
        params["context_management"] = limpiar_contexto
    if nombre_modelo in CON_FALLBACK:
        betas.append(FALLBACK_BETA)
        params["fallbacks"] = "default"
    if betas:
        params["betas"] = betas
    r = cliente.beta.messages.create(**params)
    u = r.usage
    uso = Uso(agente, nombre_modelo, u.input_tokens or 0, u.output_tokens or 0,
              getattr(u, "cache_creation_input_tokens", 0) or 0, getattr(u, "cache_read_input_tokens", 0) or 0)
    log.info("%s · %s · entrada %s · salida %s · caché %s/%s · US$%.4f", agente, nombre_modelo, uso.entrada,
             uso.salida, uso.cache_escritura, uso.cache_lectura, uso.costo_usd)
    if r.stop_reason == "refusal":
        raise ErrorFlujo("El modelo no quiso continuar con esta consulta.")
    if r.stop_reason == "max_tokens":
        raise ErrorFlujo("La respuesta del modelo se cortó. Intenta con un caso más acotado.")
    return r, uso


def texto_de(respuesta: Any) -> str:
    return "".join(b.text for b in respuesta.content if getattr(b, "type", "") == "text")


def json_de(respuesta: Any) -> dict[str, Any]:
    """Con salida estructurada el primer bloque de texto es JSON válido; igual se valida."""
    try:
        datos = json.loads(texto_de(respuesta))
    except ValueError as exc:
        raise ErrorFlujo("El modelo devolvió un formato inesperado.") from exc
    if not isinstance(datos, dict):
        raise ErrorFlujo("El modelo devolvió un formato inesperado.")
    return datos


def objeto(propiedades: dict[str, Any]) -> dict[str, Any]:
    """Esquema JSON estricto: todo obligatorio y nada extra (lo que piden las salidas estructuradas)."""
    return {"type": "object", "properties": propiedades, "required": list(propiedades), "additionalProperties": False}


TEXTO = {"type": "string"}
LISTA_TEXTO = {"type": "array", "items": TEXTO}
