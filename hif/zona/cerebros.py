"""Los modelos que pueden mover el agente (hif/zona/agente.py), detrás de una misma interfaz.

El bucle, las herramientas y el verificador no dependen del modelo. Aquí está lo único que sí: cómo se le habla a
cada uno y cuánto cuesta. Un cerebro lleva la conversación en su propio formato:

    c = cerebros.elegir()                       # Claude si hay credenciales; si no, Mistral
    c.empezar(instrucciones, herramientas, encargo)
    turno = c.turno()                           # ▸ llamadas a herramientas (o texto), con su costo
    c.resultados([(id, texto, es_error), …], aviso="…")
    turno = c.turno()

- **Claude** (`claude-opus-5-5`, SDK de Anthropic): razonamiento adaptativo, caché de prompts y respaldo del lado del
  servidor si el modelo rechaza. Los bloques de razonamiento se devuelven intactos en cada turno.
- **Mistral** (`mistral-large-latest`, *function calling* de `/chat/completions`): la llave que ya usa la búsqueda.

`AGENTE_MODELO` elige: `claude`, `mistral` o `auto` (por defecto). `AGENTE_MODELO_CLAUDE` y `AGENTE_MODELO_MISTRAL`
cambian el modelo de cada uno.
"""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from hif import config
from hif.http import ServiceError

