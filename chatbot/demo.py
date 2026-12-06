"""Respuestas de ejemplo para trabajar la interfaz sin llaves ni créditos (`--demo`).

Todo lo que sale de aquí va marcado como ejemplo en la interfaz. Los datos de la ficha son ilustrativos:
no se usan en la demo ante el jurado.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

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


CLAVES_MEJILLONES = ("mejillones", "angamos", "hornitos", "norquim")
# Pregunta → entrada de demo.json (0 proyectos, 1 ¿cumplen?, 2 aire, 3 agua); por defecto, la 0.
TEMAS_MEJILLONES = (
    (("cumpl", "promet", "sanci", "multa", "fiscaliz", "sma"), 1),
    (("aire", "contamin", "emisi", "respir", "humo", "polvo", "smog"), 2),
    (("agua", "desal", "pozo"), 3),
)
# Las mismas preguntas, nombrando la comuna: el chat aún no guarda historial y cada pregunta va sola.
SUGERENCIAS_MEJILLONES = (
    "Vivo en Mejillones. ¿Qué proyectos vienen?",
    "¿Las empresas de Mejillones cumplen lo que prometieron?",
    "¿Cómo está el aire en Mejillones?",
    "¿Y el agua en Mejillones?",
)


def _miles(n) -> str:
    return f"{n:,.0f}".replace(",", ".") if isinstance(n, (int, float)) else "—"


def _ficha_mejillones(res: dict, leido: dict[str, str]) -> dict:
    """Ficha con las cifras de resumen.json, cada una con su fuente, responsable y fecha de lectura."""
    s, sma, aire, censo = res.get("seia", {}), res.get("sma", {}), res.get("aire", {}), res.get("censo", {})
    relaves, agua = res.get("relaves", {}), res.get("agua", {})

    def item(dato, valor, fuente, responsable, fid):
        return {"dato": dato, "valor": valor, "fuente": fuente, "responsable": responsable, "fecha": leido.get(fid, "")}

    territorio = [item("Proyectos en el SEIA", f"{_miles(s.get('proyectos'))} · {s.get('en_calificacion', 0)} en calificación",
                       "SEIA", "Servicio de Evaluación Ambiental", "seia")]
    if relaves:
        estados = ", ".join(f"{n} {e.lower()}" for e, n in relaves.get("por_estado", {}).items()) or "ninguno"
        territorio.append(item("Depósitos de relaves", f"{relaves.get('en_comuna', 0)} ({estados})",
                               "Catastro de relaves 2026", "SERNAGEOMIN", "relaves"))
    sociedad = [item("Población", _miles(censo.get("poblacion")), "Censo 2024", "INE", "censo2024"),
                item("Hogares", _miles(censo.get("hogares")), "Censo 2024", "INE", "censo2024")] if censo else []
    ambiente = [item("Instalaciones fiscalizadas", f"{_miles(sma.get('unidades'))} · {sma.get('sancionatorios', 0)} "
                     "procedimientos sancionatorios", "SNIFA", "Superintendencia del Medio Ambiente", "sma")]
    if aire:
        ambiente.append(item("Calidad del aire: se mide hoy",
                             ", ".join(aire.get("parametros_medidos_hoy_en_comuna", [])) or "nada",
                             "SINCA", "Ministerio del Medio Ambiente", "sinca"))
        if aire.get("parametros_que_se_dejaron_de_medir_en_comuna"):
            ambiente.append(item("Calidad del aire: se dejó de medir",
                                 ", ".join(aire["parametros_que_se_dejaron_de_medir_en_comuna"]),
                                 "SINCA", "Ministerio del Medio Ambiente", "sinca"))
    if agua:
        ambiente.append(item("Derechos de agua", f"{agua.get('derechos', 0)} · {agua.get('caudal_total_l_s', 0)} l/s",
                             "Derechos concedidos", "Dirección General de Aguas", "dga"))
    capas = [("Territorio", territorio), ("Sociedad", sociedad), ("Ambiente", ambiente)]
    return {"titulo": "Ficha · Mejillones", "capas": [{"titulo": t, "items": i} for t, i in capas if i]}


def _accion_mejillones(tema: int, entradas: list[dict], res: dict) -> dict | None:
    """«¿A quién le pregunto?» según el tema, con nombres y expedientes de los datos. No se envía sola."""
    firma = "\n\nSaluda atentamente,\n[TU NOMBRE]\n[TU RUT] · [TU CORREO]"
    if tema == 0 and entradas and entradas[0].get("en_calificacion"):
        p = entradas[0]["en_calificacion"][0]
        return {"titulo": "Opinar sobre un proyecto en evaluación",
                "destinatario": "Servicio de Evaluación Ambiental, Región de Antofagasta",
                "borrador": (f"Señor(a) Director(a) Regional del SEA:\n\nVivo en Mejillones. Respecto del proyecto "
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
                                 f"({u['unidad'].title()}, Mejillones): acciones comprometidas, plazos y reportes "
                                 "entregados." + firma)}
    if tema == 2:
        dejados = ", ".join(res.get("aire", {}).get("parametros_que_se_dejaron_de_medir_en_comuna", [])) or "MP10 y SO₂"
        return {"titulo": "Pedir que se mida el aire",
                "destinatario": "Ministerio del Medio Ambiente, Seremi de Antofagasta",
                "borrador": ("Señor(a) Seremi del Medio Ambiente:\n\nEn virtud de la Ley 20.285, solicito saber qué "
                             f"mediciones de {dejados} existen hoy en Mejillones, quién las realiza y dónde se publican, "
                             "ya que en el SINCA no hay datos públicos de esos contaminantes desde 2008-2009." + firma)}
    return None


def _mejillones(q: str) -> dict:
    """Lente Industria y minería (#35) con los datos precargados: la entrada de demo.json según el tema de la
    pregunta, la ficha de la comuna, el mapa de la lente y una acción. Si faltan los archivos, solo el mapa."""
    entradas = _leer_lente("mejillones", "demo.json") or []
    res = _leer_lente("mejillones", "resumen.json") or {}
    leido = {f.get("id"): f.get("leido", "") for f in _leer_lente("mejillones", "fuentes.json") or []}
    tema = next((i for claves, i in TEMAS_MEJILLONES if i < len(entradas) and any(c in q for c in claves)), 0)
    if not entradas:
        return {"advertencias": [AVISO], "costo_usd": 0.0, "citas": [], "fuentes": [],
                "respuesta": "En el mapa están los proyectos del SEIA y las instalaciones que fiscaliza la SMA en Mejillones.",
                "mapa": {"lente": "mejillones", "etiqueta": "Mejillones"}}
    elegida = entradas[tema]
    otras = [SUGERENCIAS_MEJILLONES[i] for i in range(min(len(entradas), len(SUGERENCIAS_MEJILLONES))) if i != tema]
    respuesta = elegida["texto"]
    respuesta += ("\n\nEn el mapa, **✔** es la ubicación oficial (SMA o catastro) y **≈** una ubicación aproximada, "
                  "en el centro de la comuna. Toca un pin para ver su estado, fiscalizaciones y sanciones.")
    if otras:
        respuesta += "\n\nTambién puedes preguntar: " + " · ".join(f"«{o}»" for o in otras)
    advertencias = ["Modo demo: respuesta armada con los datos precargados de la lente Mejillones (SEIA, SMA, "
                    "SINCA, INE, SERNAGEOMIN y DGA), sin el agente. El borrador no se envía solo."]
    if elegida.get("advertencia"):
        advertencias.append(elegida["advertencia"])
    r = {"advertencias": advertencias, "costo_usd": 0.0, "respuesta": respuesta, "citas": [],
         "fuentes": _fuentes_lente("mejillones", set(elegida.get("fuentes", [])) or None),
         "mapa": {"lente": "mejillones", "etiqueta": "Mejillones"},
         "ficha": _ficha_mejillones(res, leido)}
    if accion := _accion_mejillones(tema, entradas, res):
        r["accion"] = accion
    return r


def responder(pregunta: str, perfil: str) -> dict:
    q = pregunta.lower()
    base = {"advertencias": [AVISO], "costo_usd": 0.0}
    # Primero las lentes: «¿qué van a construir en Calbuco?» no debe caer en Estación Central.
    if any(p in q for p in CLAVES_CALBUCO):
        return _calbuco()
    if any(p in q for p in CLAVES_MEJILLONES):
        return _mejillones(q)
    if any(p in q for p in ("construir", "edificio", "pisos", "terreno", "estación central", "estacion central")):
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
