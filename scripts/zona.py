"""Prueba el agente investigador de zonas en la terminal, etapa por etapa.

    python scripts/zona.py "Buin" "¿Qué van a construir cerca de mi casa?" --perfil vivo_aqui
    python scripts/zona.py "Buin" "¿Hay riesgo de incendios o relaves cerca?" --json salida.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hif.zona import investigar  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("lugar")
    p.add_argument("pregunta")
    p.add_argument("--perfil", default="", choices=["", "busco_vivir", "vivo_aqui", "construyo", "municipio"])
    p.add_argument("--json", help="guarda todos los eventos en este archivo")
    a = p.parse_args()
    eventos = []
    for e in investigar.investigar(a.pregunta, a.lugar, a.perfil):
        eventos.append(e)
        t = e["evento"]
        if t == "etapa":
            print(f"\n=== {e['etapa']}. {e['titulo']}")
        elif t == "clasificacion":
            print(f"tipo: {e['tipo_nombre']} · perfil: {e['perfil_nombre']} · lugar: {e['lugar']} · "
                  f"{'IA' if e['con_ia'] else 'reglas'}\n{e['motivo']}")
        elif t == "lugar":
            print(f"{e['nombre']} · comuna {e['comuna']} · {e['alcance']} · ({e['lat']:.5f}, {e['lon']:.5f})")
        elif t == "fuente" and e["estado"] != "en_curso":
            print(f"  [{e['estado']:>8}] {e['nombre']} · {e.get('ms', 0)} ms · {e.get('detalle', '')[:120]}")
        elif t == "ficha":
            for d in e["datos"]:
                print(f"  {d['capa']:<12} {d['certeza']:<10} {d['valor'][:200]}")
            for h in e["hechos"]:
                print(f"  prensa ({h['tema'] or '-'}) {h['texto'][:160]} <{h['referencias'][0]['url'] if h['referencias'] else ''}>")
            print("  radar: " + " | ".join(f"{t['nombre']}: {'ACTIVO' if t['activo'] else '·'} {t['nota']}"
                                           for t in e["radar"]))
        elif t == "respuesta":
            if not e.get("disponible"):
                print(e.get("motivo"))
                continue
            print(e["respuesta"])
            for pto in e["puntos"]:
                print(f"  • {pto['texto']}")
                for c in pto["citas"]:
                    print(f"      ✔ {c['titulo']} · {c['articulo']}: «{c['texto_citado']}»")
            for x in e["no_sabemos"]:
                print(f"  ? {x}")
            sp = e["siguiente_paso"]
            print(f"  ▶ {sp.get('accion')} → {sp.get('destinatario')}\n    {sp.get('borrador', '')[:400]}")
            print(f"  citas descartadas: {e['citas_descartadas']} · reintento: {e['reintento']}")
        elif t in ("error", "fuera_de_alcance"):
            print(e["mensaje"])
        elif t == "fin":
            print(f"\n{e['segundos']} s · {e['uso']}")
    if a.json:
        Path(a.json).write_text(json.dumps(eventos, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
