"""Precarga de lentes (#35/#36): SEIA + SMA sin red, con CSV y registros mínimos."""
from __future__ import annotations

import json

from hif.lentes import precarga, seia, sma

CAB_UF = ("UnidadFiscalizableId;Nombre;RegionNombre;ComunaNombre;Latitud;Longitud;CategoriaEconomicaNombre;"
          "SubCategoriaEconomicaNombre;LinkSNIFA;InstrumentoSmaId;DescripcionCorta;DescripcionLarga;IdSea;"
          "SiglaInstrumento;LinkDocumentoExterno;FechaActualizacion")
CAB_SANC = ("ProcesoSancionId;Expediente;ProcesoSancionTipoNombre;ProcesoSancionEstado;FechaInicio;FechaTermino;"
            "ConfirmaPdC;MultaTotalUTA;LinkSNIFA;UnidadFiscalizableId;Nombre;RegionNombre;ComunaNombre;Latitud;"
            "Longitud;CategoriaEconomicaNombre;SubCategoriaEconomicaNombre;LinkSNIFA_UF;FechaActualizacion")
CAB_FISC = ("ProcesoFiscalizacionId;Expediente;Ano;Mes;OrganismoPublico;LinkSNIFA;UnidadFiscalizableId;Nombre;"
            "RegionNombre;ComunaNombre;Latitud;Longitud;CategoriaEconomicaNombre;SubCategoriaEconomicaNombre;"
            "LinkSNIFA_UF;FechaActualizacion")


def _csvs(tmp_path):
    uf = [CAB_UF,
          "10;PUERTO X;Antofagasta;Mejillones;-23.1;-70.4;Infraestructura Portuaria;Puerto;l10;1;RCA 1-2010;d;555.0;RCA;e;05-12-26",
          "11;PLANTA Y;Antofagasta;Mejillones;-23.2;-70.5;Energía;Termo;l11;2;RCA 2-2011;d;;RCA;e;05-12-26",
          "12;OTRA;Antofagasta;Estación Central;-33.4;-70.6;Vivienda;Edif;l12;3;RCA 3;d;777.0;RCA;e;05-12-26"]
    sanc = [CAB_SANC,
            "1;D-127-2020;Denuncia;Programa de Cumplimiento en ejecución;01-01-2020;;Sí;;s1;10;PUERTO X;A;Mejillones;-23.1;-70.4;P;P;l;x",
            "2;F-001-2015;Fiscalización;Terminado;01-01-2015;01-01-2016;No;12.5;s2;10;PUERTO X;A;MEJILLONES;-23.1;-70.4;P;P;l;x"]
    fisc = [CAB_FISC,
            "1;DFZ-2019-1;2019;3;SMA;f1;10;PUERTO X;A;Mejillones;-23.1;-70.4;P;P;l;x",
            "2;DFZ-2021-2;2021;11;SMA;f2;10;PUERTO X;A;Mejillones;-23.1;-70.4;P;P;l;x"]
    rutas = {}
    for nombre, filas in (("UF_Instrumentos", uf), ("Sancionatorios", sanc), ("Fiscalizaciones", fisc)):
        rutas[nombre] = tmp_path / f"{nombre}.csv"
        rutas[nombre].write_bytes("\n".join(filas).encode("iso-8859-1"))
    return rutas


SEIA = [
    {"EXPEDIENTE_ID": "555", "EXPEDIENTE_NOMBRE": "Ampliación Puerto X", "WORKFLOW_DESCRIPCION": "EIA",
     "TITULAR": "Puerto SA", "INVERSION_MM_FORMAT": "1.234,5000", "ESTADO_PROYECTO": "Aprobado",
     "EXPEDIENTE_URL_FICHA": "https://seia/555"},
    {"EXPEDIENTE_ID": "999", "EXPEDIENTE_NOMBRE": "Hidrógeno Verde Z", "WORKFLOW_DESCRIPCION": "EIA",
     "TITULAR": "H2 SpA", "INVERSION_MM_FORMAT": "30,0000", "ESTADO_PROYECTO": "En Calificación"},
]


def test_offset_avanza_10_filas_por_unidad():
    assert [seia.offset_para(i) for i in (0, 10, 100, 1000)] == [1, 2, 11, 101]


