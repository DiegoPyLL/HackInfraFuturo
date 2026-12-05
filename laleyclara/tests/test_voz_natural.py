"""Voz natural con el MCP de ElevenLabs, simulado (sin red ni créditos)."""
import pytest

from core import servicios, voz_natural


@pytest.fixture(autouse=True)
def sin_voz_propia(monkeypatch):
    monkeypatch.setattr(servicios.config, "value", lambda nombre: "")


def test_usa_la_voz_configurada_o_la_del_servidor(monkeypatch):
    pedidas = []
    monkeypatch.setattr(servicios.mcp, "elevenlabs_tts", lambda t, v, language: pedidas.append((v, language)) or b"mp3")
    voz_natural.sintetizar("Hola.")
    monkeypatch.setattr(servicios.config, "value", lambda nombre: "mi-voz")
    voz_natural.sintetizar("Hola.")
    assert pedidas == [("", "es"), ("mi-voz", "es")]


def test_recorta_en_fin_de_frase():
    corto = voz_natural.recortar("Primera frase. " * 300, 100)
    assert len(corto) <= 100 and corto.endswith(".")


def test_errores_del_mcp_se_vuelven_un_aviso(monkeypatch):
    def falla(*a, **k):
        raise servicios.ServiceError("elevenlabs", "MCP text_to_speech: HTTP 401")
    monkeypatch.setattr(servicios.mcp, "elevenlabs_tts", falla)
    monkeypatch.setattr(servicios.mcp, "elevenlabs_stt", falla)
    with pytest.raises(voz_natural.ErrorVoz):
        voz_natural.sintetizar("Hola.")
    with pytest.raises(voz_natural.ErrorVoz):
        voz_natural.transcribir(b"...")


def test_transcribir_limpia_anotaciones(monkeypatch):
    monkeypatch.setattr(servicios.mcp, "elevenlabs_stt",
                        lambda audio, filename, language_code: "(música de fondo) ¿Puedo usar el celular?")
    assert voz_natural.transcribir(b"...") == "¿Puedo usar el celular?"
