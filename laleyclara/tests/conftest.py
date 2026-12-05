import pytest

from core import llm


@pytest.fixture(autouse=True)
def ia_limpia(monkeypatch):
    """Cada prueba parte sin cadena de modelos (aunque el .env local tenga una), sin pausas,
    sin jueza y sin un «último modelo» que haya dejado otra prueba."""
    monkeypatch.delenv("LLM_CADENA", raising=False)
    monkeypatch.delenv("LLM_CADENA_FILTRO", raising=False)
    monkeypatch.delenv("LLM_CADENA_JUEZA", raising=False)
    monkeypatch.delenv("LLM_JUEZA", raising=False)
    llm._pausas.clear()
    llm._hilo.ultimo = None
    yield
    llm._pausas.clear()
    llm._hilo.ultimo = None


@pytest.fixture(autouse=True)
def cuentas_aisladas(monkeypatch, tmp_path):
    """Las pruebas no tocan datos reales ni dependen del .env de quien las corre."""
    monkeypatch.setenv("CUENTAS_ARCHIVO", str(tmp_path / "cuentas.db"))
    monkeypatch.setenv("AUTH_MOCK", "0")
    monkeypatch.setenv("CUENTAS_SECRETO", "")


@pytest.fixture(autouse=True)
def sin_sponsors(monkeypatch):
    """Croma, Firecrawl y ElevenLabs apagados aunque el .env tenga llaves: las pruebas nunca gastan créditos.
    Las pruebas de esos servicios los encienden con monkeypatch."""
    from core import servicios
    monkeypatch.setattr(servicios, "disponible", lambda servicio: False)


@pytest.fixture(autouse=True)
def cache_y_metricas_aislados(monkeypatch, tmp_path):
    """El caché de respuestas y las métricas escriben en una carpeta temporal por prueba."""
    monkeypatch.setenv("CACHE_RESPUESTAS_ARCHIVO", str(tmp_path / "respuestas.db"))
    monkeypatch.setenv("METRICAS_ARCHIVO", str(tmp_path / "llamadas.jsonl"))
    monkeypatch.setenv("VIGILANCIA_CARPETA", str(tmp_path / "vigilancia"))
    monkeypatch.setenv("VIGILANCIA_PAUSA", "0")
    monkeypatch.setenv("DOCUMENTO_PREDETERMINADO", "0")  # la app abre el primero del catálogo, no el Código del Trabajo
