"""Pruebas sin red de scripts/redactar_solicitud_sernapesca.py."""
import importlib.util
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))  # el script importa precargar_areas_protegidas desde su carpeta
spec = importlib.util.spec_from_file_location("redactar_solicitud_sernapesca",
                                              RAIZ / "scripts" / "redactar_solicitud_sernapesca.py")
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)

YAML = (RAIZ / "laleyclara" / "config" / "transparencia.yaml").read_text(encoding="utf-8")
PUNTO = {"type": "Point", "coordinates": [-73.13, -41.77]}


def _concesion(codigo, titular, lat, lon, salmon=True, estado="otorgada"):
    return {"properties": {"N_CODIGOCENTRO": codigo, "TITULAR": titular, "TOPONIMIO": "PUNTA CAICAÉN, ISLA CALBUCO",
                           "COMUNA": "CALBUCO", "lat": lat, "lon": lon, "salmonidos": salmon, "estado_lente": estado,
                           "sma_sancionatorios": []}}


def test_datos_legales_iguales_al_yaml_verificado():
    for linea in rs.PLANTILLA.split("\n"):
        assert linea.strip() in YAML, linea
    for plazo in rs.PLAZOS:
        assert plazo in YAML.replace("\n", " "), plazo
    assert rs.LEY in YAML and rs.URL_LEY in YAML and rs.PORTAL["url"] in YAML


def test_seleccion_por_distancia_y_filtros():
    concesiones = [
        _concesion(100167, "MOWI CHILE S.A.", -41.771, -73.131),                  # ~0,1 km
        _concesion(100185, "AUSTRALIS AGUA DULCE S.A.", -41.80, -73.13),          # ~3,3 km: fuera
        _concesion(100200, "CULTIVOS X LTDA.", -41.771, -73.131, salmon=False),   # choritos: fuera
        _concesion(100300, "SALMONES Y S.A.", -41.771, -73.131, estado="en_tramite"),  # solicitud: fuera
    ]
    centros = rs.centros_cercanos(concesiones, PUNTO, 2.0)
    assert [c["codigo"] for c in centros] == ["100167"]


def test_no_nombra_personas_naturales():
    assert rs.titular("ABARCA CASTELLI, OCTAVIO AGUSTINO") == rs.PERSONA
    assert rs.titular("SIND. TRAB. LOS CISNES DE AUCHA AGUANTAO") == "SIND. TRAB. LOS CISNES DE AUCHA AGUANTAO"
    for empresa in ("MOWI CHILE S.A.", "AQUACHILE SPA", "AQUACHILE MAULLIN LTDA.", "SOTO MANSILLA Y CIA LTDA"):
        assert rs.titular(empresa) == empresa
    centros = rs.centros_cercanos([_concesion(1, "PEREZ SOTO, JUANA", -41.771, -73.131)], PUNTO, 2.0)
    borrador = rs.redactar(centros, "a menos de 2 km de mi domicilio")
    assert "PEREZ" not in borrador and "JUANA" not in borrador
    assert "titular persona natural" in borrador


def test_borrador_cumple_art_12_sin_datos_del_usuario():
    centros = rs.centros_cercanos([_concesion(100167, "MOWI CHILE S.A.", -41.771, -73.131)], PUNTO, 2.0)
    b = rs.redactar(centros, "a menos de 2 km de mi domicilio", desde=2018)
    assert b.startswith("A: Servicio Nacional de Pesca y Acuicultura")              # art. 12 d): órgano
    assert "[TU NOMBRE]" in b and "[TU DIRECCIÓN]" in b                             # art. 12 a): los pone la persona
    assert "Código de centro 100167: MOWI CHILE S.A., Punta Caicaén, Isla Calbuco." in b  # art. 12 b): qué se pide
    assert "desde el 1 de enero de 2018" in b and "comuna de Calbuco" in b
    assert "artículo 13" in b and "divisibilidad" in b


def test_referencia_humedal_urbano():
    area = {"tipo": "Humedal urbano declarado (Ley 21.202)", "nombre": "Caicaén",
            "atributos": {"RESOLUCION": "RE N° 1029/ 2021"}}
    assert rs.referencia_area(area, 2) == ("a menos de 2 km del humedal urbano Caicaén, declarado por la Resolución "
                                           "Exenta N° 1029 de 2021 del Ministerio del Medio Ambiente")


def test_guardar_accion_reemplaza_por_id(tmp_path):
    (tmp_path / "acciones.json").write_text(json.dumps([{"id": "otra"}, {"id": rs.ID_ACCION, "v": 1}]), encoding="utf-8")
    rs.guardar_accion(tmp_path, {"id": rs.ID_ACCION, "v": 2})
    acciones = json.loads((tmp_path / "acciones.json").read_text(encoding="utf-8"))
    assert [a["id"] for a in acciones] == ["otra", rs.ID_ACCION] and acciones[1]["v"] == 2
