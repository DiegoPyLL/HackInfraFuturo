"""Capa de salud del globo (#110): hospitales, urgencias, atención primaria y clínicas del MINSAL (DEIS). Sin red."""
import json
from pathlib import Path

import pytest

from hif.zona import herramientas, temas
from hif.zona.temas import salud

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


@pytest.mark.parametrize("slug", LENTES)
def test_cada_lente_trae_su_capa_de_salud_con_fuente_y_fecha(slug):
    [capa] = salud.capas(zona(slug))
    assert capa["id"] == "salud" and capa["color"] and capa["certeza"] == "oficial" and not capa["visible"]
    feats = capa["geojson"]["features"]
    assert feats and len({f["properties"]["id"] for f in feats}) == len(feats)
    for f in feats:
        p = f["properties"]
        assert f["geometry"]["type"] == "Point" and p["fuente"] and p["fecha"] and p["url"] and p["certeza"] == "✔"
        assert p["color"] == salud.CATEGORIAS[p["categoria"]][1]
    # siempre hay al menos un hospital (el más cercano, aunque esté en otra comuna)
    assert any(f["properties"]["categoria"] == "hospital" for f in feats)


@pytest.mark.parametrize("slug", LENTES)
def test_la_precarga_registra_la_fuente_en_la_lente(slug):
    fuentes = {f["id"]: f for f in json.loads((RAIZ / "data" / "lentes" / slug / "fuentes.json").read_text("utf-8"))}
    f = fuentes["minsal_establecimientos"]
    assert f["archivo"] == "salud.geojson" and f["corte"] and f["leido"] and f["certeza"] == "✔" and f["registros"]


def test_el_radio_no_corta_la_capa_y_en_santiago_se_ve_toda_la_ciudad():
    capa = salud.capas(zona("estacion-central", radio_m=500))[0]
    feats = [f["properties"] for f in capa["geojson"]["features"]]
    assert {p["categoria"] for p in feats} == set(salud.CATEGORIAS)
    assert len(feats) == salud.capas(zona("estacion-central"))[0]["total"]  # el radio es para contar, no para esconder
    assert len({p["id"] for p in feats}) == len(feats)  # las comunas vecinas no repiten establecimientos
    assert any(p["distancia_km"] > 15 for p in feats)  # llega a la otra punta de Santiago
    assert feats == sorted(feats, key=lambda p: p["distancia_km"])  # del más cercano al más lejano


def test_sin_punto_no_hay_distancias_pero_si_la_capa():
    feats = salud.capas(zona("calbuco", con_punto=False))[0]["geojson"]["features"]
    assert all(f["properties"]["distancia_km"] is None for f in feats)
    assert any("en la comuna" in f["properties"]["detalle"] for f in feats)


def test_sin_precarga_no_hay_capa():
    assert salud.capas(temas.Zona(slug="", comuna="Ñuñoa", lente="ciudad", lat=-33.45, lon=-70.6)) == []


def test_la_capa_llega_al_mapa_de_buscar_proyectos():
    _, lat, lon = LENTES["mejillones"]
    m = herramientas.buscar_proyectos("industria", lat, lon, comuna="Mejillones", permisos=[])
    assert "salud" in {c["id"] for c in m["capas"]}
