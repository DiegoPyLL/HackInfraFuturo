"""Firecrawl en la recolección del agente de zonas, sin red: las respuestas imitan la forma de la API v2
(docs/vendor/firecrawl/v2-openapi.json) con textos de ejemplo. Lo que se prueba es lo que hace el código con ellas."""

import re
from datetime import date

import pytest

from hif.fuentes import Registro
from hif.http import ServiceError
from hif.verify import verificar
from hif.lentes.capitales import PRECARGAS
from hif.zona import investigar, lentes, paginas
from hif.zona.tipos import Ficha, Lugar


@pytest.fixture(autouse=True)
def solo_las_lentes_de_la_demo(monkeypatch):
    """Estas pruebas usan lugares sin precarga (Punta Arenas, Buin, Puente Alto). Las capitales y el Gran Santiago
    (hif/lentes/capitales.py) también viven en data/lentes/ y cubren esos lugares, así que aquí se dejan solo las cuatro
    lentes de la demo; que el globo descubra las nuevas lo prueba tests/test_capitales.py."""
    todas = lentes.precargas()
    monkeypatch.setattr(lentes, "precargas", lambda: {s: p for s, p in todas.items() if s not in PRECARGAS})

BUIN = Lugar("Buin", -33.7327, -70.7426, comuna="Buin", region="CL-RM", nombre="Buin", alcance="comuna")
PUENTE_ALTO = Lugar("Puente Alto", -33.61, -70.57, comuna="Puente Alto", region="CL-RM", nombre="Puente Alto",
                    alcance="comuna")

PAGINA_BUIN = """# PRC BUIN 2026
![banner](https://www.buin.cl/banner.jpg)
La Municipalidad de Buin informa que el **Plan Regulador Comunal** de Buin se encuentra en la etapa de anteproyecto.
La participación temprana del anteproyecto se realizó el 13 de junio de 2026 en Alto Jahuel, Linderos, Buin Centro y \
Maipo, según el [calendario](https://www.buin.cl/calendario).
Revisa también nuestras redes sociales.
"""


class Firecrawl:
    """Doble de hif.services.firecrawl: guarda las llamadas y responde lo que le digan."""

    def __init__(self, paginas=None, busqueda=None):
        self.paginas, self.busqueda, self.llamadas = paginas or {}, busqueda or [], []

    def scrape(self, url, formats=("markdown",), **opciones):
        self.llamadas.append(("scrape", url, formats, opciones))
        respuesta = self.paginas.get(url)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta or {"markdown": "", "metadata": {}}

    def search(self, query, limit=5, **opciones):
        self.llamadas.append(("search", query, limit, opciones))
        return {"web": self.busqueda}


@pytest.fixture
def fc(monkeypatch):
    doble = Firecrawl()
    monkeypatch.setattr(paginas.firecrawl, "scrape", doble.scrape)
    monkeypatch.setattr(paginas.firecrawl, "search", doble.search)
    return doble


def test_texto_plano_y_extracto_son_literales():
    texto, fecha = paginas.extracto(PAGINA_BUIN, paginas.PATRON_PLAN, paginas.CONTEXTO_PLAN)
    assert texto.startswith("La Municipalidad de Buin informa que el Plan Regulador Comunal de Buin")
    assert "calendario" in texto and "](" not in texto and "**" not in texto and "banner" not in texto
    assert "redes sociales" not in texto  # solo las oraciones que hablan del plan
    assert fecha == "2026-06-13"
    assert paginas.fecha_en("publicado el 05/12/2026 y actualizado el 2026-12-06") == "2026-12-06"


