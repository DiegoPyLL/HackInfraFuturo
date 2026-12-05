"""Valida cada llave y muestra su estado y los créditos restantes.

No gasta créditos, salvo 1 de Croma (su búsqueda más barata) y una respuesta de 1 token
de Mistral (~USD 0,000003), porque su lista de modelos no detecta el modo gratis.
Sale con código 1 si algún servicio obligatorio no está OK.

Uso:
    python scripts/check.py
    python scripts/check.py croma payku
"""

from __future__ import annotations

import argparse
import sys

import httpx

from hif import config
from hif.http import ServiceError
from hif.services import REGISTRY
from hif.services.base import CheckResult

LABELS = {"ok": "OK", "missing": "FALTA LLAVE", "skipped": "OMITIDO", "error": "ERROR"}


def run_check(name: str) -> CheckResult:
    spec = config.SPECS[name]
    if absent := config.missing(name):
        return CheckResult("missing" if spec.required else "skipped", detail=", ".join(absent))
    try:
        result = REGISTRY[name].check()
    except (ServiceError, config.MissingKey) as exc:
        return CheckResult("error", detail=str(exc))
    except httpx.HTTPError as exc:
        return CheckResult("error", detail=f"red: {type(exc).__name__}: {exc}")
    if result.status == "missing" and not spec.required:
        return CheckResult("skipped", result.quota, result.detail)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("services", nargs="*", metavar="servicio", help=f"opciones: {', '.join(REGISTRY)}")
    args = parser.parse_args()
    if unknown := [s for s in args.services if s not in REGISTRY]:
        parser.error(f"servicios desconocidos: {unknown}. Opciones: {list(REGISTRY)}")

    rows = []
    failed_required = False
    for name in args.services or REGISTRY:
        result = run_check(name)
        spec = config.SPECS[name]
        if spec.required and result.status != "ok":
            failed_required = True
        rows.append((spec.label + ("" if spec.required else " *"), LABELS[result.status], result.quota, result.detail))

    headers = ("servicio", "estado", "cuota", "detalle")
    widths = [max(len(str(r[i])) for r in [headers, *rows]) for i in range(3)]

    def line(row: tuple[str, ...]) -> str:
        return "  ".join(str(c).ljust(w) for c, w in zip(row, widths)) + "  " + str(row[3])

    print(line(headers))
    print("  ".join("-" * w for w in widths) + "  " + "-" * 7)
    for row in rows:
        print(line(row))
    print("\n* opcional. Para cargar llaves: python scripts/set_keys.py")
    return 1 if failed_required else 0


if __name__ == "__main__":
    sys.exit(main())
