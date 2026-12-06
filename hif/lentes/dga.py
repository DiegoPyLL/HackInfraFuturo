"""DGA (Dirección General de Aguas): derechos de aprovechamiento de aguas concedidos en una comuna.

Fuente: planillas por región de https://dga.mop.gob.cl/derechos-de-agua/derechos-registrados/ (.xls de Excel 97,
leídas con xlrd). Cada derecho trae titular, tipo (consuntivo / no consuntivo), naturaleza (superficial /
subterránea), uso, caudal y el punto de captación en UTM. Las desaladoras no necesitan derechos de agua (el agua de
mar no es de la DGA): para ellas, ver el SEIA (`desaladoras`).
"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import httpx

from hif.http import USER_AGENT
from hif.lentes.sinca import utm_a_latlon
from hif.lentes.sma import normalizar

FUENTE = "DGA · Derechos de aprovechamiento de aguas concedidos (https://dga.mop.gob.cl/derechos-de-agua/derechos-registrados/)"
URL = "https://dga.mop.gob.cl/uploads/sites/13/2026/11/Derechos_Concedidos_{region}_Region.xls"
REGIONES = {"mejillones": "II", "calbuco": "X", "estacion central": "XIII", "colina": "XIII"}
A_LITROS_POR_SEGUNDO = {"lt/s": 1.0, "l/s": 1.0, "m3/s": 1000.0, "m3/año": 1000 / 31_536_000,
                        "mm3/año": 1e9 / 31_536_000}
DESALADORA = re.compile(r"desal|agua de mar|osmosis|ósmosis", re.I)


def descargar(region: str, directorio: Path) -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    ruta = directorio / f"Derechos_Concedidos_{region}_Region.xls"
    if not ruta.exists() or ruta.stat().st_size == 0:
        with httpx.stream("GET", URL.format(region=region), headers={"User-Agent": USER_AGENT}, follow_redirects=True,
                          timeout=httpx.Timeout(600.0, connect=15.0)) as r:
            r.raise_for_status()
            parcial = ruta.with_suffix(".parcial")  # si la bajada se corta, no queda una planilla a medias en la caché
            with parcial.open("wb") as f:
                for trozo in r.iter_bytes():
                    f.write(trozo)
            parcial.replace(ruta)
    return ruta


def _num(v: str) -> float | None:
    """'2,5000' / '7444007.526' / '' → float o None."""
    v = (v or "").strip()
    if not v:
        return None
    if "," in v:
        v = v.replace(".", "").replace(",", ".")
    try:
        return float(v)
    except ValueError:
        return None


def leer(ruta: Path, comuna: str) -> list[dict]:
    """Derechos de la comuna. La planilla tiene la fila de encabezados unas filas más abajo («N°», «Código de
    Expediente»…) y dos columnas «Datum» (la de la UTM y la de lat/lon): se toman por posición."""
    import xlrd  # solo para esta fuente

    hoja = xlrd.open_workbook(str(ruta)).sheet_by_index(0)
    i_cab = next(i for i in range(min(20, hoja.nrows)) if "Comuna" in [str(v).strip() for v in hoja.row_values(i)])
    cab = [" ".join(str(v).split()) for v in hoja.row_values(i_cab)]
    col = {nombre: cab.index(nombre) for nombre in cab if nombre and cab.count(nombre) == 1}
    i_datum_utm = cab.index("Datum")
    objetivo, derechos = normalizar(comuna), []
    for i in range(i_cab + 1, hoja.nrows):
        f = [str(v).strip() for v in hoja.row_values(i)]
        if normalizar(f[col["Comuna"]]) != objetivo:
            continue

        def c(nombre: str) -> str:
            """Valor de la columna `nombre` (o de la primera que empiece así: los encabezados son largos)."""
            if nombre not in col:
                nombre = next((n for n in col if n.startswith(nombre)), nombre)
            return f[col[nombre]] if nombre in col else ""

        caudal, unidad = _num(c("Caudal Anual Prom")), c("Unidad de Caudal")
        factor = A_LITROS_POR_SEGUNDO.get(unidad.lower().replace(" ", ""))
        norte, este, huso = _num(c("UTM Norte Captación (m)")), _num(c("UTM Este Captación (m)")), _num(c("Huso"))
        datum = f[i_datum_utm].split(".")[0]
        lat = lon = None
        if norte and este and huso:
            lat, lon = utm_a_latlon(este, norte, int(huso))
        derechos.append({
            "expediente": c("Código de Expediente"), "titular": c("Nombre Solicitante"),
            "fecha_resolucion": c("Fecha de Resolución"), "tipo": c("Tipo Derecho"),
            "naturaleza": c("Naturaleza del Agua"), "fuente": c("Clasificación Fuente"), "uso": c("Uso del Agua"),
            "ejercicio": c("Ejercicio del Derecho"), "caudal": caudal, "unidad": unidad,
            "caudal_l_s": round(caudal * factor, 3) if caudal is not None and factor else None,
            "cuenca": c("Cuenca"), "lat": lat, "lon": lon, "datum": datum or None,
            "certeza": "✔" if lat and datum == "1984" else ("≈" if lat else "?"),
        })
    return derechos


def resumen(derechos: list[dict], proyectos_seia: list[dict]) -> dict:
    """Totales por tipo, naturaleza y uso, titulares con más caudal y desaladoras del SEIA."""
    def suma(clave: str) -> dict[str, float]:
        tot: Counter = Counter()
        for d in derechos:
            tot[(d[clave] or "").strip() or "sin informar"] += d["caudal_l_s"] or 0
        return {k: round(v, 2) for k, v in tot.most_common()}

    titulares: Counter = Counter()
    for d in derechos:
        titulares[d["titular"]] += d["caudal_l_s"] or 0
    desal = [p for p in proyectos_seia if DESALADORA.search(f"{p.get('nombre')} {p.get('tipologia_descripcion')}")]
    return {
        "derechos": len(derechos), "caudal_total_l_s": round(sum(d["caudal_l_s"] or 0 for d in derechos), 2),
        "por_tipo_l_s": suma("tipo"), "por_naturaleza_l_s": suma("naturaleza"), "por_uso_l_s": suma("uso"),
        "titulares_l_s": [{"titular": t, "caudal_l_s": round(v, 2)} for t, v in titulares.most_common(8)],
        "sin_caudal_convertible": sum(1 for d in derechos if d["caudal_l_s"] is None),
        "desaladoras_seia": [{k: p.get(k) for k in ("id", "nombre", "titular", "estado", "fecha_presentacion",
                                                     "inversion_mmusd", "link")} for p in desal],
        "nota": "Las desaladoras usan agua de mar y no requieren derechos de la DGA; se listan desde el SEIA.",
    }
