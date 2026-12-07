"""Clientes de cada servicio. Cada módulo expone `check()` y `fetch()` más sus funciones de dominio."""

from hif.services import (buk, cerebras, cesium, claude, croma, elevenlabs, firecrawl, google_maps, mistral, payku,
                          wallbit)

# El orden es el de los reportes; las llaves coinciden con hif.config.SPECS.
REGISTRY = {
    "claude": claude,
    "mistral": mistral,
    "cerebras": cerebras,
    "payku": payku,
    "croma": croma,
    "firecrawl": firecrawl,
    "elevenlabs": elevenlabs,
    "google_maps": google_maps,
    "cesium": cesium,
    "wallbit": wallbit,
    "buk": buk,
}
