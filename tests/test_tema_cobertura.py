"""Cobertura móvil declarada (SUBTEL) en el globo y el tablero (#111). Sin red: lee lo precargado o un archivo de prueba."""
import importlib.util
import json
from pathlib import Path

import pytest

from hif.zona import herramientas, lentes
from hif.zona.temas import Zona, cobertura_movil as cm

RAIZ = Path(__file__).resolve().parents[1]
LENTES = ("estacion-central", "mejillones", "calbuco", "colina")

spec = importlib.util.spec_from_file_location("precargar_cobertura", RAIZ / "scripts" / "precargar_cobertura.py")
pc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pc)


def _cuadrado(x0, y0, x1, y1, hueco=None):
    anillos = [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]
    if hueco:
        hx0, hy0, hx1, hy1 = hueco
        anillos.append([[hx0, hy0], [hx0, hy1], [hx1, hy1], [hx1, hy0], [hx0, hy0]])
    return {"type": "Polygon", "coordinates": anillos}


PRUEBA = {
    "type": "FeatureCollection", "fuente": "SUBTEL · Coberturas Operadoras Móviles (visor ArcGIS)", "url": cm.VISOR,
    "fecha_corte": "2026-08-25", "leido": "2026-12-06", "certeza": "aproximado", "comuna": "Villa Prueba",
    "centro": {"lat": -33.5, "lon": -70.5}, "limite": _cuadrado(-71, -34, -70, -33), "tecnologias": ["4G", "5G"],
    "resumen": {"4G": {"Claro": {"pct_comuna": 0.0, "en_centro": False}, "Entel": {"pct_comuna": 62.4, "en_centro": True},
                       "Movistar": {"pct_comuna": 30.0, "en_centro": True}, "WOM": {"pct_comuna": 0.0, "en_centro": False}},
                "5G": {"Claro": {"pct_comuna": 0.0, "en_centro": False}, "Entel": {"pct_comuna": 5.0, "en_centro": False},
                       "Movistar": {"pct_comuna": 0.0, "en_centro": False}, "WOM": {"pct_comuna": 0.0, "en_centro": False}}},
    "features": [
        {"type": "Feature", "geometry": _cuadrado(-71, -34, -70.3, -33.1, hueco=(-70.9, -33.9, -70.8, -33.8)),
         "properties": {"operador": "Entel", "tecnologia": "4G", "pct_comuna": 62.4, "publicado": "2026-08-25"}},
        {"type": "Feature", "geometry": _cuadrado(-70.6, -33.6, -70.4, -33.4),
         "properties": {"operador": "Movistar", "tecnologia": "4G", "pct_comuna": 30.0, "publicado": "2026-08-25"}},
        {"type": "Feature", "geometry": _cuadrado(-70.95, -33.2, -70.85, -33.1),
         "properties": {"operador": "Entel", "tecnologia": "5G", "pct_comuna": 5.0, "publicado": "2026-08-25"}},
    ],
}


@pytest.fixture
def prueba(tmp_path, monkeypatch):
    (tmp_path / "villa-prueba").mkdir()
    (tmp_path / "villa-prueba" / cm.ARCHIVO).write_text(json.dumps(PRUEBA), encoding="utf-8")
    monkeypatch.setattr(lentes, "DATOS", tmp_path)
    herramientas._leer.cache_clear()
    yield Zona(slug="villa-prueba", comuna="Villa Prueba", lente="ciudad")
    herramientas._leer.cache_clear()


def _sin_promesas(texto):
    assert "señal garantizada" not in texto and "cobertura garantizada" not in texto


# ---------- capas ----------

