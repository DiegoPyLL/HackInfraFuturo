"""Leyes desde Ley Chile vía los MCP de Croma y Firecrawl, simulados (sin red ni créditos)."""
import pytest

from core import citas, documento, ley_chile, servicios

NORMA = {
    "norm_id": "1176603", "name": "Ley 21450", "title": "APRUEBA LEY SOBRE INTEGRACIÓN SOCIAL",
    "official_url": "https://www.bcn.cl/leychile/navegar?idNorma=1176603", "current_version_date": "2022-05-27",
    "repealed": False, "has_more": False, "next_offset": None,
    "articles": [
        {"kind": "Encabezado", "name": None, "heading": None, "text": "LEY NÚM. 21.450", "transitory": False, "repealed": False},
        {"kind": "Artículo", "name": "1", "heading": None, "transitory": False, "repealed": False,
         "text": "Esta ley tiene por objeto promover la integración social de las ciudades y el acceso a la vivienda."},
        {"kind": "Artículo", "name": "PRIMERO", "heading": None, "transitory": True, "repealed": False,
         "text": "Las disposiciones de esta ley entrarán en vigencia seis meses después de su publicación."},
        {"kind": "Artículo", "name": "2", "heading": None, "transitory": False, "repealed": True, "text": "Derogado."},
    ],
}


@pytest.fixture
def con(monkeypatch):
    def activar(*nombres):
        monkeypatch.setattr(servicios, "disponible", lambda s: s in nombres)
    return activar


def test_croma_arma_un_documento_igual_a_los_pdf(monkeypatch, con):
    con("croma")
    llamadas = []
    monkeypatch.setattr(servicios.mcp, "croma_law", lambda nid, offset, limit: llamadas.append(offset) or {"norm": NORMA})
    doc = ley_chile.cargar("croma:1176603")
    assert llamadas == [0]
    assert doc["titulo"] == "Ley 21.450 · Aprueba ley sobre integración social"
    assert doc["fuente_url"].startswith("https://www.bcn.cl/")
    assert "Croma" in doc["fuente_nombre"] and "2022-05-27" in doc["fuente_nombre"]
    etiquetas = [f["articulo"] for f in doc["fragmentos"]]
    assert etiquetas == ["Encabezado", "Artículo 1", "Artículo primero transitorio", "Artículo 2 (derogado)"]
    assert all(f["pagina"] is None for f in doc["fragmentos"])
    assert not doc["recortado"] and not doc["derogada"]


def test_las_citas_se_verifican_y_no_inventan_pagina(monkeypatch, con):
    con("croma")
    monkeypatch.setattr(servicios.mcp, "croma_law", lambda *a, **k: {"norm": NORMA})
    doc = ley_chile.cargar("croma:1176603")
    ok, malo = citas.verificar([
        {"articulo": "Artículo 9", "pagina": 4,
         "texto_literal": "promover la integración social de las ciudades y el acceso a la vivienda"},
        {"articulo": "Artículo 1", "pagina": 1, "texto_literal": "esta frase no está en ninguna parte del texto oficial"},
    ], doc)
    assert ok["verificada"] and ok["articulo"] == "Artículo 1" and ok["pagina"] is None
    assert citas.donde(ok) == "Artículo 1"
    assert not malo["verificada"]
    assert "[Artículo 1]" in documento.para_prompt(doc) and "página" not in documento.para_prompt(doc)


def test_croma_pagina_y_marca_recortado(monkeypatch, con):
    con("croma")
    monkeypatch.setattr(ley_chile, "MAX_LLAMADAS", 2)
    offsets = []

    def law(nid, offset, limit):
        offsets.append(offset)
        return {"norm": {**NORMA, "has_more": True, "next_offset": offset + limit}}
    monkeypatch.setattr(servicios.mcp, "croma_law", law)
    doc = ley_chile.cargar("croma:1176603")
    assert offsets == [0, ley_chile.LIMITE_PARTES]
    assert doc["recortado"]


def test_sin_croma_usa_firecrawl_sobre_bcn(monkeypatch, con):
    con("firecrawl")
    pedidas = []
    md = ("# Ley 21.450\n\n**Artículo 1.-** Esta ley tiene por objeto promover la integración social de las ciudades.\n\n"
          "**Artículo 2.-** Para efectos de esta ley se entenderá por vivienda la que define el reglamento respectivo.\n" * 3)

    def scrape(url):
        pedidas.append(url)
        return {"markdown": md, "metadata": {"title": "Ley 21450"}}
    monkeypatch.setattr(servicios.mcp, "firecrawl_scrape", scrape)
    doc = ley_chile.cargar("croma:1176603")
    assert pedidas == [ley_chile.url_bcn("1176603")]
    assert doc["origen"] == "Firecrawl"
    assert {"Artículo 1", "Artículo 2"} <= {f["articulo"] for f in doc["fragmentos"]}


def test_croma_caido_cae_a_firecrawl(monkeypatch, con):
    con("croma", "firecrawl")

    def falla(*a, **k):
        raise servicios.ServiceError("croma", "HTTP 429", 429)
    monkeypatch.setattr(servicios.mcp, "croma_law", falla)
    monkeypatch.setattr(servicios.mcp, "firecrawl_scrape",
                        lambda url: {"markdown": "Artículo 1.- " + "texto oficial de prueba " * 30})
    assert ley_chile.cargar("croma:1176603")["origen"] == "Firecrawl"


def test_sin_servicios_avisa_con_un_mensaje_para_la_persona(con):
    con()
    with pytest.raises(ley_chile.ErrorLey, match="No pudimos traer"):
        ley_chile.cargar("croma:1176603")


@pytest.mark.parametrize("url", ["http://www.bcn.cl/leychile", "https://bcn.cl.malo.com/x", "https://ejemplo.com",
                                 "https://notbcn.cl/x"])
def test_firecrawl_solo_lee_sitios_oficiales(monkeypatch, con, url):
    con("firecrawl")
    monkeypatch.setattr(servicios.mcp, "firecrawl_scrape", lambda *a, **k: pytest.fail("no debía llamar a Firecrawl"))
    with pytest.raises(ley_chile.ErrorLey, match="oficiales"):
        ley_chile.cargar(ley_chile.WEB + url)


def test_dominios_oficiales():
    assert ley_chile.oficial("https://www.bcn.cl/leychile/navegar?idNorma=1")
    assert ley_chile.oficial("https://www.diariooficial.interior.gob.cl/x")
    assert not ley_chile.oficial("https://bcn.cl.evil.com/")


def test_buscar_devuelve_lo_que_muestra_la_interfaz(monkeypatch):
    monkeypatch.setattr(servicios.mcp, "croma_laws_search", lambda q, **f: {"results": [
        {"norm_id": "141599", "name": "Ley 19628", "title": "SOBRE PROTECCION DE LA VIDA PRIVADA",
         "publication_date": "1999-08-28", "repealed": False}]})
    assert ley_chile.buscar("datos") == [{"id": "croma:141599", "nombre": "Ley 19.628",
                                          "titulo": "Sobre proteccion de la vida privada", "fecha": "1999-08-28",
                                          "derogada": False}]
