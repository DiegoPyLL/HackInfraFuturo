"""SMA · SNIFA, fichas de procedimientos sancionatorios: qué hechos consideró la SMA en cada procedimiento.

Los CSV de datos abiertos (`hif.lentes.sma`) traen el expediente, el estado y la multa, pero no qué se incumplió.
Esto está en la ficha HTML de cada procedimiento (https://snifa.sma.gob.cl/Sancionatorio/Ficha/<id>), en la tabla
«Hechos considerados»: el hecho, el instrumento infringido (una RCA, una norma de emisión…) y su clasificación
(leve, grave o gravísima, art. 36 LOSMA). Con esa tabla, «promesa vs. historial» pasa de números a contenido.

Las fichas se leen con Firecrawl (1 crédito por ficha, proxy básico) y el markdown crudo queda en
data/cache/snifa/<id>.md: volver a procesar no gasta créditos. El parseo es con código, sin modelo.
"""
from __future__ import annotations

import json
import re
import time
from datetime import date
from pathlib import Path
from typing import Callable

FUENTE = "SMA · SNIFA, fichas de procedimientos sancionatorios, leídas con Firecrawl (https://snifa.sma.gob.cl/Sancionatorio)"
URL_FICHA = "https://snifa.sma.gob.cl/Sancionatorio/Ficha/{}"
ARCHIVO = "sancionatorios_snifa.json"
GRAVEDAD = {"gravísima": 3, "grave": 2, "leve": 1}
PAUSA_S = 6.5  # entre lecturas: ~9 por minuto, bajo el límite del plan gratis


def id_ficha(link: str) -> str | None:
    """'http://snifa.sma.gob.cl/Sancionatorio/Ficha/1909' -> '1909'."""
    m = re.search(r"/Sancionatorio/Ficha/(\d+)", link or "")
    return m.group(1) if m else None


def _con_reintentos(scrape: Callable[[str], dict], url: str, intentos: int = 5) -> dict:
    """El plan gratis de Firecrawl permite ~10 lecturas por minuto: ante un 429 espera lo que pide y reintenta."""
    for n in range(intentos):
        try:
            return scrape(url)
        except Exception as e:  # hif.http.ServiceError trae status; otros clientes, solo el texto
            # 429 (límite de lecturas) o una lectura que no respondió a tiempo: se reintenta
            espera = getattr(e, "status", None) == 429 or "429" in str(e)
            lenta = "Timeout" in type(e).__name__ or "timed out" in str(e).lower()
            if not (espera or lenta) or n == intentos - 1:
                raise
            m = re.search(r"retry after (\d+)s", str(e))
            time.sleep(int(m.group(1)) + 1 if m else 20)
    raise AssertionError("inalcanzable")


def descargar(ids: list[str], cache: Path, scrape: Callable[[str], dict] | None = None,
              refrescar: bool = False) -> dict[str, Path]:
    """Baja a `cache/<id>.md` las fichas que falten (o todas con `refrescar`) y devuelve las rutas."""
    if scrape is None:
        from hif.services import firecrawl

        def scrape(url: str) -> dict:
            return firecrawl.scrape(url, formats=("markdown",), onlyMainContent=True)

    cache.mkdir(parents=True, exist_ok=True)
    rutas, ultima = {}, 0.0
    for i in ids:
        ruta = cache / f"{i}.md"
        if refrescar or not ruta.exists() or ruta.stat().st_size == 0:
            time.sleep(max(0.0, PAUSA_S - (time.monotonic() - ultima)))
            datos = _con_reintentos(scrape, URL_FICHA.format(i))
            ultima = time.monotonic()
            md = (datos or {}).get("markdown") or ""
            if "Expediente" not in md:
                raise RuntimeError(f"La ficha {i} no trajo el expediente (¿cambió SNIFA o bloqueó la lectura?)")
            ruta.write_text(md, encoding="utf-8")
            (cache / f"{i}.leido").write_text(date.today().isoformat(), encoding="utf-8")
        rutas[i] = ruta
    return rutas


# ---------------------------------------------------------------- parseo de la ficha (markdown de Firecrawl)

