"""Guion y carga de los reportes de demo de la Capa Calle (#82). Sin red ni créditos (--sin-voz)."""

import csv
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from hif import calle

RAIZ = Path(__file__).resolve().parent.parent
GUION = RAIZ / "docs" / "demo" / "reportes-calle.csv"


@pytest.fixture
def script(tmp_path, monkeypatch):
    monkeypatch.setattr(calle, "REPORTES", tmp_path / "reportes_vecinos.jsonl")
    spec = importlib.util.spec_from_file_location("cargar_audios", RAIZ / "scripts" / "cargar_audios.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def correr(script, monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["cargar_audios.py", *args])
    return script.main()


def test_el_guion_se_clasifica_como_se_espera():
    for f in csv.DictReader(GUION.open(encoding="utf-8")):
        r = calle.procesar_reporte(texto=f["texto"], lente=f["lente"], guardar=False,
                                   id_proyecto=f["proyecto"] or None,
                                   lat=float(f["lat"]) if f["lat"] else None, lon=float(f["lon"]) if f["lon"] else None)
        assert f"{r['tema_etiqueta']} · {r['gravedad']}" == f["esperado"], f["texto"]


def test_carga_como_demostracion_y_se_borra_despues(script, monkeypatch):
    hoy = datetime.now(timezone.utc).isoformat(timespec="seconds")  # una fecha fija vencería a los 90 días (#100)
    real = {"id": "real1", "fecha": hoy, "lente": "mar", "tema": "olor", "tema_etiqueta": "Olor",
            "gravedad": "baja", "texto": "x", "lat": -41.78, "lon": -73.15, "proyecto": None, "ejemplo": False}
    calle.REPORTES.write_text(json.dumps(real) + "\n", encoding="utf-8")
    assert correr(script, monkeypatch, str(GUION), "--sin-voz") == 0
    guardados = calle.listar_reportes()
    assert len(guardados) == 25 and sum(r["ejemplo"] for r in guardados) == 24
    assert {r["lente"] for r in guardados if r["ejemplo"]} == {"ciudad", "industria", "mar"}

    assert correr(script, monkeypatch, "--borrar-demo") == 0
    assert [r["id"] for r in calle.listar_reportes()] == ["real1"]  # el reporte real se queda


def test_sin_csv_ni_borrar_falla(script, monkeypatch):
    with pytest.raises(SystemExit):
        correr(script, monkeypatch)
