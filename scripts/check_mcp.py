"""Levanta el servidor MCP de cada sponsor y lista sus herramientas. No llama ninguna herramienta: no gasta créditos.

    python scripts/check_mcp.py              # croma, firecrawl y elevenlabs
    python scripts/check_mcp.py firecrawl    # solo uno

La primera vez tarda: npx y uvx descargan los servidores (después quedan en caché local).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hif import mcp  # noqa: E402

CLAVE = {"croma": ("leychile", "norm"), "firecrawl": ("firecrawl_scrape",), "elevenlabs": ("text_to_speech", "speech_to_text")}


def main(nombres: list[str]) -> int:
    fallas = 0
    for nombre in nombres or list(CLAVE):
        if not mcp.disponible(nombre):
            print(f"[--] {nombre:<10} sin llave o sin comando local (npx/uvx)")
            continue
        try:
            herramientas = mcp.herramientas(nombre)
        except Exception as exc:  # noqa: BLE001
            fallas += 1
            print(f"[ERROR] {nombre:<10} {exc}")
            continue
        clave = [h for h in herramientas if any(p in h for p in CLAVE[nombre])]
        print(f"[OK] {nombre:<10} {len(herramientas)} herramientas · {', '.join(clave[:6]) or 'ninguna clave encontrada'}")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
