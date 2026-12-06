"""Chat en --demo, lente Mar (Calbuco): cada pregunta del mar responde con su entrada de demo_mar.json. Sin red."""
from __future__ import annotations

import pytest

from chatbot import demo

if not demo._leer_lente("calbuco", "demo_mar.json"):
    pytest.skip("la lente Calbuco no tiene demo_mar.json precargado", allow_module_level=True)


def _titulos(r: dict) -> list[str]:
    return [f["titulo"] for f in r["fuentes"]]


def test_sanciones_usa_la_respuesta_del_mar_con_los_hechos():
    r = demo.responder("¿Alguna salmonera de Calbuco ha sido sancionada?", "vecino")
    assert r["respuesta"].startswith("Sí. La SMA tiene")
    assert "Qué incumplió, según la ficha de SNIFA" in r["respuesta"]
    assert any(t.startswith("SUBPESCA") for t in _titulos(r))
    assert any("fichas de procedimientos sancionatorios" in t for t in _titulos(r))
    # sugiere las otras dos preguntas del mar, no la misma
    assert "«¿Cuántas salmoneras hay en Calbuco y cuáles quieren crecer?»" in r["respuesta"]
    assert "«¿Alguna salmonera de Calbuco ha sido sancionada?»" not in r["respuesta"]


def test_fondo_marino_dice_que_no_hay_dato_por_centro():
    r = demo.responder("¿Cómo está el fondo marino donde están las salmoneras de Calbuco?", "vecino")
    assert r["respuesta"].startswith("No hay dato público por centro")
    assert any(t.startswith("Ministerio del Medio Ambiente") for t in _titulos(r))


def test_cumplen_sigue_con_toda_la_sma_de_la_comuna():
    r = demo.responder("¿Las empresas de Calbuco cumplen lo que prometieron?", "vecino")
    assert r["respuesta"].startswith("La SMA fiscaliza") and "Qué incumplieron" in r["respuesta"]


def test_pregunta_general_sigue_igual():
    r = demo.responder("¿Qué pasa con las salmoneras en Calbuco?", "vecino")
    assert r["respuesta"].startswith("Calbuco tiene") and r["mapa"]["lente"] == "calbuco"
    assert r.get("accion", {}).get("destinatario")
