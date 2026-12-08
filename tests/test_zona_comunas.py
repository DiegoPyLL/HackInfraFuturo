"""Comunas comparadas en el globo (#128): data/comunas/ precargado, hif/zona/comunas.py y GET /api/comunas. Sin red."""
import pytest
from starlette.testclient import TestClient

from hif.zona import cercanos, comunas, indice


def test_la_region_de_mejillones_trae_sus_nueve_comunas_con_limite_y_datos():
    m = comunas.mapa(comuna="Mejillones")
    assert m["disponible"] and m["region"] == "02" and m["region_nombre"] == "Antofagasta"
    feats = m["geojson"]["features"]
    assert len(feats) == 9 and {f["geometry"]["type"] for f in feats} <= {"Polygon", "MultiPolygon"}
    mej = next(f["properties"] for f in feats if f["properties"]["comuna"] == "Mejillones")
    assert mej["cut"] == "02102" and mej["valores"]["delitos"] > 0
    assert 0 <= mej["percentiles"]["delitos"] <= 100 and 0 <= mej["rangos"]["seguridad"] <= 100
    assert mej["lugar"] and mej["de"] == 346


def test_todo_chile_y_region_por_codigo():
    todas = comunas.mapa(region="todas")
    assert todas["region"] == "todas" and todas["region_nombre"] == "Todo Chile"
    assert len(todas["geojson"]["features"]) >= 340
    rm = comunas.mapa(region="13")
    assert rm["region_nombre"].startswith("Metropolitana") and len(rm["geojson"]["features"]) == 52
    assert comunas.mapa(region="99")["disponible"] is False


def test_cada_indicador_que_se_ofrece_trae_fuente_y_fecha():
    inds = comunas.indicadores()
    assert inds[0]["id"] == "puntaje" and any(i["id"] == "dim:seguridad" for i in inds)
    for i in inds:
        if i["tipo"] == "indicador":
            assert i["fuente"] and i["fecha"] and i["unidad"]
    delitos = next(i for i in inds if i["id"] == "delitos")
    assert "denuncias" in delitos["advertencia"]


def test_los_rangos_van_de_0_a_100_y_mas_es_mejor():
    m = comunas.mapa(region="13")
    for f in m["geojson"]["features"]:
        for v in f["properties"]["rangos"].values():
            assert 0 <= v <= 100
    # en seguridad, la comuna con menos casos policiales por habitante de la región queda más arriba
    con_dato = [f["properties"] for f in m["geojson"]["features"] if f["properties"]["valores"]["delitos"]]
    menos = min(con_dato, key=lambda p: p["valores"]["delitos"])
    mas = max(con_dato, key=lambda p: p["valores"]["delitos"])
    assert menos["percentiles"]["delitos"] > mas["percentiles"]["delitos"]


def test_sin_precarga_dice_que_no_esta(monkeypatch, tmp_path):
    monkeypatch.setattr(comunas, "CARPETA", tmp_path)
    comunas._indice.cache_clear()
    try:
        m = comunas.mapa(comuna="Mejillones")
        assert m["disponible"] is False and "precargar_comunas" in m["motivo"]
    finally:
        comunas._indice.cache_clear()


def test_ruta_api_comunas():
    from hif.zona import api
    r = TestClient(api.app).get("/api/comunas", params={"comuna": "Mejillones"})
    assert r.status_code == 200 and r.json()["region"] == "02"


def test_una_base_que_falta_es_sin_dato_y_no_cero(monkeypatch):
    """Sin data/nacional/escuelas.csv (el MINEDUC respondió 429), los colegios quedan sin dato, no en 0."""
    real = cercanos.tabla

    def sin_escuelas(nombre):
        return () if nombre == "escuelas" else real(nombre)

    monkeypatch.setattr(cercanos, "tabla", sin_escuelas)
    indice.valores.cache_clear()
    try:
        v = indice.valores()
        if not v:
            pytest.skip("Sin data/nacional/: el índice no se puede calcular en esta máquina")
        assert all(x["colegios"] is None for x in v.values())
    finally:
        indice.valores.cache_clear()


def test_contorno_de_la_region_solo_cuando_se_compara_una():
    """El globo dibuja una línea gruesa alrededor de la región que se compara (data/comunas/contornos.json). En todo
    Chile no va: son dieciséis contornos y cientos de islas."""
    una = comunas.mapa(region="13")
    assert una["disponible"] and len(una["contornos"]) >= 1
    for anillo in una["contornos"]:
        assert len(anillo) >= 4 and anillo[0] == anillo[-1], "cada anillo cierra donde empezó"
        assert all(-76 < lon < -66 and -56 < lat < -17 for lon, lat in anillo)
    # la región de una comuna es la misma que pedirla por código
    assert comunas.mapa(comuna="Santiago")["contornos"] == una["contornos"]
    assert comunas.mapa(region="todas")["contornos"] == []


def test_hay_contorno_para_las_16_regiones():
    assert {r["cut_reg"] for r in comunas.regiones()} == set(comunas._contornos())
