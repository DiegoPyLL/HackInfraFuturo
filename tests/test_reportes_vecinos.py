"""Capa Calle en el chat (#81): la herramienta reportes_vecinos en el agente y en el MCP. Sin llaves ni red."""

import json

import pytest

from hif import agente, calle, servidor_mcp
from hif.fuentes import Registro

REPORTES = [
    {"id": "r1", "fecha": "2026-12-05T10:00:00+00:00", "lente": "mar", "tema": "olor", "tema_etiqueta": "Olor",
     "gravedad": "media", "texto": "Huele muy fuerte cerca del centro", "lat": -41.79, "lon": -73.10,
     "proyecto": {"id": "seia:900", "nombre": "Centro de cultivo", "lente": "mar", "distancia_m": 300, "ejemplo": False},
     "verificado": False, "ejemplo": True},
    {"id": "r2", "fecha": "2026-12-05T12:00:00+00:00", "lente": "mar", "tema": "mortandad", "tema_etiqueta": "Mortandad",
     "gravedad": "alta", "texto": "Salmones muertos en la playa", "lat": -41.79, "lon": -73.10,
     "proyecto": {"id": "seia:900", "nombre": "Centro de cultivo", "lente": "mar", "distancia_m": 300, "ejemplo": False},
     "verificado": False, "ejemplo": True},
    {"id": "r3", "fecha": "2026-12-04T09:00:00+00:00", "lente": "industria", "tema": "polvo", "tema_etiqueta": "Polvo",
     "gravedad": "baja", "texto": "Mucho polvo", "lat": -23.09, "lon": -70.41, "proyecto": None,
     "verificado": False, "ejemplo": True},
]


@pytest.fixture(autouse=True)
def reportes(tmp_path, monkeypatch):
    archivo = tmp_path / "reportes_vecinos.jsonl"
    archivo.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in REPORTES) + "\n", encoding="utf-8")
    monkeypatch.setattr(calle, "REPORTES", archivo)
    return archivo


def test_el_agente_ofrece_la_herramienta():
    nombres = [h["name"] for h in agente.HERRAMIENTAS]
    assert "reportes_vecinos" in nombres and nombres[-1] == "responder"


def test_el_agente_resume_sin_tomarlos_como_fuente():
    registro = Registro()
    texto, error = agente.Herramientas(registro, servicios=None).ejecutar("reportes_vecinos", {"lente": "mar"})
    d = json.loads(texto)
    assert not error and d["total"] == 2 and "no están verificados" in d["aviso"]
    assert d["por_tema"] == {"Olor": 1, "Mortandad": 1} and d["por_gravedad"]["alta"] == 1
    assert d["reportes"][0]["tema"] == "Mortandad" and all(r["demostracion"] for r in d["reportes"])
    assert not registro.fuentes  # un reporte de vecinos nunca se puede citar como fuente oficial


def test_el_agente_por_proyecto_y_sin_resultados():
    h = agente.Herramientas(Registro(), servicios=None)
    assert json.loads(h.ejecutar("reportes_vecinos", {"id_proyecto": "seia:900"})[0])["total"] == 2
    vacio = json.loads(h.ejecutar("reportes_vecinos", {"lente": "ciudad"})[0])
    assert vacio["total"] == 0 and "No hay reportes" in vacio["nota"] and vacio["aviso"]


def test_el_mcp_publica_la_herramienta():
    d = servidor_mcp.reportes_vecinos(lat=-41.79, lon=-73.10, radio_m=500)
    assert d["total"] == 2 and d["aviso"] and len(d["reportes"]) == 2
    assert servidor_mcp.reportes_vecinos(lente="industria")["total"] == 1
