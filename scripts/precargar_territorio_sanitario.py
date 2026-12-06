"""Precarga el territorio operacional de las sanitarias (SISS) alrededor de una o más lentes (#107).

    uv run python scripts/precargar_territorio_sanitario.py estacion-central mejillones calbuco colina

Pide a la capa «Territorios Operacionales 2026» de la SISS (la misma que consulta en vivo hif/zona/peritaje.agua())
los polígonos que tocan la caja de la lente (la de base.geojson, o ±0,2° del centro), los simplifica (~30 m) y los
recorta a la caja. A cada uno le suma la cobertura de agua potable, alcantarillado y tratamiento de su localidad
del Informe de Coberturas Sanitarias 2024 de la SISS (planilla .xlsx, en data/cache/). Escribe
data/lentes/<slug>/territorio_sanitario.geojson con sus metadatos de fuente.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.http import USER_AGENT  # noqa: E402
from hif.lentes import calidad_agua as ca  # noqa: E402
from hif.lentes.censo import hojas  # noqa: E402
from hif.lentes.sma import normalizar  # noqa: E402
from hif.zona import peritaje  # noqa: E402
from hif.zona import recolectar as rc  # noqa: E402

COBERTURAS = "https://www.siss.gob.cl/589/articles-23520_recurso_2.xlsx"
COBERTURAS_PAGINA = "https://www.siss.gob.cl/589/w3-article-23520.html"
HOJAS = {"ap": "COB AP localidad", "alc": "COB AlC localidad", "tas": "COB TAS localidad"}


def recortar(anillo: list[list[float]], caja: tuple[float, ...]) -> list[list[float]]:
    """Sutherland–Hodgman: el anillo recortado al rectángulo (oeste, sur, este, norte)."""
    x0, y0, x1, y1 = caja
    bordes = ((lambda p: p[0] >= x0, lambda a, b: _corte_x(a, b, x0)), (lambda p: p[0] <= x1, lambda a, b: _corte_x(a, b, x1)),
              (lambda p: p[1] >= y0, lambda a, b: _corte_y(a, b, y0)), (lambda p: p[1] <= y1, lambda a, b: _corte_y(a, b, y1)))
    salida = anillo
    for dentro, corte in bordes:
        entrada, salida = salida, []
        for i, p in enumerate(entrada):
            q = entrada[i - 1]
            if dentro(p):
                if not dentro(q):
                    salida.append(corte(q, p))
                salida.append(p)
            elif dentro(q):
                salida.append(corte(q, p))
        if not salida:
            return []
    if salida[0] != salida[-1]:
        salida.append(salida[0])
    return [[round(x, 5), round(y, 5)] for x, y in salida] if len(salida) >= 4 else []


def _corte_x(a, b, x):
    t = (x - a[0]) / (b[0] - a[0])
    return [x, a[1] + t * (b[1] - a[1])]


def _corte_y(a, b, y):
    t = (y - a[1]) / (b[1] - a[1])
    return [a[0] + t * (b[0] - a[0]), y]


def coberturas(cache: Path) -> dict[str, dict]:
    """{localidad normalizada: {ap, alc, tas, clientes_alc, no_conectados_alc}} del informe de coberturas."""
    ruta = cache / "coberturas_siss_2024.xlsx"
    if not ruta.exists() or ruta.stat().st_size == 0:
        cache.mkdir(parents=True, exist_ok=True)
        r = httpx.get(COBERTURAS, headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=120)
        r.raise_for_status()
        ruta.write_bytes(r.content)
    libro = {normalizar(k): v for k, v in hojas(ruta).items()}
    salida: dict[str, dict] = {}
    for clave, hoja in HOJAS.items():
        for f in libro[normalizar(hoja)]:
            if len(f) < 9 or not f[0] or not isinstance(f[3], float) or not f[2]:
                continue
            d = salida.setdefault(normalizar(str(f[2])), {"localidad_siss": str(f[2]), "empresa_siss": str(f[1])})
            def pct(v):
                return round(v, 4) if isinstance(v, float) else None
            if clave == "ap":
                d["cobertura_ap"] = pct(f[10])
            elif clave == "alc":
                d.update(cobertura_alc=pct(f[10]), clientes_alc=int(f[3]), no_conectados_alc=int(f[6] or 0))
            else:
                d["cobertura_tas"] = pct(f[7])
    # sin cobertura de alcantarillado la localidad no informó el año (p. ej. COSSBO): no se usa la fila
    return {k: v for k, v in salida.items() if v.get("cobertura_alc") is not None}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("slugs", nargs="+")
    p.add_argument("--cache", type=Path, default=RAIZ / "data" / "cache" / "territorio_sanitario")
    args = p.parse_args()
    hoy = date.today().isoformat()
    cob = coberturas(args.cache)
    for slug in args.slugs:
        destino = RAIZ / "data" / "lentes" / slug
        resumen = json.loads((destino / "resumen.json").read_text(encoding="utf-8"))
        base = destino / "base.geojson"
        caja = ca.caja_de(json.loads(base.read_text(encoding="utf-8")) if base.is_file() else None,
                          resumen.get("centroide"), 0, puntos=ca.puntos_sma(destino))
        x0, y0, x1, y1 = caja
        datos = rc._get("siss", f"{peritaje.SISS}/query", {
            "geometry": json.dumps({"xmin": x0, "ymin": y0, "xmax": x1, "ymax": y1, "spatialReference": {"wkid": 4326}}),
            "geometryType": "esriGeometryEnvelope", "inSR": 4326, "outSR": 4326, "spatialRel": "esriSpatialRelIntersects",
            "outFields": "LOCALIDAD,EMPRESA,COD_LOC", "returnGeometry": "true", "maxAllowableOffset": 0.0003,
            "geometryPrecision": 5, "f": "json"})
        feats, sin_cobertura = [], []
        for f in datos.get("features") or []:
            a = f["attributes"]
            anillos = [r for r in (recortar(r, caja) for r in (f.get("geometry") or {}).get("rings") or []) if r]
            if not anillos:
                continue
            c = cob.get(normalizar(a["LOCALIDAD"]))
            if not c:
                sin_cobertura.append(a["LOCALIDAD"])
            feats.append({"type": "Feature", "geometry": {"type": "MultiPolygon", "coordinates": [[r] for r in anillos]},
                          "properties": {"id": f"siss:{int(a['COD_LOC'])}", "localidad": a["LOCALIDAD"].title(),
                                         "empresa": a["EMPRESA"].title(), **(c or {})}})
        geo = {"type": "FeatureCollection", "metadatos": {"slug": slug, "caja": list(caja), "generado": hoy, "fuentes": [
            {"id": "siss_territorio", "nombre": "SISS · Territorios operacionales 2026", "url": peritaje.SISS,
             "responsable": "Superintendencia de Servicios Sanitarios (SISS)", "fecha_corte": "2026",
             "fecha_consulta": hoy, "certeza": "≈",
             "nota": "Referencial según la SISS: los límites oficiales están en cada decreto de concesión. Simplificado "
                     "(~30 m) y recortado a la caja de la lente."},
            {"id": "siss_coberturas", "nombre": "SISS · Informe de Coberturas Sanitarias 2024 (planilla por localidad)",
             "url": COBERTURAS_PAGINA, "archivo": COBERTURAS, "responsable": "Superintendencia de Servicios Sanitarios (SISS)",
             "fecha_corte": "2024-12-31", "fecha_consulta": hoy, "certeza": "✔",
             "nota": "Cobertura dentro del territorio operacional (población estimada), no de toda la comuna."}]},
            "features": feats}
        (destino / "territorio_sanitario.geojson").write_text(json.dumps(geo, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{slug}: {len(feats)} territorios operacionales; sin cobertura 2024 en el informe: {sin_cobertura or 'ninguno'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
