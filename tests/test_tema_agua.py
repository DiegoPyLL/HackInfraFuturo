"""Temas de agua del globo (#106 calidad del agua, #107 alcantarillado). Sin red: leen data/lentes/<slug>/."""
import pytest

from hif.lentes import calidad_agua as precarga
from hif.zona import herramientas, lentes
from hif.zona.temas import Zona, alcantarillado, calidad_agua


@pytest.fixture(autouse=True)
def sin_firecrawl(monkeypatch):
    from hif.zona import paginas
    monkeypatch.setattr(paginas, "disponible", lambda: False)


def zona(slug: str) -> Zona:
    p = lentes.precargas()[slug]
    return Zona(slug=slug, comuna=p["comuna"], lente=p["lente"], fecha=p["generado"])


def _por_id(capa: dict) -> dict[str, dict]:
    return {f["properties"]["id"]: f["properties"] for f in capa["geojson"]["features"]}


# ---------- #107 alcantarillado ----------

def test_tipo_separa_aguas_servidas_de_riles_y_agua_potable():
    assert alcantarillado.tipo({"nombre": "PTAS CHAMISERO", "subcategoria": "Planta de Tratamiento de Aguas Servidas"}) \
        == "planta_aguas_servidas"
    assert alcantarillado.tipo({"nombre": "PLANTA DE TRATAMIENTO DE AGUAS SERVIDAS EL ALGARROBAL",
                                "subcategoria": "Conjunto habitacional"}) == "planta_aguas_servidas"
    assert alcantarillado.tipo({"nombre": "EMISARIO SUBMARINO INVERSYSTEM S.A",
                                "subcategoria": "Elaboración y procesado de recursos hidrobiológicos"}) == "emisario"
    for nombre, sub in (("TECBOLT S.A. (SISTEMA DE TRATAMIENTO DE RILES)", "Planta de tratamiento de RILes"),
                        ("AGUA POTABLE COLINA", "Sistema de agua potable"),
                        ("RELLENO SANITARIO DE MEJILLONES", "Relleno sanitario")):
        assert alcantarillado.tipo({"nombre": nombre, "subcategoria": sub}) is None


def test_historial_dice_rca_fiscalizaciones_y_sanciones():
    u = {"instrumentos": [{"sigla": "RCA", "descripcion": "RCA 636-2007-XIII"}, {"sigla": "RCA", "descripcion": "RCA -1998-XIII"},
                          {"sigla": "NE", "descripcion": "NE 38-2011"}],
         "fiscalizaciones": {"total": 3, "por_anio": {"2019": 1, "2025": 2}},
         "sancionatorios": [{"estado": "Terminado - Sanción"}], "multa_total_uta": 120.5}
    texto = alcantarillado.historial(u)
    assert texto == ("SMA: 2 RCA (636/2007, de 1998), 3 fiscalizaciones (2019–2025), 1 procedimiento sancionatorio "
                     "(multas por 120,5 UTA).")
    assert "sin fiscalizaciones" in alcantarillado.historial({"instrumentos": [], "fiscalizaciones": {}})


def test_capa_alcantarillado_de_colina_trae_sus_plantas_con_historial():
    capa = alcantarillado.capas(zona("colina"))[0]
    assert capa["id"] == "alcantarillado" and capa["visible"] is False and capa["fuente"].startswith("SMA")
    props = _por_id(capa)
    assert len(props) == 6 and {p["tipo"] for p in props.values()} == {"planta_aguas_servidas"}
    pan = props["alcantarillado:9173"]
    assert pan["detalle"].startswith("Planta de tratamiento de aguas servidas · SMA: 2 RCA (636/2007, 539/2001)")
    assert pan["url"].endswith("/9173") and pan["color"] == alcantarillado.COLOR["planta_aguas_servidas"]
    assert pan["fecha"] and pan["certeza"] == "✔"
    assert "Servicios Sanitarios Rurales (Ley 20.998)" in capa["nota"] and "sin alcantarillado" not in capa["nota"]


