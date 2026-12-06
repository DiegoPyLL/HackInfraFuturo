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


def _fuentes_lente(slug: str) -> list[dict]:
    # fuentes.json trae «Nombre (https://…)» en un solo campo: se separan para la lista de fuentes.
    salida = []
    for f in _leer_lente(slug, "fuentes.json") or []:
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


def responder(pregunta: str, perfil: str) -> dict:
    q = pregunta.lower()
    base = {"advertencias": [AVISO], "costo_usd": 0.0}
    # Primero las lentes: «¿qué van a construir en Calbuco?» no debe caer en Estación Central.
    if any(p in q for p in CLAVES_CALBUCO):
        return _calbuco()
    if "mejillones" in q:
        return {
            **base,
            "respuesta": (
                "En el mapa están los **proyectos del SEIA** de Mejillones y las **unidades que fiscaliza la SMA**. "
                "Los pines con número agrupan proyectos en el mismo punto: los ≈ no tienen ubicación exacta y se "
                "muestran en el centro de la comuna. Toca un pin para ver su estado, sus fiscalizaciones y sanciones."
            ),
            "citas": [],
            "fuentes": [
                {"titulo": "SEIA · Servicio de Evaluación Ambiental", "url": "https://seia.sea.gob.cl", "oficial": True,
                 "vigencia": ""},
                {"titulo": "SNIFA · Superintendencia del Medio Ambiente", "url": "https://snifa.sma.gob.cl",
                 "oficial": True, "vigencia": ""},
            ],
            "mapa": {"lente": "mejillones", "etiqueta": "Mejillones"},
        }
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
