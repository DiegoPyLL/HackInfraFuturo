"""Precio de la vivienda por comuna, para leer el índice comparativo junto a lo que cuesta vivir en cada comuna.

    uv run python scripts/precargar_precios.py
    uv run python scripts/precargar_precios.py --sii-desde carpeta/ --aguila-desde indice-precios-aguila.csv

Escribe data/comunas/precios.json (versionado: la demo no sale a la red), por código CUT:

- sii: predios no agrícolas, % exentos de contribuciones y avalúo fiscal promedio (Estadísticas de Bienes Raíces por
  comuna del SII, roles semestrales). Cubre las 346 comunas. El avalúo mediano no se usa: cada estacionamiento y cada
  bodega es un predio aparte y lo hunde en las comunas con muchos departamentos (Vitacura queda bajo La Pintana).
- aguila: mediana del precio por m² en venta (UF) y en arriendo ($ al mes) de casas y departamentos, con la cantidad
  de avisos (Índice de precios Aguila, CC BY 4.0). Solo trae las comunas con 30 avisos o más por tipo.

No usa Portal Inmobiliario: Mercado Libre cerró la búsqueda de su API y sus términos no permiten raspar el sitio.
Lo que se calcula con esto (percentiles, calidad frente a precio) está en hif/zona/precios.py.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import time
from datetime import date
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from hif.zona import cercanos  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

DESTINO = RAIZ / "data" / "comunas" / "precios.json"
UA = {"User-Agent": "hif-zona-prototipo/0.1"}
SII_PAGINA = "https://www.sii.cl/sobre_el_sii/estadisticas/estadisticas_bienes_raices_por_comuna.html"
SII_CSV = "https://www.sii.cl/sobre_el_sii/estadisticas/csv/ebbrrc_{n}.csv"
AGUILA_PAGINA = "https://aguilainmobiliaria.cl/datos/"
AGUILA_CSV = "https://aguilainmobiliaria.cl/precios/indice-precios-aguila.csv"
# El SII abrevia o escribe distinto algunas comunas; lo demás lo resuelve cercanos.clave.
NOMBRES_SII = {"PAIHUANO": "Paiguano", "TREHUACO": "Treguaco", "LLAY-LLAY": "Llaillay", "AYSEN": "Aysén",
               "MARCHIGUE": "Marchihue", "CALERA": "La Calera"}


def _bajar(url: str) -> str:
    r = httpx.get(url, headers=UA, timeout=120, follow_redirects=True)
    r.raise_for_status()
    return r.content.decode("utf-8-sig")


def _num(texto: str) -> float | None:
    """«1.234.567» ▶ 1234567; «81%» ▶ 81; «0,5%» ▶ 0.5; vacío ▶ None."""
    t = texto.strip().replace("%", "").replace(".", "").replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def leer_sii(texto: str) -> tuple[dict[str, dict[str, float]], str]:
    """Filas de la sección «PREDIOS NO AGRÍCOLAS» de un CSV regional del SII: {NOMBRE: {...}} y el período."""
    filas = list(csv.reader(io.StringIO(texto), delimiter=";"))
    periodo = next((f[0].strip() for f in filas[:4] if f and "SEMESTRE" in f[0].upper()), "")
    salida: dict[str, dict[str, float]] = {}
    seccion = ""
    for f in filas:
        if len(f) < 3:
            continue
        if not f[0].strip() and f[2].strip().upper().startswith("PREDIOS"):
            seccion = f[2].strip().upper()
            continue
        if f[0].strip().upper() == "NOMBRE COMUNA":
            seccion = seccion if "PREDIOS" in f[2].upper() else ""   # la tabla de derechos de aseo no sirve
            continue
        nombre = f[0].strip()
        if seccion != "PREDIOS NO AGRÍCOLAS" or not nombre or nombre.startswith("%") or nombre.upper().startswith("TOTAL"):
            continue
        predios, exentos, pct, avaluo, promedio = (_num(f[i]) for i in (2, 3, 5, 6, 7))
        if predios:
            salida[nombre] = {"predios": predios, "exentos": exentos, "pct_exentos": pct,
                              "avaluo_total_miles": avaluo, "avaluo_promedio_miles": promedio}
    return salida, periodo


def leer_aguila(texto: str) -> dict[str, dict]:
    """Filas por comuna del índice Aguila: {nombre: {venta: {tipo: {...}}, arriendo: {...}}, region}."""
    salida: dict[str, dict] = {}
    for f in csv.DictReader(io.StringIO(texto)):
        if f["nivel"] != "comuna" or f["tipo"] not in ("casa", "departamento") or not f["mediana_por_m2"]:
            continue
        c = salida.setdefault(f["nombre"], {"region": f["region"], "slug": f["slug"]})
        c.setdefault(f["operacion"], {})[f["tipo"]] = {
            "mediana_m2": float(f["mediana_por_m2"]), "p25_m2": float(f["p25_por_m2"] or 0) or None,
            "p75_m2": float(f["p75_por_m2"] or 0) or None, "unidad": f["unidad_por_m2"], "avisos": int(f["n"]),
            "datos_al": f["datos_al"]}
    return salida


def _por_clave() -> dict[str, tuple[str, str]]:
    indice = json.loads((RAIZ / "data" / "comunas" / "indice.json").read_text(encoding="utf-8"))
    return {cercanos.clave(c["comuna"]): (cut, c["comuna"]) for cut, c in indice["comunas"].items()}


def precargar(sii_desde: Path | None, aguila_desde: Path | None) -> Path:
    cuts = _por_clave()
    comunas: dict[str, dict] = {}
    sin_cut: list[str] = []
    periodo = ""
    for n in range(1, 17):
        texto = ((sii_desde / f"ebbrrc_{n}.csv").read_text(encoding="utf-8-sig") if sii_desde
                 else _bajar(SII_CSV.format(n=n)))
        filas, periodo = leer_sii(texto)
        for nombre, datos in filas.items():
            k = cercanos.clave(NOMBRES_SII.get(nombre, nombre))
            if k not in cuts:
                sin_cut.append(f"SII {n}: {nombre}")
                continue
            cut, comuna = cuts[k]
            comunas.setdefault(cut, {"comuna": comuna})["sii"] = datos
        print(f"  SII región {n}: {len(filas)} comunas", flush=True)
        if not sii_desde:
            time.sleep(0.4)

    aguila = leer_aguila(aguila_desde.read_text(encoding="utf-8-sig") if aguila_desde else _bajar(AGUILA_CSV))
    datos_al = ""
    for nombre, datos in aguila.items():
        k = cercanos.clave(nombre)
        if k not in cuts:
            sin_cut.append(f"Aguila: {nombre}")
            continue
        cut, comuna = cuts[k]
        comunas.setdefault(cut, {"comuna": comuna})["aguila"] = {op: datos[op] for op in ("venta", "arriendo")
                                                                if op in datos}
        datos_al = max([datos_al] + [t["datos_al"] for op in ("venta", "arriendo") for t in datos.get(op, {}).values()])
    print(f"  Aguila: {len(aguila)} comunas con casas o departamentos", flush=True)
    if sin_cut:
        print("  Sin código CUT (revisar NOMBRES_SII): " + "; ".join(sin_cut), flush=True)

    salida = {
        "generado": date.today().isoformat(),
        "nota": ("Precio de la vivienda por comuna. El avalúo fiscal es el del SII (menor que el precio de mercado); el "
                 "precio por m² es la mediana de avisos publicados, no de compraventas cerradas."),
        "fuentes": {
            "sii_bienes_raices": {
                "fuente": f"SII · Estadísticas de Bienes Raíces por comuna, predios no agrícolas ({periodo.lower()})",
                "url": SII_PAGINA, "responsable": "Servicio de Impuestos Internos (SII)",
                "fecha": date.today().isoformat(),
                "nota": "Roles semestrales de contribuciones. Montos en miles de pesos del período."},
            "aguila": {
                "fuente": "Índice de precios Aguila (aguilainmobiliaria.cl), CC BY 4.0", "url": AGUILA_PAGINA,
                "responsable": "Aguila Inmobiliaria", "fecha": datos_al,
                "nota": ("Mediana del precio por m² de avisos activos de casas y departamentos, deduplicados; solo "
                         "comunas con 30 avisos o más por tipo.")},
        },
        "sin_cut": sin_cut,
        "comunas": dict(sorted(comunas.items())),
    }
    DESTINO.write_text(json.dumps(salida, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    con_sii = sum(1 for c in comunas.values() if "sii" in c)
    con_aguila = sum(1 for c in comunas.values() if "aguila" in c)
    print(f"✔ {DESTINO.relative_to(RAIZ)}: {con_sii} comunas con SII, {con_aguila} con Aguila, "
          f"{DESTINO.stat().st_size // 1024} KB")
    return DESTINO


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sii-desde", type=Path, help="carpeta con los ebbrrc_<n>.csv ya bajados")
    ap.add_argument("--aguila-desde", type=Path, help="indice-precios-aguila.csv ya bajado")
    a = ap.parse_args()
    precargar(a.sii_desde, a.aguila_desde)


if __name__ == "__main__":
    main()
