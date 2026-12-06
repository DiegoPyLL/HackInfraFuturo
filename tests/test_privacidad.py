"""Privacidad de los reportes de vecinos (issue #100, Ley 21.719): nombres, ubicación y plazo de conservación."""
from datetime import datetime, timedelta, timezone

from hif import calle
from hif.privacidad import ocultar_nombres


def test_oculta_nombres_despues_de_un_rol_o_tratamiento():
    assert ocultar_nombres("El capataz Juan Pérez nos gritó") == "El capataz [NOMBRE] nos gritó"
    assert ocultar_nombres("Hablé con don Pedro y con la vecina María José Soto") == \
        "Hablé con don [NOMBRE] y con la vecina [NOMBRE]"
    assert ocultar_nombres("Sra. Rosa dijo que no") == "Sra. [NOMBRE] dijo que no"


def test_no_toca_lugares_ni_roles_sin_nombre():
    for texto in ("Vivo en Estación Central, cerca de Calbuco", "el jefe llegó tarde", "el guardia no hace nada"):
        assert ocultar_nombres(texto) == texto


def test_redondeo_mas_grueso_fuera_de_la_ciudad():
    assert calle.redondear(-33.45367, -70.69041, "ciudad") == (-33.454, -70.69)
    lat, lon = calle.redondear(-41.77312, -73.13288, "mar")
    assert (lat, lon) == (-41.775, -73.135)


def test_vencen_los_reportes_reales_pero_no_los_de_demostracion():
    hoy = datetime(2026, 12, 6, tzinfo=timezone.utc)
    viejo = (hoy - timedelta(days=calle.RETENCION_DIAS + 1)).isoformat()
    nuevo = (hoy - timedelta(days=1)).isoformat()
    assert calle.vencido({"fecha": viejo}, hoy)
    assert not calle.vencido({"fecha": nuevo}, hoy)
    assert not calle.vencido({"fecha": viejo, "ejemplo": True}, hoy)
    assert calle.vencido({"fecha": "sin fecha"}, hoy)


def test_purgar_borra_solo_los_vencidos(tmp_path, monkeypatch):
    archivo = tmp_path / "reportes.jsonl"
    viejo = (datetime.now(timezone.utc) - timedelta(days=calle.RETENCION_DIAS + 5)).isoformat()
    nuevo = datetime.now(timezone.utc).isoformat()
    archivo.write_text(f'{{"id": "a", "fecha": "{viejo}"}}\n{{"id": "b", "fecha": "{nuevo}"}}\n', encoding="utf-8")
    monkeypatch.setattr(calle, "REPORTES", archivo)
    assert calle.purgar_vencidos() == 1
    assert [r["id"] for r in calle.listar_reportes()] == ["b"]
