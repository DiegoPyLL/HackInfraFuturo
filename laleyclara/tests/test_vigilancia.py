"""Vigilancia de leyes: detectar cambios de versión, borrar el caché de esa ley y avisar PDF desactualizados."""
import importlib.util
from pathlib import Path

import pytest

from core import cache_respuestas, servicios, vigilancia

RAIZ = Path(__file__).resolve().parents[1]
CATALOGO = [
    {"archivo": "ley_21801.pdf", "titulo": "Ley 21.801 · Celulares", "fuente_nombre": "Ley Chile (versión del 11-feb-2026)"},
    {"archivo": "Ley-21643.pdf", "titulo": "Ley 21.643 · Ley Karin", "fuente_nombre": "Ley Chile (versión del 03-ene-2025)"},
    {"archivo": "LEY-19628.pdf", "titulo": "Ley 19.628 · Datos personales", "fuente_nombre": "Ley Chile (versión del 09-may-2023)"},
    {"archivo": "ficticio.txt", "titulo": "Ley 99.999 · Ejemplo", "ficticio": True},
]


@pytest.fixture
def croma(monkeypatch):
    """Croma con versiones vigentes configurables. La 19.628 no está en Croma (como en la realidad)."""
    vigentes = {"21801": ("1221284", "2026-02-11"), "21643": ("1200096", "2025-01-03")}
    llamadas = []
    monkeypatch.setattr(servicios, "disponible", lambda s: s == "croma")
    monkeypatch.setattr(vigilancia.documento, "listar", lambda: CATALOGO)

    def buscar(q, per_page, **f):
        llamadas.append(f["number"])
        nid, fecha = vigentes.get(f["number"], (None, None))
        return {"results": [{"norm_id": nid, "current_version_date": fecha}] if nid else []}

    monkeypatch.setattr(servicios.mcp, "croma_laws_search", buscar)
    return vigentes, llamadas


def test_leyes_vigiladas_salta_ficticias_y_suma_extra(croma, monkeypatch):
    monkeypatch.setenv("VIGILANCIA_EXTRA", "21.450, 16744")
    leyes = vigilancia.leyes_vigiladas()
    assert set(leyes) == {"21801", "21643", "19628", "21450", "16744"}
    assert leyes["21450"] == [] and leyes["21801"][0]["archivo"] == "ley_21801.pdf"


def test_primera_revision_guarda_estado_sin_avisar_cambios(croma):
    informe = vigilancia.revisar()
    assert informe["revisadas"] == 3 and informe["cambios"] == [] and informe["pdf_desactualizados"] == []
    assert informe["sin_cobertura"] == ["19628"]
    assert vigilancia.leer_estado()["21643"]["vigente_desde"] == "2025-01-03"


def test_cambio_de_version_se_registra_y_borra_el_cache_de_esa_ley(croma):
    vigentes, _ = croma
    vigilancia.revisar()
    doc_karin = {"archivo": "Ley-21643.pdf", "texto_norm": "texto"}
    doc_otro = {"archivo": "ley_21801.pdf", "texto_norm": "otro"}
    for d in (doc_karin, doc_otro, {"archivo": "croma:1200096", "texto_norm": "x"}):
        cache_respuestas.guardar(cache_respuestas.clave("explicar", "hola", d), "explicar", "hola", d, {"respuesta": {}})

    vigentes["21643"] = ("1200096", "2026-12-01")  # sale una versión nueva de la Ley Karin
    informe = vigilancia.revisar()
    cambio = informe["cambios"][0]
    assert (cambio["ley"], cambio["antes"], cambio["ahora"], cambio["respuestas_borradas"]) == ("21643", "2025-01-03", "2026-12-01", 2)
    assert cache_respuestas.leer(cache_respuestas.clave("explicar", "hola", doc_karin)) is None
    assert cache_respuestas.leer(cache_respuestas.clave("explicar", "hola", doc_otro)) is not None  # las demás leyes no se tocan
    assert informe["pdf_desactualizados"] == [{"ley": "21643", "archivo": "Ley-21643.pdf", "pdf": "2025-01-03",
                                               "vigente": "2026-12-01", "norm_id": "1200096"}]
    assert [c["ley"] for c in vigilancia.cambios_registrados()] == ["21643"]
    assert vigilancia.revisar()["cambios"] == []  # el mismo cambio no se avisa dos veces


def test_una_ley_con_error_no_detiene_la_revision(croma, monkeypatch):
    original = servicios.mcp.croma_laws_search

    def buscar(q, per_page, **f):
        if f["number"] == "21801":
            raise servicios.ServiceError("croma", "timeout")
        return original(q, per_page, **f)

    monkeypatch.setattr(servicios.mcp, "croma_laws_search", buscar)
    informe = vigilancia.revisar()
    assert [e["ley"] for e in informe["errores"]] == ["21801"] and informe["revisadas"] == 2


def test_sin_croma_no_vigila():
    with pytest.raises(servicios.ServiceError):
        vigilancia.revisar()


def _script():
    spec = importlib.util.spec_from_file_location("vigilar_leyes", RAIZ / "scripts" / "vigilar_leyes.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_informe_en_markdown():
    md = _script().markdown({"revisadas": 3, "errores": [], "sin_cobertura": ["19628"],
                             "cambios": [{"ley": "21643", "norm_id": "1200096", "antes": "2025-01-03", "ahora": "2026-12-01",
                                          "respuestas_borradas": 2}],
                             "pdf_desactualizados": [{"ley": "21643", "archivo": "Ley-21643.pdf", "pdf": "2025-01-03",
                                                      "vigente": "2026-12-01", "norm_id": "1200096"}]})
    assert "## Leyes que cambiaron" in md and "idNorma=1200096" in md and "| 2 |" in md
    assert "## PDF guardados que quedaron atrás" in md and "`Ley-21643.pdf`" in md
    assert "Sin cobertura en Croma" in md and "Ley 19628" in md
    todo_bien = _script().markdown({"revisadas": 2, "errores": [], "sin_cobertura": [], "cambios": [], "pdf_desactualizados": []})
    assert "Todo al día." in todo_bien