def test_normalizar_seia():
    p = seia.normalizar(SEIA[0])
    assert p["id"] == "555" and p["presentacion"] == "EIA" and p["inversion_mmusd"] == 1234.5
    assert seia.normalizar(SEIA[1])["link"].endswith("id_expediente=999")
    assert seia.leer_volcado({"data": SEIA}) == SEIA == seia.leer_volcado(SEIA)


def test_sma_filtra_comuna_sin_tildes_y_agrupa(tmp_path):
    rutas = _csvs(tmp_path)
    uf = sma.leer_csv(rutas["UF_Instrumentos"], "mejillones")
    assert {f["Nombre"] for f in uf} == {"PUERTO X", "PLANTA Y"}
    assert len(sma.leer_csv(rutas["UF_Instrumentos"], "Estacion Central")) == 1
    u = sma.unidades(uf, sma.leer_csv(rutas["Sancionatorios"], "Mejillones"),
                     sma.leer_csv(rutas["Fiscalizaciones"], "Mejillones"))
    puerto = u[0]
    assert puerto["nombre"] == "PUERTO X" and puerto["multa_total_uta"] == 12.5
    assert len(puerto["sancionatorios"]) == 2  # "MEJILLONES" en mayúsculas también cuenta
    assert puerto["fiscalizaciones"]["total"] == 2 and puerto["fiscalizaciones"]["ultimas"][0]["anio"] == "2021"
    assert puerto["instrumentos"][0]["id_sea"] == "555"


def test_escribir_une_por_idsea_con_certeza(tmp_path):
    res = precarga.escribir(tmp_path / "out", "mejillones", "Mejillones", SEIA, _csvs(tmp_path))
    geo = json.loads((tmp_path / "out" / "proyectos.geojson").read_text(encoding="utf-8"))
    por_id = {f["properties"]["id"]: f["properties"] for f in geo["features"]}
    assert por_id["555"]["certeza"] == "✔" and (por_id["555"]["lat"], por_id["555"]["lon"]) == (-23.1, -70.4)
    assert por_id["555"]["multa_total_uta"] == 12.5
    assert por_id["999"]["certeza"] == "≈"  # sin unidad SMA: centroide
    assert por_id["11"]["tipo"] == "unidad_sma"  # unidad sin proyecto SEIA también va al mapa
    assert all({"lat", "lon", "certeza"} <= f["properties"].keys() for f in geo["features"])
    assert res["seia"]["en_calificacion"] == 1
    [pvh] = res["promesa_vs_historial"]
    assert pvh["unidad"] == "PUERTO X" and pvh["proyectos_seia"][0]["id_seia"] == "555"
    assert "crudo" not in json.loads((tmp_path / "out" / "seia_proyectos.json").read_text(encoding="utf-8"))[0]
    assert {f.name for f in (tmp_path / "out").iterdir()} >= {"resumen.json", "fuentes.json", "sma_unidades.json"}


# --- SINCA, Censo, relaves y demo ---------------------------------------------------------------------------
import zipfile  # noqa: E402

from hif.lentes import censo, demo, sinca  # noqa: E402

CSV_SINCA = """FECHA (YYMMDD);HORA (HHMM);Registros validados;Registros preliminares;Registros no validados;
250101;0000;10,5;;;
250102;0000;;140;;
260101;0000;;;20;
260102;0000;;;;
"""


def test_sinca_csv_prefiere_validado_y_resume_contra_norma():
    filas = sinca.leer_csv_diario(CSV_SINCA)
    assert filas == [("2025-01-01", 10.5, "validado"), ("2025-01-02", 140.0, "preliminar"),
                     ("2026-01-01", 20.0, "no validado")]
    r = sinca.resumir("PM10", filas)
    assert r["unidad"] == "µg/m³N" and r["primer_dato"] == "2025-01-01" and r["ultimo_dato"] == "2026-01-01"
    assert r["por_anio"]["2025"]["dias_sobre_norma_diaria"] == 1 and r["por_anio"]["2025"]["sobre_norma_anual"]
    assert r["registros"] == {"validado": 1, "preliminar": 1, "no validado": 1}


def test_utm_a_latlon():
    assert sinca.utm_a_latlon(500000, 10000000, 19) == (0.0, -69.0)  # meridiano central del huso 19 en el ecuador
    lat, lon = sinca.utm_a_latlon(352064, 7444407, 19)
    assert abs(lat + 23.1) < 0.01 and abs(lon + 70.44) < 0.01


