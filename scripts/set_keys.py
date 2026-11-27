"""Guarda las llaves API en `.env` (permisos 600). Los secretos no se muestran al escribirlos.

Uso:
    python scripts/set_keys.py              # todos los servicios
    python scripts/set_keys.py croma payku  # solo algunos

Enter deja el valor actual. Un guion (-) borra el valor.
"""

from __future__ import annotations

import argparse
import os
import sys
from getpass import getpass

from dotenv import dotenv_values

from hif.config import ENV_FILE, SPECS, mask


def _quote(value: str) -> str:
    return f"'{value}'" if any(c in value for c in " #'\"") else value


def write_env(values: dict[str, str]) -> None:
    known = {v.name for spec in SPECS.values() for v in spec.vars}
    lines = ["# Generado por scripts/set_keys.py. No commitear.", ""]
    for name, spec in SPECS.items():
        lines.append(f"# {spec.label}: {spec.signup}")
        lines += [f"{v.name}={_quote(values.get(v.name) or v.default)}" for v in spec.vars]
        lines.append("")
    extras = {k: v for k, v in values.items() if k not in known}
    if extras:
        lines.append("# Otras variables")
        lines += [f"{k}={_quote(v)}" for k, v in extras.items()]
    fd = os.open(ENV_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    os.chmod(ENV_FILE, 0o600)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("services", nargs="*", metavar="servicio", help=f"opciones: {', '.join(SPECS)}")
    args = parser.parse_args()
    selected = args.services or list(SPECS)
    unknown = [s for s in selected if s not in SPECS]
    if unknown:
        parser.error(f"servicios desconocidos: {unknown}. Opciones: {list(SPECS)}")

    values = {k: v or "" for k, v in dotenv_values(ENV_FILE).items()} if ENV_FILE.exists() else {}
    print(f"Guardando en {ENV_FILE}\n")
    for name in selected:
        spec = SPECS[name]
        print(f"== {spec.label}  ({spec.signup})")
        for var in spec.vars:
            current = values.get(var.name, "")
            shown = mask(current) if var.secret else (current or "—")
            hint = f"{var.help}. Actual: {shown}"
            if var.default and not current:
                hint += f" (default: {var.default})"
            prompt = f"  {var.name}\n    {hint}\n    > "
            answer = (getpass(prompt) if var.secret else input(prompt)).strip()
            if answer == "-":
                values[var.name] = ""
            elif answer:
                values[var.name] = answer
        print()

    write_env(values)
    print("Listo. Ahora corre: python scripts/check.py")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nCancelado; .env no se modificó.")
        sys.exit(130)
