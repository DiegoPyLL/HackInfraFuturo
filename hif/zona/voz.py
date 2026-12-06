"""El agente de ElevenLabs del globo: conversa (por texto o por voz), anota hallazgos e investiga.

    persona ──texto o voz──▶ agente (ElevenLabs Agents) ──herramientas de cliente──▶ el navegador
                                                          · anotar_hallazgo → POST /api/hallazgo (hif/zona/hallazgos.py)
                                                          · investigar      → POST /api/investigar (las 4 etapas)

- El agente se crea o actualiza con `python scripts/crear_agente_voz.py` a partir de `config_agente()` y del prompt
  `prompts/zona/agente_voz.md`. Su id va en `ELEVENLABS_AGENT_ID` (`.env.local`).
- El navegador nunca ve la llave: pide una URL firmada a `GET /api/voz/sesion` y abre la conversación con ella.
  Por defecto en **solo texto** (`text_only`, que el agente permite sobrescribir); el micrófono es opcional.
- «▶ Escuchar» lee el reporte corto con `narrar()`: la voz `a7NxsR5B1mpwgpVa10g3` y el modelo `eleven_v4`, con
  etiquetas de tono ([calm], [serious]…) como en el ejemplo de ElevenLabs.
- Privacidad: el agente no graba la voz y guarda las conversaciones poco tiempo (ver `PRIVACIDAD`).
"""

from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict
from typing import Any

from hif import config
from hif.zona import hallazgos, plan

VOZ = "a7NxsR5B1mpwgpVa10g3"
MODELO = "eleven_v4"
NOMBRE_AGENTE = "AnIA"
NOMBRE = f"{NOMBRE_AGENTE} · ¿Qué pasa en tu zona?"  # nombre del agente en el panel de ElevenLabs
PROMPT = config.ROOT / "prompts" / "zona" / "agente_voz.md"
# Con esto abre AnIA cada conversación: la pantalla lo muestra de entrada y el agente lo dice al conectarse.
PRIMER_MENSAJE = f"¡Hola! Soy {NOMBRE_AGENTE}, ¿en qué te puedo ayudar?"
ESPERA_INVESTIGAR = 120  # s: el máximo que ElevenLabs espera a una herramienta de cliente
PRIVACIDAD = {"record_voice": False, "retention_days": 30}

# tono → etiqueta de audio de ElevenLabs. Solo estos: el texto de la pantalla no puede meter etiquetas propias.
TONOS = {"calma": "[calm]", "serio": "[serious]", "cercano": "[warm]", "enfasis": "[focused]"}
MAX_FRASES = 10
MAX_NARRACION = 1500  # caracteres: un reporte corto, no la ficha completa


def disponible() -> bool:
    """¿Se puede conversar con el agente? Hace falta la llave y el id del agente."""
    return bool(config.value("ELEVENLABS_API_KEY") and config.value("ELEVENLABS_AGENT_ID"))


def puede_narrar() -> bool:
    return bool(config.value("ELEVENLABS_API_KEY"))


def _herramientas() -> list[dict[str, Any]]:
    perfiles = list(plan.PERFILES)
    return [
        {
            "type": "client", "name": "anotar_hallazgo", "expects_response": True, "response_timeout_secs": 20,
            "description": ("Anota algo concreto que la persona declaró haber encontrado o vivido: una servidumbre en "
                            "la escritura, una empresa que contamina, el aire, el agua, el alcantarillado, ruido, luz de noche, "
                            "una obra, un riesgo (quebrada, tsunami, volcán), la seguridad. "
                            "Devuelve a quién acudir. Un hallazgo por llamada."),
            "parameters": {
                "type": "object", "required": ["tipo", "descripcion"],
                "properties": {
                    "tipo": {"type": "string", "enum": list(hallazgos.TIPOS),
                             "description": "El tipo más cercano; «otro» si ninguno calza."},
                    "descripcion": {"type": "string",
                                    "description": "Lo que declaró, en una o dos frases y en sus palabras, sin datos personales."},
                    "lugar": {"type": "string", "description": "Comuna o sector, si lo dijo."},
                },
            },
        },
        {
            "type": "client", "name": "investigar", "expects_response": True,
            "response_timeout_secs": ESPERA_INVESTIGAR,
            "description": ("Revisa las fuentes oficiales del lugar y muestra el resultado en el mapa. Devuelve la "
                            "pregunta de la persona, la respuesta directa a esa pregunta y los resultados (cifras y "
                            "puntos con fuente). Llámala cuando sepas el lugar y qué quiere saber."),
            "parameters": {
                "type": "object", "required": ["lugar", "pregunta"],
                "properties": {
                    "lugar": {"type": "string", "description": "Comuna, sector o dirección en Chile."},
                    "pregunta": {"type": "string",
                                 "description": ("La pregunta de la persona con sus mismas palabras (puedes corregir la "
                                                 "ortografía). Si no la hizo explícita, la que mejor resume lo que quiere "
                                                 "saber. No le sumes lo que declaró: eso ya va en anotar_hallazgo.")},
                    "perfil": {"type": "string", "enum": perfiles, "description": "Quién pregunta."},
                },
            },
        },
    ]