CLASIFICACION = {"leves": "leve", "graves": "grave", "gravísimas": "gravísima", "gravisimas": "gravísima"}
# Mismo criterio que scripts/redactar_solicitud_sernapesca.py (Ley 19.628 y 21.719): a una persona natural no se la
# nombra. Se amplía con organismos públicos y giros que aparecen como titulares en SNIFA; ante la duda, no se nombra.
PERSONA = "titular persona natural"
EMPRESA = re.compile(
    r"\b(S\.?\s?A\.?|SPA|LTDA\.?|LIMITADA|E\.?I\.?R\.?L\.?|SOCIEDAD|CIA\.?|COMPA[ÑN][IÍ]A|COOPERATIVA|ASOCIACI[OÓ]N|"
    r"SINDICATO|CORPORACI[OÓ]N|FUNDACI[OÓ]N|UNIVERSIDAD|INSTITUTO|COMUNIDAD|INC\.?|MUNICIPALIDAD|MINISTERIO|SERVICIO|"
    r"GOBIERNO|DIRECCI[OÓ]N|EMPRESA|ENERG[IÍ]A|EL[EÉ]CTRICA|TERMOEL[EÉ]CTRICA|CENTRAL|PUERTO|PORTUARIA|PLANTA|PESQUERA|"
    r"TRANSMISORA|INVERSIONES|CONSTRUCCIONES|COMERCIAL|COMERCIALIZADORA|EXPORTADORA|SALMONES|MINERA|INMOBILIARIA|"
    r"INDUSTRIAS?|CONGELADOS|CONSERVAS|EXTRACTOS|CHILE)(?=\W|$)", re.IGNORECASE)


def titular(nombre: str) -> str:
    nombre = " ".join((nombre or "").split())
    return nombre if EMPRESA.search(nombre) else (PERSONA if nombre else "")
RESOLUCIONES = ("Resolución Sancionatoria", "Resolución Final PDC")
_ENCABEZADO = re.compile(r"^####\s+\[(?P<titulo>[^\]]+?)\s*\((?P<n>\d+)\)\]", re.M)
_INSTRUMENTO = re.compile(r"(?P<sigla>[A-ZÁÉÍÓÚÑ]{2,}):\s*(?P<numero>[^<\s]+)\s*(?:<br>\s*\[Link Detalle\]\((?P<link>[^\s)]+))?")
_LINK = re.compile(r"\[([^\]]*)\]\(([^\s)]+)(?:\s+\"[^\"]*\")?\)")


def _limpiar(celda: str) -> str:
    """Celda markdown -> texto: <br> a salto de línea, links a su texto, sin énfasis ni escapes."""
    t = re.sub(r"<br\s*/?>", "\n", celda)
    t = _LINK.sub(lambda m: m.group(1), t)
    t = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|])", r"\1", t)
    t = re.sub(r"(\*\*|__)(.+?)\1", r"\2", t)
    t = re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"\1", t, flags=re.S)
    return "\n".join(" ".join(linea.split()) for linea in t.splitlines()).strip()


def _filas(bloque: str) -> list[list[str]]:
    """Filas de datos (sin cabecera ni separador) de la primera tabla markdown del bloque."""
    lineas = [ln.strip() for ln in bloque.splitlines() if ln.strip().startswith("|")]
    filas = []
    for ln in lineas[2:]:
        celdas = ln.replace("\\|", "\0")[1:-1].split("|")
        filas.append([c.replace("\0", "|").strip() for c in celdas])
    return filas


def _secciones(md: str) -> dict[str, str]:
    """{'Documentos': bloque, 'Hechos considerados': bloque, 'Sanciones': bloque…} según los encabezados ####."""
    marcas = list(_ENCABEZADO.finditer(md))
    salida = {}
    for i, m in enumerate(marcas):
        titulo = " ".join(re.sub(r"\\", " ", m.group("titulo")).split())
        salida[titulo] = md[m.end():marcas[i + 1].start() if i + 1 < len(marcas) else len(md)]
    return salida


def _campo(md: str, etiqueta: str) -> str:
    m = re.search(rf"\*\*{etiqueta}\s*:\*\*\s*_([^_\n]*)_", md)
    return m.group(1).strip() if m else ""


def _fecha(ddmmaaaa: str) -> str:
    """'31-08-2026' -> '2026-08-31' (para ordenar); vacío si no calza."""
    m = re.fullmatch(r"(\d{2})-(\d{2})-(\d{4})", ddmmaaaa or "")
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""


def _float(v: str) -> float | None:
    try:
        return float(_limpiar(v).replace(".", "").replace(",", ".")) if "," in v else float(_limpiar(v))
    except ValueError:
        return None


