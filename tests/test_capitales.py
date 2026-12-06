"""Capitales regionales como lentes (hif/lentes/capitales.py, scripts/precargar_capitales.py)."""
from __future__ import annotations

import pytest

from chatbot import demo
from hif.lentes.capitales import CAPITALES


def test_tabla_de_capitales():
    assert len(CAPITALES) == 16
    assert len({c["seia"] for c in CAPITALES.values()}) == 16
    assert all(len(c["cut"]) == 5 and c["cut"].isdigit() for c in CAPITALES.values())
    assert all(-56 < c["lat"] < -17 and -76 < c["lon"] < -66 for c in CAPITALES.values())  # Chile continental
    poblacion = [c["poblacion"] for c in CAPITALES.values()]
    assert poblacion == sorted(poblacion, reverse=True)  # el orden de la precarga


@pytest.mark.skipif("santiago" not in demo.CAPITALES_DEMO, reason="Santiago no está precargada")
def test_demo_responde_con_la_capital_nombrada():
    assert demo.responder("¿Qué proyectos vienen en Santiago?", "vecino")["mapa"]["lente"] == "santiago"
    # Estación Central manda aunque la pregunta diga «Santiago»
    r = demo.responder("Vivo en Estación Central, Santiago. ¿Qué proyectos vienen?", "vecino")
    assert r["mapa"]["lente"] == "estacion-central"


@pytest.mark.skipif("talca" not in demo.CAPITALES_DEMO, reason="Talca no está precargada")
def test_talca_no_toma_talcahuano():
    assert not demo.CAPITALES_DEMO["talca"].search("proyectos en talcahuano")
    assert demo.CAPITALES_DEMO["talca"].search("proyectos en talca")
