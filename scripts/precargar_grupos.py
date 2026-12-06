"""Une las capas de polígonos de las comunas de una ciudad en un solo archivo por capa (data/grupos/<grupo>/).

    uv run --with shapely python scripts/precargar_grupos.py            # gran-santiago

Las precargas recortan cada capa a su comuna (cobertura móvil: al límite comunal; territorio sanitario: a la caja de
la lente). Para dibujar la ciudad entera no basta con juntarlas: los trozos dejan costuras y las cajas se superponen
(el mismo territorio se pinta dos veces, más oscuro). Aquí se unen con shapely, sin red, desde lo ya precargado:

- cobertura_movil.geojson: un polígono por operador y tecnología para toda la ciudad, con el % de la ciudad cubierto.
- territorio_sanitario.geojson: un polígono por territorio de la SISS (misma id), con sus propiedades.

Los puntos (plazas, comisarías, salud, agua, plantas) no necesitan esto: `temas.features_grupo` los junta al vuelo.
`shapely` solo se usa aquí (`uv run --with shapely`), igual que en precargar_cobertura.py, para no sumarlo a uv.lock.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from shapely.geometry import mapping, shape
from shapely.ops import unary_union

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from hif.zona import lentes  # noqa: E402
from hif.zona.temas import GRUPO_GRAN_SANTIAGO, _gran_santiago  # noqa: E402

SIMPLIFICAR = 0.0003  # ~30 m, lo mismo que el territorio sanitario por comuna
GRUPOS = {GRUPO_GRAN_SANTIAGO: ("Gran Santiago", _gran_santiago)}


def leer(slug: str, archivo: str) -> dict | None:
    ruta = lentes.DATOS / slug / archivo
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else None


def limpia(geometrias: list):
    """La unión de las geometrías, válida y simplificada."""
    return unary_union([g.buffer(0) for g in geometrias]).simplify(SIMPLIFICAR, preserve_topology=True)


def redondear(geo: dict, decimales: int = 5) -> dict:
    def r(c):
        return [round(c[0], decimales), round(c[1], decimales)] if isinstance(c[0], float) else [r(x) for x in c]
    return {"type": geo["type"], "coordinates": r(geo["coordinates"])}


def cobertura(nombre: str, slugs: list[str]) -> dict | None:
    piezas: dict[tuple[str, str], list] = {}
    limites, base, comunas = [], None, []
    for s in slugs:
        d = leer(s, "cobertura_movil.geojson")
        if not d:
            continue
        base = base or d
        comunas.append(d.get("comuna") or s)
        if d.get("limite"):
            limites.append(shape(d["limite"]))
        for f in d.get("features") or []:
            p = f.get("properties") or {}
            piezas.setdefault((p.get("operador"), p.get("tecnologia")), []).append((shape(f["geometry"]), p))
    if not base:
        return None
    ciudad = unary_union([g.buffer(0) for g in limites]) if limites else None
    feats = []
    for (op, tec), lista in sorted(piezas.items()):
        union = limpia([g for g, _ in lista])
        if union.is_empty:
            continue
        pct = round(100 * union.area / ciudad.area, 1) if ciudad is not None and ciudad.area else None
        p0 = lista[0][1]
        feats.append({"type": "Feature", "geometry": redondear(mapping(union)),
                      "properties": {"operador": op, "tecnologia": tec, "pct_comuna": pct,
                                     "publicado": p0.get("publicado"), "servicio": p0.get("servicio")}})
    salida = {k: v for k, v in base.items() if k not in ("features", "limite", "centro", "resumen", "cut")}
    salida.update({"type": "FeatureCollection", "comuna": nombre, "comunas": comunas, "generado": date.today().isoformat(),
                   "metodo": (base.get("metodo") or "") + f" Unidas las {len(comunas)} comunas precargadas de {nombre} "
                             f"(scripts/precargar_grupos.py); el % es del área de esas comunas juntas.",
                   "features": feats})
    if ciudad is not None:
        salida["limite"] = redondear(mapping(ciudad.simplify(SIMPLIFICAR, preserve_topology=True)))
    return salida


def territorio(nombre: str, slugs: list[str]) -> dict | None:
    piezas: dict[str, list] = {}
    base, cajas = None, []
    for s in slugs:
        d = leer(s, "territorio_sanitario.geojson")
        if not d:
            continue
        base = base or d
        if (d.get("metadatos") or {}).get("caja"):
            cajas.append(d["metadatos"]["caja"])
        for f in d.get("features") or []:
            if f.get("geometry"):
                piezas.setdefault(f["properties"]["id"], []).append((shape(f["geometry"]), f["properties"]))
    if not base:
        return None
    feats = []
    for id_, lista in piezas.items():
        union = limpia([g for g, _ in lista])
        if not union.is_empty:
            feats.append({"type": "Feature", "geometry": redondear(mapping(union)), "properties": lista[0][1]})
    meta = dict(base.get("metadatos") or {})
    meta.update({"slug": GRUPO_GRAN_SANTIAGO, "generado": date.today().isoformat(),
                 "caja": [min(c[0] for c in cajas), min(c[1] for c in cajas), max(c[2] for c in cajas),
                          max(c[3] for c in cajas)] if cajas else meta.get("caja"),
                 "union": f"Unidos los territorios de las {len(slugs)} comunas precargadas de {nombre} "
                          f"(scripts/precargar_grupos.py)."})
    return {"type": "FeatureCollection", "metadatos": meta, "features": feats}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("grupos", nargs="*", default=list(GRUPOS))
    args = ap.parse_args()
    for g in args.grupos:
        nombre, lista = GRUPOS[g]
        slugs = [s for s in lista() if (lentes.DATOS / s).is_dir()]
        carpeta = lentes.DATOS.parent / "grupos" / g
        carpeta.mkdir(parents=True, exist_ok=True)
        for archivo, armar in (("cobertura_movil.geojson", cobertura), ("territorio_sanitario.geojson", territorio)):
            datos = armar(nombre, slugs)
            if datos is None:
                print(f"{g}: sin {archivo} en ninguna comuna")
                continue
            ruta = carpeta / archivo
            ruta.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            print(f"{g}: {archivo} · {len(datos['features'])} polígonos · {ruta.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
