"""Precarga los datos de una lente de «Lo que viene» (#42): proyectos SEIA + historial SMA de una comuna.

    uv run python scripts/precargar_lente.py mejillones --comuna Mejillones --seia-comuna 1158
    uv run python scripts/precargar_lente.py calbuco --comuna Calbuco --seia-comuna 1146
    uv run python scripts/precargar_lente.py estacion-central --comuna "Estación Central" --seia-comuna 1361

Baja los CSV de la SMA a data/cache/sma/ (una vez, ~38 MB; `--sma-dir` usa otros ya bajados) y consulta el
buscador del SEIA (`--seia-json` reutiliza un volcado). Escribe en data/lentes/<slug>/:
seia_proyectos.json, sma_unidades.json, proyectos.geojson (certeza ✔/≈), aire.json (SINCA), censo.json
(INE), relaves.json (SERNAGEOMIN), agua.json (DGA), data_centers.json (#79, si el SEIA registra data centers),
resumen.json, fuentes.json
y demo.json (las 3 preguntas de la demo, precalculadas).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

from hif.lentes import censo, conectividad, demo, dga, precarga, relaves, seia, sinca, sma, snifa  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("slug", help="carpeta de la lente, ej. mejillones")
    p.add_argument("--comuna", required=True, help="nombre de la comuna como en la SMA (tildes opcionales)")
    p.add_argument("--seia-comuna", type=int, help="id de comuna del buscador SEIA (Mejillones 1158, Calbuco 1146…)")
    p.add_argument("--seia-json", type=Path, help="volcado crudo del buscador SEIA (lista de registros)")
    p.add_argument("--sma-dir", type=Path, default=RAIZ / "data" / "cache" / "sma",
                   help="carpeta con UF_Instrumentos.csv, Sancionatorios.csv y Fiscalizaciones.csv")
    p.add_argument("--centro", help="lat,lon para los proyectos sin coordenadas (por defecto, mediana de la SMA)")
    p.add_argument("--destino", type=Path, help="por defecto data/lentes/<slug>/")
    p.add_argument("--max-km", type=float, default=precarga.MAX_KM_UNIDAD,
                   help="una unidad SMA más lejos que esto del centro no ubica al proyecto (60; en ciudad, ~10)")
    p.add_argument("--sinca-region", help="id de región en SINCA (II, X, M…; por defecto según la comuna)")
    p.add_argument("--radio-aire", type=float, default=25, help="km para sumar estaciones SINCA cercanas (25)")
    p.add_argument("--sin-aire", action="store_true", help="no consultar SINCA")
    p.add_argument("--sin-censo", action="store_true", help="no leer el Censo 2024")
    p.add_argument("--sin-relaves", action="store_true", help="no consultar el catastro de relaves")
    p.add_argument("--sin-agua", action="store_true", help="no leer los derechos de agua de la DGA")
    p.add_argument("--dga-region", help="región de la planilla DGA (II, X, XIII…; por defecto según la comuna)")
    p.add_argument("--dga-dir", type=Path, default=RAIZ / "data" / "cache" / "dga",
                   help="carpeta para las planillas de la DGA (se bajan una vez por región)")
    p.add_argument("--sin-data-centers", action="store_true", help="no buscar data centers ni decretos de escasez (#79)")
    p.add_argument("--censo-dir", type=Path, default=RAIZ / "data" / "cache" / "censo",
                   help="carpeta para los tabulados D1 y V1 del Censo 2024 (se bajan una vez)")
    args = p.parse_args()

    destino = args.destino or RAIZ / "data" / "lentes" / args.slug
    if args.seia_json:
        crudos = seia.leer_volcado(json.loads(args.seia_json.read_text(encoding="utf-8")))
    else:
        cid = args.seia_comuna or seia.COMUNAS.get(sma.normalizar(args.comuna))
        if not cid:
            p.error("falta --seia-comuna (o --seia-json)")
        print(f"SEIA: comuna {cid}…", flush=True)
        crudos = seia.descargar(cid)
        destino.mkdir(parents=True, exist_ok=True)
        (destino / "seia_crudo.json").write_text(json.dumps(crudos, ensure_ascii=False), encoding="utf-8")
    print(f"SEIA: {len(crudos)} registros")

    print(f"SMA: CSV en {args.sma_dir}…", flush=True)
    rutas = sma.descargar(args.sma_dir)
    centro = tuple(float(x) for x in args.centro.split(",")) if args.centro else None

    res = precarga.escribir(destino, args.slug, args.comuna, crudos, rutas, centro, args.max_km)
    print(json.dumps({k: res[k] for k in ("seia", "sma", "centroide")}, ensure_ascii=False, indent=1))
    print("Promesa vs. historial (unidades SMA con sancionatorios):")
    for u in res["promesa_vs_historial"]:
        exps = ", ".join(f"{s['expediente']} ({s['estado']})" for s in u["sancionatorios"])
        print(f"  · {u['unidad'][:50]} · {len(u['proyectos_seia'])} proyectos SEIA · {exps}")

    if args.sin_aire and (destino / "aire.json").exists():  # conserva la última lectura de SINCA
        precarga.escribir_aire(destino, json.loads((destino / "aire.json").read_text(encoding="utf-8")))
    if not args.sin_aire:
        region = args.sinca_region or sinca.REGIONES.get(sma.normalizar(args.comuna))
        print(f"SINCA: región {region}, radio {args.radio_aire} km…", flush=True)
        aire = precarga.escribir_aire(destino, sinca.aire_comuna(region, args.comuna, tuple(res["centroide"]),
                                                                 args.radio_aire))
        print(f"  medidos hoy en la comuna: {aire['parametros_medidos_hoy_en_comuna']} · "
              f"se dejaron de medir: {aire['parametros_que_se_dejaron_de_medir_en_comuna']}")
        for e in aire["estaciones"]:
            donde = "en la comuna" if e["en_comuna"] else f"a {e['distancia_km']} km"
            print(f"  · {e['nombre']} ({e['propietario']}, {donde}, {'activa' if e['activa'] else 'inactiva'}): "
                  + ", ".join(f"{q['parametro']} {q['promedio_ultimo_anio']} {q['unidad']} ({q['ultimo_anio']})"
                              for q in e["parametros"]))
    if not args.sin_censo:
        r = precarga.escribir_censo(destino, censo.comuna(censo.descargar(args.censo_dir), args.comuna))
        print(f"Censo 2024: {r['poblacion']} personas, {r['hogares']} hogares, {r['pct_mayores_de_65']}% sobre 65")
    if not args.sin_relaves:
        r = precarga.escribir_relaves(destino, relaves.depositos(args.comuna, tuple(res["centroide"]), args.radio_aire))
        print(f"Relaves: {r['en_comuna']} en la comuna, {r['cercanos']} a menos de {r['radio_km']} km · {r['por_estado']}")
    if not args.sin_agua:
        region = args.dga_region or dga.REGIONES.get(sma.normalizar(args.comuna))
        if region:
            print(f"DGA: planilla región {region}…", flush=True)
            r = precarga.escribir_agua(destino, dga.leer(dga.descargar(region, args.dga_dir), args.comuna))
            print(f"  {r['derechos']} derechos, {r['caudal_total_l_s']} l/s · {r['por_naturaleza_l_s']} · "
                  f"{len(r['desaladoras_seia'])} desaladoras en el SEIA")
        else:
            print("DGA: falta --dga-region para esta comuna")
    if not args.sin_data_centers:
        r = precarga.escribir_data_centers(destino, args.comuna, args.dga_dir)
        if r:
            print(f"Data centers: {r['proyectos']} en el SEIA ({r['aprobados']} aprobados, {r['con_unidad_sma']} con "
                  f"unidad SMA) · escasez hídrica {r['periodo_escasez'] or 'sin decretos'}, vigente: {r['escasez_vigente']}")
    r = snifa.enriquecer(destino)  # detalle de las fichas SNIFA ya leídas (scripts/precargar_snifa.py), sin red
    if r:
        print(f"SNIFA: {r['hechos']} hechos en {r['fichas']} procedimientos · {r['por_clasificacion']} "
              f"· {r['hechos_que_infringen_rca']} infringen una RCA (leído {r['leido']})")
    if r := conectividad.reaplicar(destino):  # internet fija de SUBTEL (scripts/precargar_conectividad.py), sin red
        print(f"SUBTEL: {r['residenciales']} conexiones fijas residenciales ({r['mes']})")
    print("Demo (demo.json):")
    for r in demo.respuestas(destino, date.today().year):
        print(f"  {r['pregunta']}")
        print(f"    {r['texto']}")
    print(f"→ {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