def test_capa_alcantarillado_mar_e_industria():
    calbuco = _por_id(alcantarillado.capas(zona("calbuco"))[0])
    assert calbuco["alcantarillado:6523"]["tipo"] == "planta_aguas_servidas"  # Essal Calbuco
    assert "residuos industriales" in calbuco["alcantarillado:6442"]["detalle"]  # emisario de una pesquera
    assert "alcantarillado:6445" not in calbuco  # emisario con coordenadas a más de 60 km: mal ubicado
    mejillones = _por_id(alcantarillado.capas(zona("mejillones"))[0])
    assert list(mejillones) == ["alcantarillado:2728"]
    assert "Emisario de aguas servidas" in mejillones["alcantarillado:2728"]["detalle"]
    assert "2 fiscalizaciones (2019–2025)" in mejillones["alcantarillado:2728"]["detalle"]


def test_sin_plantas_la_capa_lo_dice_y_sin_precarga_no_hay_capa():
    capa = alcantarillado.capas(zona("punta-arenas"))[0]
    assert capa["total"] == 0 and "no registra plantas" in capa["nota"]
    assert alcantarillado.capas(Zona(slug="", comuna="Ñuñoa", lente="ciudad")) == []


def test_en_el_gran_santiago_se_ven_las_plantas_de_toda_la_ciudad():
    # Estación Central no tiene plantas propias: en el Gran Santiago la capa junta las de sus 34 comunas
    capa = alcantarillado.capas(zona("estacion-central"))[0]
    assert capa["total"] > 0 and "no registra plantas" not in capa["nota"]
    assert len(set(_por_id(capa))) == capa["total"]  # sin repetidas


def test_el_radio_no_corta_las_plantas():
    z = zona("colina")
    cerca = Zona(slug=z.slug, comuna=z.comuna, lente=z.lente, fecha=z.fecha, lat=-33.2924, lon=-70.6971, radio_m=500)
    ids = set(_por_id(alcantarillado.capas(cerca)[0]))
    assert "alcantarillado:9173" in ids  # Pan de Azúcar, en el punto
    assert "alcantarillado:18238" in ids  # Reina Norte, a 11 km: el radio es para contar, no para esconder


def test_territorio_operacional_con_cobertura_de_la_localidad():
    plantas, territorio = alcantarillado.capas(zona("calbuco"))
    assert territorio["id"] == "alcantarillado_territorio" and territorio["certeza"] == "aproximado"
    assert territorio["visible"] is False and territorio["fuente"].startswith("SISS")
    calbuco = _por_id(territorio)["siss:31"]
    assert calbuco["nombre"] == "Calbuco (Suralis)" and calbuco["certeza"] == "≈" and calbuco["fecha"] == "2024-12-31"
    assert "alcantarillado 82,1 % (635 inmuebles sin conectar)" in calbuco["detalle"]
    assert "Servicios Sanitarios Rurales (Ley 20.998)" in territorio["nota"] and "red concesionada" in territorio["nota"]
    sin = _por_id(alcantarillado.capas(zona("estacion-central"))[1])["siss:80"]  # COSSBO no informó 2024
    assert "sin cobertura 2024" in sin["detalle"]


def test_porcentaje_no_promete_el_cien():
    assert alcantarillado._pct(0.9995) == "99,9 %" and alcantarillado._pct(1.0) == "100 %"
    assert alcantarillado._pct(None) == "?"


# ---------- #106 calidad del agua ----------

def test_color_norma_igual_al_globo():
    assert calidad_agua.color_norma(None) == calidad_agua.SIN_RESULTADO
    assert calidad_agua.color_norma(0.49) == "#1f9d55"
    assert calidad_agua.color_norma(0.5) == "#f2a600"
    assert calidad_agua.color_norma(1.0) == "#dc3c3d"


def test_capa_calidad_agua_colorea_lo_medido_y_deja_gris_lo_demas():
    capa, = calidad_agua.capas(zona("calbuco"))
    assert capa["id"] == "calidad_agua" and capa["visible"] is False and capa["fecha"]
    props = _por_id(capa)
    poal = [p for i, p in props.items() if i.startswith("poal:")]
    assert len(poal) == 3 and all(p["color"] == "#1f9d55" for p in poal)
    assert all("NCh 1333" in p["detalle"] and p["fecha"] == "2006-10-13" for p in poal)
    dga = [p for i, p in props.items() if i.startswith("dga:")]
    assert dga and all(p["color"] == calidad_agua.SIN_RESULTADO and "se piden a la DGA" in p["detalle"] for p in dga)


