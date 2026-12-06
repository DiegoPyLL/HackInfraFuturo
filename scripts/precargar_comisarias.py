"""Cuarteles de Carabineros y de la PDI de cada lente, para la capa «comisarias» del globo (#109).

    uv run python scripts/precargar_comisarias.py                    # las cuatro lentes
    uv run python scripts/precargar_comisarias.py calbuco

Escribe data/lentes/<slug>/comisarias.geojson (versionado: la demo lo dibuja sin red) con los cuarteles de la comuna
y sus alrededores (el rectángulo del límite comunal más unos 10 km) y, si quedan más lejos, el más cercano de cada
institución:

- Carabineros (comisarías, subcomisarías, tenencias y retenes): data/nacional/carabineros.csv, el mismo archivo con
  que la celda del tablero calcula el cuartel más cercano (scripts/precargar_nacional.py carabineros; si falta, se
  genera). Es una copia de terceros de la capa oficial de Carabineros: ubicación ≈.
- PDI: el directorio «Servicios de seguridad más cercanos» del CEAD (Subsecretaría de Prevención del Delito), que
  publica cada unidad de la PDI con sus coordenadas. Una consulta por región, la misma que hace el mapa de la página.
  Las brigadas que comparten edificio quedan en un solo punto.

El límite comunal sale de data/lentes/<slug>/seguridad.json (scripts/precargar_seguridad.py) o, si falta, de la DPA.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from datetime import date
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))

import precargar_nacional as nacional  # noqa: E402
import precargar_seguridad as seguridad  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
HOY = date.today().isoformat()
MARGEN = 0.1  # grados alrededor del límite comunal (~10 km)
CEAD_PAGINA = "https://cead.minsegpublica.gob.cl/localizacion-de-servicios-de-seguridad/"
CEAD_SERVICIOS = "https://cead.minsegpublica.gob.cl/wp-content/themes/gobcl-wp-master/data/get_ubicacion_servicios.php"
PDI = 5  # servicio_id de «Unidades policiales de la Policía de Investigaciones» en el mapa del CEAD
CARABINEROS = {"institucion": "Carabineros de Chile", "fuente": "Carabineros de Chile · Cuarteles de Carabineros",
               "certeza": "≈"}
TIPOS = {"comisaria": "Comisaría", "subcomisaria": "Subcomisaría", "tenencia": "Tenencia", "reten": "Retén",
         "tenencia carreteras": "Tenencia de carreteras"}


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = math.pi / 180
    h = math.sin((lat2 - lat1) * r / 2) ** 2 + math.cos(lat1 * r) * math.cos(lat2 * r) * math.sin((lon2 - lon1) * r / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def anillos(geometria: dict) -> list[list[list[float]]]:
    """Anillos exteriores de un Polygon o MultiPolygon."""
    c = geometria["coordinates"]
    return [c[0]] if geometria["type"] == "Polygon" else [p[0] for p in c]


def caja(geometria: dict, margen: float = MARGEN) -> tuple[float, float, float, float]:
    """(sur, oeste, norte, este) del polígono, con margen."""
    puntos = [p for a in anillos(geometria) for p in a]
    return (min(p[1] for p in puntos) - margen, min(p[0] for p in puntos) - margen,
            max(p[1] for p in puntos) + margen, max(p[0] for p in puntos) + margen)


def adentro(lat: float, lon: float, geometria: dict) -> bool:
    """Punto en polígono (rayo), contra los anillos exteriores: alcanza para saber si un cuartel está en la comuna."""
    dentro = False
    for anillo in anillos(geometria):
        for (x1, y1), (x2, y2) in zip(anillo, anillo[1:]):
            if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
                dentro = not dentro
    return dentro


def en_area(puntos: list[dict], area: tuple[float, float, float, float], centro: tuple[float, float]) -> list[dict]:
    """Los puntos dentro del área; si ninguno queda adentro, el más cercano al centro (marcado `fuera_del_area`)."""
    s, o, n, e = area
    dentro = [p for p in puntos if s <= p["lat"] <= n and o <= p["lon"] <= e]
    if dentro or not puntos:
        return dentro
    cerca = min(puntos, key=lambda p: km(*centro, p["lat"], p["lon"]))
    return [{**cerca, "fuera_del_area": True}]


def carabineros() -> list[dict]:
    ruta = nacional.DESTINO / "carabineros.csv"
    if not ruta.is_file():
        nacional.carabineros(None)
    with ruta.open(encoding="utf-8") as f:
        return [{"nombre": r["nombre"], "tipo_unidad": TIPOS.get(r["tipo"], r["tipo"].capitalize()), "comuna": r["comuna"],
                 "lat": float(r["lat"]), "lon": float(r["lon"]), **CARABINEROS} for r in csv.DictReader(f)]


def leer_pdi(respuesta: dict) -> list[dict]:
    """Respuesta del mapa del CEAD ▶ un punto por edificio, con las unidades de la PDI que funcionan ahí."""
    por_lugar: dict[tuple[float, float], list[dict]] = {}
    for texto in respuesta.get("datos") or []:
        u = json.loads(texto)
        lon, lat = json.loads(u["coordenadas"])["coordinates"]
        por_lugar.setdefault((round(lat, 5), round(lon, 5)), []).append(u)
    salida = []
    for (lat, lon), unidades in sorted(por_lugar.items()):
        nombres = sorted(u["nombre"].strip() for u in unidades)
        direccion = unidades[0]["direccion"].strip().rstrip(".")
        salida.append({"nombre": nombres[0] if len(nombres) == 1 else f"Cuartel de la PDI · {direccion}",
                       "tipo_unidad": "Cuartel de la PDI", "direccion": direccion, "unidades": nombres,
                       "lat": lat, "lon": lon, "institucion": "Policía de Investigaciones de Chile (PDI)",
                       "fuente": "CEAD · Servicios de seguridad más cercanos (unidades de la PDI)", "certeza": "✔"})
    return salida


def pdi(region: int) -> list[dict]:
    r = httpx.post(CEAD_SERVICIOS, data={"servicio_id": PDI, "region": region, "textoBuscar": ""}, timeout=120,
                   headers={**nacional.UA, "X-Requested-With": "XMLHttpRequest", "Referer": CEAD_PAGINA})
    r.raise_for_status()
    return leer_pdi(json.loads(r.content.decode("utf-8-sig")))


def feature(p: dict, i: int, comuna: str, limite: dict) -> dict:
    """La comuna de Carabineros viene en la capa; la de la PDI se calcula con el límite comunal."""
    props = {k: v for k, v in p.items() if k not in ("lat", "lon")}
    props["en_comuna"] = (nacional.clave(p["comuna"]) == nacional.clave(comuna) if p.get("comuna")
                          else adentro(p["lat"], p["lon"], limite))
    return {"type": "Feature", "id": i, "geometry": {"type": "Point", "coordinates": [p["lon"], p["lat"]]},
            "properties": props}


def precargar(slug: str) -> Path:
    cut, nombre = seguridad.CUT_Y_NOMBRE[slug]
    carpeta = RAIZ / "data" / "lentes" / slug
    previo = carpeta / "seguridad.json"
    limite = (json.loads(previo.read_text(encoding="utf-8"))["limite"]["geometry"] if previo.is_file()
              else seguridad.limite(cut)[0])
    resumen = json.loads((carpeta / "resumen.json").read_text(encoding="utf-8"))
    centro = tuple(resumen["centroide"])
    area = caja(limite)
    puntos = en_area(carabineros(), area, centro) + en_area(pdi(int(cut[:2])), area, centro)
    registro =json.loads((nacional.DESTINO / "fuentes.json").read_text(encoding="utf-8")).get("carabineros", {})
    datos = {
        "type": "FeatureCollection", "comuna": nombre, "consultado": HOY,
        "fuentes": {
            "carabineros": {"fuente": CARABINEROS["fuente"], "url": nacional.CARABINEROS_FICHA,
                            "responsable": "Carabineros de Chile", "corte": registro.get("fecha", ""),
                            "consultado": registro.get("descargado", HOY), "certeza": "aproximado",
                            "nota": "Copia de terceros (ArcGIS) de la capa oficial de cuarteles: ubicación ≈."},
            "pdi": {"fuente": "CEAD · Servicios de seguridad más cercanos (unidades de la PDI)", "url": CEAD_PAGINA,
                    "responsable": "Subsecretaría de Prevención del Delito (CEAD)", "corte": "",
                    "consultado": HOY, "certeza": "oficial",
                    "nota": "Directorio oficial con coordenadas; no publica su fecha de actualización."},
        },
        "features": [feature(p, i, nombre, limite) for i, p in enumerate(puntos)],
    }
    ruta =carpeta / "comisarias.geojson"
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    cuenta = {i: sum(1 for p in puntos if p["institucion"].startswith(i)) for i in ("Carabineros", "Policía")}
    print(f"✔ {ruta.relative_to(RAIZ)}: {cuenta['Carabineros']} de Carabineros y {cuenta['Policía']} de la PDI")
    return ruta


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("lentes", nargs="*", default=list(seguridad.LENTES))
    for slug in p.parse_args().lentes:
        precargar(slug)


if __name__ == "__main__":
    main()
