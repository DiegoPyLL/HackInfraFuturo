"""Agente de entrega (#9): escribe el resultado solo con los hallazgos archivados, y el código lo revisa.

Cada punto y cada próximo paso cita ids de hallazgos. El código comprueba que esos hallazgos existan y que toda cifra
del texto (plazos, montos, números de ley) esté en lo que cita; la respuesta corta, contra todos los hallazgos.
Lo que no pase tiene un intento de corrección; si vuelve a fallar, se quita y el resultado lo dice.

Entrega: la respuesta a la duda original, las fuentes utilizadas (las arma el código, no el modelo) y el seguimiento
(próximos pasos que describen las fuentes y preguntas abiertas). Queda en la bóveda como nota `entrega`.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from hif import caja
from hif.flujo.base import LISTA_TEXTO, TEXTO, Uso, json_de, objeto, pedir
from hif.flujo.contexto import Caso
from hif.flujo.investigador import Hallazgo, lista_hallazgos

_CON_RESPALDO = objeto({"texto": TEXTO, "hallazgos": LISTA_TEXTO})
ESQUEMA = objeto({
    "respuesta_corta": TEXTO,
    "puntos": {"type": "array", "items": _CON_RESPALDO},
    "proximos_pasos": {"type": "array", "items": _CON_RESPALDO},
    "preguntas_abiertas": LISTA_TEXTO,
    "advertencias": LISTA_TEXTO,
})
MAX_PUNTOS, MAX_PASOS = 6, 5


@dataclass
class Entrega:
    respuesta_corta: str
    puntos: list[dict[str, Any]] = field(default_factory=list)
    proximos_pasos: list[dict[str, Any]] = field(default_factory=list)
    preguntas_abiertas: list[str] = field(default_factory=list)
    advertencias: list[str] = field(default_factory=list)
    fuentes: list[dict[str, Any]] = field(default_factory=list)
    quitados: list[str] = field(default_factory=list)  # lo que el código no pudo respaldar
    usos: list[Uso] = field(default_factory=list)

    def a_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("usos")
        return d


def _limpio(texto: Any, maximo: int) -> str:
    return caja.limpiar_salida(" ".join(str(texto or "").split()))[:maximo]


def _revisar(datos: dict[str, Any], por_id: dict[str, Hallazgo]) -> tuple[dict[str, Any], list[str]]:
    """Deja solo lo respaldado. Devuelve (datos limpios, problemas en palabras para el intento de corrección)."""
    problemas: list[str] = []
    limpio: dict[str, Any] = {}
    for campo, maximo in (("puntos", MAX_PUNTOS), ("proximos_pasos", MAX_PASOS)):
        buenos = []
        for item in (datos.get(campo) or [])[:maximo]:
            if not isinstance(item, dict):
                continue
            texto = _limpio(item.get("texto"), 500)
            ids = [i for i in dict.fromkeys(str(x).strip() for x in item.get("hallazgos") or []) if i in por_id]
            if not texto:
                continue
            if not ids:
                problemas.append(f"«{texto}» no cita ningún hallazgo existente")
                continue
            faltan = caja.cifras_sin_respaldo(texto, " ".join(por_id[i].respaldo() for i in ids))
            if faltan:
                problemas.append(f"«{texto}» trae cifras que no están en {', '.join(ids)}: {faltan}")
                continue
            buenos.append({"texto": texto, "hallazgos": ids})
        limpio[campo] = buenos
    corta = _limpio(datos.get("respuesta_corta"), 600)
    faltan = caja.cifras_sin_respaldo(corta, " ".join(h.respaldo() for h in por_id.values()))
    if faltan:
        problemas.append(f"la respuesta corta trae cifras que no están en ningún hallazgo: {faltan}")
        corta = ""
    limpio["respuesta_corta"] = corta
    limpio["preguntas_abiertas"] = [_limpio(p, 300) for p in datos.get("preguntas_abiertas") or [] if str(p).strip()][:5]
    limpio["advertencias"] = [_limpio(a, 300) for a in datos.get("advertencias") or [] if str(a).strip()][:5]
    return limpio, problemas


def fuentes_citadas(entrega: dict[str, Any], por_id: dict[str, Hallazgo]) -> list[dict[str, Any]]:
    """Las fuentes utilizadas: las de los hallazgos citados, en orden de aparición. No las elige el modelo."""
    vistas: dict[str, dict[str, Any]] = {}
    for item in entrega.get("puntos", []) + entrega.get("proximos_pasos", []):
        for i in item["hallazgos"]:
            h = por_id[i]
            f = vistas.setdefault(h.fuente_id, {"fuente_id": h.fuente_id, "nota": h.nota_fuente,
                                                "titulo": h.titulo_fuente, "url": h.url, "dominio": h.dominio,
                                                "oficial": h.oficial, "hallazgos": []})
            if i not in f["hallazgos"]:
                f["hallazgos"].append(i)
    return list(vistas.values())


def entregar(caso: Caso, hallazgos: list[Hallazgo], revision: dict[str, Any], *, cliente: Any) -> Entrega:
    usos: list[Uso] = []
    if not hallazgos:
        return Entrega("No encontramos fuentes que respondan tu duda con respaldo suficiente, así que preferimos "
                       "no adivinar.", preguntas_abiertas=list(caso.preguntas),
                       advertencias=["La investigación no archivó hallazgos verificados."])
    por_id = {h.id: h for h in hallazgos}
    estado = "Suficiente" if revision.get("suficiente") else "Con vacíos: " + "; ".join(revision.get("faltantes") or [])
    contenido = (caja.delimitar(caso.como_texto(), "caso") + "\n\n" +
                 caja.delimitar(lista_hallazgos(hallazgos), "hallazgos") +
                 f"\n\nRevisión de suficiencia: {estado}.")
    mensajes: list[dict[str, Any]] = [{"role": "user", "content": contenido}]
    r, uso = pedir(cliente, "entrega", mensajes, esquema=ESQUEMA, max_tokens=16_000)
    usos.append(uso)
    datos, problemas = _revisar(json_de(r), por_id)
    if problemas:  # un intento de corrección, como con las citas del agente de normativa
        mensajes += [{"role": "assistant", "content": r.content},
                     {"role": "user", "content": "El código no pudo respaldar esto:\n- " + "\n- ".join(problemas) +
                      "\nCorrige solo eso: cita hallazgos que lo respalden y usa sus cifras exactas, o quítalo. "
                      "Devuelve el resultado completo."}]
        r, uso = pedir(cliente, "entrega", mensajes, esquema=ESQUEMA, max_tokens=16_000)
        usos.append(uso)
        datos, problemas = _revisar(json_de(r), por_id)
    quitados = [p.split("»")[0].lstrip("«") if p.startswith("«") else p for p in problemas]
    advertencias = list(datos["advertencias"])
    if not datos["respuesta_corta"]:
        datos["respuesta_corta"] = ("Revisa los puntos de abajo: cada uno tiene su respaldo." if datos["puntos"] else
                                    "Con lo que encontramos no podemos responder tu duda con respaldo suficiente.")
    if quitados:
        advertencias.append(f"Quitamos {len(quitados)} afirmación(es) que no pudimos respaldar con las fuentes.")
    if any(not h.oficial for h in hallazgos if any(h.id in p["hallazgos"] for p in datos["puntos"])):
        advertencias.append("Parte de la respuesta se apoya en fuentes no oficiales: están marcadas abajo.")
    return Entrega(datos["respuesta_corta"], datos["puntos"], datos["proximos_pasos"], datos["preguntas_abiertas"],
                   list(dict.fromkeys(advertencias)), fuentes_citadas(datos, por_id), quitados, usos)


def nota_entrega(entrega: Entrega) -> str:
    """El cuerpo Markdown de la nota `entrega` en la bóveda."""
    lineas = ["## Respuesta", "", entrega.respuesta_corta, ""]
    lineas += [f"- {p['texto']} (respaldo: {', '.join(p['hallazgos'])})" for p in entrega.puntos]
    lineas += ["", "## Fuentes utilizadas", ""]
    lineas += [f"- {f['titulo']} · {f['url']}{'' if f['oficial'] else ' · NO oficial'}" for f in entrega.fuentes]
    lineas += ["", "## Seguimiento", ""]
    lineas += [f"- Paso: {p['texto']} (respaldo: {', '.join(p['hallazgos'])})" for p in entrega.proximos_pasos]
    lineas += [f"- Pregunta abierta: {p}" for p in entrega.preguntas_abiertas]
    lineas += [f"- Advertencia: {a}" for a in entrega.advertencias]
    return "\n".join(lineas)
