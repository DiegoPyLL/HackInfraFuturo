"""Fichas SNIFA (hif.lentes.snifa): parseo de dos fichas reales, enriquecimiento de la lente y texto de la demo. Sin red."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from hif.lentes import demo, snifa

FIXTURES = Path(__file__).parent / "fixtures" / "snifa"


def _ficha(i: str) -> dict:
    return snifa.parsear_ficha((FIXTURES / f"{i}.md").read_text(encoding="utf-8"))


def test_ficha_en_curso_con_resolucion_dictada():
    f = _ficha("1909")  # F-020-2019, alumbrado público de Mejillones
    assert (f["expediente"], f["estado"], f["inicio"], f["termino"]) == ("F-020-2019", "En curso", "2019-06-17", "")
    assert f["titular"] == "ILUSTRE MUNICIPALIDAD DE MEJILLONES"
    assert f["unidad"]["link"].endswith("/UnidadFiscalizable/Ficha/15996")
    assert [h["clasificacion"] for h in f["hechos"]] == ["leve", "leve", "leve"]
    assert f["hechos"][0]["instrumentos"][0] | {"link": ""} == {"sigla": "NE", "numero": "43/2013", "link": ""}
    assert f["hechos"][2]["instrumentos"][0]["nombre"] == "Requerimientos de Información"
    assert f["hechos"][0]["infraccion"].startswith("h) El incumplimiento de las Normas de Emisión")
    assert f["documentos"] == 26
    assert f["formulacion_cargos"]["fecha"] == "2019-06-17"
    assert f["resolucion"]["nombre"] == "Res. Ex. N° 2478/2026 resuelve procedimiento sancionatorio"
    assert f["ultimo_documento"]["fecha"] == "2026-09-11"
    assert f["multa_uta"] is None


def test_ficha_con_sancion_rca_y_multa_por_hecho():
    f = _ficha("1809")  # D-103-2018, escape de salmones en Punta Redonda (Calbuco)
    assert (f["estado"], f["multa_uta"], f["estado_pago"]) == ("Terminado - Sanción", 8914.0, "Pagada")
    assert f["titular"] == "MOWI CHILE S.A."
    h = f["hechos"][0]
    assert h["clasificacion"] == "gravísima" and h["multa_uta"] == 8909.0
    assert snifa.infringe_rca(h) == ["RCA 2040/2001", "RCA 539/2011"]
    assert h["instrumentos"][0]["link"].startswith("http://seia.sea.gob.cl/expediente/ficha/")
    assert "escape masivo" in h["hecho"] and "\n1. Utilización de correntometría" in h["hecho"]
    assert snifa.gravedad_max(f["hechos"]) == "gravísima"


@pytest.mark.parametrize("nombre, esperado", [
    ("CARLOS PEREZ SOTO", snifa.PERSONA), ("Irving Shanks Ordenes", snifa.PERSONA),
    ("MOWI CHILE S.A.", "MOWI CHILE S.A."), ("ILUSTRE MUNICIPALIDAD DE MEJILLONES", "ILUSTRE MUNICIPALIDAD DE MEJILLONES"),
    ("MINISTERIO DE OBRAS PUBLICAS", "MINISTERIO DE OBRAS PUBLICAS"), ("ENGIE ENERGIA CHILE", "ENGIE ENERGIA CHILE"),
    ("", ""),
])
def test_a_una_persona_natural_no_se_la_nombra(nombre, esperado):
    assert snifa.titular(nombre) == esperado


def test_descargar_usa_la_cache_y_reintenta_ante_429(tmp_path, monkeypatch):
    monkeypatch.setattr(snifa.time, "sleep", lambda s: None)
    llamadas = []

    def scrape(url):
        llamadas.append(url)
        if len(llamadas) == 1:
            raise RuntimeError("HTTP 429: Rate limit exceeded… please retry after 3s")
        return {"markdown": (FIXTURES / "1909.md").read_text(encoding="utf-8")}

    snifa.descargar(["1909"], tmp_path, scrape=scrape)
    assert llamadas == [snifa.URL_FICHA.format("1909")] * 2
    assert (tmp_path / "1909.md").exists() and (tmp_path / "1909.leido").exists()
    snifa.descargar(["1909"], tmp_path, scrape=scrape)  # ya está en caché: no vuelve a leer
    assert len(llamadas) == 2


def test_descargar_falla_si_la_ficha_no_trae_expediente(tmp_path, monkeypatch):
    monkeypatch.setattr(snifa.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError, match="no trajo el expediente"):
        snifa.descargar(["1"], tmp_path, scrape=lambda url: {"markdown": "Acceso denegado"})


def _lente(tmp_path: Path) -> Path:
    """Lente mínima: una unidad con el sancionatorio 1809 en resumen.json y proyectos.geojson."""
    s = {"expediente": "D-103-2018", "tipo": "Denuncia", "estado": "Terminado - Sanción", "inicio": "31-10-2018",
         "pdc": "No", "multa_uta": 8914.0, "link": "https://snifa.sma.gob.cl/Sancionatorio/Ficha/1809"}
    res = {"lente": "x", "comuna": "Calbuco", "sma": {"unidades": 1, "fiscalizaciones": 1, "sancionatorios": 1},
           "promesa_vs_historial": [{"unidad": "CES PUNTA REDONDA (RNA 102833)", "sancionatorios": [dict(s)]}]}
    geo = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": None, "properties": {"tipo": "unidad_sma", "sancionatorios": [dict(s)]}}]}
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "resumen.json").write_text(json.dumps(res), encoding="utf-8")
    (tmp_path / "proyectos.geojson").write_text(json.dumps(geo), encoding="utf-8")
    (tmp_path / "fuentes.json").write_text("[]", encoding="utf-8")
    return tmp_path


def test_enriquecer_suma_los_hechos_y_la_demo_los_cuenta(tmp_path):
    destino, cache = _lente(tmp_path / "lente"), tmp_path / "cache"
    assert snifa.enriquecer(destino) is None  # sin sancionatorios_snifa.json no hace nada
    cache.mkdir()
    shutil.copy(FIXTURES / "1809.md", cache / "1809.md")
    (cache / "1809.leido").write_text("2026-12-05", encoding="utf-8")

    snifa.guardar(destino, snifa.leer_cache(snifa.ids_lente(destino), cache))
    r = snifa.enriquecer(destino)
    snifa.enriquecer(destino)  # idempotente
    assert r == {"fichas": 1, "hechos": 2, "por_clasificacion": {"gravísima": 1, "grave": 0, "leve": 1},
                 "hechos_que_infringen_rca": 2, "leido": "2026-12-05"}

    res = json.loads((destino / "resumen.json").read_text(encoding="utf-8"))
    s = res["promesa_vs_historial"][0]["sancionatorios"][0]
    assert s["gravedad_max"] == "gravísima" and len(s["hechos"]) == 2 and s["estado_pago"] == "Pagada"
    assert s["expediente"] == "D-103-2018" and s["multa_uta"] == 8914.0  # lo del CSV se conserva
    geo = json.loads((destino / "proyectos.geojson").read_text(encoding="utf-8"))
    assert geo["features"][0]["properties"]["sancionatorios"][0]["gravedad_max"] == "gravísima"
    fuentes = json.loads((destino / "fuentes.json").read_text(encoding="utf-8"))
    assert fuentes == [{"id": "snifa_fichas", "nombre": snifa.FUENTE, "leido": "2026-12-05",
                        "archivo": snifa.ARCHIVO, "registros": 1}]

    texto = demo.que_incumplieron(res["promesa_vs_historial"])
    assert "la SMA consideró 2 hechos (1 gravísimo y 1 leve); 2 incumplen una RCA" in texto
    assert "Ces Punta Redonda (Rna 102833) (D-103-2018, gravísimo, incumple las RCA 2040/2001 y 539/2011, " \
           "multa de 8.909 UTA por este hecho (8.914 UTA en total), pagada)" in texto
    assert "escape masivo ejemplares desde el Centro»" in texto and "correntometría" not in texto
    assert "snifa_fichas" in demo.cumplen(res)["fuentes"]


def test_ids_lente_suma_los_sancionatorios_de_las_concesiones(tmp_path):
    destino = _lente(tmp_path)  # resumen.json cita la ficha 1809
    conc = {"type": "FeatureCollection", "features": [
        {"properties": {"sma_sancionatorios": [{"url": "https://snifa.sma.gob.cl/Sancionatorio/Ficha/1247"},
                                               {"url": "https://snifa.sma.gob.cl/Sancionatorio/Ficha/1809"}]}},
        {"properties": {}}]}
    (destino / "concesiones_acuicultura.geojson").write_text(json.dumps(conc), encoding="utf-8")
    assert snifa.ids_lente(destino) == ["1809", "1247"]


def test_sin_fichas_la_respuesta_queda_como_antes(tmp_path):
    res = json.loads((_lente(tmp_path) / "resumen.json").read_text(encoding="utf-8"))
    assert demo.que_incumplieron(res["promesa_vs_historial"]) == ""
    assert demo.cumplen(res)["fuentes"] == ["sma", "seia"]


def test_la_fuente_tiene_el_formato_que_lista_el_chat():
    """Formato «Nombre (https://…)», con la URL al final, el que listaba el chat «Lo que viene»."""
    import re
    m = re.match(r"^(.*?)\s*\((https?://[^)\s]+)\)\s*$", snifa.FUENTE)
    assert m and m[2] == "https://snifa.sma.gob.cl/Sancionatorio"
