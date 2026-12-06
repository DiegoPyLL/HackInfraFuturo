"""Une SEIA (lo que viene / lo prometido) con SMA (el historial) para una comuna y escribe data/lentes/<slug>/.

Certeza de la ubicación (contrato de #33): ✔ = coordenadas de la unidad fiscalizable de la SMA unida por IdSea;
≈ = centroide de la comuna (proyecto sin RCA fiscalizada o sin IdSea en la SMA).
"""
from __future__ import annotations

import json
import statistics
from datetime import date
from pathlib import Path

from hif.lentes import seia, sma



def centroide(unidades: list[dict]) -> tuple[float, float] | None:
    """Mediana de las unidades SMA de la comuna (robusta a unidades mal geocodificadas)."""
    pts = [(u["lat"], u["lon"]) for u in unidades if u["lat"] and u["lon"]]
    if not pts:
        return None
    return statistics.median(p[0] for p in pts), statistics.median(p[1] for p in pts)


def unir(proyectos: list[dict], unidades: list[dict], centro: tuple[float, float] | None) -> dict:
    """GeoJSON: un punto por proyecto SEIA (+ las unidades SMA que no calzan con ningún proyecto)."""
    por_id_sea: dict[str, list[dict]] = {}
    for u in unidades:
        for i in u["instrumentos"]:
            if i["id_sea"]:
                por_id_sea.setdefault(i["id_sea"], []).append(u)

    features, usadas = [], set()
    for p in proyectos:
        ufs = list({u["id"]: u for u in por_id_sea.get(p["id"], [])}.values())
        con_coord = [u for u in ufs if u["lat"] and u["lon"]]
        if con_coord:
            lat, lon, certeza = con_coord[0]["lat"], con_coord[0]["lon"], "✔"
            origen = f"Unidad fiscalizable SMA {con_coord[0]['id']} (IdSea = {p['id']})"
        elif centro:
            (lat, lon), certeza, origen = centro, "≈", "Centroide de la comuna (sin unidad SMA con coordenadas)"
        else:
            continue
        usadas.update(u["id"] for u in ufs)
        sanc = [s | {"unidad": u["nombre"]} for u in ufs for s in u["sancionatorios"]]
        features.append(_punto(lon, lat, {
            "tipo": "proyecto_seia", **{k: v for k, v in p.items() if k != "crudo"},
            "certeza_ubicacion": certeza, "origen_ubicacion": origen,
            "unidades_sma": [u["id"] for u in ufs],
            "sancionatorios": sanc, "multa_total_uta": round(sum(s["multa_uta"] or 0 for s in sanc), 1),
            "fiscalizaciones": sum(u["fiscalizaciones"]["total"] for u in ufs),
        }))
    for u in unidades:
        if u["id"] in usadas or not (u["lat"] and u["lon"]):
            continue
        features.append(_punto(u["lon"], u["lat"], {
            "tipo": "unidad_sma", "id": u["id"], "nombre": u["nombre"], "categoria": u["categoria"],
            "subcategoria": u["subcategoria"], "link": u["link"], "certeza_ubicacion": "✔",
            "origen_ubicacion": "Coordenadas SMA", "sancionatorios": u["sancionatorios"],
            "multa_total_uta": u["multa_total_uta"], "fiscalizaciones": u["fiscalizaciones"]["total"],
        }))
    return {"type": "FeatureCollection", "features": features}


def _punto(lon: float, lat: float, props: dict) -> dict:
    """Feature GeoJSON; lat, lon y certeza también van en las propiedades para que el mapa (#43) los use tal cual."""
    props = {"lat": lat, "lon": lon, "certeza": props["certeza_ubicacion"], **props}
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]}, "properties": props}


