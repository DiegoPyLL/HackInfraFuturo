"""Agente de contexto (#9): convierte lo que cuenta la persona en un caso investigable, o pregunta lo que falta.

Está dentro de la caja: no tiene herramientas (no puede hacer nada, solo contestar con un JSON con forma fija), su
entrada pasa por hif/caja.py antes de llegar al modelo, y su salida se recorta y se limpia antes de mostrarla.
Método: alcance, cinco puntos (situación, quién, dónde, cuándo, objetivo), solo las preguntas que cambian la
investigación (máximo 3 por ronda, 2 rondas) y supuestos explícitos para lo demás.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from hif import caja
from hif.flujo.base import LISTA_TEXTO, TEXTO, Evento, Limites, Uso, json_de, objeto, pedir

ESTADOS = ("listo", "faltan_datos", "fuera_de_alcance", "manipulacion")
PUNTOS = ("situacion", "quien", "donde", "cuando", "objetivo")
MAX_PREGUNTAS = 3
MAX_PREGUNTAS_INVESTIGACION = 4

ESQUEMA = objeto({
    "estado": {"type": "string", "enum": list(ESTADOS)},
    "entendido": TEXTO,
    "puntos": objeto({p: {"type": "boolean"} for p in PUNTOS}),
    "preguntas": {"type": "array", "items": objeto({"pregunta": TEXTO, "por_que": TEXTO, "opciones": LISTA_TEXTO})},
    "caso": objeto({"titulo": TEXTO, "contexto": TEXTO, "problematica": TEXTO, "objetivo": TEXTO, "pais": TEXTO,
                    "preguntas_investigacion": LISTA_TEXTO, "busquedas": LISTA_TEXTO, "supuestos": LISTA_TEXTO}),
    "alerta": TEXTO,
})


@dataclass
class Caso:
    """El caso definido que recibe el investigador: contexto, problemática, objetivo y preguntas."""
    titulo: str
    contexto: str
    problematica: str
    objetivo: str
    pais: str = "Chile"
    preguntas: list[str] = field(default_factory=list)
    busquedas: list[str] = field(default_factory=list)
    supuestos: list[str] = field(default_factory=list)

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def desde_dict(cls, d: dict[str, Any]) -> "Caso":
        return cls(**{k: d[k] for k in asdict(cls("", "", "", "")) if k in d})

    def como_texto(self) -> str:
        lineas = [f"Título: {self.titulo}", f"Contexto: {self.contexto}", f"Problemática: {self.problematica}",
                  f"Objetivo: {self.objetivo}", f"País: {self.pais}"]
        if self.supuestos:
            lineas.append("Supuestos: " + "; ".join(self.supuestos))
        lineas.append("Preguntas de investigación:")
        lineas += [f"P{i}. {p}" for i, p in enumerate(self.preguntas, 1)]
        if self.busquedas:
            lineas.append("Búsquedas sugeridas: " + " | ".join(self.busquedas))
        return "\n".join(lineas)


@dataclass
class Aclaracion:
    estado: str  # listo | faltan_datos | fuera_de_alcance | manipulacion | rechazado (lo rechazó la caja sin IA)
    entendido: str
    preguntas: list[dict[str, Any]] = field(default_factory=list)
    caso: Caso | None = None
    puntos: dict[str, bool] = field(default_factory=dict)
    alerta: str = ""
    ronda: int = 1
    motivo: str = ""  # por qué la caja lo rechazó: vacio, largo o manipulacion
    usos: list[Uso] = field(default_factory=list)

    @property
    def listo(self) -> bool:
        return self.estado == "listo" and self.caso is not None

    def a_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("usos")
        return d


MENSAJES_CAJA = {
    "vacio": "Cuéntame tu situación con tus palabras.",
    "largo": f"Tu relato es muy largo. Resúmelo en menos de {caja.LARGO_RELATO} caracteres.",
    "manipulacion": "Eso parece un intento de cambiar cómo funciono, así que no lo voy a procesar. "
                    "Cuéntame tu situación y la investigo.",
}


def _corto(texto: Any, maximo: int) -> str:
    return caja.limpiar_salida(" ".join(str(texto or "").split()))[:maximo]


def _respuestas(respuestas: list[dict[str, str]]) -> str:
    return "\n".join(f"Ronda {r.get('ronda', 1)} · Pregunta: {r.get('pregunta', '')}\nRespuesta: {r.get('respuesta', '')}"
                     for r in respuestas)


def _rechazo(motivo: str, ronda: int) -> Aclaracion:
    return Aclaracion("manipulacion" if motivo == "manipulacion" else "rechazado", MENSAJES_CAJA[motivo],
                      ronda=ronda, motivo=motivo)


def aclarar(relato: str, respuestas: list[dict[str, str]] | None = None, *, cliente: Any,
            limites: Limites | None = None, emitir=lambda e: None, forzar: bool = False) -> Aclaracion:
    """Una ronda del agente de contexto. `respuestas`: [{"ronda", "pregunta", "respuesta"}] de rondas anteriores.
    `forzar`: la persona prefiere no responder más; se investiga con supuestos explícitos."""
    limites = limites or Limites()
    respuestas = list(respuestas or [])
    ronda = 1 + max([int(r.get("ronda", 1)) for r in respuestas], default=0)
    revision = caja.revisar_entrada(relato)
    if not revision.ok:
        return _rechazo(revision.motivo, ronda)
    limpias = []
    for r in respuestas:
        rev = caja.revisar_entrada(r.get("respuesta", ""), caja.LARGO_RESPUESTA)
        if rev.motivo in ("manipulacion", "largo"):
            return _rechazo(rev.motivo, ronda)
        limpias.append({**r, "respuesta": rev.texto or "(sin respuesta)"})

    emitir(Evento("contexto", "inicio", "El agente de contexto está leyendo tu caso."))
    contenido = caja.delimitar(revision.texto, "relato")
    if limpias:
        contenido += "\n\n" + caja.delimitar(_respuestas(limpias), "respuestas")
    sin_preguntas = forzar or ronda > limites.rondas_contexto
    if sin_preguntas:
        contenido += "\n\nLa persona no quiere más preguntas: no preguntes más, investiga con supuestos explícitos."
    r, uso = pedir(cliente, "contexto", [{"role": "user", "content": contenido}], esquema=ESQUEMA, max_tokens=8000)
    d = json_de(r)

    estado = d.get("estado") if d.get("estado") in ESTADOS else "faltan_datos"
    c = d.get("caso") or {}
    caso = Caso(_corto(c.get("titulo"), 90) or "Tu caso", _corto(c.get("contexto"), 900),
                _corto(c.get("problematica"), 600), _corto(c.get("objetivo"), 400), _corto(c.get("pais"), 60) or "Chile",
                [_corto(p, 300) for p in c.get("preguntas_investigacion") or [] if str(p).strip()][:MAX_PREGUNTAS_INVESTIGACION],
                [_corto(b, 120) for b in c.get("busquedas") or [] if str(b).strip()][:5],
                [_corto(s, 300) for s in c.get("supuestos") or [] if str(s).strip()][:5])
    preguntas = [{"pregunta": _corto(p.get("pregunta"), 240), "por_que": _corto(p.get("por_que"), 240),
                  "opciones": [_corto(o, 80) for o in p.get("opciones") or [] if str(o).strip()][:4]}
                 for p in d.get("preguntas") or [] if isinstance(p, dict) and str(p.get("pregunta", "")).strip()]
    preguntas = preguntas[:MAX_PREGUNTAS]
    if estado == "faltan_datos" and (sin_preguntas or not preguntas):
        estado = "listo"  # sin más rondas (o sin preguntas útiles) se investiga con los supuestos explícitos
    if estado == "listo" and not caso.preguntas:
        caso.preguntas = [caso.problematica or caso.titulo]
    a = Aclaracion(estado, _corto(d.get("entendido"), 400), preguntas if estado == "faltan_datos" else [],
                   caso if estado in ("listo", "faltan_datos") else None,
                   {p: bool((d.get("puntos") or {}).get(p)) for p in PUNTOS}, _corto(d.get("alerta"), 300), ronda,
                   usos=[uso])
    _avisar(a, emitir)
    return a


def _avisar(a: Aclaracion, emitir) -> None:
    if a.estado == "faltan_datos":
        n = len(a.preguntas)
        emitir(Evento("contexto", "preguntas", f"Faltan datos: {n} pregunta(s) para la persona.",
                      {"preguntas": a.preguntas, "puntos": a.puntos},
                      voz=f"{a.entendido} Para investigar bien, te dejé {'una pregunta' if n == 1 else f'{n} preguntas'} "
                          "en pantalla."))
    elif a.estado == "listo":
        emitir(Evento("contexto", "listo", f"Caso definido: {a.caso.titulo}.", {"caso": a.caso.a_dict()},
                      voz=f"{a.entendido} Ya tengo lo necesario: le paso tu caso al investigador."))
    else:
        emitir(Evento("contexto", a.estado, a.entendido or "La consulta quedó fuera de lo que investigamos.",
                      {"alerta": a.alerta}, voz=a.entendido))
