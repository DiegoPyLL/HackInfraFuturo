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
