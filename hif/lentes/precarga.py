"""Une SEIA (lo que viene / lo prometido) con SMA (el historial) para una comuna y escribe data/lentes/<slug>/.

Certeza de la ubicación (contrato de #33): ✔ = coordenadas de la unidad fiscalizable de la SMA unida por IdSea;
≈ = centroide de la comuna (proyecto sin RCA fiscalizada o sin IdSea en la SMA).
"""
from __future__ import annotations

import json
import statistics
from datetime import date
from pathlib import Path

from hif.lentes import censo, dga, relaves, seia, sinca, sma



def centroide(unidades: list[dict]) -> tuple[float, float] | None:
    """Mediana de las unidades SMA de la comuna (robusta a unidades mal geocodificadas)."""
    pts = [(u["lat"], u["lon"]) for u in unidades if u["lat"] and u["lon"]]
    if not pts:
        return None
    return statistics.median(p[0] for p in pts), statistics.median(p[1] for p in pts)


MAX_KM_UNIDAD = 60  # una unidad SMA más lejos del centro de la comuna no ubica al proyecto (oficinas, trazados)


def _cerca(u: dict, centro: tuple[float, float] | None, max_km: float = MAX_KM_UNIDAD) -> bool:
    return bool(u["lat"] and u["lon"]) and (centro is None or
                                            sinca.distancia_km(centro, (u["lat"], u["lon"])) <= max_km)


