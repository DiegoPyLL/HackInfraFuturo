"""Privacidad de los reportes de vecinos (issue #100, Ley 21.719): nombres, ubicación y plazo de conservación."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from hif import calle
from hif.privacidad import ocultar_nombres

CALBUCO = (-41.77312, -73.13288)
ESTACION_CENTRAL = (-33.45367, -70.69041)
ZONAS = [(-41.78019, -73.158439, "mar"), (-33.45865, -70.6980238, "ciudad")]


@pytest.fixture(autouse=True)
def datos_temporales(tmp_path, monkeypatch):
    monkeypatch.setattr(calle, "REPORTES", tmp_path / "reportes.jsonl")
    return tmp_path


# ---------- nombres ----------

def test_oculta_nombres_despues_de_un_rol_o_tratamiento():
    assert ocultar_nombres("El capataz Juan Pérez nos gritó") == "El capataz [NOMBRE] nos gritó"
    assert ocultar_nombres("Hablé con don Pedro y con la vecina María José Soto") == \
        "Hablé con don [NOMBRE] y con la vecina [NOMBRE]"
    assert ocultar_nombres("Sra. Rosa dijo que no") == "Sra. [NOMBRE] dijo que no"
    assert ocultar_nombres("el alcalde Vodanovic dijo que no") == "el alcalde [NOMBRE] dijo que no"
    assert ocultar_nombres("Dr. Soto y el maestro Luis") == "Dr. [NOMBRE] y el maestro [NOMBRE]"


@pytest.mark.parametrize("texto", [
    "don Juan O'Ryan reclamó",              # apellido con apóstrofo
    "don Pedro de la Fuente reclamó",       # apellido con «de la»
    "la vecina María-José Soto reclamó",    # nombre compuesto con guion
    "la vecina María de los Ángeles reclamó",
    "don Pedro y Juan Soto reclamó",        # dos nombres unidos por «y»
])
def test_no_deja_pedazos_del_nombre(texto):
    assert ocultar_nombres(texto).endswith("[NOMBRE] reclamó"), ocultar_nombres(texto)


@pytest.mark.parametrize("texto", [
    "Vivo en Estación Central, cerca de Calbuco",
    "Vivo en Calle Pedro de Valdivia",
    "La obra está frente a la Plaza O'Higgins",
    "Vivo en Avenida Libertador Bernardo O'Higgins",
    "el alcalde dijo que iba a venir",
    "el jefe llegó tarde", "el guardia no hace nada", "el ingeniero de la obra no contesta",
    "el vecino de Calle Pedro de Valdivia también reclamó",
    "La micro deja en calle Don Bosco",     # tratamiento que es parte del nombre de un lugar
    "Frente a la Escuela Doña Isabel",
    "Vivo en Villa Presidente Ríos",
    "Llamé al guardia Nadie vino",          # la transcripción perdió el punto
])
def test_no_toca_lugares_ni_roles_sin_nombre(texto):
    assert ocultar_nombres(texto) == texto


def test_limites_conocidos_de_la_heuristica():
    """Lo que se le escapa: un nombre sin rol ni tratamiento, o en minúsculas. Por eso el aviso pide no nombrar."""
    assert ocultar_nombres("Juan Pérez nos gritó") == "Juan Pérez nos gritó"
    assert ocultar_nombres("el capataz juan pérez nos gritó") == "el capataz juan pérez nos gritó"


def test_el_reporte_se_guarda_sin_nombres():
    r = calle.procesar_reporte(texto="El capataz Juan Pérez trabaja de noche, mucho ruido", lat=ESTACION_CENTRAL[0],
                               lon=ESTACION_CENTRAL[1], lente="ciudad", cercanos=lambda *a: [], guardar=False)
    assert r["texto"] == "El capataz [NOMBRE] trabaja de noche, mucho ruido"
    assert r["tema"] == "ruido"  # se clasifica con el texto original


# ---------- ubicación ----------

def test_redondeo_mas_grueso_fuera_de_la_ciudad():
    assert calle.redondear(*ESTACION_CENTRAL, rural=False) == (-33.454, -70.69)
    assert calle.redondear(*CALBUCO, rural=True) == (-41.775, -73.135)


def test_rural_por_la_lente_o_por_el_territorio():
    assert calle.es_rural(*CALBUCO, "mar", ZONAS)
    assert calle.es_rural(*CALBUCO, "ciudad", ZONAS)  # en Calbuco, aunque el reporte diga ciudad
    assert not calle.es_rural(*ESTACION_CENTRAL, "ciudad", ZONAS)
    assert not calle.es_rural(0.0, 0.0, "ciudad", ZONAS)  # lejos de todo territorio: según la lente


def test_se_redondea_antes_de_guardar(datos_temporales, monkeypatch):
    monkeypatch.setattr(calle, "_zonas", lambda: ZONAS)
    proyecto = {"id": "p1", "nombre": "Centro de cultivo", "lente": "mar", "lat": -41.7700, "lon": -73.1300}
    calle.procesar_reporte(texto="Hay salmones muertos en la playa", lat=CALBUCO[0], lon=CALBUCO[1], lente="ciudad",
                           cercanos=lambda *a: [proyecto])
    guardado = json.loads(calle.REPORTES.read_text(encoding="utf-8"))
    assert (guardado["lat"], guardado["lon"]) == (-41.775, -73.135)
    assert guardado["proyecto"]["distancia_m"] % 500 == 0  # la distancia al proyecto no delata el punto


def test_el_mapa_muestra_la_ubicacion_redondeada(datos_temporales, monkeypatch):
    """Un reporte guardado antes del #100 (~100 m en el mar) se muestra a ~500 m en la lista y en la capa del mapa."""
    monkeypatch.setattr(calle, "_zonas", lambda: ZONAS)
    viejo = {"id": "v1", "fecha": datetime.now(timezone.utc).isoformat(), "lente": "mar", "tema": "olor",
             "tema_etiqueta": "Olor", "gravedad": "baja", "texto": "x", "lat": -41.773, "lon": -73.133}
    calle.REPORTES.write_text(json.dumps(viejo) + "\n", encoding="utf-8")
    capa = calle.capa_reportes(calle.reportes_vecinos())
    punto = capa["geojson"]["features"][0]
    assert punto["geometry"]["coordinates"] == [-73.135, -41.775]
    assert (punto["properties"]["lat"], punto["properties"]["lon"]) == (-41.775, -73.135)