def test_plan_web_lee_la_pagina_conocida_y_su_cita_se_verifica(fc):
    fc.paginas["https://www.buin.cl/prc-buin-2026/"] = {"markdown": PAGINA_BUIN, "metadata": {"title": "PRC BUIN 2026"}}
    datos = paginas.plan_web(BUIN)
    assert [x[0] for x in fc.llamadas] == ["scrape"]  # planes.csv ya sabe dónde está: no busca
    _, url, formatos, opciones = fc.llamadas[0]
    assert opciones["maxAge"] > 0 and opciones["onlyMainContent"]
    d = datos[0]
    assert (d.capa, d.certeza, d.fecha, d.url) == ("norma", "aproximado", "2026-06-13", "https://www.buin.cl/prc-buin-2026/")
    assert "Firecrawl" in d.fuente and d.responsable == "Municipalidad de Buin"
    # Lo que entra a la ficha es literal: una cita de la página pasa el verificador del motor.
    registro = Registro()
    for f in Ficha(BUIN, datos, [], [], []).fuentes():
        registro.agregar(f)
    cita = {"fuente_id": "ficha:plan_web", "articulo": "",
            "texto_citado": "se encuentra en la etapa de anteproyecto"}
    malo = {**cita, "texto_citado": "ya fue aprobado por el concejo municipal"}
    assert [v.ok for v in verificar([cita, malo], registro)] == [True, False]


def test_plan_web_sin_pagina_conocida_busca_y_prefiere_el_sitio_municipal(fc):
    fc.busqueda = [
        {"url": "https://www.diario.cl/nota", "title": "Nota", "markdown": "En Puente Alto el plan regulador cambiará."},
        {"url": "https://www.mpuentealto.cl/prc", "title": "PRC", "markdown":
            "El plan regulador comunal de Puente Alto inicia su consulta pública el 2 de marzo de 2026."},
        {"url": "https://otra.cl", "title": "Otra comuna", "markdown": "El plan regulador de Maipú."},
    ]
    datos = paginas.plan_web(PUENTE_ALTO)
    _, consulta, limite, opciones = fc.llamadas[0]
    assert "Puente Alto" in consulta and opciones["country"] == "CL" and opciones["tbs"] == "qdr:y"
    assert datos[0].url == "https://www.mpuentealto.cl/prc" and datos[0].fecha == "2026-03-02"
    assert all("Maipú" not in d.valor for d in datos)


def test_plan_web_sin_resultados_es_sin_dato(fc):
    datos = paginas.plan_web(PUENTE_ALTO)
    assert datos[0].certeza == "sin_dato" and "Puente Alto" in datos[0].valor


def test_seia_web_extrae_la_ficha_y_descarta_otras_comunas(fc):
    fc.busqueda = [
        {"url": "https://seia.sea.gob.cl/expediente/ficha/fichaPrincipal.php?id_expediente=2160001", "title": "Parques de Buin"},
        {"url": "https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=2160002&modo=ficha", "title": "Otro"},
        {"url": "https://seia.sea.gob.cl/busqueda/buscarProyecto.php", "title": "Buscador"},
    ]
    fc.paginas[paginas.URL_FICHA_SEIA.format(id="2160001")] = {"json": {
        "nombre": "Parques de Buin", "titular": "Inmobiliaria Ejemplo SpA", "estado": "En Calificación",
        "fecha_presentacion": "15/03/2026", "tipo": "DIA", "comuna": "Buin"}}
    fc.paginas[paginas.URL_FICHA_SEIA.format(id="2160002")] = {"json": {
        "nombre": "Proyecto de Paine", "estado": "Aprobado", "comuna": "Paine"}}
    datos = paginas.seia_web(BUIN)
    busqueda = fc.llamadas[0]
    assert busqueda[3]["includeDomains"] == ["seia.sea.gob.cl"] and "scrapeOptions" not in busqueda[3]
    lecturas = [x for x in fc.llamadas if x[0] == "scrape"]
    assert len(lecturas) == 2 and lecturas[0][3]["checkPromptInjection"]
    assert {"type": "json", "schema": paginas.ESQUEMA_SEIA} in lecturas[0][2]
    assert [d.clave for d in datos] == ["seia_web.2160001"]  # el de Paine se descarta
    d = datos[0]
    assert d.valor == ("«Parques de Buin», de Inmobiliaria Ejemplo SpA, figura «En Calificación» en el SEIA, "
                       "presentado el 2026-03-15.")
    assert (d.certeza, d.fecha, d.extra["estado"]) == ("aproximado", "2026-03-15", "En Calificación")


