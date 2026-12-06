"""Respuestas de ejemplo para trabajar la interfaz sin llaves ni créditos (`--demo`).

Todo lo que sale de aquí va marcado como ejemplo en la interfaz. Los datos de la ficha son ilustrativos:
no se usan en la demo ante el jurado.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from hif.zona.lentes import es_data_center

AVISO = "Modo demo: respuesta de ejemplo para probar la interfaz. Los datos de la ficha son ilustrativos."

LGUC = "https://www.bcn.cl/leychile/navegar?idNorma=13560"
LENTES = Path(__file__).resolve().parent.parent / "data" / "lentes"
CLAVES_CALBUCO = ("calbuco", "salmonera", "salmonero", "caicaén", "caicaen")


def _ficha_estacion_central() -> dict:
    return {
        "titulo": "Ficha · Metro San Alberto Hurtado, Estación Central",
        "capas": [
            {"titulo": "Territorio", "items": [
                {"dato": "Zona del plan metropolitano", "valor": "Habitacional mixto (ejemplo)",
                 "fuente": "GeoIDE MINVU · PRMS", "responsable": "Seremi MINVU RM", "fecha": "2026-12-05"},
                {"dato": "Altura máxima", "valor": "La fija el Plan Regulador Comunal",
                 "fuente": "PRC Estación Central", "responsable": "Municipalidad de Estación Central",
                 "fecha": "2026-12-05"},
            ]},
            {"titulo": "Sociedad", "items": [
                {"dato": "Población de la manzana", "valor": "— (ejemplo)", "fuente": "Censo 2024",
                 "responsable": "INE", "fecha": "2024"},
            ]},
            {"titulo": "Ciudad", "items": [
                {"dato": "Paraderos a 600 m", "valor": "40", "fuente": "Red Movilidad (vía Croma)",
                 "responsable": "DTPM", "fecha": "2026-11-16"},
                {"dato": "Permisos de edificación a 500 m", "valor": "— (ejemplo)", "fuente": "INE",
                 "responsable": "INE con datos de la DOM", "fecha": "2026"},
            ]},
        ],
    }


def _proyectos_estacion_central() -> list[dict]:
    """Proyectos ilustrativos alrededor del punto, uno por nivel de certeza (✔ ≈ ?)."""
    return [
        {"lat": -33.4522, "lon": -70.6889, "titulo": "Edificio de 30 pisos (ejemplo)", "certeza": "✔",
         "detalle": "Permiso de edificación otorgado · DOM Estación Central"},
        {"lat": -33.4551, "lon": -70.6931, "titulo": "Conjunto de 3 torres (ejemplo)", "certeza": "≈",
         "detalle": "Anteproyecto aprobado, sin permiso todavía"},
        {"lat": -33.4508, "lon": -70.6941, "titulo": "Terreno en venta (ejemplo)", "certeza": "?",
         "detalle": "Solo un aviso de venta: nada aprobado"},
    ]


def _leer_lente(slug: str, archivo: str):
    """JSON precargado de una lente (data/lentes/<slug>/), o None si todavía no está."""
    try:
        return json.loads((LENTES / slug / archivo).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _fuentes_lente(slug: str, ids: set[str] | None = None) -> list[dict]:
    # fuentes.json trae «Nombre (https://…)» en un solo campo: se separan para la lista de fuentes.
    # Con `ids`, solo las fuentes de esa respuesta (los «fuentes» de cada entrada de demo.json).
    salida = []
    for f in _leer_lente(slug, "fuentes.json") or []:
        if ids is not None and f.get("id") not in ids:
            continue
        m = re.match(r"^(.*?)\s*\((https?://[^)\s]+)\)\s*$", f.get("nombre", ""))
        if m:
            salida.append({"titulo": m[1], "url": m[2], "oficial": True,
                           "vigencia": f"leído el {f['leido']}" if f.get("leido") else ""})
    return salida


def _calbuco() -> dict:
    """Lente Mar (#36) con los datos reales precargados: textos de demo.json, capa del mapa y la solicitud
    a Sernapesca de acciones.json. Si faltan los archivos, responde solo con el mapa."""
    textos = [d["texto"] for d in (_leer_lente("calbuco", "demo.json") or [])[:2] if d.get("texto")]
    respuesta = "\n\n".join(textos) or "En el mapa están los proyectos del SEIA y las instalaciones que fiscaliza la SMA en Calbuco."
    respuesta += ("\n\nEn el mapa, **✔** es la ubicación oficial de la SMA y **≈** una ubicación aproximada. "
                  "Toca un pin para ver sus fiscalizaciones y sanciones.")
    campos = ("titulo", "destinatario", "borrador")
    accion = next(({k: a[k] for k in campos} for a in _leer_lente("calbuco", "acciones.json") or []
                   if all(a.get(k) for k in campos)), None)
    r = {
        "advertencias": ["Modo demo: respuesta armada con los datos precargados de la lente Calbuco (SEIA y SMA), "
                         "sin el agente. El borrador no se envía solo: complétalo y envíalo tú."],
        "costo_usd": 0.0,
        "respuesta": respuesta,
        "citas": [],
        "fuentes": _fuentes_lente("calbuco"),
        "mapa": {"lente": "calbuco", "etiqueta": "Calbuco"},
    }
    if accion:
        r["accion"] = accion
    return r


# Pregunta → entrada de demo.json (0 proyectos, 1 ¿cumplen?, 2 aire, 3 agua); por defecto, la 0.
TEMAS = (
    (("cumpl", "promet", "sanci", "multa", "fiscaliz", "sma"), 1),
    (("aire", "contamin", "emisi", "respir", "humo", "polvo", "smog"), 2),
    (("agua", "desal", "pozo"), 3),
)
TEMAS_MEJILLONES = TEMAS  # nombre anterior


def _sugerencias(comuna: str) -> tuple[str, ...]:
    """Las 4 preguntas nombrando la comuna: el chat aún no guarda historial y cada pregunta va sola."""
    return (f"Vivo en {comuna}. ¿Qué proyectos vienen?", f"¿Las empresas de {comuna} cumplen lo que prometieron?",
            f"¿Cómo está el aire en {comuna}?", f"¿Y el agua en {comuna}?")


# Lentes con datos precargados (data/lentes/<slug>/) que responden con demo.json, ficha, fuentes y acción.
LENTES_DEMO = {
    "mejillones": {"comuna": "Mejillones", "claves": ("mejillones", "angamos", "hornitos", "norquim"),
                   "sea": "Servicio de Evaluación Ambiental, Región de Antofagasta",
                   "seremi": "Ministerio del Medio Ambiente, Seremi de Antofagasta"},
    "colina": {"comuna": "Colina", "claves": ("colina", "chicureo"),  # data centers (#79)
               "sea": "Servicio de Evaluación Ambiental, Región Metropolitana",
               "seremi": "Ministerio del Medio Ambiente, Seremi Metropolitana"},
    "estacion-central": {"comuna": "Estación Central",
                         "claves": ("estación central", "estacion central", "san alberto hurtado"),
                         "sea": "Servicio de Evaluación Ambiental, Región Metropolitana",
                         "seremi": "Ministerio del Medio Ambiente, Seremi Metropolitana"},
}
CLAVES_MEJILLONES = LENTES_DEMO["mejillones"]["claves"]
SUGERENCIAS_MEJILLONES = _sugerencias("Mejillones")
SUGERENCIAS_ESTACION_CENTRAL = _sugerencias("Estación Central")
NOMBRES_FUENTES = {"seia": "SEIA", "sma": "SMA", "sinca": "SINCA", "censo2024": "INE", "relaves": "SERNAGEOMIN",
                   "dga": "DGA", "snifa_fichas": "fichas SNIFA", "dga_escasez": "decretos de escasez DGA",
                   "ds38": "DS 38/2011"}


def _miles(n) -> str:
    return f"{n:,.0f}".replace(",", ".") if isinstance(n, (int, float)) else "—"


def _datos_lente(slug: str) -> tuple[list[dict], dict, dict[str, str]]:
    """(entradas de demo.json, resumen.json, {id de fuente: fecha de lectura}); vacíos si la lente no está."""
    leido = {f.get("id"): f.get("leido", "") for f in _leer_lente(slug, "fuentes.json") or []}
    return _leer_lente(slug, "demo.json") or [], _leer_lente(slug, "resumen.json") or {}, leido


def _ficha_lente(comuna: str, res: dict, leido: dict[str, str]) -> dict:
    """Ficha con las cifras de resumen.json, cada una con su fuente, responsable y fecha de lectura."""
    s, sma, aire, censo = res.get("seia", {}), res.get("sma", {}), res.get("aire", {}), res.get("censo", {})
    relaves, agua = res.get("relaves", {}), res.get("agua", {})

    def item(dato, valor, fuente, responsable, fid):
        return {"dato": dato, "valor": valor, "fuente": fuente, "responsable": responsable, "fecha": leido.get(fid, "")}

    territorio = [item("Proyectos en el SEIA", f"{_miles(s.get('proyectos'))} · {s.get('en_calificacion', 0)} en calificación",
                       "SEIA", "Servicio de Evaluación Ambiental", "seia")]
    if relaves and relaves.get("depositos"):
        estados = ", ".join(f"{n} {e.lower()}" for e, n in relaves.get("por_estado", {}).items()) or "ninguno"
        territorio.append(item("Depósitos de relaves", f"{relaves.get('en_comuna', 0)} ({estados})",
                               "Catastro de relaves 2026", "SERNAGEOMIN", "relaves"))
    sociedad = [item("Población", _miles(censo.get("poblacion")), "Censo 2024", "INE", "censo2024"),
                item("Hogares", _miles(censo.get("hogares")), "Censo 2024", "INE", "censo2024")] if censo else []
    ambiente = [item("Instalaciones fiscalizadas", f"{_miles(sma.get('unidades'))} · {sma.get('sancionatorios', 0)} "
                     "procedimientos sancionatorios", "SNIFA", "Superintendencia del Medio Ambiente", "sma")]
    if aire:
        if aire.get("estaciones_en_comuna"):
            ambiente.append(item("Calidad del aire: se mide hoy",
                                 ", ".join(aire.get("parametros_medidos_hoy_en_comuna", [])) or "nada",
                                 "SINCA", "Ministerio del Medio Ambiente", "sinca"))
        elif aire.get("estaciones"):
            e = aire["estaciones"][0]
            ambiente.append(item("Calidad del aire: estación más cercana", f"{e['nombre']}, a {e['distancia_km']} km",
                                 "SINCA", "Ministerio del Medio Ambiente", "sinca"))
        if aire.get("parametros_que_se_dejaron_de_medir_en_comuna"):
            ambiente.append(item("Calidad del aire: se dejó de medir",
                                 ", ".join(aire["parametros_que_se_dejaron_de_medir_en_comuna"]),
                                 "SINCA", "Ministerio del Medio Ambiente", "sinca"))
    if agua:
        ambiente.append(item("Derechos de agua", f"{agua.get('derechos', 0)} · {agua.get('caudal_total_l_s', 0)} l/s",
                             "Derechos concedidos", "Dirección General de Aguas", "dga"))
    capas = [("Territorio", territorio), ("Sociedad", sociedad), ("Ambiente", ambiente)]
    if dc := res.get("data_centers"):  # #79: solo campos agregados
        esc = ("sin decreto en la planilla" if not dc.get("decretos_escasez") else
               f"{dc['decretos_escasez']} decretos ({dc['periodo_escasez']}), "
               + ("hay uno vigente" if dc.get("escasez_vigente") else "ninguno vigente hoy"))
        capas.append(("Data centers", [
            item("Data centers en el SEIA", f"{dc['proyectos']} expedientes · {dc['aprobados']} aprobados · "
                 f"{dc['en_calificacion']} en calificación · {dc['con_unidad_sma']} con unidad SMA",
                 "SEIA y SMA", "Servicio de Evaluación Ambiental", "data_centers"),
            item("Escasez hídrica decretada", esc, "Planilla de decretos 2008–2026", "Dirección General de Aguas",
                 "dga_escasez"),
            item("Norma de ruido", "DS 38/2011 MMA: se mide en la casa del receptor, según su zona",
                 "Ley Chile", "Ministerio del Medio Ambiente", "ds38")]))
    return {"titulo": f"Ficha · {comuna}", "capas": [{"titulo": t, "items": i} for t, i in capas if i]}


def _ficha_mejillones(res: dict, leido: dict[str, str]) -> dict:  # nombre anterior
    return _ficha_lente("Mejillones", res, leido)


def _accion_lente(cfg: dict, tema: int, entradas: list[dict], res: dict) -> dict | None:
    """«¿A quién le pregunto?» según el tema, con nombres y expedientes de los datos. No se envía sola."""
    comuna, firma = cfg["comuna"], "\n\nSaluda atentamente,\n[TU NOMBRE]\n[TU RUT] · [TU CORREO]"
    dc = entradas[tema].get("data_centers") if 0 <= tema < len(entradas) else None
    if dc:  # #79: en calificación → observación ciudadana; si no, transparencia por el agua comprometida
        if dc.get("en_calificacion"):
            p = dc["en_calificacion"][0]
            return {"titulo": "Opinar sobre un data center en evaluación", "destinatario": cfg["sea"],
                    "borrador": (f"Señor(a) Director(a) Regional del SEA:\n\nVivo en {comuna}. Respecto del proyecto "
                                 f"«{p['nombre']}» ({p['titular']}, expediente {p['id']}), observo que [describe lo que "
                                 "te preocupa: agua, ruido de enfriamiento y generadores, líneas eléctricas] y solicito "
                                 "que el titular informe cómo lo evaluó y qué medidas propone." + firma)}
        nombres = "; ".join(f"«{p['nombre']}» ({p.get('rca_seia') or 'expediente ' + str(p['id'])})"
                            for p in dc["proyectos"] if p["estado"] == "Aprobado")
        return {"titulo": "Pedir el agua y el ruido comprometidos por los data centers", "destinatario": cfg["sea"],
                "borrador": (f"Señor(a) Director(a) Regional del SEA:\n\nEn virtud de la Ley 20.285, solicito, para los "
                             f"data centers aprobados en {comuna} ({nombres}), el consumo de agua comprometido "
                             "(m³/día) y su fuente de abastecimiento, y los niveles de ruido proyectados según el "
                             "DS 38/2011 en las viviendas más cercanas, tal como quedaron en cada RCA." + firma)}
    if tema == 0 and entradas and entradas[0].get("en_calificacion"):
        p = entradas[0]["en_calificacion"][0]
        return {"titulo": "Opinar sobre un proyecto en evaluación", "destinatario": cfg["sea"],
                "borrador": (f"Señor(a) Director(a) Regional del SEA:\n\nVivo en {comuna}. Respecto del proyecto "
                             f"«{p['nombre']}» ({p['titular']}, expediente {p['id']}), solicito saber si tiene abierto un "
                             "proceso de participación ciudadana y cómo presentar observaciones sobre sus efectos en el "
                             "aire, el agua y el tránsito de la comuna." + firma)}
    if tema == 1:
        abiertos = [(u, s) for u in res.get("promesa_vs_historial", []) for s in u.get("sancionatorios", [])
                    if not (s.get("estado") or "").startswith("Terminado") and "Cumplimiento" in (s.get("estado") or "")]
        if abiertos:
            u, s = abiertos[0]
            return {"titulo": "Preguntar cómo va un programa de cumplimiento",
                    "destinatario": "Superintendencia del Medio Ambiente",
                    "borrador": (f"Señor(a) Superintendente(a):\n\nEn virtud de la Ley 20.285, solicito el estado de "
                                 f"avance del programa de cumplimiento del procedimiento {s['expediente']} "
                                 f"({u['unidad'].title()}, {comuna}): acciones comprometidas, plazos y reportes "
                                 "entregados." + firma)}
    if tema == 2:
        aire = res.get("aire", {})
        dejados = ", ".join(aire.get("parametros_que_se_dejaron_de_medir_en_comuna", []))
        if dejados:
            return {"titulo": "Pedir que se mida el aire", "destinatario": cfg["seremi"],
                    "borrador": ("Señor(a) Seremi del Medio Ambiente:\n\nEn virtud de la Ley 20.285, solicito saber qué "
                                 f"mediciones de {dejados} existen hoy en {comuna}, quién las realiza y dónde se "
                                 "publican, ya que en el SINCA no hay datos públicos actuales de esos contaminantes."
                                 + firma)}
        if not aire.get("estaciones_en_comuna") and aire.get("estaciones"):
            e = aire["estaciones"][0]
            return {"titulo": "Pedir una estación de monitoreo en la comuna", "destinatario": cfg["seremi"],
                    "borrador": ("Señor(a) Seremi del Medio Ambiente:\n\nEn virtud de la Ley 20.285, solicito saber si "
                                 f"existe algún plan para instalar una estación de calidad del aire en {comuna}: hoy la "
                                 f"más cercana del SINCA es {e['nombre']}, a {e['distancia_km']} km." + firma)}
    return None


def _lente(slug: str, q: str) -> dict:
    """Lente con datos precargados: la entrada de demo.json según el tema de la pregunta, la ficha de la comuna,
    el mapa de la lente y una acción. Si faltan los archivos, responde solo con el mapa."""
    cfg = LENTES_DEMO[slug]
    comuna = cfg["comuna"]
    entradas, res, leido = _datos_lente(slug)
    if not entradas:
        return {"advertencias": [AVISO], "costo_usd": 0.0, "citas": [], "fuentes": [],
                "respuesta": f"En el mapa están los proyectos del SEIA y las instalaciones que fiscaliza la SMA en {comuna}.",
                "mapa": {"lente": slug, "etiqueta": comuna}}
    tema_dc = next((i for i, e in enumerate(entradas) if e.get("data_centers")), None)
    tema = tema_dc if tema_dc is not None and es_data_center(q) else \
        next((i for claves, i in TEMAS if i < len(entradas) and any(c in q for c in claves)), 0)
    elegida = entradas[tema]
    sugerencias = _sugerencias(comuna)
    otras = [sugerencias[i] for i in range(min(len(entradas), len(sugerencias))) if i != tema]
    respuesta = elegida["texto"]
    respuesta += ("\n\nEn el mapa, **✔** es la ubicación oficial (SMA o catastro) y **≈** una ubicación aproximada, "
                  "en el centro de la comuna. Toca un pin para ver su estado, fiscalizaciones y sanciones.")
    if otras:
        respuesta += "\n\nTambién puedes preguntar: " + " · ".join(f"«{o}»" for o in otras)
    fuentes = ", ".join(NOMBRES_FUENTES[f] for f in leido if f in NOMBRES_FUENTES)
    advertencias = [f"Modo demo: respuesta armada con los datos precargados de la lente {comuna} ({fuentes}), "
                    "sin el agente. El borrador no se envía solo."]
    if elegida.get("advertencia"):
        advertencias.append(elegida["advertencia"])
    r = {"advertencias": advertencias, "costo_usd": 0.0, "respuesta": respuesta, "citas": [],
         "fuentes": _fuentes_lente(slug, set(elegida.get("fuentes", [])) or None),
         "mapa": {"lente": slug, "etiqueta": comuna}, "ficha": _ficha_lente(comuna, res, leido)}
    if accion := _accion_lente(cfg, tema, entradas, res):
        r["accion"] = accion
    if dc := elegida.get("data_centers"):  # #79: «no sabemos» en el contrato y, para verlo en el chat, en la ficha
        r["no_sabemos"] = dc["no_sabemos"]
        r["ficha"]["capas"].append({"titulo": "No sabemos (y a quién pedirlo)", "items": [
            {"dato": n["dato"], "valor": n["solicitud"], "fuente": "", "responsable": "", "fecha": ""}
            for n in dc["no_sabemos"]]})
    return r


def _mejillones(q: str) -> dict:  # nombre anterior
    return _lente("mejillones", q)


def responder(pregunta: str, perfil: str) -> dict:
    q = pregunta.lower()
    base = {"advertencias": [AVISO], "costo_usd": 0.0}
    # Primero las lentes: «¿qué van a construir en Calbuco?» no debe caer en Estación Central.
    if any(p in q for p in CLAVES_CALBUCO):
        return _calbuco()
    if any(p in q for p in CLAVES_MEJILLONES):
        return _lente("mejillones", q)
    if any(p in q for p in LENTES_DEMO["colina"]["claves"]) or es_data_center(q):  # data centers (#79)
        return _lente("colina", q)
    legal = any(p in q for p in ("construir", "edificio", "pisos", "terreno"))
    if not legal and any(p in q for p in LENTES_DEMO["estacion-central"]["claves"]):
        return _lente("estacion-central", q)
    if legal:
        return _estacion_central_legal(base)
    return {
        **base,
        "respuesta": (
            "Puedo ayudarte con preguntas sobre **tu barrio, tu terreno o tu comuna**: qué se puede construir, "
            "qué proyectos vienen, qué dice la ley y a quién preguntarle. Prueba con una dirección o con una de "
            "las preguntas de ejemplo."
        ),
        "citas": [],
        "fuentes": [],
    }


def _estacion_central_legal(base: dict) -> dict:
    """«¿Pueden construir 30 pisos al lado?»: la respuesta legal (LGUC art. 116 y el CIP) con el mapa y la ficha
    de la lente Estación Central si está precargada; si no, con los proyectos y la ficha de ejemplo."""
    entradas, res, leido = _datos_lente("estacion-central")
    r = _estacion_central_ejemplo(base)
    if not res:
        return r
    s, sma = res.get("seia", {}), res.get("sma", {})
    r["respuesta"] += (
        f"\n\nEn el mapa están los **{_miles(s.get('proyectos'))} proyectos del SEIA** de Estación Central "
        f"({s.get('en_calificacion', 0)} en calificación) y las **{_miles(sma.get('unidades'))} instalaciones que fiscaliza "
        f"la SMA**, con {sma.get('sancionatorios', 0)} procedimientos sancionatorios. Ojo: los permisos de edificación "
        "los otorga la DOM y no pasan por el SEIA, así que un edificio puede no estar en el mapa.\n\nTambién puedes "
        "preguntar: " + " · ".join(f"«{o}»" for o in SUGERENCIAS_ESTACION_CENTRAL[:3]))
    r["mapa"] = {"lat": -33.4535, "lon": -70.6905, "etiqueta": "Metro San Alberto Hurtado", "lente": "estacion-central"}
    ficha = _ficha_lente("Estación Central", res, leido)
    ficha["titulo"] = "Ficha · Metro San Alberto Hurtado, Estación Central"
    ficha["capas"][0]["items"].insert(0, {"dato": "Altura máxima", "valor": "La fija el Plan Regulador Comunal",
                                          "fuente": "PRC Estación Central", "responsable": "Municipalidad de Estación Central",
                                          "fecha": ""})
    r["ficha"] = ficha
    r["fuentes"] = r["fuentes"] + _fuentes_lente("estacion-central", {"seia", "sma", "censo2024"})
    r["advertencias"] = ["Modo demo: la respuesta legal es de ejemplo (sin el agente); el mapa y la ficha usan los datos "
                         "precargados de la lente Estación Central."]
    return r


def _estacion_central_ejemplo(base: dict) -> dict:
    """La respuesta legal con los proyectos y la ficha de ejemplo (sin datos precargados)."""
    return {
        **base,
        "respuesta": (
            "Para construir un edificio se necesita un **permiso de la Dirección de Obras Municipales** "
            "(DOM). La altura que se puede construir en ese punto la fija el **Plan Regulador Comunal** "
            "de Estación Central; el plan metropolitano solo define la zona general.\n\n"
            "Si quieres certeza para tu terreno, pide el **Certificado de Informaciones Previas** a la DOM."
        ),
        "citas": [{
            "norma": "LGUC (DFL 458)", "articulo": "Artículo 116", "oficial": True, "url": LGUC,
            "texto": ("La construcción, reconstrucción, reparación, alteración, ampliación y demolición de "
                      "edificios y obras de urbanización de cualquier naturaleza, sean urbanas o rurales, "
                      "requerirán permiso de la Dirección de Obras Municipales"),
        }],
        "fuentes": [
            {"titulo": "Ley General de Urbanismo y Construcciones", "url": LGUC, "oficial": True,
             "vigencia": ""},
            {"titulo": "GeoIDE MINVU · PRMS", "url": "https://geoide.minvu.cl/server/rest/services/IPT/PRMS/MapServer",
             "oficial": True, "vigencia": ""},
        ],
        "mapa": {"lat": -33.4535, "lon": -70.6905, "etiqueta": "Metro San Alberto Hurtado",
                 "puntos": _proyectos_estacion_central()},
        "ficha": _ficha_estacion_central(),
        "accion": {
            "titulo": "Pedir el Certificado de Informaciones Previas",
            "destinatario": "Dirección de Obras Municipales de Estación Central",
            "borrador": ("Señor(a) Director(a) de Obras Municipales:\n\nSolicito el Certificado de "
                         "Informaciones Previas del predio ubicado en [dirección], rol [rol].\n\n"
                         "Saluda atentamente,\n[nombre]"),
        },
    }
