"""Precalcula, para cada artículo de una norma precargada, los artículos transitorios de las leyes que lo modificaron
y que lo mencionan (hif.normativa.fuentes.transitorios_relacionados), y los guarda en su JSON de hif/normas/.

    python scripts/precargar_transitorios.py 207436

Así el servidor MCP y La Ley Clara muestran, junto al art. 22 del Código del Trabajo, el transitorio de la Ley 21.561
que gradúa la jornada (44/42/40 horas) sin gastar créditos en cada consulta. Cuesta 1 crédito de Croma por cada ley
modificadora reciente, una sola vez (para el Código, ~110). Volver a correrlo cuando se precargue una versión nueva.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from hif import mcp  # noqa: E402
from hif.normativa import fuentes, indice  # noqa: E402


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    norm_id = sys.argv[1]
    ruta = indice.CARPETA / f"{norm_id}.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    for a in datos["articulos"]:
        a.pop("transitorios_relacionados", None)  # recalcular desde cero
    norma = fuentes._desde_indice(datos)
    if not mcp.disponible("croma"):
        print("Falta la llave de Croma.")
        return 1
    inicio, con = time.time(), 0
    antes = sum(n for k, n in mcp.llamadas.items() if k.startswith("croma:"))
    for i, (a, crudo) in enumerate(zip(norma.articulos, datos["articulos"])):
        relacionados = fuentes.transitorios_relacionados(norma, a, max_leyes=5)
        crudo["transitorios_relacionados"] = relacionados
        con += bool(relacionados)
        if i % 100 == 0:
            print(f"  {i}/{len(norma.articulos)} artículos…")
    gastados = sum(n for k, n in mcp.llamadas.items() if k.startswith("croma:")) - antes
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{con} artículos con transitorios relacionados · {gastados} créditos · {time.time() - inicio:.0f} s · {ruta}")
    a22 = next(x for x in datos["articulos"] if x["articulo"] == "Artículo 22")
    print("Art. 22 →", [(t["ley"], t["articulo"]) for t in a22["transitorios_relacionados"]])
    return 0


if __name__ == "__main__":
    sys.exit(main())