# ---------- conservación ----------

def test_vencen_los_reportes_reales_pero_no_los_de_demostracion():
    hoy = datetime(2026, 12, 6, tzinfo=timezone.utc)
    viejo = (hoy - timedelta(days=calle.RETENCION_DIAS + 1)).isoformat()
    nuevo = (hoy - timedelta(days=1)).isoformat()
    assert calle.vencido({"fecha": viejo}, hoy)
    assert not calle.vencido({"fecha": nuevo}, hoy)
    assert not calle.vencido({"fecha": viejo, "ejemplo": True}, hoy)
    assert calle.vencido({"fecha": "sin fecha"}, hoy)
    assert calle.vencido({"fecha": None}, hoy)
    assert calle.vencido([1, 2], hoy)
    assert not calle.vencido({"fecha": nuevo[:19]}, hoy)  # sin zona horaria: no se cae, se toma como UTC


def test_purgar_borra_solo_los_vencidos(datos_temporales):
    viejo = (datetime.now(timezone.utc) - timedelta(days=calle.RETENCION_DIAS + 5)).isoformat()
    nuevo = datetime.now(timezone.utc).isoformat()
    lineas = [{"id": "a", "fecha": viejo}, {"id": "b", "fecha": nuevo, "lat": -33.45, "lon": -70.69},
              {"id": "demo", "fecha": viejo, "ejemplo": True, "lat": -33.45, "lon": -70.69}]
    calle.REPORTES.write_text("".join(json.dumps(r) + "\n" for r in lineas) + "{corrupta\n", encoding="utf-8")
    assert calle.purgar_vencidos() == 2  # el vencido y la línea corrupta
    assert sorted(r["id"] for r in calle.listar_reportes()) == ["b", "demo"]
    assert not calle.REPORTES.with_name(calle.REPORTES.name + ".tmp").exists()


def test_purgar_sin_archivo_no_falla(datos_temporales):
    assert not calle.REPORTES.exists()
    assert calle.purgar_vencidos() == 0
    assert calle.listar_reportes() == []


def test_guardar_un_reporte_purga_los_vencidos(datos_temporales):
    viejo = (datetime.now(timezone.utc) - timedelta(days=calle.RETENCION_DIAS + 1)).isoformat()
    calle.REPORTES.write_text(json.dumps({"id": "a", "fecha": viejo}) + "\n", encoding="utf-8")
    nuevo = calle.procesar_reporte(texto="Mucho ruido de noche", lat=ESTACION_CENTRAL[0], lon=ESTACION_CENTRAL[1],
                                   lente="ciudad", cercanos=lambda *a: [])
    ids = [json.loads(linea)["id"] for linea in calle.REPORTES.read_text(encoding="utf-8").splitlines()]
    assert ids == [nuevo["id"]]


def test_un_folio_una_fecha_o_un_numero_de_un_enlace_no_son_telefonos():
    from hif.privacidad import ocultar_datos
    for texto in ("| 4 | 20260100130 | 2026-01-35-4 | Resolución |", "Leído el 2026-12-07 9:30",
                  "https://seia.sea.gob.cl/documentos/documento.php?idDocumento=216900087",
                  "https://snifa.sma.gob.cl/Sancionatorio/Ficha/912345678"):
        assert ocultar_datos(texto) == texto, texto
    for texto in ("llamar al 912345678", "fono 2 2345 6789", "+56 9 1234 5678", "cel: 9-1234-5678"):
        assert "[TELÉFONO]" in ocultar_datos(texto), texto
