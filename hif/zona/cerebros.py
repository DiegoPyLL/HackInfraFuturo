"""Los modelos que pueden mover el agente (hif/zona/agente.py), detrás de una misma interfaz.

El bucle, las herramientas y el verificador no dependen del modelo. Aquí está lo único que sí: cómo se le habla a
cada uno y cuánto cuesta. Un cerebro lleva la conversación en su propio formato:

    c = cerebros.elegir()                       # el primero que tenga credenciales
    c.empezar(instrucciones, herramientas, encargo)
    turno = c.turno()                           # ▸ llamadas a herramientas (o texto), con su costo
    c.resultados([(id, texto, es_error), …], aviso="…")
    turno = c.turno()

| `AGENTE_MODELO` | Modelo por defecto | Credencial |
|---|---|---|
| `claude` | `claude-opus-5-5` (SDK de Anthropic: razonamiento adaptativo, caché de prompts, respaldo si rechaza) | `ANTHROPIC_API_KEY` o `ant auth login` |
| `cerebras` | `gpt-oss-120b` (formato de OpenAI; US$ 5 de crédito de prueba) | `CEREBRAS_API_KEY` |
| `mistral` | `mistral-large-latest` (*function calling* de `/chat/completions`) | `MISTRAL_API_KEY` |
| `gemini` | `gemini-2.5-flash` (su endpoint con el formato de OpenAI) | `GOOGLE_API_KEY` |
| `compatible` | el de `AGENTE_COMPATIBLE_MODELO`, en cualquier servicio con el formato de OpenAI (OpenRouter, Groq, GitHub Models, Ollama en el equipo…) | `AGENTE_COMPATIBLE_URL` y, si hace falta, `AGENTE_COMPATIBLE_LLAVE` |

Con `auto` (por defecto) se usa el primero de esa lista que tenga credenciales y, si su cuenta falla en el primer
turno (llave inválida, sin saldo o sin acceso: 401, 402, 403), el siguiente que tenga credenciales: así una cuenta de
Mistral sin saldo no deja al agente sin modelo si hay llave de Gemini. `AGENTE_MODELO_CLAUDE`,
`AGENTE_MODELO_MISTRAL`, `AGENTE_MODELO_GEMINI` y `CEREBRAS_MODEL` cambian el modelo de cada uno.
"""

from __future__ import annotations

import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from hif import config
from hif.http import ServiceError

log = logging.getLogger("hif.zona.cerebros")

