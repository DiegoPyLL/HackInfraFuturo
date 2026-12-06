"""Hospitales, CESFAM, urgencias y clínicas de cada lente, para la capa «salud» del globo (#110).

    python scripts/precargar_salud.py                    # las cuatro lentes
    python scripts/precargar_salud.py calbuco

Escribe data/lentes/<slug>/salud.geojson (versionado: la demo lo dibuja sin red) con los establecimientos de la comuna
y sus alrededores (el rectángulo del límite comunal más unos 10 km) y, si no hay ninguno de una categoría en esa área,
el más cercano de esa categoría (un hospital de referencia puede estar en otra comuna).

Fuente: data/nacional/salud.csv (scripts/precargar_nacional.py salud; si falta, se genera), el mismo archivo con que
las celdas «Salud cercana» y «Salud en la comuna» del tablero (#119) calculan el más cercano. Es el registro oficial
de establecimientos del MINSAL (DEIS), publicado en el Geoportal de Chile: ubicación ✔.

El límite comunal sale de data/lentes/<slug>/seguridad.json (scripts/precargar_seguridad.py) o, si falta, de la DPA.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))

import precargar_comisarias as comisarias  # noqa: E402
import precargar_nacional as nacional  # noqa: E402
import precargar_seguridad as seguridad  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
HOY = date.today().isoformat()
CATEGORIAS = ("hospital", "urgencia", "aps", "clinica")
FUENTE_ID = "minsal_establecimientos"


def establecimientos() -> list[dict]:
    ruta = nacional.DESTINO / "salud.csv"
    if not ruta.is_file():
        nacional.salud(None)
    with ruta.open(encoding="utf-8") as f:
        return [{"codigo": r["codigo"], "nombre": " ".join(r["nombre"].split()), "tipo": r["tipo"],
                 "categoria": r["categoria"], "prestador": r["prestador"], "urgencia": r["urgencia"] == "SI",
                 "tipo_urgencia": r["tipo_urgencia"], "direccion": " ".join(r["direccion"].split()),
                 "comuna": r["comuna"], "lat": float(r["lat"]), "lon": float(r["lon"])}
                for r in csv.DictReader(f) if r["lat"] and r["lon"]]


def feature(p: dict, comuna: str) -> dict:
    props = {k: v for k, v in p.items() if k not in ("lat", "lon")}
    props["en_comuna"] = nacional.clave(p["comuna"]) == nacional.clave(comuna)
    return {"type": "Feature", "id": p["codigo"], "geometry": {"type": "Point", "coordinates": [p["lon"], p["lat"]]},
            "properties": props}


def registrar(carpeta: Path, fuente: dict, n: int) -> None:
    """La fuente en data/lentes/<slug>/fuentes.json (reemplaza la anterior de la misma capa)."""
    ruta = carpeta / "fuentes.json"
    fuentes = [f for f in json.loads(ruta.read_text(encoding="utf-8")) if f["id"] != FUENTE_ID]
    fuentes.append({"id": FUENTE_ID, "nombre": f"{fuente['fuente']} ({fuente['url']})", "leido": fuente["consultado"],
                    "corte": fuente["corte"], "certeza": "✔", "archivo": "salud.geojson", "registros": n})
    ruta.write_text(json.dumps(fuentes, ensure_ascii=False, indent=1), encoding="utf-8")


def precargar(slug: str) -> Path:
    cut, nombre = seguridad.CUT_Y_NOMBRE[slug]
    carpeta = RAIZ / "data" / "lentes" / slug
    previo = carpeta / "seguridad.json"
    limite = (json.loads(previo.read_text(encoding="utf-8"))["limite"]["geometry"] if previo.is_file()
              else seguridad.limite(cut)[0])
    centro = tuple(json.loads((carpeta / "resumen.json").read_text(encoding="utf-8"))["centroide"])
    area = comisarias.caja(limite)
    todos = establecimientos()
    puntos = [p for cat in CATEGORIAS for p in comisarias.en_area([x for x in todos if x["categoria"] == cat], area, centro)]
    registro = json.loads((nacional.DESTINO / "fuentes.json").read_text(encoding="utf-8")).get("salud", {})
    fuente = {"fuente": registro.get("fuente") or "MINSAL · Establecimientos de salud de Chile",
              "url": registro.get("url") or nacional.SALUD_FICHA, "responsable": "Ministerio de Salud (DEIS)",
              "corte": registro.get("fecha", ""), "consultado": registro.get("descargado", HOY), "certeza": "oficial",
              "nota": registro.get("nota", "")}
    datos = {"type": "FeatureCollection", "comuna": nombre, "consultado": HOY, "fuente": fuente,
             "features": [feature(p, nombre) for p in sorted(puntos, key=lambda p: (CATEGORIAS.index(p["categoria"]),
                                                                                     p["nombre"]))]}
    ruta = carpeta / "salud.geojson"
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    registrar(carpeta, fuente, len(puntos))
    cuenta = {c: sum(1 for p in puntos if p["categoria"] == c) for c in CATEGORIAS}
    print(f"✔ {ruta.relative_to(RAIZ)}: {cuenta}")
    return ruta


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("lentes", nargs="*", default=list(seguridad.LENTES))
    for slug in p.parse_args().lentes:
        precargar(slug)


if __name__ == "__main__":
    main()
