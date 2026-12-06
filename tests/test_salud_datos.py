"""Salud de los datos (hif/zona/salud_datos.py): estados por comuna y dato, alertas y lo que se guarda.

Dos comunas de juguete en regiones distintas: «Norte» (región 02) con su lente precargada y «Sur» (región 10) sin lente.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from hif.zona import salud_datos as sd


def _cuadro(lon0: float, lat0: float, lado: float = 1.0) -> dict:
    return {"type": "Polygon", "coordinates": [[[lon0, lat0], [lon0 + lado, lat0], [lon0 + lado, lat0 + lado],
                                                [lon0, lat0 + lado], [lon0, lat0]]]}


def _escribir(ruta: Path, dato) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(dato, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def mundo(tmp_path, monkeypatch):
    lentes, comunas, salud = tmp_path / "lentes", tmp_path / "comunas", tmp_path / "salud"
    monkeypatch.setattr(sd, "LENTES_DIR", lentes)
    monkeypatch.setattr(sd, "COMUNAS_DIR", comunas)
    monkeypatch.setattr(sd, "SALUD_DIR", salud)
    monkeypatch.setattr(sd, "ESTADO", salud / "estado.json")
    monkeypatch.setattr(sd, "HISTORIAL", salud / "historial.jsonl")
    sd.poligonos.cache_clear()
    sd.limites.cache_clear()
    sd._cache.update({"mtime": None, "datos": None})

    _escribir(comunas / "limites" / "02.geojson", {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": _cuadro(-70.5, -23.5),
         "properties": {"cut": "02101", "comuna": "Norte", "cut_reg": "02"}}]})
    _escribir(comunas / "limites" / "10.geojson", {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": _cuadro(-73.5, -42.0),
         "properties": {"cut": "10101", "comuna": "Sur", "cut_reg": "10"}}]})
    _escribir(comunas / "indice.json", {"comunas": {
        "02101": {"comuna": "Norte", "region": "Antofagasta", "poblacion": 1000,
                  "valores": {"salud_aps": 0.0, "colegios": None, "mp25": 0.0}},
        "10101": {"comuna": "Sur", "region": "Los Lagos", "poblacion": 500, "valores": {"salud_aps": 2.0}}}})
    _escribir(comunas / "precios.json", {"comunas": {}})

    norte = lentes / "norte"
    _escribir(norte / "seguridad.json", {"cut": "02101", "cead": {"corte": "2025-12-31"}})
    _escribir(norte / "fuentes.json", [
        {"id": "seia", "registros": 2, "leido": "2026-12-05"},
        {"id": "sma", "registros": {"UF": 3}, "leido": "2026-12-05"},
        {"id": "relaves", "registros": 0, "leido": "2026-12-05"},
        {"id": "censo2024", "registros": ["tabla"], "leido": "2026-12-05"}])
    _escribir(norte / "resumen.json", {"seia": {"proyectos": 2}, "sma": {"unidades": 3, "sancionatorios": 0},
                                       "censo": {"poblacion": 1000}, "relaves": {"en_comuna": 0, "cercanos": 1,
                                                                                 "radio_km": 25}})
    _escribir(norte / "seia_proyectos.json", [{"id": "1"}, {"id": "2"}])
    _escribir(norte / "sma_unidades.json", [
        # una salmonera bien ubicada en el norte: no es error, no se alerta
        {"nombre": "Centro de cultivo", "subcategoria": "Centro de engorda de salmones", "lat": -23.0, "lon": -70.0},
        # una unidad que dice estar en Norte pero sus coordenadas caen en Sur (otra región): sí se alerta
        {"nombre": "Planta mal ubicada", "categoria": "Minería", "lat": -41.5, "lon": -73.0},
        # coordenadas vacías o invertidas
        {"nombre": "Coordenada rara", "lat": 0.0, "lon": 0.0},
    ])
    _escribir(norte / "salud.geojson", {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"categoria": "aps"}, "geometry": None}]})
    _escribir(norte / "aire.json", {"estaciones_en_comuna": 0, "estaciones": [], "radio_km": 10})
    _escribir(norte / "calidad_agua.geojson", {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"mediciones": []}, "geometry": None}]})
    return tmp_path


def _celda(m: dict, cut: str, dato: str) -> list:
    return m["comunas"][cut]["celdas"][dato]


def test_sin_precarga_es_falta_y_nunca_cero(mundo):
    m = sd.calcular()
    for dato in ("seia", "relaves", "aire", "acuicultura", "mineria", "salud"):
        assert _celda(m, "10101", dato)[0] == "falta", dato
    # Norte sí tiene precarga, pero minería y acuicultura no se guardan por comuna: falta, no «no hay»
    assert _celda(m, "02101", "mineria")[0] == "falta"
    assert _celda(m, "02101", "acuicultura")[0] == "falta"


def test_cero_solo_si_la_fuente_se_consulto(mundo):
    m = sd.calcular()
    assert _celda(m, "02101", "relaves")[0] == "cero"
    assert _celda(m, "02101", "aire")[0] == "cero"
    assert _celda(m, "02101", "ind_mp25")[0] == "cero"       # el RETC es obligatorio: 0 es un dato
    assert _celda(m, "02101", "ind_colegios")[0] == "falta"  # None en el índice: no cruzó, no es cero
    assert _celda(m, "02101", "seia")[:2] == ["con_dato", 2]


def test_no_publicado(mundo):
    m = sd.calcular()
    assert _celda(m, "02101", "agua_resultados")[0] == "no_publicado"
    assert _celda(m, "02101", "sosafe")[0] == "no_publicado"
    assert _celda(m, "10101", "sosafe")[0] == "no_publicado"


def test_contradiccion_entre_fuentes(mundo):
    m = sd.calcular()
    celda = _celda(m, "02101", "ind_salud_aps")
    assert celda[0] == "revisar"
    assert any(a["tipo"] == "contradiccion" and a["dato"] == "ind_salud_aps" for a in m["alertas"])


def test_ubicaciones_por_geometria_no_por_supuestos(mundo):
    m = sd.calcular()
    alertas = {a["nombre"].split(" (")[0]: a["tipo"] for a in m["alertas"] if a.get("nombre")}
    assert "Centro de cultivo" not in alertas  # salmonera en el norte, dentro de su comuna: no es error
    assert alertas["Planta mal ubicada"] == "otra_region"
    assert alertas["Coordenada rara"] == "coordenada_imposible"
    assert m["comunas"]["02101"]["ubicaciones"] == 2


def test_un_archivo_roto_no_tumba_la_medicion(mundo):
    (mundo / "lentes" / "norte" / "conectividad.json").write_text('{"residenciales": "muchas"}', encoding="utf-8")
    m = sd.calcular()
    assert _celda(m, "02101", "internet_fija")[0] == "revisar"
    assert _celda(m, "02101", "seia")[0] == "con_dato"


def test_guardar_y_historial_solo_si_cambia(mundo):
    m = sd.calcular()
    assert sd.guardar(m) is True
    assert sd.guardar(sd.calcular()) is False  # mismos totales: no suma línea
    assert len(sd.historial()) == 1
    (mundo / "lentes" / "norte" / "luz.json").write_text('{"anio": 2025}', encoding="utf-8")
    assert sd.guardar(sd.calcular()) is True
    assert len(sd.historial()) == 2
    guardado = json.loads(sd.ESTADO.read_text(encoding="utf-8"))
    assert guardado["comunas"]["02101"]["celdas"]["luz"][0] == "con_dato"
    assert sd.estado()["generado"] == guardado["generado"]


def test_compactar_no_pierde_el_detalle(mundo):
    m = sd.calcular()
    sosafe = next(d for d in m["datos"] if d["id"] == "sosafe")
    celda = _celda(m, "10101", "sosafe")
    texto = celda[2] if len(celda) > 2 else sosafe["comun"].get(celda[0], "")
    assert "SoSafe" in texto
