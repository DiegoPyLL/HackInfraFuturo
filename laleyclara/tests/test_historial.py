"""«¿Qué cambió en esta ley?»: historial de versiones vía Croma, simulado con la forma real de la Ley 21.450."""
import pytest

from core import historial, metricas, servicios
from modulos import historial as modulo


def _parte(nombre, fecha, kind="Artículo"):
    return {"kind": kind, "name": nombre, "text": f"Texto del artículo {nombre}.", "version_date": fecha,
            "transitory": False, "repealed": False}


NORMA = {  # forma real de leychile_norm (Ley 21.450, consultada el 5-dic-2026), recortada
    "norm_id": "1176603", "name": "Ley 21450", "publication_date": "2022-05-27", "current_version_date": "2025-12-31",
    "version_count": 5, "repealed": False, "has_more": False,
    "official_url": "https://www.bcn.cl/leychile/navegar?idNorma=1176603",
    "versions": [
        {"kind": "Última Versión", "from_date": "2025-12-31", "to_date": None, "modified_by": []},
        {"kind": "Intermedio", "from_date": "2025-04-26", "to_date": "2025-12-30", "modified_by": [
            {"norm_id": "1219906", "type": "LEY", "number": "21798", "change": "MODIFICACION", "title": "MODIFICA CUERPOS LEGALES",
             "publication_date": "2025-12-31", "effective_date": "2025-12-31"}]},
        {"kind": "Intermedio", "from_date": "2025-01-14", "to_date": "2025-04-25", "modified_by": [
            {"norm_id": "1212763", "type": "LEY", "number": "21741", "change": "MODIFICACION",
             "publication_date": "2025-04-26", "effective_date": "2025-04-26"}]},
        {"kind": "Intermedio", "from_date": "2023-04-25", "to_date": "2025-01-13", "modified_by": [
            {"norm_id": "1208743", "type": "LEY", "number": "21718", "change": "MODIFICACION",
             "publication_date": "2024-11-29", "effective_date": "2025-01-14"}]},
        {"kind": "Texto Original", "from_date": "2022-05-27", "to_date": "2023-04-24", "modified_by": [
            {"norm_id": "1191531", "type": "LEY", "number": "21558", "change": "MODIFICACION",
             "publication_date": "2023-04-25", "effective_date": "2023-04-25"}]},
    ],
    "articles": [
        {"kind": "Encabezado", "name": None, "text": "LEY NÚM. 21.450", "version_date": "2022-05-27"},
        {"kind": "Título", "name": None, "heading": "TÍTULO I", "text": "TÍTULO I", "version_date": "2025-12-31"},
        _parte("1", "2025-12-31"), _parte("13", "2025-12-30"),  # un día de diferencia también calza
        _parte("3", "2025-04-26"), _parte("2", "2023-04-25"),
        _parte("5", "2022-05-27"), _parte("6", "2022-05-27"),
        _parte("40", "2024-07-31"),  # fecha que no calza con ninguna ley modificadora
    ],
}


def test_armar_la_linea_de_tiempo():
    h = historial.armar(NORMA)
    assert [c["desde"] for c in h["cambios"]] == ["2025-12-31", "2025-04-26", "2025-01-14", "2023-04-25"]
    ultimo = h["cambios"][0]
    assert ultimo["ley"] == "Ley 21.798" and ultimo["tipo"] == "Modificación" and ultimo["norm_id"] == "1219906"
    assert ultimo["articulos"] == ["Artículo 1", "Artículo 13"]  # el Título y el Encabezado no cuentan como artículos
    assert ultimo["url"].endswith("idNorma=1219906")
    assert h["cambios"][1]["articulos"] == ["Artículo 3"]
    assert h["cambios"][2]["articulos"] == []  # la 21.718 ya no conserva texto propio
    assert h["cambios"][3]["articulos"] == ["Artículo 2"]
    assert h["originales"] == ["Artículo 5", "Artículo 6"]
    assert h["otras_fechas"] == [{"desde": "2024-07-31", "articulos": ["Artículo 40"]}]
    assert h["versiones"] == 5 and h["vigente_desde"] == "2025-12-31" and not h["documento_desactualizado"]


