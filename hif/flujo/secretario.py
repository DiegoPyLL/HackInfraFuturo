"""Agente secretario (#9): la voz que acompaña a la persona mientras los otros agentes trabajan.

Escucha los eventos del flujo y los cuenta en voz alta con una voz de ElevenLabs (por su servidor MCP), sin frenar
nunca la investigación: trabaja en su propio hilo y, si algo falla, sigue en texto.

- Eventos con `voz` (lo que entendió el agente de contexto, el resultado final): se dicen tal cual, ya están verificados.
- Hitos sin `voz` (búsquedas, lecturas, hallazgos, lo que falta): se juntan y Claude Haiku 5.5 los cuenta en una o
  dos frases, como lo diría una persona. Nunca más de una narración cada `pausa` segundos, y lo encontrado va primero.
- Caja: si la frase trae una cifra que no está en los eventos ("30 días" cuando el hallazgo dice "veinte"), no se dice
  y se usa un texto fijo. Toda narración también se entrega como texto: quien no escucha, lo lee.

Naturalidad (inspirada en el modo de voz de ChatGPT): frases cortas y cálidas escritas para el oído, voz configurable
(ELEVENLABS_VOICE_ID; conviene una voz latinoamericana de la biblioteca) y el modelo de voz más expresivo disponible
(ELEVENLABS_MODELO_SECRETARIO, por defecto eleven_v3). Si ese modelo falla, se vuelve al del servidor y no se insiste.
"""

from __future__ import annotations

import logging
import os
import queue
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from hif import caja, config
from hif.flujo.base import Evento, Uso, pedir, texto_de
from hif.http import ServiceError

log = logging.getLogger("hif.flujo.secretario")

PAUSA = 7.0  # segundos mínimos entre dos narraciones de hitos
MAX_PALABRAS = 45
_FIN = object()


@dataclass
class Narracion:
    texto: str
    audio: bytes | None = None
    origen: str = ""
    momento: float = field(default_factory=time.time)


def modelo_voz() -> str:
    return os.environ.get("ELEVENLABS_MODELO_SECRETARIO", "eleven_v3").strip()


def _ajustes(modelo: str) -> dict[str, float]:
    if modelo.startswith("eleven_v3"):
        return {"stability": 0.5}  # v3: 0.5 es su ajuste "natural"
    return {"stability": 0.45, "similarity_boost": 0.8, "style": 0.15, "speed": 1.0}


def _fijo(lote: list[Evento]) -> str:
    """Lo que se dice si Claude no está o su frase no pasa la caja: siempre verdadero, aunque menos natural."""
    hallazgos = [e for e in lote if e.tipo == "hallazgo"]
    faltante = next((e for e in lote if e.tipo == "faltante"), None)
    if hallazgos:
        dominios = list(dict.fromkeys(e.datos.get("titulo_fuente") or "una fuente" for e in hallazgos))[:2]
        n = len(hallazgos)
        return (f"El investigador archivó {'un dato nuevo' if n == 1 else f'{n} datos nuevos'} de "
                f"{' y '.join(dominios)}.")
    if faltante:
        return "Todavía falta una parte de la respuesta. El investigador va a buscarla en concreto."
    lecturas = [e.datos.get("titulo") for e in lote if e.tipo == "lectura" and e.datos.get("titulo")]
    if lecturas:
        return f"El investigador está leyendo {lecturas[-1]}."
    return "El investigador está buscando fuentes oficiales para tu caso."


