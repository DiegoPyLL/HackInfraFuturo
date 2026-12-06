"""Censo 2024 (INE): población, viviendas y hogares de una comuna, desde los tabulados .xlsx publicados.

https://censo2024.ine.gob.cl/estadisticas/ · D1 (población por sexo y edad) y V1 (viviendas y hogares).
El .xlsx se lee con la biblioteca estándar (zip + XML), sin dependencias nuevas.
"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import httpx

from hif.http import USER_AGENT
from hif.lentes.sma import normalizar

FUENTE = "INE · Censo de Población y Vivienda 2024, tabulados (https://censo2024.ine.gob.cl/estadisticas/)"
URLS = {
    "D1": "https://censo2024.ine.gob.cl/wp-content/uploads/2025/03/D1_Poblacion-censada-por-sexo-y-edad-en-grupos-quinquenales.xlsx",
    "V1": "https://censo2024.ine.gob.cl/wp-content/uploads/2025/03/V1_Viviendas-y-hogares-censados.xlsx",
}
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}


def descargar(directorio: Path) -> dict[str, Path]:
    directorio.mkdir(parents=True, exist_ok=True)
    rutas = {}
    for clave, url in URLS.items():
        ruta = directorio / f"{clave}.xlsx"
        if not ruta.exists() or ruta.stat().st_size == 0:
            r = httpx.get(url, headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=120)
            r.raise_for_status()
            ruta.write_bytes(r.content)
        rutas[clave] = ruta
    return rutas


def _col(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def hojas(ruta: Path) -> dict[str, list[list]]:
    """{nombre de hoja: filas}, cada fila una lista de valores (str o float; None si vacía)."""
    with zipfile.ZipFile(ruta) as z:
        compartidas = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
                compartidas.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
        libro = ElementTree.fromstring(z.read("xl/workbook.xml"))
        rels = {r.get("Id"): r.get("Target") for r in ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        resultado = {}
        for hoja in libro.find("m:sheets", NS):
            destino = rels[hoja.get(f"{{{NS['r']}}}id")].lstrip("/")
            destino = destino if destino.startswith("xl/") else f"xl/{destino}"
            filas = []
            for fila in ElementTree.fromstring(z.read(destino)).iter(f"{{{NS['m']}}}row"):
                valores: list = []
                for celda in fila.findall("m:c", NS):
                    i = _col(celda.get("r"))
                    v = celda.find("m:v", NS)
                    if celda.get("t") == "s" and v is not None:
                        valor = compartidas[int(v.text)]
                    elif celda.get("t") == "inlineStr":
                        valor = "".join(t.text or "" for t in celda.iter(f"{{{NS['m']}}}t"))
                    elif v is not None:
                        try:
                            valor = float(v.text)
                        except ValueError:
                            valor = v.text
                    else:
                        valor = None
                    valores.extend([None] * (i - len(valores) + 1))
                    valores[i] = valor
                filas.append(valores)
            resultado[hoja.get("name")] = filas
        return resultado


def _numero(v):
    return int(v) if isinstance(v, float) and v.is_integer() else v


def comuna(rutas: dict[str, Path], nombre: str) -> dict:
    """Cifras de la comuna en cada tabla comunal de los tabulados (título de la tabla → {columna: valor}).
    Las tablas por grupos de edad quedan como lista de {grupo, población, hombres, mujeres}."""
    objetivo, tablas = normalizar(nombre), {}
    for clave, ruta in rutas.items():
        for hoja, filas in hojas(ruta).items():
            i_cab = next((i for i, f in enumerate(filas[:10]) if "Comuna" in f), None)
            if i_cab is None:
                continue
            cab = filas[i_cab]
            titulo = next((str(f[0]) for f in filas[:i_cab] if f and f[0]), f"{clave}-{hoja}")
            i_com = cab.index("Comuna")
            mias = [f for f in filas[i_cab + 1:] if len(f) > i_com and normalizar(str(f[i_com] or "")) == objetivo]
            if not mias:
                continue
            datos = [{c: _numero(v) for c, v in zip(cab, f) if c and not str(c).startswith("Código")
                      and c not in ("Región", "Provincia", "Comuna")} for f in mias]
            tablas[f"{clave}.{hoja} {titulo}"] = datos if "Grupos de edad" in cab else datos[0]
    return tablas


def resumen(tablas: dict) -> dict:
    """Las cifras que usa el chat: población, viviendas, hogares y adultos mayores."""
    def buscar(columna: str):
        for t in tablas.values():
            if isinstance(t, dict) and columna in t:
                return t[columna]
        return None

    edades = next((t for t in tablas.values() if isinstance(t, list)), [])
    total = buscar("Población censada")
    mayores = sum(g["Población censada"] for g in edades
                  if re.match(r"(6[5-9]|[7-9]\d|100)", str(g.get("Grupos de edad", ""))))
    return {"poblacion": total, "hombres": buscar("Hombres"), "mujeres": buscar("Mujeres"),
            "viviendas": buscar("Viviendas censadas"), "viviendas_desocupadas": buscar("Viviendas particulares desocupadas"),
            "hogares": buscar("Hogares censados"), "personas_por_hogar": buscar("Promedio de personas por hogar"),
            "mayores_de_65": mayores or None,
            "pct_mayores_de_65": round(100 * mayores / total, 1) if mayores and total else None}
