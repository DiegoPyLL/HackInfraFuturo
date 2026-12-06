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

from hif.lentes import snifa
from hif.lentes.demo import ADJETIVO, _corto, _lista  # mismos textos que «¿cumplen lo que prometieron?» de demo.json
from hif.lentes.sma import estado_llano as estado  # estados de la SMA en castellano llano, compartidos con demo.json
from redactar_solicitud_sernapesca import ID_ACCION, PERSONA, POR_QUE, _titulo, titular  # mismo directorio scripts/

RAIZ = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")


def _leer(carpeta: Path, nombre: str):
    ruta = carpeta / nombre
    if not ruta.exists():
        return None
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return datos["features"] if isinstance(datos, dict) and "features" in datos else datos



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


def _detalle_snifa(url: str, fichas: dict) -> dict:
    """Hechos de la ficha SNIFA del procedimiento (sancionatorios_snifa.json, scripts/precargar_snifa.py), si está."""
    f = fichas.get(snifa.id_ficha(url or "") or "")
    if not f:
        return {}
    return {"hechos": f["hechos"], "gravedad_max": snifa.gravedad_max(f["hechos"]), "titular_sma": f["titular"],
            "estado_pago": f["estado_pago"], "snifa_leido": f["leido"]}


def _principal(hechos: list[dict]) -> dict:
    """El hecho más grave y, a igual gravedad, el que incumple una RCA."""
    return max(hechos, key=lambda h: (snifa.GRAVEDAD.get(h["clasificacion"], 0), bool(snifa.infringe_rca(h))))


def _gravedad_y_rca(h: dict) -> str:
    rcas = snifa.infringe_rca(h)
    numeros = [r.removeprefix("RCA ") for r in rcas]
    partes = [ADJETIVO[h["clasificacion"]][0]] if h["clasificacion"] in ADJETIVO else []
    if rcas:
        partes.append(f"incumple la {rcas[0]}" if len(rcas) == 1 else f"incumple las RCA {_lista(numeros)}")
    return ", ".join(partes)


def pregunta_sanciones(conc: list, fichas: dict | None = None) -> dict:
    fichas = fichas or {}
    casos = []
    for f in conc:
        p = f["properties"]
        for s in p.get("sma_sancionatorios", []):
            casos.append({"codigo": p.get("N_CODIGOCENTRO"), "titular": titular(p.get("TITULAR")),
                          "ubicacion": _titulo(p.get("TOPONIMIO") or ""), "expediente": s["expediente"],
                          "estado": s["estado"], "multa_uta": s["multa_uta"], "url": s["url"],
                          **_detalle_snifa(s["url"], fichas)})
    # a igual multa (casi siempre ninguna), primero el más grave según la ficha SNIFA
    casos.sort(key=lambda c: (-(c["multa_uta"] or 0), -snifa.GRAVEDAD.get(c.get("gravedad_max", ""), 0)))
    con_hechos = [c for c in casos if c.get("hechos")]
    if not casos:
        texto = "La SMA no registra procedimientos sancionatorios contra los centros de acuicultura de esta lente."
    else:
        # Párrafos, **negrita** y una línea por caso: el markdown mínimo que dibujaba el chat «Lo que viene» (ya quitado)
        mayor, parrafos = casos[0], []
        p = (f"Sí. La SMA tiene {len(casos)} procedimientos sancionatorios contra centros de acuicultura de la comuna, "
             f"identificados por su código de centro.")
        if mayor["multa_uta"]:
            pagada = ", ya pagada" if mayor.get("estado_pago") == "Pagada" else ""
            p += (f" El mayor: {mayor['titular']}, centro {mayor['codigo']} ({mayor['ubicacion']}), expediente "
                  f"{mayor['expediente']}, {estado(mayor['estado'])}, con una multa de {_miles(mayor['multa_uta'])} "
                  f"UTA (unidades tributarias anuales){pagada}.")
        parrafos.append(p)
        if mayor["multa_uta"] and mayor.get("hechos"):
            h = _principal(mayor["hechos"])
            p = f"**Qué incumplió, según la ficha de SNIFA:** «{_corto(h['hecho'])}» ({_gravedad_y_rca(h)})."
            sma_ = mayor.get("titular_sma")
            if sma_ and sma_ != snifa.PERSONA and mayor["titular"] != PERSONA and sma_ != mayor["titular"]:
                p += f" La SMA lo sancionó a nombre de {sma_}; la concesión figura a nombre de {mayor['titular']}."
            parrafos.append(p)

        def _otro(c: dict) -> str:
            extra = _gravedad_y_rca(_principal(c["hechos"])) if c.get("hechos") else ""
            # la gravedad antes del estado, que en castellano llano ya trae comas («terminado: …, sin multa»)
            return f"{c['titular']} ({c['expediente']}{', ' + extra if extra else ''} · {estado(c['estado'])})"

        if casos[1:4]:
            parrafos.append("Otros:" + "".join(f"\n• {_otro(c)}" for c in casos[1:4]))
        p = ""
        if con_hechos:
            hechos = [h for c in con_hechos for h in c["hechos"]]
            n = Counter(h["clasificacion"] for h in hechos)
            partes = [f"{n[g]} {ADJETIVO[g][n[g] != 1]}" for g in ("gravísima", "grave", "leve") if n[g]]
            rca = sum(1 for h in hechos if snifa.infringe_rca(h))
            p = (f"En esos procedimientos, la SMA consideró {len(hechos)} hechos ({_lista(partes)})"
                 + (f"; {rca} incumplen una RCA, es decir, lo que el centro se comprometió a hacer cuando se aprobó. "
                    if rca else ". "))
        parrafos.append(p + "Fuente: SMA, SNIFA datos abiertos"
                        + (" y fichas de cada procedimiento." if con_hechos else "."))
        texto = "\n\n".join(parrafos)
    return {"pregunta": "¿Alguna ha sido sancionada?", "texto": texto.strip(), "casos": casos,
            "mapa": "concesiones_acuicultura.geojson (las que tienen sma_sancionatorios)",
            "fuentes": ["sma", "subpesca"] + (["snifa_fichas"] if con_hechos else [])}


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
    fichas = _leer(carpeta, snifa.ARCHIVO) or {}  # hechos de las fichas SNIFA (scripts/precargar_snifa.py), si están
    comuna = _titulo(conc[0]["properties"].get("COMUNA") or args.slug)

    demo = [pregunta_cuantas(comuna, conc, sol), pregunta_fondo(areas, acciones), pregunta_sanciones(conc, fichas)]
    (carpeta / "demo_mar.json").write_text(json.dumps(demo, ensure_ascii=False, indent=1), encoding="utf-8")
    for q in demo:
        print(f"  {q['pregunta']}\n    {q['texto']}\n")
    print(f"→ {(carpeta / 'demo_mar.json').relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
