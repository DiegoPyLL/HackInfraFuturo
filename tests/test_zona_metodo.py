"""Página /indice: cómo se calcula el índice comparativo (hif/zona/metodo.py) y GET /api/indice/metodo. Sin red."""
from starlette.testclient import TestClient

from hif.zona import metodo
from hif.zona.indice import DIMENSIONES, INDICADORES


def test_trae_cada_indicador_con_fuente_cobertura_y_validacion():
    m = metodo.metodo("Estación Central")
    assert m["disponible"] and m["total"] >= 340
    assert [i["id"] for i in m["indicadores"]] == [i for i, *_ in INDICADORES]
    for i in m["indicadores"]:
        assert 0 <= i["con_dato"] <= m["total"] and i["unidad"]
        if i["con_dato"]:
            assert i["fuente"] and i["fecha"]
            assert -1 <= i["validacion"]["rho"] <= 1 and i["validacion"]["n"] >= 50
    assert [d["id"] for d in m["dimensiones"]] == list(DIMENSIONES)


def test_el_ejemplo_se_puede_rehacer_a_mano_desde_sus_percentiles():
    e = metodo.metodo("Estación Central")["ejemplo"]
    assert e["comuna"] == "Estación Central" and e["lugar"] and e["de"]
    for dim, partes in {d: [i for i, _, dd, *_ in INDICADORES if dd == d] for d in DIMENSIONES}.items():
        ps = [e["percentiles"][i] for i in partes if e["percentiles"].get(i) is not None]
        if ps:
            assert abs(sum(ps) / len(ps) - e["dimensiones"][dim]) < 0.11
    dims = list(e["dimensiones"].values())
    assert abs(sum(dims) / len(dims) - e["puntaje"]) < 0.11


def test_la_validacion_con_el_icvu_sube_de_nivel_en_nivel():
    v = metodo.metodo()["validacion"]
    assert v["puntaje"]["n"] == 99 and 0.3 < v["puntaje"]["rho"] < 0.8
    prom = [v["puntaje"]["por_nivel"][n]["puntaje_promedio"] for n in ("Bajo", "Medio bajo", "Medio alto", "Alto")]
    assert prom == sorted(prom)
    # el precio se parece más al ICVU que el puntaje: el ICVU también mide ingresos (por eso no fija los pesos)
    assert v["precio_venta"]["rho"] > v["puntaje"]["rho"]
    assert "ICVU" in v["fuente"]["fuente"] and v["fuente"]["url"].startswith("https://")


def test_las_comunas_para_cambiar_pesos_traen_dimensiones_y_nivel_icvu():
    m = metodo.metodo()
    assert len(m["comunas"]) == m["total"]
    con_icvu = [c for c in m["comunas"] if c["icvu"]]
    assert len(con_icvu) == 99 and all(c["dimensiones"] for c in con_icvu)


def test_sin_comuna_conocida_el_ejemplo_es_estacion_central():
    assert metodo.metodo("Comuna que no existe")["ejemplo"]["comuna"] == "Estación Central"


def test_ruta_api():
    from hif.zona.api import app
    r = TestClient(app).get("/api/indice/metodo", params={"comuna": "Calbuco"})
    assert r.status_code == 200 and r.json()["ejemplo"]["comuna"] == "Calbuco"
