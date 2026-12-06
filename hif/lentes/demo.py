"""Respuestas precalculadas a las 3 preguntas de la demo (y la del agua, si hay datos de la DGA) de una lente (#35, #36, #34), solo con los datos precargados.

No usan modelo: el chat las muestra tal cual o se las pasa al agente como contexto. Regla de «Lo que viene»:
nunca «va a empeorar»; siempre valores, norma y fuente.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from hif.lentes import sma, snifa

PREGUNTAS = (
    "Vivo en {comuna}. ¿Qué proyectos hay cerca de mi casa y cuáles vienen?",
    "¿Esas empresas cumplen lo que prometieron?",
    "¿Cómo está el aire y qué cambia con lo que viene?",
)
PREGUNTA_AGUA = "¿Y el agua? ¿Quién la usa?"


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


TERMINADOS = {  # en plural, para «Terminados: 6 …»
    "Terminado - PDC Satisfactorio": "con un programa de cumplimiento cumplido, sin multa",
    "Terminado - Absolución": "con absolución",
    "Terminado - Sanción": "con sanción",
}


def cumplen(res: dict) -> dict:
    pvh, sma_ = res["promesa_vs_historial"], res["sma"]
    texto = (f"La SMA fiscaliza {sma_['unidades']} instalaciones en {res['comuna']}: {sma_['fiscalizaciones']} "
             f"fiscalizaciones y {sma_['sancionatorios']} procedimientos sancionatorios en {len(pvh)} instalaciones.")
    abiertos = [(u, [s for s in u["sancionatorios"] if sma.abierto(s["estado"])]) for u in pvh]
    abiertos = [(u, ss) for u, ss in abiertos if ss]
    if abiertos:
        texto += " Abiertos hoy: " + "; ".join(
            f"{u['unidad'].title()} ({', '.join(s['expediente'] + ', ' + sma.estado_llano(s['estado']) for s in ss)})"
            for u, ss in abiertos) + "."
    terminados: dict[str, int] = {}
    for u in pvh:
        for s in u["sancionatorios"]:
            if not sma.abierto(s["estado"]):
                terminados[s["estado"]] = terminados.get(s["estado"], 0) + 1
    if terminados:
        texto += " Terminados: " + "; ".join(f"{n} {TERMINADOS.get(e, sma.estado_llano(e))}" for e, n in
                                             sorted(terminados.items(), key=lambda x: -x[1])) + "."
    multas = [(s["multa_uta"], sma.abierto(s["estado"])) for u in pvh for s in u["sancionatorios"] if s["multa_uta"]]
    if multas:
        total = f"{sum(m for m, _ in multas):,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
        nota = " (incluye procedimientos aún abiertos)" if any(a for _, a in multas) else ""
        texto += f" Multas registradas en SNIFA: {total} UTA{nota}."
    detalle = que_incumplieron(pvh)
    return {"texto": texto + detalle, "promesa_vs_historial": pvh,
            "fuentes": ["sma", "seia"] + (["snifa_fichas"] if detalle else [])}


ADJETIVO = {"gravísima": ("gravísimo", "gravísimos"), "grave": ("grave", "graves"), "leve": ("leve", "leves")}


def _uta(v: float) -> str:
    return f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".").removesuffix(",0")


def _fecha_cl(iso: str) -> str:
    return "-".join(reversed(iso.split("-"))) if iso else ""


def _corto(hecho: str, largo: int = 320) -> str:
    """Primera frase útil del hecho, sin el detalle enumerado («Lo anterior se expresa en: 1. …»)."""
    t = re.split(r"\s*Lo anterior se expresa en", hecho.split("\n")[0])[0].rstrip(" :;,.")
    return t if len(t) <= largo else t[:largo].rsplit(" ", 1)[0] + "…"


def _lista(partes: list[str]) -> str:
    return partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " y " + partes[-1]


def que_incumplieron(pvh: list[dict], maximo: int = 2) -> str:
    """«Promesa vs. historial» con contenido: los hechos que la SMA consideró (fichas SNIFA, hif.lentes.snifa).

    Vacío si la lente no tiene sancionatorios_snifa.json (precargar_snifa.py no se ha corrido).
    """
    casos = [(u, s, h) for u in pvh for s in u["sancionatorios"] for h in s.get("hechos") or []]
    if not casos:
        return ""
    n = Counter(h["clasificacion"] for _, _, h in casos)
    partes = [f"{n[c]} {ADJETIVO[c][n[c] != 1]}" for c in ("gravísima", "grave", "leve") if n[c]]
    con_rca = sum(1 for _, _, h in casos if snifa.infringe_rca(h))
    # Párrafo propio, **negrita** y una línea por caso: es el markdown mínimo que dibujaba el chat «Lo que viene» (ya quitado)
    texto = f"\n\n**Qué incumplieron, según las fichas de SNIFA:** la SMA consideró {len(casos)} hechos ({_lista(partes)})"
    texto += (f"; {con_rca} incumplen una RCA, es decir, lo que el proyecto se comprometió a hacer cuando se aprobó."
              if con_rca else ".")

    # gravedad, luego si incumple una RCA, luego la multa y, a igualdad, primero lo abierto (lo que sigue pasando)
    orden = sorted(casos, key=lambda c: (-snifa.GRAVEDAD.get(c[2]["clasificacion"], 0), not snifa.infringe_rca(c[2]),
                                         -(c[2].get("multa_uta") or 0), not sma.abierto(c[1]["estado"])))
    vistos, destacados = set(), []
    for u, s, h in orden:  # un hecho por procedimiento
        if s["expediente"] not in vistos:
            vistos.add(s["expediente"])
            destacados.append((u, s, h))
    frases = []
    for u, s, h in destacados[:maximo]:
        rcas = snifa.infringe_rca(h)
        extra = [ADJETIVO[h["clasificacion"]][0]] if h["clasificacion"] else []
        if rcas:
            numeros = [r.removeprefix("RCA ") for r in rcas]
            extra.append(f"incumple la {rcas[0]}" if len(rcas) == 1 else
                         f"incumple las RCA {_lista(numeros)}" if len(rcas) == 2 else
                         f"incumple {len(rcas)} RCA ({_lista(numeros)})")
        if h.get("multa_uta"):
            # la multa de un hecho no es la del procedimiento (suma todos los hechos): si difieren, se dicen las dos
            multa = f"multa de {_uta(h['multa_uta'])} UTA"
            if s.get("multa_uta") and round(s["multa_uta"]) != round(h["multa_uta"]):
                multa += f" por este hecho ({_uta(s['multa_uta'])} UTA en total)"
            extra.append(multa + (", pagada" if s.get("estado_pago") == "Pagada" else ""))
        frases.append(f"{u['unidad'].title()} ({s['expediente']}, {', '.join(extra)}): «{_corto(h['hecho'])}»")
    texto += " Los casos más graves:" + "".join(f"\n• {f}." for f in frases)
    if len(destacados) > maximo:  # el chat era angosto: el resto iba en el popup de cada pin
        texto += (f"\nLos otros {len(destacados) - maximo} procedimientos están en el mapa: toca un pin para ver qué "
                  "incumplió cada uno.")

    resueltos = [s for u in pvh for s in u["sancionatorios"]
                 if sma.abierto(s["estado"]) and (s.get("resolucion") or {}).get("tipo") == "Resolución Sancionatoria"]
    if resueltos:
        texto += ("\n\nCon resolución sancionatoria ya dictada, aunque SNIFA aún los muestra abiertos: " + "; ".join(
            f"{s['expediente']} ({s['resolucion']['nombre']}, {_fecha_cl(s['resolucion']['fecha'])})" for s in resueltos)
                  + ".")
    return texto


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


NATURALEZA = {"subterranea": "subterránea", "superficial": "superficial"}


def agua(res: dict) -> dict:
    a = res["agua"]
    l_s = lambda v: f"{v:,.1f} l/s".replace(",", "X").replace(".", ",").replace("X", ".")  # noqa: E731
    texto = f"La DGA registra {a['derechos']} derechos de agua concedidos en {res['comuna']}"
    if a["derechos"]:
        texto += (f", por {l_s(a['caudal_total_l_s'])} en total ("
                  + ", ".join(f"{NATURALEZA.get(k.lower(), k.lower())}: {l_s(v)}"
                              for k, v in a["por_naturaleza_l_s"].items()) + "). "
                  + "Quienes más tienen: " + "; ".join(f"{t['titular'].title()} ({l_s(t['caudal_l_s'])})"
                                                      for t in a["titulares_l_s"][:3]) + ".")
        usos = [(k, v) for k, v in a["por_uso_l_s"].items() if k not in ("sin informar", "Otros Usos")][:3]
        if usos:
            texto += " Por uso: " + "; ".join(f"{k.lower()} {l_s(v)}" for k, v in usos) + "."
    else:
        texto += "."
    aprobadas = sorted((d for d in a["desaladoras_seia"] if d["estado"] == "Aprobado"),
                       key=lambda d: _anio(d["fecha_presentacion"]), reverse=True)  # las más recientes primero
    if a["desaladoras_seia"]:
        texto += (f" El agua de mar no requiere derechos de la DGA: en el SEIA hay {len(a['desaladoras_seia'])} "
                  f"proyectos de desalación ({len(aprobadas)} aprobados); los más recientes: "
                  + "; ".join(d["nombre"] for d in aprobadas[:3]) + ".")
    return {"texto": texto, "agua": a, "fuentes": ["dga", "seia"]}


def respuestas(destino: Path, anio_actual: int) -> list[dict]:
    res = json.loads((destino / "resumen.json").read_text(encoding="utf-8"))
    proyectos = json.loads((destino / "seia_proyectos.json").read_text(encoding="utf-8"))
    viene = que_viene(res, proyectos, anio_actual)
    salida = [{"pregunta": PREGUNTAS[0].format(comuna=res["comuna"])} | viene,
              {"pregunta": PREGUNTAS[1]} | cumplen(res),
              {"pregunta": PREGUNTAS[2]} | aire(res, viene["en_calificacion"], anio_actual)]
    if res.get("agua"):
        salida.append({"pregunta": PREGUNTA_AGUA} | agua(res))
    if res.get("data_centers") and (destino / "data_centers.json").is_file():  # #79
        from hif.lentes import datacenters
        salida.append(datacenters.entrada_demo(json.loads((destino / "data_centers.json").read_text(encoding="utf-8"))))
    if res.get("censo", {}).get("poblacion"):
        c = res["censo"]
        salida[0]["texto"] = (f"{res['comuna']} tiene {c['poblacion']:,} habitantes (Censo 2024). ".replace(",", ".")
                              + salida[0]["texto"])
        salida[0]["fuentes"].append("censo2024")
    (destino / "demo.json").write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")
    return salida
