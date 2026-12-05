"""El cliente MCP de hif contra un servidor MCP real por stdio (tests/fixtures/servidor_mcp_falso.py), sin red."""
import sys
from pathlib import Path

import pytest

from hif import mcp
from hif.http import ServiceError

FALSO = Path(__file__).parent / "fixtures" / "servidor_mcp_falso.py"


@pytest.fixture(scope="module", autouse=True)
def servidor_falso():
    original = mcp.servidor
    mcp.servidor = lambda nombre: mcp.Servidor(nombre, (sys.executable, str(FALSO)))
    yield
    mcp.servidor = original


def test_lista_herramientas_y_encuentra_las_de_croma_sin_saber_el_nombre_exacto():
    assert "text_to_speech" in mcp.herramientas("croma")
    assert mcp.buscar_herramienta("croma", ("leychile", "norms", "search")) == "cl_leychile_norms_search_v1"
    assert mcp.buscar_herramienta("croma", ("leychile", "norm"), excluye=("search",)) == "cl_leychile_norm_v1"
    with pytest.raises(ServiceError):
        mcp.buscar_herramienta("croma", ("pjud",))


def test_croma_por_mcp_quita_el_sobre_data():
    assert mcp.croma_laws_search("datos", per_page=3) == {"results": [{"norm_id": "141599", "name": "Ley 19628",
                                                                     "title": "DATOS"}], "per_page": 3}
    assert mcp.croma_law("141599", offset=500)["norm"] == {"norm_id": "141599", "offset": 500, "limit": 500}


def test_audio_llega_como_recurso_embebido():
    assert mcp.elevenlabs_tts("Hola", voice_id="v1") == b"es:v1:Hola"


def test_error_de_herramienta_es_service_error():
    with pytest.raises(ServiceError, match="se cayó"):
        mcp.call("croma", "falla")


def test_disponible_exige_llave(monkeypatch):
    monkeypatch.setattr(mcp.config, "missing", lambda s: ["X"])
    assert not mcp.disponible("firecrawl")


def test_nuestro_servidor_mcp_publica_sus_herramientas(monkeypatch):
    raiz = Path(__file__).resolve().parent.parent
    monkeypatch.setattr(mcp, "servidor", lambda nombre: mcp.Servidor(nombre, (sys.executable, "-m", "hif.servidor_mcp")))
    monkeypatch.chdir(raiz)
    assert {"chile_law_search", "chile_law_read", "chile_law_search_articles", "verify_citation", "chile_law_history",
            "chile_law_current_version", "chile_law_in_practice", "ask_chile_law"} <= set(mcp.herramientas("chile-law"))


def test_datos_quita_el_sobre_de_croma_por_mcp():
    """Croma responde por MCP {status, data, cache_hit}: sin quitar ese sobre, toda búsqueda parecía vacía."""
    from types import SimpleNamespace
    sobre = {"status": "completed", "cache_hit": False, "data": {"total": 187, "results": [{"id": "D509N26"}]}}
    assert mcp.datos(SimpleNamespace(structuredContent=sobre)) == {"total": 187, "results": [{"id": "D509N26"}]}
    assert mcp.datos(SimpleNamespace(structuredContent={"data": {"norm": {"norm_id": "1"}}})) == {"norm": {"norm_id": "1"}}
    contenido = {"status": "ok", "results": []}  # un resultado con "status" propio no se toca
    assert mcp.datos(SimpleNamespace(structuredContent=contenido)) == contenido