def resumen(slug: str, comuna: str, proyectos: list[dict], unidades: list[dict], geo: dict) -> dict:
    feats = [f["properties"] for f in geo["features"] if f["properties"]["tipo"] == "proyecto_seia"]
    estados: dict[str, int] = {}
    for p in proyectos:
        estados[p["estado"] or "?"] = estados.get(p["estado"] or "?", 0) + 1
    proyectos_por_uf: dict[str, list[dict]] = {}
    for f in feats:
        for uid in f["unidades_sma"]:
            proyectos_por_uf.setdefault(uid, []).append(f)
    return {
        "lente": slug, "comuna": comuna, "generado": date.today().isoformat(),
        "seia": {"proyectos": len(proyectos), "por_estado": dict(sorted(estados.items(), key=lambda x: -x[1])),
                 "en_calificacion": sum(1 for p in proyectos if (p["estado"] or "").lower().startswith("en ")),
                 "ubicados_✔": sum(1 for f in feats if f["certeza_ubicacion"] == "✔"),
                 "ubicados_≈": sum(1 for f in feats if f["certeza_ubicacion"] == "≈")},
        "sma": {"unidades": len(unidades), "sancionatorios": sum(len(u["sancionatorios"]) for u in unidades),
                "fiscalizaciones": sum(u["fiscalizaciones"]["total"] for u in unidades),
                "multa_total_uta": round(sum(u["multa_total_uta"] for u in unidades), 1)},
        # «Promesa vs. historial»: cada unidad SMA con sancionatorios, sus RCA y los proyectos SEIA que la crearon
        "promesa_vs_historial": [{
            "unidad": u["nombre"], "id_sma": u["id"], "categoria": u["categoria"], "subcategoria": u["subcategoria"],
            "lat": u["lat"], "lon": u["lon"], "link_sma": u["link"], "multa_total_uta": u["multa_total_uta"],
            "fiscalizaciones": u["fiscalizaciones"]["total"],
            "rca": [{"descripcion": i["descripcion"], "id_seia": i["id_sea"], "link": i["link"]}
                    for i in u["instrumentos"] if i["sigla"] == "RCA"],
            "proyectos_seia": [{"nombre": f["nombre"], "id_seia": f["id"], "estado": f["estado"], "titular": f["titular"],
                                "link": f["link"]} for f in proyectos_por_uf.get(u["id"], [])],
            "sancionatorios": [{k: s[k] for k in ("expediente", "tipo", "estado", "inicio", "pdc", "multa_uta", "link")}
                               for s in u["sancionatorios"]],
        } for u in unidades if u["sancionatorios"]],
    }


def escribir(destino: Path, slug: str, comuna: str, crudos_seia: list[dict], rutas_sma: dict[str, Path],
             centro: tuple[float, float] | None = None) -> dict:
    proyectos = [seia.normalizar(f) for f in crudos_seia]
    uf = sma.leer_csv(rutas_sma["UF_Instrumentos"], comuna)
    sanc = sma.leer_csv(rutas_sma["Sancionatorios"], comuna)
    fisc = sma.leer_csv(rutas_sma["Fiscalizaciones"], comuna)
    unidades = sma.unidades(uf, sanc, fisc)
    centro = centro or centroide(unidades)
    geo = unir(proyectos, unidades, centro)
    res = resumen(slug, comuna, proyectos, unidades, geo)
    res["centroide"] = list(centro) if centro else None

    destino.mkdir(parents=True, exist_ok=True)
    hoy = date.today().isoformat()
    archivos = {
        "seia_proyectos.json": [{k: v for k, v in pr.items() if k != "crudo"} for pr in proyectos],
        "sma_unidades.json": unidades,
        "proyectos.geojson": geo,
        "resumen.json": res,
        "fuentes.json": [
            {"id": "seia", "nombre": seia.FUENTE, "leido": hoy, "registros": len(proyectos)},
            {"id": "sma", "nombre": sma.FUENTE, "leido": hoy,
             "registros": {"UF_Instrumentos": len(uf), "Sancionatorios": len(sanc), "Fiscalizaciones": len(fisc)}},
        ],
    }
    for nombre, datos in archivos.items():
        (destino / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    return res