def test_estaciones_de_la_comuna_y_calibracion():
    html = ('<tr><td><a href="/index.php/estacion/index/id/1">Jardín Infantil</a></td><td>Mejillones</td></tr>'
            '<tr><td><a href="/index.php/estacion/index/id/9">Otra</a></td><td>Antofagasta</td></tr>')

    class C:
        def get(self, _):
            return type("R", (), {"text": html})()
    assert sinca.estaciones_comuna(C(), "II", "mejillones") == [{"id": "1", "nombre": "Jardín Infantil"}]
    # La UTM de la ficha manda (calza con el terreno); el mapa en línea de SINCA corre Mejillones ~440 m al noreste.
    est = [{"key": "209", "lat_utm": -23.1024, "lon_utm": -70.4445}, {"key": "252", "lat_utm": -23.1052, "lon_utm": -70.4418},
           {"key": "300", "lat_utm": None, "lon_utm": None}, {"key": "400", "lat_utm": None, "lon_utm": None}]
    sinca.ubicar(est, {"209": {"latitud": -23.0988, "longitud": -70.4427}, "300": {"latitud": -33.45, "longitud": -70.66}})
    assert est[0]["certeza"] == "✔" and (est[0]["lat"], est[0]["lon"]) == (-23.1024, -70.4445)
    assert "se usa la de la ficha" in est[0]["nota_ubicacion"]          # el mapa la ponía ~440 m más allá
    assert est[1]["certeza"] == "✔" and est[1]["lat"] == -23.1052 and "nota_ubicacion" not in est[1]
    assert est[2]["certeza"] == "≈" and est[2]["lat"] == -33.45          # sin UTM: el mapa, aproximado
    assert est[3]["certeza"] == "?" and est[3]["lat"] is None


def _xlsx(ruta, filas):
    """xlsx mínimo de una hoja, con cadenas en línea."""
    def celda(i, j, v):
        ref = f"{chr(65 + j)}{i + 1}"
        return (f'<c r="{ref}"><v>{v}</v></c>' if isinstance(v, (int, float))
                else f'<c r="{ref}" t="inlineStr"><is><t>{v}</t></is></c>')
    hoja = "".join(f'<row r="{i + 1}">' + "".join(celda(i, j, v) for j, v in enumerate(f)) + "</row>"
                   for i, f in enumerate(filas))
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {ns} xmlns:r="http://schemas.openxmlformats.org/officeDocument/'
                   '2006/relationships"><sheets><sheet name="2" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
                   'relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {ns}><sheetData>{hoja}</sheetData></worksheet>")


def test_censo_lee_xlsx_y_resume(tmp_path):
    _xlsx(tmp_path / "D1.xlsx", [["2. Población censada según comuna."],
                                 ["Código comuna", "Comuna", "Población censada", "Hombres", "Mujeres"],
                                 [2102, "Mejillones", 14084, 7021, 7063], [2101, "Antofagasta", 1, 1, 0]])
    _xlsx(tmp_path / "V1.xlsx", [["6. Hogares según comuna."], ["Comuna", "Hogares censados"], ["MEJILLONES", 4740]])
    tablas = censo.comuna({"D1": tmp_path / "D1.xlsx", "V1": tmp_path / "V1.xlsx"}, "Mejillones")
    r = censo.resumen(tablas)
    assert (r["poblacion"], r["hombres"], r["hogares"]) == (14084, 7021, 4740)


def test_demo_responde_las_tres_preguntas(tmp_path):
    destino = tmp_path / "out"
    precarga.escribir(destino, "mejillones", "Mejillones", SEIA, _csvs(tmp_path))
    aire = {"estaciones_en_comuna": 1, "parametros_medidos_hoy_en_comuna": ["NO₂"],
            "parametros_que_se_dejaron_de_medir_en_comuna": ["SO₂"], "estaciones": [{
                "nombre": "Est", "propietario": "X", "en_comuna": True, "activa": True, "distancia_km": 1,
                "certeza": "✔", "url": "u", "parametros": [
                    {"codigo": "0003", "parametro": "NO₂", "unidad": "ppbv", "norma": sinca.NORMAS["0003"],
                     "primer_dato": "2020-01-01", "ultimo_dato": "2026-11-30",
                     "por_anio": {"2026": {"dias": 300, "promedio": 4.2, "max_diario": 9}}}]}]}
    precarga.escribir_aire(destino, aire)
    r = demo.respuestas(destino, 2026)
    assert len(r) == 3 and (destino / "demo.json").exists()
    assert "Hidrógeno Verde Z" in r[0]["texto"] and r[0]["en_calificacion"][0]["id"] == "999"
    assert "D-127-2020, con un programa de cumplimiento en ejecución" in r[1]["texto"]
    abiertos = r[1]["texto"].split("Abiertos hoy:")[1].split(".")[0]
    assert "F-001-2015" not in abiertos  # terminado: no va entre los abiertos aunque sea de la misma unidad
    assert "Terminados: 1 " in r[1]["texto"] and "Multas registradas en SNIFA: 12,5 UTA." in r[1]["texto"]
    assert "NO₂ 4.2 ppbv" in r[2]["texto"] and "SO₂" in r[2]["texto"]
    fuentes = {f["id"] for f in json.loads((destino / "fuentes.json").read_text(encoding="utf-8"))}
    assert fuentes == {"seia", "sma", "sinca"}


