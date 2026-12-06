"""Capa «seguridad» del globo (#108): la comuna coloreada según su tasa de casos policiales frente a su región.

Lee data/lentes/<slug>/seguridad.json (scripts/precargar_seguridad.py): la serie anual del CEAD (comuna, región y
país, tasa por 100 mil habitantes) y el límite comunal oficial (DPA). Solo el agregado de la comuna: nada de puntos de
delitos. En el Gran Santiago se pintan todas sus comunas precargadas, para comparar. La celda «Casos policiales (CEAD)» del tablero ya está en el peritaje (#119): aquí solo va la capa.
"""
from __future__ import annotations

from typing import Any

from hif.zona import herramientas
from hif.zona import temas
from hif.zona.temas import Zona

# (razón comuna/región desde la que aplica, color, cómo se dice)
CLASES = ((1.10, "#c0392b", "más alta que la de la región"), (0.90, "#e0a526", "parecida a la de la región"),
          (0.0, "#2e86c1", "más baja que la de la región"))


def clase(razon: float) -> tuple[str, str]:
    return next((color, texto) for desde, color, texto in CLASES if razon >= desde)


def _comuna(d: dict[str, Any] | None) -> tuple[dict[str, Any], str, dict[str, Any]] | None:
    """El polígono de una comuna con su color, el color y el último año de la serie; None si falta algo."""
    cead = (d or {}).get("cead") or {}
    geometria = ((d or {}).get("limite") or {}).get("geometry")
    serie = [s for s in cead.get("serie") or [] if s.get("comuna") and s.get("region")]
    if not (geometria and serie and cead.get("fuente") and cead.get("corte")):
        return None
    primero, ultimo = serie[0], serie[-1]
    razon = ultimo["comuna"] / ultimo["region"]
    color, lado = clase(razon)
    diferencia = f"{abs(razon - 1) * 100:.0f} %".replace(".", ",")
    cambio = (ultimo["comuna"] - primero["comuna"]) / primero["comuna"] * 100
    m = herramientas._miles
    detalle = (f"Su región ({d.get('region') or 's/n'}): {m(ultimo['region'])}; país: {m(ultimo['pais'])}. "
               f"La tasa de la comuna es {lado}" + (f" ({diferencia})" if color != CLASES[1][1] else "") + ". "
               f"De {primero['ano']} a {ultimo['ano']} pasó de {m(primero['comuna'])} a {m(ultimo['comuna'])} "
               f"({cambio:+.0f} %). " + (d.get("advertencia") or ""))
    f = herramientas._feature(
        geometria, id=f"seguridad:{d.get('cut')}", nombre=f"{d['comuna']}: {m(ultimo['comuna'])} casos policiales por "
                                                         f"100 mil habitantes en {ultimo['ano']}",
        tipo="seguridad_comuna", estado=None, detalle=detalle, fuente=cead["fuente"], fecha=cead["corte"],
        url=cead["url"], certeza="✔", color=color)
    return f, color, ultimo


def capas(z: Zona) -> list[dict[str, Any]]:
    d = herramientas._leer(z.slug, "seguridad.json") if z.slug else None
    propia = _comuna(d)
    if propia is None:
        return []
    f, color, ultimo = propia
    feats = [f]
    for slug in temas.slugs(z)[1:]:  # en el Gran Santiago, el resto de sus comunas
        otra = _comuna(herramientas._leer(slug, "seguridad.json"))
        if otra and otra[0]["properties"]["id"] not in {x["properties"]["id"] for x in feats}:
            feats.append(otra[0])
    cead = d["cead"]
    base = {"fuente": cead["fuente"], "url": cead["url"], "responsable": cead["responsable"]}
    limite = d["limite"]
    return [herramientas._capa(
        "seguridad", "Casos policiales por comuna (CEAD)", "seguridad_comuna", base, cead["corte"], feats,
        visible=False, certeza="oficial", color=color,
        leyenda=[(c, f"Tasa {t}") for _, c, t in CLASES],
        nota=f"Color: tasa {ultimo['ano']} de cada comuna frente a su región (rojo: más de 10 % sobre; amarillo: ±10 %; "
             f"azul: más de 10 % bajo). Son denuncias y detenciones: lo que no se denuncia no aparece. "
             f"Límite comunal: {limite.get('fuente', 'DPA')}.")]
