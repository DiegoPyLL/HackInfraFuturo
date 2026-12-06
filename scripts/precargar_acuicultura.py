"""Precarga las capas de acuicultura de una comuna costera para la lente «Mar» de Lo que viene (issue #36).

    python scripts/precargar_acuicultura.py calbuco --comuna CALBUCO --sma-dir RUTA/A/CSV_SMA

Lee el geoportal público de SUBPESCA (ArcGIS REST, sin clave) y guarda en data/lentes/<slug>/:

- concesiones_acuicultura.geojson: concesiones otorgadas (todas las especies; `salmonidos` marca las de salmón)
- solicitudes_acuicultura.geojson: solicitudes de concesión en trámite («lo que viene»)
- ecmpo.geojson: espacios costeros marinos de pueblos originarios (Ley 20.249) en el área
- areas_marinas_protegidas.geojson y caletas.geojson: en el área de la comuna
- fuentes_acuicultura.json: de dónde sale cada capa, con fecha y organismo

Cada feature lleva `lat`, `lon` (punto representativo) y `certeza` (✔ dato oficial, ≈ aproximado), para que el
mapa la dibuje directo. Con `--sma-dir` (carpeta con Sancionatorios.csv y Fiscalizaciones.csv de los datos
abiertos de la SMA, ver issue #42) cruza cada centro con la SMA por su código: SUBPESCA lo llama
N_CODIGOCENTRO y la SMA lo pone en el nombre de la unidad («CES PUNTA REDONDA (RNA 102833)»).

No escribe fuentes.json ni proyectos.geojson: esos los genera el ETL común de SEIA y SMA (scripts/precargar_lente.py).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")

GEOPORTAL = "https://geoportal.subpesca.cl/server/rest/services/IDE_PUBLICO"
UA = {"User-Agent": "Mozilla/5.0 (HackInfraFuturo lo-que-viene)"}
SNIFA_FICHA = "https://snifa.sma.gob.cl/Sancionatorio/Ficha/{}"

# (archivo, servicio, capa, filtro, descripción). filtro: "comuna" usa el campo COMUNA; "area" usa el rectángulo
# que cubre las concesiones de la comuna, con margen, porque esas capas no traen la comuna como texto.
CAPAS = [
    ("concesiones_acuicultura", "SRMPUB_ACUICULTURA", 1, "comuna", "Concesiones de acuicultura otorgadas, por tipo de cultivo"),
    ("solicitudes_acuicultura", "SRMPUB_ACUICULTURA", 2, "comuna", "Solicitudes de concesión de acuicultura en trámite"),
    ("ecmpo", "SRMPUB_ACUIECMPO", 0, "area", "Espacios costeros marinos de pueblos originarios (ECMPO, Ley 20.249)"),
    ("areas_marinas_protegidas", "SRMPUB_AMARINAS_PROT", 0, "area", "Áreas marinas protegidas"),
    ("caletas", "SRMPUB_CALETAS_PESQUERAS", 0, "area", "Caletas pesqueras artesanales"),
]
MARGEN_GRADOS = 0.08  # ~9 km alrededor de las concesiones de la comuna
RNA = re.compile(r"RNA\s*N?°?\s*(\d{5,9})", re.IGNORECASE)


def consultar(cliente: httpx.Client, servicio: str, capa: int, **params) -> dict:
    url = f"{GEOPORTAL}/{servicio}/MapServer/{capa}/query"
    base = {"outFields": "*", "returnGeometry": "true", "outSR": "4326", "f": "json"}
    r = cliente.get(url, params={**base, **params})
    r.raise_for_status()
    datos = r.json()
    if "error" in datos:
        raise RuntimeError(f"{servicio}/{capa}: {datos['error']}")
    if datos.get("exceededTransferLimit"):
        print(f"  ⚠ {servicio}/{capa}: el servicio cortó la respuesta (más de maxRecordCount)")
    return datos


def limpiar(atributos: dict) -> dict:
    """Quita el prefijo de tabla de cada campo y pasa las fechas en milisegundos a AAAA-MM-DD."""
    salida = {}
    for clave, valor in atributos.items():
        nombre = clave.rsplit(".", 1)[-1]
        if nombre.upper().startswith("SHAPE") or nombre == "OBJECTID":
            continue
        if nombre.upper().startswith("F_") and isinstance(valor, (int, float)) and valor > 10**10:
            valor = datetime.fromtimestamp(valor / 1000, tz=timezone.utc).date().isoformat()
        salida[nombre] = valor.strip() if isinstance(valor, str) else valor
    return salida


def _area(anillo: list) -> float:
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(anillo, anillo[1:]))


def geometria(esri: dict) -> tuple[dict | None, float | None, float | None]:
    """Geometría ArcGIS ▶ (GeoJSON, lat, lon). En los polígonos, los anillos horarios son exteriores (convención Esri)."""
    if not esri:
        return None, None, None
    if "x" in esri:
        return {"type": "Point", "coordinates": [esri["x"], esri["y"]]}, esri["y"], esri["x"]
    poligonos: list[list] = []
    for anillo in esri.get("rings", []):
        if _area(anillo) <= 0 or not poligonos:  # horario (o el primero): nuevo polígono
            poligonos.append([anillo[::-1]])     # GeoJSON (RFC 7946) quiere el exterior antihorario
        else:
            poligonos[-1].append(anillo[::-1])
    if not poligonos:
        return None, None, None
    exterior = poligonos[0][0]
    lon = sum(p[0] for p in exterior) / len(exterior)
    lat = sum(p[1] for p in exterior) / len(exterior)
    if len(poligonos) == 1:
        return {"type": "Polygon", "coordinates": poligonos[0]}, lat, lon
    return {"type": "MultiPolygon", "coordinates": poligonos}, lat, lon


def es_salmonido(p: dict) -> bool:
    texto = f"{p.get('T_GRUPOESPECIE', '')} {p.get('ESPECIES', '')}".upper()
    return any(s in texto for s in ("SALM", "TRUCHA", "COHO"))


def leer_sma(carpeta: Path) -> tuple[dict[str, list], dict[str, int]]:
    """Códigos de centro ▶ procedimientos sancionatorios y número de fiscalizaciones, desde los CSV de la SMA."""
    sanciones: dict[str, list] = {}
    fiscalizaciones: dict[str, int] = {}
    with open(carpeta / "Sancionatorios.csv", encoding="latin-1", newline="") as f:
        for fila in csv.DictReader(f, delimiter=";"):
            for codigo in RNA.findall(fila["Nombre"]):
                multa = fila.get("MultaTotalUTA") or ""
                sanciones.setdefault(codigo, []).append({
                    "expediente": fila["Expediente"],
                    "estado": fila["ProcesoSancionEstado"],
                    "inicio": fila["FechaInicio"],
                    "multa_uta": float(multa) if multa else None,
                    "unidad": fila["Nombre"],
                    "url": fila["LinkSNIFA"].strip() or SNIFA_FICHA.format(fila["ProcesoSancionId"]),
                })
    with open(carpeta / "Fiscalizaciones.csv", encoding="latin-1", newline="") as f:
        for fila in csv.DictReader(f, delimiter=";"):
            for codigo in RNA.findall(fila["Nombre"]):
                fiscalizaciones[codigo] = fiscalizaciones.get(codigo, 0) + 1
    return sanciones, fiscalizaciones


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", help="carpeta de salida en data/lentes/ (por ejemplo, calbuco)")
    ap.add_argument("--comuna", required=True, help="nombre de la comuna como lo escribe SUBPESCA (CALBUCO)")
    ap.add_argument("--sma-dir", type=Path, help="carpeta con Sancionatorios.csv y Fiscalizaciones.csv de la SMA")
    args = ap.parse_args()

    salida = RAIZ / "data" / "lentes" / args.slug
    salida.mkdir(parents=True, exist_ok=True)
    hoy = date.today().isoformat()
    comuna = args.comuna.upper().replace("'", "''")
    sanciones, fiscalizaciones = leer_sma(args.sma_dir) if args.sma_dir else ({}, {})

    with httpx.Client(headers=UA, timeout=90, follow_redirects=True) as cliente:
        r = cliente.get(f"{GEOPORTAL}/SRMPUB_ACUICULTURA/MapServer/1/query",
                        params={"where": f"COMUNA='{comuna}'", "returnExtentOnly": "true", "outSR": "4326", "f": "json"})
        r.raise_for_status()
        e = r.json().get("extent") or {}
        if "xmin" not in e:
            sys.exit(f"SUBPESCA no tiene concesiones con COMUNA='{comuna}'. Revisa cómo escribe el nombre.")
        area = ",".join(str(v) for v in (e["xmin"] - MARGEN_GRADOS, e["ymin"] - MARGEN_GRADOS,
                                          e["xmax"] + MARGEN_GRADOS, e["ymax"] + MARGEN_GRADOS))

        fuentes = []
        for archivo, servicio, capa, filtro, descripcion in CAPAS:
            if filtro == "comuna":
                params = {"where": f"COMUNA='{comuna}'"}
            else:
                params = {"where": "1=1", "geometry": area, "geometryType": "esriGeometryEnvelope",
                          "inSR": "4326", "spatialRel": "esriSpatialRelIntersects"}
            datos = consultar(cliente, servicio, capa, **params)
            features = []
            for f in datos.get("features", []):
                props = limpiar(f.get("attributes", {}))
                geo, lat, lon = geometria(f.get("geometry"))
                props.update({"lat": lat, "lon": lon, "certeza": "✔", "capa": archivo,
                              "fuente": "SUBPESCA, geoportal IDE", "organismo": "SUBPESCA", "fecha_consulta": hoy})
                if archivo.endswith("_acuicultura"):
                    props["salmonidos"] = es_salmonido(props)
                    props["estado_lente"] = "en_tramite" if archivo.startswith("solicitudes") else "otorgada"
                    codigo = str(props.get("N_CODIGOCENTRO") or "").split(".")[0]
                    if codigo and args.sma_dir:
                        props["sma_sancionatorios"] = sanciones.get(codigo, [])
                        props["sma_fiscalizaciones"] = fiscalizaciones.get(codigo, 0)
                features.append({"type": "Feature", "geometry": geo, "properties": props})
            (salida / f"{archivo}.geojson").write_text(
                json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False), encoding="utf-8")
            fuentes.append({
                "capa": archivo, "descripcion": descripcion, "organismo": "SUBPESCA",
                "servicio": f"{GEOPORTAL}/{servicio}/MapServer/{capa}",
                "filtro": params["where"] if filtro == "comuna" else f"rectángulo {area} (WGS84)",
                "registros": len(features), "fecha_consulta": hoy,
            })
            if not features:
                fuentes[-1]["nota"] = "Sin registros de esta capa en el área: la ficha dice «sin dato» (?), no «no hay»."
            print(f"  {archivo}: {len(features)}")

    if args.sma_dir:
        fuentes.append({"capa": "cruce SMA", "descripcion": "Sancionatorios y fiscalizaciones por código de centro (RNA)",
                        "organismo": "Superintendencia del Medio Ambiente (SNIFA, datos abiertos)",
                        "servicio": "https://snifa.sma.gob.cl/DatosAbiertos", "fecha_consulta": hoy})
    (salida / "fuentes_acuicultura.json").write_text(json.dumps(fuentes, ensure_ascii=False, indent=2), encoding="utf-8")
    resumen(salida)


def resumen(salida: Path) -> None:
    conc = json.loads((salida / "concesiones_acuicultura.geojson").read_text(encoding="utf-8"))["features"]
    sol = json.loads((salida / "solicitudes_acuicultura.geojson").read_text(encoding="utf-8"))["features"]
    salmon = [f for f in conc if f["properties"]["salmonidos"]]
    con_sancion = [f for f in conc if f["properties"].get("sma_sancionatorios")]
    print(f"\n{salida.relative_to(RAIZ)}: {len(conc)} concesiones ({len(salmon)} de salmónidos), "
          f"{len(sol)} solicitudes en trámite ({sum(f['properties']['salmonidos'] for f in sol)} de salmónidos)")
    if con_sancion:
        print(f"Concesiones con procedimientos sancionatorios de la SMA: {len(con_sancion)}")
        for f in sorted(con_sancion, key=lambda f: -sum(s["multa_uta"] or 0 for s in f["properties"]["sma_sancionatorios"])):
            p = f["properties"]
            multa = sum(s["multa_uta"] or 0 for s in p["sma_sancionatorios"])
            exp = ", ".join(s["expediente"] for s in p["sma_sancionatorios"])
            print(f"  RNA {p['N_CODIGOCENTRO']} · {p.get('TITULAR')} · {exp} · {multa:,.0f} UTA")


if __name__ == "__main__":
    main()
