"""Clientes de cada servicio. Cada módulo expone `check()` y `fetch()` más sus funciones de dominio."""

from hif.services import buk, claude, croma, elevenlabs, firecrawl, payku, wallbit

# El orden es el de los reportes; las llaves coinciden con hif.config.SPECS.
REGISTRY = {
    "claude": claude,
    "payku": payku,
    "croma": croma,
    "firecrawl": firecrawl,
    "elevenlabs": elevenlabs,
    "wallbit": wallbit,
    "buk": buk,
}
