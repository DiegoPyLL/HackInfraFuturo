"""Le hace un encargo al agente investigador (hif/zona/agente.py) y muestra qué leyó, qué verificó y cuánto costó.

    uv run python scripts/encargo.py "¿Qué proyectos están en calificación y qué historial tienen?" --comuna Mejillones
    uv run python scripts/encargo.py "…" --comuna Buin --pasos 6 --usd 0.20
    uv run python scripts/encargo.py "…" --comuna Buin --json          # la respuesta completa, en JSON
    uv run python scripts/encargo.py --modelo                          # qué modelo lo movería, sin gastar

GASTA tokens del modelo (Claude si hay credenciales; si no, Cerebras o Mistral) y, si el agente lee leyes, créditos
de Croma.
Los topes por defecto son 10 pasos y US$ 0,50 (AGENTE_MAX_PASOS, AGENTE_MAX_USD).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("encargo", nargs="?", default="")
    p.add_argument("--comuna", default="")
    p.add_argument("--pasos", type=int, help="turnos del modelo para leer")
    p.add_argument("--usd", type=float, help="tope de gasto del modelo")
    p.add_argument("--json", action="store_true", help="imprimir la respuesta completa en JSON")
    p.add_argument("--modelo", action="store_true", help="solo decir qué modelo movería el agente")
    a = p.parse_args()
    from hif.zona import agente, cerebros

    if a.modelo or not a.encargo:
        proveedor = cerebros.disponible()
        print(f"Modelo del agente: {cerebros.elegir().modelo} ({proveedor})" if proveedor else
              "No hay modelo: falta ANTHROPIC_API_KEY (o `ant auth login`), CEREBRAS_API_KEY o MISTRAL_API_KEY.")
        if not a.encargo and not a.modelo:
            p.print_usage()
        return

    def avisar(e: dict) -> None:
        if a.json:
            return
        if e["evento"] == "lectura":
            argumentos = json.dumps(e["argumentos"], ensure_ascii=False)
            print(f"  paso {e['paso']} · {e['id']} · {e['herramienta']} {argumentos[:140]}"
                  + ("  ▸ error" if e["error"] else ""), flush=True)
        elif e["evento"] == "verificacion":
            print(f"  paso {e['paso']} · verificador: {e['hallazgos']} hallazgos, {e['fallan']} no pasan", flush=True)
        elif e["evento"] == "tope":
            print(f"  paso {e['paso']} · tope alcanzado (US$ {e['usd']}): responde con lo que tiene", flush=True)

    try:
        r = agente.investigar(a.encargo, a.comuna, max_pasos=a.pasos, max_usd=a.usd, avisar=avisar)
    except cerebros.SinModelo as exc:
        sys.exit(str(exc))
    except cerebros.ModeloNoResponde as exc:
        sys.exit(f"El modelo no respondió: {exc}")
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return
    print(f"\n[{r['estado']}] {r['respuesta']}\n")
    for h in r["hallazgos"]:
        print(f"  • ({h['certeza']}) {h['texto']}  [{', '.join(f['id'] for f in h['fuentes'])}]")
        if h["cita"]:
            print(f"      «{h['cita']}»")
    for d in r["descartados"]:
        print(f"  ✗ eliminado: {d['texto'][:120]} ▸ {'; '.join(d['motivos'])}")
    for titulo, campo in (("No sabemos", "no_sabemos"), ("Qué hacer", "acciones"), ("Avisos", "avisos")):
        if r[campo]:
            print(f"\n{titulo}:")
            for frase in r[campo]:
                print(f"  - {frase}")
    v = r["verificacion"]
    print(f"\n{r['modelo']['modelo']} · {r['pasos']} pasos · {len(r['lecturas'])} lecturas · {v['verificados']} de "
          f"{v['hallazgos']} hallazgos verificados ({v['cifras']} cifras revisadas, {v['correcciones']} corrección) · "
          f"US$ {r['costo_usd']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
