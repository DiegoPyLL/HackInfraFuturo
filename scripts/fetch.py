"""Obtiene lo necesario de cada servicio.

1. Docs públicas (OpenAPI, catálogos y markdown para IA) en `docs/vendor/<servicio>/`.
   No necesitan llave y se commitean para tenerlas sin wifi en el evento.
2. Datos de referencia de cada cuenta configurada en `data/<servicio>.json`
   (medios de pago, voces, modelos, catálogo de Croma…). `data/` está en .gitignore.

Uso:
    python scripts/fetch.py                  # todo
    python scripts/fetch.py --docs-only      # solo docs públicas
    python scripts/fetch.py --only payku     # un servicio
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx

from hif import config
from hif.http import USER_AGENT, ServiceError
from hif.services import REGISTRY

VENDOR = config.ROOT / "docs" / "vendor"
DATA = config.ROOT / "data"

DOCS: dict[str, list[tuple[str, str]]] = {
    "croma": [
        ("llms.txt", "https://docs.usecroma.com/llms.txt"),
        ("catalog.json", "https://api.croma.run/catalog"),
        ("openapi.json", "https://api.croma.run/openapi"),
    ],
    "mistral": [
        ("llms.txt", "https://docs.mistral.ai/llms.txt"),
        ("openapi.yaml", "https://docs.mistral.ai/openapi.yaml"),
        # El catálogo de modelos y precios (docs/mistral/modelos.md) sale de scripts/catalogo_mistral.py.
    ],
    "payku": [
        ("payku-docs-es.md", "https://docs.payku.com/ai/payku-docs-es.md"),
        ("payku-cl-es.postman_collection.json", "https://docs.payku.com/postman/payku-cl-es.postman_collection.json"),
        ("payku-environment.postman_environment.json", "https://docs.payku.com/postman/payku-environment.postman_environment.json"),
    ],
    "firecrawl": [
        ("llms.txt", "https://docs.firecrawl.dev/llms.txt"),
        ("v2-openapi.json", "https://docs.firecrawl.dev/api-reference/v2-openapi.json"),
    ],
    "elevenlabs": [
        ("llms.txt", "https://elevenlabs.io/docs/llms.txt"),
        ("openapi.json", "https://api.elevenlabs.io/openapi.json"),
    ],
    "wallbit": [
        # developer.wallbit.io bloquea clientes sin navegador (Cloudflare); la referencia
        # oficial también está en el repo público Wallbit/wallbit-skills.
        ("llms.txt", "https://developer.wallbit.io/docs/llms.txt"),
        ("api-reference.md", "https://raw.githubusercontent.com/Wallbit/wallbit-skills/HEAD/examples/api-reference.md"),
    ],
}


def _looks_wrong(name: str, resp: httpx.Response) -> str | None:
    """Detecta páginas de desafío (Cloudflare) o HTML donde se esperaba otro formato."""
    if resp.status_code != 200:
        return f"HTTP {resp.status_code}"
    is_html = "text/html" in resp.headers.get("content-type", "") or resp.text.lstrip()[:15].lower().startswith("<!doctype html")
    if is_html and not name.endswith(".html"):
        return "respondió HTML (¿bloqueo anti-bots?)"
    if name.endswith(".json"):
        try:
            resp.json()
        except ValueError:
            return "JSON inválido"
    return None


def fetch_docs(services: list[str]) -> int:
    failures = 0
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=120, follow_redirects=True) as h:
        for service in services:
            for name, url in DOCS.get(service, []):
                target = VENDOR / service / name
                try:
                    resp = h.get(url)
                    problem = _looks_wrong(name, resp)
                except httpx.HTTPError as exc:
                    problem = f"{type(exc).__name__}: {exc}"
                if problem:
                    failures += 1
                    kept = " (se mantiene la copia anterior)" if target.exists() else ""
                    print(f"  ✗ {service}/{name}: {problem}{kept}")
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                tmp = target.with_suffix(target.suffix + ".tmp")
                tmp.write_bytes(resp.content)
                tmp.replace(target)
                print(f"  ✓ {service}/{name} ({len(resp.content) / 1024:,.0f} KB)")
    return failures


def fetch_data(services: list[str]) -> int:
    failures = 0
    DATA.mkdir(exist_ok=True)
    for service in services:
        if config.missing(service):
            print(f"  - {service}: sin llave, se omite")
            continue
        try:
            payload = REGISTRY[service].fetch()
        except (ServiceError, config.MissingKey, httpx.HTTPError) as exc:
            failures += 1
            print(f"  ✗ {service}: {exc}")
            continue
        except TypeError as exc:  # el SDK de Anthropic avisa así cuando no hay credenciales
            if "authentication" not in str(exc):
                raise
            print(f"  - {service}: sin credenciales, se omite")
            continue
        target: Path = DATA / f"{service}.json"
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n")
        print(f"  ✓ {service} → {target.relative_to(config.ROOT)}")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", action="append", metavar="servicio", help=f"repetible; opciones: {', '.join(REGISTRY)}")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--docs-only", action="store_true", help="solo docs públicas")
    group.add_argument("--no-docs", action="store_true", help="solo datos de las cuentas")
    args = parser.parse_args()
    services = args.only or list(REGISTRY)
    if unknown := [s for s in services if s not in REGISTRY]:
        parser.error(f"servicios desconocidos: {unknown}. Opciones: {list(REGISTRY)}")

    failures = 0
    if not args.no_docs:
        print(f"Docs públicas → {VENDOR.relative_to(config.ROOT)}/")
        failures += fetch_docs(services)
    if not args.docs_only:
        print(f"\nDatos de las cuentas → {DATA.relative_to(config.ROOT)}/")
        failures += fetch_data(services)
    print(f"\n{'Listo.' if not failures else f'Terminó con {failures} error(es).'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
