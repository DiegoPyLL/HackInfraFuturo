"""SMA · SNIFA datos abiertos: unidades fiscalizables, sancionatorios y fiscalizaciones de una comuna.

Los CSV vienen de carpetas públicas de Google Drive enlazadas en https://snifa.sma.gob.cl/DatosAbiertos
(separador `;`, ISO-8859-1). Receta verificada en el issue #42.
"""
from __future__ import annotations

import csv
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import httpx

from hif.http import USER_AGENT

FUENTE = "SMA · SNIFA datos abiertos (https://snifa.sma.gob.cl/DatosAbiertos)"
DRIVE_IDS = {
    "UF_Instrumentos": "1kihw_FskVY4bVLCBHyHn22MrA2en4cy4",
    "Sancionatorios": "1hPEwmUFZpmD7xFbJy-kjhhzjplnUB1mH",
    "Fiscalizaciones": "1KDhdZccB7Gg_wnieWrHlK6OJR28Pb4az",
}
URL_DRIVE = "https://drive.usercontent.google.com/download?id={id}&export=download&confirm=t"
# Estados de los procedimientos sancionatorios en castellano llano (mismo criterio que scripts/demo_mar.py)
ESTADOS = {
    "Terminado - Sanción": "terminado con sanción",
    "Terminado - Absolución": "terminado con absolución",
    "Terminado - PDC Satisfactorio": "terminado: la empresa cumplió un programa de cumplimiento, sin multa",
    "Programa de Cumplimiento en ejecución": "con un programa de cumplimiento en ejecución",
    "En curso": "en curso",
    "Suspendido": "suspendido",
}


def estado_llano(estado: str) -> str:
    return ESTADOS.get(estado, (estado or "").lower())


def abierto(estado: str) -> bool:
    """Un sancionatorio sigue abierto mientras no esté «Terminado - …»."""
    return not (estado or "").startswith("Terminado")


def normalizar(texto: str) -> str:
    """Minúsculas sin tildes ni espacios sobrantes, para comparar nombres de comuna."""
    t = unicodedata.normalize("NFKD", texto or "")
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).lower().split())


def descargar(directorio: Path, forzar: bool = False) -> dict[str, Path]:
    """Baja los tres CSV a `directorio` (si no están ya) y devuelve sus rutas."""
    directorio.mkdir(parents=True, exist_ok=True)
    rutas = {}
    for nombre, file_id in DRIVE_IDS.items():
        ruta = directorio / f"{nombre}.csv"
        if forzar or not ruta.exists() or ruta.stat().st_size == 0:
            with httpx.stream("GET", URL_DRIVE.format(id=file_id), headers={"User-Agent": USER_AGENT},
                              follow_redirects=True, timeout=httpx.Timeout(300.0, connect=15.0)) as r:
                r.raise_for_status()
                with ruta.open("wb") as f:
                    for trozo in r.iter_bytes():
                        f.write(trozo)
        rutas[nombre] = ruta
    return rutas


def leer_csv(ruta: Path, comuna: str) -> list[dict[str, str]]:
    """Filas del CSV cuya `ComunaNombre` coincide con `comuna` (sin importar tildes ni mayúsculas)."""
    objetivo = normalizar(comuna)
    datos = ruta.read_bytes()
    try:
        texto = datos.decode("utf-8")
    except UnicodeDecodeError:
        texto = datos.decode("iso-8859-1")
    lector = csv.DictReader(texto.lstrip("﻿").splitlines(), delimiter=";")
    return [{k: (v or "").strip() for k, v in fila.items() if k} for fila in lector
            if normalizar(fila.get("ComunaNombre", "")) == objetivo]


def _float(v: str) -> float | None:
    try:
        return float(v.replace(",", "."))
    except (AttributeError, ValueError):
        return None


def _id(v: str) -> str:
    """'94982.0' -> '94982'; vacío -> ''."""
    f = _float(v)
    return str(int(f)) if f is not None else ""


def unidades(uf: list[dict], sanc: list[dict], fisc: list[dict]) -> list[dict]:
    """Una entrada por unidad fiscalizable, con sus instrumentos (RCA…), sancionatorios y fiscalizaciones."""
    por_uf: dict[str, dict] = {}
    for f in uf:
        uid = _id(f["UnidadFiscalizableId"])
        u = por_uf.setdefault(uid, {
            "id": uid, "nombre": f["Nombre"], "categoria": f["CategoriaEconomicaNombre"],
            "subcategoria": f["SubCategoriaEconomicaNombre"], "lat": _float(f["Latitud"]),
            "lon": _float(f["Longitud"]), "link": f["LinkSNIFA"], "instrumentos": [],
            "sancionatorios": [], "fiscalizaciones": {"total": 0, "por_anio": {}, "ultimas": []},
        })
        if f.get("InstrumentoSmaId"):
            u["instrumentos"].append({
                "sigla": f["SiglaInstrumento"], "descripcion": f["DescripcionCorta"],
                "detalle": f["DescripcionLarga"], "id_sea": _id(f["IdSea"]), "link": f["LinkDocumentoExterno"],
            })

    def _asegurar(fila: dict) -> dict:
        uid = _id(fila["UnidadFiscalizableId"])
        if uid not in por_uf:  # unidad con proceso pero sin instrumento en UF_Instrumentos
            por_uf[uid] = {
                "id": uid, "nombre": fila["Nombre"], "categoria": fila["CategoriaEconomicaNombre"],
                "subcategoria": fila["SubCategoriaEconomicaNombre"], "lat": _float(fila["Latitud"]),
                "lon": _float(fila["Longitud"]), "link": fila.get("LinkSNIFA_UF", ""), "instrumentos": [],
                "sancionatorios": [], "fiscalizaciones": {"total": 0, "por_anio": {}, "ultimas": []},
            }
        return por_uf[uid]

    for s in sanc:
        _asegurar(s)["sancionatorios"].append({
            "expediente": s["Expediente"], "tipo": s["ProcesoSancionTipoNombre"], "estado": s["ProcesoSancionEstado"],
            "inicio": s["FechaInicio"], "termino": s["FechaTermino"], "pdc": s["ConfirmaPdC"],
            "multa_uta": _float(s["MultaTotalUTA"]), "link": s["LinkSNIFA"],
        })

    fisc_por_uf: dict[str, list[dict]] = defaultdict(list)
    for f in fisc:
        fisc_por_uf[_id(f["UnidadFiscalizableId"])].append(f)
    for uid, filas in fisc_por_uf.items():
        u = _asegurar(filas[0])
        filas.sort(key=lambda f: (f["Ano"], f["Mes"].zfill(2)), reverse=True)
        u["fiscalizaciones"] = {
            "total": len(filas),
            "por_anio": dict(sorted(Counter(f["Ano"] for f in filas).items())),
            "ultimas": [{"expediente": f["Expediente"], "anio": f["Ano"], "mes": f["Mes"],
                         "organismo": f["OrganismoPublico"], "link": f["LinkSNIFA"]} for f in filas[:5]],
        }

    for u in por_uf.values():
        u["multa_total_uta"] = round(sum(s["multa_uta"] or 0 for s in u["sancionatorios"]), 1)
    return sorted(por_uf.values(), key=lambda u: (-u["multa_total_uta"], -len(u["sancionatorios"]), u["nombre"]))
