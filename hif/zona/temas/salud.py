"""Capa «salud» del globo (#110): hospitales, urgencias, atención primaria (CESFAM, CECOSF, postas) y clínicas.

Lee data/lentes/<slug>/salud.geojson (scripts/precargar_salud.py): el registro oficial de establecimientos del MINSAL
(DEIS), el mismo con que las celdas «Salud cercana» y «Salud en la comuna» del tablero (#119) calculan el más
cercano. La celda ya está en el peritaje: aquí solo va la capa.

Cada punto lleva un color por categoría y dice a cuántos km está del lugar consultado (en línea recta). Con radio,
quedan los de adentro (más 2 km) y siempre el más cercano de cada categoría.
"""
from __future__ import annotations

from typing import Any

from hif.zona import herramientas
from hif.zona.recolectar import distancia_m
from hif.zona.temas import Zona

CATEGORIAS = {  # categoría ▶ (nombre en la leyenda, color)
    "hospital": ("Hospital", "#c62828"),
    "urgencia": ("Urgencia (SAPU, SAR, SUR)", "#ef6c00"),
    "aps": ("Atención primaria (CESFAM, CECOSF, posta)", "#00897b"),
    "clinica": ("Clínica", "#6a1b9a"),
}
MARGEN_M = 2000


def _km(n: float) -> str:
    return f"{n:.1f}".replace(".", ",")


def capas(z: Zona) -> list[dict[str, Any]]:
    datos = herramientas._leer(z.slug, "salud.geojson") if z.slug else None
    if not datos or not datos.get("features"):
        return []
    fuente = datos["fuente"]
    con_punto = z.lat is not None and z.lon is not None
    puntos = []
    for f in datos["features"]:
        lon, lat = f["geometry"]["coordinates"]
        cat = f["properties"]["categoria"]
        if cat in CATEGORIAS:
            puntos.append((distancia_m(z.lat, z.lon, lat, lon) if con_punto else None, cat, f))
    cercanos = {cat: min((x for x in puntos if x[1] == cat), key=lambda x: x[0])[2]["id"]
                for cat in CATEGORIAS if con_punto and any(x[1] == cat for x in puntos)}

    feats = []
    for d, cat, f in sorted(puntos, key=lambda x: (x[0] is None, x[0] or 0)):
        p = f["properties"]
        if z.radio_m and d is not None and d > z.radio_m + MARGEN_M and cercanos.get(cat) != f["id"]:
            continue
        lugar = (f"a {_km(d / 1000)} km del lugar consultado" if d is not None
                 else "en la comuna" if p.get("en_comuna") else f"en {p['comuna']}")
        urgencia = p.get("tipo_urgencia") if p.get("urgencia") and cat != "urgencia" else ""
        detalle = " · ".join(x for x in (p["tipo"], p.get("prestador"), urgencia, p.get("direccion"), lugar) if x)
        feats.append(herramientas._feature(
            f["geometry"], id=f"salud:{f['id']}", nombre=p["nombre"], tipo="salud", estado=None, detalle=detalle,
            categoria=cat, prestador=p.get("prestador"), urgencia=bool(p.get("urgencia")),
            distancia_km=round(d / 1000, 1) if d is not None else None,
            fuente=fuente["fuente"], fecha=fuente.get("corte") or fuente["consultado"], url=fuente["url"],
            certeza="✔", color=CATEGORIAS[cat][1]))
    if not feats:
        return []
    leyenda = ". ".join(f"{nombre}: {color}" for nombre, color in (
        (CATEGORIAS["hospital"][0], "rojo"), (CATEGORIAS["urgencia"][0], "naranjo"),
        (CATEGORIAS["aps"][0], "verde azulado"), (CATEGORIAS["clinica"][0], "morado")))
    return [herramientas._capa(
        "salud", "Hospitales, urgencias y CESFAM", "salud",
        {"fuente": fuente["fuente"], "url": fuente["url"], "responsable": fuente["responsable"]},
        fuente.get("corte") or datos.get("consultado", ""), feats, visible=False, color=CATEGORIAS["hospital"][1],
        nota=f"{leyenda}. Registro oficial del MINSAL (DEIS): no dice si hay horas disponibles ni listas de espera. "
             "Distancias en línea recta. Emergencias: 131 (SAMU).")]