def _instrumentos(celda: str) -> list[dict]:
    encontrados = [{"sigla": m.group("sigla"), "numero": m.group("numero"), "link": m.group("link") or ""}
                   for m in _INSTRUMENTO.finditer(celda)]
    return encontrados or [{"sigla": "", "numero": "", "nombre": _limpiar(celda), "link": ""}]


def _hechos(bloque: str) -> list[dict]:
    hechos = []
    for f in _filas(bloque):
        if len(f) < 5:
            continue
        clas = re.search(r"\*\*([^*]+)\*\*", f[4])
        h = {"hecho": _limpiar(f[1]), "instrumentos": _instrumentos(f[2]), "infraccion": _limpiar(f[3]),
             "clasificacion": CLASIFICACION.get((clas.group(1) if clas else "").strip().lower(), "")}
        if len(f) >= 7:  # tabla «Sanciones»: + sanción y multa por hecho
            h["sancion"], h["multa_uta"] = _limpiar(f[5]), _float(f[6])
        hechos.append(h)
    return hechos


def _documentos(bloque: str) -> list[dict]:
    docs = []
    for f in _filas(bloque):
        if len(f) >= 5:
            link = _LINK.search(f[4])
            docs.append({"nombre": _limpiar(f[1]), "tipo": _limpiar(f[2]), "fecha": _fecha(_limpiar(f[3])),
                         "link": link.group(2) if link else ""})
    return docs


def parsear_ficha(md: str) -> dict:
    """Markdown de una ficha SNIFA -> expediente, estado, titular, hechos (con su sanción si la hubo) y documentos clave."""
    secciones = _secciones(md)
    expediente = re.search(r"^###\s+Expediente:\s*(\S+)", md, re.M)
    nombre_titular = re.search(r"####\s+Titular\s*\n+\s*-\s+(.+)", md)
    unidad = re.search(r"####\s+Unidad fiscalizable\s*\n+\s*-\s+\[([^\]]+)\]\(([^\s)]+)", md)
    multa = re.search(r"\*\*Multa:\*\*\s*_([\d.,]+)\s*U\.T\.A\._(?:\s*/\s*\*\*Estado Pago\s*:\*\*\s*_([^_]*)_)?", md)

    hechos = _hechos(secciones.get("Hechos considerados", ""))
    sanciones = {h["hecho"]: h for h in _hechos(secciones.get("Sanciones", ""))}
    for h in hechos:
        if h["hecho"] in sanciones:
            h["sancion"], h["multa_uta"] = sanciones[h["hecho"]]["sancion"], sanciones[h["hecho"]]["multa_uta"]

    docs = _documentos(secciones.get("Documentos", ""))
    por_fecha = sorted((d for d in docs if d["fecha"]), key=lambda d: d["fecha"])
    cargos = next((d for d in docs if d["tipo"] == "Formulación de Cargos"), None)
    resolucion = next((d for d in reversed(por_fecha) if d["tipo"] in RESOLUCIONES), None)
    return {
        "expediente": expediente.group(1) if expediente else "",
        "estado": _campo(md, "Estado"),
        "inicio": _fecha(_campo(md, "Fecha Inicio")),
        "termino": _fecha(_campo(md, "Fecha Término")),
        "multa_uta": _float(multa.group(1)) if multa else None,
        "estado_pago": (multa.group(2) or "").strip() if multa else "",
        "titular": titular(nombre_titular.group(1)) if nombre_titular else "",
        "unidad": {"nombre": unidad.group(1).strip(), "link": unidad.group(2)} if unidad else None,
        "hechos": hechos,
        "documentos": len(docs),
        "formulacion_cargos": cargos,
        "resolucion": resolucion,
        "ultimo_documento": por_fecha[-1] if por_fecha else None,
    }


def gravedad_max(hechos: list[dict]) -> str:
    return max((h["clasificacion"] for h in hechos if h["clasificacion"]), key=GRAVEDAD.get, default="")


def infringe_rca(hecho: dict) -> list[str]:
    """['RCA 2040/2001', …]: las RCA (lo prometido en la evaluación ambiental) que el hecho incumple."""
    return [f"RCA {i['numero']}" for i in hecho["instrumentos"] if i["sigla"] == "RCA"]


# ---------------------------------------------------------------- lente: leer la caché, guardar y enriquecer

