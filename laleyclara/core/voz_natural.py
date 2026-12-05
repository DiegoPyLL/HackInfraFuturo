"""Voz natural con ElevenLabs (sponsor): leer respuestas en voz alta (TTS) y transcribir el dictado (STT, Scribe).

Es opcional. Sin ELEVENLABS_API_KEY, la app usa la voz y el reconocimiento del navegador, como siempre.
Privacidad: el texto de la respuesta (TTS) o el audio dictado (STT) viajan a ElevenLabs. La Ley Clara no guarda ninguno
de los dos. Está declarado en la interfaz y en DECLARACION_IA.md.
"""
import re

from core import servicios

MAX_CARACTERES = 2500  # tope por lectura: cuida los créditos (131 mil caracteres en el plan del evento)
_PALABRAS_ESPANOL = ("spanish", "español", "espanol", "latin", "chile", "mexic", "argentin", "colombia", "es-")
_voz_elegida = []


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


def _en_espanol(voz):
    etiquetas = " ".join(str(v) for v in (voz.get("labels") or {}).values())
    return any(p in f"{etiquetas} {voz.get('name', '')}".lower() for p in _PALABRAS_ESPANOL)


def voz_id():
    """ELEVENLABS_VOICE_ID si está definida; si no, la primera voz de la cuenta en español (o la primera que haya)."""
    propia = servicios.config.value("ELEVENLABS_VOICE_ID")
    if propia:
        return propia
    if not _voz_elegida:
        voces = servicios.elevenlabs.voices()
        if not voces:
            raise ErrorVoz("La cuenta de ElevenLabs no tiene voces.")
        _voz_elegida.append(sorted(voces, key=lambda v: not _en_espanol(v))[0]["voice_id"])
    return _voz_elegida[0]


def sintetizar(texto):
    """MP3 con el texto leído. Lanza ErrorVoz si ElevenLabs falla."""
    texto = recortar(texto)
    if not texto:
        raise ErrorVoz("No hay texto que leer.")
    try:
        return servicios.elevenlabs.tts(texto, voz_id())
    except servicios.ServiceError as e:
        raise ErrorVoz("La voz natural no respondió.") from e


def transcribir(audio, nombre="dictado.wav"):
    """Texto dictado, en español. Lanza ErrorVoz si ElevenLabs falla."""
    try:
        respuesta = servicios.elevenlabs.stt(audio, filename=nombre, language_code="spa")
    except servicios.ServiceError as e:
        raise ErrorVoz("No pudimos transcribir el audio.") from e
    texto = (respuesta or {}).get("text") or ""
    return re.sub(r"\((?:[^)]*(?:música|ruido|risas|silencio)[^)]*)\)", "", texto, flags=re.I).strip()
