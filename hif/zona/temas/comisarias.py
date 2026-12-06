"""Capa «comisarias» del globo (#109): cuarteles de Carabineros y de la PDI de la lente.

Lee data/lentes/<slug>/comisarias.geojson (scripts/precargar_comisarias.py), que trae la fuente de cada institución:

- Carabineros: copia de terceros de la capa oficial de cuarteles, la misma con que la celda «Carabineros cercanos»
  del tablero calcula el más cercano (≈).
- PDI: directorio oficial del CEAD con coordenadas (✔).

Cada punto dice a cuántos km está del lugar consultado (en línea recta). La capa no se corta por radio y, en el Gran
Santiago, junta los cuarteles de todas sus comunas precargadas (`temas.features_grupo`). La celda del tablero ya está en el peritaje (#119): aquí solo va la capa.
"""
from __future__ import annotations

from typing import Any

from hif.zona import herramientas
from hif.zona.recolectar import distancia_m
from hif.zona import temas
from hif.zona.temas import Zona

COLOR = {"carabineros": "#1b7a3d", "pdi": "#1f4e9c"}  # verde Carabineros, azul PDI
BASE = {"fuente": "Carabineros de Chile (cuarteles) y CEAD (unidades de la PDI)",
        "url": "https://cead.minsegpublica.gob.cl/localizacion-de-servicios-de-seguridad/",
        "responsable": "Carabineros de Chile y Subsecretaría de Prevención del Delito"}


def _km(n: float) -> str:
    return f"{n:.1f}".replace(".", ",")


def capas(z: Zona) -> list[dict[str, Any]]:
    # la comuna y, en el Gran Santiago, toda la ciudad. El `id` de cada archivo es su número de fila (no sirve entre
    # comunas): el mismo cuartel es el mismo nombre en el mismo punto
    todas = temas.features_grupo(z, "comisarias.geojson", clave=lambda f: (f["properties"]["nombre"],
                                                                           *f["geometry"]["coordinates"]))
    if not todas:
        return []
    datos = herramientas._leer(z.slug, "comisarias.geojson") or todas[0][1]
    fuentes = datos["fuentes"]
    con_punto = z.lat is not None and z.lon is not None
    puntos = []
    for slug, _, f in todas:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"]
        inst = "pdi" if "PDI" in p["institucion"] else "carabineros"
        puntos.append((distancia_m(z.lat, z.lon, lat, lon) if con_punto else None, inst, f, slug))
    feats = []
    for d, inst, f, slug in sorted(puntos, key=lambda x: (x[0] is None, x[0] or 0)):
        p = f["properties"]
        fuente = fuentes[inst]
        lugar = (f"a {_km(d / 1000)} km del lugar consultado" if d is not None
                 else "en la comuna" if p.get("en_comuna") and slug == z.slug else "")
        detalle = " · ".join(x for x in (
            p["tipo_unidad"], p["institucion"], p.get("direccion"), lugar,
            "Unidades: " + "; ".join(p["unidades"]) if len(p.get("unidades") or []) > 1 else "") if x)
        feats.append(herramientas._feature(
            f["geometry"], id=f"comisarias:{f['id']}" if slug == z.slug else f"comisarias:{slug}:{f['id']}",
            nombre=p["nombre"], tipo="comisaria", estado=None,
            detalle=detalle, institucion=p["institucion"], distancia_km=round(d / 1000, 1) if d is not None else None,
            fuente=fuente["fuente"], fecha=fuente.get("corte") or fuente["consultado"], url=fuente["url"],
            certeza=p["certeza"], color=COLOR[inst]))
    if not feats:
        return []
    return [herramientas._capa(
        "comisarias", "Comisarías y cuarteles de la PDI", "comisaria", BASE, datos.get("consultado", ""), feats,
        visible=False, certeza="aproximado", color=COLOR["carabineros"],
        leyenda=[(COLOR[i], t) for i, t in (("carabineros", "Carabineros"), ("pdi", "PDI"))
                 if any(f["properties"]["color"] == COLOR[i] for f in feats)],
        nota="Verde: Carabineros (copia de terceros de la capa oficial, ubicación ≈). Azul: PDI (directorio oficial "
             "del CEAD ✔). Distancias en línea recta. Emergencias: 133 Carabineros, 134 PDI.")]
