"""El flujo del #9 desde la terminal: contexto (con preguntas si hace falta), investigación, entrega y secretario.

    python scripts/investigar.py "Me despidieron mientras estaba con licencia médica"
    python scripts/investigar.py --voz "..."          # guarda la voz del secretario en out/secretario/
    python scripts/investigar.py --demo --json "..."  # presupuesto chico (HIF_LIMITES=demo) y resultado en JSON

Gasta tokens de Claude y créditos de Firecrawl, Croma y ElevenLabs. La investigación queda en data/boveda/
(se abre tal cual con Obsidian para ver el grafo).
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hif import config  # noqa: E402
from hif.flujo import ErrorFlujo, Flujo, Secretario  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("relato")
    p.add_argument("--voz", action="store_true", help="guarda cada frase del secretario como MP3 en out/secretario/")
    p.add_argument("--sin-secretario", action="store_true")
    p.add_argument("--demo", action="store_true", help="presupuesto chico para que la corrida dure menos")
    p.add_argument("--json", action="store_true", help="imprime el resultado completo en JSON")
    a = p.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    if a.demo:
        os.environ["HIF_LIMITES"] = "demo"

    carpeta = config.ROOT / "out" / "secretario"
    numero = [0]

    def narrar(n):
        print(f"\n  Secretario: {n.texto}")
        if n.audio and a.voz:
            carpeta.mkdir(parents=True, exist_ok=True)
            numero[0] += 1
            (carpeta / f"{numero[0]:02d}.mp3").write_bytes(n.audio)

    flujo = Flujo(escuchas=[lambda e: print(f"  [{e.agente}] {e.texto}")])
    secretario = None if a.sin_secretario else Secretario(cliente=flujo.cliente, al_narrar=narrar, voz=a.voz)
    if secretario:
        flujo.escuchas.append(secretario.escuchar)
    try:
        respuestas = []
        while True:
            aclaracion = flujo.aclarar(a.relato, respuestas)
            if aclaracion.estado != "faltan_datos":
                break
            for preg in aclaracion.preguntas:
                opciones = f" ({' / '.join(preg['opciones'])})" if preg["opciones"] else ""
                respuesta = input(f"\n{preg['pregunta']}{opciones}\n  {preg['por_que']}\n> ").strip()
                respuestas.append({"ronda": aclaracion.ronda, "pregunta": preg["pregunta"], "respuesta": respuesta})
        if not aclaracion.listo:
            print(f"\n{aclaracion.entendido}")
            return 1
        r = flujo.investigar(aclaracion.caso)
    except ErrorFlujo as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        if secretario:
            secretario.cerrar()
    if a.json:
        print(json.dumps(r.a_dict(), ensure_ascii=False, indent=2, default=str))
        return 0
    e = r.entrega
    print(f"\n== Respuesta ==\n{e.respuesta_corta}\n")
    por_id = {h.id: h for h in r.hallazgos}
    for punto in e.puntos:
        print(f"  · {punto['texto']}")
        for i in punto["hallazgos"]:
            print(f"      «{por_id[i].texto}» ({por_id[i].dominio})")
    print("\n== Fuentes utilizadas ==")
    for f in e.fuentes:
        print(f"  · {f['titulo']}{'' if f['oficial'] else ' [no oficial]'}\n    {f['url']}")
    print("\n== Seguimiento ==")
    for paso in e.proximos_pasos:
        print(f"  · {paso['texto']}")
    for pregunta in e.preguntas_abiertas:
        print(f"  ? {pregunta}")
    for adv in e.advertencias:
        print(f"  ! {adv}")
    print(f"\nInvestigación {r.investigacion} · {r.segundos:.0f} s · US${r.costo_usd:.3f} · "
          f"{r.cuenta['busquedas']} búsquedas, {r.cuenta['lecturas']} lecturas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