# --- DGA ------------------------------------------------------------------------------------------------------
from hif.lentes import dga  # noqa: E402

CAB_DGA = ["N°", "Código de \nExpediente", "Comuna", "Nombre Solicitante",
           "Fecha de Resolución/ Envío al Juez/ Inscripción C.B.R.", "Tipo Derecho", "Naturaleza del Agua",
           "Clasificación Fuente", "Uso del Agua", "Ejercicio del Derecho", "Caudal Anual Prom", "Unidad de Caudal",
           "UTM Norte Captación (m)", "UTM Este Captación (m)", "Huso", "Datum", "Latitud Captación", "Datum"]


class _HojaFalsa:
    def __init__(self, filas):
        self.filas, self.nrows = filas, len(filas)

    def row_values(self, i):
        return self.filas[i]


def test_dga_lee_comuna_y_convierte_caudal(monkeypatch, tmp_path):
    import xlrd
    filas = [[""] * len(CAB_DGA), CAB_DGA,
             [1.0, "ND-0203-1", "Mejillones  ", "SANITARIA X", "07/08/2006", "Consuntivo", "Subterranea", "Acuifero",
              "Otros Usos", "Permanente", "2,5000", "Lt/s", "7444007.5", "353483.4", "19", "1956", "", ""],
             [2.0, "ND-0203-2", "MEJILLONES", "MINERA Y", "01/01/2010", "No Consuntivo", "Superficial", "Rio",
              "Riego", "Eventual", "31,536", "m3/año", "0.0", "0.0", "", "", "", ""],
             [3.0, "ND-0203-3", "Antofagasta", "OTRO", "", "Consuntivo", "Subterranea", "", "", "", "100", "Lt/s",
              "", "", "", "", "", ""]]
    monkeypatch.setattr(xlrd, "open_workbook", lambda _: type("L", (), {"sheet_by_index": lambda self, i: _HojaFalsa(filas)})())
    der = dga.leer(tmp_path / "x.xls", "Mejillones")
    assert [d["expediente"] for d in der] == ["ND-0203-1", "ND-0203-2"]
    assert der[0]["fecha_resolucion"] == "07/08/2006" and der[0]["caudal_l_s"] == 2.5
    assert der[0]["certeza"] == "≈" and abs(der[0]["lat"] + 23.1) < 0.02  # datum 1956: aproximada
    assert der[1]["caudal_l_s"] == 0.001 and der[1]["certeza"] == "?"  # 31,536 m³/año = 0,001 l/s; sin UTM
    r = dga.resumen(der, [{"nombre": "Planta Desalinizadora Z", "estado": "Aprobado", "tipologia_descripcion": ""},
                          {"nombre": "Puerto", "estado": "Aprobado", "tipologia_descripcion": ""}])
    assert r["derechos"] == 2 and r["por_naturaleza_l_s"]["Subterranea"] == 2.5
    assert [d["nombre"] for d in r["desaladoras_seia"]] == ["Planta Desalinizadora Z"]


def test_demo_agua_es_la_cuarta_pregunta(tmp_path):
    destino = tmp_path / "out"
    precarga.escribir(destino, "mejillones", "Mejillones", SEIA, _csvs(tmp_path))
    precarga.escribir_agua(destino, [{"titular": "SANITARIA X", "tipo": "Consuntivo", "naturaleza": "Subterranea",
                                      "uso": "", "caudal_l_s": 9.6}])
    r = demo.respuestas(destino, 2026)
    assert len(r) == 4 and r[3]["pregunta"] == demo.PREGUNTA_AGUA
    assert "9,6 l/s" in r[3]["texto"] and "subterránea" in r[3]["texto"] and "Sanitaria X" in r[3]["texto"]


