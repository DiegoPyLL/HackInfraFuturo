"""Internet fija en el hogar (SUBTEL, #99): lectura del XLSX, frases, precarga de la lente y la ficha. Sin red.

El XLSX de prueba se arma aquí con zip + XML y copia la forma de las hojas reales (7.11, 7.11.1 y 7.7.1).
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import pytest

from hif.lentes import conectividad
from hif.lentes.censo import _col  # noqa: F401  (el lector es el mismo de censo.py)


def _ref(c: int, r: int) -> str:
    letras = ""
    c += 1
    while c:
        c, resto = divmod(c - 1, 26)
        letras = chr(65 + resto) + letras
    return f"{letras}{r}"


def _hoja(filas: list[list]) -> str:
    xml = []
    for r, fila in enumerate(filas, 1):
        celdas = []
        for c, v in enumerate(fila):
            if v is None:
                continue
            if isinstance(v, str):
                celdas.append(f'<c r="{_ref(c, r)}" t="inlineStr"><is><t>{escape(v)}</t></is></c>')
            else:
                celdas.append(f'<c r="{_ref(c, r)}"><v>{v}</v></c>')
        xml.append(f'<row r="{r}">{"".join(celdas)}</row>')
    return ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(xml)}</sheetData></worksheet>')


def _xlsx(ruta: Path, hojas: dict[str, list[list]]) -> Path:
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    nr = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {ns} {nr}><sheets>' + "".join(
            f'<sheet name="{escape(n)}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(hojas, 1))
                   + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(
                       f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(hojas) + 1))
                   + "</Relationships>")
        for i, filas in enumerate(hojas.values(), 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", _hoja(filas))
    return ruta


def _comunal(titulo: str, filas: list[list]) -> list[list]:
    # Año solo en el primer mes de cada año (como SUBTEL); las columnas: región, comuna, meses.
    return [[], [], [None, "SERVICIO ACCESO A INTERNET: TOTAL DE CONEXIONES FIJAS"], [None, titulo], [], [],
            [None, "<< VOLVER"],
            [None, None, "Año", 2025.0, None, None, 2026.0, None],
            [None, "Región", "Comuna", "Ago", "Sep", "Oct", "Ago", "Sep"],
            *filas]


@pytest.fixture
def xlsx(tmp_path: Path) -> Path:
    residenciales = _comunal("TOTAL DE CONEXIONES FIJAS RESIDENCIALES POR REGIÓN Y COMUNA", [
        [None, 2.0, "Mejillones", 2800.0, 2832.0, 2850.0, 2875.0, 2918.0],
        [None, "Total 2", None, 1.0, 1.0, 1.0, 1.0, 1.0],
        [None, 13.0, "Colina", 3000.0, 3107.0, 3100.0, 3463.0, 410.0],  # caída de 88 %: error de declaración
        [None, None, "Estación Central", 23000.0, 23215.0, 23100.0, 22296.0, 22391.0],
        [None, "Total 13", None, 1.0, 1.0, 1.0, 1.0, 1.0],
        [None, None, "Sin clasificación", 5.0, 5.0, 5.0, 5.0, 5.0],
    ])
    totales = _comunal("TOTAL DE CONEXIONES FIJAS POR REGIÓN Y COMUNA", [
        [None, 2.0, "Mejillones", 3100.0, 3150.0, 3160.0, 3159.0, 3243.0],
        [None, 13.0, "Colina", 3200.0, 3300.0, 3350.0, 3485.0, 427.0],
    ])
    empresas = [
        [], [None, "SERVICIO ACCESO A INTERNET: CONEXIONES FIJAS POR TIPO DE TECNOLOGÍA, REGIÓN Y EMPRESA - "
                   "SEPTIEMBRE 2026"], [], [], [None, "<< VOLVER"], [],
        [None, None, None, "Conexiones FTTX (Fibra Optica)", None, None, "Conexiones Satelitales", None, None],
        [None, None, "Región", "Movistar", "Grupo Claro-VTR", "Total Conexiones FTTX", "Starlink",
         "Total Otras Conexiones Inalámbricas", "Total Conexiones"],
        [None, None, 2.0, 380.0, 400.0, 780.0, 60.0, 60.0, 1000.0],  # el total incluye 160 de otras empresas
        [None, None, 13.0, 500.0, 300.0, 800.0, 200.0, 200.0, 1000.0],
        [None, None, "Total", 880.0, 700.0, 1580.0, 260.0, 260.0, 2000.0],
    ]
    return _xlsx(tmp_path / "fija.xlsx", {"ÍNDICE": [[None, "x"]], "7.1.CO_TOT_FIJAS": [[]],
                                          "7.7.1.CO_TEC_RG_EMP_FIJAS": empresas, "7.11.CO_FIJAS_COMUNA": totales,
                                          "7.11.1.CO_FIJAS_RES_COMUNA": residenciales})


def test_lee_series_por_comuna_con_region_arrastrada(xlsx):
    d = conectividad.leer(xlsx)
    estacion = d["residenciales"]["estacion central"]
    assert estacion["region"] == 13  # la región viene solo en la primera comuna de cada una
    assert estacion["serie"][-1] == ("2026-09", 22391)
    assert d["periodo_empresas"] == "2026-09"


def test_mes_con_caida_de_golpe_usa_el_anterior_y_lo_dice(xlsx):
    c = conectividad.comuna(conectividad.leer(xlsx), "Colina")
    assert (c["mes"], c["residenciales"], c["totales"]) == ("2026-08", 3463, 3485)
    assert "410" in c["advertencia"] and "agosto de 2026" in c["advertencia"]
    assert c["residenciales_hace_un_ano"] == 3000


def test_proveedores_son_de_la_region_y_suman_tecnologias(xlsx):
    c = conectividad.comuna(conectividad.leer(xlsx), "Mejillones", region_nombre="Antofagasta")
    assert [p["empresa"] for p in c["proveedores_region"]] == ["Grupo Claro-VTR", "Movistar", "Starlink"]
    assert c["proveedores_region"][0]["pct_region"] == 40.0  # sobre el total de la región, no sobre la suma listada
    assert c["tecnologias_region"]["Fibra óptica"] == 78.0
    frase = conectividad.frase_proveedores(c)
    assert "región de Antofagasta" in frase and "no asegura" in frase and conectividad.RNC in frase
    assert "wifi" not in (frase + conectividad.frase_conexiones(c)).lower()
    assert conectividad.frase_conexiones(c).startswith("En Mejillones hay 2.918 conexiones de internet fija en el hogar")


def test_comuna_que_no_esta_devuelve_none(xlsx):
    assert conectividad.comuna(conectividad.leer(xlsx), "Ollagüe") is None


def test_escribir_y_reaplicar_en_una_lente(xlsx, tmp_path):
    destino = tmp_path / "mejillones"
    destino.mkdir()
    (destino / "resumen.json").write_text(json.dumps({"comuna": "Mejillones"}), encoding="utf-8")
    (destino / "fuentes.json").write_text("[]", encoding="utf-8")
    c = conectividad.comuna(conectividad.leer(xlsx), "Mejillones", region_nombre="Antofagasta")
    conectividad.escribir(destino, c, leido="2026-12-06")
    # precargar_lente.py regenera resumen y fuentes desde cero: reaplicar() las devuelve sin red
    (destino / "resumen.json").write_text(json.dumps({"comuna": "Mejillones"}), encoding="utf-8")
    (destino / "fuentes.json").write_text("[]", encoding="utf-8")
    r = conectividad.reaplicar(destino)
    res = json.loads((destino / "resumen.json").read_text(encoding="utf-8"))
    fuente = json.loads((destino / "fuentes.json").read_text(encoding="utf-8"))[0]
    assert res["conectividad"] == r and r["residenciales"] == 2918
    assert r["proveedores_region"][0] == {"empresa": "Grupo Claro-VTR", "pct_region": 40.0,
                                          "tecnologias": ["Fibra óptica"]}
    assert fuente["id"] == "subtel_internet_fija" and fuente["fecha_corte"] == "2026-09-01"
    assert fuente["leido"] == "2026-12-06" and fuente["certeza"].startswith("✔") and "≈" in fuente["certeza"]
    assert fuente["url"].endswith(".xlsx")


# ---------- lo precargado en el repo: las cuatro lentes ----------

LENTES = ("estacion-central", "mejillones", "calbuco", "colina")
DATOS = Path(__file__).resolve().parents[1] / "data" / "lentes"


@pytest.mark.parametrize("slug", LENTES)
def test_lentes_tienen_conectividad_con_fuente_y_fecha(slug):
    res = json.loads((DATOS / slug / "resumen.json").read_text(encoding="utf-8"))
    fuentes = {f["id"]: f for f in json.loads((DATOS / slug / "fuentes.json").read_text(encoding="utf-8"))}
    assert res["conectividad"]["residenciales"] > 0
    f = fuentes["subtel_internet_fija"]
    assert f["fecha_corte"] and f["leido"] and f["certeza"] and f["url"]


def test_ficha_de_la_demo_trae_capa_conectividad():
    from chatbot import demo
    _, res, leido = demo._datos_lente("mejillones")
    capas = {c["titulo"]: c["items"] for c in demo._ficha_lente("Mejillones", res, leido)["capas"]}
    items = capas["Conectividad"]
    assert items[0]["dato"] == "Internet fija en el hogar" and items[0]["fecha"]
    chips = [i for i in items if i.get("chip")]
    assert chips and all(i["certeza"] == "≈" and i["responsable"] == "SUBTEL" and i["fecha"] for i in chips)
    assert items[-1]["url"] == conectividad.RNC  # solo se enlaza: el RNC tiene captcha


def test_ficha_del_agente_suma_la_capa_conectividad_al_final():
    from hif.zona import contrato
    ficha = {"datos": [
        {"capa": "norma", "etiqueta": "Uso de suelo", "valor": "x", "fuente": "f", "certeza": "oficial"},
        {"capa": "conectividad", "etiqueta": "Internet fija en el hogar (SUBTEL)", "valor": "y", "fuente": "SUBTEL",
         "certeza": "oficial"}]}
    capas = contrato._ficha(ficha, ["norma"])["capas"]
    assert [c["titulo"] for c in capas][-1] == "Conectividad"


def test_peritaje_lee_la_lente_si_no_hay_tabla_nacional(monkeypatch):
    from hif.zona import cercanos, peritaje
    monkeypatch.setattr(cercanos, "de_comuna", lambda nombre, comuna: None)
    datos = {d.clave: d for d in peritaje.internet_fija("Calbuco")}
    assert datos["conectividad.internet_fija"].capa == "conectividad"
    assert datos["conectividad.internet_fija"].certeza == "oficial"
    assert datos["conectividad.proveedores"].certeza == "aproximado"
    assert "Los Lagos" in datos["conectividad.proveedores"].valor
