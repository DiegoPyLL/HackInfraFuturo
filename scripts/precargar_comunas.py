"""Comunas comparadas en el globo (#128): el índice comparativo de las 346 comunas y sus límites oficiales, en
data/comunas/ (versionado: la demo no sale a la red).

    uv run python scripts/precargar_comunas.py                 # índice + límites de las 16 regiones
    uv run python scripts/precargar_comunas.py --solo-indice
    uv run python scripts/precargar_comunas.py --solo-limites
    uv run python scripts/precargar_comunas.py --solo-icvu    # nivel ICVU 2025 de 99 comunas (página /indice)
    uv run python scripts/precargar_comunas.py --colegios     # recalcula solo la matrícula escolar, sin bajar lo demás

- data/comunas/indice.json: por comuna, el valor y el percentil nacional de cada indicador, el puntaje de cada
  dimensión y el lugar en el país, tal como los calcula hif/zona/indice.py (#119), con la fuente y la fecha de cada
  base. Necesita data/nacional/ (scripts/precargar_nacional.py censo delitos areas_verdes retc salud escuelas).
- data/comunas/limites/<región>.geojson: los límites comunales de la División Político-Administrativa (SUBDERE, IGM e
  INE, vía la IDE del MOP), simplificados a ~150 m (más en el sur, por los fiordos) y sin las islas chicas, para que
  el globo cargue rápido.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))

from precargar_acuicultura import geometria  # noqa: E402  (ArcGIS ▶ GeoJSON con anillos Esri)
from precargar_nacional import UA  # noqa: E402

from hif.zona import cercanos, indice  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

CARPETA = RAIZ / "data" / "comunas"
DPA = "https://rest-sit.mop.gob.cl/arcgis/rest/services/INTEROP/SERVICIO_DPA/MapServer/1"
DPA_FUENTE = "División Político-Administrativa 2018 · comunas (SUBDERE, IGM e INE, vía la IDE del MOP)"
SIMPLIFICAR = 0.0015   # grados (~150 m): basta para ver la comuna entera desde el globo
ISLA_MINIMA = 0.0005   # grados² (~5 km²): las partes más chicas se descartan, salvo la mayor de cada comuna
REGIONES = [f"{n:02d}" for n in range(1, 17)]
# Los fiordos de Los Lagos, Aysén y Magallanes pesan mucho: ahí se simplifica más y se exigen islas más grandes.
SUR = {"10": (0.0025, 0.001), "11": (0.005, 0.004), "12": (0.006, 0.006)}


def _redondear(g: dict, decimales: int = 4) -> dict:
    def r(x):
        return [round(v, decimales) for v in x] if isinstance(x[0], (int, float)) else [r(y) for y in x]
    return {"type": g["type"], "coordinates": r(g["coordinates"])}


def _area(anillo: list) -> float:
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(anillo, anillo[1:]))) / 2


def _sin_islitas(g: dict, minima: float = ISLA_MINIMA) -> dict:
    """Deja la parte mayor y las que superan `minima` (los huecos de cada parte se conservan)."""
    if g["type"] != "MultiPolygon":
        return g
    partes = sorted(g["coordinates"], key=lambda p: -_area(p[0]))
    quedan = [partes[0]] + [p for p in partes[1:] if _area(p[0]) >= minima]
    return {"type": "Polygon", "coordinates": quedan[0]} if len(quedan) == 1 else \
        {"type": "MultiPolygon", "coordinates": quedan}


def limites_region(cut_reg: str) -> list[dict]:
    simplificar, minima = SUR.get(cut_reg, (SIMPLIFICAR, ISLA_MINIMA))
    r = httpx.get(f"{DPA}/query", headers=UA, timeout=180, params={
        "where": f"CUT_REG='{cut_reg}'", "outFields": "CUT_REG,CUT_COM,COMUNA,REGION", "returnGeometry": "true",
        "outSR": "4326", "maxAllowableOffset": simplificar, "geometryPrecision": 4, "f": "json"})
    r.raise_for_status()
    datos = r.json()
    if datos.get("exceededTransferLimit"):
        raise SystemExit(f"La DPA cortó la respuesta de la región {cut_reg}")
    salida = []
    for f in datos.get("features") or []:
        g, _, _ = geometria(f["geometry"])
        if not g:
            continue
        a = f["attributes"]
        salida.append({"type": "Feature", "geometry": _redondear(_sin_islitas(g, minima)),
                       "properties": {"cut": a["CUT_COM"], "comuna": a["COMUNA"], "cut_reg": a["CUT_REG"],
                                      "region": a["REGION"]}})
    return sorted(salida, key=lambda f: f["properties"]["cut"])


def precargar_limites() -> dict[str, dict[str, str]]:
    """Escribe limites/<región>.geojson y devuelve {cut: {cut_reg, region}} para el índice."""
    (CARPETA / "limites").mkdir(parents=True, exist_ok=True)
    regiones: dict[str, dict[str, str]] = {}
    for cut_reg in REGIONES:
        feats = limites_region(cut_reg)
        ruta = CARPETA / "limites" / f"{cut_reg}.geojson"
        ruta.write_text(json.dumps({"type": "FeatureCollection", "fuente": DPA_FUENTE, "url": DPA,
                                    "consultado": date.today().isoformat(), "features": feats},
                                   ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        nombre = feats[0]["properties"]["region"] if feats else ""
        print(f"  región {cut_reg} {nombre}: {len(feats)} comunas, {ruta.stat().st_size // 1024} KB", flush=True)
        for f in feats:
            regiones[f["properties"]["cut"]] = {"cut_reg": cut_reg, "region": f["properties"]["region"]}
        time.sleep(0.5)
    return regiones


def _regiones_guardadas() -> dict[str, dict[str, str]]:
    regiones = {}
    for ruta in sorted((CARPETA / "limites").glob("*.geojson")):
        for f in json.loads(ruta.read_text(encoding="utf-8"))["features"]:
            p = f["properties"]
            regiones[p["cut"]] = {"cut_reg": p["cut_reg"], "region": p["region"]}
    return regiones


def _r(x, d: int = 2):
    return round(x, d) if isinstance(x, float) else x


def precargar_indice(regiones: dict[str, dict[str, str]]) -> Path:
    calc = indice.calcular()
    if not calc:
        raise SystemExit("Sin data/nacional/: corre scripts/precargar_nacional.py censo delitos areas_verdes retc "
                         "salud escuelas")
    return _escribir_indice(calc, regiones, {f: cercanos.fuente(f) for f in indice.FUENTES})


def actualizar_colegios() -> Path:
    """Recalcula indice.json con la matrícula escolar (data/nacional/escuelas.csv y poblacion_edad_escolar.csv), sin
    volver a bajar las demás bases: toma los valores guardados en indice.json, cambia solo «colegios» y vuelve a
    calcular dimensiones y lugar con hif/zona/indice.py. Necesita scripts/precargar_nacional.py escuelas edad_escolar."""
    matricula = indice.matricula_por_cut()
    if matricula is None:
        raise SystemExit("Faltan escuelas.csv o poblacion_edad_escolar.csv en data/nacional/: corre "
                         "scripts/precargar_nacional.py escuelas edad_escolar")
    guardado = json.loads((CARPETA / "indice.json").read_text(encoding="utf-8"))
    v = {}
    for cut, c in guardado["comunas"].items():
        pob = c.get("poblacion")
        v[cut] = {**c["valores"], "comuna": c["comuna"], "region": c["region"], "poblacion": pob,
                  "areas_verdes_dudoso": c.get("areas_verdes_dudoso", False),
                  "colegios": matricula.get(cut)}
    sin_comuna = sorted(set(matricula) - set(v))
    if sin_comuna:
        print(f"  ⚠ matrícula con un código de comuna que el índice no tiene: {', '.join(sin_comuna)}")
    regiones = {cut: {"cut_reg": c["cut_reg"], "region": c["region"]} for cut, c in guardado["comunas"].items()}
    fuentes = {**guardado.get("fuentes", {}), "escuelas": cercanos.fuente("escuelas"),
               "poblacion_edad_escolar": cercanos.fuente("poblacion_edad_escolar")}
    # Los demás percentiles quedan como se publicaron (se calcularon con los valores sin redondear).
    fijos = {ind: {cut: c["percentiles"].get(ind) for cut, c in guardado["comunas"].items()
                   if c["percentiles"].get(ind) is not None}
             for ind, *_ in indice.INDICADORES if ind != "colegios"}
    return _escribir_indice(indice.calcular_desde(v, fijos), regiones, fuentes)


def _escribir_indice(calc: dict, regiones: dict[str, dict[str, str]], fuentes: dict[str, dict[str, str]]) -> Path:
    comunas = {}
    for cut, r in calc.items():
        v = r["valores"]
        cut = str(cut).zfill(5)  # el Censo escribe «2102»; la DPA, «02102»
        comunas[cut] = {
            "comuna": r["comuna"], **(regiones.get(cut) or {"cut_reg": "", "region": r["region"]}),
            "poblacion": v.get("poblacion"),
            "valores": {ind: _r(v.get(ind)) for ind, *_ in indice.INDICADORES},
            "percentiles": r["percentiles"], "dimensiones": r["dimensiones"], "puntaje": r["puntaje"],
            "lugar": r.get("lugar"), "de": r.get("de"),
            "areas_verdes_dudoso": v.get("areas_verdes_dudoso") or False,
        }
    sin_region = sorted(r["comuna"] for c, r in comunas.items() if not r["cut_reg"])
    salida = {
        "generado": date.today().isoformat(),
        "nota": "Percentil nacional entre las comunas con dato (0 a 100, más es mejor). Calculado con "
                "hif/zona/indice.py (#119) sobre las bases de data/nacional/.",
        "fuentes": fuentes,
        "limites": {"fuente": DPA_FUENTE, "url": DPA},
        "comunas": dict(sorted(comunas.items())),
    }
    ruta = CARPETA / "indice.json"
    ruta.write_text(json.dumps(salida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  indice.json: {len(comunas)} comunas, {ruta.stat().st_size // 1024} KB"
          + (f"; sin límite en la DPA: {', '.join(sin_region)}" if sin_region else ""))
    faltan = [f for f, x in fuentes.items() if not x["fuente"]]
    if faltan:
        print(f"  ⚠ bases sin fuente en data/nacional/fuentes.json: {', '.join(faltan)}")
    return ruta


ICVU_FUENTE = "ICVU 2025 · Índice de Calidad de Vida Urbana (CChC e Instituto de Estudios Urbanos UC)"


def precargar_icvu() -> Path:
    """data/comunas/icvu.json: nivel del ICVU 2015 y 2025 por código CUT, para validar el índice en la página /indice
    sin data/nacional/. Necesita data/nacional/icvu_comunas.csv (scripts/precargar_nacional.py icvu)."""
    import csv
    origen = RAIZ / "data" / "nacional" / "icvu_comunas.csv"
    if not origen.is_file():
        raise SystemExit("Falta data/nacional/icvu_comunas.csv: corre scripts/precargar_nacional.py icvu")
    indice_json = json.loads((CARPETA / "indice.json").read_text(encoding="utf-8"))["comunas"]
    cuts = {cercanos.clave(c["comuna"]): cut for cut, c in indice_json.items()}
    comunas, sin_cut = {}, []
    with origen.open(encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            cut = cuts.get(cercanos.clave(fila["comuna"]))
            if not cut:
                sin_cut.append(fila["comuna"])
                continue
            comunas[cut] = {"comuna": indice_json[cut]["comuna"], "nivel_2015": fila["nivel_2015"] or None,
                            "nivel_2025": fila["nivel_2025"]}
    f = cercanos.fuente("icvu_comunas")
    salida = {"generado": date.today().isoformat(),
              "fuente": {"fuente": ICVU_FUENTE, "url": f["url"], "fecha": f["fecha"],
                         "responsable": "Cámara Chilena de la Construcción e Instituto de Estudios Urbanos UC",
                         "nota": ("Nivel general (alto, medio alto, medio bajo o bajo) de 99 comunas. Es un estudio "
                                  "académico y gremial, no una estadística oficial del Estado.")},
              "niveles": ["Bajo", "Medio bajo", "Medio alto", "Alto"],
              "comunas": dict(sorted(comunas.items()))}
    ruta = CARPETA / "icvu.json"
    ruta.write_text(json.dumps(salida, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"  icvu.json: {len(comunas)} comunas" + (f"; sin código CUT: {', '.join(sin_cut)}" if sin_cut else ""))
    return ruta


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = p.add_mutually_exclusive_group()
    g.add_argument("--solo-indice", action="store_true")
    g.add_argument("--solo-limites", action="store_true")
    g.add_argument("--solo-icvu", action="store_true")
    g.add_argument("--colegios", action="store_true", help="recalcula indice.json solo con la matrícula escolar")
    a = p.parse_args()
    CARPETA.mkdir(parents=True, exist_ok=True)
    if a.solo_icvu:
        precargar_icvu()
        return
    if a.colegios:
        actualizar_colegios()
        return
    regiones = _regiones_guardadas() if a.solo_indice else precargar_limites()
    if not a.solo_limites:
        precargar_indice(regiones)
        if (RAIZ / "data" / "nacional" / "icvu_comunas.csv").is_file():
            precargar_icvu()


if __name__ == "__main__":
    main()
