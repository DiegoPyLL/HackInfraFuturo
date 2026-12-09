"""Las sugerencias que dejó la gente con `/mejoras` en el chat (hif/zona/mejoras.py), la más nueva primero.

    uv run python scripts/ver_mejoras.py          # las últimas 50
    uv run python scripts/ver_mejoras.py --todas
    uv run python scripts/ver_mejoras.py --pendientes docs/PENDIENTES.md   # las preguntas sin respuesta, en Markdown

Con MEJORAS_ARCHIVO se lee otro archivo, por ejemplo el que se bajó del servidor.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.zona import mejoras  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--todas", action="store_true")
    p.add_argument("--pendientes", metavar="ARCHIVO.md", type=Path,
                   help="escribe las preguntas que pidieron una respuesta y todavía no la tienen")
    a = p.parse_args()
    if a.pendientes:
        return escribir_pendientes(a.pendientes)
    filas = mejoras.listar(100_000 if a.todas else 50)
    print(f"{len(filas)} sugerencias en {mejoras.ruta()}\n")
    for f in filas:
        donde = " · ".join(x for x in (f.get("lugar"), f"«{f['pregunta']}»" if f.get("pregunta") else "") if x)
        etiqueta = " (sin respuesta)" if f.get("motivo") == "sin_respuesta" else ""
        print(f"[{f.get('fecha', '')[:16].replace('T', ' ')}]{etiqueta} {f.get('texto', '')}")
        if donde:
            print(f"    mirando: {donde}")
        if f.get("consulta"):
            print(f"    traza: uv run python scripts/consultas.py ver {f['consulta']} --traza")
    return 0


def escribir_pendientes(archivo: Path) -> int:
    """Las preguntas que alguien pidió que aprendamos a responder, agrupadas por pregunta: cuántas veces, dónde, cuándo
    y el id de cada consulta para ver su traza. Es la lista de trabajo para mejorar las respuestas."""
    grupos: dict[str, list[dict]] = {}
    for f in mejoras.listar(100_000):
        if f.get("motivo") == "sin_respuesta" and f.get("estado", "nueva") == "nueva":
            grupos.setdefault(" ".join((f.get("pregunta") or f.get("texto") or "").lower().split()), []).append(f)
    orden = sorted(grupos.values(), key=lambda g: (-len(g), g[0].get("fecha", "")), reverse=False)
    lineas = ["# Preguntas que todavía no sabemos responder", "",
              "Las pidió la gente con el botón «Pedir que aprendamos a responderlo» del reporte. La generó "
              "`scripts/ver_mejoras.py --pendientes`; no se edita a mano.", "",
              f"{sum(len(g) for g in orden)} pedidos, {len(orden)} preguntas distintas. La más pedida primero.", ""]
    for g in orden:
        f = g[0]
        lineas.append(f"## «{f.get('pregunta') or f.get('texto')}»")
        lineas.append("")
        lineas.append(f"- Pedida {len(g)} {'vez' if len(g) == 1 else 'veces'}, la última el {g[0].get('fecha', '')[:10]}")
        lugares = sorted({x.get("lugar") for x in g if x.get("lugar")})
        if lugares:
            lineas.append(f"- Dónde: {', '.join(lugares)}")
        consultas = [x["consulta"] for x in g if x.get("consulta")]
        if consultas:
            lineas.append(f"- Trazas (`scripts/consultas.py ver <id> --traza`): {', '.join(f'`{c}`' for c in consultas[:10])}")
        lineas.append("")
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_text("\n".join(lineas), encoding="utf-8")
    print(f"{len(orden)} preguntas pendientes en {archivo}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
