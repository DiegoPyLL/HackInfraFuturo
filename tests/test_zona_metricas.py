"""Métricas (hif/zona/metricas.py): región, ciudad, certeza de los datos y pruebas automáticas."""

from hif.zona import metricas


def test_region_y_ciudad():
    assert metricas._region("calbuco") == "Los Lagos"
    assert metricas._region("maipu") == "Metropolitana"
    assert metricas._region("temuco") == "La Araucanía"
    assert metricas._ciudad("maipu", "Maipú") == "Gran Santiago"
    assert metricas._ciudad("estacion-central", "Estación Central") == "Gran Santiago"
    assert metricas._ciudad("temuco", "Temuco") == "Temuco"


def test_certezas_cuenta_los_tres_niveles(tmp_path):
    (tmp_path / "a.json").write_text('[{"certeza": "✔"}, {"certeza": "≈"}, {"certeza":"?"}, {"certeza": "✔"}]',
                                     encoding="utf-8")
    (tmp_path / "b.geojson").write_text('{"properties": {"certeza": "≈"}}', encoding="utf-8")
    assert metricas._certezas(tmp_path) == {"verificado": 2, "aproximado": 2, "sin_confirmar": 1}


def test_pruebas_por_area():
    p = metricas._pruebas()
    assert p and p["total"] > 100 and p["por_area"]["Verificación de citas"] > 0
