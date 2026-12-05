"""El flujo completo (#9): contexto -> investigación -> entrega, con eventos para el secretario y la pantalla.

    from hif.flujo import Flujo
    flujo = Flujo(escuchas=[print])
    a = flujo.aclarar("Me despidieron estando con licencia médica")
    if a.estado == "faltan_datos":           # la persona responde a.preguntas y se vuelve a aclarar
        a = flujo.aclarar(relato, [{"ronda": 1, "pregunta": ..., "respuesta": ...}])
    r = flujo.investigar(a.caso)             # r.entrega.respuesta_corta, r.entrega.fuentes, r.entrega.proximos_pasos
    r2 = flujo.investigar(investigacion=r.investigacion, nueva_pregunta="¿Y si era trabajador a plazo fijo?")

Todo queda en la bóveda (Markdown con [[enlaces]]): el caso, las preguntas, cada fuente, cada hallazgo y la entrega.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

import anthropic

from hif import caja
from hif.boveda import codigo
from hif.flujo import contexto
from hif.flujo.base import ErrorFlujo, Escucha, Evento, Limites, Uso, cliente_por_defecto, costo
from hif.flujo.contexto import Aclaracion, Caso
from hif.flujo.entrega import Entrega, entregar, nota_entrega
from hif.flujo.investigador import Hallazgo, Investigador, hallazgo_desde_nota
from hif.http import ServiceError

log = logging.getLogger("hif.flujo")


@dataclass
class Resultado:
    investigacion: str
    caso: Caso
    entrega: Entrega
    hallazgos: list[Hallazgo]
    revision: dict[str, Any]
    cuenta: dict[str, int]
    usos: list[Uso] = field(default_factory=list)
    segundos: float = 0.0

    @property
    def costo_usd(self) -> float:
        return costo(self.usos)

    def a_dict(self) -> dict[str, Any]:
        return {"estado": "investigado", "investigacion": self.investigacion, "caso": self.caso.a_dict(),
                **self.entrega.a_dict(),
                "hallazgos": [h.a_dict() for h in self.hallazgos], "revision": self.revision,
                "cuenta": self.cuenta, "costo_usd": self.costo_usd, "segundos": round(self.segundos, 1)}


class Flujo:
    def __init__(self, *, cliente: Any = None, servicios: Any = None, boveda: Any = None,
                 escuchas: list[Escucha] | tuple = (), limites: Limites | None = None, usar_croma: bool = True):
        from hif import mcp
        self._cliente, self.servicios, self._boveda = cliente, servicios or mcp, boveda
        self.escuchas = list(escuchas)
        self.limites = limites or Limites.desde_entorno()
        self.usar_croma = usar_croma

    @property
    def cliente(self) -> Any:
        if self._cliente is None:
            self._cliente = cliente_por_defecto()
        return self._cliente

    @property
    def boveda(self) -> Any:
        if self._boveda is None:
            from hif import boveda
            self._boveda = boveda.abrir()
        return self._boveda

    def emitir(self, evento: Evento) -> None:
        for escucha in self.escuchas:
            try:
                escucha(evento)
            except Exception as exc:  # noqa: BLE001  (una pantalla caída no detiene la investigación)
                log.warning("una escucha falló con %s: %s", evento.tipo, exc)

    # ---------- 1. contexto ----------

    def aclarar(self, relato: str, respuestas: list[dict[str, str]] | tuple = (), *, forzar: bool = False) -> Aclaracion:
        try:
            return contexto.aclarar(relato, list(respuestas), cliente=self.cliente, limites=self.limites,
                                    emitir=self.emitir, forzar=forzar)
        except anthropic.APIError as exc:
            raise ErrorFlujo("No pudimos hablar con el modelo de IA. Intenta en un momento.") from exc

    # ---------- 2 y 3. investigación y entrega ----------

    def investigar(self, caso: Caso | None = None, *, investigacion: str = "", nueva_pregunta: str = "") -> Resultado:
        """Investiga un caso nuevo, o sigue uno guardado (`investigacion`) con una pregunta más (`nueva_pregunta`)."""
        inicio = time.time()
        try:
            caso, investigacion, previos = self._preparar(caso, investigacion, nueva_pregunta)
            self.emitir(Evento("flujo", "investigacion", f"Investigación {investigacion} en la bóveda.",
                               {"investigacion": investigacion}))
            investigador = Investigador(caso, investigacion, self.boveda, cliente=self.cliente,
                                        servicios=self.servicios, limites=self.limites, emitir=self.emitir,
                                        previos=previos, usar_croma=self.usar_croma)
            hallazgos = investigador.correr()
            self.emitir(Evento("entrega", "inicio", "El agente de entrega está escribiendo el resultado."))
            entrega = entregar(caso, hallazgos, investigador.revision, cliente=self.cliente)
            citados = list(dict.fromkeys(i for p in entrega.puntos + entrega.proximos_pasos for i in p["hallazgos"]))
            self.boveda.guardar(f"{codigo(investigacion)}-entrega", "entrega", f"Resultado: {caso.titulo}",
                                nota_entrega(entrega), [f"{codigo(investigacion)}-caso", *citados], investigacion,
                                {"fuentes": len(entrega.fuentes), "hallazgos_citados": len(citados)})
        except anthropic.APIError as exc:
            raise ErrorFlujo("No pudimos hablar con el modelo de IA. Intenta en un momento.") from exc
        except ServiceError as exc:
            raise ErrorFlujo(f"Un servicio no respondió ({exc.service}). Intenta en un momento.") from exc
        r = Resultado(investigacion, caso, entrega, hallazgos, investigador.revision, dict(investigador.cuenta),
                      investigador.usos + entrega.usos, time.time() - inicio)
        self.emitir(Evento("entrega", "fin", f"Listo en {r.segundos:.0f} s · US${r.costo_usd:.3f}.",
                           {"investigacion": investigacion, "costo_usd": r.costo_usd},
                           voz=f"Listo. {entrega.respuesta_corta} Abajo tienes las fuentes y los próximos pasos."))
        return r

    def _preparar(self, caso: Caso | None, investigacion: str, nueva_pregunta: str) -> tuple[Caso, str, list[Hallazgo]]:
        b = self.boveda
        if investigacion:  # seguimiento de un caso guardado
            nota = b.leer(f"{codigo(investigacion)}-caso")
            if caso is None:
                if not nota or not nota.datos.get("caso"):
                    raise ErrorFlujo("No encontramos esa investigación en la bóveda.")
                caso = Caso.desde_dict(nota.datos["caso"])
            previos = [hallazgo_desde_nota(n) for n in b.notas(investigacion, "hallazgo")]
            revision = caja.revisar_entrada(nueva_pregunta, caja.LARGO_RESPUESTA)
            if nueva_pregunta and not revision.ok:
                raise ErrorFlujo("No podemos investigar esa pregunta. Escríbela de otra forma.")
            if revision.ok:
                caso.preguntas.append(revision.texto)
                n = len(caso.preguntas)
                b.guardar(f"{codigo(investigacion)}-p{n}", "pregunta", revision.texto, "Pregunta de seguimiento.",
                          [f"{codigo(investigacion)}-caso"], investigacion, {"numero": n})
                b.guardar(f"{codigo(investigacion)}-caso", "caso", caso.titulo, caso.como_texto(), [], investigacion,
                          {"caso": caso.a_dict()})
            return caso, investigacion, previos
        if caso is None:
            raise ErrorFlujo("Falta el caso a investigar.")
        investigacion = b.crear_investigacion(caso.titulo)
        b.guardar(f"{codigo(investigacion)}-caso", "caso", caso.titulo, caso.como_texto(), [], investigacion,
                  {"caso": caso.a_dict()})
        for i, pregunta in enumerate(caso.preguntas, 1):
            b.guardar(f"{codigo(investigacion)}-p{i}", "pregunta", pregunta, f"Pregunta de investigación P{i}.",
                      [f"{codigo(investigacion)}-caso"], investigacion, {"numero": i})
        return caso, investigacion, []

    # ---------- todo de una vez (CLI y servidor MCP) ----------

    def ejecutar(self, relato: str, respuestas: list[dict[str, str]] | tuple = ()) -> Aclaracion | Resultado:
        a = self.aclarar(relato, respuestas)
        return self.investigar(a.caso) if a.listo else a
