"""Capitales regionales y Gran Santiago como lentes (hif/lentes/capitales.py, scripts/precargar_capitales.py)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from hif.lentes.capitales import CAPITALES, GRAN_SANTIAGO, PRECARGAS, RESTO
from hif.zona import lentes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_tabla_de_capitales():
    assert len(CAPITALES) == 16
    assert len({c["seia"] for c in CAPITALES.values()}) == 16
    assert all(len(c["cut"]) == 5 and c["cut"].isdigit() for c in CAPITALES.values())
    assert all(-56 < c["lat"] < -17 and -76 < c["lon"] < -66 for c in CAPITALES.values())  # Chile continental
    poblacion = [c["poblacion"] for c in CAPITALES.values()]
    assert poblacion == sorted(poblacion, reverse=True)  # el orden de la precarga


def test_tabla_del_gran_santiago():
    assert len(GRAN_SANTIAGO) == 32 and not {"santiago", "estacion-central"} & set(GRAN_SANTIAGO)
    assert all(c["cut"].startswith("13") and c["sinca"] == "M" and c["dga"] == "XIII" for c in GRAN_SANTIAGO.values())
    assert len({c["seia"] for c in PRECARGAS.values()}) == len(PRECARGAS) == 48 + len(RESTO) == 341
    poblacion = [c["poblacion"] for c in GRAN_SANTIAGO.values()]
    assert poblacion == sorted(poblacion, reverse=True)


def test_los_slugs_son_los_del_motor():
    # hif.zona.lentes.precarga_para busca la carpeta por slug(comuna): si no calzan, la lente no se encuentra
    assert all(lentes.slug(c["comuna"]) == s for s, c in PRECARGAS.items())


def test_los_scripts_de_capas_conocen_todas():
    import precargar_base_offline as base
    import precargar_cobertura as cobertura
    import precargar_seguridad as seguridad
    assert set(PRECARGAS) <= set(base.CENTROS) and set(PRECARGAS) <= set(seguridad.CUT_Y_NOMBRE)
    assert set(PRECARGAS) <= set(cobertura.CUT)
    assert set(base.LENTES) == {"estacion-central", "mejillones", "calbuco", "colina"}  # lo que corre por defecto


@pytest.mark.skipif(not (lentes.DATOS / "santiago" / "resumen.json").is_file(), reason="Santiago no está precargada")
def test_el_globo_usa_la_capital_precargada():
    # El motor del globo descubre solo data/lentes/<slug>/resumen.json (lentes.precargas): sin registro aparte.
    assert lentes.precarga_para("Santiago")["slug"] == "santiago"
    assert lentes.precarga_para("Estación Central")["slug"] == "estacion-central"  # la comuna, no su capital


@pytest.mark.skipif(not (lentes.DATOS / "talca" / "resumen.json").is_file(), reason="Talca no está precargada")
def test_talca_no_toma_talcahuano():
    assert lentes.precarga_para("Talca")["slug"] == "talca"
    assert (lentes.precarga_para("Talcahuano") or {}).get("slug") != "talca"


@pytest.mark.skipif(not (lentes.DATOS / "vitacura" / "resumen.json").is_file(), reason="Vitacura no está precargada")
def test_manda_la_comuna_que_se_nombra_primero():
    from hif.zona import clasificar
    assert clasificar._lugar_en("Vivo en Vitacura, Santiago. ¿Qué proyectos vienen?") == "Vitacura"
    assert clasificar._lugar_en("¿Qué se construye en Puente Alto?") == "Puente Alto"


def test_los_data_centers_sin_lugar_siguen_en_colina():
    assert (lentes.precarga_data_centers() or {}).get("slug") in (None, "colina")
