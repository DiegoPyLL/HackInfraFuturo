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


def test_certezas_cuenta_la_que_trae_texto_despues_del_simbolo(tmp_path):
    (tmp_path / "a.json").write_text('[{"certeza": "✔ oficial"}, {"certeza":"≈"}, {"otra": "✔"}]', encoding="utf-8")
    assert metricas._certezas(tmp_path) == {"verificado": 1, "aproximado": 1, "sin_confirmar": 0}


def test_region_del_resto_del_pais_sale_del_indice():
    """Las comunas que no son capitales ni del Gran Santiago toman la región del índice, con el nombre corto."""
    assert metricas._region("algarrobo", "Algarrobo") == "Valparaíso"
    assert metricas._region("coyhaique", "Coyhaique") == "Aysén"
    assert metricas._region("ohiggins", "O'Higgins") == "Aysén"
    assert metricas._region("no-existe", "No existe") == "Sin región"


def test_grupos_y_filas_completas():
    """Cada comuna precargada trae lo que la página /metricas necesita: sin eso la página queda en blanco."""
    assert metricas._grupo("algarrobo") == "Resto del país" and metricas._grupo("calbuco") == "Casos de la demo"
    d = metricas.calcular()
    assert d["lentes"] and set(d["grupos"]) >= {fila["grupo"] for fila in d["lentes"]}
    for fila in d["lentes"]:
        assert set(fila["certeza"]) == {"verificado", "aproximado", "sin_confirmar"}, fila["slug"]
        assert fila["region"] != "Sin región" and fila["ciudad"], fila["slug"]


def test_cada_comuna_trae_todo_lo_que_la_pagina_declara():
    """La página /metricas (Metricas.tsx) declara en `interface Lente` los datos que espera de cada comuna. Si la API
    deja de mandar uno, la página queda en blanco o muestra «NaN»: ya pasó dos veces, por mezclas que se quedaron con
    la página y perdieron la parte de la API."""
    import re

    from hif import config

    pagina = (config.ROOT / "dashboard" / "src" / "metricas" / "Metricas.tsx").read_text(encoding="utf-8")
    cuerpo = re.search(r"interface Lente \{(.*?)\n\}", pagina, re.S).group(1)
    esperados = set(re.findall(r"(\w+)\??:", cuerpo))
    assert len(esperados) > 15
    filas = {fila["slug"]: fila for fila in metricas.calcular()["lentes"]}
    for fila in filas.values():
        assert not esperados - set(fila), (fila["slug"], esperados - set(fila))
    assert filas["estacion-central"]["viviendas"] > filas["estacion-central"]["viviendas_desocupadas"] > 0
    assert filas["colina"]["agua_derechos"] > 0 and filas["colina"]["agua_caudal_l_s"] > 0
    assert filas["calbuco"]["lente"] == "mar" and filas["algarrobo"]["lente"] == "ciudad"