EFFORT = "medium"
MAX_TOKENS = 16000
# USD por millón de tokens. Claude: entrada, salida, escritura y lectura de caché. Mistral: entrada, salida y entrada
# en caché (10 % de la entrada, docs/mistral/como-funciona.md §10). Un modelo que no esté aquí se cobra como el más caro.
PRECIOS_CLAUDE = {"claude-opus-5-5": (4.00, 20.00, 5.00, 0.20), "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.10),
                  "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01)}
PRECIOS_MISTRAL = {"mistral-large": (0.70, 2.10), "mistral-medium": (0.40, 2.00), "mistral-small": (0.15, 0.60)}
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class SinModelo(RuntimeError):
    """No hay credenciales de ningún modelo para mover el agente."""


class ModeloNoResponde(RuntimeError):
    """El modelo rechazó el encargo o cortó la respuesta: no hay turno que seguir."""


@dataclass
class Llamada:
    id: str
    nombre: str
    argumentos: dict[str, Any]


@dataclass
class Turno:
    llamadas: list[Llamada] = field(default_factory=list)
    texto: str = ""
    entrada: int = 0
    salida: int = 0
    cache: int = 0
    usd: float = 0.0


class Cerebro(Protocol):
    proveedor: str
    modelo: str

    def empezar(self, instrucciones: str, herramientas: list[dict[str, Any]], encargo: str) -> None: ...

    def turno(self) -> Turno: ...

    def resultados(self, resultados: list[tuple[str, str, bool]], aviso: str = "") -> None: ...

    def decir(self, texto: str) -> None: ...


def _argumentos(crudo: Any) -> dict[str, Any]:
    """Los argumentos de una llamada llegan como objeto o como texto JSON; un texto que no es JSON queda vacío (y la
    herramienta responde que le faltan argumentos)."""
    if isinstance(crudo, dict):
        return crudo
    try:
        datos = json.loads(crudo or "{}")
    except (TypeError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


# ---------- Claude ----------

class Claude:
    proveedor = "claude"

    def __init__(self, cliente: Any = None, modelo: str = "", effort: str = EFFORT):
        self.modelo = modelo or os.environ.get("AGENTE_MODELO_CLAUDE") or "claude-opus-5-5"
        self.effort = effort
        self._cliente = cliente
        self._mensajes: list[dict[str, Any]] = []
        self._system: list[dict[str, Any]] = []
        self._herramientas: list[dict[str, Any]] = []

    def _api(self) -> Any:
        if self._cliente is None:
            from hif.services import claude
            self._cliente = claude.client()
        return self._cliente

    def empezar(self, instrucciones: str, herramientas: list[dict[str, Any]], encargo: str) -> None:
        # Instrucciones y herramientas no cambian entre turnos ni entre encargos: quedan en la caché de prompts.
        self._system = [{"type": "text", "text": instrucciones, "cache_control": {"type": "ephemeral"}}]
        self._herramientas = [{"name": h["nombre"], "description": h["descripcion"], "input_schema": h["esquema"],
                               **({"strict": True} if h.get("estricto") else {})} for h in herramientas]
        self._mensajes = [{"role": "user", "content": encargo}]

    def turno(self) -> Turno:
        import anthropic
        try:
            r = self._api().beta.messages.create(
                model=self.modelo, max_tokens=MAX_TOKENS, system=self._system, tools=self._herramientas,
                messages=self._mensajes, thinking={"type": "adaptive"}, output_config={"effort": self.effort},
                cache_control={"type": "ephemeral"},  # la conversación que crece también se lee de la caché
                betas=[FALLBACK_BETA], fallbacks="default")
        except anthropic.AuthenticationError:
            raise ModeloNoResponde("La llave de Claude no es válida o fue revocada.") from None
        except anthropic.PermissionDeniedError:
            raise ModeloNoResponde(f"La llave de Claude no tiene acceso a {self.modelo}.") from None
        except anthropic.RateLimitError:
            raise ModeloNoResponde("Claude está limitando las consultas. Intenta en unos minutos.") from None
        except anthropic.APIStatusError as exc:
            raise ModeloNoResponde(f"Claude respondió un error (HTTP {exc.status_code}).") from None
        except anthropic.APIConnectionError:
            raise ModeloNoResponde("No hay conexión con Claude.") from None
        if r.stop_reason == "refusal":
            raise ModeloNoResponde("El modelo rechazó el encargo.")
        if r.stop_reason == "max_tokens":
            raise ModeloNoResponde("La respuesta superó el máximo de tokens.")
        self._mensajes.append({"role": "assistant", "content": r.content})  # completo: el razonamiento vuelve intacto
        u = r.usage
        entrada, salida = u.input_tokens or 0, u.output_tokens or 0
        escrita = getattr(u, "cache_creation_input_tokens", 0) or 0
        leida = getattr(u, "cache_read_input_tokens", 0) or 0
        p = PRECIOS_CLAUDE.get(self.modelo, PRECIOS_CLAUDE["claude-opus-5-5"])
        return Turno(
            llamadas=[Llamada(b.id, b.name, _argumentos(b.input)) for b in r.content if b.type == "tool_use"],
            texto="".join(b.text for b in r.content if b.type == "text"),
            entrada=entrada + escrita + leida, salida=salida, cache=leida,
            usd=(entrada * p[0] + salida * p[1] + escrita * p[2] + leida * p[3]) / 1e6)

    def resultados(self, resultados: list[tuple[str, str, bool]], aviso: str = "") -> None:
        # Todos los resultados de un turno van en un solo mensaje; el aviso del operador, después de ellos.
        contenido: list[dict[str, Any]] = [{"type": "tool_result", "tool_use_id": i, "content": texto, "is_error": error}
                                           for i, texto, error in resultados]
        if aviso:
            contenido.append({"type": "text", "text": aviso})
        self._mensajes.append({"role": "user", "content": contenido})

    def decir(self, texto: str) -> None:
        self._mensajes.append({"role": "user", "content": texto})


# ---------- Mistral ----------

class Mistral:
    proveedor = "mistral"

    def __init__(self, chat: Any = None, modelo: str = ""):
        self.modelo = modelo or os.environ.get("AGENTE_MODELO_MISTRAL") or "mistral-large-latest"
        self._chat = chat
        self._mensajes: list[dict[str, Any]] = []
        self._herramientas: list[dict[str, Any]] = []
        self._clave = ""

    def _llamar(self, **cuerpo: Any) -> dict[str, Any]:
        if self._chat is not None:
            return self._chat(**cuerpo)
        from hif.services import mistral
        from hif.zona import llm
        mensajes = cuerpo.pop("messages")
        return llm._con_reintentos(lambda: mistral.chat(mensajes, **cuerpo))

    def empezar(self, instrucciones: str, herramientas: list[dict[str, Any]], encargo: str) -> None:
        self._herramientas = [{"type": "function", "function": {"name": h["nombre"], "description": h["descripcion"],
                                                               "parameters": h["esquema"]}} for h in herramientas]
        self._mensajes = [{"role": "system", "content": instrucciones}, {"role": "user", "content": encargo}]
        self._clave = "agente-" + uuid.uuid4().hex[:16]  # un id de sesión al azar, nunca datos de la persona

    def turno(self) -> Turno:
        try:
            datos = self._llamar(messages=self._mensajes, model=self.modelo, tools=self._herramientas,
                                 tool_choice="auto", parallel_tool_calls=True, max_tokens=MAX_TOKENS,
                                 prompt_cache_key=self._clave)
        except ServiceError as exc:
            motivo = {401: "La llave de Mistral no es válida.",
                      402: "La cuenta de Mistral no tiene saldo: hay que recargarla.",
                      429: "Mistral está limitando las consultas. Intenta en unos minutos."}.get(
                          exc.status or 0, f"Mistral respondió un error (HTTP {exc.status or '?'}).")
            raise ModeloNoResponde(motivo) from None
        eleccion = (datos.get("choices") or [{}])[0]
        if eleccion.get("finish_reason") == "length":
            raise ModeloNoResponde("La respuesta superó el máximo de tokens.")
        if eleccion.get("finish_reason") == "error":
            raise ModeloNoResponde("Mistral terminó la respuesta con un error.")
        mensaje = eleccion.get("message") or {}
        llamadas = [Llamada(str(t.get("id") or ""), str((t.get("function") or {}).get("name") or ""),
                            _argumentos((t.get("function") or {}).get("arguments")))
                    for t in mensaje.get("tool_calls") or []]
        # El mensaje del asistente vuelve tal cual (con sus llamadas y su razonamiento, si lo trae).
        self._mensajes.append({"role": "assistant", "content": mensaje.get("content") or "",
                               **({"tool_calls": mensaje["tool_calls"]} if mensaje.get("tool_calls") else {})})
        contenido = mensaje.get("content")
        texto = ("".join(c.get("text", "") for c in contenido if isinstance(c, dict) and c.get("type") == "text")
                 if isinstance(contenido, list) else contenido or "")
        u = datos.get("usage") or {}
        entrada, salida = int(u.get("prompt_tokens") or 0), int(u.get("completion_tokens") or 0)
        cache = int((u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
        p = next((v for k, v in PRECIOS_MISTRAL.items() if self.modelo.startswith(k)), PRECIOS_MISTRAL["mistral-large"])
        return Turno(llamadas=llamadas, texto=texto, entrada=entrada, salida=salida, cache=cache,
                     usd=((entrada - cache) * p[0] + cache * p[0] * 0.1 + salida * p[1]) / 1e6)

    def resultados(self, resultados: list[tuple[str, str, bool]], aviso: str = "") -> None:
        # Mistral no acepta un mensaje del usuario justo después de los resultados: el aviso va dentro del último.
        for n, (i, texto, _error) in enumerate(resultados):
            ultimo = n == len(resultados) - 1
            self._mensajes.append({"role": "tool", "tool_call_id": i,
                                   "content": texto + (f"\n\n[Aviso del sistema] {aviso}" if aviso and ultimo else "")})

    def decir(self, texto: str) -> None:
        self._mensajes.append({"role": "user", "content": texto})


# ---------- cuál se usa ----------

def _hay_claude() -> bool:
    """Credenciales de Claude sin salir a la red: la llave, un token, o un perfil de `ant auth login`."""
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    perfil = Path(os.environ.get("ANTHROPIC_CONFIG_DIR") or Path.home() / ".config" / "anthropic")
    return perfil.is_dir() and any(perfil.iterdir())


def _hay_mistral() -> bool:
    return not config.missing("mistral")


def disponible() -> str:
    """El proveedor que movería el agente (`claude` o `mistral`), o "" si no hay ninguno. En el sitio público no hay
    agente: no se llama a ningún modelo (hif/zona/publico.py)."""
    from hif.zona import publico
    if publico.activo():
        return ""
    pedido = os.environ.get("AGENTE_MODELO", "auto").strip().lower()
    if pedido == "claude":
        return "claude" if _hay_claude() else ""
    if pedido == "mistral":
        return "mistral" if _hay_mistral() else ""
    return "claude" if _hay_claude() else "mistral" if _hay_mistral() else ""


def elegir() -> Cerebro:
    proveedor = disponible()
    if proveedor == "claude":
        return Claude()
    if proveedor == "mistral":
        return Mistral()
    raise SinModelo("No hay un modelo para el agente: falta la llave de Claude (ANTHROPIC_API_KEY o `ant auth login`) "
                    "o la de Mistral (MISTRAL_API_KEY), o este es el sitio público.")