def unir(proyectos: list[dict], unidades: list[dict], centro: tuple[float, float] | None,
         max_km: float = MAX_KM_UNIDAD) -> dict:
    """GeoJSON: un punto por proyecto SEIA (+ las unidades SMA que no calzan con ningún proyecto)."""
    por_id_sea: dict[str, list[dict]] = {}
    for u in unidades:
        for i in u["instrumentos"]:
            if i["id_sea"]:
                por_id_sea.setdefault(i["id_sea"], []).append(u)

    features, usadas = [], set()
    for p in proyectos:
        ufs = list({u["id"]: u for u in por_id_sea.get(p["id"], [])}.values())
        con_coord = [u for u in ufs if _cerca(u, centro, max_km)]
        lejanas = [u for u in ufs if u["lat"] and u["lon"] and not _cerca(u, centro, max_km)]
        if con_coord:
            lat, lon, certeza = con_coord[0]["lat"], con_coord[0]["lon"], "✔"
            origen = f"Unidad fiscalizable SMA {con_coord[0]['id']} (IdSea = {p['id']})"
        elif centro:
            (lat, lon), certeza = centro, "≈"
            origen = ("Centroide de la comuna (sin unidad SMA con coordenadas)" if not lejanas else
                      f"Centroide de la comuna: su unidad SMA está a "
                      f"{sinca.distancia_km(centro, (lejanas[0]['lat'], lejanas[0]['lon'])):.0f} km, fuera de la comuna")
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
        if _cerca(u, centro, max_km):
            lat, lon, certeza, origen = u["lat"], u["lon"], "✔", "Coordenadas SMA"
        else:  # la SMA la asigna a la comuna, pero sus coordenadas caen lejos: dato dudoso
            (lat, lon), certeza = centro, "≈"
            origen = (f"Centroide de la comuna: las coordenadas SMA caen a "
                      f"{sinca.distancia_km(centro, (u['lat'], u['lon'])):.0f} km")
        features.append(_punto(lon, lat, {
            "tipo": "unidad_sma", "id": u["id"], "nombre": u["nombre"], "categoria": u["categoria"],
            "subcategoria": u["subcategoria"], "link": u["link"], "certeza_ubicacion": certeza,
            "origen_ubicacion": origen, "sancionatorios": u["sancionatorios"],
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
             centro: tuple[float, float] | None = None, max_km: float = MAX_KM_UNIDAD) -> dict:
    proyectos = [seia.normalizar(f) for f in crudos_seia]
    uf = sma.leer_csv(rutas_sma["UF_Instrumentos"], comuna)
    sanc = sma.leer_csv(rutas_sma["Sancionatorios"], comuna)
    fisc = sma.leer_csv(rutas_sma["Fiscalizaciones"], comuna)
    unidades = sma.unidades(uf, sanc, fisc)
    centro = centro or centroide(unidades)
    geo = unir(proyectos, unidades, centro, max_km)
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


def agregar(destino: Path, fuente_id: str, fuente: str, archivo: str, datos, clave_resumen: str, resumen,
            registros=None) -> None:
    """Guarda `archivo`, suma `resumen` a resumen.json[clave_resumen] y la fuente a fuentes.json (reemplaza si existía)."""
    (destino / archivo).write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    ruta_res, ruta_fuentes = destino / "resumen.json", destino / "fuentes.json"
    res = json.loads(ruta_res.read_text(encoding="utf-8"))
    res[clave_resumen] = resumen
    ruta_res.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    fuentes = [f for f in json.loads(ruta_fuentes.read_text(encoding="utf-8")) if f["id"] != fuente_id]
    fuentes.append({"id": fuente_id, "nombre": fuente, "leido": date.today().isoformat(), "archivo": archivo,
                    "registros": registros})
    ruta_fuentes.write_text(json.dumps(fuentes, ensure_ascii=False, indent=1), encoding="utf-8")


def escribir_aire(destino: Path, aire: dict) -> dict:
    """aire.json (SINCA) + resumen["aire"] + fuente."""
    r = sinca.resumen_aire(aire)
    agregar(destino, "sinca", sinca.FUENTE, "aire.json", aire, "aire", r,
            {e["nombre"]: e["url"] for e in aire["estaciones"]})
    return r


def escribir_censo(destino: Path, tablas: dict) -> dict:
    """censo.json (INE, tabulados del Censo 2024) + resumen["censo"] + fuente."""
    r = censo.resumen(tablas)
    agregar(destino, "censo2024", censo.FUENTE, "censo.json", tablas, "censo", r, list(tablas))
    return r


def escribir_relaves(destino: Path, datos: dict) -> dict:
    """relaves.json (SERNAGEOMIN) + resumen["relaves"] + fuente, y los depósitos como puntos en proyectos.geojson."""
    r = {"en_comuna": datos["en_comuna"], "cercanos": len(datos["depositos"]) - datos["en_comuna"],
         "radio_km": datos["radio_km"], "por_estado": datos["por_estado"],
         "depositos": [{k: d[k] for k in ("instalacion", "empresa", "tipo_deposito", "estado", "comuna", "en_comuna",
                                          "tonelaje_autorizado_t")} for d in datos["depositos"]]}
    agregar(destino, "relaves", relaves.FUENTE, "relaves.json", datos, "relaves", r, len(datos["depositos"]))
    ruta_geo = destino / "proyectos.geojson"
    geo = json.loads(ruta_geo.read_text(encoding="utf-8"))
    # Fuera los depósitos de una lectura anterior (también los de antes del arreglo, cuyo «tipo» era el del catastro)
    geo["features"] = [f for f in geo["features"] if f["properties"]["tipo"] != "deposito_relaves"
                       and not str(f["properties"].get("origen_ubicacion", "")).startswith("Catastro de relaves")]
    for d in datos["depositos"]:
        if d["lat"] and d["lon"]:
            geo["features"].append(_punto(d["lon"], d["lat"], {
                "nombre": d["instalacion"], **{k: v for k, v in d.items() if k not in ("lat", "lon", "certeza")},
                "tipo": "deposito_relaves",  # después del resto: no lo pisa el tipo de depósito del catastro
                "certeza_ubicacion": "✔", "origen_ubicacion": "Catastro de relaves 2026 (WGS84)"}))
    ruta_geo.write_text(json.dumps(geo, ensure_ascii=False, indent=1), encoding="utf-8")
    return r


def escribir_agua(destino: Path, derechos: list[dict]) -> dict:
    """agua.json (DGA) + resumen["agua"] (con las desaladoras del SEIA) + fuente."""
    proyectos = json.loads((destino / "seia_proyectos.json").read_text(encoding="utf-8"))
    r = dga.resumen(derechos, proyectos)
    agregar(destino, "dga", dga.FUENTE, "agua.json", derechos, "agua", r, len(derechos))
    return r


def escribir_data_centers(destino: Path, comuna: str, dir_dga: Path, hoy: date | None = None,
                          leer_rca=None) -> dict | None:
    """data_centers.json (#79) + resumen["data_centers"] + fuentes (decretos de escasez DGA y DS 38/2011).

    None si el SEIA no registra data centers en la comuna (no escribe nada). `leer_rca(expediente)` trae la RCA
    desde la ficha del SEIA (por defecto, en línea); los decretos de escasez se bajan una vez a `dir_dga`.
    """
    from hif.lentes import datacenters
    geo = json.loads((destino / "proyectos.geojson").read_text(encoding="utf-8"))
    unidades = json.loads((destino / "sma_unidades.json").read_text(encoding="utf-8"))
    lista = datacenters.proyectos(geo, unidades)
    if not lista:
        return None
    leer_rca = leer_rca or datacenters.rca_de_ficha
    for p in lista:
        p["rca_seia"] = leer_rca(p["id"]) if p["estado"] == "Aprobado" else None
    try:
        esc = datacenters.escasez(datacenters.filas_escasez(datacenters.descargar_escasez(dir_dga)), comuna,
                                  hoy or date.today())
    except Exception:  # noqa: BLE001 — sin la planilla, el decreto queda en no_sabemos
        esc = None
    res = json.loads((destino / "resumen.json").read_text(encoding="utf-8"))
    dc = datacenters.resumen(comuna, lista, res.get("agua"), esc)
    r = {k: dc[k] for k in ("aprobados", "con_unidad_sma")} | {
        "proyectos": len(lista), "en_calificacion": len(dc["en_calificacion"]),
        "escasez_vigente": esc["vigente"] if esc else None, "decretos_escasez": len(esc["decretos"]) if esc else None,
        "periodo_escasez": esc["periodo"] if esc else ""}
    agregar(destino, "data_centers", "SEIA · data centers de la comuna, con RCA de cada ficha "
            "(https://seia.sea.gob.cl/busqueda/buscarProyecto.php)", "data_centers.json", dc, "data_centers", r,
            len(lista))
    if esc:
        agregar(destino, "dga_escasez", datacenters.FUENTE_ESCASEZ, "data_centers.json", dc, "data_centers", r,
                len(esc["decretos"]))
    agregar(destino, "ds38", f"Ley Chile · {datacenters.RUIDO['norma']} ({datacenters.RUIDO['url']})",
            "data_centers.json", dc, "data_centers", r, 1)
    return r
