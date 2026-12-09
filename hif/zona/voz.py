"""El agente de ElevenLabs del globo: conversa (por texto o por voz), anota hallazgos e investiga.

    persona ──texto o voz──▶ agente (ElevenLabs Agents) ──herramientas de cliente──▶ el navegador
                                                          · anotar_hallazgo  → POST /api/hallazgo (hif/zona/hallazgos.py)
                                                          · investigar       → POST /api/investigar (las 4 etapas)
                                                          · reporte_conjunto → POST /api/comparar (hif/zona/comparar.py)
                                                          · mostrar_lugar    → el globo y el panel
                                                          · revisar_cuadra   → POST /api/cuadra/interpretar («Tu cuadra»)

- Las herramientas responden al tiro: lo largo (una investigación, el resumen comparativo) sigue en el navegador y,
  al terminar, la pantalla se lo cuenta al agente con un mensaje que empieza con «[Aviso de la app» (`AVISO`). Así
  la conversación no se bloquea mientras se investigan varios lugares a la vez.
- Turnos: el agente espera a que la persona termine la idea, no rellena los silencios y se deja interrumpir
  (`TURNO`). El navegador deja el micrófono abierto mientras el agente habla: el eco lo cancela el navegador.

- El agente se crea o actualiza con `python scripts/crear_agente_voz.py` a partir de `config_agente()` y del prompt
  `prompts/zona/agente_voz.md`. Su id va en `ELEVENLABS_AGENT_ID` (`.env.local`).
- El navegador nunca ve la llave: pide una URL firmada a `GET /api/voz/sesion` y abre la conversación con ella.
  Por defecto en **solo texto** (`text_only`, que el agente permite sobrescribir); el micrófono es opcional.
- «▶ Escuchar» lee el reporte corto con `narrar()`: la voz `a7NxsR5B1mpwgpVa10g3` y el modelo `eleven_v4`, con
  etiquetas de tono ([calm], [serious]…) como en el ejemplo de ElevenLabs. Esa voz es de la biblioteca y pide un plan
  pagado: en una cuenta gratis, `narrar()` y el agente usan la de `ELEVENLABS_VOICE_ID`.
- Privacidad: el agente no graba la voz y guarda las conversaciones poco tiempo (ver `PRIVACIDAD`).
"""

from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict
from typing import Any

from hif import config
from hif.zona import hallazgos, plan, publico

VOZ = "a7NxsR5B1mpwgpVa10g3"
MODELO = "eleven_v4"
NOMBRE_AGENTE = "AnIA"
NOMBRE = f"{NOMBRE_AGENTE} · ¿Qué pasa en tu zona?"  # nombre del agente en el panel de ElevenLabs
PROMPT = config.ROOT / "prompts" / "zona" / "agente_voz.md"
# Con esto abre AnIA cada conversación: la pantalla lo muestra de entrada y el agente lo dice al conectarse.
PRIMER_MENSAJE = f"¡Hola! Soy {NOMBRE_AGENTE}, ¿en qué te puedo ayudar?"
PRIVACIDAD = {"record_voice": False, "retention_days": 30}
# Prefijo de los mensajes que manda la pantalla (no los dijo la persona): el prompt le explica al agente qué hacer.
AVISO = "[Aviso de la app"
# s: el navegador responde cada herramienta al tiro. Lo largo llega después como aviso, no bloquea la conversación.
ESPERA_HERRAMIENTA = 20
# Turnos (por defecto ElevenLabs re-engancha a los 7 s de silencio y corta la conversación a los 10 min).
TURNO = {
    "turn_timeout": 30,  # s: el máximo documentado; con 7 hablaba sola en cada silencio
    "silence_end_call_timeout": -1,  # el silencio no corta la llamada (la pantalla además evita que hable sola)
    "turn_eagerness": "patient",  # deja terminar la idea antes de responder
    "soft_timeout_config": {"timeout_seconds": -1},  # sin muletillas («Hhmmmm...yeah.») mientras piensa
    # un «ajá» mientras el agente habla no lo corta (coincidencia exacta: «sí, pero…» sí interrumpe)
    "interruption_ignore_terms": ["ajá", "aja", "mhm", "ya", "ok", "okey", "claro", "sí", "si"],
}
DURACION_MAXIMA = 1800  # s: media hora para trabajar varios lugares sin que se corte la conversación
# Para quedarse callada cuando se cumple el turno sin nada nuevo, o cuando la persona pide un momento. ElevenLabs no
# la guarda si va en el mismo PATCH que la lista de herramientas: scripts/crear_agente_voz.py la manda aparte.
HERRAMIENTAS_INTEGRADAS = {"skip_turn": {"type": "system", "name": "skip_turn", "description": "",
                                         "params": {"system_tool_type": "skip_turn"}}}
