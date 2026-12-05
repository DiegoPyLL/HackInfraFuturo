"""La Ley Clara sobre chile-law: el Código del Trabajo vía MCP (o directo), sus transitorios como anexos y el extracto
de artículos relevantes para normas enormes. Sin red: chile-law y Croma se simulan o se usa el índice precargado."""
import pytest

from core import citas, documento, ley_chile, servicios

CODIGO = "ley:207436"


@pytest.fixture
def codigo():
    return ley_chile.cargar_ley("207436", CODIGO)  # conftest apaga chile-law: va directo al índice precargado


def test_el_codigo_se_carga_directo_con_sus_transitorios_como_anexos(codigo):
    assert codigo["origen"] == "chile-law (directo)"
    assert codigo["titulo"] == "Código del Trabajo · DFL 1 de 2002 (texto refundido)"  # del catálogo
    assert codigo["perfiles"][0] == "Trabajador/a" and "jornada" in codigo["ejemplos"]["pregunta"]
    assert "leído el 2026-12-05" in codigo["fuente_nombre"] and codigo["fuente_url"].endswith("idNorma=207436")
    assert codigo["advertencias"] and not codigo["recortado"]
    assert "Ley 21.561 · Artículo primero transitorio" in codigo["relacionados"]["Artículo 22"]
    anexo = next(f for f in codigo["fragmentos"] if f["articulo"] == "Ley 21.561 · Artículo primero transitorio")
    assert "cuarenta y dos horas al tercer año" in anexo["texto"]


def test_las_citas_del_transitorio_se_verifican(codigo):
    ok = citas.verificar([{"articulo": "Ley 21.561 · Artículo primero transitorio", "pagina": None,
                           "texto_literal": "cuarenta y cuatro horas al primer año; cuarenta y dos horas al tercer año"}],
                         codigo)[0]
    assert ok["verificada"] and ok["articulo"] == "Ley 21.561 · Artículo primero transitorio"
    art22 = citas.verificar([{"articulo": "Artículo 22", "pagina": None,
                              "texto_literal": "La duración de la jornada ordinaria de trabajo no excederá de cuarenta horas semanales"}], codigo)[0]
    assert art22["verificada"]


@pytest.mark.parametrize("pregunta, claves", [
    ("¿Cuántas horas es mi jornada de trabajo hoy?", ["Artículo 22", "Ley 21.561 · Artículo primero transitorio"]),
    ("¿Cuántos días de vacaciones me corresponden?", ["Artículo 67"]),
    ("¿Me pueden despedir por necesidades de la empresa y cuánto me pagan?", ["Artículo 161", "Artículo 163"]),
    ("¿Qué hago si sufro acoso laboral?", ["Artículo 211-A"]),
    ("¿Cuántas horas extra puedo hacer al día?", ["Artículo 31", "Artículo 32"]),
    ("¿Puedo trabajar desde mi casa?", ["Artículo 152 quáter G"]),
    ("¿Cuánto es el sueldo mínimo?", ["Artículo 44"]),
])
def test_el_extracto_trae_los_articulos_clave(codigo, pregunta, claves):
    elegidos = {f["articulo"] for f in documento.extracto(codigo, pregunta)}
    assert all(c in elegidos for c in claves), sorted(elegidos)


def test_para_prompt_usa_extracto_solo_en_normas_enormes(codigo):
    p = documento.para_prompt(codigo, "¿Cuántas horas es mi jornada de trabajo hoy?")
    assert "EXTRACTO" in p and "[Artículo 22]" in p and "[Ley 21.561 · Artículo primero transitorio]" in p
    assert "ADVERTENCIAS DE LA FUENTE" in p and len(p) < documento.LIMITE_EXTRACTO + 15_000
    chico = documento.cargar(documento.listar()[0]["archivo"])
    assert "EXTRACTO" not in documento.para_prompt(chico, "cualquier cosa")


def test_via_mcp_y_respaldo_directo(monkeypatch):
    paginas = {0: {"law": "Ley 21.643", "title": "LEY KARIN", "norm_id": "1200096", "source": "croma",
                   "official_url": "https://www.bcn.cl/leychile/navegar?idNorma=1200096", "version_date": "2025-01-03",
                   "warnings": [], "next_offset": 1,
                   "articles": [{"article": "Artículo 1", "text": "Texto uno de la ley de prueba.", "transitory": False}]},
               1: {"law": "Ley 21.643", "next_offset": None,
                   "articles": [{"article": "Artículo 2", "text": "Texto dos de la ley de prueba.", "transitory": False,
                                 "related_transitory_provisions": [{"ley": "Ley 1.234", "articulo": "Artículo primero transitorio",
                                                                    "texto": "Regirá en un año."}]}]}}
    llamadas = []
    monkeypatch.setattr(servicios, "disponible", lambda s: s == "chile-law")
    monkeypatch.setattr(servicios.mcp, "chile_law", lambda h, **a: llamadas.append((h, a["offset"])) or paginas[a["offset"]])
    doc = ley_chile.cargar("ley:Ley 21.643")
    assert doc["origen"] == "chile-law (MCP)" and llamadas == [("chile_law_read", 0), ("chile_law_read", 1)]
    assert doc["titulo"] == "Ley 21.643 · Ley karin" and "versión del 2025-01-03" in doc["fuente_nombre"]
    assert [f["articulo"] for f in doc["fragmentos"]] == ["Artículo 1", "Artículo 2", "Ley 1.234 · Artículo primero transitorio"]

    def caido(*a, **k):
        raise servicios.ServiceError("chile-law", "se cayó")
    monkeypatch.setattr(servicios.mcp, "chile_law", caido)
    assert ley_chile.cargar(CODIGO)["origen"] == "chile-law (directo)"  # el Código está precargado: no necesita red


def test_el_catalogo_trae_la_lguc_como_predeterminada_y_el_codigo():
    docs = {d["archivo"]: d for d in documento.listar()}
    assert docs["ley:13560"]["predeterminado"] and not docs[CODIGO].get("predeterminado")
    assert ley_chile.es_externa("ley:13560") and docs["ley:13560"]["perfiles"][0] == "Vecino/a"


def test_la_lguc_trae_los_transitorios_de_aportes_al_espacio_publico():
    lguc = ley_chile.cargar_ley("13560", "ley:13560")
    assert lguc["titulo"] == "Ley General de Urbanismo y Construcciones · DFL 458 de 1975"
    assert "Ley 20.958 · Artículo tercero transitorio" in lguc["relacionados"]["Artículo 179"]
    elegidos = {f["articulo"] for f in documento.extracto(lguc, "¿Qué tiene que aportar al espacio público un proyecto inmobiliario?")}
    assert {"Artículo 175", "Artículo 179", "Ley 20.958 · Artículo tercero transitorio"} <= elegidos


def test_la_app_abre_la_lguc_y_muestra_la_advertencia(monkeypatch):
    from pathlib import Path

    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("DOCUMENTO_PREDETERMINADO", "1")
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=60).run()
    assert not at.exception
    assert at.selectbox[0].value == "Ley General de Urbanismo y Construcciones · DFL 458 de 1975"
    assert any("Sobre esta fuente" in str(w.proto) for w in at.warning)
    assert any("chile-law" in str(h.proto) for h in at.get("html"))
