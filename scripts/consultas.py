"""La bitácora de consultas desde la terminal (hif/consultas.py, docs/CONSULTAS.md).

    uv run python scripts/consultas.py estado
    uv run python scripts/consultas.py resumen --dias 7
    uv run python scripts/consultas.py buscar "sol" --comuna "Las Condes" --estado respondida
    uv run python scripts/consultas.py ver 20261208-031522.123-a1b2c3 --traza
    uv run python scripts/consultas.py exportar --formato csv > consultas.csv
    uv run python scripts/consultas.py respaldar
    uv run python scripts/consultas.py purgar

Lee `data/consultas.sqlite` (o `CONSULTAS_DB`). Corre en el computador del servidor: no pasa por la API.
"""

from __future__ import annotations

import argparse
import json
import sys

from hif import consultas


def _imprimir(dato: object) -> None:
    print(json.dumps(dato, ensure_ascii=False, indent=2, default=str))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="orden", required=True)
    sub.add_parser("estado", help="cuánto hay guardado")
    r = sub.add_parser("resumen", help="frecuentes, sin respuesta, fuentes que fallan, valoraciones")
    r.add_argument("--dias", type=int, default=30)
    b = sub.add_parser("buscar", help="buscar consultas por palabras y filtros")
    b.add_argument("q", nargs="?", default="")
    for filtro in ("estado", "canal", "origen", "tipo", "comuna", "sesion", "visitante", "huella", "desde", "hasta"):
        b.add_argument(f"--{filtro}", default="")
    b.add_argument("--limite", type=int, default=30)
    v = sub.add_parser("ver", help="una consulta con su trazabilidad")
    v.add_argument("id")
    v.add_argument("--traza", action="store_true")
    e = sub.add_parser("exportar", help="todas, en JSON Lines o CSV, a la salida estándar")
    e.add_argument("--formato", choices=("jsonl", "csv"), default="jsonl")
    e.add_argument("q", nargs="?", default="")
    sub.add_parser("respaldar", help="copia de hoy en data/respaldos/")
    pu = sub.add_parser("purgar", help="borra lo que pasó el plazo de retención")
    pu.add_argument("--dias-consultas", type=int)
    pu.add_argument("--dias-solicitudes", type=int)
    a = p.parse_args()

    if a.orden == "estado":
        _imprimir(consultas.estado())
    elif a.orden == "resumen":
        _imprimir(consultas.resumen(a.dias))
    elif a.orden == "buscar":
        filtros = {k: getattr(a, k) for k in ("estado", "canal", "origen", "tipo", "comuna", "sesion", "visitante",
                                              "huella", "desde", "hasta") if getattr(a, k)}
        for f in consultas.buscar(a.q, limite=a.limite, **filtros)["consultas"]:
            print(f"{f['id']}  {f['estado']:<16} {f['comuna'] or '—':<18} {f['pregunta'][:90]}")
    elif a.orden == "ver":
        d = consultas.detalle(a.id, traza=a.traza)
        if d is None:
            sys.exit(f"No hay una consulta con el id {a.id}")
        _imprimir(d)
    elif a.orden == "exportar":
        for linea in consultas.exportar(a.formato, a.q):
            sys.stdout.write(linea)
    elif a.orden == "respaldar":
        print(consultas.respaldar() or "Todavía no hay bitácora.")
    elif a.orden == "purgar":
        _imprimir(consultas.purgar(dias_consultas=a.dias_consultas, dias_solicitudes=a.dias_solicitudes))


if __name__ == "__main__":
    main()
