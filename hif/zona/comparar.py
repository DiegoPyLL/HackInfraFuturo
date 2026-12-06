"""El resumen comparativo del reporte conjunto: varios lugares ya investigados, en 3 a 5 frases.

    navegador ──POST /api/comparar {lugares: [...]}──▶ comparar() ──▶ {resumen, con_ia}

- El navegador manda lo que ya tiene de cada lugar: la pregunta, la respuesta del reporte corto, unos resultados y
  las mismas métricas para todos (`METRICAS`), sacadas de las fuentes oficiales de cada investigación.
- Mistral escribe el resumen (prompts/zona/comparar.md) y el código revisa que **cada número** del resumen esté en
  esos datos. Si uno no está, si la IA falla o si no hay llave, el resumen se arma con una plantilla a partir de las
  métricas (`con_ia: false`): nunca sale una cifra que no venga de una fuente.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from hif import config
from hif.zona import llm

log = logging.getLogger("hif.zona.comparar")

PROMPT = config.ROOT / "prompts" / "zona" / "comparar.md"
MIN_LUGARES = 2
MAX_LUGARES = 6
MAX_TEXTO = 400  # caracteres por campo: el reporte corto, no la ficha completa
MAX_LISTA = 3
MAX_RESUMEN = 900

# Lo que se compara: las mismas cifras para todos los lugares (clave → cómo se nombra en el resumen). Las arma el
# navegador (dashboard/src/conjunto.ts) con los mismos nombres. Sin dato (null) no es cero: el SEIA y la SMA solo
# están en las comunas precargadas.
METRICAS = {
    "en_tramite": "proyectos en trámite",
    "aprobados": "proyectos o permisos aprobados",
    "sancionados": "proyectos sancionados por la SMA",
    "estaciones_aire": "estaciones que miden el aire",
    "temas_con_dato": "temas de calidad de vida con dato",
    "datos_oficiales": "datos oficiales con fuente",
}
EXTRAS = ("temas_total",)  # acompaña a temas_con_dato («5 de 8»); no se compara sola


class EntradaInvalida(ValueError):
    """El cuerpo no trae entre 2 y 6 lugares con nombre."""


def _texto(x: Any) -> str:
    return " ".join(str(x or "").split())[:MAX_TEXTO]


def _numero(x: Any) -> float | None:
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    return x


def normalizar(cuerpo: Any) -> list[dict[str, Any]]:
    """Valida y acota lo que manda el navegador."""
    lugares = cuerpo.get("lugares") if isinstance(cuerpo, dict) else None
    if not isinstance(lugares, list):
        raise EntradaInvalida("Falta la lista de lugares.")
    limpios: list[dict[str, Any]] = []
    for x in lugares:
        if not isinstance(x, dict) or not _texto(x.get("nombre")):
            continue
        metricas = x.get("metricas") if isinstance(x.get("metricas"), dict) else {}
        limpios.append({
            "nombre": _texto(x.get("nombre"))[:120],
            "pregunta": _texto(x.get("pregunta")),
            "respuesta": _texto(x.get("respuesta")),
            "metricas": {k: _numero(metricas.get(k)) for k in (*METRICAS, *EXTRAS)},
            "puntos": [_texto(p) for p in (x.get("puntos") or []) if _texto(p)][:MAX_LISTA]
            if isinstance(x.get("puntos"), list) else [],
            "hallazgos": [_texto(h) for h in (x.get("hallazgos") or []) if _texto(h)][:MAX_LISTA]
            if isinstance(x.get("hallazgos"), list) else [],
            "accion": _texto(x.get("accion")),
        })
    if not MIN_LUGARES <= len(limpios) <= MAX_LUGARES:
        raise EntradaInvalida(f"El reporte conjunto compara entre {MIN_LUGARES} y {MAX_LUGARES} lugares "
                              f"(llegaron {len(limpios)}).")
    return limpios


def _cifra(x: float) -> str:
    """12345 → «12.345», como en la pantalla (es-CL)."""
    return f"{x:,.0f}".replace(",", ".") if float(x).is_integer() else str(round(x, 1)).replace(".", ",")


def _unir(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else f"{', '.join(xs[:-1])} y {xs[-1]}"


def numeros(texto: str) -> set[str]:
    """Los números de un texto, sin separadores («1.234» y «1234» son el mismo)."""
    return {re.sub(r"[.,]", "", n) for n in re.findall(r"\d+(?:[.,]\d+)*", texto)}


def plantilla(lugares: list[dict[str, Any]]) -> str:
    """El resumen sin IA: los lugares y hasta 3 métricas que se pueden comparar, con sus cifras tal cual."""
    nombres = [x["nombre"] for x in lugares]
    frases = [f"Revisamos {len(lugares)} lugares: {_unir(nombres)}."]
    for clave, etiqueta in METRICAS.items():
        con = [x for x in lugares if x["metricas"].get(clave) is not None]
        if len(con) < 2:
            continue
        partes = [f"{x['nombre']}, {_cifra(x['metricas'][clave])}" for x in con]
        sin = [x["nombre"] for x in lugares if x["metricas"].get(clave) is None]
        frases.append(f"{etiqueta[0].upper()}{etiqueta[1:]}: {'; '.join(partes)}"
                      + (f" (sin dato en {_unir(sin)})" if sin else "") + ".")
        if len(frases) == 4:
            break
    if len(frases) == 1:
        frases.append("Las fuentes oficiales no traen las mismas cifras para todos los lugares: compáralos en la tabla.")
    frases.append("La respuesta de cada lugar, con su fuente, está más abajo.")
    return " ".join(frases)


def entrada(lugares: list[dict[str, Any]]) -> str:
    bloques = []
    for x in lugares:
        m = x["metricas"]
        cifras = "; ".join(f"{etiqueta}: {_cifra(m[k]) if m.get(k) is not None else 'sin dato'}"
                           + (f" de {_cifra(m['temas_total'])}" if k == "temas_con_dato" and m.get(k) is not None
                              and m.get("temas_total") is not None else "")
                           for k, etiqueta in METRICAS.items())
        lineas = [f'<lugar nombre="{x["nombre"]}">',
                  f"Pregunta de la persona: «{x['pregunta'] or 'sin pregunta'}»",
                  f"Respuesta (fuentes oficiales): {x['respuesta'] or 'no hubo respuesta redactada'}",
                  f"Cifras: {cifras}."]
        lineas += [f"Resultado: {p}" for p in x["puntos"]]
        lineas += [f"Declaró la persona (no verificado): {h}" for h in x["hallazgos"]]
        if x["accion"]:
            lineas.append(f"Acción sugerida: {x['accion']}")
        bloques.append("\n".join(lineas + ["</lugar>"]))
    return "\n\n".join(bloques)


def comparar(lugares: list[dict[str, Any]]) -> dict[str, Any]:
    """{resumen, con_ia, motivo?}. Nunca falla: sin IA (o con una cifra que no está en los datos) usa la plantilla."""
    def respaldo(motivo: str) -> dict[str, Any]:
        return {"resumen": plantilla(lugares), "con_ia": False, "motivo": motivo}

    if not llm.disponible():
        return respaldo("Falta MISTRAL_API_KEY: el resumen se armó solo con las cifras.")
    try:
        datos = llm.json_chat(PROMPT.read_text(encoding="utf-8"), entrada(lugares), max_tokens=700, nombre="comparar")
    except Exception:  # noqa: BLE001  (sin IA queda la plantilla, con las mismas cifras)
        log.exception("comparar falló")
        return respaldo("La IA no respondió: el resumen se armó solo con las cifras.")
    resumen = " ".join(str(datos.get("resumen") or "").split())
    if not resumen:
        return respaldo("La IA no devolvió un resumen: se armó solo con las cifras.")
    permitidos = numeros(json.dumps(lugares, ensure_ascii=False)) | {str(len(lugares))}
    inventados = numeros(resumen) - permitidos
    if inventados:
        log.warning("comparar: cifras que no están en los datos: %s", sorted(inventados))
        return respaldo("El resumen con IA traía cifras que no están en el reporte: se armó solo con las cifras.")
    if len(resumen) > MAX_RESUMEN:  # se corta en la última frase que cabe, nunca a media frase
        corte = resumen[:MAX_RESUMEN]
        fin = max(corte.rfind(". "), corte.rfind("? "), corte.rfind("! "))
        resumen = corte[: fin + 1] if fin > 0 else corte
    return {"resumen": resumen, "con_ia": True}
