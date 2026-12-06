"""Índice comparativo de comunas, armado con las mismas bases oficiales que usa la búsqueda, y su validación contra
el ICVU 2025 (CChC e Instituto de Estudios Urbanos UC), un índice independiente.

Para qué sirve:

1. Comparar: cada comuna queda en un percentil (0 a 100, más es mejor) en cada indicador y en cada dimensión,
   frente a las 346 comunas del país. Así la búsqueda puede decir «en alcantarillado, Calbuco está en el percentil
   12», que es más útil que el porcentaje solo.
2. Validar: si los textos de la búsqueda salen de datos bien leídos, las comunas que el ICVU pone en nivel alto
   deberían quedar más arriba en este índice que las de nivel bajo. `validar_icvu()` lo mide (correlación de rangos
   de Spearman y promedio por nivel) y lista las comunas donde los dos índices discrepan.

Lo que no hay se dice: un indicador sin dato no se rellena con un promedio, se informa como «sin dato» y la
dimensión se calcula con lo que queda (o queda sin puntaje si no queda nada).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from hif.zona import cercanos

# (id, nombre, dimensión, sentido: +1 si más es mejor, −1 si más es peor, equivalente en el ICVU o "")
INDICADORES = (
    ("alcantarillado", "Viviendas con alcantarillado (%)", "servicios_basicos", 1,
     "SM 06 · Servicios sanitarios (SISS)"),
    ("agua_red", "Viviendas con agua de la red pública (%)", "servicios_basicos", 1, ""),
    ("internet_fija", "Hogares con internet fija (%)", "conectividad", 1, ""),
    ("delitos", "Casos policiales por 100 mil habitantes", "seguridad", -1, "VE 04 · Seguridad (denuncias DMCS)"),
    ("violentos", "Delitos violentos por 100 mil habitantes", "seguridad", -1, "SC 05 · Violencia"),
    ("mp25", "MP2,5 declarado por industrias de la comuna (t/año por 10 mil hab.)", "medio_ambiente", -1,
     "SM 04 · Emisiones (RETC)"),
    ("lena", "Hogares que se calefaccionan con leña (%)", "medio_ambiente", -1, ""),
    ("areas_verdes", "Áreas verdes con mantenimiento (m² por habitante)", "medio_ambiente", 1,
     "VE 06 · Acceso a áreas verdes (SINIM)"),
    ("salud_aps", "Centros de atención primaria y urgencia por 10 mil hab.", "servicios", 1,
     "SM 01 · Cobertura de salud primaria (aprox.)"),
    ("colegios", "Matrícula escolar por cada 100 niños y jóvenes de 5 a 17 años", "servicios", 1,
     "SC 01 · Acceso a educación (aprox.)"),
)
DIMENSIONES = {"servicios_basicos": "Servicios básicos", "seguridad": "Seguridad", "medio_ambiente": "Medio ambiente",
               "servicios": "Salud y educación cercanas", "conectividad": "Conectividad digital"}
NIVELES_ICVU = {"Bajo": 1, "Medio bajo": 2, "Medio alto": 3, "Alto": 4}
FUENTES = ("censo2024_comunas", "delitos_comunas", "emisiones_retc", "areas_verdes_comunas", "salud", "escuelas",
           "poblacion_comunas", "poblacion_edad_escolar")


def _por_cut(nombre: str) -> dict[str, dict[str, str]]:
    return {f["cut"]: f for f in cercanos.tabla(nombre) if f.get("cut")}


def _conteo_por_cut(nombre: str, filtro=None) -> dict[str, int]:
    n: dict[str, int] = {}
    for f in cercanos.tabla(nombre):
        if f.get("cut") and (filtro is None or filtro(f)):
            n[f["cut"]] = n.get(f["cut"], 0) + 1
    return n


def matricula_por_cut() -> dict[str, float] | None:
    """Matrícula de los colegios de la comuna por cada 100 personas de 5 a 17 años, con clave CUT de 5 dígitos. No
    cuenta edificios (en el campo hay muchas escuelas chicas: «colegios por habitante» medía ruralidad) sino cupos.
    Puede pasar de 100 en comunas que reciben alumnos de otras. None si falta alguna de las dos bases."""
    if not cercanos.tabla("escuelas") or not cercanos.tabla("poblacion_edad_escolar"):
        return None
    matricula: dict[str, int] = {}
    for f in cercanos.tabla("escuelas"):
        if f.get("cut"):
            k = f["cut"].zfill(5)
            matricula[k] = matricula.get(k, 0) + int(cercanos.numero(f.get("matricula")))
    salida = {}
    for f in cercanos.tabla("poblacion_edad_escolar"):
        edad = cercanos.numero(f.get("edad_5_17"))
        if f.get("cut") and edad:
            salida[f["cut"].zfill(5)] = 100 * matricula.get(f["cut"].zfill(5), 0) / edad
    return salida


@lru_cache(maxsize=1)
def valores() -> dict[str, dict[str, Any]]:
    """Valor crudo de cada indicador por comuna (clave: código CUT). None = sin dato."""
    censo, delitos = _por_cut("censo2024_comunas"), _por_cut("delitos_comunas")
    verdes, poblacion = _por_cut("areas_verdes_comunas"), _por_cut("poblacion_comunas")
    # Una base que no está (no se precargó o la fuente no respondió) es «sin dato» en todas las comunas, no un 0.
    mp25: dict[str, float] | None = {} if cercanos.tabla("emisiones_retc") else None
    for f in cercanos.tabla("emisiones_retc"):
        mp25[f["cut"]] = mp25.get(f["cut"], 0.0) + cercanos.numero(f["mp25_t"])
    aps = _conteo_por_cut("salud", lambda f: f["categoria"] in ("aps", "urgencia")) if cercanos.tabla("salud") else None
    colegios = matricula_por_cut()
    salida: dict[str, dict[str, Any]] = {}
    for cut, c in censo.items():
        n = {k: cercanos.numero(v) for k, v in c.items() if k not in ("cut", "comuna", "region")}
        viv, hog = n.get("viviendas") or 0, n.get("hogares") or 0
        pob = cercanos.numero((poblacion.get(cut) or {}).get("poblacion")) or None
        d, v = delitos.get(cut), verdes.get(cut)
        salida[cut] = {
            "comuna": c["comuna"], "region": c["region"], "poblacion": pob,
            "alcantarillado": 100 * n["sh_alcantarillado"] / viv if viv else None,
            "agua_red": 100 * n["agua_red"] / viv if viv else None,
            "internet_fija": 100 * n["internet_fija"] / hog if hog else None,
            "lena": 100 * n["calef_lena"] / hog if hog else None,
            "delitos": cercanos.numero(d["tasa_total"]) if d and d.get("tasa_total") else None,
            "violentos": cercanos.numero(d["tasa_violentos"]) if d and d.get("tasa_violentos") else None,
            # Sin industrias que declaren en la comuna, la emisión declarada es 0 (no «sin dato»): el RETC es un
            # registro obligatorio para las fuentes reguladas.
            "mp25": 1e4 * mp25.get(cut, 0.0) / pob if pob and mp25 is not None else None,
            "areas_verdes": (cercanos.numero(v["m2_por_habitante"])
                             if v and v.get("m2_por_habitante") and v.get("dudoso") != "True" else None),
            "salud_aps": 1e4 * aps.get(cut, 0) / pob if pob and aps is not None else None,
            "colegios": colegios.get(cut.zfill(5)) if colegios is not None else None,
            "areas_verdes_dudoso": bool(v and v.get("dudoso") == "True"),
        }
    return salida


def _percentiles(serie: dict[str, float], sentido: int) -> dict[str, float]:
    """Percentil 0–100 (más es mejor) entre las comunas con dato; empates con el rango promedio."""
    orden = sorted(serie.items(), key=lambda kv: sentido * kv[1])
    n = len(orden)
    salida: dict[str, float] = {}
    i = 0
    while i < n:
        j = i
        while j + 1 < n and orden[j + 1][1] == orden[i][1]:
            j += 1
        p = 100 * ((i + j) / 2) / (n - 1) if n > 1 else 50.0
        for k in range(i, j + 1):
            salida[orden[k][0]] = round(p, 1)
        i = j + 1
    return salida


@lru_cache(maxsize=1)
def calcular() -> dict[str, dict[str, Any]]:
    """Por comuna: percentil de cada indicador, puntaje de cada dimensión, puntaje total y lo que falta."""
    return calcular_desde(valores())


def calcular_desde(v: dict[str, dict[str, Any]],
                    fijos: dict[str, dict[str, float | None]] | None = None) -> dict[str, dict[str, Any]]:
    """Lo mismo que calcular(), a partir de valores ya armados ({cut: {comuna, region, <indicador>: valor, ...}}).
    Sirve para recalcular data/comunas/indice.json cuando cambia una sola base (scripts/precargar_comunas.py).

    `fijos` ({indicador: {cut: percentil}}) deja esos percentiles tal cual en vez de recalcularlos: los valores
    guardados en indice.json van redondeados y, recalculados, el redondeo inventa empates que mueven el percentil."""
    pct = {ind: (fijos[ind] if fijos and ind in fijos else
                 _percentiles({c: x[ind] for c, x in v.items() if x[ind] is not None}, s))
           for ind, _, _, s, _ in INDICADORES}
    salida: dict[str, dict[str, Any]] = {}
    for cut, x in v.items():
        dims: dict[str, list[float]] = {}
        faltan = []
        for ind, nombre, dim, _, _ in INDICADORES:
            if cut in pct[ind]:
                dims.setdefault(dim, []).append(pct[ind][cut])
            else:
                faltan.append(nombre + (" (dato municipal dudoso)" if ind == "areas_verdes" and x["areas_verdes_dudoso"]
                                        else ""))
        puntajes = {d: round(sum(p) / len(p), 1) for d, p in dims.items()}
        salida[cut] = {"comuna": x["comuna"], "region": x["region"], "valores": x,
                       "percentiles": {ind: pct[ind].get(cut) for ind, *_ in INDICADORES},
                       "dimensiones": puntajes,
                       "puntaje": round(sum(puntajes.values()) / len(puntajes), 1) if puntajes else None,
                       "faltan": faltan, "dimensiones_sin_dato": [DIMENSIONES[d] for d in DIMENSIONES if d not in puntajes]}
    total = sorted((c for c in salida if salida[c]["puntaje"] is not None), key=lambda c: -salida[c]["puntaje"])
    for i, c in enumerate(total, 1):
        salida[c]["lugar"], salida[c]["de"] = i, len(total)
    return salida


def de_comuna(nombre: str) -> dict[str, Any] | None:
    k = cercanos.clave(nombre)
    return next((r for r in calcular().values() if cercanos.clave(r["comuna"]) == k), None)


# ---------- validación contra el ICVU ----------

def _rangos(xs: list[float]) -> list[float]:
    orden = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(orden):
        j = i
        while j + 1 < len(orden) and xs[orden[j + 1]] == xs[orden[i]]:
            j += 1
        for k in range(i, j + 1):
            r[orden[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(xs: list[float], ys: list[float]) -> float:
    rx, ry = _rangos(xs), _rangos(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    var = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return round(cov / var, 3) if var else 0.0


@lru_cache(maxsize=1)
def validar_icvu() -> dict[str, Any]:
    """¿El índice armado con nuestras bases ordena a las comunas como el ICVU 2025? Devuelve la correlación de
    Spearman con el nivel del ICVU, el puntaje promedio por nivel, las discrepancias y las comunas sin ICVU."""
    icvu = {cercanos.clave(f["comuna"]): f["nivel_2025"] for f in cercanos.tabla("icvu_comunas")}
    pares = []
    for cut, r in calcular().items():
        nivel = icvu.get(cercanos.clave(r["comuna"]))
        if nivel and r["puntaje"] is not None:
            pares.append((r["comuna"], NIVELES_ICVU[nivel], r["puntaje"], nivel))
    if len(pares) < 10:
        return {"disponible": False, "motivo": "Faltan el ICVU o las bases nacionales (scripts/precargar_nacional.py)."}
    rho = spearman([p[1] for p in pares], [p[2] for p in pares])
    por_nivel = {}
    for nivel, n in NIVELES_ICVU.items():
        ps = [p[2] for p in pares if p[1] == n]
        por_nivel[nivel] = {"comunas": len(ps), "puntaje_promedio": round(sum(ps) / len(ps), 1) if ps else None}
    # Discrepancia fuerte: ICVU alto con nuestro puntaje en el tercio inferior de esas 99 comunas, o al revés.
    orden = sorted(p[2] for p in pares)
    tercio_bajo, tercio_alto = orden[len(orden) // 3], orden[2 * len(orden) // 3]
    discrepancias = [{"comuna": c, "icvu": nivel, "puntaje": s}
                     for c, n, s, nivel in pares if (n == 4 and s <= tercio_bajo) or (n == 1 and s >= tercio_alto)]
    return {"disponible": True, "comunas_comparadas": len(pares), "spearman": rho, "por_nivel": por_nivel,
            "discrepancias": sorted(discrepancias, key=lambda d: d["comuna"]),
            "fuentes": [cercanos.fuente(f)["fuente"] for f in FUENTES if cercanos.fuente(f)["fuente"]]}


def texto_comuna(nombre: str) -> tuple[str, str] | None:
    """La frase citable del índice para una comuna y lo que le falta (vacío si está todo)."""
    r = de_comuna(nombre)
    if not r or r["puntaje"] is None:
        return None
    dims = sorted(r["dimensiones"].items(), key=lambda kv: -kv[1])
    mejor, peor = dims[0], dims[-1]
    texto = (f"En el índice comparativo de comunas (bases oficiales: Censo 2024, CEAD, RETC, SINIM, MINSAL y "
             f"MINEDUC), {nombre} obtiene {r['puntaje']:.0f} de 100 y queda en el lugar {r['lugar']} de {r['de']} "
             f"comunas. Su mejor dimensión es {DIMENSIONES[mejor[0]].lower()} (percentil {mejor[1]:.0f}) y la más "
             f"débil, {DIMENSIONES[peor[0]].lower()} (percentil {peor[1]:.0f}).").replace(".0 de", " de")
    falta = ""
    if r["faltan"]:
        falta = "Sin dato en: " + "; ".join(r["faltan"]) + "."
    return texto, falta
