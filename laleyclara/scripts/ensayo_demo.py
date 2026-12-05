"""Ensayo de la demo: corre todos los controles antes de cada mesa del jurado y deja en caché las respuestas de la demo.

    python scripts/ensayo_demo.py              # controles + calentar caché (si hay credenciales de IA)
    python scripts/ensayo_demo.py --sin-ia     # solo controles, no llama al modelo

Track «Sociedad, Ciudades y Territorio» (ver docs/DEMO.md):
1. El MCP público responde desde internet (conexión, 8 herramientas, verificación de citas).
2. La Ley Clara carga la Ley General de Urbanismo y Construcciones vía chile-law y el extracto de la pregunta estrella
   (aportes al espacio público) trae los arts. 175 y 179 y el transitorio de la Ley 20.958.
3. Caché tibia: las preguntas de la demo quedan guardadas por versión, así responden al instante en la mesa aunque el
   modelo o la red fallen. Se guardan con la misma clave que usa la app (módulo, documento, versión, perfil, pregunta).
4. Presupuesto del día del MCP público.

Sale con código 1 si un control obligatorio falla. Al final imprime qué falta.
"""
from __future__ import annotations

import argparse
import asyncio
import importlib.util
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from core import cache_respuestas, documento, filtro, votos  # noqa: E402
from core.llm import ErrorLLM  # noqa: E402

DOCUMENTO = "ley:13560"  # Ley General de Urbanismo y Construcciones
PREGUNTA_ESTRELLA = "¿Qué tiene que aportar al espacio público un proyecto inmobiliario?"
CLAVES_ESTRELLA = ("[Artículo 175]", "[Artículo 179]", "[Ley 20.958 · Artículo tercero transitorio]")
# (función, texto, perfil) — lo que se muestra en la mesa; las mismas claves que arma modulos/comun.ejecutar()
DEMO = [
    ("explicar", PREGUNTA_ESTRELLA, None),
    ("explicar", PREGUNTA_ESTRELLA, "Vecino/a"),
    ("explicar", "¿Necesito permiso de la municipalidad para construir o ampliar mi casa?", None),
    ("explicar", "¿Qué es un plan regulador comunal y quién lo aprueba?", None),
    ("explicar", "¿Qué pasa si construyo sin permiso?", None),
    ("comparar", "«Los edificios nuevos no pagan nada por el impacto que generan en el barrio»", None),
    ("preparar_solicitud", "¿Cuánto ha recaudado mi municipio por aportes al espacio público y en qué obras lo gastó?", None),
]


def _probar_mcp_publico() -> list[str]:
    spec = importlib.util.spec_from_file_location("probar_mcp_publico", RAIZ.parent / "scripts" / "probar_mcp_publico.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return asyncio.run(modulo.probar(modulo.url_por_defecto()))


def _funcion(nombre):
    if nombre == "explicar":
        from modulos.explicame import explicar
        return explicar
    if nombre == "comparar":
        from modulos.verifica import comparar
        return comparar
    from modulos.transparencia import preparar_solicitud
    return preparar_solicitud


def calentar(doc, sin_ia: bool) -> tuple[int, int, list[str]]:
    """(ya estaban, guardadas ahora, problemas). Llama al modelo solo para las que faltan."""
    from modulos.comun import vale_guardar
    ya, nuevas, problemas = 0, 0, []
    for nombre, texto, perfil in DEMO:
        extras = [perfil] if nombre == "explicar" else []
        args = (texto, perfil, doc) if nombre == "explicar" else (texto, doc)
        k = cache_respuestas.clave(nombre, texto, doc, extras)
        etiqueta = f"{nombre:<18} {texto[:60]}" + (f" ({perfil})" if perfil else "")
        if cache_respuestas.leer(k):
            ya += 1
            print(f"   ✓ en caché   {etiqueta}")
            continue
        if sin_ia:
            problemas.append(f"sin caché: {nombre} «{texto[:50]}»")
            print(f"   · falta      {etiqueta}")
            continue
        try:
            r = filtro.revisar_respuesta(_funcion(nombre)(*args))
        except ErrorLLM as e:
            problemas.append(f"el modelo no respondió ({e})")
            print(f"   ✗ sin IA     {nombre:<18} {e}")
            break  # sin credenciales no tiene sentido seguir
        if not vale_guardar(r):
            problemas.append(f"respuesta incompleta (sin citas comprobadas): {nombre} «{texto[:50]}»")
            print(f"   ✗ incompleta {etiqueta}")
            continue
        cache_respuestas.guardar(k, nombre, texto, doc, {"respuesta": dict(r), "traza": votos.traza()})
        nuevas += 1
        resumen = (r.get("respuesta") or r.get("organismo") or str(r.get("categoria")))[:90]
        print(f"   ✓ guardada   {nombre:<18} {texto[:45]} → {resumen}")
    return ya, nuevas, problemas


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--sin-ia", action="store_true", help="no llamar al modelo (solo controles)")
    args = p.parse_args()
    obligatorios, pendientes = [], []

    print("1. MCP público")
    try:
        fallas = _probar_mcp_publico()
    except Exception as exc:  # noqa: BLE001
        fallas = [f"{type(exc).__name__}: {exc}"]
        print(f"   ✗ {fallas[0]}")
    if fallas:
        obligatorios.append("el MCP público no pasó: levanta scripts/publicar_mcp.ps1 y revisa docs/PUBLICAR_MCP.md")

    print("\n2. La Ley Clara con la Ley General de Urbanismo y Construcciones")
    doc = documento.cargar(DOCUMENTO)
    prompt = documento.para_prompt(doc, PREGUNTA_ESTRELLA)
    bien = all(c in prompt for c in CLAVES_ESTRELLA)
    print(f"   {'✓' if bien else '✗'} {doc['titulo']} vía {doc['origen']} · {len(doc['fragmentos'])} fragmentos · "
          f"extracto de la pregunta estrella con arts. 175 y 179 y el transitorio de la Ley 20.958: {bien}")
    if not bien:
        obligatorios.append("el extracto de la pregunta estrella no trae los arts. 175/179 y el transitorio de la 20.958")
    if doc["origen"] != "chile-law (MCP)":
        pendientes.append("La Ley Clara está yendo directo, no por el MCP: levanta el servidor antes de la demo")

    print("\n3. Caché tibia de la demo")
    ya, nuevas, problemas = calentar(doc, args.sin_ia)
    print(f"   {ya} ya estaban · {nuevas} guardadas ahora · {len(DEMO) - ya - nuevas} faltan")
    pendientes += problemas

    print("\n4. Presupuesto del MCP público hoy")
    from hif.normativa import presupuesto
    e, t = presupuesto.estado(), presupuesto.topes()
    print(f"   {e['creditos']:.0f}/{t['creditos']:.0f} créditos · USD {e['usd']:.2f}/{t['usd']:.0f} · {e['llamadas']} llamadas")

    print()
    for x in obligatorios:
        print(f"✗ {x}")
    for x in pendientes:
        print(f"· pendiente: {x}")
    if not obligatorios and not pendientes:
        print("Todo listo para la mesa.")
    return 1 if obligatorios else 0


if __name__ == "__main__":
    sys.exit(main())