class Secretario:
    def __init__(self, *, cliente: Any = None, servicios: Any = None, al_narrar: Callable[[Narracion], None],
                 voz: bool = True, pausa: float = PAUSA, usar_ia: bool = True):
        from hif import mcp
        self.cliente, self.s = cliente, servicios or mcp
        self.al_narrar, self.pausa, self.usar_ia = al_narrar, pausa, usar_ia
        disponible = getattr(self.s, "disponible", lambda nombre: True)
        self.voz = voz and bool(disponible("elevenlabs"))
        self.modelo = modelo_voz()
        self.usos: list[Uso] = []
        self.dichas: list[str] = []
        self._ultima = 0.0
        self._cola: queue.Queue = queue.Queue()
        self._hilo = threading.Thread(target=self._trabajar, name="hif-secretario", daemon=True)
        self._hilo.start()

    # ---------- lo que usa el flujo ----------

    def escuchar(self, evento: Evento) -> None:
        if evento.voz or evento.hito:
            self._cola.put(evento)

    def cerrar(self, espera: float = 25.0) -> None:
        """Termina de decir lo pendiente (hasta `espera` segundos) y se detiene."""
        self._cola.put(_FIN)
        self._hilo.join(espera)

    # ---------- trabajo ----------

    def _trabajar(self) -> None:
        pendiente: Any = None
        while True:
            e = pendiente if pendiente is not None else self._cola.get()
            pendiente = None
            if e is _FIN:
                return
            if e.voz:
                self._decir(e.voz, e.tipo)
                continue
            lote = [e]
            while True:  # junta hitos hasta que pase la pausa, sin adelantar un evento con voz
                restante = self._ultima + self.pausa - time.time()
                try:
                    siguiente = self._cola.get(timeout=restante) if restante > 0 else self._cola.get_nowait()
                except queue.Empty:
                    break
                if siguiente is _FIN or siguiente.voz:
                    pendiente = siguiente
                    break
                lote.append(siguiente)
            self._narrar(lote)

    def _narrar(self, lote: list[Evento]) -> None:
        if any(e.tipo == "hallazgo" for e in lote):  # lo encontrado manda; las búsquedas sobran
            lote = [e for e in lote if e.tipo in ("hallazgo", "faltante")]
        texto = self._frase(lote) if self.usar_ia and self.cliente else ""
        self._decir(texto or _fijo(lote), lote[-1].tipo)

    def _frase(self, lote: list[Evento]) -> str:
        detalle = []
        for e in lote:
            if e.tipo == "hallazgo":
                d = e.datos
                detalle.append(f"- Hallazgo en {d.get('titulo_fuente')} ({'oficial' if d.get('oficial') else 'no oficial'}"
                               f"{', ' + d['articulo'] if d.get('articulo') else ''}): «{d.get('texto', '')[:400]}»")
            else:
                detalle.append(f"- {e.texto}")
        contenido = caja.delimitar("\n".join(detalle), "eventos")
        if self.dichas:
            contenido += "\n\nLo último que dijiste (no lo repitas): «" + self.dichas[-1] + "»"
        try:
            r, uso = pedir(self.cliente, "secretario", [{"role": "user", "content": contenido}], max_tokens=3000)
        except Exception as exc:  # noqa: BLE001  (el secretario nunca detiene el flujo)
            log.warning("el secretario no pudo usar Claude: %s", exc)
            return ""
        self.usos.append(uso)
        frase = caja.limpiar_salida(" ".join(texto_de(r).split()))
        respaldo = " ".join(e.texto + " " + str(e.datos.get("texto", "")) + " " + str(e.datos.get("articulo", ""))
                            for e in lote)
        if not frase or len(frase.split()) > MAX_PALABRAS or caja.cifras_sin_respaldo(frase, respaldo):
            return ""
        return frase

    def _decir(self, texto: str, origen: str) -> None:
        texto = caja.limpiar_salida(" ".join(str(texto or "").split()))[:500]
        if not texto:
            return
        self._ultima = time.time()
        self.dichas.append(texto)
        try:
            self.al_narrar(Narracion(texto, self._audio(texto), origen))
        except Exception as exc:  # noqa: BLE001
            log.warning("no se pudo entregar la narración: %s", exc)

    def _audio(self, texto: str) -> bytes | None:
        if not self.voz:
            return None
        try:
            return self.s.elevenlabs_tts(texto, config.value("ELEVENLABS_VOICE_ID"), language="es",
                                         model_id=self.modelo, **_ajustes(self.modelo))
        except ServiceError as exc:
            if self.modelo:
                log.warning("la voz %s falló (%s); uso la del servidor", self.modelo, exc)
                self.modelo = ""
                return self._audio(texto)
            log.warning("ElevenLabs no respondió (%s); el secretario sigue en texto", exc)
            self.voz = False
            return None
