"""El agente de normativa como servidor MCP local: otros agentes (Claude Desktop, Claude Code, el de otro equipo) lo usan
como herramienta. Es el lado "agent-ready" del proyecto.

    python -m hif.servidor_mcp        # stdio

En Claude Desktop o Claude Code (`claude mcp add`):
    {"command": "python", "args": ["-m", "hif.servidor_mcp"], "cwd": "<ruta a HackInfraFuturo>"}

Herramientas:
- consultar_normativa: pregunta en lenguaje natural -> respuesta con citas verificadas por código (usa Claude).
- verificar_cita: comprueba sin IA si un texto está literal en un artículo de una ley chilena. Determinista.
- buscar_norma: busca normas chilenas en Ley Chile (Croma).
- investigar_caso: el flujo del #9 (contexto, investigación y entrega) para una situación contada en palabras.
- seguir_investigacion: una pregunta más sobre una investigación guardada en la bóveda.

La bóveda donde quedan las investigaciones tiene su propio servidor (solo lectura): python -m hif.servidor_boveda
"""

from __future__ import annotations

from typing import Any, Literal

from mcp.server.fastmcp import FastMCP

from hif import agente, mcp
from hif.flujo import ErrorFlujo, Flujo
from hif.fuentes import Registro
from hif.verify import verificar_cita as _verificar

servidor = FastMCP(
    "normativa-chile",
    instructions=("Normativa chilena con citas verificadas. Usa verificar_cita para comprobar una cita que ya tienes "
                  "(no gasta IA); consultar_normativa para preguntas abiertas (más lenta, usa Claude)."),
)
MAX_LECTURAS = 10  # verificar_cita lee la norma completa: hasta 10 llamadas a Croma de 200 partes


@servidor.tool()
def consultar_normativa(pregunta: str, modo: Literal["busqueda", "comparacion", "voz"] = "busqueda") -> dict[str, Any]:
    """Responde una pregunta sobre normativa chilena (u otros países, en modo comparacion) en lenguaje claro.

    Cada cita del resultado fue verificada con código contra el texto oficial; las que no calzaron vienen en
    `descartadas`. Incluye fuentes leídas, advertencias (derogaciones, límites) y el costo de la consulta en USD.
    """
    try:
        r = agente.consultar(pregunta, modos=(modo,))
    except agente.ErrorAgente as exc:
        return {"error": str(exc)}
    d = r.a_dict()
    d.pop("pasos")
    return d


@servidor.tool()
def verificar_cita(norm_id: str, articulo: str, texto_citado: str) -> dict[str, Any]:
    """Comprueba, sin IA, si `texto_citado` aparece literal (tolerando tildes, mayúsculas y espacios) en `articulo` de
    la norma chilena `norm_id` vigente. `norm_id` acepta '276363' o 'Ley 20285'. Úsala antes de mostrar una cita legal.
    """
    registro = Registro()
    herramientas = agente.Herramientas(registro)
    desde = 0
    for _ in range(MAX_LECTURAS):
        texto = herramientas.leer_norma(norm_id, desde)
        if not registro.fuentes:
            return {"ok": False, "motivo": texto}
        marca = "llama leer_norma con desde="
        if marca not in texto:
            break
        desde = int(texto.rsplit(marca, 1)[1].split(".")[0])
    fuente = next(iter(registro.fuentes.values()))
    r = _verificar({"fuente_id": fuente.fuente_id, "articulo": articulo, "texto_citado": texto_citado}, registro)
    return {"ok": r.ok, "motivo": r.motivo, "articulo_real": r.articulo_real, "advertencias": r.advertencias,
            "norma": fuente.titulo, "url": fuente.url, "vigente_desde": fuente.vigencia}


@servidor.tool()
def buscar_norma(consulta: str = "", numero: str = "", tipo: str = "") -> str:
    """Busca leyes, códigos, DFL, DL y decretos chilenos en Ley Chile. Devuelve norm_id, nombre, título y si está derogada."""
    return agente.Herramientas(Registro()).buscar_norma(consulta, numero, tipo)


@servidor.tool()
def investigar_caso(relato: str, respuestas: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Investiga la situación de una persona que involucra leyes, derechos, trámites u organismos públicos (Chile por
    defecto). Si el relato es vago devuelve estado "faltan_datos" con `preguntas`: hazlas a la persona y vuelve a llamar
    con `respuestas` = [{"ronda": 1, "pregunta": "...", "respuesta": "..."}]. Cuando el caso está claro, busca en fuentes
    públicas (Firecrawl y Croma por MCP), archiva solo citas literales verificadas en la bóveda y devuelve estado
    "investigado" con respuesta_corta, puntos y proximos_pasos (cada uno con los hallazgos que lo respaldan), fuentes,
    preguntas_abiertas, advertencias y el id de la investigación. Tarda de uno a tres minutos y usa Claude.
    """
    try:
        r = Flujo().ejecutar(relato, respuestas or [])
    except ErrorFlujo as exc:
        return {"estado": "error", "error": str(exc)}
    return r.a_dict()


@servidor.tool()
def seguir_investigacion(investigacion: str, pregunta: str) -> dict[str, Any]:
    """Agrega una pregunta a una investigación guardada (su id, ej. 'inv-20261205-7f3a9c') y la sigue investigando
    con los hallazgos que ya tenía. Devuelve lo mismo que investigar_caso."""
    try:
        return Flujo().investigar(investigacion=investigacion, nueva_pregunta=pregunta).a_dict()
    except ErrorFlujo as exc:
        return {"estado": "error", "error": str(exc)}


if __name__ == "__main__":
    servidor.run()
