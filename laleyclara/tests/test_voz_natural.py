"""Voz natural con ElevenLabs, simulada (sin red ni créditos)."""
import pytest

from core import servicios, voz_natural


@pytest.fixture(autouse=True)
def limpio(monkeypatch):
    monkeypatch.setattr(voz_natural, "_voz_elegida", [])
    monkeypatch.setattr(servicios.config, "value", lambda nombre: "")


def test_elige_una_voz_en_espanol(monkeypatch):
    monkeypatch.setattr(servicios.elevenlabs, "voices", lambda: [
        {"voice_id": "en", "name": "Rachel", "labels": {"accent": "american"}},
        {"voice_id": "es", "name": "Lucía", "labels": {"accent": "latin american", "language": "spanish"}}])
    assert voz_natural.voz_id() == "es"


def test_respeta_la_voz_configurada(monkeypatch):
    monkeypatch.setattr(servicios.config, "value", lambda nombre: "mi-voz")
    monkeypatch.setattr(servicios.elevenlabs, "voices", lambda: pytest.fail("no debía listar voces"))
    assert voz_natural.voz_id() == "mi-voz"


def test_recorta_en_fin_de_frase():
    texto = "Primera frase. " * 300
    corto = voz_natural.recortar(texto, 100)
    assert len(corto) <= 100 and corto.endswith(".")


def test_sintetizar_y_errores(monkeypatch):
    monkeypatch.setattr(servicios.config, "value", lambda nombre: "v")
    monkeypatch.setattr(servicios.elevenlabs, "tts", lambda texto, voz: b"mp3:" + texto.encode())
    assert voz_natural.sintetizar("Hola.") == b"mp3:Hola."

    def falla(*a, **k):
        raise servicios.ServiceError("elevenlabs", "HTTP 401", 401)
    monkeypatch.setattr(servicios.elevenlabs, "tts", falla)
    with pytest.raises(voz_natural.ErrorVoz):
        voz_natural.sintetizar("Hola.")


def test_transcribir_limpia_anotaciones(monkeypatch):
    monkeypatch.setattr(servicios.elevenlabs, "stt",
                        lambda audio, filename, language_code: {"text": "(música de fondo) ¿Puedo usar el celular?"})
    assert voz_natural.transcribir(b"...") == "¿Puedo usar el celular?"
