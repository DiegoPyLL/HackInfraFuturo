"""Data centers en una comuna precargada (#79): proyectos del SEIA, agua (DGA), ruido (norma) y promesa vs. historial.

Integración acotada dentro de la lente «industria»: no es una lente nueva. Reutiliza la precarga de
scripts/precargar_lente.py (seia_proyectos, proyectos.geojson con la unión SEIA–SMA, agua.json) y suma:

- Los proyectos de data centers de la comuna, con su RCA (ficha del SEIA) y si la SMA los tiene como unidad
  fiscalizable. Aprobado no quiere decir construido: sin unidad SMA la ubicación y la operación quedan en ≈.
- El historial de decretos de escasez hídrica de la comuna (planilla oficial de la DGA, 2008–2026) y si hay uno vigente.
- La norma de ruido que aplica (DS 38/2011 MMA) y lo que no está en datos abiertos (va a `no_sabemos`).

Encuadre (el evento lo auspicia la CChC): es información para decidir dónde conviene instalar, no algo «contra
los data centers». Cada dato dice si es oficial, reporte de vecinos (no verificado) o inferencia.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx

from hif.http import USER_AGENT
from hif.lentes.sma import normalizar

PATRON = re.compile(r"data ?cent|datacenter|centro de (almacenamiento de )?datos|edgeconnex", re.I)

URL_ESCASEZ = "https://dga.mop.gob.cl/uploads/sites/13/2024/07/Decretos_zonas_escasez_historico_04-09-2026.xls"
FUENTE_ESCASEZ = (f"DGA · Planilla decretos zonas de escasez hídrica 2008–2026, versión 04-09-2026 ({URL_ESCASEZ})")
FICHA_SEIA = "https://seia.sea.gob.cl/expediente/ficha/fichaPrincipal.php?id_expediente={id}"

RUIDO = {
    "norma": "DS 38/2011 del Ministerio del Medio Ambiente, norma de emisión de ruidos generados por fuentes que indica",
    "url": "https://www.bcn.cl/leychile/navegar?idNorma=1040928",
    "que_dice": ("Los niveles de ruido de una fuente se miden donde está el receptor (la casa del vecino) y no pueden "
                 "superar los de la Tabla N° 1 según la zona del receptor (art. 7). La zona la certifica la Dirección de "
                 "Obras con el Certificado de Informaciones Previas (art. 8). En zona rural, el máximo es el menor "
                 "entre el ruido de fondo + 10 dB(A) y el límite de la Zona III (art. 9). La norma nombra como fuentes "
                 "los generadores eléctricos y los equipos de climatización y ventilación (art. 6, «Dispositivo»)."),
    "nota": "La Tabla N° 1 está publicada como imagen en Ley Chile: no transcribimos sus decibeles.",
    "leido": "2026-12-06",
}

# Caso de referencia, verificado en la ficha del SEIA (expediente 2143763121) el 6-dic-2026.
REFERENCIA_CERRILLOS = {
    "nombre": "Cerrillos Data Center", "id": "2143763121", "comunas": "Cerrillos y San Bernardo",
    "titular": "Inversiones y Servicios Dataluna Ltda.",
    "rca": "RCA 127/2020 del 25-02-2020 (SEA Región Metropolitana)",
    "renuncia": "Res. Ex. 202413001362 del 12-09-2024 (SEA Región Metropolitana)",
    "url": FICHA_SEIA.format(id="2143763121"),
}

MESES = {m: i for i, m in enumerate(("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                                      "septiembre", "octubre", "noviembre", "diciembre"), 1)}


# ---------- proyectos ----------

def es_data_center(nombre: str = "", titular: str = "") -> bool:
    return bool(PATRON.search(f"{nombre} {titular}"))


def proyectos(geojson: dict, unidades_sma: list[dict]) -> list[dict]:
    """Los proyectos SEIA de data centers (y sus subestaciones) de la precarga, con la unidad SMA si la hay."""
    unidades = {str(u["id"]): u for u in unidades_sma}
    salida = []
    for f in geojson.get("features") or []:
        p = f.get("properties") or {}
        if p.get("tipo") != "proyecto_seia" or not es_data_center(p.get("nombre") or "", p.get("titular") or ""):
            continue
        us = [unidades[i] for i in p.get("unidades_sma") or [] if i in unidades]
        rca_sma = [r["descripcion"] for u in us for r in u.get("instrumentos") or [] if r.get("sigla") == "RCA"]
        fisc = sum((u.get("fiscalizaciones") or {}).get("total", 0) for u in us)
        salida.append({
            "id": p.get("id"), "nombre": p.get("nombre"), "titular": p.get("titular"), "estado": p.get("estado"),
            "presentacion": p.get("presentacion"), "fecha_presentacion": p.get("fecha_presentacion"),
            "inversion_mmusd": p.get("inversion_mmusd"), "lat": p.get("lat"), "lon": p.get("lon"),
            "certeza": p.get("certeza_ubicacion") or p.get("certeza"), "origen_ubicacion": p.get("origen_ubicacion"),
            "unidad_sma": [{"id": u["id"], "nombre": u.get("nombre"), "link": u.get("link")} for u in us],
            "rca_sma": rca_sma, "rca_seia": None,
            "fiscalizaciones_sma": fisc, "sancionatorios_sma": [s for u in us for s in u.get("sancionatorios") or []],
            "link": FICHA_SEIA.format(id=p.get("id")),
        })
    return sorted(salida, key=lambda x: (x["estado"] != "Aprobado", -(x["inversion_mmusd"] or 0)))


def rca_de_ficha(expediente: str) -> str | None:
    """«RCA <número> del <fecha>» desde la ficha pública del SEIA, o None si no se pudo leer."""
    try:
        r = httpx.get(FICHA_SEIA.format(id=expediente), headers={"User-Agent": USER_AGENT}, timeout=60,
                      follow_redirects=True)
    except httpx.HTTPError:
        return None
    t = re.sub(r"<[^>]+>", " ", r.content.decode("utf-8", "replace"))
    m = re.search(r"Resoluci\S+n de Calificaci\S+n Ambiental \(RCA\)\s+(\S+)\s+(\d{2}/\d{2}/\d{4})", t)
    return f"RCA {m[1]} del {m[2].replace('/', '-')}" if m else None


# ---------- agua: decretos de escasez hídrica ----------

def descargar_escasez(directorio: Path) -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    ruta = directorio / "decretos_escasez.xls"
    if not ruta.exists():
        r = httpx.get(URL_ESCASEZ, headers={"User-Agent": USER_AGENT}, timeout=120, follow_redirects=True)
        r.raise_for_status()
        ruta.write_bytes(r.content)
    return ruta


def _fecha(v) -> date | None:
    """Caducidad: «25 de agosto de 2023» o número de serie de Excel (46462.0)."""
    if isinstance(v, (int, float)) and v > 30000:
        return (datetime(1899, 12, 30) + timedelta(days=int(v))).date()
    m = re.search(r"(\d{1,2})\s+(?:de\s+)?([a-záéíóú]+)\s+(?:de\s+|del\s+)?(\d{4})", str(v).lower())
    if m and m[2] in MESES:
        return date(int(m[3]), MESES[m[2]], int(m[1]))
    return None


def filas_escasez(ruta: Path) -> list[dict]:
    """Filas de la planilla: año, región, decreto, caducidad (ISO) y territorio."""
    import xlrd  # solo para esta fuente
    hoja = xlrd.open_workbook(str(ruta)).sheet_by_index(0)
    salida, anio = [], ""
    for i in range(hoja.nrows):
        fila = hoja.row_values(i)
        if len(fila) < 5 or not str(fila[2]).strip() or str(fila[0]).strip() == "Año":
            continue
        if isinstance(fila[0], float):
            anio = str(int(fila[0]))
        cad = _fecha(fila[3])
        salida.append({"anio": anio, "region": str(fila[1]).strip(), "decreto": re.sub(r"\s+", " ", str(fila[2])).strip(),
                       "caducidad": cad.isoformat() if cad else str(fila[3]).strip(),
                       "territorio": re.sub(r"\s+", " ", str(fila[4])).strip()})
    return salida


def escasez(filas: list[dict], comuna: str, hoy: date) -> dict:
    """Los decretos que nombran la comuna y si alguno sigue vigente a `hoy`."""
    c = normalizar(comuna)
    propios = [f for f in filas if re.search(rf"\b{re.escape(c)}\b", normalizar(f["territorio"]))]
    vigentes = [f for f in propios if re.fullmatch(r"\d{4}-\d{2}-\d{2}", f["caducidad"]) and f["caducidad"] >= hoy.isoformat()]
    anios = sorted({f["anio"] for f in propios if f["anio"]})
    return {"comuna": comuna, "decretos": propios, "vigente": bool(vigentes), "vigentes": vigentes,
            "periodo": f"{anios[0]}–{anios[-1]}" if anios else "", "consultado": hoy.isoformat(),
            "fuente": FUENTE_ESCASEZ}


# ---------- resumen para la precarga ----------

def resumen(comuna: str, lista: list[dict], agua: dict | None, escasez_: dict | None) -> dict:
    """data_centers.json: proyectos, agua, ruido, referencia y lo que no sabemos (con la solicitud sugerida)."""
    no_sabemos = [
        {"dato": "Cuánta agua usa cada data center y de dónde la saca",
         "solicitud": ("Solicitud de transparencia al SEA Región Metropolitana: «Solicito, conforme a la Ley 20.285, el "
                       "consumo de agua comprometido (m³/día) y la fuente de abastecimiento declarada en la evaluación "
                       f"de los proyectos de data centers aprobados en la comuna de {comuna}, con su número de RCA.»")},
        {"dato": "Mediciones de ruido de los data centers (fiscalizaciones por ruido)",
         "solicitud": ("La SMA no publica en datos abiertos la materia de cada fiscalización. Solicitud de transparencia "
                       "a la SMA: «Solicito, conforme a la Ley 20.285, las fiscalizaciones, mediciones de ruido según el "
                       f"DS 38/2011 y denuncias asociadas a las unidades fiscalizables de data centers de {comuna}.»")},
        {"dato": "Zonas residenciales cercanas a cada data center",
         "solicitud": (f"La zonificación la certifica la Dirección de Obras Municipales de {comuna} con el Certificado de "
                       "Informaciones Previas del predio (DS 38/2011, art. 8).")},
        {"dato": "Cuáles de los data centers aprobados ya operan",
         "solicitud": ("El SEIA no informa si un proyecto aprobado se construyó. Que la SMA lo tenga como unidad "
                       "fiscalizable no prueba que opere; solicitud de transparencia a la SMA por el inicio de "
                       "ejecución informado por cada titular.")},
    ]
    if escasez_ is None:
        no_sabemos.insert(0, {"dato": "Decreto de escasez hídrica vigente en la comuna",
                              "solicitud": "Solicitud de transparencia a la DGA por los decretos de escasez vigentes."})
    agua_ = None
    if agua:
        agua_ = {k: agua.get(k) for k in ("derechos", "caudal_total_l_s", "por_naturaleza_l_s")}
    return {"comuna": comuna, "proyectos": lista,
            "aprobados": sum(1 for p in lista if p["estado"] == "Aprobado"),
            "en_calificacion": [p for p in lista if (p["estado"] or "").lower().startswith("en ")],
            "con_unidad_sma": sum(1 for p in lista if p["unidad_sma"]),
            "agua": agua_, "escasez": escasez_, "ruido": RUIDO, "referencia": REFERENCIA_CERRILLOS,
            "no_sabemos": no_sabemos,
            "encuadre": ("Información para decidir dónde conviene instalar un data center, no una postura en contra. "
                         "Dato oficial: SEIA, SMA, DGA y Ley Chile. Sin reportes de vecinos en esta precarga.")}


# ---------- respuesta de la demo ----------

PREGUNTA = "¿Se va a instalar un data center cerca de mi casa y qué pasa con el agua y el ruido?"


NATURALEZA = {"subterranea": "subterránea"}


def _dmy(iso: str) -> str:
    return "-".join(reversed(iso.split("-")))


def _l_s(v: float) -> str:
    return f"{v:,.1f} l/s".replace(",", "X").replace(".", ",").replace("X", ".")


def _lista(partes: list[str]) -> str:
    return partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " y " + partes[-1]


def texto(dc: dict) -> str:
    """La respuesta precalculada: proyectos, agua, ruido y promesa vs. historial, con la fuente de cada cosa."""
    comuna, lista = dc["comuna"], dc["proyectos"]
    centros = [p for p in lista if "subestaci" not in (p["nombre"] or "").lower()]
    if not lista:
        return f"El SEIA no registra proyectos de data centers en {comuna}."
    partes = []
    for p in centros:
        rca = p.get("rca_seia") or (p["rca_sma"][0] if p["rca_sma"] else "RCA no encontrada en la fuente")
        donde = "✔ unidad fiscalizable en la SMA" if p["unidad_sma"] else "≈ sin unidad en la SMA: aprobado, sin respaldo de que opere"
        partes.append(f"{p['nombre']} ({p['titular']}, {p['estado'].lower()}, {rca}; {donde})")
    en_calif = dc["en_calificacion"]
    t = (f"**Proyectos (SEIA, dato oficial):** en {comuna} el SEIA registra {len(centros)} data centers: "
         + "; ".join(partes) + ".")
    subest = [p for p in lista if p not in centros]
    if subest:
        t += (" Además, " + _lista([f"«{p['nombre']}» ({p['titular']}, {p['estado'].lower()})" for p in subest])
              + ": la energía también es parte del proyecto.")
    t += (f" Hoy {'hay ' + str(len(en_calif)) if en_calif else 'no hay ninguno'} en calificación"
          + (", así que se puede presentar una observación ciudadana." if en_calif else
             ": no hay participación ciudadana abierta.") + " Aprobado no quiere decir construido.")
    e = dc.get("escasez")
    t += "\n\n**Agua (DGA, dato oficial):** "
    if e and e["decretos"]:
        nums = _lista([re.sub(r"N[°º]\s*", "N° ", re.sub(r"\s+del?\s+\d.*", "", d["decreto"])) + f"/{d['anio']}"
                       for d in e["decretos"]])
        ultimo = max(e["decretos"], key=lambda d: d["caducidad"])
        desde, hasta = e["periodo"].split("–")[0], e["periodo"].split("–")[-1]
        t += (f"{comuna} tuvo escasez hídrica decretada: {len(e['decretos'])} decretos MOP la nombran, dictados entre "
              f"{desde} y {hasta} ({nums}); el último caducó el {_dmy(ultimo['caducidad'])}. "
              + ("Hoy hay un decreto vigente." if e["vigente"] else
                 f"Al {_dmy(e['consultado'])} no hay decreto vigente en la comuna."))
    elif e:
        t += f"La planilla de la DGA no registra decretos de escasez hídrica en {comuna} desde 2008."
    else:
        t += "No pudimos leer los decretos de escasez de la DGA."
    if dc.get("agua"):
        a = dc["agua"]
        nat = [f"{NATURALEZA.get(k.lower(), k.lower())}: {_l_s(v)}" for k, v in (a.get("por_naturaleza_l_s") or {}).items()]
        t += (f" La DGA registra {a['derechos']} derechos de agua concedidos en la comuna, por "
              f"{_l_s(a['caudal_total_l_s'])}" + (f" ({_lista(nat)})" if nat else "") + ".")
    t += " Cuánta agua usa cada data center no está en datos abiertos: está en su expediente (ver «No sabemos»)."
    r = dc["ruido"]
    t += (f"\n\n**Ruido (norma, dato oficial):** aplica el {r['norma'].split(',')[0]}. {r['que_dice']} "
          "Las mediciones por ruido no están en los datos abiertos de la SMA.")
    fisc = sum(p["fiscalizaciones_sma"] for p in lista)
    sanc = sum(len(p["sancionatorios_sma"]) for p in lista)
    t += (f"\n\n**Promesa (RCA) vs. historial (SMA):** {dc['con_unidad_sma']} de {len(lista)} expedientes"
          + (" (incluida la subestación)" if subest else "") + " tienen unidad fiscalizable en la SMA; registran "
          f"{fisc} fiscalizaciones y {sanc} procedimientos sancionatorios."
          + (" Sin fiscalizaciones registradas no se puede decir si cumplen o no: solo que la SMA no los ha revisado "
             "según sus datos abiertos." if not fisc else ""))
    ref = dc["referencia"]
    t += (f"\n\n**Caso de referencia:** «{ref['nombre']}» ({ref['comunas']}) obtuvo la {ref['rca']} y el titular "
          f"renunció a ella: {ref['renuncia']}. Fuente: ficha del SEIA.")
    return t.replace("  ", " ")


def entrada_demo(dc: dict) -> dict:
    return {"pregunta": PREGUNTA, "texto": texto(dc), "data_centers": dc, "advertencia": dc["encuadre"],
            "fuentes": ["seia", "sma", "dga"] + (["dga_escasez"] if dc.get("escasez") else []) + ["ds38"]}
