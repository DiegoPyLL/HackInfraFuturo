"""Modo demo del chat con la lente Calbuco (#36): las preguntas del pescador salen de demo_mar.json, las demás de
demo.json, y una pregunta de seguimiento sin comuna sigue en la lente de la respuesta anterior."""
from __future__ import annotations

import json

import pytest
from starlette.testclient import TestClient

from chatbot import demo
from chatbot.servidor import crear_app

ENTRADAS = [
    {"pregunta": "p0", "texto": "Calbuco: 427 proyectos en el SEIA.", "fuentes": ["seia"]},
    {"pregunta": "p1", "texto": "La SMA fiscaliza 242 instalaciones.", "fuentes": ["sma"]},
    {"pregunta": "p2", "texto": "No hay estaciones de SINCA en Calbuco.", "fuentes": ["sinca"]},
    {"pregunta": "p3", "texto": "405 derechos de agua.", "fuentes": ["dga"]},
]
MAR = [
    {"pregunta": "m0", "texto": "Hay 223 concesiones de acuicultura; 45 son de salmónidos.", "fuentes": ["subpesca"]},
    {"pregunta": "m1", "texto": "No hay dato público por centro. El humedal urbano Caicaén tiene 8 concesiones.",
     "certeza": "?", "por_que": "Sernapesca no publica las INFA por centro. Fuente: https://www.sernapesca.cl/boletin/.",
     "accion": "transparencia-sernapesca-infa", "fuentes": ["sernapesca", "mma_ide", "subpesca"],
     "areas_cercanas": [{"nombre": "Caicaén", "tipo": "Humedal urbano declarado"}]},
    {"pregunta": "m2", "texto": "Sí. La mayor multa: 8.914 UTA (D-103-2018).", "fuentes": ["sma", "subpesca"]},
]
ACCIONES = [{"id": "transparencia-sernapesca-infa", "titulo": "Pedir a Sernapesca el estado ambiental",
             "destinatario": "Servicio Nacional de Pesca y Acuicultura (Sernapesca)", "borrador": "Señor(a)…"}]
RESUMEN = {"seia": {"proyectos": 427, "en_calificacion": 0}, "sma": {"unidades": 242, "sancionatorios": 19},
           "censo": {"poblacion": 36474, "hogares": 12000}}
FUENTES = [{"id": i, "nombre": f"Fuente {i} (https://{i}.cl)", "leido": "2026-12-05"}
           for i in ("seia", "sma", "sinca", "censo2024", "dga")]
ACUICULTURA = [{"capa": "concesiones_acuicultura", "organismo": "SUBPESCA",
                "descripcion": "Concesiones de acuicultura otorgadas",
                "servicio": "https://geoportal.subpesca.cl/x/MapServer/1", "fecha_consulta": "2026-12-05"},
               {"capa": "caletas", "organismo": "SUBPESCA", "descripcion": "Caletas",
                "servicio": "https://geoportal.subpesca.cl/caletas/MapServer/0"},
               {"capa": "cruce SMA", "organismo": "Superintendencia del Medio Ambiente",
                "servicio": "https://snifa.sma.gob.cl/DatosAbiertos"}]
AREAS = {"capas": [{"capa": "humedales_urbanos", "tipo": "Humedal urbano declarado", "areas_en_la_lente": 3,
                    "descarga": "https://ide.mma.gob.cl/centro-de-descargas/62", "fecha_consulta": "2026-12-05"},
                   {"capa": "santuarios", "tipo": "Santuario de la naturaleza", "areas_en_la_lente": 1,
                    "descarga": "https://ide.mma.gob.cl/centro-de-descargas/57"},
                   {"capa": "parques_marinos", "tipo": "Parque marino", "areas_en_la_lente": 0,
                    "descarga": "https://ide.mma.gob.cl/centro-de-descargas/24"}]}


@pytest.fixture
def lente(tmp_path, monkeypatch):
    d = tmp_path / "calbuco"
    d.mkdir()
    for nombre, datos in (("demo.json", ENTRADAS), ("demo_mar.json", MAR), ("acciones.json", ACCIONES),
                          ("resumen.json", RESUMEN), ("fuentes.json", FUENTES),
                          ("fuentes_acuicultura.json", ACUICULTURA), ("fuentes_areas_protegidas.json", AREAS)):
        (d / nombre).write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(demo, "LENTES", tmp_path)
    return d