def test_una_capa_por_tecnologia_apagada_y_un_color_por_operador(prueba):
    c = {x["id"]: x for x in cm.capas(prueba)}
    assert set(c) == {"cobertura_4g", "cobertura_5g"}
    for capa in c.values():
        assert capa["visible"] is False and capa["certeza"] == "aproximado" and capa["fecha"] == "2026-08-25"
        assert capa["url"] == cm.VISOR and "declarada" in capa["titulo"]
        _sin_promesas(capa["nota"])
    feats = {f["properties"]["id"]: f["properties"] for f in c["cobertura_4g"]["geojson"]["features"]}
    assert set(feats) == {"cobertura_4g:entel", "cobertura_4g:movistar"}
    assert feats["cobertura_4g:entel"]["color"] == cm.OPERADORES["Entel"][0]
    assert feats["cobertura_4g:movistar"]["color"] == cm.OPERADORES["Movistar"][0]
    assert feats["cobertura_4g:entel"]["certeza"] == "≈" and feats["cobertura_4g:entel"]["fecha"] == "2026-08-25"
    assert "62,4 %" in feats["cobertura_4g:entel"]["detalle"]
    assert "Entel en azul" in c["cobertura_4g"]["nota"]


def test_sin_precarga_no_hay_capas():
    assert cm.capas(Zona(slug="", comuna="Buin", lente="ciudad")) == []
    assert cm.capas(Zona(slug="no-existe", comuna="X", lente="ciudad")) == []


# ---------- celda ----------

def test_celda_en_el_punto_consultado(prueba):
    z = Zona(**{**prueba.__dict__, "lat": -33.5, "lon": -70.5})  # dentro de Entel 4G y Movistar 4G, fuera de 5G
    c = cm.celdas(z)[0]
    assert c["dimension"] == "conectividad" and c["indicador"] == cm.INDICADOR
    assert c["valor"].startswith("En el punto consultado hay cobertura declarada 4G de Entel y Movistar")
    assert "Ninguna operadora declara 5G" in c["valor"]
    assert c["certeza"] == "aproximado" and c["fuente"] and c["fecha"] == "2026-08-25" and c["solicitud"] is None
    assert cm.RNC in c["nota"] and "62,4 %" in c["nota"]
    _sin_promesas(c["valor"] + c["nota"])


def test_el_hueco_del_poligono_no_cuenta(prueba):
    z = Zona(**{**prueba.__dict__, "lat": -33.85, "lon": -70.85})  # en el hueco de Entel 4G
    assert cm.celdas(z)[0]["valor"] == "En el punto consultado ninguna operadora declara cobertura 4G ni 5G."


def test_sin_punto_o_fuera_de_la_comuna_usa_el_centro(prueba):
    for z in (prueba, Zona(**{**prueba.__dict__, "lat": -20.0, "lon": -70.0})):
        c = cm.celdas(z)[0]
        assert c["valor"].startswith("En el centro de Villa Prueba hay cobertura declarada 4G de Entel y Movistar")
        assert "centro de la comuna" in c["nota"]


def test_sin_precarga_la_celda_dice_sin_dato_y_pide_a_subtel():
    c = cm.celdas(Zona(slug="", comuna="Buin", lente="ciudad"))[0]
    assert c["valor"] == "Sin dato" and c["certeza"] == "sin_dato"
    assert c["solicitud"]["destinatario"].startswith("Subsecretaría de Telecomunicaciones")
    assert "Buin" in c["solicitud"]["borrador"] and cm.RNC in c["nota"]


def test_punto_en_poligono_con_huecos_y_multipoligono():
    g = _cuadrado(0, 0, 10, 10, hueco=(4, 4, 6, 6))
    assert cm._dentro(1, 1, g) and not cm._dentro(5, 5, g) and not cm._dentro(11, 5, g)
    multi = {"type": "MultiPolygon", "coordinates": [g["coordinates"], _cuadrado(20, 20, 21, 21)["coordinates"]]}
    assert cm._dentro(20.5, 20.5, multi) and not cm._dentro(5, 5, multi)
    assert not cm._dentro(1, 1, None)


# ---------- lo precargado de verdad (data/lentes/<slug>/cobertura_movil.geojson) ----------

