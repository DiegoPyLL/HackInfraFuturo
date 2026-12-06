"""Modo demo del chat con la lente Estación Central (#34): pregunta legal con datos reales y preguntas por tema."""
from __future__ import annotations

from chatbot import demo

LEGAL = "Vivo cerca del Metro San Alberto Hurtado, en Estación Central. ¿Pueden construir un edificio de 30 pisos al lado?"


def test_pregunta_legal_con_mapa_y_ficha_reales():
    r = demo.responder(LEGAL, "vecino")
    assert r["citas"][0]["articulo"] == "Artículo 116"  # la respuesta legal se mantiene
    assert r["accion"]["titulo"] == "Pedir el Certificado de Informaciones Previas"
    assert r["mapa"]["lente"] == "estacion-central" and "puntos" not in r["mapa"]  # sin proyectos de ejemplo
    capas = {c["titulo"]: c["items"] for c in r["ficha"]["capas"]}
    assert capas["Territorio"][0]["dato"] == "Altura máxima"
    assert not any("ejemplo" in str(i["valor"]) for items in capas.values() for i in items)
    assert "no pasan por el SEIA" in r["respuesta"]
    assert any(f["titulo"].startswith("SEIA") for f in r["fuentes"])


def test_preguntas_por_tema_nombran_la_comuna():
    for i, q in enumerate(demo.SUGERENCIAS_ESTACION_CENTRAL):
        r = demo.responder(q, "vecino")
        assert r["mapa"]["lente"] == "estacion-central" and r["ficha"]["titulo"] == "Ficha · Estación Central"
        assert "citas" in r and not r["citas"]
    aire = demo.responder("¿Cómo está el aire en Estación Central?", "vecino")
    assert "Parque O'Higgins" in aire["respuesta"]
    assert aire["accion"]["titulo"] == "Pedir una estación de monitoreo en la comuna"


def test_sin_datos_vuelve_al_ejemplo(tmp_path, monkeypatch):
    monkeypatch.setattr(demo, "LENTES", tmp_path)
    r = demo.responder(LEGAL, "vecino")
    assert r["mapa"]["puntos"] and r["ficha"]["titulo"].startswith("Ficha · Metro San Alberto Hurtado")
    assert demo.responder("¿Cómo está el aire en Estación Central?", "vecino")["mapa"]["lente"] == "estacion-central"