def test_pdf_anterior_a_la_version_vigente_queda_desactualizado():
    h = historial.armar(NORMA, fecha_documento="2025-03-01")
    assert h["documento_desactualizado"]
    assert [c["ley"] for c in h["cambios_posteriores"]] == ["Ley 21.798", "Ley 21.741"]
    assert not historial.armar(NORMA, fecha_documento="2025-12-31")["documento_desactualizado"]


@pytest.mark.parametrize("fuente, esperada", [
    ("Biblioteca del Congreso Nacional · Ley Chile (versión del 11-feb-2026)", "2026-02-11"),
    ("Biblioteca del Congreso Nacional · Ley Chile (versión del 9-May-2023)", "2023-05-09"),
    ("Biblioteca del Congreso Nacional · Ley Chile, vía Croma", None),
    ("", None),
])
def test_fecha_del_pdf(fuente, esperada):
    assert historial.fecha_pdf({"fuente_nombre": fuente}) == esperada


@pytest.fixture
def croma(monkeypatch):
    monkeypatch.setattr(servicios, "disponible", lambda s: s == "croma")
    llamadas = []
    monkeypatch.setattr(servicios.mcp, "croma_laws_search",
                        lambda q, per_page, **f: llamadas.append(("buscar", f)) or {"results": [{"norm_id": "1176603"}]})
    monkeypatch.setattr(servicios.mcp, "croma_law",
                        lambda nid, offset, limit: llamadas.append(("norma", nid)) or {"norm": NORMA})
    return llamadas


def test_documento_de_croma_usa_su_id_sin_buscar(croma):
    h = historial.de_documento({"archivo": "croma:1176603", "titulo": "Ley 21.450 · Integración social"})
    assert croma == [("norma", "1176603")] and h["cambios"]
    assert [m["operacion"] for m in metricas.leer()] == ["historial_norma"]


def test_pdf_guardado_busca_por_numero_y_compara_la_version(croma):
    h = historial.de_documento({"archivo": "ley_21450.pdf", "titulo": "Ley 21.450 · Integración social",
                                "fuente_nombre": "Ley Chile (versión del 01-mar-2025)"})
    assert croma[0] == ("buscar", {"type": "ley", "number": "21450"})
    assert h["documento_desactualizado"] and h["fecha_documento"] == "2025-03-01"


def test_ley_que_croma_no_tiene(croma, monkeypatch):
    monkeypatch.setattr(servicios.mcp, "croma_laws_search", lambda *a, **k: {"results": []})
    with pytest.raises(historial.ErrorHistorial, match="todavía no tiene"):
        historial.de_documento({"archivo": "LEY-19628.pdf", "titulo": "Ley 19.628 · Datos personales"})


def test_croma_caido_o_apagado(croma, monkeypatch):
    def caido(*a, **k):
        raise servicios.ServiceError("croma", "timeout")
    monkeypatch.setattr(servicios.mcp, "croma_law", caido)
    with pytest.raises(historial.ErrorHistorial, match="no respondió"):
        historial.de_documento({"archivo": "croma:1", "titulo": "Ley 21.450"})
    monkeypatch.setattr(servicios, "disponible", lambda s: False)
    with pytest.raises(historial.ErrorHistorial, match="necesita"):
        historial.de_documento({"archivo": "croma:1", "titulo": "Ley 21.450"})


def test_fecha_corta_y_linea_de_tiempo_escapa_html():
    assert modulo.fecha("2025-12-31") == "31 dic 2025" and modulo.fecha(None) == ""
    h = historial.armar(NORMA)
    h["cambios"][0]["titulo"] = "<b>MODIFICA</b>"
    html = modulo._linea_de_tiempo(h)
    assert "&lt;b&gt;MODIFICA&lt;/b&gt;" in html and "<b>MODIFICA" not in html
    assert "Versión vigente" in html and "Hoy ningún artículo conserva" in html
    assert "Sin cambios desde entonces: 2 artículos" in html
