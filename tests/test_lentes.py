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
