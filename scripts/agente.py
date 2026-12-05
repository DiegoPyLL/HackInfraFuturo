"""Pregúntale al agente de normativa desde la terminal.

    python scripts/agente.py "¿Cuánto plazo tiene un organismo para responder una solicitud de transparencia?"
    python scripts/agente.py --modo voz --json "¿Qué dice la ley de celulares en colegios?"
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hif import agente  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("pregunta")
    p.add_argument("--modo", default="busqueda", choices=["busqueda", "comparacion", "voz"])
    p.add_argument("--effort", default=agente.EFFORT, choices=["low", "medium", "high", "xhigh", "max"])
    p.add_argument("--json", action="store_true", help="imprime el resultado completo en JSON")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        r = agente.consultar(a.pregunta, modos=(a.modo,), effort=a.effort)
    except agente.ErrorAgente as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(r.a_dict(), ensure_ascii=False, indent=2, default=str))
        return 0
    print(f"\n{r.respuesta}\n")
    for c in r.citas:
        marca = "" if c["oficial"] else " [fuente no oficial]"
        print(f"  · {c['norma']}, {c['articulo']}{marca}: «{c['texto_citado']}»\n    {c['url']}")
    for adv in r.advertencias:
        print(f"  ! {adv}")
    print(f"\n{len(r.pasos)} pasos · US${r.costo_usd:.4f} · prompt {r.prompt}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
