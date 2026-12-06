"""Genera docs/mistral/modelos.md: todos los modelos de Mistral con su id, estado, contexto y precio.

Mistral no publica el catálogo como JSON: la página https://docs.mistral.ai/models lo trae embebido
en el payload de Next.js (`self.__next_f.push`). Este script lo extrae de ahí. No usa llave.

Uso:
    python scripts/catalogo_mistral.py
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "mistral" / "modelos.md"
URL = "https://docs.mistral.ai/models"

PUSH = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')

GRUPOS = {
    "generalist": "Generalistas (texto, imagen, razonamiento, herramientas)",
    "code": "Código",
    "other-specialist": "Otros especialistas",
    "embedding": "Embeddings",
    "ocr": "OCR",
    "audio": "Audio",
    "moderation-safety": "Moderación y seguridad",
    "time-series": "Series de tiempo",
}
ESTADOS = {"ga": "GA", "publicPreview": "Public Preview", "labs": "Labs", "deprecated": "Deprecado", "retired": "Retirado"}
UNIDADES = {"/M Tokens": "/M tokens", "/Min": "/min", "/M Chars": "/M caracteres", "/1000 Pages": "/1000 págs."}
ETIQUETAS = {"Input": "entrada", "Output": "salida", "Cached input": "entrada en caché", "Cached": "entrada en caché",
             "Annotated Pages": "anotadas"}


def _payload(html: str) -> str:
    return "".join(json.loads(m.group(1)) for m in PUSH.finditer(html))


def _modelos(texto: str) -> list[dict]:
    """Objetos que tienen `modelIds`, sin repetir por `id`."""
    dec, vistos, modelos = json.JSONDecoder(), set(), []
    for m in re.finditer(r'"modelIds":', texto):
        prof, i = 0, m.start()
        while i > 0:
            i -= 1
            if texto[i] == "}":
                prof += 1
            elif texto[i] == "{":
                if prof == 0:
                    break
                prof -= 1
        try:
            obj, _ = dec.raw_decode(texto, i)
        except ValueError:
            continue
        if obj.get("id") not in vistos and obj.get("modelIds"):
            vistos.add(obj["id"])
            modelos.append(obj)
    return modelos


def _precio(m: dict) -> str:
    partes = []
    for p in m.get("pricing") or []:
        usd = p.get("priceUsd")
        if usd is None:
            continue
        etiqueta = ETIQUETAS.get(p.get("label", ""), p.get("label", ""))
        unidad = p.get("unit") or ""
        if unidad == "/1000 Annotated Pages":
            unidad, etiqueta = "/1000 págs.", "anotadas"
        partes.append(f"{etiqueta} {usd:g}{UNIDADES.get(unidad, unidad)}")
    if m.get("isFree"):
        return "gratis"
    return " · ".join(partes) or "—"


def _contexto(m: dict) -> str:
    c = m.get("contextWindow")
    if not c:
        return "—"
    return f"{c // 1_000_000}M" if c >= 1_000_000 else f"{c // 1000}k"


def _ids(m: dict) -> str:
    ids = list(dict.fromkeys((m.get("modelIds") or []) + (m.get("endpoints") or [])))
    return ", ".join(f"`{i}`" for i in ids)


def _pesos(m: dict) -> str:
    pesos = [w for w in m.get("weights") or [] if w.get("available")]
    if pesos:
        return f"abiertos ({pesos[0].get('license') or '?'})"
    return "cerrados"


def _fecha(valor: str | None) -> str:
    return valor[:10] if valor else "—"


def _reemplazo(m: dict) -> str:
    r = m.get("replacedBy")
    return (r.get("name") if isinstance(r, dict) else r) or "—"


def render(modelos: list[dict]) -> str:
    hoy = date.today().isoformat()
    activos = [m for m in modelos if m.get("status") in ("ga", "publicPreview", "labs")]
    deprecados = [m for m in modelos if m.get("status") == "deprecated"]
    retirados = [m for m in modelos if m.get("status") == "retired"]
    l = [
        "# Catálogo de modelos de Mistral",
        "",
        f"Generado desde {URL} el {hoy} con `python scripts/catalogo_mistral.py`.",
        f"**{len(activos)} modelos activos**, {len(deprecados)} deprecados y {len(retirados)} retirados. "
        "Los precios son de lista, en USD, para la API serverless de Mistral.",
        "",
        "- **Estado**: `GA` es estable y sin cambios silenciosos; `Public Preview` y `Labs` pueden cambiar sin aviso.",
        "- **Ids**: el primero es la versión fija; los alias `-latest` o de familia apuntan a la última y pueden cambiar "
        "de comportamiento y de precio. Ver [como-funciona.md](como-funciona.md#modelos-alias-y-ciclo-de-vida).",
        "- **Contexto**: entrada más salida, en tokens.",
        "- 🔗 = modelo de terceros servido por Mistral.",
        "",
        "## Modelos activos",
        "",
    ]
    for grupo, titulo in GRUPOS.items():
        del_grupo = [m for m in activos if m.get("catalogGroup") == grupo]
        if not del_grupo:
            continue
        l += [f"### {titulo}", "", "| Modelo | Ids | Estado | Contexto | Precio (USD) | Entra → sale | Pesos |",
              "| - | - | - | - | - | - | - |"]
        for m in sorted(del_grupo, key=lambda m: (m.get("status") != "ga", m["name"])):
            tercero = " 🔗" if "third-party" in (m.get("tags") or []) else ""
            io = f"{', '.join(m.get('inputs') or [])} → {', '.join(m.get('outputs') or [])}" or "—"
            l.append(f"| {m['name']}{tercero} | {_ids(m)} | {ESTADOS.get(m.get('status'), m.get('status'))} | "
                     f"{_contexto(m)} | {_precio(m)} | {io} | {_pesos(m)} |")
        l.append("")
    l += ["## Deprecados (siguen respondiendo hasta la fecha de retiro)", "",
          "| Modelo | Ids | Se retira | Reemplazo | Precio (USD) |", "| - | - | - | - | - |"]
    for m in sorted(deprecados, key=lambda m: (m.get("retiredAt") or "", m["name"])):
        l.append(f"| {m['name']} | {_ids(m)} | {_fecha(m.get('retiredAt'))} | {_reemplazo(m)} | {_precio(m)} |")
    l += ["", "## Retirados", "",
          "Una llamada a un id retirado responde `400 invalid_model` o la contesta su reemplazo, cobrada al precio del reemplazo.",
          "", "| Modelo | Ids | Retirado | Reemplazo |", "| - | - | - | - |"]
    for m in sorted(retirados, key=lambda m: (m.get("retiredAt") or "", m["name"])):
        l.append(f"| {m['name']} | {_ids(m)} | {_fecha(m.get('retiredAt'))} | {_reemplazo(m)} |")
    return "\n".join(l) + "\n"


def main() -> None:
    resp = httpx.get(URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=60, follow_redirects=True)
    resp.raise_for_status()
    modelos = _modelos(_payload(resp.text))
    if not modelos:
        raise SystemExit("No encontré modelos en la página: ¿cambió el formato de docs.mistral.ai/models?")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(modelos), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(modelos)} modelos")


if __name__ == "__main__":
    main()
