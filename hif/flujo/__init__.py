"""Flujo de agentes del issue #9: secretario, contexto, investigador y entrega.

    secretario (voz, ElevenLabs por MCP) ── comenta cada paso
        │
    contexto ──> caso definido ──> investigador ──> hallazgos verificados ──> entrega
    (la caja)    (bóveda .md)      (Firecrawl y Croma por MCP)               (respuesta, fuentes, seguimiento)

Detalle y decisiones en docs/FLUJO.md.
"""

from hif.flujo.base import ErrorFlujo, Evento, Limites
from hif.flujo.contexto import Aclaracion, Caso
from hif.flujo.entrega import Entrega
from hif.flujo.investigador import Hallazgo
from hif.flujo.orquestador import Flujo, Resultado
from hif.flujo.secretario import Narracion, Secretario

__all__ = ["Aclaracion", "Caso", "Entrega", "ErrorFlujo", "Evento", "Flujo", "Hallazgo", "Limites", "Narracion",
           "Resultado", "Secretario"]
