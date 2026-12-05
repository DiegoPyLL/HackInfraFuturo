"""Arma el system prompt del agente desde prompts/ (#6). Cambiar el comportamiento = editar Markdown, no código.

`base.md` y `fuera_de_contexto.md` van siempre; los archivos de `prompts/modos/` se agregan solo cuando aplican.
El orden es fijo y nada varía por consulta (ni fecha ni ids), así el bloque queda en la caché de prompts.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

CARPETA = Path(__file__).resolve().parent.parent / "prompts"
SIEMPRE = ("base.md", "fuera_de_contexto.md")


def modos() -> list[str]:
    return sorted(p.stem for p in (CARPETA / "modos").glob("*.md"))


def texto(*modos_activos: str) -> str:
    desconocidos = set(modos_activos) - set(modos())
    if desconocidos:
        raise ValueError(f"modos desconocidos: {sorted(desconocidos)}; existen {modos()}")
    partes = [(CARPETA / nombre).read_text(encoding="utf-8").strip() for nombre in SIEMPRE]
    partes += [(CARPETA / "modos" / f"{m}.md").read_text(encoding="utf-8").strip() for m in sorted(set(modos_activos))]
    return "\n\n".join(partes)


def system(*modos_activos: str) -> list[dict]:
    """Bloque `system` con breakpoint de caché: se repite en cada llamada del loop y solo se cobra completo la primera vez."""
    return [{"type": "text", "text": texto(*modos_activos), "cache_control": {"type": "ephemeral"}}]


def version(*modos_activos: str) -> str:
    """Huella del prompt para registrar con qué instrucciones salió cada respuesta."""
    return "p-" + hashlib.sha256(texto(*modos_activos).encode()).hexdigest()[:8]


# ---------- agentes del flujo (#9): prompts/flujo/caja.md va siempre primero ----------

FLUJO = CARPETA / "flujo"


def texto_agente(nombre: str) -> str:
    ruta = FLUJO / f"{nombre}.md"
    if nombre == "caja" or not ruta.is_file():
        raise ValueError(f"agente desconocido: {nombre}")
    return (FLUJO / "caja.md").read_text(encoding="utf-8").strip() + "\n\n" + ruta.read_text(encoding="utf-8").strip()


def agente(nombre: str) -> list[dict]:
    """System prompt de un agente del flujo, con breakpoint de caché (no varía entre llamadas)."""
    return [{"type": "text", "text": texto_agente(nombre), "cache_control": {"type": "ephemeral"}}]


def version_agente(nombre: str) -> str:
    return "p-" + hashlib.sha256(texto_agente(nombre).encode()).hexdigest()[:8]
