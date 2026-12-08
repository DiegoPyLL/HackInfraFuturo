"""La ciudad cabecera de cada comuna, para que buscar una comuna abra en su ciudad (data/comunas/cabeceras.json).

    uv run python scripts/precargar_cabeceras.py

Nominatim ubica una comuna en el centro de su polígono. En una comuna grande o con islas eso puede quedar lejos de
donde vive la gente: «Isla de Pascua» caía en el medio de la isla, a 7 km de Hanga Roa; «Aysén», en los fiordos, a
140 km de Puerto Aysén. OpenStreetMap marca en cada límite comunal su centro administrativo (el miembro
`admin_centre`, la cabecera) o, si no lo tiene, el punto donde va su nombre (`label`). Esto los baja una vez para
todo Chile con Overpass y los guarda por código de comuna (`dpachile:id`, el CUT), para que la búsqueda no salga a
la red. hif/zona/recolectar.py los usa al geocodificar una comuna.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from hif.zona.edificios import SERVIDORES, USER_AGENT  # noqa: E402

DESTINO = RAIZ / "data" / "comunas" / "cabeceras.json"
CONSULTA = """[out:json][timeout:240];
area["ISO3166-1"="CL"][admin_level=2]->.cl;
rel(area.cl)["boundary"="administrative"]["admin_level"="8"];
foreach(
  out ids tags;
  node(r:"admin_centre"); out;
  node(r:"label"); out;
);
"""
ROLES = ("admin_centre", "label")  # el orden en que la consulta los entrega después de cada comuna


def bajar() -> list[dict]:
    errores = []
    for vuelta in range(2):
        if vuelta:
            time.sleep(5)
        for url in SERVIDORES:
            try:
                r = httpx.post(url, data={"data": CONSULTA}, headers={"User-Agent": USER_AGENT}, timeout=300)
                r.raise_for_status()
                elementos = r.json()["elements"]
                if elementos:
                    return elementos
                errores.append(f"{url}: vacío")
            except Exception as exc:  # noqa: BLE001  (los servidores públicos se caen de a ratos)
                errores.append(f"{url}: {str(exc)[:100]}")
    raise SystemExit("Ningún servidor de Overpass respondió:\n" + "\n".join(errores))


def armar(elementos: list[dict]) -> dict[str, dict]:
    """Recorre la salida del `foreach`: cada comuna seguida de su admin_centre y su label (si los tiene).

    Un nodo que viene después de una comuna es suyo; para saber si es la cabecera o la etiqueta se mira si ya se vio
    un nodo para ella: la consulta pide primero la cabecera. Si una comuna trae un solo nodo no se sabe cuál de los dos
    es, y da lo mismo: los dos marcan su centro poblado."""
    salida: dict[str, dict] = {}
    actual: dict | None = None
    for e in elementos:
        if e["type"] == "relation":
            tags = e.get("tags") or {}
            cut = str(tags.get("dpachile:id") or "").zfill(5)
            actual = {"cut": cut, "comuna": tags.get("name", ""), "osm": f"relation/{e['id']}"} if cut.strip("0") else None
            continue
        if actual is None or "lat" not in e or actual["cut"] in salida:
            continue  # sin comuna, sin coordenadas, o la etiqueta de una comuna que ya tiene cabecera
        tags = e.get("tags") or {}
        salida[actual["cut"]] = {"comuna": actual["comuna"], "cabecera": tags.get("name") or actual["comuna"],
                                 "lat": round(float(e["lat"]), 6), "lon": round(float(e["lon"]), 6),
                                 "lugar": tags.get("place", ""), "osm": f"node/{e['id']}", "limite": actual["osm"]}
    return dict(sorted(salida.items()))


def main() -> None:
    cabeceras = armar(bajar())
    DESTINO.write_text(json.dumps({
        "fuente": "OpenStreetMap · centro administrativo (admin_centre) o etiqueta (label) de cada límite comunal",
        "url": "https://www.openstreetmap.org/copyright", "licencia": "© colaboradores de OpenStreetMap (ODbL)",
        "consultado": date.today().isoformat(), "comunas": cabeceras,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(cabeceras)} comunas con cabecera → {DESTINO.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