# Eventos que el navegador necesita además de los de siempre: cortar la voz al interrumpir, saber cuándo habla la
# persona (para no pisarla con un aviso) y el texto de lo que el agente alcanzó a decir. Los suma
# scripts/crear_agente_voz.py a la lista que ya tiene el agente (que no se pisa: el SDK necesita audio, ping, etc.).
EVENTOS_CLIENTE = ("interruption", "vad_score", "agent_response_correction")

# tono → etiqueta de audio de ElevenLabs. Solo estos: el texto de la pantalla no puede meter etiquetas propias.
TONOS = {"calma": "[calm]", "serio": "[serious]", "cercano": "[warm]", "enfasis": "[focused]"}
MAX_FRASES = 10
MAX_NARRACION = 1500  # caracteres: un reporte corto, no la ficha completa


# Lo gastado hoy en el sitio público: conversaciones abiertas con AnIA y caracteres leídos por «Escuchar».
_gasto = {"dia": "", "sesiones": 0, "caracteres": 0}
_candado_gasto = threading.Lock()


def _hoy() -> dict[str, Any]:
    from datetime import date
    dia = date.today().isoformat()
    if _gasto["dia"] != dia:
        _gasto.update(dia=dia, sesiones=0, caracteres=0)
    return _gasto


def _en_publico(queda: bool) -> bool:
    """Fuera del sitio público, siempre. En el sitio público, solo con ZONA_PUBLICO_VOZ=1 y mientras quede cupo."""
    return not publico.activo() or (publico.voz() and queda)


MIN_SALDO = 200       # créditos de ElevenLabs: con menos, ni una conversación corta
REVISAR_SALDO_S = 600  # el saldo se pregunta como mucho cada 10 minutos
_saldo = {"cuando": 0.0, "queda": True}


def con_saldo() -> bool:
    """¿Le quedan créditos a la cuenta de ElevenLabs? Sin créditos, el agente responde «The AI agent you are trying to
    reach is not available» y la portada mostraba una AnIA que no podía contestar (pasó el 9-dic-2026, con el plan
    gratis de 10.000 créditos al mes agotado). Entonces la voz se da por apagada: la pantalla vuelve a la caja de
    búsqueda y, cuando el cupo se renueva, la voz vuelve sola. Si ElevenLabs no responde la consulta del saldo, se
    asume que hay (no se apaga la voz por una falla de red)."""
    import time
    if time.monotonic() - _saldo["cuando"] < REVISAR_SALDO_S and _saldo["cuando"]:
        return _saldo["queda"]
    try:
        from hif.services import elevenlabs
        sub = elevenlabs.subscription()
        queda = int(sub.get("character_limit") or 0) - int(sub.get("character_count") or 0) >= MIN_SALDO
    except Exception:  # noqa: BLE001
        queda = True
    _saldo.update(cuando=time.monotonic(), queda=queda)
    return queda


def disponible() -> bool:
    """¿Se puede conversar con el agente? Hace falta la llave y el id del agente, y que la cuenta tenga créditos; en el
    sitio público, además, que la voz esté encendida y queden conversaciones del día."""
    with _candado_gasto:
        queda = _hoy()["sesiones"] < publico.tope_voz_sesiones()
    return (bool(config.value("ELEVENLABS_API_KEY") and config.value("ELEVENLABS_AGENT_ID")) and _en_publico(queda)
            and con_saldo())


def puede_narrar() -> bool:
    with _candado_gasto:
        queda = _hoy()["caracteres"] < publico.tope_voz_caracteres()
    return bool(config.value("ELEVENLABS_API_KEY")) and _en_publico(queda) and con_saldo()


def cobrar_sesion() -> bool:
    """Anota una conversación abierta en el sitio público. False si ya se abrieron las del día."""
    if not publico.activo():
        return True
    with _candado_gasto:
        g = _hoy()
        if g["sesiones"] >= publico.tope_voz_sesiones():
            return False
        g["sesiones"] += 1
        return True


def cobrar_caracteres(n: int) -> bool:
    """Anota lo que «Escuchar» va a leer en el sitio público. False si no cabe en el cupo del día."""
    if not publico.activo():
        return True
    with _candado_gasto:
        g = _hoy()
        if g["caracteres"] + n > publico.tope_voz_caracteres():
            return False
        g["caracteres"] += n
        return True