def test_relaves_en_el_geojson_sin_pisar_el_tipo_ni_duplicar(tmp_path):
    destino = tmp_path / "out"
    precarga.escribir(destino, "mejillones", "Mejillones", SEIA, _csvs(tmp_path))
    geo_ruta = destino / "proyectos.geojson"
    geo = json.loads(geo_ruta.read_text(encoding="utf-8"))
    geo["features"].append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [-70.3, -22.7]},
                            "properties": {"tipo": "TRANQUE DE RELAVE", "origen_ubicacion": "Catastro de relaves 2026 (WGS84)"}})
    geo_ruta.write_text(json.dumps(geo), encoding="utf-8")  # así quedó con el error de antes
    datos = {"en_comuna": 1, "radio_km": 25, "por_estado": {"INACTIVO": 1}, "depositos": [
        {"id": 1, "instalacion": "MICHILLA", "empresa": "MINERA", "tipo_deposito": "TRANQUE DE RELAVE",
         "estado": "INACTIVO", "comuna": "Mejillones", "en_comuna": True, "tonelaje_autorizado_t": 1,
         "lat": -22.74, "lon": -70.29, "certeza": "✔"}]}
    for _ in range(2):
        precarga.escribir_relaves(destino, datos)
    tipos = [f["properties"]["tipo"] for f in json.loads(geo_ruta.read_text(encoding="utf-8"))["features"]]
    assert tipos.count("deposito_relaves") == 1 and "TRANQUE DE RELAVE" not in tipos


def test_seia_reintenta_y_baja_a_paginas_chicas(monkeypatch):
    import httpx
    llamadas = []

    def post(self, url, data):
        llamadas.append(int(data["limit"]))
        if int(data["limit"]) > 100:
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
        filas = [{"EXPEDIENTE_ID": str(i)} for i in range(int(data["offset"]) * 10 - 10, int(data["offset"]) * 10 + 90)]
        cuerpo = json.dumps({"data": [f for f in filas if int(f["EXPEDIENTE_ID"]) < 150], "recordsTotal": "150"})
        return httpx.Response(200, content=cuerpo.encode("iso-8859-1"))

    monkeypatch.setattr(httpx.Client, "post", post)
    monkeypatch.setattr(httpx.Client, "get", lambda self, url: httpx.Response(200))
    monkeypatch.setattr(seia.time, "sleep", lambda s: None)
    registros = seia.descargar(1361)
    assert llamadas[:3] == [1000, 1000, 1000] and set(llamadas[3:]) == {100}
    assert len(registros) == 150 and len({r["EXPEDIENTE_ID"] for r in registros}) == 150


def test_sinca_series_desde_los_noventa():
    filas = sinca.leer_csv_diario("cab\n970719;0000;5;;;\n260101;0000;6;;;\n")
    assert [f[0] for f in filas] == ["1997-07-19", "2026-01-01"]


def test_unidad_sma_lejana_no_ubica_al_proyecto(tmp_path):
    rutas = _csvs(tmp_path)
    uf = rutas["UF_Instrumentos"].read_text(encoding="iso-8859-1")
    # la unidad del proyecto 555 queda en Santiago (~1.100 km de Mejillones)
    rutas["UF_Instrumentos"].write_bytes(uf.replace("10;PUERTO X;Antofagasta;Mejillones;-23.1;-70.4",
                                                    "10;PUERTO X;Antofagasta;Mejillones;-33.45;-70.66").encode("iso-8859-1"))
    precarga.escribir(tmp_path / "out", "mejillones", "Mejillones", SEIA, rutas, centro=(-23.09, -70.41))
    geo = json.loads((tmp_path / "out" / "proyectos.geojson").read_text(encoding="utf-8"))
    p = next(f["properties"] for f in geo["features"] if f["properties"].get("id") == "555")
    assert p["certeza"] == "≈" and (p["lat"], p["lon"]) == (-23.09, -70.41) and "fuera de la comuna" in p["origen_ubicacion"]
    assert all(abs(f["properties"]["lat"] + 23.1) < 1 for f in geo["features"])  # nada lejos en el mapa
