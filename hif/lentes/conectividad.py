"""Internet fija en el hogar (SUBTEL, #99): conexiones fijas residenciales por comuna y proveedores de la región.

Fuente: «Series de conexiones de internet fija» (XLSX) de SUBTEL,
https://www.subtel.gob.cl/estudios-y-estadisticas/internet/

- Hoja 7.11.1 CO_FIJAS_RES_COMUNA: conexiones fijas **residenciales** por comuna y mes (dato ✔ por comuna).
- Hoja 7.11 CO_FIJAS_COMUNA: el total de conexiones fijas (residenciales y comerciales) por comuna y mes.
- Hoja 7.7.1 CO_TEC_RG_EMP_FIJAS: conexiones por tecnología y empresa, **solo por región** (≈ para una comuna:
  «proveedores con presencia en la región»).

SUBTEL mide conexiones fijas de internet, no «wifi»: el texto dice «internet fija en el hogar». Para saber qué
empresas llegan a una dirección exacta está el Registro Nacional de Conectividad (rnc.subtel.gob.cl), que tiene
captcha: solo se enlaza, no se automatiza.

El .xlsx se lee con `censo.hojas` (zip + XML, sin dependencias nuevas).
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from hif.http import USER_AGENT
from hif.lentes.censo import hojas
from hif.lentes.sma import normalizar

PAGINA = "https://www.subtel.gob.cl/estudios-y-estadisticas/internet/"
URL = ("https://www.subtel.gob.cl/wp-content/uploads/2026/12/"
       "1_SERIES_CONEXIONES_INTERNET_FIJA_SEP26_091126.xlsx")
FUENTE = f"SUBTEL · Series de conexiones de internet fija ({PAGINA})"
RESPONSABLE = "Subsecretaría de Telecomunicaciones (SUBTEL)"
RNC = "https://rnc.subtel.gob.cl"
HOJA_RES, HOJA_TOTAL, HOJA_EMPRESAS = "7.11.1", "7.11.", "7.7.1"
MESES = {"Ene": 1, "Feb": 2, "Mar": 3, "Abr": 4, "May": 5, "Jun": 6, "Jul": 7, "Ago": 8, "Sep": 9, "Oct": 10,
         "Nov": 11, "Dic": 12}
NOMBRE_MES = {v: k for k, v in MESES.items()}
CAIDA_SOSPECHOSA = 0.5  # un mes que pierde más de la mitad de las conexiones del anterior es un error de declaración
TECNOLOGIA = {"Conexiones ADSL": "ADSL (cobre)", "Conexiones por HFC (Cable Modem)": "Cable (HFC)",
              "Conexiones WIMAX": "WiMAX", "Conexiones FTTX (Fibra Optica)": "Fibra óptica",
              "Otras Conexiones Alámbricas": "Otras alámbricas", "Otras Conexiones Inalámbricas": "Inalámbrica fija",
              "Conexiones Satelitales": "Satelital"}


def descargar(directorio: Path, url: str = URL) -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    ruta = directorio / url.rsplit("/", 1)[-1]
    if not ruta.exists() or ruta.stat().st_size == 0:
        r = httpx.get(url, headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=120)
        r.raise_for_status()
        ruta.write_bytes(r.content)
    return ruta


def _hoja(libro: dict[str, list[list]], prefijo: str) -> list[list]:
    return next(f for n, f in libro.items() if n.startswith(prefijo))


def _celda(fila: list, i: int) -> Any:
    return fila[i] if i < len(fila) else None


def _texto(v: Any) -> str:
    return str(v or "").strip()


# ---------- series por comuna (7.11 y 7.11.1) ----------

def series_comunales(filas: list[list]) -> dict[str, dict[str, Any]]:
    """{comuna normalizada: {comuna, region (código SUBTEL), serie [(«2026-09», n), …]}}.

    La fila de años trae el año solo en el primer mes de cada uno: se arrastra hacia la derecha.
    """
    i_mes = next(i for i, f in enumerate(filas[:20]) if _texto(_celda(f, 2)) == "Comuna")
    años, meses = filas[i_mes - 1], filas[i_mes]
    columnas, año = [], None
    for c in range(3, len(meses)):
        if isinstance(_celda(años, c), float):
            año = int(años[c])
        if año and _texto(meses[c]) in MESES:
            columnas.append((c, f"{año}-{MESES[_texto(meses[c])]:02d}"))
    salida, region = {}, None
    for f in filas[i_mes + 1:]:
        if isinstance(_celda(f, 1), float):
            region = int(f[1])
        nombre = _texto(_celda(f, 2))
        if not nombre or nombre.startswith("Total"):
            continue
        serie = [(mes, int(f[c])) for c, mes in columnas if isinstance(_celda(f, c), float)]
        salida[normalizar(nombre)] = {"comuna": nombre, "region": region, "serie": serie}
    return salida


def ultimo_confiable(serie: list[tuple[str, int]]) -> tuple[tuple[str, int] | None, str]:
    """El último mes de la serie y, si cae de golpe respecto del anterior, el anterior con la advertencia."""
    if not serie:
        return None, ""
    if len(serie) >= 2:
        (mes_a, a), (mes_b, b) = serie[-2], serie[-1]
        if a and b < a * (1 - CAIDA_SOSPECHOSA):
            return serie[-2], (f"{mes_texto(mes_b).capitalize()} informa {_miles(b)} conexiones, una caída de "
                               f"{round(100 * (a - b) / a)} % en un mes que parece un error de declaración: se usa "
                               f"{mes_texto(mes_a)}.")
    return serie[-1], ""


def mes_texto(mes: str) -> str:
    """«2026-09» ▶ «septiembre de 2026»."""
    nombres = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
               "noviembre", "diciembre")
    año, m = mes.split("-")
    return f"{nombres[int(m) - 1]} de {año}"


# ---------- tecnología y empresa por región (7.7.1) ----------

def empresas_por_region(filas: list[list]) -> dict[int, dict[str, Any]]:
    """{código de región: {total, tecnologias {nombre: n}, empresas {nombre: {total, tecnologias}}}}."""
    i_emp = next(i for i, f in enumerate(filas[:20]) if _texto(_celda(f, 2)) == "Región")
    grupos, empresas = filas[i_emp - 1], filas[i_emp]
    tec_de, tec = {}, None
    for c in range(3, len(empresas)):
        if _texto(_celda(grupos, c)):
            tec = TECNOLOGIA.get(_texto(grupos[c]), _texto(grupos[c]))
        tec_de[c] = tec
    salida: dict[int, dict[str, Any]] = {}
    for f in filas[i_emp + 1:]:
        if not isinstance(_celda(f, 2), float):
            break
        r = {"total": 0, "tecnologias": {}, "empresas": {}}
        for c in range(3, len(empresas)):
            nombre, v = _texto(empresas[c]), _celda(f, c)
            if not nombre or not isinstance(v, float) or not v:
                continue
            if nombre == "Total Conexiones":
                r["total"] = int(v)
            elif nombre.startswith("Total"):
                continue
            elif tec_de.get(c):
                e = r["empresas"].setdefault(nombre, {"total": 0, "tecnologias": {}})
                e["total"] += int(v)
                e["tecnologias"][tec_de[c]] = e["tecnologias"].get(tec_de[c], 0) + int(v)
                r["tecnologias"][tec_de[c]] = r["tecnologias"].get(tec_de[c], 0) + int(v)
        r["total"] = r["total"] or sum(r["tecnologias"].values())
        salida[int(f[2])] = r
    return salida


def periodo_empresas(filas: list[list]) -> str:
    """«SEPTIEMBRE 2026» del título de la hoja ▶ «2026-09»."""
    titulo = next((_texto(_celda(f, 1)) for f in filas[:5] if " - " in _texto(_celda(f, 1))), "")
    partes = titulo.rsplit(" - ", 1)[-1].split()
    largos = {n.upper(): k for k, n in enumerate(("ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO",
                                                   "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"), 1)}
    if len(partes) == 2 and partes[0].upper() in largos and partes[1].isdigit():
        return f"{partes[1]}-{largos[partes[0].upper()]:02d}"
    return ""


# ---------- lo que se guarda ----------

def leer(ruta: Path) -> dict[str, Any]:
    """Las tres hojas que se usan, ya interpretadas."""
    libro = hojas(ruta)
    empresas = _hoja(libro, HOJA_EMPRESAS)
    return {"residenciales": series_comunales(_hoja(libro, HOJA_RES)),
            "totales": series_comunales(_hoja(libro, HOJA_TOTAL)),
            "regiones": empresas_por_region(empresas), "periodo_empresas": periodo_empresas(empresas)}


def proveedores(region: dict[str, Any], n: int = 6) -> list[dict[str, Any]]:
    """Las `n` empresas con más conexiones fijas en la región, con su participación y sus tecnologías."""
    total = region.get("total") or 1
    filas = sorted(region.get("empresas", {}).items(), key=lambda kv: -kv[1]["total"])[:n]
    return [{"empresa": nombre, "conexiones": e["total"], "pct_region": round(100 * e["total"] / total, 1),
             "tecnologias": [t for t, _ in sorted(e["tecnologias"].items(), key=lambda kv: -kv[1])]}
            for nombre, e in filas]


def comuna(datos: dict[str, Any], nombre: str, *, region_nombre: str = "", meses: int = 13) -> dict[str, Any] | None:
    """Lo de una comuna: conexiones residenciales y totales del último mes confiable, la serie del último año y los
    proveedores con presencia en su región."""
    k = normalizar(nombre)
    res = datos["residenciales"].get(k)
    if not res:
        return None
    (mes, n), advertencia = ultimo_confiable(res["serie"])
    tot = dict((datos["totales"].get(k) or {}).get("serie") or [])
    region = datos["regiones"].get(res["region"]) or {}
    salida = {
        "comuna": res["comuna"], "region_subtel": res["region"], "region": region_nombre,
        "mes": mes, "residenciales": n, "totales": tot.get(mes), "advertencia": advertencia,
        "residenciales_hace_un_ano": dict(res["serie"]).get(f"{int(mes[:4]) - 1}{mes[4:]}"),
        "serie_residenciales": [{"mes": m, "conexiones": v} for m, v in res["serie"][-meses:]],
        "proveedores_region": proveedores(region),
        "tecnologias_region": {t: round(100 * v / (region.get("total") or 1), 1)
                               for t, v in sorted(region.get("tecnologias", {}).items(), key=lambda kv: -kv[1])},
        "periodo_proveedores": datos.get("periodo_empresas") or "",
        "rnc": RNC, "leido": date.today().isoformat(),
    }
    return salida


def resumen(c: dict[str, Any]) -> dict[str, Any]:
    """Lo que usa el chat (resumen.json["conectividad"])."""
    return {k: c.get(k) for k in ("mes", "residenciales", "totales", "residenciales_hace_un_ano", "region", "periodo_proveedores", "advertencia")} | {
        "proveedores_region": [{k: p[k] for k in ("empresa", "pct_region", "tecnologias")}
                               for p in c.get("proveedores_region") or []]}


FUENTE_ID, ARCHIVO = "subtel_internet_fija", "conectividad.json"
CERTEZA = "✔ conexiones de la comuna; ≈ proveedores (dato regional)"


def escribir(destino: Path, c: dict[str, Any], leido: str = "") -> dict[str, Any]:
    """conectividad.json + resumen.json["conectividad"] + la fuente en fuentes.json (con fecha de corte y certeza)."""
    from hif.lentes import precarga
    # la fecha de lectura se guarda con el dato: sin eso, `reaplicar` la perdía y ponía la de hoy
    leido = leido or c.get("leido") or date.today().isoformat()
    c = {**c, "leido": leido}
    r = resumen(c)
    precarga.agregar(destino, FUENTE_ID, FUENTE, ARCHIVO, c, "conectividad", r,
                     {"comuna": c["comuna"], "proveedores_region": len(c.get("proveedores_region") or [])})
    ruta = destino / "fuentes.json"
    fuentes = json.loads(ruta.read_text(encoding="utf-8"))
    for f in fuentes:
        if f["id"] == FUENTE_ID:
            f.update({"url": URL, "fecha_corte": f"{c['mes']}-01", "leido": leido, "certeza": CERTEZA})
    ruta.write_text(json.dumps(fuentes, ensure_ascii=False, indent=1), encoding="utf-8")
    return r


def reaplicar(destino: Path) -> dict[str, Any] | None:
    """Vuelve a sumar lo ya precargado (sin red) después de que precargar_lente.py regenera resumen y fuentes."""
    ruta = destino / ARCHIVO
    if not ruta.is_file():
        return None
    c = json.loads(ruta.read_text(encoding="utf-8"))
    return escribir(destino, c, c.get("leido") or "")


# ---------- lectura para el agente (sin red) ----------

def de_comuna(nombre: str) -> dict[str, Any] | None:
    """Lo precargado de una comuna: la tabla nacional (data/nacional/internet_fija_comunas.csv) si está en esta
    máquina; si no, la lente que la tenga (data/lentes/<slug>/conectividad.json, que sí va en el repo)."""
    from hif.zona import cercanos
    if f := cercanos.de_comuna("internet_fija_comunas", nombre):
        entero = lambda v: int(float(v)) if v not in (None, "") else None  # noqa: E731
        return {"comuna": f["comuna"], "region": f["region"], "mes": f["mes"],
                "residenciales": entero(f["residenciales"]), "totales": entero(f["totales"]),
                "residenciales_hace_un_ano": entero(f["residenciales_hace_un_ano"]),
                "advertencia": f.get("advertencia") or "", "periodo_proveedores": f.get("periodo_proveedores") or "",
                "proveedores_region": json.loads(f.get("proveedores_region") or "[]"),
                "tecnologias_region": json.loads(f.get("tecnologias_region") or "{}"),
                "fecha_fuente": cercanos.fuente("internet_fija_comunas")["fecha"]}
    lentes = Path(__file__).resolve().parents[2] / "data" / "lentes"
    k = cercanos.clave(nombre)
    for ruta in sorted(lentes.glob(f"*/{ARCHIVO}")):
        c = json.loads(ruta.read_text(encoding="utf-8"))
        if cercanos.clave(c.get("comuna", "")) == k:
            return c | {"fecha_fuente": f"{c['mes']}-01"}
    return None


# ---------- frases (las mismas en la ficha del chat, la del agente y el tablero) ----------

def _miles(n: int | float | None) -> str:
    return f"{n:,.0f}".replace(",", ".") if n is not None else "?"


def frase_conexiones(c: dict[str, Any]) -> str:
    texto = (f"En {c['comuna']} hay {_miles(c['residenciales'])} conexiones de internet fija en el hogar "
             f"({mes_texto(c['mes'])})")
    antes = c.get("residenciales_hace_un_ano")
    if antes:
        cambio = round(100 * (c["residenciales"] - antes) / antes)
        texto += f"; hace un año eran {_miles(antes)} ({'+' if cambio >= 0 else ''}{cambio} %)"
    return texto + "."


def frase_proveedores(c: dict[str, Any]) -> str:
    provs = c.get("proveedores_region") or []
    if not provs:
        return ""
    lista = ", ".join(f"{p['empresa']} ({p['pct_region']:.0f} %)" for p in provs)
    region = c.get("region") or ""
    donde = ("la Región Metropolitana" if region.startswith("Metropolitana") else
             f"la región de {region}" if region else "la región")
    return (f"Proveedores con presencia en {donde}, por participación en las conexiones fijas: {lista}. Es un dato "
            f"regional: no asegura que cada empresa llegue a esta comuna. Consulta tu dirección en SUBTEL ({RNC}).")
