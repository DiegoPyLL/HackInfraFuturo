"""Precarga una norma desde su página oficial en Ley Chile (bcn.cl): la lee, la corta por artículo y la guarda.

    python scripts/precargar_norma.py 207436 --nombre "Código del Trabajo" \\
        --alias "codigo del trabajo" --alias "DFL 1 de 2002" --tipo Código

Lee la página con el extractor de Croma (`extract_markdown`, 10 créditos) o, si no hay llave de Croma, con Firecrawl.
`--desde archivo.md` reutiliza una lectura ya hecha (no gasta nada). Guarda hif/normas/<idNorma>.json, que usan el
servidor MCP y La Ley Clara (hif/normativa/indice.py). Imprime un control de calidad: artículos, transitorios,
etiquetas repetidas y restos de notas al margen.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from hif import mcp  # noqa: E402
from hif.http import ServiceError  # noqa: E402
from hif.normativa import indice, texto_bcn  # noqa: E402


def url_bcn(norm_id: str) -> str:
    return f"https://www.bcn.cl/leychile/navegar?idNorma={norm_id}"


def leer_pagina(url: str) -> tuple[str, str]:
    """(markdown, método). Croma primero; Firecrawl si no hay llave de Croma."""
    if mcp.disponible("croma"):
        h = mcp.buscar_herramienta("croma", ("extract", "markdown"))
        d = mcp.datos(mcp.call("croma", h, {"url": url, "scope": "main", "effort": "max"}))
        return d.get("markdown") or "", "Croma extract_markdown (effort max)"
    if mcp.disponible("firecrawl"):
        d = mcp.datos(mcp.call("firecrawl", "firecrawl_scrape", {"url": url, "formats": ["markdown"], "onlyMainContent": True}))
        return d.get("markdown") or "", "Firecrawl scrape"
    raise ServiceError("precarga", "no hay llave de Croma ni de Firecrawl para leer la página")


def control(articulos: list[texto_bcn.Articulo]) -> dict:
    repetidas = [k for k, n in collections.Counter(a.articulo for a in articulos).items() if n > 1]
    restos = sum(len(re.findall(r"D\.O\.\s*\d{2}\.\d{2}|\bL\.\s*\d{1,2}\.\d{3}", a.texto)) for a in articulos)
    return {"articulos": len(articulos), "transitorios": sum(a.transitorio for a in articulos),
            "etiquetas_repetidas": repetidas, "restos_de_notas": restos}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("norm_id", help="idNorma de la BCN, ej. 207436")
    p.add_argument("--nombre", required=True, help='nombre corto, ej. "Código del Trabajo"')
    p.add_argument("--alias", action="append", default=[], help="otro nombre por el que se busca (repetible)")
    p.add_argument("--tipo", default="Ley")
    p.add_argument("--desde", help="markdown ya leído (no gasta créditos)")
    p.add_argument("--leido", help="fecha de lectura AAAA-MM-DD si se usa --desde (por defecto, hoy)")
    args = p.parse_args()

    url = url_bcn(args.norm_id)
    if args.desde:
        markdown, metodo = Path(args.desde).read_text(encoding="utf-8"), "Croma extract_markdown (effort max)"
    else:
        try:
            markdown, metodo = leer_pagina(url)
        except ServiceError as e:
            print(f"No se pudo leer {url}: {e}")
            return 1
        crudo = indice.CARPETA.parents[1] / "out" / f"precarga_{args.norm_id}.md"  # para re-parsear sin volver a pagar
        crudo.parent.mkdir(parents=True, exist_ok=True)
        crudo.write_text(markdown, encoding="utf-8")
        print(f"Lectura cruda en {crudo} (reusar con --desde)")
    titulo = markdown.strip().splitlines()[0].strip() if markdown.strip() else args.nombre
    articulos = texto_bcn.parsear(markdown)
    qc = control(articulos)
    print(json.dumps(qc, ensure_ascii=False))
    if qc["articulos"] < 5:
        print("Muy pocos artículos: la página no trajo el texto. No se guarda nada.")
        return 1
    leido = args.leido or date.today().isoformat()
    v = texto_bcn.version(markdown)
    if v["version_fecha"]:
        advertencia = (f"Texto oficial de Ley Chile (bcn.cl): versión vigente desde el {v['version_fecha']}"
                       + (f" (última modificación: {v['ultima_modificacion']})" if v["ultima_modificacion"] else "")
                       + f", leída el {leido}. Las disposiciones transitorias de otras leyes pueden cambiar cuándo "
                         "se aplica un artículo: revisa related_transitory_provisions.")
    else:
        advertencia = (f"Texto oficial leído desde bcn.cl el {leido}. No trae fecha de versión: puede no reflejar "
                       "modificaciones posteriores a esa fecha, ni disposiciones transitorias de otras leyes que "
                       "cambien su aplicación (por ejemplo, la reducción gradual de jornada de la Ley 21.561).")
    destino = indice.CARPETA / f"{args.norm_id}.json"
    articulos_d = texto_bcn.como_dicts(articulos)
    if destino.exists():  # conservar los transitorios ya calculados de los artículos que no cambiaron (no se pagan de nuevo)
        previos = {a["articulo"]: a for a in json.loads(destino.read_text(encoding="utf-8"))["articulos"]}
        for a in articulos_d:
            p = previos.get(a["articulo"])
            if p and p.get("texto") == a["texto"] and "transitorios_relacionados" in p:
                a["transitorios_relacionados"] = p["transitorios_relacionados"]
    norma = {
        "norm_id": args.norm_id, "nombre": args.nombre, "tipo": args.tipo, "titulo": titulo,
        "nombres_comunes": sorted({args.nombre, *args.alias}),
        "fuente_url": url, "fuente_nombre": "Biblioteca del Congreso Nacional · Ley Chile (bcn.cl)",
        "leido": leido, "metodo": metodo, "version_fecha": v["version_fecha"],
        "ultima_modificacion": v["ultima_modificacion"], "advertencia": advertencia,
        "control": qc,
        "articulos": articulos_d,
    }
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(norma, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Guardado {destino} ({destino.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