def test_preguntas_del_pescador_por_tema(lente):
    casos = {"Vivo en Calbuco. ¿Cuántas salmoneras hay cerca y cuáles quieren crecer?": MAR[0],
             "¿Cómo está el fondo marino donde están las salmoneras de Calbuco?": MAR[1],
             "¿Alguna salmonera de Calbuco ha sido sancionada?": MAR[2]}
    for q, entrada in casos.items():
        r = demo.responder(q, "vecino")
        assert r["respuesta"].startswith(entrada["texto"]), q
        assert r["mapa"] == {"lente": "calbuco", "etiqueta": "Calbuco"}
        assert r["ficha"]["titulo"] == "Ficha · Calbuco"


def test_fondo_marino_trae_la_solicitud_a_sernapesca_y_sus_fuentes(lente):
    r = demo.responder("¿Cómo está el fondo marino en Calbuco?", "vecino")
    assert r["accion"]["destinatario"].endswith("(Sernapesca)")
    assert MAR[1]["por_que"] in r["advertencias"]
    urls = [f["url"] for f in r["fuentes"]]
    assert "https://www.sernapesca.cl/boletin/" in urls
    assert "https://ide.mma.gob.cl/centro-de-descargas/62" in urls  # la capa del humedal que cita la respuesta
    assert "https://ide.mma.gob.cl/centro-de-descargas/57" not in urls  # tiene áreas, pero la respuesta no la cita
    assert "https://geoportal.subpesca.cl/x/MapServer/1" in urls
    assert "https://geoportal.subpesca.cl/caletas/MapServer/0" not in urls  # capa que la respuesta no usa
    assert "https://snifa.sma.gob.cl/DatosAbiertos" not in urls  # no es de SUBPESCA


def test_otras_preguntas_de_calbuco_usan_demo_json(lente):
    r = demo.responder("¿Cómo está el aire en Calbuco?", "vecino")
    assert r["respuesta"].startswith(ENTRADAS[2]["texto"])
    assert r["accion"]  # sin acción propia, va la de Sernapesca
    r = demo.responder("Vivo en Calbuco. ¿Qué proyectos vienen?", "vecino")
    assert r["respuesta"].startswith(ENTRADAS[0]["texto"])


def test_seguimiento_sin_comuna_sigue_en_la_lente_anterior(lente):
    assert demo.responder("¿Alguna ha sido sancionada?", "vecino", "calbuco")["respuesta"].startswith(MAR[2]["texto"])
    assert demo.responder("¿Cómo está el fondo marino donde están?", "vecino",
                          "calbuco")["respuesta"].startswith(MAR[1]["texto"])
    # Mejillones no está en este directorio de prueba: igual responde con su lente (solo el mapa).
    assert demo.responder("¿Cómo está el aire?", "vecino", "mejillones")["mapa"]["lente"] == "mejillones"


def test_sin_lente_o_con_una_desconocida_responde_lo_general(lente):
    for lente_previa in (None, "", "../etc", "otra-comuna"):
        r = demo.responder("¿Alguna ha sido sancionada?", "vecino", lente_previa)
        assert "Puedo ayudarte" in r["respuesta"]


def test_nombrar_otra_comuna_gana_a_la_lente_anterior(lente):
    r = demo.responder("¿Cómo está el aire en Mejillones?", "vecino", "calbuco")
    assert r["mapa"]["lente"] == "mejillones"


def test_el_servidor_pasa_la_lente_anterior(lente):
    c = TestClient(crear_app(modo_demo=True))
    r = c.post("/api/preguntar", json={"pregunta": "¿Alguna ha sido sancionada?", "perfil": "vecino",
                                       "lente": "calbuco"})
    assert r.status_code == 200 and r.json()["respuesta"].startswith(MAR[2]["texto"])
    r = c.post("/api/preguntar", json={"pregunta": "¿Alguna ha sido sancionada?", "perfil": "vecino"})
    assert "Puedo ayudarte" in r.json()["respuesta"]


def test_con_los_datos_reales_de_la_lente():
    """Las tres preguntas del guion del pitch, contra data/lentes/calbuco/ tal como está en el repo."""
    r = demo.responder("Vivo en Calbuco. ¿Cuántas salmoneras hay cerca y cuáles quieren crecer?", "vecino")
    assert "concesiones de acuicultura" in r["respuesta"]
    assert "UTA" in demo.responder("¿Alguna ha sido sancionada?", "vecino", "calbuco")["respuesta"]
    fondo = demo.responder("¿Cómo está el fondo marino donde están?", "vecino", "calbuco")
    assert "Caicaén" in fondo["respuesta"] and "Sernapesca" in fondo["accion"]["destinatario"]
