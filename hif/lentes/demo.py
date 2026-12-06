"""Respuestas precalculadas a las 3 preguntas de la demo de una lente (#35, #36, #34), solo con los datos precargados.

No usan modelo: el chat las muestra tal cual o se las pasa al agente como contexto. Regla de «Lo que viene»:
nunca «va a empeorar»; siempre valores, norma y fuente.
"""
from __future__ import annotations

import json
from pathlib import Path

PREGUNTAS = (
    "Vivo en {comuna}. ¿Qué proyectos hay cerca de mi casa y cuáles vienen?",
    "¿Esas empresas cumplen lo que prometieron?",
    "¿Cómo está el aire y qué cambia con lo que viene?",
)


def _anio(fecha: str | None) -> str:
    return (fecha or "")[-4:]


def _mmusd(v) -> str:
    return f"US$ {v:,.0f} millones".replace(",", ".") if isinstance(v, (int, float)) and v >= 1 else "inversión no informada"


def que_viene(res: dict, proyectos: list[dict], anio_actual: int) -> dict:
    en_calif = sorted((p for p in proyectos if (p["estado"] or "").lower().startswith("en ")),
                      key=lambda p: -(p["inversion_mmusd"] or 0))
    recientes = [p for p in proyectos if p["estado"] == "Aprobado" and _anio(p["fecha_presentacion"]) >= str(anio_actual - 5)]
    s = res["seia"]
    texto = (f"En {res['comuna']} el SEIA registra {s['proyectos']} proyectos desde 1993: "
             f"{s['por_estado'].get('Aprobado', 0)} aprobados y {len(en_calif)} en calificación hoy. "
             f"En los últimos 5 años se aprobaron {len(recientes)}.")
    if en_calif:
        texto += " Lo que viene (en calificación): " + "; ".join(
            f"{p['nombre']} ({p['titular']}, {p['presentacion']}, {_mmusd(p['inversion_mmusd'])})" for p in en_calif[:5]) + "."
    return {"texto": texto,
            "en_calificacion": [{k: p[k] for k in ("id", "nombre", "titular", "presentacion", "inversion_mmusd",
                                                    "fecha_presentacion", "tipologia_descripcion", "link")} for p in en_calif],
            "aprobados_ultimos_5_anios": len(recientes),
            "mapa": "proyectos.geojson (filtrar por distancia a la dirección geocodificada)",
            "fuentes": ["seia"]}


def cumplen(res: dict) -> dict:
    pvh, sma = res["promesa_vs_historial"], res["sma"]
    en_ejecucion = [u for u in pvh if any("ejecución" in (s["estado"] or "") or "En curso" in (s["estado"] or "")
                                          for s in u["sancionatorios"])]
    texto = (f"La SMA fiscaliza {sma['unidades']} instalaciones en {res['comuna']}: {sma['fiscalizaciones']} fiscalizaciones "
             f"y {sma['sancionatorios']} procedimientos sancionatorios en {len(pvh)} instalaciones.")
    if en_ejecucion:
        texto += " Abiertos hoy: " + "; ".join(
            f"{u['unidad'].title()} ({', '.join(s['expediente'] + ' · ' + s['estado'] for s in u['sancionatorios'])})"
            for u in en_ejecucion) + "."
    cerrados_pdc = sum(1 for u in pvh for s in u["sancionatorios"] if "PDC Satisfactorio" in (s["estado"] or ""))
    if cerrados_pdc:
        texto += (f" Otros {cerrados_pdc} terminaron con un programa de cumplimiento aprobado y ejecutado "
                  "(la empresa corrigió sin multa).")
    return {"texto": texto, "promesa_vs_historial": pvh, "fuentes": ["sma", "seia"]}


def aire(res: dict, en_calificacion: list[dict], anio_actual: int) -> dict:
    a = res.get("aire")
    if not a:
        return {"texto": "Sin datos de calidad del aire precargados para esta lente.", "fuentes": []}
    activas = [e for e in a["estaciones"] if e["activa"]]
    partes = []
    for e in activas:
        for p in e["parametros"]:
            vigente = p["hasta"] and int(p["hasta"][:4]) >= anio_actual - 1
            if vigente and (p["norma_anual"] or p["norma_diaria"]) and p["promedio_ultimo_anio"] is not None:
                norma = f" (norma anual {p['norma_anual']} {p['unidad']}, {p['decreto']})" if p["norma_anual"] else ""
                partes.append(f"{p['parametro']} {p['promedio_ultimo_anio']} {p['unidad']} en {p['ultimo_anio']}{norma}"
                              f" en {e['nombre']}")
    if a["estaciones_en_comuna"]:
        texto = (f"{a['estaciones_en_comuna']} estaciones de SINCA en {res['comuna']}; hoy se mide "
                 f"{', '.join(a['parametros_medidos_hoy_en_comuna']) or 'nada'}.")
    else:
        e = a["estaciones"][0] if a["estaciones"] else None
        texto = f"No hay estaciones de SINCA en {res['comuna']}." + (
            f" La más cercana es {e['nombre']}, a {e['distancia_km']} km." if e else "")
    if partes:
        texto += " Promedio del último año con norma de referencia: " + "; ".join(partes) + "."
    if a["parametros_que_se_dejaron_de_medir_en_comuna"]:
        texto += (f" Se dejaron de medir: {', '.join(a['parametros_que_se_dejaron_de_medir_en_comuna'])}: "
                  "no hay datos públicos actuales para compararlos con la norma.")
    if en_calificacion:
        texto += (f" Con lo que viene ({len(en_calificacion)} proyectos en calificación), lo que cambia en el aire "
                  "está en cada EIA/DIA (capítulo de emisiones); el chat lo cita del expediente, no lo estima.")
    return {"texto": texto, "estaciones": a["estaciones"], "advertencia": a["advertencia"], "fuentes": ["sinca"]}


def respuestas(destino: Path, anio_actual: int) -> list[dict]:
    res = json.loads((destino / "resumen.json").read_text(encoding="utf-8"))
    proyectos = json.loads((destino / "seia_proyectos.json").read_text(encoding="utf-8"))
    viene = que_viene(res, proyectos, anio_actual)
    salida = [{"pregunta": PREGUNTAS[0].format(comuna=res["comuna"])} | viene,
              {"pregunta": PREGUNTAS[1]} | cumplen(res),
              {"pregunta": PREGUNTAS[2]} | aire(res, viene["en_calificacion"], anio_actual)]
    if res.get("censo", {}).get("poblacion"):
        c = res["censo"]
        salida[0]["texto"] = (f"{res['comuna']} tiene {c['poblacion']:,} habitantes (Censo 2024). ".replace(",", ".")
                              + salida[0]["texto"])
        salida[0]["fuentes"].append("censo2024")
    (destino / "demo.json").write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")
    return salida
