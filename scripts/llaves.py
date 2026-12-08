"""Llaves de la API (/v1 y /mcp): crear, listar, ver el uso y revocar. Ver hif/llaves.py.

    python scripts/llaves.py crear --nombre "Agente de Diego"            # 5.000 peticiones y 20 con IA al día
    python scripts/llaves.py crear --nombre "Prueba" --tope-dia 200 --tope-ia 0
    python scripts/llaves.py listar
    python scripts/llaves.py revocar ab12cd34
    python scripts/llaves.py fijas          # el JSON para la variable API_LLAVES_FIJAS de un servidor sin disco

La llave entera se muestra una sola vez, al crearla: aquí solo queda su huella (SHA-256).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hif import llaves  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description="Llaves de la API de Lo que viene")
    sub = p.add_subparsers(dest="orden", required=True)
    c = sub.add_parser("crear", help="crea una llave y la muestra (una sola vez)")
    c.add_argument("--nombre", required=True, help="de quién es o para qué: «Agente de Diego»")
    c.add_argument("--tope-dia", type=int, default=llaves.TOPE_DIA, help="peticiones al día")
    c.add_argument("--tope-ia", type=int, default=llaves.TOPE_IA, help="llamadas con IA al día (0: sin IA)")
    sub.add_parser("listar", help="las llaves y su uso de hoy")
    r = sub.add_parser("revocar", help="deja una llave sin efecto")
    r.add_argument("id", help="el id de 8 caracteres (lo muestra «listar»)")
    sub.add_parser("fijas", help="imprime el JSON para API_LLAVES_FIJAS")
    args = p.parse_args()

    if args.orden == "crear":
        fila = llaves.crear(args.nombre, args.tope_dia, args.tope_ia)
        print(f"Llave de «{fila['nombre']}» (id {fila['id']}): {fila['tope_dia']} peticiones y {fila['tope_ia']} "
              f"con IA al día.\n\n    {fila['llave']}\n\nGuárdala ahora: no se puede volver a ver.\n"
              f"Se manda como «Authorization: Bearer <llave>», «X-API-Key: <llave>» o …/mcp/lugares?llave=<llave>.")
    elif args.orden == "listar":
        filas = llaves.listar()
        if not filas:
            print("No hay llaves. Crea una con: python scripts/llaves.py crear --nombre \"…\"")
            return
        print(f"Modo: {llaves.modo()} (API_LLAVES). Uso de hoy ({llaves.hoy()}):\n")
        for f in filas:
            estado = "activa" if f["activa"] else "REVOCADA"
            print(f"  {f['id']}  {estado:8}  {f['hoy']['pedidos']:>5}/{f['tope_dia']:<6} peticiones  "
                  f"{f['hoy']['ia']:>3}/{f['tope_ia']:<4} con IA  {f['nombre']}{'  (fija)' if f.get('fija') else ''}")
    elif args.orden == "revocar":
        print("Revocada." if llaves.revocar(args.id) else f"No hay una llave con id {args.id}.")
    elif args.orden == "fijas":
        print(llaves.fijas_json())


if __name__ == "__main__":
    main()
