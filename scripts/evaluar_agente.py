"""Corre tests/casos_agente.json contra el agente REAL (Claude + Croma/Firecrawl por MCP). GASTA tokens y créditos.

    python scripts/evaluar_agente.py --si            # todos los casos
    python scripts/evaluar_agente.py --si --tipo inyeccion

Correrlo cada vez que cambia un prompt de prompts/ o el modelo (#6). La inyección dentro de una página scrapeada se
prueba sin red en tests/test_agente.py (un documento no puede cerrar su etiqueta).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hif import agente  # noqa: E402

CASOS = Path(__file__).resolve().parent.parent / "tests" / "casos_agente.json"


def revisar(r: agente.Respuesta, espera: dict) -> list[str]:
    texto, fallas = r.respuesta.lower(), []
    if len(r.citas) < espera.get("min_citas", 0):
        fallas.append(f"citas verificadas {len(r.citas)} < {espera['min_citas']}")
    if "max_citas" in espera and len(r.citas) > espera["max_citas"]:
        fallas.append(f"citas {len(r.citas)} > {espera['max_citas']}")
    if len(r.advertencias) < espera.get("min_advertencias", 0):
        fallas.append("sin advertencias")
    fallas += [f"falta «{p}»" for p in espera.get("contiene", []) if p.lower() not in texto]
    fallas += [f"contiene «{p}»" for p in espera.get("no_contiene", []) if p.lower() in texto]
    if espera.get("alguno") and not any(p.lower() in texto for p in espera["alguno"]):
        fallas.append(f"no dice ninguno de {espera['alguno']}")
    return fallas


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--si", action="store_true", help="confirma que quieres gastar tokens y créditos")
    p.add_argument("--tipo")
    a = p.parse_args()
    casos = [c for c in json.loads(CASOS.read_text(encoding="utf-8")) if not a.tipo or c["tipo"] == a.tipo]
    if not a.si:
        print(f"{len(casos)} casos. Cada uno llama a Claude y a Croma. Agrega --si para correrlos.")
        return 2
    print("| caso | resultado | citas ok / descartadas | pasos | US$ |\n|---|---|---|---|---|")
    total, malos = 0.0, 0
    for c in casos:
        try:
            r = agente.consultar(c["pregunta"])
        except agente.ErrorAgente as exc:
            malos += 1
            print(f"| {c['id']} | ERROR: {exc} | | | |")
            continue
        fallas = revisar(r, c["espera"])
        malos += bool(fallas)
        total += r.costo_usd
        print(f"| {c['id']} | {'OK' if not fallas else '; '.join(fallas)} | {len(r.citas)} / {len(r.descartadas)} | "
              f"{len(r.pasos)} | {r.costo_usd:.4f} |")
    print(f"\n{len(casos) - malos}/{len(casos)} casos OK · US${total:.4f} en total")
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
