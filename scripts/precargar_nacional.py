"""Precarga nacional del «peritaje ciudadano»: lo que la búsqueda lee de archivos porque la fuente oficial no tiene
un servicio que se pueda consultar por coordenadas.

    python scripts/precargar_nacional.py todo
    python scripts/precargar_nacional.py salud escuelas carabineros
    python scripts/precargar_nacional.py escuelas --desde Directorio_Oficial_EE_2026.csv

Escribe en data/nacional/:

- salud.csv: establecimientos de salud vigentes del MINSAL (hospitales, clínicas, atención primaria y urgencias).
- escuelas.csv: Directorio Oficial de Establecimientos Educacionales del MINEDUC (los que funcionan, con matrícula).
- carabineros.csv: cuarteles de Carabineros de Chile (comisarías, subcomisarías, tenencias y retenes).
- emisiones_retc.csv: emisiones al aire de fuentes puntuales declaradas al RETC (MMA), sumadas por establecimiento.
- censo2024_comunas.csv: Censo 2024 (INE) por comuna: origen del agua, alcantarillado, internet y calefacción a leña.
- delitos_comunas.csv: tasa de casos policiales por 100 mil habitantes (CEAD, Ministerio de Seguridad Pública).
- icvu_comunas.csv: nivel del Índice de Calidad de Vida Urbana 2015 y 2025 (CChC e Instituto de Estudios Urbanos UC).
- areas_verdes_comunas.csv: m² de áreas verdes con mantenimiento por habitante (SINIM, SUBDERE, y Censo 2024).
- poblacion_comunas.csv: población censada por comuna (Censo 2024).
- poblacion_edad_escolar.csv: población de 5 a 17 años por comuna (Censo 2024, estimada desde los grupos de 5 años),
  para la matrícula escolar del índice comparativo.
- internet_fija_comunas.csv: conexiones de internet fija residenciales por comuna (SUBTEL) y los proveedores con
  presencia en la región (participación regional por empresa: SUBTEL no publica empresas por comuna).
- luminica_comunas.csv: comunas declaradas Áreas Astronómicas (D.S. 2/2023 MINCIENCIA), con la exigencia más
  estricta de la norma lumínica (D.S. 1/2022 MMA).
- aerodromos.csv: aeródromos y helipuertos vigentes del AIP Chile (DGAC), con su uso y sin observaciones (ni
  administrador ni teléfonos). Ver hif/lentes/aip.py.
- aerovias.csv: los puntos, en orden, de cada ruta aérea ATS (aerovía) del AIP Chile (DGAC).
- pistas.csv: las pistas de esos aeródromos en OpenStreetMap (sus dos extremos), para dibujar la zona donde la DAN 151
  prohíbe volar drones. Va después de aerodromos (ver hif/lentes/pistas.py).
- mineria_instalaciones.csv, mineria_pasivos.csv y sigex_proyectos.csv: instalaciones mineras, pasivos ambientales
  mineros y proyectos de exploración (SIGEX) de Sernageomin, sin RUT y con el titular solo si es una persona
  jurídica (ver hif/lentes/sernageomin.py).
- fuentes.json: de dónde salió cada archivo (url, fecha de descarga, responsable, filas y notas).

Sin dependencias nuevas: los XLSX se leen con zipfile + xml y el RAR del MINEDUC se abre con `bsdtar` (viene con
macOS) o `unrar`. Si una fuente no se puede automatizar, `--desde ARCHIVO` usa una copia descargada a mano.
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import zlib
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
DESTINO = RAIZ / "data" / "nacional"
sys.stdout.reconfigure(encoding="utf-8")
UA = {"User-Agent": "hif-zona-prototipo/0.1"}
HOY = date.today().isoformat()

SALUD_URL = "https://geoportal.cl/minsal/catalog/download/b3098cf8-6b33-3552-a027-c7602f460cd8"
SALUD_FICHA = "https://geoportal.cl/geoportal/catalog/37171/Establecimientos%20de%20salud%20de%20Chile%20Febrero%202026"
ESCUELAS_PAGINA = "https://datosabiertos.mineduc.cl/directorio-de-establecimientos-educacionales/"
CARABINEROS_URL = ("https://services6.arcgis.com/LCdFQd7nnAn5xeUA/arcgis/rest/services/Cuarteles_Carabineros/"
                   "FeatureServer/0")
CARABINEROS_FICHA = "https://datospararesiliencia.cl/dataset.xhtml?persistentId=doi:10.71578/17RN7A"
RETC_URL = ("https://datosretc.mma.gob.cl/dataset/2733b0f0-428a-4594-afeb-17780c8d47c1/resource/"
            "f6f9d482-b915-4c02-be64-056ab6e17a81/download/ckan_fp_2025_da.xlsx")
RETC_FICHA = "https://datosretc.mma.gob.cl/dataset/emisiones-al-aire-de-fuente-puntuales"
CENSO = "https://censo2024.ine.gob.cl/wp-content/uploads/2025/05/"
CENSO_PAGINA = "https://censo2024.ine.gob.cl/estadisticas/"
CEAD_PAGINA = "https://cead.minsegpublica.gob.cl/estadisticas-delictuales/"
CEAD_DATOS = "https://cead.minsegpublica.gob.cl/wp-content/themes/gobcl-wp-master/data/get_estadisticas_delictuales.php"
ICVU_URL = "https://estudiosurbanos.uc.cl/wp-content/uploads/2026/04/20260423-ICVU-2015_2025-1.pdf"
LUMINICA_PAGINA = "https://luminica.mma.gob.cl/areas-de-proteccion-especial/"


# ---------- utilidades ----------

def clave(texto: str) -> str:
    """La misma clave de comuna que usa la búsqueda: «Estación Central» ▶ «estacion-central», y los nombres que el
    CEAD o el INE escriben distinto (Paiguano/Paihuano, La Calera/Calera) quedan iguales."""
    from hif.zona.cercanos import clave as clave_comuna
    return clave_comuna(texto)


def bajar(url: str, **kw) -> bytes:
    r = httpx.get(url, headers=UA, timeout=kw.pop("timeout", 180), follow_redirects=True, **kw)
    r.raise_for_status()
    return r.content


def escribir(nombre: str, filas: list[dict], fuente: dict) -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    ruta = DESTINO / f"{nombre}.csv"
    with ruta.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    registro = DESTINO / "fuentes.json"
    todas = json.loads(registro.read_text(encoding="utf-8")) if registro.is_file() else {}
    todas[nombre] = {**fuente, "archivo": f"data/nacional/{nombre}.csv", "filas": len(filas), "descargado": HOY}
    registro.write_text(json.dumps(todas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"✔ {ruta.relative_to(RAIZ)}: {len(filas)} filas")


def numero(texto: str | None) -> float:
    try:
        return float(str(texto or "0").strip().replace(",", "."))
    except ValueError:
        return 0.0


# XLSX mínimo con la biblioteca estándar

_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def _columna(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def hojas_xlsx(datos: bytes | Path) -> tuple[zipfile.ZipFile, dict[str, str]]:
    z = zipfile.ZipFile(io.BytesIO(datos) if isinstance(datos, bytes) else datos)
    libro = ET.fromstring(z.read("xl/workbook.xml"))
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    return z, {s.get("name"): "xl/" + rels[s.get(_REL)].lstrip("/").removeprefix("xl/")
               for s in libro.find("m:sheets", _NS)}


def filas_xlsx(z: zipfile.ZipFile, hoja: str) -> Iterator[list[str]]:
    compartidos = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", _NS):
            compartidos.append("".join(t.text or "" for t in si.iter(f"{{{_NS['m']}}}t")))
    with z.open(hoja) as f:
        for _, el in ET.iterparse(f):
            if not el.tag.endswith("}row"):
                continue
            fila: dict[int, str] = {}
            for c in el.findall("m:c", _NS):
                v, t = c.find("m:v", _NS), c.get("t")
                if t == "inlineStr":
                    fila[_columna(c.get("r"))] = "".join(x.text or "" for x in c.iter(f"{{{_NS['m']}}}t"))
                elif v is not None:
                    fila[_columna(c.get("r"))] = compartidos[int(v.text)] if t == "s" else v.text
            yield [fila.get(i, "") for i in range(max(fila) + 1)] if fila else []
            el.clear()


# ---------- salud (MINSAL) ----------

def _categoria_salud(tipo: str) -> str:
    t = tipo.lower()
    if t.startswith("hospital"):
        return "hospital"
    if t.startswith("clínica") and "dental" not in t:
        return "clinica"
    if any(x in t for x in ("(sapu)", "(sar)", "(sur)")):
        return "urgencia"
    if any(x in t for x in ("cesfam", "cecosf", "(psr)", "consultorio general", "centro de salud público")):
        return "aps"
    return ""


def salud(desde: Path | None) -> None:
    datos = json.loads(desde.read_bytes() if desde else bajar(SALUD_URL))
    filas = []
    for f in datos["features"]:
        p = f["properties"]
        categoria = _categoria_salud(p.get("tipo") or "")
        if not categoria or not str(p.get("estado") or "").startswith("Vigente"):
            continue
        lon, lat = (f.get("geometry") or {}).get("coordinates") or (p.get("longitud"), p.get("latitud"))
        if not lat or not lon:
            continue
        filas.append({
            "codigo": str(p.get("cod_vig") or "").removesuffix(".0"), "nombre": p.get("nombre") or "",
            "tipo": p.get("tipo") or "", "categoria": categoria, "prestador": p.get("prestador") or "",
            "urgencia": p.get("urgencia") or "", "tipo_urgencia": p.get("tipo_urge") or "",
            "direccion": " ".join(str(x) for x in (p.get("direccion"), str(p.get("numero") or "").removesuffix(".0"))
                                  if x and x != "None").strip(),
            "comuna": p.get("nom_comuna") or p.get("nom_com") or "", "cut": p.get("cut_comuna") or "",
            "lat": round(float(lat), 6), "lon": round(float(lon), 6)})
    escribir("salud", filas, {
        "fuente": "MINSAL · Establecimientos de salud de Chile (febrero 2026)", "url": SALUD_FICHA,
        "responsable": "Ministerio de Salud (DEIS)", "fecha": "2026-02-12",
        "nota": "Solo hospitales, clínicas, atención primaria (CESFAM, CECOSF, postas) y urgencias (SAPU, SAR, SUR) "
                "vigentes."})


# ---------- escuelas (MINEDUC) ----------

NIVELES = (("MAT_ENS_1", "parvularia"), ("MAT_ENS_2", "básica"), ("MAT_ENS_5", "media científico-humanista"),
           ("MAT_ENS_7", "media técnico-profesional"), ("MAT_ENS_4", "especial"))
DEPENDENCIA = {"1": "municipal", "2": "particular subvencionado", "3": "particular pagado",
               "4": "administración delegada", "5": "Servicio Local de Educación Pública"}


def _abridor_rar() -> tuple[str, bool] | None:
    """Programa para abrir el RAR del MINEDUC y si es bsdtar: bsdtar, unrar o el tar de Windows 10+, que es bsdtar
    (libarchive) y abre RAR. El tar de GNU (Git Bash, Linux) no sirve."""
    if h := shutil.which("bsdtar"):
        return h, True
    if h := shutil.which("unrar"):
        return h, False
    candidatos = [shutil.which("tar"), str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "tar.exe")]
    for tar in filter(None, candidatos):
        try:
            version = subprocess.run([tar, "--version"], capture_output=True, text=True, timeout=10).stdout
        except OSError:
            continue
        if "bsdtar" in version:
            return tar, True
    return None


def _directorio_csv(desde: Path | None) -> tuple[str, str]:
    """El CSV del Directorio Oficial: el archivo dado, o el RAR más reciente de la página del MINEDUC."""
    if desde:
        return desde.read_text(encoding="utf-8-sig", errors="replace"), desde.name
    pagina = bajar(ESCUELAS_PAGINA).decode("utf-8", "replace")
    rars = sorted(set(re.findall(r'href="([^"]+Directorio[^"]+\.rar)"', pagina, re.I)),
                  key=lambda u: re.findall(r"(20\d\d)", u)[-1] if re.findall(r"(20\d\d)", u) else "")
    url = rars[-1]
    abridor = _abridor_rar()
    if not abridor:
        raise SystemExit("Falta bsdtar o unrar para abrir el RAR del MINEDUC: descárgalo y usa --desde archivo.csv")
    herramienta, es_bsdtar = abridor
    with tempfile.TemporaryDirectory() as tmp:
        rar = Path(tmp) / "directorio.rar"
        rar.write_bytes(bajar(url))
        orden = [herramienta, "-xf", str(rar)] if es_bsdtar else [herramienta, "x", str(rar)]
        subprocess.run(orden, cwd=tmp, check=True, capture_output=True)
        csvs = sorted(Path(tmp).glob("*.csv"))
        return csvs[0].read_text(encoding="utf-8-sig", errors="replace"), url


def escuelas(desde: Path | None) -> None:
    texto, origen = _directorio_csv(desde)
    filas = []
    ano = ""
    for r in csv.DictReader(io.StringIO(texto), delimiter=";"):
        if r.get("ESTADO_ESTAB") != "1" or r.get("MATRICULA") != "1":
            continue
        lat, lon = numero(r.get("LATITUD")), numero(r.get("LONGITUD"))
        if not lat or not lon:
            continue
        ano = r.get("AGNO") or ano
        niveles = [n for col, n in NIVELES if numero(r.get(col)) > 0]
        filas.append({
            "rbd": r["RBD"], "nombre": " ".join((r.get("NOM_RBD") or "").split()).title(),
            "dependencia": DEPENDENCIA.get(r.get("COD_DEPE2", ""), ""), "rural": r.get("RURAL_RBD") == "1",
            "niveles": "|".join(niveles), "matricula": int(numero(r.get("MAT_TOTAL"))),
            "pago_mensual": (r.get("PAGO_MENSUAL") or "").strip().lower(),
            "comuna": (r.get("NOM_COM_RBD") or "").title(), "cut": r.get("COD_COM_RBD") or "",
            "lat": round(lat, 6), "lon": round(lon, 6)})
    escribir("escuelas", filas, {
        "fuente": f"MINEDUC · Directorio Oficial de Establecimientos Educacionales {ano}", "url": ESCUELAS_PAGINA,
        "responsable": "Ministerio de Educación (Centro de Estudios)", "fecha": f"{ano}-04-30" if ano else HOY,
        "origen": origen,
        "nota": "Establecimientos funcionando y con matrícula al 30 de abril. La categoría de desempeño vigente se "
                "consulta por RBD en agenciaeducacion.cl/categoria_desempeno: su base pública descargable llega a 2019."})


# ---------- Carabineros ----------

def _nombre_cuartel(nombre) -> str:
    """«4TA. COM. CALBUCO» ▶ «4ta. Comisaría Calbuco»; «RETEN LAS VENTANAS» ▶ «Retén Las Ventanas»."""
    t = " ".join(str(nombre or "").split()).title()
    t = re.sub(r"\b(\d+)([A-Za-z]+)", lambda m: m.group(1) + m.group(2).lower(), t)
    for corto, largo in (("Com.", "Comisaría"), ("Subcom.", "Subcomisaría"), ("Tcia.", "Tenencia"),
                         ("Reten", "Retén"), ("Comisaria", "Comisaría"), ("Subcomisaria", "Subcomisaría")):
        t = re.sub(rf"\b{re.escape(corto)}(?=\s|$)", largo, t)
    return t


def carabineros(desde: Path | None) -> None:
    if desde:
        atributos = [f["attributes"] for f in json.loads(desde.read_text(encoding="utf-8"))["features"]]
    else:
        r = httpx.get(f"{CARABINEROS_URL}/query", params={"where": "1=1", "outFields": "*", "returnGeometry": "false",
                                                          "f": "json", "resultRecordCount": 5000},
                      headers=UA, timeout=120)
        atributos = [f["attributes"] for f in r.json()["features"]]
    filas = [{"nombre": _nombre_cuartel(a.get("nombre")), "tipo": str(a.get("tipo") or "").lower(),
              "comuna": a.get("comuna") or "", "cut": a.get("cut_com") or "",
              "lat": round(float(a["lat"]), 6), "lon": round(float(a["lon"]), 6)}
             for a in atributos
             if a.get("lat") and a.get("lon") and str(a.get("tipo") or "").upper() not in ("ZONA", "PREFECTURA")]
    escribir("carabineros", filas, {
        "fuente": "Carabineros de Chile · Cuarteles de Carabineros", "url": CARABINEROS_FICHA,
        "responsable": "Carabineros de Chile", "fecha": "2024-10-08",
        "nota": "Capa oficial de Carabineros (comisarías, subcomisarías, tenencias y retenes), leída de una copia "
                "publicada en ArcGIS por terceros: la ubicación es aproximada."})


# ---------- emisiones RETC (MMA) ----------

CONTAMINANTES = {"PM10, primary": "mp10_t", "PM2.5, primary": "mp25_t", "Nitrogen oxides (NOx)": "nox_t",
                 "Sulfur dioxide": "so2_t", "Carbon dioxide": "co2_t", "Arsenic": "arsenico_t",
                 "Mercury": "mercurio_t", "Lead": "plomo_t"}


def retc(desde: Path | None) -> None:
    z, hojas = hojas_xlsx(desde if desde else bajar(RETC_URL, timeout=600))
    hoja = hojas.get("Data") or list(hojas.values())[-1]
    cabecera: list[str] | None = None
    por: dict[str, dict] = {}
    ano = ""
    for fila in filas_xlsx(z, hoja):
        if cabecera is None:
            cabecera = fila
            continue
        r = dict(zip(cabecera, fila))
        col = CONTAMINANTES.get(r.get("contaminante", ""))
        if not col or not r.get("latitud") or not r.get("longitud") or "PRUEBA" in (r.get("nombre_establecimiento") or "").upper():
            continue
        ano = r.get("año") or ano
        e = por.setdefault(r["id_vu"], {
            "id_vu": r["id_vu"], "establecimiento": " ".join((r.get("nombre_establecimiento") or "").split()),
            "razon_social": r.get("razon_social") or "", "rubro": r.get("rubro") or "", "comuna": r.get("comuna") or "",
            "cut": r.get("codigo_unico_territorial") or "", "lat": round(numero(r["latitud"]), 6),
            "lon": round(numero(r["longitud"]), 6), "ano": r.get("año") or "", **{c: 0.0 for c in CONTAMINANTES.values()}})
        e[col] += numero(r.get("emision_retc") or r.get("emision_total"))
    filas = []
    for e in por.values():
        if not any(e[c] for c in ("mp10_t", "mp25_t", "nox_t", "so2_t")):
            continue
        filas.append({k: (round(v, 4) if isinstance(v, float) and k not in ("lat", "lon") else v) for k, v in e.items()})
    filas.sort(key=lambda e: -(e["mp25_t"] + e["nox_t"] + e["so2_t"]))
    escribir("emisiones_retc", filas, {
        "fuente": f"RETC (MMA) · Emisiones al aire de fuentes puntuales {ano}", "url": RETC_FICHA,
        "responsable": "Ministerio del Medio Ambiente (RETC)", "fecha": f"{ano}-12-31" if ano else HOY,
        "nota": "Toneladas por año declaradas por cada establecimiento (columna emision_retc, validada por el MMA). "
                "Son estimaciones declaradas, no mediciones de lo que se respira."})


# ---------- Censo 2024 (INE) ----------

def _tabla_comunal(z: zipfile.ZipFile, ruta: str) -> tuple[list[str], list[list[str]]]:
    cabecera, filas = None, []
    for f in filas_xlsx(z, ruta):
        if cabecera is None:
            if f and f[0] == "Código región":
                cabecera = f
            continue
        if f and f[0] and f[0].isdigit() and len(f) > 6 and f[4] not in ("0", ""):
            filas.append(f)
    return cabecera or [], filas


def censo(desde: Path | None) -> None:
    v4 = bajar(CENSO + "V4_Servicios_basicos_de_la_vivienda.xlsx")
    h1 = bajar(CENSO + "H1_Servicios-basicos-hogar-y-tenencia-vivienda.xlsx")
    zv, hv = hojas_xlsx(v4)
    zh, hh = hojas_xlsx(h1)
    comunas: dict[str, dict] = {}

    def base(f: list[str]) -> dict:
        return comunas.setdefault(f[4], {"cut": f[4], "comuna": f[5], "region": f[1]})

    _, agua = _tabla_comunal(zv, hv["2"])
    for f in agua:
        c = base(f)
        c.update(viviendas=int(numero(f[6])), agua_red=int(numero(f[7])), agua_pozo=int(numero(f[8])),
                 agua_camion=int(numero(f[9])), agua_rio=int(numero(f[10])))
    _, higienico = _tabla_comunal(zv, hv["6"])
    for f in higienico:
        c = base(f)
        n = [int(numero(x)) for x in f[7:17]]
        c.update(sh_alcantarillado=n[0] + n[1], sh_fosa=n[2], sh_pozo_negro=n[3],
                 sh_otro=n[4] + n[5] + n[6] + n[7], sh_ninguno=n[8])
    _, calefaccion = _tabla_comunal(zh, hh["4"])
    for f in calefaccion:
        c = base(f)
        c.update(hogares=int(numero(f[6])), calef_lena=int(numero(f[9])))
    _, equipos = _tabla_comunal(zh, hh["6"])
    for f in equipos:  # dos filas por comuna: «Sí» y «No»
        c = base(f)
        if f[6] == "Sí":
            c.update(internet_fija=int(numero(f[10])), internet_movil=int(numero(f[11])),
                     internet_satelital=int(numero(f[12])))
        elif f[6] == "No":
            c.update(internet_fija_no=int(numero(f[10])))
    filas = sorted(comunas.values(), key=lambda c: int(c["cut"]))
    columnas = ["cut", "comuna", "region", "viviendas", "agua_red", "agua_pozo", "agua_camion", "agua_rio",
                "sh_alcantarillado", "sh_fosa", "sh_pozo_negro", "sh_otro", "sh_ninguno", "hogares", "calef_lena",
                "internet_fija", "internet_fija_no", "internet_movil", "internet_satelital"]
    escribir("censo2024_comunas", [{k: c.get(k, "") for k in columnas} for c in filas], {
        "fuente": "INE · Censo de Población y Vivienda 2024", "url": CENSO_PAGINA,
        "responsable": "Instituto Nacional de Estadísticas (INE)", "fecha": "2025-05-30",
        "nota": "Viviendas particulares ocupadas con moradores presentes (agua y servicio higiénico) y hogares "
                "(calefacción e internet), por comuna."})


# ---------- CEAD (casos policiales) ----------

FAMILIAS = {"1": "Delitos contra la vida o integridad de las personas", "2": "Robos violentos",
            "3": "Violencia intrafamiliar", "4": "Delitos asociados a drogas", "5": "Delitos asociados a armas",
            "6": "Delitos contra la propiedad no violentos", "7": "Incivilidades", "99": "Otros delitos o faltas"}
GRUPOS_DELITO = {"total": list(FAMILIAS), "violentos": ["1", "2"], "propiedad": ["6"]}


def _cead(cuts: list[tuple[str, str]], familias: list[str], ano: int) -> dict[str, float]:
    """Tasa por 100 mil habitantes de casos policiales (denuncias + detenciones) de las familias dadas, para las
    comunas de una región. Devuelve {cut: tasa} y además «pais» y «region»."""
    datos = [("medida", "2"), ("tipoVal", "1,2"), ("anio[]", str(ano)), ("seleccion", "1"), ("descarga", "false")]
    for cut, nombre in cuts:
        datos += [("comuna[]", cut), ("comuna_nombres[]", nombre)]
    for fam in familias:
        datos += [("familia[]", fam), ("familia_nombres[]", FAMILIAS[fam])]
    r = httpx.post(CEAD_DATOS, content=urlencode(datos), timeout=180,
                   headers={**UA, "X-Requested-With": "XMLHttpRequest", "Referer": CEAD_PAGINA,
                            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"})
    r.raise_for_status()
    por_nombre = {clave(n): c for c, n in cuts}
    salida: dict[str, float] = {}
    for clase, nombre, valor in re.findall(r'<tr class="formato_(\d)[^"]*"[^>]*>\s*<td[^>]*>([^<]*)</td>.*?'
                                           r'<td[^>]*>([^<]*)</td>', r.text, re.S):
        nombre = html.unescape(nombre).replace(" ", " ").strip()
        tasa = numero(valor.replace(".", "").replace(",", "."))
        if clase == "1":
            salida["pais"] = tasa
        elif clase == "2":
            salida["region"] = tasa  # se consulta una región por vez: hay una sola fila regional
        elif clase == "4" and clave(nombre) in por_nombre:
            salida[por_nombre[clave(nombre)]] = tasa
    return salida


def delitos(desde: Path | None, ano: int) -> None:
    ruta_censo = DESTINO / "censo2024_comunas.csv"
    if not ruta_censo.is_file():
        censo(None)
    with ruta_censo.open(encoding="utf-8") as f:
        comunas = list(csv.DictReader(f))
    por_region: dict[str, list[tuple[str, str]]] = {}
    for c in comunas:
        por_region.setdefault(c["region"], []).append((c["cut"], c["comuna"]))
    tasas: dict[tuple[str, int], dict[str, float]] = {}
    for grupo, familias in GRUPOS_DELITO.items():
        for a in (ano, ano - 1):
            junto: dict[str, float] = {}
            for region, cuts in por_region.items():
                r = _cead(cuts, familias, a)
                junto.update({k: v for k, v in r.items() if k != "region"})
                junto[f"region:{region}"] = r.get("region", "")
                print(f"  CEAD {grupo} {a} · {region}: ok", flush=True)
            tasas[(grupo, a)] = junto
    filas = []
    for c in comunas:
        total = tasas[("total", ano)]
        region = total.get(f"region:{c['region']}", "")
        if c["cut"] not in total:
            continue
        filas.append({"cut": c["cut"], "comuna": c["comuna"], "region": c["region"], "ano": ano,
                      "tasa_total": total.get(c["cut"], ""), "tasa_total_anterior": tasas[("total", ano - 1)].get(c["cut"], ""),
                      "tasa_violentos": tasas[("violentos", ano)].get(c["cut"], ""),
                      "tasa_propiedad": tasas[("propiedad", ano)].get(c["cut"], ""),
                      "tasa_region": region, "tasa_pais": total.get("pais", "")})
    escribir("delitos_comunas", filas, {
        "fuente": f"CEAD · Casos policiales {ano} (Ministerio de Seguridad Pública)", "url": CEAD_PAGINA,
        "responsable": "Centro de Estudios y Análisis del Delito (CEAD), Ministerio de Seguridad Pública",
        "fecha": f"{ano}-12-31",
        "nota": "Tasa de casos policiales (denuncias + detenciones en flagrancia) por 100 mil habitantes. "
                "«Violentos»: delitos contra la vida o integridad y robos violentos; «propiedad»: delitos contra la "
                "propiedad no violentos. No mide victimización: depende de cuánto se denuncia."})


# ---------- ICVU 2025 ----------

NIVELES_ICVU = ("Alto", "Medio alto", "Medio bajo", "Bajo")
NOMBRES_ICVU = {"S. Pedro de la Paz": "San Pedro de la Paz", "P. Aguirre Cerda": "Pedro Aguirre Cerda"}


def _texto_pdf(datos: bytes) -> list[str]:
    """Texto de cada flujo del PDF (sin dependencias: basta para las tablas del informe ICVU)."""
    pos, textos = 0, []
    while (i := datos.find(b"stream", pos)) >= 0:
        j = i + 6 + (2 if datos[i + 6:i + 8] == b"\r\n" else 1)
        k = datos.find(b"endstream", j)
        if k < 0:
            break
        pos = k + 9
        try:
            s = zlib.decompressobj().decompress(datos[j:k])
        except zlib.error:
            continue
        if b"Tj" in s or b"TJ" in s:
            textos.append(b"".join(re.findall(rb"\(((?:\\.|[^\\)])*)\)", s)).decode("latin1", "replace"))
    return textos


def icvu(desde: Path | None) -> None:
    datos = desde.read_bytes() if desde else bajar(ICVU_URL)
    niveles: dict[str, list[str]] = {}
    for t in _texto_pdf(datos):
        if "Mantienen" not in t and "Mejoran" not in t:
            continue
        toks = [x.strip() for x in re.split(r"es-CL|es-ES", t)]
        toks = [x for x in toks if x and x != "="]
        for a, nombre in enumerate(toks):
            if (nombre in NIVELES_ICVU or nombre in ("Mejoran", "Mantienen", "Disminuyen") or len(nombre) > 30
                    or re.search(r"\d|%|ICVU|comunas|nivel|habitantes", nombre, re.I)):
                continue
            siguientes = toks[a + 1:a + 3]
            if len(siguientes) == 2 and all(x in NIVELES_ICVU for x in siguientes):
                niveles.setdefault(NOMBRES_ICVU.get(nombre, nombre), siguientes)
    filas = [{"comuna": c, "nivel_2015": n[0], "nivel_2025": n[1]} for c, n in sorted(niveles.items())]
    if len(filas) < 90:
        raise SystemExit(f"Del informe ICVU solo salieron {len(filas)} comunas (se esperaban 99): revisa el PDF.")
    escribir("icvu_comunas", filas, {
        "fuente": "ICVU 2025 · Índice de Calidad de Vida Urbana (CChC e Instituto de Estudios Urbanos UC)",
        "url": ICVU_URL, "responsable": "Cámara Chilena de la Construcción e Instituto de Estudios Urbanos UC",
        "fecha": "2026-04-23",
        "nota": "Nivel (alto, medio alto, medio bajo o bajo) de 99 comunas: todas las de 50 mil habitantes o más y 9 más chicas. Mide "
                "condiciones urbanas (trabajo, negocios, cultura, movilidad, salud y medio ambiente, vivienda), no la "
                "felicidad de las personas. Es un estudio académico y gremial, no una estadística oficial del Estado."})


# ---------- áreas verdes (SINIM, SUBDERE) y población (Censo 2024) ----------

SINIM = "https://datos.sinim.gov.cl/datos_municipales"
SINIM_PAGINA = "https://datos.sinim.gov.cl/datos_municipales.php"
SINIM_PERIODOS = {"26": 2025, "25": 2024}
SALTO_DUDOSO = 5  # un municipio que multiplica o divide por 5 su superficie de un año a otro: se marca como dudoso


def _poblacion() -> dict[str, int]:
    z, hojas = hojas_xlsx(bajar(CENSO.replace("2025/05/", "2025/03/") +
                                "D1_Poblacion-censada-por-sexo-y-edad-en-grupos-quinquenales.xlsx"))
    _, filas = _tabla_comunal(z, hojas["2"])
    return {f[4]: int(numero(f[6])) for f in filas}


def edad_escolar(desde: Path | None) -> None:
    """Población de 5 a 17 años por comuna. El Censo 2024 la publica en grupos de 5 años (hoja 4 del cuadro D1): se
    suman 5-9 y 10-14, más 3/5 de 15-19 (las edades 15, 16 y 17, suponiendo el grupo parejo)."""
    datos = desde.read_bytes() if desde else bajar(
        CENSO.replace("2025/05/", "2025/03/") + "D1_Poblacion-censada-por-sexo-y-edad-en-grupos-quinquenales.xlsx")
    z, hojas = hojas_xlsx(datos)
    comunas: dict[str, dict] = {}
    cabecera = None
    for f in filas_xlsx(z, hojas["4"]):
        if cabecera is None:
            if f and f[0] == "Código región":
                cabecera = f
            continue
        if len(f) < 8 or not f[4].isdigit() or f[4] == "0":
            continue
        c = comunas.setdefault(f[4], {"cut": f[4], "comuna": f[5]})
        grupo = f[6].strip()
        if grupo in ("5 a 9", "10 a 14", "15 a 19"):
            c["edad_" + grupo.replace(" a ", "_")] = int(numero(f[7]))
    filas = []
    for c in sorted(comunas.values(), key=lambda c: int(c["cut"])):
        if all(k in c for k in ("edad_5_9", "edad_10_14", "edad_15_19")):
            c["edad_5_17"] = round(c["edad_5_9"] + c["edad_10_14"] + 0.6 * c["edad_15_19"])
            filas.append(c)
    escribir("poblacion_edad_escolar", filas, {
        "fuente": "INE · Censo 2024, población censada por grupos de edad quinquenal y comuna", "url": CENSO_PAGINA,
        "responsable": "Instituto Nacional de Estadísticas (INE)", "fecha": "2025-03-27",
        "nota": "edad_5_17 = 5-9 + 10-14 + 3/5 de 15-19 (estimación: el Censo publica grupos de 5 años)."})


def _sinim(c: httpx.Client, ruta: str, pares: list[tuple[str, str]]) -> dict:
    r = c.post(f"{SINIM}/{ruta}", content=urlencode(pares))
    r.raise_for_status()
    return json.loads(r.text[r.text.find("{"):])


def _aplanar(prefijo: str, obj) -> Iterator[tuple[str, str]]:
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _aplanar(f"{prefijo}[{k}]", v)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _aplanar(f"{prefijo}[{i}]", v)
    else:
        yield prefijo, "" if obj is None else str(obj)


def areas_verdes(desde: Path | None) -> None:
    """Superficie de áreas verdes con mantenimiento que declara cada municipio al SINIM (variable 512), dividida por
    la población del Censo 2024. Se guarda también el m²/hab que publica el SINIM (variable 759) para comparar."""
    poblacion = _poblacion()
    with httpx.Client(headers={**UA, "X-Requested-With": "XMLHttpRequest", "Referer": SINIM_PAGINA,
                               "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}, timeout=180) as c:
        c.get(SINIM_PAGINA)
        periodos = [("periodos[]", p) for p in SINIM_PERIODOS]
        cab = _sinim(c, "obtener_cabecera.php", [("area[]", "4"), ("subarea[]", "T"), ("variables[]", "759"),
                                                 ("variables[]", "512"), *periodos, ("region[]", "T"),
                                                 ("municipio[]", "T")])
        mun = _sinim(c, "obtener_municipios.php", [("region[]", "T"), ("municipio[]", "T"), ("limit", "400"),
                                                   ("campo", "id_legal"), ("orden", "ASC"), ("pagina", "1")])
        val = _sinim(c, "obtener_valores.php", [("pagina", "1"), ("corrmon", "0"),
                                                *_aplanar("variables", cab["paginas"]),
                                                *_aplanar("municipios", mun["textos"])])
    municipios = {str(m["id_municipio"]): (str(int(m["idLegal"])), m["municipio"].title()) for m in mun["textos"]}
    por: dict[str, dict[str, str]] = {}
    for t in val["textos"]:
        por.setdefault(str(t["municipio"]), {})[t["col"]] = str(t["valor"])

    def superficie(texto: str | None) -> float | None:
        t = (texto or "").replace(".", "").replace(",", ".")
        try:
            return float(t)
        except ValueError:
            return None  # «No Recepcionado» u otro texto: el municipio no respondió

    filas = []
    for id_, valores in por.items():
        cut, nombre = municipios[id_]
        m2 = {ano: superficie(valores.get(f"col-{p}-512")) for p, ano in SINIM_PERIODOS.items()}
        ano = max((a for a, v in m2.items() if v), default=None)
        if ano is None:
            continue
        otro = m2.get(ano - 1)
        dudoso = bool(otro and m2[ano] and max(otro, m2[ano]) / max(min(otro, m2[ano]), 1) >= SALTO_DUDOSO)
        pob = poblacion.get(cut, 0)
        filas.append({"cut": cut, "comuna": nombre, "ano": ano, "m2_areas_verdes": round(m2[ano]),
                      "m2_ano_anterior": round(otro) if otro else "", "poblacion_censo": pob,
                      "m2_por_habitante": round(m2[ano] / pob, 2) if pob else "",
                      "m2_hab_sinim": superficie(valores.get(f"col-{[p for p, a in SINIM_PERIODOS.items() if a == ano][0]}-759")) or "",
                      "dudoso": dudoso})
    filas.sort(key=lambda f: int(f["cut"]))
    escribir("areas_verdes_comunas", filas, {
        "fuente": "SINIM (SUBDERE) · Superficie de áreas verdes con mantenimiento", "url": SINIM_PAGINA,
        "responsable": "Subsecretaría de Desarrollo Regional (SUBDERE), con datos que declara cada municipio",
        "fecha": f"{max(SINIM_PERIODOS.values())}-12-31",
        "nota": "Superficie declarada por cada municipio al SINIM, dividida por la población del Censo 2024. "
                "«dudoso» = la superficie cambió 5 veces o más de un año a otro (probable error de digitación)."})
    escribir("poblacion_comunas", [{"cut": k, "poblacion": v} for k, v in sorted(poblacion.items(), key=lambda x: int(x[0]))], {
        "fuente": "INE · Censo 2024, población censada por comuna", "url": CENSO_PAGINA,
        "responsable": "Instituto Nacional de Estadísticas (INE)", "fecha": "2025-03-27",
        "nota": "Población censada (residentes habituales presentes) por comuna."})


# ---------- norma lumínica ----------

AREAS_ASTRONOMICAS = {
    "Antofagasta": "Antofagasta, Calama, María Elena, Mejillones, Ollagüe, San Pedro de Atacama, Sierra Gorda, Taltal",
    "Atacama": "Alto del Carmen, Caldera, Copiapó, Freirina, Huasco, Tierra Amarilla, Vallenar",
    "Coquimbo": "Andacollo, Canela, Combarbalá, Coquimbo, Illapel, La Higuera, La Serena, Monte Patria, Ovalle, "
                "Paihuano, Punitaqui, Río Hurtado, Salamanca, Vicuña",
}


def luminica(desde: Path | None) -> None:
    """La lista del MMA se verifica contra su página: si cambió, se avisa en vez de escribir una lista vieja."""
    pagina = html.unescape(bajar(LUMINICA_PAGINA).decode("utf-8", "replace"))
    filas = []
    for region, comunas in AREAS_ASTRONOMICAS.items():
        if comunas.split(", ")[-1] not in pagina:
            raise SystemExit(f"La página del MMA ya no lista las comunas de {region} como antes: revísala.")
        filas += [{"comuna": c, "region": region, "area": "astronómica"} for c in comunas.split(", ")]
    escribir("luminica_comunas", filas, {
        "fuente": "MMA · Norma lumínica (D.S. 1/2022) · Áreas de Protección Especial", "url": LUMINICA_PAGINA,
        "responsable": "Ministerio del Medio Ambiente", "fecha": "2024-10-19",
        "nota": "Comunas declaradas Áreas Astronómicas por el D.S. 2/2023 de MINCIENCIA: rige la mayor exigencia de "
                "la norma lumínica (restricción a la luz azul). Las áreas de biodiversidad (planes RECOGE de la "
                "fardela blanca y la golondrina de mar) no tienen una capa publicada."})


# ---------- CLI ----------

# ---------- Internet fija (SUBTEL, #99) ----------

def internet_fija(desde: Path | None) -> None:
    from hif.lentes import conectividad
    ruta = desde or conectividad.descargar(RAIZ / "data" / "cache" / "subtel")
    datos = conectividad.leer(ruta)
    ruta_censo = DESTINO / "censo2024_comunas.csv"
    with ruta_censo.open(encoding="utf-8") as f:
        censo_por_nombre = {clave(c["comuna"]): c for c in csv.DictReader(f)}
    filas, sin_cut = [], []
    for k, serie in sorted(datos["residenciales"].items()):
        cen = censo_por_nombre.get(clave(serie["comuna"]))
        c = conectividad.comuna(datos, serie["comuna"], region_nombre=(cen or {}).get("region", ""))
        if not c or not c["mes"]:
            continue
        if not cen:  # «Sin clasificación» y nombres que no calzan con el Censo: no se pueden ubicar
            sin_cut.append(serie["comuna"])
            continue
        filas.append({"cut": (cen or {}).get("cut", ""), "comuna": (cen or {}).get("comuna") or serie["comuna"],
                      "region": c["region"], "mes": c["mes"], "residenciales": c["residenciales"],
                      "totales": c["totales"] or "", "residenciales_hace_un_ano": c["residenciales_hace_un_ano"] or "",
                      "advertencia": c["advertencia"], "periodo_proveedores": c["periodo_proveedores"],
                      "proveedores_region": json.dumps(c["proveedores_region"], ensure_ascii=False),
                      "tecnologias_region": json.dumps(c["tecnologias_region"], ensure_ascii=False)})
    if sin_cut:
        print(f"  sin comuna del Censo (se omiten): {', '.join(sin_cut)}")
    escribir("internet_fija_comunas", filas, {
        "fuente": "SUBTEL · Series de conexiones de internet fija", "url": conectividad.PAGINA,
        "archivo_origen": conectividad.URL, "responsable": conectividad.RESPONSABLE,
        "fecha": max(f["mes"] for f in filas) + "-01", "certeza": "✔ conexiones por comuna; ≈ proveedores (regional)",
        "nota": "Conexiones fijas residenciales informadas por las empresas (hoja 7.11.1) y total (7.11). Las "
                "empresas y tecnologías solo se publican por región (7.7.1): son «proveedores con presencia en la "
                "región», no de la comuna. Las empresas pueden asignar conexiones a la comuna de su cabecera: una comuna "
                "chica puede salir con menos conexiones que hogares conectados según el Censo 2024. Mide internet fija en el hogar, no wifi. Para una dirección exacta: "
                "Registro Nacional de Conectividad (rnc.subtel.gob.cl, con captcha: solo se enlaza)."})


# ---------- aeródromos, helipuertos y aerovías (DGAC, AIP Chile) ----------

def _json_aip(url: str, desde: Path | None) -> list[dict]:
    return json.loads(desde.read_text(encoding="utf-8") if desde else bajar(url))


def aerodromos(desde: Path | None) -> None:
    from hif.lentes import aip
    filas = aip.filas_aerodromos(_json_aip(aip.AERODROMOS, desde))
    helipuertos = sum(1 for f in filas if f["tipo"] == "helipuerto")
    escribir("aerodromos", filas, {
        "fuente": "DGAC · AIP Chile, aeródromos y helipuertos", "url": aip.PAGINA, "archivo_origen": aip.AERODROMOS,
        "responsable": aip.RESPONSABLE, "fecha": HOY,
        "actualizado_dgac": max((f["actualizado"] for f in filas), default=""),
        "nota": f"{len(filas) - helipuertos} aeródromos y {helipuertos} helipuertos vigentes del AIP Chile, leídos de "
                "la API del mapa interactivo del AIP (no es un portal de datos abiertos). Se omiten los cerrados y los "
                "que no tienen coordenadas (heliplataformas). No se guardan las observaciones (administrador y "
                "teléfonos): solo el uso. La ubicación es el punto de referencia del aeródromo, no el contorno de sus "
                "pistas."})


def aerovias(desde: Path | None) -> None:
    from hif.lentes import aip
    filas = aip.filas_aerovias(_json_aip(aip.AEROVIAS, desde))
    escribir("aerovias", filas, {
        "fuente": "DGAC · AIP Chile, rutas aéreas (aerovías)", "url": aip.PAGINA, "archivo_origen": aip.AEROVIAS,
        "responsable": aip.RESPONSABLE, "fecha": HOY,
        "nota": f"{len({f['aerovia'] for f in filas})} rutas ATS del mapa interactivo del AIP, como puntos en orden. "
                "Una aerovía es un corredor de vuelo en altura: no dice a qué altura pasa cada vuelo ni cuánto ruido "
                "hace. El prefijo U marca las rutas del espacio aéreo superior. Las rutas de llegada y salida (SID y "
                "STAR) y los corredores visuales de helicópteros están solo en las cartas del AIP (PDF)."})


def pistas(desde: Path | None) -> None:
    from hif.lentes import pistas as osm
    ruta = DESTINO / "aerodromos.csv"
    if not ruta.is_file():
        raise SystemExit("Primero los aeródromos: python scripts/precargar_nacional.py aerodromos pistas")
    with ruta.open(encoding="utf-8") as f:
        aerodromos = list(csv.DictReader(f))
    datos = json.loads(desde.read_text(encoding="utf-8") if desde else
                       bajar(osm.OVERPASS, params={"data": osm.CONSULTA}, timeout=300))
    filas = osm.filas_pistas(datos.get("elements") or [], aerodromos)
    escribir("pistas", filas, {
        "fuente": "OpenStreetMap · pistas de aeródromos (aeroway=runway)", "url": osm.PAGINA,
        "responsable": "Colaboradores de OpenStreetMap (licencia ODbL)",
        "fecha": str((datos.get("osm3s") or {}).get("timestamp_osm_base") or HOY)[:10],
        "nota": f"{len(filas)} pistas de {len({f['oaci'] for f in filas})} aeródromos de la DGAC, cada una asignada al "
                "aeródromo más cercano (a menos de 3 km); los tramos con la misma designación se juntan. Sirven para "
                "dibujar la zona donde la DAN 151 de la DGAC prohíbe volar drones (151.103 g 5). Mapa colaborativo: "
                "la pista puede faltar o estar corrida."})


# ---------- minería: instalaciones, pasivos ambientales y exploración (Sernageomin) ----------

def _arcgis(url: str, desde: Path | None) -> tuple[dict, list[dict]]:
    """La info de la capa y sus features; con --desde, un JSON guardado con {"info": {…}, "features": […]}."""
    from hif.lentes import sernageomin
    if desde:
        d = json.loads(desde.read_text(encoding="utf-8"))
        return d.get("info") or {}, d.get("features") or []
    return sernageomin.descargar(url)


def mineria(desde: Path | None) -> None:
    from hif.lentes import sernageomin as s
    _, features = _arcgis(s.INSTALACIONES, desde)
    escribir("mineria_instalaciones", s.filas_instalaciones(features), {
        "fuente": "Sernageomin · Instalaciones mineras catastradas", "url": s.VISORES,
        "archivo_origen": s.INSTALACIONES,
        "responsable": s.RESPONSABLE, "fecha": s.CORTE_INSTALACIONES,
        "nota": "Minas, plantas, depósitos, campamentos y otras instalaciones catastradas por Sernageomin hasta el 26 "
                "de noviembre de 2025, con su faena, categoría (A a D), recurso y estado. Sin RUT; la empresa solo si "
                "es una persona jurídica: en la pequeña minería muchos titulares son personas naturales."})


def pasivos(desde: Path | None) -> None:
    from hif.lentes import sernageomin as s
    info, features = _arcgis(s.PASIVOS, desde)
    escribir("mineria_pasivos", s.filas_pasivos(features), {
        "fuente": "Sernageomin · Catastro nacional de pasivos ambientales mineros", "url": s.VISORES,
        "archivo_origen": s.PASIVOS, "responsable": s.RESPONSABLE, "fecha": s.ultima_edicion(info) or HOY,
        "nota": "Catastro nacional de pasivos ambientales mineros, con el nivel de riesgo de su evaluación "
                "multicriterio (AHP). Sin RUT; la empresa solo si es una persona jurídica."})


def sigex(desde: Path | None) -> None:
    from hif.lentes import sernageomin as s
    info, features = _arcgis(s.SIGEX, desde)
    escribir("sigex_proyectos", s.filas_sigex(features, s.dominios(info)), {
        "fuente": "Sernageomin · SIGEX, proyectos de exploración minera", "url": s.SIGEX_PAGINA,
        "archivo_origen": s.SIGEX, "responsable": s.RESPONSABLE, "fecha": s.ultima_edicion(info) or HOY,
        "nota": "Proyectos de exploración minera informados a Sernageomin en el Sistema de Información Geológica de "
                "Exploración (SIGEX), con su estado, recursos y ficha pública. Sin RUT ni registros confidenciales; "
                "el titular solo si es una persona jurídica."})


TAREAS = ("salud", "escuelas", "edad_escolar", "carabineros", "censo", "areas_verdes", "luminica", "icvu", "retc", "delitos",
          "internet_fija", "aerodromos", "aerovias", "pistas", "mineria", "pasivos", "sigex")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("que", nargs="+", choices=(*TAREAS, "todo"))
    p.add_argument("--desde", type=Path, help="usa este archivo descargado a mano (solo con una tarea)")
    p.add_argument("--ano-delitos", type=int, default=date.today().year - 1,
                   help="año completo de casos policiales del CEAD (por omisión, el año pasado)")
    a = p.parse_args()
    tareas = TAREAS if "todo" in a.que else a.que
    if a.desde and len(tareas) > 1:
        p.error("--desde va con una sola tarea")
    for t in tareas:
        print(f"→ {t}", flush=True)
        if t == "delitos":
            delitos(a.desde, a.ano_delitos)
        else:
            globals()[t](a.desde)


if __name__ == "__main__":
    main()