@pytest.mark.parametrize("slug", LENTES)
def test_precarga_trae_fuente_fecha_y_certeza(slug):
    ruta = RAIZ / "data" / "lentes" / slug / cm.ARCHIVO
    assert ruta.stat().st_size < 600_000, "recortar y simplificar: el archivo va al repo"
    d = json.loads(ruta.read_text(encoding="utf-8"))
    assert d["url"] == cm.VISOR and d["fecha_corte"] and d["leido"] and d["certeza"] == "aproximado"
    assert d["consulta_direccion"] == cm.RNC and d["limite"]["type"] in ("Polygon", "MultiPolygon")
    for t in d["tecnologias"]:
        assert set(d["resumen"][t]) == set(cm.OPERADORES)
    for f in d["features"]:
        p = f["properties"]
        assert p["operador"] in cm.OPERADORES and p["tecnologia"] in d["tecnologias"] and p["publicado"]
        assert 0 < p["pct_comuna"] <= 100 and f["geometry"]["type"] == "MultiPolygon"


@pytest.mark.parametrize("slug", LENTES)
def test_precarga_llega_al_globo_y_al_tablero(slug):
    p = lentes.precargas()[slug]
    m = herramientas.buscar_proyectos(p["lente"], *p["centroide"], comuna=p["comuna"], permisos=[])
    capas = [c for c in m["capas"] if c["tipo"] == "cobertura_movil"]
    assert capas and all(not c["visible"] for c in capas)
    t = herramientas.indicadores(p["lente"], p["comuna"])
    celda = next(c for c in t["tablero"] if c["indicador"] == cm.INDICADOR)
    assert celda["dimension"] == "conectividad" and celda["fuente"] and celda["fecha"]
    assert "cobertura declarada" in celda["valor"] or "ninguna operadora declara" in celda["valor"]


# ---------- reglas del script de precarga (sin red ni shapely) ----------

def test_script_filtra_por_caja_antes_de_recortar():
    assert pc.caja([[0, 0], [2, 1], [1, 3]]) == (0, 0, 2, 3)
    assert pc.se_tocan((0, 0, 2, 2), (1, 1, 3, 3)) and not pc.se_tocan((0, 0, 1, 1), (2, 2, 3, 3))
    assert pc.servicio("WOM", "4G").endswith("/Wom_4G/MapServer")
    assert pc.redondear({"coordinates": [[-70.1234567, -33.7654321]]}) == {"coordinates": [[-70.12346, -33.76543]]}
    assert set(LENTES) <= set(pc.CUT)  # más las capitales regionales (hif/lentes/capitales.py)


def test_script_recorta_a_la_comuna():
    shapely = pytest.importorskip("shapely")
    from shapely.geometry import shape
    limite = shape(_cuadrado(0, 0, 1, 1))
    nacional = [_cuadrado(0.5, -5, 5, 5)["coordinates"], _cuadrado(50, 50, 51, 51)["coordinates"]]
    dentro, fraccion = pc.recortar(nacional, limite)
    assert fraccion == pytest.approx(0.5) and dentro.bounds == (0.5, 0.0, 1.0, 1.0)
    assert pc.recortar([_cuadrado(50, 50, 51, 51)["coordinates"]], limite) == (None, 0.0)
    assert pc.para_dibujar(shape(_cuadrado(0, 0, 0.001, 0.001))) is None  # islote de ~1 m²: no se dibuja
    assert shapely


def test_la_capa_trae_su_leyenda_de_operadores_a_la_vista():
    from hif.zona.temas import Zona, cobertura_movil
    capas = cobertura_movil.capas(Zona(slug="estacion-central", comuna="Estación Central", lente="ciudad"))
    for capa in capas:
        assert [l["texto"] for l in capa["leyenda"]] == sorted(l["texto"] for l in capa["leyenda"])
        assert {(l["color"], l["texto"]) for l in capa["leyenda"]} <= {(c, op) for op, (c, _) in cobertura_movil.OPERADORES.items()}
        assert "superponen" in capa["leyenda_nota"]