def _herramienta(nombre: str, descripcion: str, parametros: dict[str, Any]) -> dict[str, Any]:
    """Herramienta de cliente (corre en el navegador). Sin muletilla antes («Déjame revisar…»): el navegador
    responde al tiro y el agente confirma después en una frase."""
    return {"type": "client", "name": nombre, "description": descripcion, "expects_response": True,
            "response_timeout_secs": ESPERA_HERRAMIENTA, "pre_tool_speech": "off", "parameters": parametros}


def _herramientas() -> list[dict[str, Any]]:
    perfiles = list(plan.PERFILES)
    return [
        _herramienta(
            "anotar_hallazgo",
            ("Anota algo concreto que la persona declaró haber encontrado o vivido: una servidumbre en "
             "la escritura, una empresa que contamina, el aire, el agua, el alcantarillado, ruido, luz de noche, "
             "una obra, un riesgo (quebrada, tsunami, volcán), la seguridad. "
             "Devuelve a quién acudir. Un hallazgo por llamada."),
            {
                "type": "object", "required": ["tipo", "descripcion"],
                "properties": {
                    "tipo": {"type": "string", "enum": list(hallazgos.TIPOS),
                             "description": "El tipo más cercano; «otro» si ninguno calza."},
                    "descripcion": {"type": "string",
                                    "description": "Lo que declaró, en una o dos frases y en sus palabras, sin datos personales."},
                    "lugar": {"type": "string", "description": "Comuna o sector al que se refiere."},
                },
            }),
        _herramienta(
            "investigar",
            ("Empieza a revisar las fuentes oficiales de UN lugar y lo muestra en el mapa. Responde de inmediato, "
             "sin esperar el resultado: el resultado llega después como un mensaje «[Aviso de la app]». Para varios "
             "lugares, llámala una vez por lugar, seguidas. Llámala cuando sepas el lugar y qué quiere saber."),
            {
                "type": "object", "required": ["lugar", "pregunta"],
                "properties": {
                    "lugar": {"type": "string", "description": "Comuna, sector o dirección en Chile. Un solo lugar."},
                    "pregunta": {"type": "string",
                                 "description": ("La pregunta de la persona con sus mismas palabras (puedes corregir la "
                                                 "ortografía). Si no la hizo explícita, la que mejor resume lo que quiere "
                                                 "saber. No le sumes lo que declaró: eso ya va en anotar_hallazgo.")},
                    "perfil": {"type": "string", "enum": perfiles, "description": "Quién pregunta."},
                },
            }),
        _herramienta(
            "reporte_conjunto",
            ("Arma el reporte de varios lugares ya investigados (lado a lado, una tabla con las mismas cifras y un "
             "resumen comparativo) y lo abre en el panel, con descarga en PDF. Responde de inmediato: el resumen "
             "comparativo llega después como «[Aviso de la app]»."),
            {
                "type": "object", "required": [],
                "properties": {
                    "lugares": {"type": "array", "items": {"type": "string", "description": "Un lugar ya investigado."},
                                "description": "Los lugares que nombró la persona. Vacío: todos los que estén listos."},
                },
            }),
        _herramienta(
            "mostrar_lugar",
            "Lleva el mapa y el panel a un lugar que ya se está investigando o que ya se investigó.",
            {
                "type": "object", "required": ["lugar"],
                "properties": {"lugar": {"type": "string", "description": "El lugar, como lo nombró la persona."}},
            }),
        _herramienta(
            "tomar_accion",
            ("Ayuda a la persona a actuar sobre lo que encontró: reclamar, denunciar, pedir información, participar en "
             "el SEIA o pedir una reunión. Sin `paso`, abre «Toma acción» en el panel y devuelve los pasos posibles "
             "(a quién, por qué canal, en qué plazo). Con `paso`, abre ese paso con su carta lista y devuelve cómo "
             "enviarla y qué falta completar. Con `detalles`, suma a la carta lo que contó la persona (qué, dónde, "
             "desde cuándo). Nunca envía nada: la persona revisa y envía ella."),
            {
                "type": "object", "required": [],
                "properties": {
                    "lugar": {"type": "string", "description": "El lugar ya investigado. Vacío: el que se está mirando."},
                    "paso": {"type": "string",
                             "description": ("El paso que eligió la persona: su número en la lista que devolviste, o "
                                             "en palabras («denunciar a la empresa», «pedir los datos del aire»).")},
                    "detalles": {"type": "string",
                                 "description": ("Lo que la persona contó para la carta, en sus palabras: qué pasa, dónde "
                                                 "y desde cuándo. Sin nombre, RUT, correo ni teléfono: esos los escribe "
                                                 "ella en la pantalla.")},
                },
            }),
        _herramienta(
            "revisar_cuadra",
            ("Lee lo que hay alrededor de UN punto exacto (no de toda la comuna) y dice qué significa y qué puede "
             "hacer la persona: cuánta gente vive ahí, proyectos en evaluación o con sanción cerca, la altura que "
             "permite el plan regulador donde está publicada, plazas, consultorio y colegios; y los pasos para "
             "actuar (denuncia, observación ciudadana o pregunta formal) con ante quién y en qué plazo. Abre «Tu "
             "cuadra» en el mapa. Úsala cuando la persona pregunte por su cuadra, su esquina o un punto que marcó, o "
             "qué pasaría si ahí se construye un edificio. Sin `lugar`, usa el punto que la persona marcó en el mapa "
             "o el lugar que se está mirando. Con `pisos` y `viviendas`, simula ese edificio: es una simulación, no "
             "un dato de un proyecto. Nunca envía nada: la persona revisa el borrador y lo envía ella."),
            {
                "type": "object", "required": [],
                "properties": {
                    "lugar": {"type": "string",
                              "description": "Un lugar ya investigado en esta conversación. Vacío: el punto marcado en el "
                                             "mapa o el lugar que se está mirando."},
                    "pisos": {"type": "integer", "description": "Pisos del edificio que la persona quiere simular."},
                    "viviendas": {"type": "integer", "description": "Viviendas de ese edificio."},
                },
            }),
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
                "prompt": {
                    "prompt": PROMPT.read_text(encoding="utf-8"),
                    "tools": _herramientas(),
                    "built_in_tools": HERRAMIENTAS_INTEGRADAS,
                },
            },
            "turn": TURNO,
            "conversation": {"max_duration_seconds": DURACION_MAXIMA},
            "tts": {"voice_id": voz_agente, "model_id": MODELO},
        },
        "platform_settings": {
            # el navegador abre en solo texto y, si ya hubo conversación, sin saludo (el saludo no se repite)
            "overrides": {"conversation_config_override": {"conversation": {"text_only": True},
                                                           "agent": {"first_message": True}}},
            "privacy": PRIVACIDAD,
        },
    }


