"""El agente investigador: un modelo que elige herramientas, sigue pistas y responde solo lo que pasa el verificador.

`investigar` (hif/zona/investigar.py) es un flujo fijo: siempre los mismos pasos, bueno y rápido para una pregunta.
Esto es lo otro: un **encargo** («¿qué viene a Mejillones y qué historial tienen sus titulares?») que el modelo
resuelve decidiendo qué leer. Encuentra un proyecto ▸ mira su fiscalización ▸ busca el expediente guardado ▸ lee el
artículo de la ley ▸ responde.

    from hif.zona import agente
    r = agente.investigar("¿Qué proyectos están en calificación y qué historial tienen?", "Mejillones")
    r["respuesta"], r["hallazgos"], r["costo_usd"]

Tres piezas, ninguna de un framework:

- **Herramientas**: las del servidor MCP (hif/servidor_mcp.py), las mismas que usa un agente de afuera, con sus
  esquemas, su presupuesto diario y sus reglas de privacidad. `PERMITIDAS` dice cuáles.
- **Topes**: `max_pasos` turnos para leer y `max_usd` de gasto. Al llegar a un tope el agente deja de leer y responde
  con lo que tiene.
- **Verificador** (hif/zona/verificador.py), obligatorio: la única forma de responder es la herramienta `responder`,
  y cada hallazgo se revisa con código contra lo leído (cifras, citas, enlaces, certeza). Lo que no pasa vuelve al
  modelo una vez para que lo corrija; si vuelve a fallar, se elimina y la respuesta lo dice.

El modelo lo pone hif/zona/cerebros.py: Claude si hay credenciales; si no, Cerebras, Mistral u otro servicio
compatible.
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Callable
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

from hif.http import ServiceError
from hif.zona import cerebros, verificador
from hif.zona.verificador import CERTEZAS, Lecturas

log = logging.getLogger("hif.zona.agente")

PROMPT = Path(__file__).resolve().parents[2] / "prompts" / "zona" / "agente.md"
# Las herramientas del MCP que usa el agente. Fuera quedan las que son otro agente o gastan otro modelo
# (investigar_zona, ask_chile_law, interpretar_cuadra), las de un punto exacto del mapa y verify_citation (verificar
# es trabajo de este módulo, no del modelo).
PERMITIDAS = ("comuna", "consultar", "proyecto", "comparar_con", "fiscalizacion", "afectacion", "reportes_vecinos",
              "buscar_paginas", "cambios_paginas", "leer_pagina", "chile_law_search", "chile_law_search_articles",
              "chile_law_read", "reclamar", "plan_de_accion", "inventario")
CERTEZA_FIJA = {"reportes_vecinos": "sin_confirmar", "afectacion": "aproximado"}
MAX_PASOS = 10
MAX_USD = 0.50
GRACIA = 2                 # turnos extra para responder y corregir, ya sin leer
MAX_RESULTADO = 14_000     # caracteres de un resultado que ve el modelo
MAX_ENCARGO = 2_000

RESPONDER = {
    "nombre": "responder",
    "descripcion": ("Entrega la respuesta final. Es la ÚNICA forma de responder. Un programa revisa cada hallazgo "
                    "contra las lecturas que cita (cifras, cita literal, enlaces): lo que no calce se devuelve para "
                    "corregir y, si vuelve a fallar, se elimina."),
    "estricto": True,
    "esquema": {"type": "object", "properties": {
        "resumen": {"type": "string", "description": "Dos a cuatro frases que contestan el encargo, en lenguaje "
                                                     "simple, solo con lo que dicen los hallazgos."},
        "hallazgos": {"type": "array", "items": {"type": "object", "properties": {
            "texto": {"type": "string", "description": "Una afirmación concreta, con sus cifras copiadas de la lectura."},
            "fuentes": {"type": "array", "items": {"type": "string"},
                        "description": "Ids de las lecturas en que se apoya: 'f1', 'f4'."},
            "cita": {"type": "string", "description": "Opcional: 3 a 40 palabras copiadas literal de la lectura. "
                                                      "Vacío si no hace falta."},
            "certeza": {"type": "string", "enum": list(CERTEZAS)},
        }, "required": ["texto", "fuentes", "cita", "certeza"], "additionalProperties": False}},
        "no_sabemos": {"type": "array", "items": {"type": "string"},
                       "description": "Lo que el encargo pedía y los datos no responden."},
        "acciones": {"type": "array", "items": {"type": "string"},
                     "description": "Qué puede hacer la persona ahora, ante quién y en qué plazo."},
    }, "required": ["resumen", "hallazgos", "no_sabemos", "acciones"], "additionalProperties": False},
}


@lru_cache(maxsize=1)
def instrucciones() -> str:
    return PROMPT.read_text(encoding="utf-8").strip()


@lru_cache(maxsize=1)
def herramientas() -> list[dict[str, Any]]:
    """Las herramientas que ve el modelo: las `PERMITIDAS` del servidor MCP, con su descripción y su esquema tal como
    los ve un cliente MCP, más `responder`. Siempre en el mismo orden (la caché de prompts depende de eso)."""
    from hif import servidor_mcp
    # FastMCP solo ofrece la lista por una corrutina; el gestor interno la da sin bucle de eventos, que aquí no hay
    # (o es el del propio servidor, cuando el agente corre como herramienta del MCP).
    registradas = {t.name: t for t in servidor_mcp.servidor._tool_manager.list_tools()}
    faltan = [n for n in PERMITIDAS if n not in registradas]
    if faltan:
        raise RuntimeError(f"El servidor MCP no tiene estas herramientas: {faltan}")
    return [{"nombre": n, "descripcion": registradas[n].description or "", "esquema": registradas[n].parameters}
            for n in PERMITIDAS] + [RESPONDER]


def _limpiar(texto: str) -> str:
    """Un dato no puede cerrar su etiqueta y hacerse pasar por instrucciones."""
    return re.sub(r"<\s*/?\s*(resultado|encargo)", lambda m: m.group(0).replace("<", "‹"), str(texto or ""), flags=re.I)


def _entero(nombre: str, defecto: int) -> int:
    try:
        return max(1, int(os.environ.get(nombre, defecto)))
    except ValueError:
        return defecto


def _decimal(nombre: str, defecto: float) -> float:
    try:
        return max(0.01, float(os.environ.get(nombre, defecto)))
    except ValueError:
        return defecto


def ejecutar(nombre: str, argumentos: dict[str, Any]) -> tuple[Any, bool]:
    """Corre una herramienta del MCP. Devuelve (resultado, es_error). Nunca lanza: un error es un dato para el modelo."""
    from hif import servidor_mcp
    esquema = next((h["esquema"] for h in herramientas() if h["nombre"] == nombre and nombre in PERMITIDAS), None)
    if esquema is None:
        return {"error": f"Herramienta desconocida: {nombre}. Usa una de: {', '.join(PERMITIDAS)}."}, True
    sobran = sorted(set(argumentos) - set(esquema.get("properties") or {}))
    faltan = sorted(set(esquema.get("required") or []) - set(argumentos))
    if sobran or faltan:
        return {"error": "Argumentos inválidos." + (f" Sobran: {', '.join(sobran)}." if sobran else "")
                         + (f" Faltan: {', '.join(faltan)}." if faltan else "")}, True
    try:
        resultado = getattr(servidor_mcp, nombre)(**argumentos)
    except (TypeError, ValueError) as exc:
        return {"error": f"Argumentos inválidos: {exc}"}, True
    except ServiceError as exc:
        return {"error": f"La fuente no respondió ({exc.service}). Prueba otra herramienta o dilo en no_sabemos."}, True
    except Exception:
        log.exception("la herramienta %s falló", nombre)
        return {"error": "La herramienta falló. Prueba otra o dilo en no_sabemos."}, True
    return resultado, isinstance(resultado, dict) and "error" in resultado


def _texto(resultado: Any) -> str:
    texto = _limpiar(json.dumps(resultado, ensure_ascii=False, default=str))
    if len(texto) > MAX_RESULTADO:
        texto = (texto[:MAX_RESULTADO] + f"\n…[cortado: el resultado tiene {len(texto):,} caracteres y ves los primeros "
                 f"{MAX_RESULTADO:,}. Pide menos con filtros, q, limite o desde.]".replace(",", "."))
    return texto


def _encargo(encargo: str, comuna: str, hoy: str) -> str:
    return f'<encargo comuna="{_limpiar(comuna)}" hoy="{hoy}">\n{_limpiar(encargo)}\n</encargo>'


def _fuentes(ids: list[Any], lecturas: Lecturas) -> list[dict[str, Any]]:
    return [{"id": lectura.id, "herramienta": lectura.herramienta, "argumentos": lectura.argumentos}
            for i in ids if (lectura := lecturas.get(str(i))) is not None]


def _armar(*, encargo: str, comuna: str, cerebro: cerebros.Cerebro, lecturas: Lecturas, cuenta: dict[str, Any],
           entrega: dict[str, Any] | None, revision: verificador.Revision | None, correcciones: int,
           avisos: list[str], permitido: str) -> dict[str, Any]:
    """La respuesta que sale: solo lo que pasó el verificador, con su apoyo, y lo que se eliminó a la vista."""
    hallazgos, descartados = [], []
    for j in (revision.juicios if revision else []):
        if j.ok:
            hallazgos.append({"texto": str(j.hallazgo.get("texto") or "").strip(), "certeza": j.certeza,
                              "cita": str(j.hallazgo.get("cita") or "").strip(),
                              "fuentes": _fuentes(j.hallazgo.get("fuentes") or [], lecturas)})
        else:
            descartados.append({"texto": str(j.hallazgo.get("texto") or "").strip(), "motivos": j.motivos})
    todas = [lectura for lectura in lecturas.todas.values() if not lectura.error]

    def sueltas(campo: str) -> list[str]:
        """Las frases de `no_sabemos` y `acciones` cuyas cifras están en algo leído; las otras se quitan."""
        buenas, quitadas = [], 0
        for frase in (entrega or {}).get(campo) or []:
            frase = str(frase).strip()
            if not frase:
                continue
            if verificador.fuera(frase, todas, permitido):
                quitadas += 1
            else:
                buenas.append(frase)
        if quitadas:
            avisos.append(f"Quité {quitadas} frase(s) de «{campo}» con cifras que no estaban en lo leído.")
        return buenas

    if entrega is None:
        estado = "sin_respuesta"
        respuesta = "No alcancé a terminar la investigación dentro del tope de pasos y de gasto."
        no_sabemos, acciones = [], []
    else:
        no_sabemos, acciones = sueltas("no_sabemos"), sueltas("acciones")
        respuesta = str(entrega.get("resumen") or "").strip()
        if descartados:
            avisos.append(f"Eliminé {len(descartados)} hallazgo(s) que no pude verificar contra lo leído.")
        if not (revision and revision.resumen_ok) or (descartados and not hallazgos):
            # El resumen traía algo que no está en lo leído, o se quedó sin ningún hallazgo que lo sostenga: se arma
            # con los hallazgos que sí pasaron.
            respuesta = " ".join(h["texto"] for h in hallazgos) or ("No encontré, en lo que leí, hallazgos que pueda "
                                                                    "sostener con datos.")
            avisos.append("El resumen del modelo no pasó la verificación: se muestra el de los hallazgos verificados.")
        estado = "verificado" if revision and revision.ok else "parcial"
    return {
        "estado": estado, "encargo": encargo, "comuna": comuna, "respuesta": respuesta, "hallazgos": hallazgos,
        "descartados": descartados, "no_sabemos": no_sabemos, "acciones": acciones, "avisos": avisos,
        "lecturas": [{"id": lectura.id, "herramienta": lectura.herramienta, "argumentos": lectura.argumentos,
                      "error": lectura.error, "caracteres": len(lectura.texto)} for lectura in lecturas.todas.values()],
        "verificacion": {"hallazgos": len(hallazgos) + len(descartados), "verificados": len(hallazgos),
                         "descartados": len(descartados), "cifras": revision.cifras if revision else 0,
                         "correcciones": correcciones},
        "modelo": {"proveedor": cerebro.proveedor, "modelo": cerebro.modelo}, "pasos": cuenta["pasos"],
        "tokens": {"entrada": cuenta["entrada"], "salida": cuenta["salida"], "cache": cuenta["cache"]},
        "costo_usd": round(cuenta["usd"], 4),
    }


def investigar(encargo: str, comuna: str = "", *, max_pasos: int | None = None, max_usd: float | None = None,
               cerebro: cerebros.Cerebro | None = None,
               avisar: Callable[[dict[str, Any]], None] | None = None) -> dict[str, Any]:
    """Resuelve un encargo con el bucle de herramientas y entrega solo lo verificado.

    `max_pasos`: turnos del modelo para leer (AGENTE_MAX_PASOS, 10); después tiene dos más para responder y corregir.
    `max_usd`: gasto del modelo (AGENTE_MAX_USD, 0,50); al llegar al 75 % deja de leer y responde. `avisar` recibe
    cada paso mientras ocurre (`{"evento": "lectura" | "verificacion" | …}`), para mostrarlo en vivo.

    Lanza `cerebros.SinModelo` si no hay modelo y `cerebros.ModeloNoResponde` si el modelo rechaza o corta. Lo demás
    (una herramienta que falla, un tope alcanzado, una respuesta que no se pudo verificar) vuelve dentro del resultado:
    `estado` es `verificado`, `parcial` o `sin_respuesta`.
    """
    encargo = " ".join(str(encargo or "").split())[:MAX_ENCARGO]
    comuna = " ".join(str(comuna or "").split())[:80]
    max_pasos = max(1, min(max_pasos or _entero("AGENTE_MAX_PASOS", MAX_PASOS), 25))
    max_usd = max(0.01, min(max_usd or _decimal("AGENTE_MAX_USD", MAX_USD), 5.0))
    avisar = avisar or (lambda _evento: None)
    cerebro = cerebro or cerebros.elegir()
    hoy = date.today().isoformat()
    permitido = f"{encargo} {hoy}"
    lecturas = Lecturas()
    cuenta: dict[str, Any] = {"pasos": 0, "entrada": 0, "salida": 0, "cache": 0, "usd": 0.0}
    avisos: list[str] = []
    correcciones, recordado, cerrando = 0, False, False
    listo = {"encargo": encargo, "comuna": comuna, "cerebro": cerebro, "lecturas": lecturas, "cuenta": cuenta,
             "avisos": avisos, "permitido": permitido}

    cerebro.empezar(instrucciones(), herramientas(), _encargo(encargo, comuna, hoy))
    for paso in range(1, max_pasos + GRACIA + 1):
        if cuenta["usd"] >= max_usd * 1.25:  # tope duro: ni un turno más
            avisos.append(f"Se alcanzó el tope de gasto (US$ {max_usd:.2f}) antes de tener una respuesta.")
            break
        try:
            turno = cerebro.turno()
        except cerebros.ModeloNoResponde as exc:
            if paso == 1:
                raise  # no alcanzó a hacer nada: que lo sepa quien llama
            avisos.append(f"El modelo dejó de responder a mitad de la investigación: {exc}")
            break
        cuenta["pasos"] = paso
        for k in ("entrada", "salida", "cache", "usd"):
            cuenta[k] += getattr(turno, k)
        log.info("paso %s · %s · US$ %.4f", paso, [ll.nombre for ll in turno.llamadas] or "-", turno.usd)

        if not turno.llamadas:
            if recordado:
                avisos.append("El modelo no entregó la respuesta con la herramienta responder.")
                break
            recordado = True
            cerebro.decir("Entrega la respuesta final con la herramienta responder.")
            continue

        resultados: list[tuple[str, str, bool]] = []
        final: tuple[dict[str, Any], verificador.Revision] | None = None
        for llamada in turno.llamadas:
            if llamada.nombre == "responder":
                revision = verificador.revisar(llamada.argumentos, lecturas, permitido)
                avisar({"evento": "verificacion", "paso": paso, "ok": revision.ok,
                        "hallazgos": len(revision.juicios), "fallan": sum(1 for j in revision.juicios if not j.ok)})
                if not revision.ok and correcciones == 0:
                    correcciones = 1
                    resultados.append((llamada.id, "Esto no pasó la verificación:\n" + revision.detalle() + "\nCorrige "
                                       "solo eso (copia las cifras y la cita tal como están en la lectura, o quita lo "
                                       "que no puedas sostener) y vuelve a llamar responder.", True))
                    continue
                final = (llamada.argumentos, revision)
                resultados.append((llamada.id, "Recibido.", False))
            elif cerrando:
                resultados.append((llamada.id, "Ya no quedan pasos para leer: responde con `responder`.", True))
            else:
                resultado, error = ejecutar(llamada.nombre, llamada.argumentos)
                texto = _texto(resultado)
                certeza = CERTEZA_FIJA.get(llamada.nombre) or (
                    resultado.get("certeza") if isinstance(resultado, dict) and resultado.get("certeza") in CERTEZAS
                    else "")
                lectura = lecturas.agregar(llamada.nombre, llamada.argumentos, texto, certeza=certeza, error=error)
                avisar({"evento": "lectura", "paso": paso, "id": lectura.id, "herramienta": llamada.nombre,
                        "argumentos": llamada.argumentos, "error": error})
                resultados.append((llamada.id, f'<resultado fuente="{lectura.id}" herramienta="{llamada.nombre}">\n'
                                               f"{texto}\n</resultado>", error))
        if final:
            return _armar(entrega=final[0], revision=final[1], correcciones=correcciones, **listo)

        aviso = ""
        # Un modelo de contexto chico (65 mil tokens en la prueba de Cerebras) deja de leer antes de llenarlo.
        lleno = bool(getattr(cerebro, "contexto", 0)) and turno.entrada >= 0.6 * cerebro.contexto
        if not cerrando and (paso >= max_pasos or cuenta["usd"] >= max_usd * 0.75 or lleno):
            cerrando = True
            aviso = ("Se acabó el presupuesto de pasos y de gasto de esta investigación. No pidas más lecturas: "
                     "responde ahora con `responder`, con lo que ya leíste, y deja en no_sabemos lo que faltó.")
            avisar({"evento": "tope", "paso": paso, "usd": round(cuenta["usd"], 4)})
        cerebro.resultados(resultados, aviso)
    return _armar(entrega=None, revision=None, correcciones=correcciones, **listo)


def encargar(encargo: str, comuna: str = "", **opciones: Any) -> dict[str, Any]:
    """`investigar` dentro del presupuesto diario del servidor (hif/normativa/presupuesto.py, MCP_TOPE_USD): si hoy ya
    se gastó el tope, devuelve el error `budget_exceeded` sin llamar al modelo. Es lo que usan la API y el MCP."""
    from hif.normativa import presupuesto
    if tope := presupuesto.excedido(necesita_ia=True):
        return tope
    resultado = investigar(encargo, comuna, **opciones)
    with presupuesto.Gasto() as gasto:  # las herramientas ya anotaron sus créditos; aquí va el gasto del modelo
        gasto.usd += resultado["costo_usd"]
    return resultado
