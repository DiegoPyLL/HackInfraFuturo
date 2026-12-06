"""Precio de la vivienda por comuna: lectura de los CSV del SII y de Aguila, data/comunas/precios.json precargado,
hif/zona/precios.py y su paso por /api/comunas. Sin red."""
import sys
from pathlib import Path

from hif.zona import comunas, precios

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import precargar_precios as pp  # noqa: E402

SII = """﻿ESTADÍSTICAS DE BIENES RAÍCES POR COMUNA DE LA REGIÓN METROPOLITANA DE SANTIAGO;;;;;;;;;;
SEGUNDO SEMESTRE 2026;;;;;;;;;;
LOS MONTOS INFORMADOS SE ENCUENTRAN EN M$ AL 01-07-2026;;;;;;;;;;
;;PREDIOS TOTALES;;;;;;;;
NOMBRE COMUNA;;PREDIOS TOTALES;PREDIOS EXENTOS;PREDIOS AFECTOS;% PREDIOS EXENTOS;AVALÚO TOTAL;AVALÚO TOTAL PROMEDIO;AVALÚO TOTAL MEDIANA;TOTAL AVALÚO EXENTO;CONTRIBUCIÓN TOTAL
VITACURA;;114.131;1.695;112.436;1%;16.157.966.310;141.574;11.329;3.683.798.606;63.121.881
;;PREDIOS NO AGRÍCOLAS;;;;;;;;
NOMBRE COMUNA;;PREDIOS TOTALES NO AGRÍCOLAS;PREDIOS EXENTOS NO AGRICOLAS;PREDIOS AFECTOS NO AGRÍCOLAS;% PREDIOS EXENTOS;AVALÚO TOTAL NO AGRÍCOLA;AVALÚO TOTAL NO AGRÍCOLA PROMEDIO;AVALÚO TOTAL NO AGRÍCOLA MEDIANA;TOTAL AVALÚO EXENTO NO AGRÍCOLA;CONTRIBUCIÓN NETA NO AGRÍCOLA
;;;;;;;;;;
LA PINTANA;;50.761;49.152;1.609;97%;1.858.694.607;36.617;21.094;1.449.743.712;2.076.728
VITACURA;;114.123;1.693;112.430;1%;16.157.231.941;141.577;11.328;3.683.435.615;61.014.431
%Región;;43,2%;35,3%;53,4%;;51,7%;;;46,5%;57,3%
NOMBRE COMUNA;;DERECHOS DE ASEO;;;;;;;;
VITACURA;;2.984.128;;;;;;;;
"""

AGUILA = """﻿nivel,slug,nombre,region,operacion,tipo,n,p25_por_m2,mediana_por_m2,p75_por_m2,unidad_por_m2,precio_mediano,unidad_precio,superficie_mediana_m2,sitios_de_origen,rentabilidad_bruta_pct,rentabilidad_mediana_comunas_pct,comunas_con_rentabilidad,datos_al,uf_usada
"pais","chile","Chile","",venta,casa,24801,28.8,42.4,60.7,UF/m2,5790,UF,140,763,,5.7,34,2026-12-06,41446.78
"comuna","vitacura","Vitacura","Metropolitana",venta,departamento,535,85.2,100.7,117.9,UF/m2,9000,UF,90,50,,,,2026-12-06,41446.78
"comuna","vitacura","Vitacura","Metropolitana",venta,casa,231,91.7,109.4,129.9,UF/m2,30000,UF,280,40,,,,2026-12-06,41446.78
"comuna","vitacura","Vitacura","Metropolitana",venta,oficina,40,80,90,100,UF/m2,9000,UF,100,10,,,,2026-12-06,41446.78
"""


def test_el_sii_se_lee_de_la_seccion_no_agricola_y_no_de_los_derechos_de_aseo():
    filas, periodo = pp.leer_sii(SII.lstrip("﻿"))
    assert periodo == "SEGUNDO SEMESTRE 2026"
    assert set(filas) == {"LA PINTANA", "VITACURA"}
    assert filas["VITACURA"] == {"predios": 114123, "exentos": 1693, "pct_exentos": 1, "avaluo_total_miles": 16157231941,
                                 "avaluo_promedio_miles": 141577}
    assert filas["LA PINTANA"]["pct_exentos"] == 97