def config_agente(voz_agente: str = VOZ) -> dict[str, Any]:
    """Cuerpo para crear o actualizar el agente (POST /v1/convai/agents/create, PATCH /v1/convai/agents/{id}).

    `voz_agente` es la voz con que habla el agente en modo voz. Los agentes solo aceptan voces que estén en «Mis
    voces» de la cuenta; la narración de «▶ Escuchar» (`narrar`) usa siempre `VOZ`, que la API de texto a voz acepta
    aunque venga de la biblioteca de ElevenLabs.
    """
    return {
        "name": NOMBRE,
        "tags": ["hack-infra-futuro", "globo"],
        "conversation_config": {
            "agent": {
                "first_message": PRIMER_MENSAJE,
                "language": "es",
                "prompt": {"prompt": PROMPT.read_text(encoding="utf-8"), "tools": _herramientas()},
            },
            "tts": {"voice_id": voz_agente, "model_id": MODELO},
        },
        "platform_settings": {
            # el navegador abre en solo texto y, si ya hubo conversación, sin saludo (el saludo no se repite)
            "overrides": {"conversation_config_override": {"conversation": {"text_only": True},
                                                           "agent": {"first_message": True}}},
            "privacy": PRIVACIDAD,
        },
    }


def sesion() -> str:
    """URL firmada para abrir una conversación desde el navegador."""
    from hif.services import elevenlabs
    return elevenlabs.signed_url(config.value("ELEVENLABS_AGENT_ID"))


def texto_narrado(frases: list[dict[str, Any]]) -> str:
    """[{tono, texto}] → «[calm] … [serious] …». Tonos desconocidos van en calma; se quitan los corchetes del texto.

    Si no cabe todo en MAX_NARRACION, se corta entre frases, nunca a media frase (la primera siempre entra).
    """
    partes: list[str] = []
    largo = 0
    for f in frases[:MAX_FRASES]:
        texto = " ".join(str(f.get("texto") or "").replace("[", "(").replace("]", ")").split())
        if not texto:
            continue
        parte = f"{TONOS.get(str(f.get('tono')), TONOS['calma'])} {texto}"
        if partes and largo + 1 + len(parte) > MAX_NARRACION:
            break
        partes.append(parte)
        largo += len(parte) + (1 if len(partes) > 1 else 0)
    return " ".join(partes)[:MAX_NARRACION]


_cache: OrderedDict[str, bytes] = OrderedDict()
_cache_lock = threading.Lock()


def narrar(frases: list[dict[str, Any]]) -> bytes:
    """Audio mp3 del reporte corto. El mismo texto no se paga dos veces (caché en memoria, 32 audios)."""
    from hif.services import elevenlabs
    texto = texto_narrado(frases)
    if not texto:
        raise ValueError("No hay nada que leer.")
    clave = hashlib.sha256(texto.encode()).hexdigest()
    with _cache_lock:
        if clave in _cache:
            _cache.move_to_end(clave)
            return _cache[clave]
    audio = elevenlabs.tts(texto, VOZ, MODELO)
    with _cache_lock:
        _cache[clave] = audio
        while len(_cache) > 32:
            _cache.popitem(last=False)
    return audio