def eventos_cliente(actuales: list[str] | None) -> list[str]:
    """Los eventos que ya recibe el navegador más `EVENTOS_CLIENTE`, sin repetir y en el mismo orden."""
    lista = [e for e in actuales or [] if isinstance(e, str)]
    return lista + [e for e in EVENTOS_CLIENTE if e not in lista]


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
_voz_narrar = VOZ  # pasa a ELEVENLABS_VOICE_ID si la cuenta no puede usar VOZ (ver `narrar`)
# Lo que responde ElevenLabs cuando la cuenta no tiene esa voz: no está en la cuenta, o el plan gratis no la permite.
SIN_ESA_VOZ = ("voice_not_found", "free_users_not_allowed")


def narrar(frases: list[dict[str, Any]]) -> bytes:
    """Audio mp3 del reporte corto. El mismo texto no se paga dos veces (caché en memoria, 32 audios).

    Lee con `VOZ`. Si la cuenta no puede usarla (no la tiene, o es del plan gratis y la voz es de la biblioteca), lee
    con `ELEVENLABS_VOICE_ID` y lo recuerda, igual que hace el agente (scripts/crear_agente_voz.py)."""
    global _voz_narrar
    from hif.http import ServiceError
    from hif.services import elevenlabs
    texto = texto_narrado(frases)
    if not texto:
        raise ValueError("No hay nada que leer.")
    clave = hashlib.sha256(texto.encode()).hexdigest()
    with _cache_lock:
        if clave in _cache:
            _cache.move_to_end(clave)
            return _cache[clave]
    try:
        audio = elevenlabs.tts(texto, _voz_narrar, MODELO)
    except ServiceError as e:
        respaldo = config.value("ELEVENLABS_VOICE_ID")
        if not any(c in str(e) for c in SIN_ESA_VOZ) or not respaldo or respaldo == _voz_narrar:
            raise
        audio = elevenlabs.tts(texto, respaldo, MODELO)
        _voz_narrar = respaldo
    with _cache_lock:
        _cache[clave] = audio
        while len(_cache) > 32:
            _cache.popitem(last=False)
    return audio
