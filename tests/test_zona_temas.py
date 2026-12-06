"""Registro de temas del globo y del tablero (hif/zona/temas, épica #104). Sin red."""
from types import SimpleNamespace

import pytest

from hif.zona import herramientas, temas

MEJILLONES = (-23.0910, -70.4114)


@pytest.fixture(autouse=True)
def sin_firecrawl(monkeypatch):
    from hif.zona import paginas
    monkeypatch.setattr(paginas, "disponible", lambda: False)


def _tema_de_prueba():
    def capas(z):
        f = herramientas._feature({"type": "Point", "coordinates": [z.lon, z.lat]}, id="prueba:1", nombre="Punto",
                                  tipo="prueba", estado=None, fuente="Fuente de prueba", fecha="2026-12-06")
        return [herramientas._capa("prueba", "Capa de prueba", "prueba",
                                   {"fuente": "Fuente de prueba", "url": "https://ejemplo.cl", "responsable": "Nadie"},
                                   "2026-12-06", [f], color="#123456")]

    def celdas(z):
        return [herramientas._celda("ruido_luz", "Indicador de prueba", f"Valor en {z.comuna}", fuente="Fuente de prueba",
                                    fecha="2026-12-06")]
    return SimpleNamespace(__name__="hif.zona.temas.prueba", capas=capas, celdas=celdas)


def _tema_roto():
    def capas(z):
        raise RuntimeError("se cayó la fuente")
    return SimpleNamespace(__name__="hif.zona.temas.roto", capas=capas, celdas=capas)


def test_los_temas_suman_capas_al_mapa_y_celdas_al_tablero(monkeypatch):
    monkeypatch.setattr(temas, "modulos", lambda: [_tema_roto(), _tema_de_prueba()])
    m = herramientas.buscar_proyectos("industria", *MEJILLONES, comuna="Mejillones", permisos=[])
    capa = next(c for c in m["capas"] if c["id"] == "prueba")
    assert capa["color"] == "#123456" and capa["total"] == 1
    assert capa["geojson"]["features"][0]["geometry"]["coordinates"] == [MEJILLONES[1], MEJILLONES[0]]
    assert not any(p.get("tipo") == "prueba" for p in m["proyectos"])  # una capa de tema no es un proyecto

    t = herramientas.indicadores("industria", "Mejillones")
    celda = next(c for c in t["tablero"] if c["indicador"] == "Indicador de prueba")
    assert celda["dimension"] == "ruido_luz" and celda["nombre"] == "Ruido y luz" and "Mejillones" in celda["valor"]


def test_un_tema_roto_no_bota_la_investigacion(monkeypatch, caplog):
    monkeypatch.setattr(temas, "modulos", lambda: [_tema_roto()])
    m = herramientas.buscar_proyectos("industria", *MEJILLONES, comuna="Mejillones", permisos=[])
    assert m["capas"] and "se cayó la fuente" in caplog.text


def test_capa_sin_color_no_trae_la_llave():
    c = herramientas._capa("x", "X", "x", {"fuente": "F", "url": "", "responsable": ""}, "", [])
    assert "color" not in c


def test_dimensiones_nuevas_existen():
    ids = [d for d, _, _ in herramientas.DIMENSIONES]
    assert {"ruido_luz", "seguridad", "conectividad"} <= set(ids) and len(ids) == len(set(ids))


def test_cada_modulo_de_temas_define_capas_o_celdas():
    for m in temas.modulos():
        assert hasattr(m, "capas") or hasattr(m, "celdas"), m.__name__


# ---------- capas de toda la ciudad (Gran Santiago) ----------

def test_en_el_gran_santiago_las_capas_juntan_sus_34_comunas():
    from hif.zona import temas
    ec = temas.Zona(slug="estacion-central", comuna="Estación Central", lente="ciudad")
    assert temas.grupo(ec) == "gran-santiago" and len(temas.slugs(ec)) == 34 and temas.slugs(ec)[0] == ec.slug
    assert temas.slugs(temas.Zona(slug="calbuco", comuna="Calbuco", lente="mar")) == ["calbuco"]
    assert temas.slugs(temas.Zona(slug="", comuna="Ñuñoa", lente="ciudad")) == []


def test_cobertura_y_territorio_unidos_para_toda_la_ciudad():
    from hif.zona import temas
    from hif.zona.temas import alcantarillado, cobertura_movil
    ec = temas.Zona(slug="estacion-central", comuna="Estación Central", lente="ciudad")
    cob = {c["id"]: c for c in cobertura_movil.capas(ec)}
    feats = cob["cobertura_4g"]["geojson"]["features"]
    assert len(feats) == 4  # un polígono por operador para toda la ciudad, sin costuras entre comunas
    assert all("de Gran Santiago" in f["properties"]["detalle"] for f in feats)
    territorio = alcantarillado.capas(ec)[1]
    ids = [f["properties"]["id"] for f in territorio["geojson"]["features"]]
    assert len(ids) == len(set(ids)) > 1  # un polígono por territorio: las cajas de cada comuna ya no se superponen
    assert "del Gran Santiago" in territorio["nota"]
