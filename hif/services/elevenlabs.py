"""ElevenLabs: voz (texto a voz, transcripción y agentes de voz).

`https://api.elevenlabs.io`, header `xi-api-key`. Hay un premio aparte a "Mejor uso de ElevenLabs".
OpenAPI: docs/vendor/elevenlabs/openapi.json
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from hif import config
from hif.http import ServiceError, client, json_or_raise
from hif.services.base import CheckResult

BASE_URL = "https://api.elevenlabs.io"
TTS_MODEL = "eleven_multilingual_v2"  # default de la API; buen español
STT_MODEL = "scribe_v2"


def _http() -> httpx.Client:
    return client(BASE_URL, {"xi-api-key": config.get("elevenlabs")["ELEVENLABS_API_KEY"]})


def subscription() -> dict[str, Any]:
    with _http() as h:
        return json_or_raise("elevenlabs", h.get("/v1/user/subscription"))


def voices(page_size: int = 100) -> list[dict[str, Any]]:
    with _http() as h:
        return json_or_raise("elevenlabs", h.get("/v2/voices", params={"page_size": page_size}))["voices"]


def models() -> list[dict[str, Any]]:
    with _http() as h:
        return json_or_raise("elevenlabs", h.get("/v1/models"))


def tts(text: str, voice_id: str, model_id: str = TTS_MODEL, output_format: str = "mp3_44100_128") -> bytes:
    """Texto a voz. Devuelve el audio (mp3 por defecto)."""
    with _http() as h:
        resp = h.post(
            f"/v1/text-to-speech/{voice_id}",
            params={"output_format": output_format},
            json={"text": text, "model_id": model_id},
            headers={"Accept": "audio/mpeg"},
        )
    if resp.is_error:
        raise ServiceError("elevenlabs", f"HTTP {resp.status_code}: {resp.text[:300]}", resp.status_code)
    return resp.content


def stt(audio: bytes | Path, filename: str = "audio.mp3", model_id: str = STT_MODEL, language_code: str | None = "spa") -> dict[str, Any]:
    """Transcribe audio. `audio` puede ser bytes o una ruta a un archivo."""
    if isinstance(audio, Path):
        filename, audio = audio.name, audio.read_bytes()
    data = {"model_id": model_id}
    if language_code:
        data["language_code"] = language_code
    with _http() as h:
        return json_or_raise("elevenlabs", h.post("/v1/speech-to-text", data=data, files={"file": (filename, audio)}))


# ---------- agentes (Agents Platform, antes Conversational AI) ----------

def signed_url(agent_id: str) -> str:
    """URL firmada (dura unos minutos) para que el navegador abra una conversación sin ver la llave."""
    with _http() as h:
        return json_or_raise("elevenlabs", h.get("/v1/convai/conversation/get-signed-url",
                                                 params={"agent_id": agent_id}))["signed_url"]


def crear_agente(cuerpo: dict[str, Any]) -> str:
    """Crea un agente y devuelve su agent_id."""
    with _http() as h:
        return json_or_raise("elevenlabs", h.post("/v1/convai/agents/create", json=cuerpo))["agent_id"]


def actualizar_agente(agent_id: str, cuerpo: dict[str, Any]) -> dict[str, Any]:
    with _http() as h:
        return json_or_raise("elevenlabs", h.patch(f"/v1/convai/agents/{agent_id}", json=cuerpo))


def obtener_agente(agent_id: str) -> dict[str, Any]:
    """La configuración completa del agente, con los valores por defecto que puso ElevenLabs."""
    with _http() as h:
        return json_or_raise("elevenlabs", h.get(f"/v1/convai/agents/{agent_id}"))


def check() -> CheckResult:
    """Valida la llave leyendo la suscripción (gratis)."""
    sub = subscription()
    used, limit = sub.get("character_count", 0), sub.get("character_limit", 0)
    # «quedan X de Y»: con «X/Y» a secas se leía al revés (como usados), y 476 que quedaban parecían 476 gastados
    return CheckResult("ok", quota=f"quedan {limit - used:,} de {limit:,} créditos", detail=f"plan {sub.get('tier')}")


def fetch() -> dict[str, Any]:
    sub = subscription()
    return {
        "subscription": {k: sub.get(k) for k in ("tier", "character_count", "character_limit", "next_character_count_reset_unix", "status")},
        "voices": [
            {k: v.get(k) for k in ("voice_id", "name", "category", "labels", "preview_url")} for v in voices()
        ],
        "models": [
            {k: m.get(k) for k in ("model_id", "name", "can_do_text_to_speech", "languages")} for m in models()
        ],
    }
