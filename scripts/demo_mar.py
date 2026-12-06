"""Precalcula las 3 preguntas de la demo de la lente «Mar» (issue #36) y las guarda en data/lentes/<slug>/demo_mar.json.

    python scripts/demo_mar.py calbuco

Mismo formato que demo.json del ETL común (lista de {pregunta, texto, ..., fuentes}), pero en un archivo propio para
no pisarlo. Lee lo que dejaron scripts/precargar_acuicultura.py, precargar_areas_protegidas.py y
redactar_solicitud_sernapesca.py: ningún número está escrito a mano.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from redactar_solicitud_sernapesca import ID_ACCION, PERSONA, POR_QUE, _titulo, titular  # mismo directorio scripts/

RAIZ = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")


def _leer(carpeta: Path, nombre: str):
    ruta = carpeta / nombre
    if not ruta.exists():
        return None
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return datos["features"] if isinstance(datos, dict) and "features" in datos else datos


ESTADOS = {
    "Terminado - Sanción": "terminado con sanción",
    "Terminado - Absolución": "terminado con absolución",
    "Terminado - PDC Satisfactorio": "terminado: la empresa cumplió un programa de cumplimiento, sin multa",
    "Programa de Cumplimiento en ejecución": "con un programa de cumplimiento en ejecución",
    "En curso": "en curso",
    "Suspendido": "suspendido",
}


def estado(texto: str) -> str:
    return ESTADOS.get(texto, texto.lower())


def _miles(n: float) -> str:
    return f"{n:,.0f}".replace(",", ".")


def pregunta_cuantas(comuna: str, conc: list, sol: list) -> dict:
    salmon = [f["properties"] for f in conc if f["properties"]["salmonidos"]]
    sol_salmon = [f["properties"] for f in sol if f["properties"]["salmonidos"]]
    empresas = Counter(titular(p.get("TITULAR")) for p in salmon)
    top = [f"{n} ({c})" for n, c in empresas.most_common(4) if n != PERSONA]
    nuevas = "; ".join(f"{titular(p.get('TITULAR'))} en {_titulo(p.get('TOPONIMIO') or 'sin ubicación')}"
                       for p in sol_salmon)
    texto = (f"En {comuna} hay {len(conc)} concesiones de acuicultura otorgadas; {len(salmon)} son de salmónidos "
             f"(el resto, sobre todo choritos y algas). Las empresas con más concesiones de salmón: {', '.join(top)}. "
             f"Hay {len(sol)} solicitudes de concesión en trámite")
    texto += (f", {len(sol_salmon)} de salmónidos: {nuevas}." if sol_salmon else ", ninguna de salmónidos.")
    pide = Counter(titular(p.get("TITULAR")) for p in sol_salmon).most_common(1)
    if pide and pide[0][1] > 1 and pide[0][0] != PERSONA:
        texto += f" {pide[0][0]} pide {pide[0][1]} concesiones nuevas de salmón."
    texto += " Fuente: SUBPESCA, geoportal IDE."
    return {"pregunta": f"Vivo en {comuna}. ¿Cuántas salmoneras hay cerca y cuáles quieren crecer?", "texto": texto,
            "concesiones": len(conc), "salmonidos": len(salmon), "solicitudes": len(sol),
            "solicitudes_salmonidos": len(sol_salmon),
            "mapa": "concesiones_acuicultura.geojson + solicitudes_acuicultura.geojson (filtrar salmonidos)",
            "fuentes": ["subpesca"]}


def pregunta_fondo(areas: list, acciones: list) -> dict:
    clave = "salmonidos_a_menos_de_2km"
    cerca = sorted((f["properties"] for f in areas if f["properties"].get(clave)), key=lambda p: -p[clave])
    accion = next((a for a in acciones if a.get("id") == ID_ACCION), None)
    texto = ("No hay dato público por centro: Sernapesca publica los resultados de los informes ambientales (INFA) "
             "solo como boletines con porcentajes por región. ")
    if cerca:
        p = cerca[0]
        tipo = "humedal urbano" if p["tipo"].startswith("Humedal urbano") else p["tipo"].split(" (")[0].lower()
        texto += (f"Lo que sí sabemos: el {tipo} {p['nombre']} tiene {p[clave]} "
                  f"concesiones de salmón a menos de 2 km (Ministerio del Medio Ambiente y SUBPESCA; distancia "
                  f"aproximada). ")
    if accion:
        texto += f"Siguiente paso: {accion['titulo'][0].lower()}{accion['titulo'][1:]}, con el borrador listo."
    return {"pregunta": "¿Cómo está el fondo marino donde están?", "texto": texto, "certeza": "?",
            "por_que": POR_QUE, "areas_cercanas": [{"nombre": p["nombre"], "tipo": p["tipo"], clave: p[clave],
                                                     "url": p.get("url")} for p in cerca[:3]],
            "accion": ID_ACCION if accion else None,
            "mapa": "areas_protegidas.geojson + concesiones_acuicultura.geojson",
            "fuentes": ["sernapesca", "mma_ide", "subpesca"]}


def pregunta_sanciones(conc: list) -> dict:
    casos = []
    for f in conc:
        p = f["properties"]
        for s in p.get("sma_sancionatorios", []):
            casos.append({"codigo": p.get("N_CODIGOCENTRO"), "titular": titular(p.get("TITULAR")),
                          "ubicacion": _titulo(p.get("TOPONIMIO") or ""), "expediente": s["expediente"],
                          "estado": s["estado"], "multa_uta": s["multa_uta"], "url": s["url"]})
    casos.sort(key=lambda c: -(c["multa_uta"] or 0))
    if not casos:
        texto = "La SMA no registra procedimientos sancionatorios contra los centros de acuicultura de esta lente."
    else:
        mayor = casos[0]
        texto = (f"Sí. La SMA tiene {len(casos)} procedimientos sancionatorios contra centros de acuicultura de la "
                 f"comuna, identificados por su código de centro. ")
        if mayor["multa_uta"]:
            texto += (f"El mayor: {mayor['titular']}, centro {mayor['codigo']} ({mayor['ubicacion']}), expediente "
                      f"{mayor['expediente']}, {estado(mayor['estado'])}, con una multa de {_miles(mayor['multa_uta'])} "
                      f"UTA (unidades tributarias anuales). ")
        otros = "; ".join(f"{c['titular']} ({c['expediente']}, {estado(c['estado'])})" for c in casos[1:4])
        if otros:
            texto += f"Otros: {otros}. "
        texto += "Fuente: SMA, SNIFA datos abiertos."
    return {"pregunta": "¿Alguna ha sido sancionada?", "texto": texto.strip(), "casos": casos,
            "mapa": "concesiones_acuicultura.geojson (las que tienen sma_sancionatorios)", "fuentes": ["sma", "subpesca"]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    args = ap.parse_args()
    carpeta = RAIZ / "data" / "lentes" / args.slug
    conc = _leer(carpeta, "concesiones_acuicultura.geojson")
    if not conc:
        sys.exit("Falta concesiones_acuicultura.geojson: corre antes scripts/precargar_acuicultura.py")
    sol = _leer(carpeta, "solicitudes_acuicultura.geojson") or []
    areas = _leer(carpeta, "areas_protegidas.geojson") or []
    acciones = _leer(carpeta, "acciones.json") or []
    comuna = _titulo(conc[0]["properties"].get("COMUNA") or args.slug)

    demo = [pregunta_cuantas(comuna, conc, sol), pregunta_fondo(areas, acciones), pregunta_sanciones(conc)]
    (carpeta / "demo_mar.json").write_text(json.dumps(demo, ensure_ascii=False, indent=1), encoding="utf-8")
    for q in demo:
        print(f"  {q['pregunta']}\n    {q['texto']}\n")
    print(f"→ {(carpeta / 'demo_mar.json').relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
