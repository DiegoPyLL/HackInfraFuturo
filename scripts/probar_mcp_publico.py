"""Prueba el servidor MCP chile-law como lo haría un cliente externo (claude.ai, otro agente): por HTTP, desde afuera.

    python scripts/probar_mcp_publico.py https://tu-nombre.ngrok-free.app/mcp
    python scripts/probar_mcp_publico.py                      # usa NGROK_DOMINIO del .env, o http://127.0.0.1:8000/mcp

Comprueba: que se conecta, que publica las 8 herramientas, que verify_citation acepta una cita real del art. 22 del
Código del Trabajo y devuelve el transitorio de la Ley 21.561, y que rechaza «45 horas» con el pasaje correcto.
Gasta unos 2 créditos de Croma la primera vez (después queda en caché del servidor). Sale con código 1 si algo falla.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from hif import config  # noqa: E402,F401  (carga el .env)
from mcp import ClientSession  # noqa: E402
from mcp.client.streamable_http import streamablehttp_client  # noqa: E402

ESPERADAS = {"chile_law_search", "chile_law_read", "chile_law_search_articles", "verify_citation", "chile_law_history",
             "chile_law_current_version", "chile_law_in_practice", "ask_chile_law"}
CITA_REAL = "La duración de la jornada ordinaria de trabajo no excederá de cuarenta horas semanales"
CITA_FALSA = "no excederá de cuarenta y cinco horas semanales"


def url_por_defecto() -> str:
    dominio = os.getenv("NGROK_DOMINIO", "").strip()
    return f"https://{dominio}/mcp" if dominio else "http://127.0.0.1:8000/mcp"


async def probar(url: str) -> list[str]:
    fallas = []
    inicio = time.perf_counter()
    async with streamablehttp_client(url, timeout=60) as (r, w, _):
        async with ClientSession(r, w) as s:
            info = await s.initialize()
            print(f"✓ conectado a {info.serverInfo.name} en {time.perf_counter() - inicio:.1f} s")
            nombres = {t.name for t in (await s.list_tools()).tools}
            faltan = ESPERADAS - nombres
            print(("✓ " if not faltan else "✗ ") + f"{len(nombres)} herramientas" + (f" (faltan {sorted(faltan)})" if faltan else ""))
            if faltan:
                fallas.append("faltan herramientas")

            t = time.perf_counter()
            ok = json.loads((await s.call_tool("verify_citation", {"law": "Código del Trabajo", "article": "22",
                                                                   "quoted_text": CITA_REAL})).content[0].text)
            transitorios = [x["articulo"] for x in ok.get("related_transitory_provisions", [])]
            bien = ok.get("ok") and any("primero" in x for x in transitorios)
            print(("✓ " if bien else "✗ ") + f"cita real del art. 22 aceptada, con transitorio de la Ley 21.561 "
                  f"({time.perf_counter() - t:.1f} s): {transitorios}")
            if not bien:
                fallas.append(f"verify_citation real: {json.dumps(ok, ensure_ascii=False)[:300]}")

            malo = json.loads((await s.call_tool("verify_citation", {"law": "Código del Trabajo", "article": "22",
                                                                     "quoted_text": CITA_FALSA})).content[0].text)
            cercano = (malo.get("closest_official_passage") or {}).get("pasaje", "")
            bien = not malo.get("ok") and "cuarenta horas" in cercano
            print(("✓ " if bien else "✗ ") + f"«45 horas» rechazada; pasaje oficial: «{cercano}»")
            if not bien:
                fallas.append(f"verify_citation falsa: {json.dumps(malo, ensure_ascii=False)[:300]}")
    return fallas


def main() -> int:
    url = sys.argv[1] if len(sys.argv) > 1 else url_por_defecto()
    print(f"Probando {url}")
    try:
        fallas = asyncio.run(probar(url))
    except Exception as exc:  # noqa: BLE001
        print(f"✗ no se pudo conectar: {type(exc).__name__}: {exc}")
        print("  ¿Está corriendo `python -m hif.servidor_mcp --http` y el túnel de ngrok? Ver docs/PUBLICAR_MCP.md.")
        return 1
    print("\nTodo OK: el MCP está listo para conectarlo en claude.ai." if not fallas else f"\n{len(fallas)} falla(s).")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