def test_seia_web_si_la_ficha_falla_usa_el_titulo_y_no_inventa_estado(fc):
    fc.busqueda = [{"url": "https://seia.sea.gob.cl/expediente/ficha/fichaPrincipal.php?id_expediente=7", "title": "Loteo X"}]
    fc.paginas[paginas.URL_FICHA_SEIA.format(id="7")] = ServiceError("firecrawl", "timeout")
    d = paginas.seia_web(BUIN)[0]
    assert d.valor == "«Loteo X» tiene ficha en el SEIA." and d.extra["estado"] == ""


def test_seia_web_no_corre_donde_hay_precarga(fc):
    assert paginas.seia_web(Lugar("Calbuco", -41.773, -73.13, comuna="Calbuco")) == []
    assert fc.llamadas == []


def test_tareas_con_y_sin_firecrawl(monkeypatch):
    from hif.zona import llm
    from hif.zona.tipos import Clasificacion
    monkeypatch.setattr(llm, "disponible", lambda: False)
    c = Clasificacion("¿Qué viene?", lugar="Buin")
    monkeypatch.setattr(paginas, "disponible", lambda: False)
    assert not {"plan_web", "seia_web"} & {t[0] for t in investigar._tareas(c, BUIN, date(2026, 12, 5), llm.Uso())}
    monkeypatch.setattr(paginas, "disponible", lambda: True)
    assert {"plan_web", "seia_web"} <= {t[0] for t in investigar._tareas(c, BUIN, date(2026, 12, 5), llm.Uso())}
    calbuco = Lugar("Calbuco", -41.773, -73.13, comuna="Calbuco")
    ids = {t[0] for t in investigar._tareas(c, calbuco, date(2026, 12, 5), llm.Uso())}
    assert "plan_web" in ids and "seia_web" not in ids  # con precarga, el SEIA ya está completo


def test_disponible_se_apaga_con_la_variable(monkeypatch):
    monkeypatch.setattr(paginas.config, "missing", lambda s: [])
    monkeypatch.setenv("ZONA_FIRECRAWL", "0")
    assert not paginas.disponible()
    monkeypatch.setenv("ZONA_FIRECRAWL", "1")
    assert paginas.disponible()


def test_investigar_con_firecrawl_de_punta_a_punta(fc, monkeypatch):
    from hif.zona import llm, recolectar
    monkeypatch.setattr(llm, "disponible", lambda: False)
    monkeypatch.setattr(paginas, "disponible", lambda: True)
    monkeypatch.setattr(recolectar, "geocodificar", lambda texto: BUIN)
    monkeypatch.setattr(recolectar, "RECOLECTORES", ())
    fc.paginas["https://www.buin.cl/prc-buin-2026/"] = {"markdown": PAGINA_BUIN, "metadata": {"title": "PRC BUIN 2026"}}
    eventos = list(investigar.investigar("¿Qué van a construir?", "Buin", "vivo_aqui", hoy=date(2026, 12, 5)))
    fuentes = {e["id"]: e for e in eventos if e["evento"] == "fuente" and e["estado"] != "en_curso"}
    assert fuentes["plan_web"]["estado"] == "ok" and fuentes["seia_web"]["estado"] == "sin_dato"
    ficha = next(e for e in eventos if e["evento"] == "ficha")
    plan = next(d for d in ficha["datos"] if d["clave"] == "plan_web.0")
    assert plan["fecha"] == "2026-06-13" and "anteproyecto" in plan["valor"]
