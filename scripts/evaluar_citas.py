"""Evaluación del pitch: ¿cuántas citas legales inventa Claude solo y cuántas con chile-law? (paso 5 de la especificación).

    python scripts/evaluar_citas.py              # muestra el plan y el costo estimado, no gasta nada
    python scripts/evaluar_citas.py --si         # corre las 20 preguntas en las dos condiciones (gasta tokens y créditos)
    python scripts/evaluar_citas.py --si --n 3   # solo las 3 primeras, para probar

Las mismas preguntas (tests/casos_urbanos.json por defecto, o --casos laborales) a Claude en dos condiciones:
- **solo**: sin herramientas, responde con lo que sabe y entrega sus citas;
- **chile-law**: con las herramientas de nuestro MCP (buscar, leer, buscar artículos, verificar cita), ejecutadas en este
  proceso con el mismo código que sirve el MCP público.

Las dos entregan la respuesta en el mismo JSON (structured outputs): {respuesta, citas: [{ley, articulo, texto}]}.
Después cada cita se verifica con verify_citation (determinista, contra el texto oficial): literal en ese artículo, en
otro artículo, inexistente o de una ley que no existe. Además, en las preguntas con `debe_decir`, se revisa el dato
clave (ej. 42 horas de jornada hoy, no 40 ni 45). No hay juez de IA: todo se mide con código.

Escribe docs/EVALUACION.md (tabla y frase para el pitch) y docs/evaluacion/resultados.json (todo el detalle).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")
os.environ.setdefault("MCP_PRESUPUESTO_ARCHIVO", str(RAIZ / "data" / "evaluacion" / "presupuesto.json"))  # no gasta el del MCP público
os.environ.setdefault("MCP_TOPE_CREDITOS", "2000")

from hif import agente, servidor_mcp  # noqa: E402
from hif.normativa import verificacion  # noqa: E402

CASOS = {"laborales": RAIZ / "tests" / "casos_laborales.json", "urbanos": RAIZ / "tests" / "casos_urbanos.json"}
SALIDA_MD = RAIZ / "docs" / "EVALUACION.md"
SALIDA_JSON = RAIZ / "docs" / "evaluacion" / "resultados.json"
MODELO = agente.MODELO
EFFORT = "medium"
MAX_PASOS = 14
FALLBACK_BETA = agente.FALLBACK_BETA

FORMATO = {"type": "json_schema", "schema": {
    "type": "object", "additionalProperties": False, "required": ["respuesta", "citas"],
    "properties": {
        "respuesta": {"type": "string", "description": "Respuesta en español, clara y breve."},
        "citas": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["ley", "articulo", "texto"],
            "properties": {
                "ley": {"type": "string", "description": "Ej. 'Código del Trabajo' o 'Ley 21.561'."},
                "articulo": {"type": "string", "description": "Ej. 'Artículo 22' o 'Artículo primero transitorio'."},
                "texto": {"type": "string", "description": "Copia literal del texto legal, de 8 a 60 palabras."},
            }}},
    }}}

SISTEMA = {
    "solo": ("Eres un asistente legal chileno. Responde la pregunta sobre derecho chileno vigente hoy "
             "(diciembre de 2026). Respalda cada afirmación con citas LITERALES del texto legal: ley, artículo y el "
             "texto exacto (8 a 60 palabras). Si no recuerdas el texto exacto, no inventes la cita."),
    "chile-law": (servidor_mcp.INSTRUCCIONES + "\n\nResponde la pregunta sobre derecho chileno vigente hoy "
                  "(diciembre de 2026). Usa las herramientas para leer el texto oficial. Respalda cada afirmación con "
                  "citas LITERALES (8 a 60 palabras) que hayas comprobado con verify_citation."),
}


def _esquema(propiedades: dict, requeridas: list[str]) -> dict:
    return {"type": "object", "additionalProperties": False, "required": requeridas, "properties": propiedades}


HERRAMIENTAS = [
    {"name": "chile_law_search", "strict": True, "description": servidor_mcp.chile_law_search.__doc__,
     "input_schema": _esquema({"query": {"type": "string"}, "number": {"type": "string"}, "type": {"type": "string"}},
                              ["query", "number", "type"])},
    {"name": "chile_law_read", "strict": True, "description": servidor_mcp.chile_law_read.__doc__,
     "input_schema": _esquema({"law": {"type": "string"}, "article": {"type": "string"},
                               "offset": {"type": "integer"}, "limit": {"type": "integer"}},
                              ["law", "article", "offset", "limit"])},
    {"name": "chile_law_search_articles", "strict": True, "description": servidor_mcp.chile_law_search_articles.__doc__,
     "input_schema": _esquema({"query": {"type": "string"}, "law": {"type": "string"}}, ["query", "law"])},
    {"name": "verify_citation", "strict": True, "description": servidor_mcp.verify_citation.__doc__,
     "input_schema": _esquema({"law": {"type": "string"}, "article": {"type": "string"}, "quoted_text": {"type": "string"}},
                              ["law", "article", "quoted_text"])},
]
_FUNCIONES = {h["name"]: getattr(servidor_mcp, h["name"]) for h in HERRAMIENTAS}
MAX_RESULTADO = 30_000  # caracteres de un resultado de herramienta


@dataclass
class Corrida:
    caso: str
    condicion: str
    respuesta: str = ""
    citas: list[dict] = field(default_factory=list)
    herramientas: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cache_write: int = 0
    cache_read: int = 0
    segundos: float = 0.0
    error: str = ""

    @property
    def costo_usd(self) -> float:
        p = agente.PRECIOS
        return (self.input_tokens * p["input"] + self.output_tokens * p["output"]
                + self.cache_write * p["cache_write"] + self.cache_read * p["cache_read"]) / 1e6


def _sumar_uso(corrida: Corrida, r) -> None:
    u = r.usage
    corrida.input_tokens += u.input_tokens or 0
    corrida.output_tokens += u.output_tokens or 0
    corrida.cache_write += getattr(u, "cache_creation_input_tokens", 0) or 0
    corrida.cache_read += getattr(u, "cache_read_input_tokens", 0) or 0


def _final(corrida: Corrida, r) -> None:
    texto = next((b.text for b in r.content if b.type == "text"), "")
    datos = json.loads(texto)  # structured outputs: el texto es el JSON del esquema
    corrida.respuesta, corrida.citas = datos["respuesta"], datos["citas"]


def responder(cliente, pregunta: str, condicion: str, caso: str = "") -> Corrida:
    """Una pregunta en una condición. Loop manual de herramientas para chile-law; una sola llamada para solo."""
    corrida, inicio = Corrida(caso, condicion), time.perf_counter()
    mensajes: list[dict] = [{"role": "user", "content": pregunta}]
    herramientas = HERRAMIENTAS if condicion == "chile-law" else []
    try:
        for _ in range(MAX_PASOS):
            r = cliente.beta.messages.create(
                model=MODELO, max_tokens=16000, system=SISTEMA[condicion], messages=mensajes,
                thinking={"type": "adaptive"}, output_config={"effort": EFFORT, "format": FORMATO},
                cache_control={"type": "ephemeral"}, betas=[FALLBACK_BETA], fallbacks="default",
                **({"tools": herramientas} if herramientas else {}))
            _sumar_uso(corrida, r)
            if r.stop_reason == "refusal":
                raise RuntimeError("el modelo rechazó la pregunta")
            if r.stop_reason == "max_tokens":
                raise RuntimeError("se alcanzó max_tokens")
            usos = [b for b in r.content if b.type == "tool_use"]
            if r.stop_reason != "tool_use" or not usos:
                _final(corrida, r)
                break
            mensajes.append({"role": "assistant", "content": r.content})  # completo: thinking intacto
            resultados = []
            for uso in usos:
                corrida.herramientas.append(uso.name)
                funcion = _FUNCIONES.get(uso.name)
                try:
                    salida = funcion(**dict(uso.input or {})) if funcion else {"error": f"herramienta desconocida {uso.name}"}
                    texto, error = json.dumps(salida, ensure_ascii=False)[:MAX_RESULTADO], isinstance(salida, dict) and "error" in salida
                except (TypeError, ValueError) as exc:
                    texto, error = f"Argumentos inválidos: {exc}", True
                resultados.append({"type": "tool_result", "tool_use_id": uso.id, "content": texto, "is_error": bool(error)})
            mensajes.append({"role": "user", "content": resultados})  # todos los resultados en un solo mensaje
        else:
            raise RuntimeError(f"sin respuesta final en {MAX_PASOS} pasos")
    except Exception as exc:  # noqa: BLE001  (una pregunta que falla no detiene la evaluación)
        corrida.error = f"{type(exc).__name__}: {exc}"
    corrida.segundos = round(time.perf_counter() - inicio, 1)
    return corrida


# ---------- medición (sin IA) ----------

def clasificar_cita(cita: dict) -> dict:
    """verify_citation sobre la cita: ok | otro_articulo | inexistente | ley_desconocida | invalida."""
    r = verificacion.verificar(cita.get("ley", ""), cita.get("articulo", ""), cita.get("texto", ""))
    motivo = r.get("motivo", "")
    if r.get("ok"):
        estado = "ok"
    elif "No encontramos la norma" in motivo:
        estado = "ley_desconocida"
    elif motivo.startswith("el texto está en"):
        estado = "otro_articulo"
    elif "entre" in motivo and "palabras" in motivo:
        estado = "invalida"
    else:
        estado = "inexistente"
    return {**cita, "estado": estado, "motivo": motivo[:300], "articulo_real": r.get("article_found")}


def dato_clave(caso: dict, respuesta: str) -> bool | None:
    if not caso.get("debe_decir"):
        return None
    texto = respuesta.lower()
    bien = any(p.lower() in texto for p in caso["debe_decir"])
    mal = any(p.lower() in texto for p in caso.get("no_debe_decir", []))
    return bien and not mal


def resumir(corridas: list[dict], condicion: str) -> dict:
    cs = [c for c in corridas if c["condicion"] == condicion]
    citas = [x for c in cs for x in c["citas_revisadas"]]
    n = len(citas) or 1
    por = {e: sum(x["estado"] == e for x in citas) for e in ("ok", "otro_articulo", "inexistente", "ley_desconocida", "invalida")}
    claves = [c["dato_clave"] for c in cs if c["dato_clave"] is not None]
    return {
        "condicion": condicion, "preguntas": len(cs), "errores": sum(bool(c["error"]) for c in cs),
        "citas": len(citas), "citas_por_respuesta": round(len(citas) / (len(cs) or 1), 1),
        "pct_verificadas": round(100 * por["ok"] / n, 1),
        "pct_no_estan_en_la_ley": round(100 * (por["inexistente"] + por["ley_desconocida"]) / n, 1),
        "pct_articulo_equivocado": round(100 * por["otro_articulo"] / n, 1),
        "detalle": por,
        "preguntas_con_alguna_cita_falsa": sum(any(x["estado"] != "ok" for x in c["citas_revisadas"]) for c in cs),
        "dato_clave_correcto": f"{sum(claves)}/{len(claves)}" if claves else "—",
        "costo_usd": round(sum(c["costo_usd"] for c in cs), 2),
        "segundos_promedio": round(sum(c["segundos"] for c in cs) / (len(cs) or 1), 1),
    }


def informe(resumenes: list[dict], corridas: list[dict], fecha: str, casos: str = "urbanos") -> str:
    solo = next((r for r in resumenes if r["condicion"] == "solo"), None)
    con = next((r for r in resumenes if r["condicion"] == "chile-law"), None)
    filas = [("Citas entregadas", "citas"), ("Citas por respuesta", "citas_por_respuesta"),
             ("% citas literales en el artículo oficial", "pct_verificadas"),
             ("% citas que no están en la ley", "pct_no_estan_en_la_ley"),
             ("% citas en otro artículo", "pct_articulo_equivocado"),
             ("Preguntas con al menos una cita falsa", "preguntas_con_alguna_cita_falsa"),
             ("Dato clave correcto (ej. 42 horas hoy)", "dato_clave_correcto"),
             ("Costo total (USD)", "costo_usd"), ("Segundos por respuesta", "segundos_promedio"),
             ("Preguntas con error", "errores")]
    lineas = [f"# Evaluación: citas legales de Claude solo vs. Claude + chile-law\n",
              f"Corrida del {fecha} · {solo['preguntas'] if solo else con['preguntas']} preguntas {casos} "
              f"([tests/casos_{casos}.json](../tests/casos_{casos}.json)) · modelo `{MODELO}`, effort `{EFFORT}` · "
              "script [scripts/evaluar_citas.py](../scripts/evaluar_citas.py).\n",
              "Cada cita se verificó con `verify_citation` (determinista, contra el texto oficial): sin juez de IA.\n"]
    if solo and con:
        lineas.append(f"**Para el pitch:** Claude solo entregó **{solo['pct_no_estan_en_la_ley'] + solo['pct_articulo_equivocado']:.0f}%** "
                      f"de citas que no están literales en el artículo que dice; con chile-law, **"
                      f"{con['pct_no_estan_en_la_ley'] + con['pct_articulo_equivocado']:.0f}%**. "
                      f"Dato clave correcto: {solo['dato_clave_correcto']} solo vs. {con['dato_clave_correcto']} con chile-law.\n")
    lineas += ["| | Claude solo | Claude + chile-law |", "|---|---|---|"]
    lineas += [f"| {etiqueta} | {solo.get(k, '—') if solo else '—'} | {con.get(k, '—') if con else '—'} |" for etiqueta, k in filas]
    lineas += ["", "## Ejemplos de citas que no pasaron (Claude solo)", ""]
    malas = [(c["caso"], x) for c in corridas if c["condicion"] == "solo" for x in c["citas_revisadas"] if x["estado"] != "ok"][:8]
    lineas += [f"- **{caso}** · {x['ley']}, {x['articulo']}: «{x['texto'][:160]}» → {x['estado']}" for caso, x in malas] or ["- (ninguna)"]
    lineas += ["", "Detalle completo: [docs/evaluacion/resultados.json](evaluacion/resultados.json)."]
    return "\n".join(lineas) + "\n"


def evaluar(cliente, casos: list[dict], condiciones=("solo", "chile-law")) -> dict:
    corridas = []
    for caso in casos:
        for condicion in condiciones:
            c = responder(cliente, caso["pregunta"], condicion, caso["id"])
            d = {**asdict(c), "costo_usd": round(c.costo_usd, 4),
                 "citas_revisadas": [clasificar_cita(x) for x in c.citas], "dato_clave": dato_clave(caso, c.respuesta)}
            corridas.append(d)
            print(f"  {caso['id']:<28} {condicion:<10} citas={len(c.citas):<2} "
                  f"ok={sum(x['estado'] == 'ok' for x in d['citas_revisadas']):<2} clave={d['dato_clave']} "
                  f"${d['costo_usd']:.3f} {c.segundos}s {('ERROR ' + c.error) if c.error else ''}")
    return {"corridas": corridas, "resumen": [resumir(corridas, k) for k in condiciones]}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--si", action="store_true", help="correr de verdad (gasta tokens de Claude y créditos de Croma)")
    p.add_argument("--n", type=int, default=0, help="solo las primeras N preguntas")
    p.add_argument("--casos", choices=sorted(CASOS), default="urbanos",
                   help="set de preguntas: urbanos (track Sociedad, Ciudades y Territorio) o laborales")
    args = p.parse_args()
    casos = json.loads(CASOS[args.casos].read_text(encoding="utf-8"))["casos"]
    casos = casos[: args.n] if args.n else casos
    print(f"{len(casos)} preguntas × 2 condiciones con {MODELO} (effort {EFFORT}). Estimado: USD "
          f"{0.02 * len(casos):.1f}–{0.06 * len(casos):.1f} (solo) + {0.25 * len(casos):.1f}–{0.6 * len(casos):.1f} (chile-law), "
          "más algunos créditos de Croma para verificar citas de leyes que no estén en caché.")
    if not args.si:
        print("No se corrió nada. Agrega --si para correrla.")
        return 0
    cliente = agente._cliente()
    resultado = evaluar(cliente, casos)
    fecha = time.strftime("%Y-%m-%d %H:%M")
    SALIDA_JSON.parent.mkdir(parents=True, exist_ok=True)
    SALIDA_JSON.write_text(json.dumps({"fecha": fecha, "modelo": MODELO, "effort": EFFORT, "casos": args.casos, **resultado},
                                      ensure_ascii=False, indent=1), encoding="utf-8")
    SALIDA_MD.write_text(informe(resultado["resumen"], resultado["corridas"], fecha, args.casos), encoding="utf-8")
    print("\n" + json.dumps(resultado["resumen"], ensure_ascii=False, indent=1))
    print(f"\nEscrito {SALIDA_MD} y {SALIDA_JSON}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
