"""Crea (o actualiza) el agente de ElevenLabs del globo «¿Qué pasa en tu zona?».

    python scripts/crear_agente_voz.py            # crea el agente, o lo actualiza si ya hay ELEVENLABS_AGENT_ID
    python scripts/crear_agente_voz.py --ver      # muestra la configuración sin llamar a ElevenLabs

Lee ELEVENLABS_API_KEY de .env.local (o .env). La configuración sale de hif/zona/voz.py y el prompt de
prompts/zona/agente_voz.md: si cambias el prompt, vuelve a correr este script.

La voz del agente es la de voz.VOZ. Los agentes solo aceptan voces que estén en «Mis voces» de la cuenta: si esa
no está, el agente queda con ELEVENLABS_VOICE_ID y el script lo avisa. Cuando agregues la voz a tu cuenta (Voice
Library → Add to my voices), vuelve a correr el script y el agente pasa a usarla.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hif import config  # noqa: E402
from hif.http import ServiceError  # noqa: E402
from hif.zona import voz  # noqa: E402


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--ver", action="store_true", help="solo mostrar la configuración")
    args = a.parse_args()
    cuerpo = voz.config_agente()
    if args.ver:
        print(json.dumps(cuerpo, ensure_ascii=False, indent=2))
        return 0
    if not config.value("ELEVENLABS_API_KEY"):
        print("Falta ELEVENLABS_API_KEY: agrégala a .env.local en la raíz del repo.", file=sys.stderr)
        return 1
    from hif.services import elevenlabs
    actual = config.value("ELEVENLABS_AGENT_ID")

    def guardar(c: dict) -> str:
        if actual:
            elevenlabs.actualizar_agente(actual, c)
            return actual
        return elevenlabs.crear_agente(c)

    try:
        agente = guardar(cuerpo)
    except ServiceError as e:
        respaldo = config.value("ELEVENLABS_VOICE_ID")
        if "voice_not_found" not in str(e) or not respaldo or respaldo == voz.VOZ:
            raise
        print(f"Aviso: la voz {voz.VOZ} no está en «Mis voces» de tu cuenta y los agentes solo usan esas.\n"
              f"El agente queda con tu ELEVENLABS_VOICE_ID; «▶ Escuchar» sigue con {voz.VOZ}.\n"
              "Para que el agente hable con ella: agrégala desde la Voice Library y vuelve a correr este script.\n")
        agente = guardar(voz.config_agente(respaldo))
    # skip_turn: ElevenLabs la ignora si llega junto con la lista de herramientas, así que va en un PATCH aparte.
    elevenlabs.actualizar_agente(agente, {"conversation_config": {"agent": {"prompt": {
        "built_in_tools": voz.HERRAMIENTAS_INTEGRADAS}}}})
    # Los eventos que recibe el navegador: se suman a los que ya tiene el agente (no se pisa la lista por defecto,
    # que el SDK necesita) los de voz.EVENTOS_CLIENTE (interrupción, voz de la persona y texto corregido).
    conversacion = elevenlabs.obtener_agente(agente).get("conversation_config", {}).get("conversation", {})
    actuales = conversacion.get("client_events")
    if not actuales:  # sin la lista de siempre, mandar solo las nuevas dejaría al navegador sin audio
        print(f"Aviso: el agente no informa sus eventos de cliente. Agrega a mano {', '.join(voz.EVENTOS_CLIENTE)} "
              "en ElevenLabs (Advanced → Client events).\n")
    else:
        eventos = voz.eventos_cliente(actuales)
        if eventos != actuales:
            elevenlabs.actualizar_agente(agente, {"conversation_config": {"conversation": {"client_events": eventos}}})
        print(f"Eventos para el navegador: {', '.join(eventos)}")
    if actual:
        print(f"Agente actualizado: {agente}")
    else:
        print(f"Agente creado. Agrega esta línea a .env (o .env.local) y reinicia el servidor:\n\nELEVENLABS_AGENT_ID={agente}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
