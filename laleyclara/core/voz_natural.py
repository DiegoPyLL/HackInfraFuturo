"""Voz natural con ElevenLabs (sponsor), por su servidor MCP local (hif/mcp.py): leer respuestas en voz alta (TTS) y transcribir el dictado (STT, Scribe).

Es opcional. Sin ELEVENLABS_API_KEY, la app usa la voz y el reconocimiento del navegador, como siempre.
Privacidad: el texto de la respuesta (TTS) o el audio dictado (STT) viajan a ElevenLabs. La Ley Clara no guarda ninguno
de los dos. Está declarado en la interfaz y en DECLARACION_IA.md.
"""
import re

from core import servicios

MAX_CARACTERES = 2500  # tope por lectura: cuida los créditos (131 mil caracteres en el plan del evento)


class ErrorVoz(Exception):
    pass


def disponible():
    return servicios.disponible("elevenlabs")


def recortar(texto, maximo=MAX_CARACTERES):
    """Corta en el último fin de frase antes del tope, para no leer media oración."""
    texto = " ".join(str(texto or "").split())
    if len(texto) <= maximo:
        return texto
    corte = texto[:maximo]
    fin = max(corte.rfind(". "), corte.rfind("? "), corte.rfind("! "))
    return corte[:fin + 1] if fin > maximo // 2 else corte


def voz_id():
    """ELEVENLABS_VOICE_ID si está definida; si no, la voz por defecto del servidor MCP (el modelo es multilingüe)."""
    return servicios.config.value("ELEVENLABS_VOICE_ID")


def sintetizar(texto):
    """MP3 con el texto leído. Lanza ErrorVoz si ElevenLabs falla."""
    texto = recortar(texto)
    if not texto:
        raise ErrorVoz("No hay texto que leer.")
    try:
        return servicios.mcp.elevenlabs_tts(texto, voz_id(), language="es")
    except servicios.ServiceError as e:
        raise ErrorVoz("La voz natural no respondió.") from e


def transcribir(audio, nombre="dictado.wav"):
    """Texto dictado, en español. Lanza ErrorVoz si ElevenLabs falla."""
    try:
        texto = servicios.mcp.elevenlabs_stt(audio, filename=nombre, language_code="spa")
    except servicios.ServiceError as e:
        raise ErrorVoz("No pudimos transcribir el audio.") from e
    return re.sub(r"\((?:[^)]*(?:música|ruido|risas|silencio)[^)]*)\)", "", texto, flags=re.I).strip()
