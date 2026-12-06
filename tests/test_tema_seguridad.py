"""Capas de seguridad del globo (#108, #109): comuna coloreada por casos policiales (CEAD) y comisarías. Sin red."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from hif.zona import herramientas, temas
from hif.zona.temas import comisarias, seguridad

RAIZ = Path(__file__).resolve().parents[1]
LENTES = {"estacion-central": ("Estación Central", -33.45865, -70.6980), "mejillones": ("Mejillones", -23.0910, -70.4114),
          "calbuco": ("Calbuco", -41.7802, -73.1584), "colina": ("Colina", -33.2784, -70.6970)}


def zona(slug: str, radio_m: int = 0, con_punto: bool = True) -> temas.Zona:
    comuna, lat, lon = LENTES[slug]
    return temas.Zona(slug=slug, comuna=comuna, lente="ciudad", lat=lat if con_punto else None,
                      lon=lon if con_punto else None, radio_m=radio_m)


@pytest.fixture(autouse=True)
def sin_firecrawl(monkeypatch):
    from hif.zona import paginas
    monkeypatch.setattr(paginas, "disponible", lambda: False)


# ---------- comisarías (#109) ----------

@pytest.mark.parametrize("slug", LENTES)
def test_cada_lente_trae_su_capa_de_comisarias_con_fuente_y_fecha(slug):
    [capa] = comisarias.capas(zona(slug))
    assert capa["id"] == "comisarias" and capa["color"] and capa["certeza"] == "aproximado" and not capa["visible"]
    feats = capa["geojson"]["features"]
    assert feats and len({f["properties"]["id"] for f in feats}) == len(feats)
    for f in feats:
        p = f["properties"]
        assert f["geometry"]["type"] == "Point" and p["fuente"] and p["fecha"] and p["url"] and p["certeza"] in "✔≈"
        assert p["color"] == comisarias.COLOR["pdi" if "PDI" in p["institucion"] else "carabineros"]
    assert {p["properties"]["institucion"] for p in feats} >= {"Carabineros de Chile"}


def test_mejillones_muestra_la_pdi_mas_cercana_aunque_este_en_antofagasta():
    feats = comisarias.capas(zona("mejillones"))[0]["geojson"]["features"]
    pdi = [f["properties"] for f in feats if "PDI" in f["properties"]["institucion"]]
    assert len(pdi) == 1 and "Antofagasta" in pdi[0]["nombre"] and pdi[0]["certeza"] == "✔"
    assert pdi[0]["distancia_km"] > 50 and "Brigada de Homicidios Antofagasta" in pdi[0]["detalle"]


def test_el_radio_no_corta_los_cuarteles_y_en_santiago_se_ve_toda_la_ciudad():
    feats = comisarias.capas(zona("estacion-central", radio_m=500))[0]["geojson"]["features"]
    assert feats[0]["properties"]["nombre"].startswith("21a.Comisaría Estacion Central")
    assert "a 1,0 km del lugar consultado" in feats[0]["properties"]["detalle"]
    assert len(feats) == comisarias.capas(zona("estacion-central"))[0]["total"]
    nombres = [(f["properties"]["nombre"], *f["geometry"]["coordinates"]) for f in feats]
    assert len(set(nombres)) == len(nombres)  # el mismo cuartel no se repite aunque venga en varias comunas
    assert any(f["properties"]["distancia_km"] > 15 for f in feats)  # llega a la otra punta de Santiago


def test_sin_punto_no_hay_distancias_pero_si_la_capa():
    feats = comisarias.capas(zona("calbuco", con_punto=False))[0]["geojson"]["features"]
    assert all(f["properties"]["distancia_km"] is None for f in feats)
    assert any("en la comuna" in f["properties"]["detalle"] for f in feats)


def test_sin_precarga_no_hay_capas():
    z = temas.Zona(slug="", comuna="Ñuñoa", lente="ciudad", lat=-33.45, lon=-70.6)
    assert comisarias.capas(z) == [] and seguridad.capas(z) == []


# ---------- casos policiales por comuna (#108) ----------

@pytest.mark.parametrize("slug,color", [("estacion-central", "#c0392b"), ("mejillones", "#c0392b"),
                                        ("calbuco", "#e0a526"), ("colina", "#2e86c1")])
def test_la_comuna_se_colorea_segun_su_tasa_frente_a_la_region(slug, color):
    [capa] = seguridad.capas(zona(slug))
    f = capa["geojson"]["features"][0]  # la comuna consultada va primero
    p = f["properties"]
    assert capa["id"] == "seguridad" and capa["color"] == p["color"] == color and not capa["visible"]
    assert f["geometry"]["type"] in ("Polygon", "MultiPolygon")
    assert p["fuente"].startswith("CEAD") and p["fecha"] == "2025-12-31" and p["certeza"] == "✔"
    assert "casos policiales por 100 mil habitantes en 2025" in p["nombre"]
    assert "Lo que no se denuncia no aparece" in p["detalle"] and "país" in p["detalle"]


def test_la_precarga_de_seguridad_trae_su_fuente_y_ningun_punto_de_delitos():
    for slug in LENTES:
        d = json.loads((RAIZ / "data" / "lentes" / slug / "seguridad.json").read_text(encoding="utf-8"))
        assert d["cead"]["fuente"] and d["cead"]["url"] and d["cead"]["corte"] and d["cead"]["consultado"]
        assert d["limite"]["fuente"] and d["limite"]["certeza"] == "oficial"
        assert [s["ano"] for s in d["cead"]["serie"]] == list(range(2021, 2026))
        assert d["limite"]["geometry"]["type"] != "Point" and "features" not in d


def test_clases_de_color():
    assert seguridad.clase(1.3)[1].startswith("más alta") and seguridad.clase(1.0)[1].startswith("parecida")
    assert seguridad.clase(0.5)[1].startswith("más baja")


def test_sin_fecha_de_corte_no_se_dibuja(monkeypatch):
    real = herramientas._leer

    def sin_corte(slug, archivo):
        d = real(slug, archivo)
        return {**d, "cead": {**d["cead"], "corte": ""}} if archivo == "seguridad.json" else d
    monkeypatch.setattr(herramientas, "_leer", sin_corte)
    assert seguridad.capas(zona("colina")) == []


# ---------- en la investigación ----------

def test_las_capas_llegan_al_mapa_de_buscar_proyectos():
    _, lat, lon = LENTES["estacion-central"]
    m = herramientas.buscar_proyectos("ciudad", lat, lon, comuna="Estación Central", permisos=[])
    ids = {c["id"] for c in m["capas"]}
    assert {"comisarias", "seguridad"} <= ids
    assert not any(p.get("tipo") in ("comisaria", "seguridad_comuna") for p in m["proyectos"])


# ---------- precarga (funciones sin red) ----------

def _script():
    sys.path.insert(0, str(RAIZ / "scripts"))
    spec = importlib.util.spec_from_file_location("precargar_comisarias", RAIZ / "scripts" / "precargar_comisarias.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_las_brigadas_del_mismo_edificio_quedan_en_un_punto():
    pc = _script()
    punto = json.dumps({"type": "Point", "coordinates": [-70.4, -23.6]})
    respuesta = {"datos": [json.dumps({"nombre": n, "direccion": "Pje. Abaroa 2768, Antofagasta.", "coordenadas": punto})
                           for n in ("Brigada de Homicidios Antofagasta", "Brigada Antinarcóticos Antofagasta")]}
    [p] = pc.leer_pdi(respuesta)
    assert p["nombre"] == "Cuartel de la PDI · Pje. Abaroa 2768, Antofagasta" and len(p["unidades"]) == 2
    assert p["certeza"] == "✔" and (p["lat"], p["lon"]) == (-23.6, -70.4)


def test_area_y_punto_en_poligono():
    pc = _script()
    cuadrado = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}
    assert pc.adentro(0.5, 0.5, cuadrado) and not pc.adentro(1.5, 0.5, cuadrado)
    assert pc.caja(cuadrado, 0.1) == (-0.1, -0.1, 1.1, 1.1)
    lejos = [{"lat": 5.0, "lon": 5.0}, {"lat": 9.0, "lon": 9.0}]
    assert pc.en_area(lejos, (0, 0, 1, 1), (0.5, 0.5)) == [{"lat": 5.0, "lon": 5.0, "fuera_del_area": True}]


def test_en_el_gran_santiago_se_pintan_todas_sus_comunas():
    [capa] = seguridad.capas(zona("estacion-central"))
    ids = [f["properties"]["id"] for f in capa["geojson"]["features"]]
    assert len(ids) == len(set(ids)) == 34 and ids[0] == "seguridad:13106"
    assert len(seguridad.capas(zona("calbuco"))[0]["geojson"]["features"]) == 1  # fuera de Santiago, la comuna sola