def ids_lente(destino: Path) -> list[str]:
    """Ids de las fichas citadas en la lente: resumen.json («promesa vs. historial») y, en la lente Mar, los
    sancionatorios de cada concesión de acuicultura (concesiones_acuicultura.geojson, que los enlaza en `url`)."""
    res = json.loads((destino / "resumen.json").read_text(encoding="utf-8"))
    links = [s["link"] for u in res.get("promesa_vs_historial", []) for s in u["sancionatorios"]]
    conc = destino / "concesiones_acuicultura.geojson"
    if conc.exists():
        links += [s.get("url") or s.get("link") or "" for f in json.loads(conc.read_text(encoding="utf-8"))["features"]
                  for s in f["properties"].get("sma_sancionatorios") or []]
    return list(dict.fromkeys(i for i in map(id_ficha, links) if i))


def leer_cache(ids: list[str], cache: Path) -> dict[str, dict]:
    fichas = {}
    for i in ids:
        ruta = cache / f"{i}.md"
        if not ruta.exists():
            continue
        leido = cache / f"{i}.leido"
        fichas[i] = {"id": i, "url": URL_FICHA.format(i),
                     "leido": leido.read_text(encoding="utf-8").strip() if leido.exists() else "",
                     **parsear_ficha(ruta.read_text(encoding="utf-8"))}
    return fichas


def guardar(destino: Path, fichas: dict[str, dict]) -> None:
    (destino / ARCHIVO).write_text(json.dumps(fichas, ensure_ascii=False, indent=1), encoding="utf-8")


def _detalle(ficha: dict) -> dict:
    """Lo que se le suma a cada sancionatorio de resumen.json y proyectos.geojson."""
    return {"titular": ficha["titular"], "estado_snifa": ficha["estado"], "hechos": ficha["hechos"],
            "gravedad_max": gravedad_max(ficha["hechos"]), "formulacion_cargos": ficha["formulacion_cargos"],
            "resolucion": ficha["resolucion"], "ultimo_documento": ficha["ultimo_documento"],
            "estado_pago": ficha["estado_pago"], "snifa_leido": ficha["leido"]}


def _resumen(fichas: dict[str, dict]) -> dict:
    hechos = [h for f in fichas.values() for h in f["hechos"]]
    por_clas = {c: sum(1 for h in hechos if h["clasificacion"] == c) for c in GRAVEDAD}
    return {"fichas": len(fichas), "hechos": len(hechos), "por_clasificacion": por_clas,
            "hechos_que_infringen_rca": sum(1 for h in hechos if infringe_rca(h)),
            "leido": max((f["leido"] for f in fichas.values()), default="")}


def enriquecer(destino: Path) -> dict | None:
    """Suma el detalle de las fichas (si están en sancionatorios_snifa.json) a resumen.json y proyectos.geojson.

    Idempotente y sin red: precargar_lente.py lo llama después de regenerar los datos desde los CSV.
    """
    ruta = destino / ARCHIVO
    if not ruta.exists():
        return None
    fichas = json.loads(ruta.read_text(encoding="utf-8"))

    def _sumar(sancionatorios: list[dict]) -> None:
        for s in sancionatorios:
            f = fichas.get(id_ficha(s.get("link", "")) or "")
            if f:
                s.update(_detalle(f))

    ruta_res = destino / "resumen.json"
    res = json.loads(ruta_res.read_text(encoding="utf-8"))
    for u in res.get("promesa_vs_historial", []):
        _sumar(u["sancionatorios"])
    r = _resumen(fichas)
    res["snifa"] = r
    ruta_res.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    ruta_geo = destino / "proyectos.geojson"
    if ruta_geo.exists():
        geo = json.loads(ruta_geo.read_text(encoding="utf-8"))
        for feat in geo["features"]:
            _sumar(feat["properties"].get("sancionatorios") or [])
        ruta_geo.write_text(json.dumps(geo, ensure_ascii=False, indent=1), encoding="utf-8")

    ruta_fuentes = destino / "fuentes.json"
    if ruta_fuentes.exists():
        fuentes = [f for f in json.loads(ruta_fuentes.read_text(encoding="utf-8")) if f["id"] != "snifa_fichas"]
        fuentes.append({"id": "snifa_fichas", "nombre": FUENTE, "leido": r["leido"], "archivo": ARCHIVO,
                        "registros": len(fichas)})
        ruta_fuentes.write_text(json.dumps(fuentes, ensure_ascii=False, indent=1), encoding="utf-8")
    return r