def test_aguila_toma_solo_casas_y_departamentos_por_comuna():
    a = pp.leer_aguila(AGUILA.lstrip("﻿"))
    assert list(a) == ["Vitacura"]
    assert set(a["Vitacura"]["venta"]) == {"casa", "departamento"}
    assert a["Vitacura"]["venta"]["casa"] == {"mediana_m2": 109.4, "p25_m2": 91.7, "p75_m2": 129.9, "unidad": "UF/m2",
                                              "avisos": 231, "datos_al": "2026-12-06"}


def test_el_precio_de_venta_pondera_casas_y_departamentos_por_avisos():
    v = precios._ponderado({"casa": {"mediana_m2": 100, "avisos": 1}, "departamento": {"mediana_m2": 40, "avisos": 3}})
    assert v == 55
    assert precios._ponderado({}) is None


def test_la_precarga_cubre_las_comunas_del_sii_y_las_de_aguila():
    assert precios.disponible()
    v = precios.valores()
    assert sum(1 for x in v.values() if x["exentos"] is not None) >= 340
    assert 90 <= sum(1 for x in v.values() if x["venta_m2"] is not None) <= 200


def test_vitacura_es_de_las_mas_caras_y_la_pintana_de_las_de_mas_exentos():
    vit, lp = precios.de_comuna("Vitacura"), precios.de_comuna("La Pintana")
    assert vit["percentiles"]["venta_m2"] >= 90 and vit["percentiles"]["exentos"] >= 90
    assert lp["valores"]["exentos"] > 90 and lp["percentiles"]["exentos"] <= 10
    assert lp["valores"]["venta_m2"] is None   # sin avisos suficientes: sin dato, no un número inventado


def test_calidad_frente_a_precio_es_la_resta_de_percentiles_y_solo_donde_hay_precio():
    v = precios.valores()
    con = [x["calidad_precio"] for x in v.values() if x["calidad_precio"] is not None]
    assert len(con) == sum(1 for x in v.values() if x["venta_m2"] is not None)
    assert all(-100 <= c <= 100 for c in con)
    assert precios.de_comuna("Calbuco")["valores"]["calidad_precio"] is None


def test_el_precio_va_en_el_globo_como_grupo_aparte_que_no_toca_el_puntaje():
    inds = [i for i in comunas.indicadores() if i.get("grupo") == "precio"]
    assert [i["id"] for i in inds] == ["calidad_precio", "venta_m2", "arriendo_m2", "exentos", "avaluo"]
    for i in inds:
        assert i["fuente"] and i["fecha"] and i["advertencia"] and i["escala"] in ("divergente", "secuencial")
    m = comunas.mapa(region="13")
    vit = next(f["properties"] for f in m["geojson"]["features"] if f["properties"]["comuna"] == "Vitacura")
    assert vit["valores"]["venta_m2"] > 80 and vit["percentiles"]["exentos"] >= 90
    assert "delitos" in vit["valores"] and vit["puntaje"] is not None


def test_la_frase_de_precio_cita_avisos_y_sii():
    t = precios.texto_comuna("Estación Central")
    assert "UF en venta" in t and "exento de contribuciones" in t
    assert precios.texto_comuna("Comuna que no existe") is None


def test_sin_precarga_no_hay_grupo_de_precio(monkeypatch, tmp_path):
    monkeypatch.setattr(precios, "RUTA", tmp_path / "no.json")
    for f in (precios._datos, precios.valores, precios.percentiles):
        f.cache_clear()
    try:
        assert precios.indicadores() == [] and precios.valores() == {} and precios.texto_comuna("Vitacura") is None
    finally:
        monkeypatch.undo()
        for f in (precios._datos, precios.valores, precios.percentiles):
            f.cache_clear()