EFFORT = "medium"
MAX_TOKENS = 16000
# USD por millón de tokens. Claude: entrada, salida, escritura y lectura de caché. Los demás: entrada y salida (la
# entrada que sale de la caché se cobra al 10 % en Mistral). Un modelo que no esté aquí se cobra como el primero de
# su tabla. El servicio «compatible» no tiene precio conocido: su costo sale en 0 y el tope que lo frena es el de pasos.
PRECIOS_CLAUDE = {"claude-opus-5-5": (4.00, 20.00, 5.00, 0.20), "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.10),
                  "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01)}
PRECIOS_MISTRAL = {"mistral-large": (0.70, 2.10), "mistral-medium": (0.40, 2.00), "mistral-small": (0.15, 0.60)}
PRECIOS_GEMINI = {"gemini-2.5-flash": (0.30, 2.50), "gemini-2.5-pro": (1.25, 10.00)}
PRECIOS_CEREBRAS = {"gpt-oss-120b": (0.35, 0.75), "qwen-3.8-27b": (0.99, 1.49)}
FALLBACK_BETA = "server-side-fallback-2026-07-01"
ESPERAS_429 = 4            # veces que se espera cuando el servicio limita las consultas por minuto
ESPERA_MAX_S = 30.0


class SinModelo(RuntimeError):
    """No hay credenciales de ningún modelo para mover el agente."""


class ModeloNoResponde(RuntimeError):
    """El modelo rechazó el encargo, cortó la respuesta o su servicio falló: no hay turno que seguir."""

    def __init__(self, mensaje: str, de_cuenta: bool = False):
        super().__init__(mensaje)
        self.de_cuenta = de_cuenta  # la cuenta no sirve (401, 402, 403): otro proveedor sí podría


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
    contexto: int  # tokens de entrada que admite; 0 si no es una restricción en la práctica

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


def _esperar(segundos: float) -> None:
    time.sleep(segundos)


def _entero(nombre: str, defecto: int) -> int:
    try:
        return max(0, int(os.environ.get(nombre, defecto)))
    except ValueError:
        return defecto


# ---------- Claude ----------

class Claude:
    proveedor = "claude"
    contexto = 0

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


# ---------- los que hablan el formato de chat de OpenAI: Mistral, Cerebras y cualquier servicio compatible ----------

class _Chat:
    """`POST /chat/completions` con `tools`: el modelo devuelve `tool_calls` y cada resultado vuelve en un mensaje
    `role: "tool"`. Las subclases dicen a quién se llama, con qué opciones propias y a qué precio."""
    proveedor = ""
    nombre = ""                 # como se le dice a la persona
    contexto = 0
    estricto = False            # si el servicio acepta `strict` en la definición de una herramienta
    paralelo = True             # si acepta `parallel_tool_calls`
    precios: dict[str, tuple[float, float]] = {}
    descuento_cache = 1.0       # fracción del precio de entrada que se paga por los tokens leídos de la caché

    def __init__(self, chat: Any = None, modelo: str = ""):
        self.modelo = modelo or self._modelo_por_defecto()
        self._chat = chat
        self._mensajes: list[dict[str, Any]] = []
        self._herramientas: list[dict[str, Any]] = []

    def _modelo_por_defecto(self) -> str:
        raise NotImplementedError

    def _enviar(self, mensajes: list[dict[str, Any]], **cuerpo: Any) -> dict[str, Any]:
        raise NotImplementedError

    def _opciones(self) -> dict[str, Any]:
        return {"max_tokens": MAX_TOKENS}

    def _llamar(self, **cuerpo: Any) -> dict[str, Any]:
        mensajes = cuerpo.pop("messages")
        enviar = (lambda m, **c: self._chat(messages=m, **c)) if self._chat is not None else self._enviar
        for intento in range(ESPERAS_429 + 1):
            try:
                return enviar(mensajes, **cuerpo)
            except ServiceError as exc:
                # Un límite por minuto (el plan de prueba de Cerebras admite 5 consultas por minuto) se resuelve
                # esperando; un 5xx pasajero, también. Lo demás no.
                pasajero = exc.status == 429 or (exc.status or 0) >= 500
                if not pasajero or intento == ESPERAS_429:
                    raise
                espera = min(ESPERA_MAX_S, 5.0 * (intento + 1))
                log.info("%s respondió %s: espero %.0f s", self.nombre, exc.status, espera)
                _esperar(espera)
        raise AssertionError("inalcanzable")

    def _motivo(self, exc: ServiceError) -> str:
        return {401: f"La llave de {self.nombre} no es válida.",
                402: f"La cuenta de {self.nombre} no tiene saldo: hay que recargarla.",
                403: f"La cuenta de {self.nombre} no tiene acceso a {self.modelo}.",
                404: f"{self.nombre} no conoce el modelo {self.modelo}.",
                429: f"{self.nombre} está limitando las consultas. Intenta en unos minutos."}.get(
                    exc.status or 0, f"{self.nombre} respondió un error (HTTP {exc.status or '?'}).")

    def empezar(self, instrucciones: str, herramientas: list[dict[str, Any]], encargo: str) -> None:
        self._herramientas = [{"type": "function", "function": {
            "name": h["nombre"], "description": h["descripcion"], "parameters": h["esquema"],
            **({"strict": True} if self.estricto and h.get("estricto") else {})}} for h in herramientas]
        self._mensajes = [{"role": "system", "content": instrucciones}, {"role": "user", "content": encargo}]

    def turno(self) -> Turno:
        try:
            datos = self._llamar(messages=self._mensajes, model=self.modelo, tools=self._herramientas,
                                 tool_choice="auto", **({"parallel_tool_calls": True} if self.paralelo else {}),
                                 **self._opciones())
        except ServiceError as exc:
            raise ModeloNoResponde(self._motivo(exc), de_cuenta=exc.status in (401, 402, 403)) from None
        eleccion = (datos.get("choices") or [{}])[0]
        if eleccion.get("finish_reason") == "length":
            raise ModeloNoResponde("La respuesta superó el máximo de tokens.")
        if eleccion.get("finish_reason") == "error":
            raise ModeloNoResponde(f"{self.nombre} terminó la respuesta con un error.")
        mensaje = eleccion.get("message") or {}
        llamadas = [Llamada(str(t.get("id") or ""), str((t.get("function") or {}).get("name") or ""),
                            _argumentos((t.get("function") or {}).get("arguments")))
                    for t in mensaje.get("tool_calls") or []]
        # El mensaje del asistente vuelve con su contenido y sus llamadas, como lo entregó el servicio.
        self._mensajes.append({"role": "assistant", "content": mensaje.get("content") or "",
                               **({"tool_calls": mensaje["tool_calls"]} if mensaje.get("tool_calls") else {})})
        contenido = mensaje.get("content")
        texto = ("".join(c.get("text", "") for c in contenido if isinstance(c, dict) and c.get("type") == "text")
                 if isinstance(contenido, list) else contenido or "")
        u = datos.get("usage") or {}
        entrada, salida = int(u.get("prompt_tokens") or 0), int(u.get("completion_tokens") or 0)
        cache = int((u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
        p = next((v for k, v in self.precios.items() if self.modelo.startswith(k)),
                 next(iter(self.precios.values()), (0.0, 0.0)))
        return Turno(llamadas=llamadas, texto=texto, entrada=entrada, salida=salida, cache=cache,
                     usd=((entrada - cache) * p[0] + cache * p[0] * self.descuento_cache + salida * p[1]) / 1e6)

    def resultados(self, resultados: list[tuple[str, str, bool]], aviso: str = "") -> None:
        # Después de los resultados no puede venir un mensaje del usuario: el aviso va dentro del último.
        for n, (i, texto, _error) in enumerate(resultados):
            ultimo = n == len(resultados) - 1
            self._mensajes.append({"role": "tool", "tool_call_id": i,
                                   "content": texto + (f"\n\n[Aviso del sistema] {aviso}" if aviso and ultimo else "")})

    def decir(self, texto: str) -> None:
        self._mensajes.append({"role": "user", "content": texto})


class Mistral(_Chat):
    proveedor, nombre = "mistral", "Mistral"
    precios, descuento_cache = PRECIOS_MISTRAL, 0.1

    def _modelo_por_defecto(self) -> str:
        return os.environ.get("AGENTE_MODELO_MISTRAL") or "mistral-large-latest"

    def empezar(self, instrucciones: str, herramientas: list[dict[str, Any]], encargo: str) -> None:
        super().empezar(instrucciones, herramientas, encargo)
        self._clave = "agente-" + uuid.uuid4().hex[:16]  # un id de sesión al azar, nunca datos de la persona

    def _opciones(self) -> dict[str, Any]:
        return {"max_tokens": MAX_TOKENS, "prompt_cache_key": self._clave}

    def _enviar(self, mensajes: list[dict[str, Any]], **cuerpo: Any) -> dict[str, Any]:
        from hif.services import mistral
        return mistral.chat(mensajes, **cuerpo)


class Gemini(_Chat):
    """Gemini por su endpoint con el formato de OpenAI, con la misma llave que el respaldo de redacción
    (hif/zona/llm.py)."""
    proveedor, nombre = "gemini", "Gemini"
    precios, paralelo = PRECIOS_GEMINI, False  # su endpoint compatible no acepta `parallel_tool_calls`

    def _modelo_por_defecto(self) -> str:
        return os.environ.get("AGENTE_MODELO_GEMINI") or "gemini-2.5-flash"

    def _opciones(self) -> dict[str, Any]:
        return {"max_tokens": MAX_TOKENS}

    def _enviar(self, mensajes: list[dict[str, Any]], **cuerpo: Any) -> dict[str, Any]:
        from hif.http import client, json_or_raise
        from hif.zona.llm import GEMINI
        with client(GEMINI, {"Authorization": f"Bearer {config.value('GOOGLE_API_KEY')}"}) as h:
            h.timeout = 180.0
            return json_or_raise("gemini", h.post("/chat/completions", json={"messages": mensajes, **cuerpo}))


class Cerebras(_Chat):
    """Modelos abiertos con *tool calling*, servidos muy rápido (hif/services/cerebras.py). En el plan de prueba el
    contexto es de unos 65 mil tokens: el agente deja de leer antes de llenarlo."""
    proveedor, nombre = "cerebras", "Cerebras"
    precios, estricto, contexto = PRECIOS_CEREBRAS, True, 65_000

    def _modelo_por_defecto(self) -> str:
        return config.value("CEREBRAS_MODEL")

    def _opciones(self) -> dict[str, Any]:
        return {"max_completion_tokens": 8000}  # entrada más salida comparten los 65 mil tokens

    def _enviar(self, mensajes: list[dict[str, Any]], **cuerpo: Any) -> dict[str, Any]:
        from hif.services import cerebras
        return cerebras.chat(mensajes, **cuerpo)


class Compatible(_Chat):
    """Cualquier servicio con el formato de chat de OpenAI: OpenRouter, Groq, GitHub Models, o un modelo en el propio
    equipo con Ollama (`AGENTE_COMPATIBLE_URL=http://localhost:11434/v1`). No sabemos su precio: el costo sale en 0."""
    proveedor, nombre = "compatible", "El servicio compatible"

    def __init__(self, chat: Any = None, modelo: str = ""):
        super().__init__(chat, modelo)
        self.contexto = _entero("AGENTE_COMPATIBLE_CONTEXTO", 0)

    def _modelo_por_defecto(self) -> str:
        return os.environ.get("AGENTE_COMPATIBLE_MODELO", "")

    def _opciones(self) -> dict[str, Any]:
        return {"max_tokens": 8000}

    def _enviar(self, mensajes: list[dict[str, Any]], **cuerpo: Any) -> dict[str, Any]:
        from hif.http import client, json_or_raise
        llave = os.environ.get("AGENTE_COMPATIBLE_LLAVE", "")
        with client(os.environ["AGENTE_COMPATIBLE_URL"].rstrip("/"),
                    {"Authorization": f"Bearer {llave}"} if llave else {}) as h:
            h.timeout = 180.0
            return json_or_raise("compatible", h.post("/chat/completions", json={"messages": mensajes, **cuerpo}))


# ---------- cuál se usa ----------

def _hay_claude() -> bool:
    """Credenciales de Claude sin salir a la red: la llave, un token, o un perfil de `ant auth login`."""
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    perfil = Path(os.environ.get("ANTHROPIC_CONFIG_DIR") or Path.home() / ".config" / "anthropic")
    return perfil.is_dir() and any(perfil.iterdir())


def _hay_compatible() -> bool:
    return bool(os.environ.get("AGENTE_COMPATIBLE_URL") and os.environ.get("AGENTE_COMPATIBLE_MODELO"))


# En este orden se prueba con `AGENTE_MODELO=auto`.
PROVEEDORES: dict[str, tuple[Any, Any]] = {
    "claude": (Claude, _hay_claude),
    "cerebras": (Cerebras, lambda: not config.missing("cerebras")),
    "mistral": (Mistral, lambda: not config.missing("mistral")),
    "gemini": (Gemini, lambda: bool(config.value("GOOGLE_API_KEY"))),
    "compatible": (Compatible, _hay_compatible),
}


def disponible() -> str:
    """El proveedor que movería el agente (`claude`, `cerebras`, `mistral` o `compatible`), o "" si no hay ninguno.
    En el sitio público no hay agente: no se llama a ningún modelo (hif/zona/publico.py)."""
    from hif.zona import publico
    if publico.activo():
        return ""
    pedido = os.environ.get("AGENTE_MODELO", "auto").strip().lower()
    if pedido in PROVEEDORES:
        return pedido if PROVEEDORES[pedido][1]() else ""
    return next((nombre for nombre, (_clase, hay) in PROVEEDORES.items() if hay()), "")


def _con_credenciales() -> list[str]:
    """Los proveedores que se pueden usar, en orden: el pedido en AGENTE_MODELO solo, o todos los que tengan
    credenciales si es `auto`."""
    primero = disponible()
    if not primero:
        return []
    if os.environ.get("AGENTE_MODELO", "auto").strip().lower() in PROVEEDORES:
        return [primero]
    return [nombre for nombre, (_clase, hay) in PROVEEDORES.items() if hay()]


class ConRespaldo:
    """Un cerebro que, si la cuenta del primero falla en el primer turno (401, 402, 403), empieza de nuevo con el
    siguiente proveedor que tenga credenciales. Pasado el primer turno ya no cambia: la conversación es de ese modelo."""

    def __init__(self, nombres: list[str]):
        self._nombres = list(nombres)
        self._actual: Any = PROVEEDORES[self._nombres.pop(0)][0]()
        self._inicio: tuple[str, list[dict[str, Any]], str] | None = None
        self._turnos = 0
        self.cambios: list[str] = []  # «Mistral: la cuenta no tiene saldo» por cada proveedor descartado

    def __getattr__(self, nombre: str) -> Any:  # proveedor, modelo, contexto, nombre…
        return getattr(self._actual, nombre)

    def empezar(self, instrucciones: str, herramientas: list[dict[str, Any]], encargo: str) -> None:
        self._inicio = (instrucciones, herramientas, encargo)
        self._actual.empezar(instrucciones, herramientas, encargo)

    def turno(self) -> Turno:
        while True:
            try:
                t = self._actual.turno()
                self._turnos += 1
                return t
            except ModeloNoResponde as exc:
                if self._turnos or not exc.de_cuenta or not self._nombres or self._inicio is None:
                    raise
                log.warning("%s no sirve (%s): el agente sigue con %s", self._actual.proveedor, exc, self._nombres[0])
                self.cambios.append(f"{getattr(self._actual, 'nombre', self._actual.proveedor)}: {exc}")
                self._actual = PROVEEDORES[self._nombres.pop(0)][0]()
                self._actual.empezar(*self._inicio)

    def resultados(self, resultados: list[tuple[str, str, bool]], aviso: str = "") -> None:
        self._actual.resultados(resultados, aviso)

    def decir(self, texto: str) -> None:
        self._actual.decir(texto)


def elegir() -> Cerebro:
    nombres = _con_credenciales()
    if not nombres:
        raise SinModelo("No hay un modelo para el agente: falta la credencial de Claude (ANTHROPIC_API_KEY o `ant auth "
                        "login`), de Cerebras (CEREBRAS_API_KEY), de Mistral (MISTRAL_API_KEY) o de Gemini "
                        "(GOOGLE_API_KEY), o este es el sitio público.")
    return ConRespaldo(nombres) if len(nombres) > 1 else PROVEEDORES[nombres[0]][0]()
