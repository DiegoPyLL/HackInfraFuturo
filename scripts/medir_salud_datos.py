"""Salud de los datos: mide qué sabemos de cada comuna y lo guarda en data/salud/ (versionado).

    uv run python scripts/medir_salud_datos.py              # mide, guarda la foto y suma una línea al historial
    uv run python scripts/medir_salud_datos.py --sin-ubicaciones   # más rápido: sin revisar coordenadas
    uv run python scripts/medir_salud_datos.py --no-guardar        # solo muestra los totales

- data/salud/estado.json: la foto completa, comuna por dato (estado, cantidad y detalle), más las alertas.
- data/salud/historial.jsonl: una línea por medición con los totales por dato y estado. Solo se agrega si algo
  cambió, así cada línea es un avance (o un retroceso) real.

No sale a la red: lee data/lentes/, data/comunas/ y nada más. Correrlo después de cada precarga.
Estados y reglas: hif/zona/salud_datos.py.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from hif.zona import salud_datos  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sin-ubicaciones", action="store_true", help="no revisa si los puntos caen en su comuna")
    ap.add_argument("--no-guardar", action="store_true", help="no escribe data/salud/")
    args = ap.parse_args()

    m = salud_datos.calcular(con_ubicaciones=not args.sin_ubicaciones)
    r = m["resumen"]
    total = sum(r["celdas"].values()) or 1
    print(f"{r['comunas']} comunas ({r['con_lente']} con precarga) x {len(m['datos'])} datos = {total} celdas")
    for e in salud_datos.ORDEN:
        n = r["celdas"][e]
        print(f"  {salud_datos.ESTADOS[e]['icono']} {salud_datos.ESTADOS[e]['etiqueta']:<22} {n:>6}  "
              f"({100 * n / total:.1f} %)")
    print("Alertas:", ", ".join(f"{k} {v}" for k, v in r["alertas"].items()) or "ninguna")
    if args.no_guardar:
        return 0
    cambio = salud_datos.guardar(m)
    print(f"Guardado en {salud_datos.ESTADO.relative_to(RAIZ)}"
          + (f"; historial +1 línea ({salud_datos.HISTORIAL.relative_to(RAIZ)})" if cambio else "; sin cambios"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
