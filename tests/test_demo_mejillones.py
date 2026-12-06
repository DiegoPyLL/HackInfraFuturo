"""Modo demo del chat con la lente Mejillones (#35): respuestas, ficha, fuentes y acción desde data/lentes/mejillones/."""
from __future__ import annotations

import json

import pytest
from starlette.testclient import TestClient

from chatbot import demo
from chatbot.servidor import crear_app

ENTRADAS = [
    {"pregunta": "p0", "texto": "Proyectos: 650 en el SEIA.", "fuentes": ["seia", "censo2024"],
     "en_calificacion": [{"id": "999", "nombre": "Hidrógeno Verde Z", "titular": "H2 SpA"}]},
    {"pregunta": "p1", "texto": "La SMA fiscaliza 96 instalaciones.", "fuentes": ["sma"]},
    {"pregunta": "p2", "texto": "Hoy se mide NO₂.", "fuentes": ["sinca"], "advertencia": "Promedios orientativos."},
    {"pregunta": "p3", "texto": "3 derechos de agua.", "fuentes": ["dga", "seia"]},
]
RESUMEN = {
    "seia": {"proyectos": 650, "en_calificacion": 7}, "sma": {"unidades": 96, "sancionatorios": 12},
    "censo": {"poblacion": 14084, "hogares": 4740}, "relaves": {"en_comuna": 1, "por_estado": {"INACTIVO": 1}},
    "aire": {"parametros_medidos_hoy_en_comuna": ["NO₂"], "parametros_que_se_dejaron_de_medir_en_comuna": ["SO₂"]},
    "agua": {"derechos": 3, "caudal_total_l_s": 9.6},
    "promesa_vs_historial": [{"unidad": "PUERTO DE MEJILLONES", "sancionatorios": [
        {"expediente": "D-127-2020", "estado": "Programa de Cumplimiento en ejecución"}]}],
}
FUENTES = [{"id": i, "nombre": f"Fuente {i} (https://{i}.cl)", "leido": "2026-12-05"}
           for i in ("seia", "sma", "sinca", "censo2024", "relaves", "dga")]


@pytest.fixture
def lente(tmp_path, monkeypatch):
    d = tmp_path / "mejillones"
    d.mkdir()
    for nombre, datos in (("demo.json", ENTRADAS), ("resumen.json", RESUMEN), ("fuentes.json", FUENTES)):
        (d / nombre).write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(demo, "LENTES", tmp_path)
    return d


def test_cada_sugerencia_responde_su_tema(lente):
    for i, q in enumerate(demo.SUGERENCIAS_MEJILLONES):
        r = demo.responder(q, "vecino")
        assert r["respuesta"].startswith(ENTRADAS[i]["texto"]) and r["mapa"]["lente"] == "mejillones"
        assert q not in r["respuesta"]  # no se sugiere a sí misma
        assert all("Mejillones" in s for s in demo.SUGERENCIAS_MEJILLONES)  # sin historial: deben nombrar la comuna


def test_fuentes_de_la_respuesta_y_advertencia(lente):
    r = demo.responder("¿Cómo está el aire en Mejillones?", "vecino")
    assert [f["url"] for f in r["fuentes"]] == ["https://sinca.cl"]
    assert "Promedios orientativos." in r["advertencias"]
    assert r["accion"]["destinatario"].startswith("Ministerio del Medio Ambiente") and "SO₂" in r["accion"]["borrador"]


def test_ficha_y_acciones_con_datos(lente):
    r = demo.responder("Vivo en Mejillones. ¿Qué van a construir?", "vecino")  # «construir» no cae en Estación Central
    assert r["mapa"]["lente"] == "mejillones"
    capas = {c["titulo"]: c["items"] for c in r["ficha"]["capas"]}
    assert set(capas) == {"Territorio", "Sociedad", "Ambiente"}
    assert capas["Sociedad"][0]["valor"] == "14.084" and capas["Sociedad"][0]["fecha"] == "2026-12-05"
    assert "Hidrógeno Verde Z" in r["accion"]["borrador"] and "[TU NOMBRE]" in r["accion"]["borrador"]
    r = demo.responder("¿Las empresas de Mejillones cumplen?", "vecino")
    assert "D-127-2020" in r["accion"]["borrador"]
    assert "accion" not in demo.responder("¿Y el agua en Mejillones?", "vecino")


def test_sin_datos_responde_solo_con_el_mapa(tmp_path, monkeypatch):
    monkeypatch.setattr(demo, "LENTES", tmp_path)
    r = demo.responder("¿Qué hay en Mejillones?", "vecino")
    assert r["mapa"]["lente"] == "mejillones" and "ficha" not in r


def test_por_la_api_con_los_datos_reales():
    r = TestClient(crear_app(modo_demo=True)).post(
        "/api/preguntar", json={"pregunta": "¿Cómo está el aire en Mejillones?", "perfil": "vecino"}).json()
    assert r["mapa"]["lente"] == "mejillones" and r["fuentes"] and r["ficha"]["capas"]