def test_celda_con_medicion_cita_fuente_fecha_y_norma():
    celda, = calidad_agua.celdas(zona("calbuco"))
    assert celda["dimension"] == "agua" and celda["indicador"] == "Calidad del agua (DGA · POAL)"
    assert celda["certeza"] == "aproximado" and celda["fecha"] == "2006-10-13" and celda["fuente"].startswith("DIRECTEMAR")
    assert "bajo el límite de 1.000 de la NCh 1333" in celda["valor"]
    assert "2006" in celda["nota"] and "DGA" in celda["nota"]


def test_celda_sin_resultados_nombra_la_estacion_y_trae_la_solicitud():
    celda, = calidad_agua.celdas(zona("estacion-central"))
    assert celda["valor"] == "Sin dato" and celda["certeza"] == "sin_dato"
    assert "Pozo Parque O'Higgins" in celda["nota"] and "consultada el" in celda["nota"]
    assert celda["solicitud"]["destinatario"].startswith("Dirección General de Aguas")
    assert "05730044" in celda["solicitud"]["borrador"]
    colina, = calidad_agua.celdas(zona("colina"))
    assert colina["solicitud"] and "Colina" in colina["nota"]


def test_sin_estaciones_en_la_costa_se_pide_el_poal():
    celda, = calidad_agua.celdas(zona("mejillones"))
    assert celda["valor"] == "Sin dato" and "no tiene estaciones" in celda["nota"]
    assert celda["solicitud"]["destinatario"].startswith("Dirección General del Territorio Marítimo")
    assert calidad_agua.capas(zona("mejillones"))[0]["total"] == 0


def test_sin_precarga_sin_capa_y_celda_sin_dato():
    z = Zona(slug="", comuna="Ñuñoa", lente="ciudad")
    assert calidad_agua.capas(z) == []
    celda, = calidad_agua.celdas(z)
    assert celda["valor"] == "Sin dato" and "Ñuñoa" in celda["solicitud"]["borrador"]


def test_estaciones_dga_desde_atributos_del_servicio():
    feats = precarga.estaciones_dga([
        {"COD_BNA": "05730044", "NOM_ESTACION": 'Pozo Parque O"Higgins', "COMUNA": "Comuna de Santiago",
         "VIGENCIA": "Vigentes", "FECHA_INSTALACION": 1444089600000, "FECHA_SUSPENSION": None, "LATITUD": -33.466,
         "LONGITUD": -70.661, "NOM_SUBC": "Mapocho Bajo", "FECHA_ACTUALIZACION": 1656633600000},
        {"COD_BNA": "x", "NOM_ESTACION": "Sin coordenadas", "LATITUD": None, "LONGITUD": None}])
    p, = [f["properties"] for f in feats]
    assert p["nombre"] == "Pozo Parque O'Higgins" and p["medio"] == "pozo de agua subterránea"
    assert p["vigente"] is True and p["desde"] == "2015-10-06" and p["actualizado"] == "2022-07-01"
    assert p["comuna"] == "Santiago" and p["razon_norma"] is None and feats[0]["geometry"]["coordinates"] == [-70.661, -33.466]


def test_precarga_trae_sus_metadatos_de_fuente():
    datos = herramientas._leer("calbuco", "calidad_agua.geojson")
    fuentes = {f["id"]: f for f in datos["metadatos"]["fuentes"]}
    for f in fuentes.values():
        assert f["url"] and f["fecha_corte"] and f["fecha_consulta"] and f["certeza"]
    assert set(fuentes) == {"dga_calidad", "poal"}


# ---------- en el globo y el tablero ----------

def test_las_capas_y_la_celda_llegan_a_las_herramientas():
    m = herramientas.buscar_proyectos("industria", -33.2784, -70.6970, comuna="Colina", permisos=[])
    ids = {c["id"] for c in m["capas"]}
    assert {"alcantarillado", "alcantarillado_territorio", "calidad_agua"} <= ids
    t = herramientas.indicadores("industria", "Colina")
    assert any(c["indicador"] == "Calidad del agua (DGA)" and c["dimension"] == "agua" for c in t["tablero"])
