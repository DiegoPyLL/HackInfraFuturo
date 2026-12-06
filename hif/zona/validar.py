"""Validación de los textos de la búsqueda contra la base real de donde salen.

Cada frase de la ficha que se arma con un archivo nacional (Censo 2024, CEAD, ICVU, SINIM, norma lumínica) se vuelve
a revisar aquí, sin usar el código que la escribió: se toma la fila de la base, se calculan de nuevo las cifras y
se comprueba que **cada número de la frase** esté entre ellas (o sea un año, un decreto o una constante conocida).
Una frase con un número que no sale de la base falla, igual que una cita que no calza en `hif.verify`.

    from hif.zona import validar
    informe = validar.todas()          # las 346 comunas
    informe["fallas"]                  # [] si todo calza

`python scripts/validar_textos.py` imprime el informe, con la comparación con el ICVU.
"""

from __future__ import annotations

import re
from typing import Any

from hif.zona import cercanos, indice, peritaje
from hif.zona.tipos import Dato

# Números que una frase puede traer sin salir de la fila: años de las fuentes, decretos y umbrales conocidos.
CONSTANTES = {"100", "2015", "2023", "2024", "2025", "2026", "1/2022", "2/2023", "19", "50", "99", "346"}
_NUMERO = re.compile(r"\d+(?:[.,/]\d+)*")
# Constantes propias de cada tipo de frase (estándares y umbrales que el texto explica, no datos de la fila).
CONSTANTES_GRUPO = {"areas_verdes": {"10", "5"}}


def _formas(x: float) -> set[str]:
    """Cómo puede aparecer una cifra en el texto: entero con miles, un decimal con coma, porcentaje redondeado."""
    salida = {f"{int(round(x)):,}".replace(",", "."), f"{x:.1f}".replace(".", ","), str(int(round(x)))}
    if x == int(x):
        salida.add(str(int(x)))
    return salida


def _pct(parte: float, total: float) -> set[str]:
    return _formas(100 * parte / total) if total else set()


def esperadas(clave: str, comuna: str) -> set[str] | None:
    """Las cifras que la base permite para la frase `clave` de la comuna (recalculadas desde la fila)."""
    grupo = clave.split(".")[0]
    if grupo == "censo":
        f = cercanos.de_comuna("censo2024_comunas", comuna)
        if not f:
            return None
        n = {k: cercanos.numero(v) for k, v in f.items() if k not in ("cut", "comuna", "region")}
        viv, hog = n["viviendas"], n["hogares"]
        ok: set[str] = set()
        for k in ("agua_red", "agua_pozo", "agua_camion", "agua_rio", "sh_alcantarillado", "sh_fosa", "sh_pozo_negro",
                  "sh_ninguno"):
            ok |= _pct(n[k], viv)
        for k in ("internet_fija", "internet_movil", "internet_satelital", "calef_lena"):
            ok |= _pct(n[k], hog)
        return ok
    if grupo == "seguridad":
        f = cercanos.de_comuna("delitos_comunas", comuna)
        if not f:
            return None
        ok = {f["ano"], str(int(f["ano"]) - 1)}
        for k in ("tasa_total", "tasa_total_anterior", "tasa_violentos", "tasa_propiedad", "tasa_region", "tasa_pais"):
            ok |= _formas(cercanos.numero(f.get(k)))
        return ok
    if grupo == "calidad_vida":
        return set()  # solo niveles en palabras (alto, medio bajo…): ningún número propio
    if grupo == "luminica":
        return {"1/2022", "2/2023", "19", "2024"}
    if grupo == "indice":
        r = indice.de_comuna(comuna)
        if not r:
            return None
        ok = {str(r["lugar"]), str(r["de"])} | _formas(r["puntaje"])
        for p in r["dimensiones"].values():
            ok |= _formas(p)
        return ok
    if grupo == "areas_verdes":
        f = cercanos.de_comuna("areas_verdes_comunas", comuna)
        if not f:
            return None
        ok = {f["ano"]} | _formas(cercanos.numero(f["m2_por_habitante"])) | _formas(cercanos.numero(f["m2_areas_verdes"]))
        if f.get("m2_hab_sinim"):
            ok |= _formas(cercanos.numero(f["m2_hab_sinim"]))
        ok |= _formas(cercanos.numero(f["poblacion_censo"]))
        return ok
    return None  # frases de servicios en vivo: las valida `hif.verify` cuando se citan


def validar_dato(d: Dato, comuna: str) -> dict[str, Any] | None:
    """None si la frase no sale de una base nacional; si sale, {ok, sobran} con los números que no calzan."""
    ok = esperadas(d.clave, comuna)
    if ok is None:
        return None
    numeros = [n for n in _NUMERO.findall(d.valor)]
    permitidas = CONSTANTES | CONSTANTES_GRUPO.get(d.grupo, set())
    sobran = [n for n in numeros if n not in ok and n not in permitidas]
    return {"clave": d.clave, "ok": not sobran, "sobran": sobran, "numeros": len(numeros)}


def comuna(nombre: str) -> list[dict[str, Any]]:
    resultados = []
    for d in peritaje.datos_comuna(nombre):
        r = validar_dato(d, nombre)
        if r is not None:
            resultados.append({**r, "comuna": nombre, "texto": d.valor})
    return resultados


def todas() -> dict[str, Any]:
    """Valida las frases de todas las comunas del Censo 2024 y resume qué falta por comuna."""
    revisadas, fallas, sin_dato = 0, [], {}
    for f in cercanos.tabla("censo2024_comunas"):
        nombre = f["comuna"]
        for r in comuna(nombre):
            revisadas += 1
            if not r["ok"]:
                fallas.append(r)
        faltan = [g for g, archivo in (("casos policiales (CEAD)", "delitos_comunas"),
                                        ("áreas verdes (SINIM)", "areas_verdes_comunas"),
                                        ("ICVU 2025", "icvu_comunas"))
                  if not cercanos.de_comuna(archivo, nombre)]
        verdes = cercanos.de_comuna("areas_verdes_comunas", nombre)
        if verdes and verdes.get("dudoso") == "True":
            faltan.append("áreas verdes (SINIM, dato municipal dudoso)")
        if faltan:
            sin_dato[nombre] = faltan
    return {"frases": revisadas, "fallas": fallas, "sin_dato": sin_dato}
