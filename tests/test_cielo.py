"""Capa Cielo (#39): índice de cambio dentro de un polígono y forma de imagen_satelital, con rejillas sintéticas."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from hif.lentes import cielo

# Malla de 10 × 10 píxeles de 0,0001° (≈ 10 m), con la esquina noroeste en (-73, -41.7).
T = {"oeste": -73.0, "norte": -41.7, "paso_x": 0.0001, "paso_y": 0.0001}
# Cuadrado que cubre las columnas 2–5 y las filas 2–5 (16 píxeles).
CUADRADO = {"type": "Polygon", "coordinates": [[[-72.9998, -41.7002], [-72.9994, -41.7002], [-72.9994, -41.7006],
                                                [-72.9998, -41.7006], [-72.9998, -41.7002]]]}


def rejilla(valor=0.1, n=10):
    return [[valor] * n for _ in range(n)]


def pintar(g, filas, cols, valor):
    for f in filas:
        for c in cols:
            g[f][c] = valor
    return g


def test_pixeles_dentro_del_cuadrado():
    px = cielo.pixeles_dentro(CUADRADO, 10, 10, T)
    assert len(px) == 16
    assert {f for f, _ in px} == {2, 3, 4, 5} and {c for _, c in px} == {2, 3, 4, 5}


def test_poligono_con_agujero_y_multipoligono():
    agujero = [[-72.9997, -41.7003], [-72.9995, -41.7003], [-72.9995, -41.7005], [-72.9997, -41.7005],
               [-72.9997, -41.7003]]
    con_agujero = {"type": "Polygon", "coordinates": CUADRADO["coordinates"] + [agujero]}
    assert len(cielo.pixeles_dentro(con_agujero, 10, 10, T)) == 12
    multi = {"type": "MultiPolygon", "coordinates": [CUADRADO["coordinates"], con_agujero["coordinates"]]}
    assert len(cielo.pixeles_dentro(multi, 10, 10, T)) == 16
    with pytest.raises(ValueError):
        cielo.en_poligono(0, 0, {"type": "Point", "coordinates": [0, 0]})


def test_brillo_cambia_solo_dentro_del_poligono_cuenta():
    antes = {b: rejilla(0.1) for b in ("B02", "B03", "B04")}
    # Después: la mitad del cuadrado (filas 2–3) se aclara y fuera del polígono también cambia todo (no debe contar).
    despues = {b: pintar(rejilla(0.5), range(2, 6), range(2, 6), 0.1) for b in ("B02", "B03", "B04")}
    for b in despues:
        pintar(despues[b], range(2, 4), range(2, 6), 0.3)
    r = cielo.indice_cambio(antes, despues, CUADRADO, T)
    assert r["pixeles_poligono"] == 16 and r["pixeles_validos"] == 16
    assert r["pct_cambio"] == 50.0 and r["pct_sube"] == 50.0 and r["pct_baja"] == 0.0
    assert r["media_antes"] == pytest.approx(0.1) and r["diferencia"] == pytest.approx(0.1)
    assert r["area_ha"] == pytest.approx(0.15, abs=0.005)  # 16 píxeles de ~8,3 × 11,1 m a 41,7° S


def test_ndvi_detecta_perdida_de_vegetacion():
    antes = {"B08": rejilla(0.5), "B04": rejilla(0.1)}            # NDVI ≈ 0,67
    despues = {"B08": pintar(rejilla(0.5), range(2, 6), range(2, 6), 0.2), "B04": rejilla(0.1)}  # NDVI ≈ 0,33
    r = cielo.indice_cambio(antes, despues, CUADRADO, T, indice="ndvi")
    assert r["bandas"] == ["B08", "B04"] and r["umbral"] == 0.15
    assert r["pct_baja"] == 100.0 and r["diferencia"] == pytest.approx(-1 / 3, abs=1e-3)
    assert "bajó en el 100%" in cielo.lectura(r)


def test_sin_dato_se_descarta_y_sin_pixeles_no_inventa():
    antes = {"B08": pintar(rejilla(0.1), range(2, 4), range(2, 6), None)}
    despues = {"B08": rejilla(0.1)}
    r = cielo.indice_cambio(antes, despues, CUADRADO, T, bandas=["B08"])
    assert r["pixeles_validos"] == 8 and r["pct_cambio"] == 0.0
    vacio = cielo.indice_cambio({"B08": rejilla(None)}, despues, CUADRADO, T, bandas=["B08"])
    assert vacio["pixeles_validos"] == 0 and vacio["diferencia"] is None
    assert "sin lectura satelital" in cielo.lectura(vacio)


def test_mallas_distintas_se_rechazan():
    with pytest.raises(ValueError, match="no calza"):
        cielo.indice_cambio({"B08": rejilla()}, {"B08": rejilla(n=9)}, CUADRADO, T, bandas=["B08"])
    with pytest.raises(ValueError, match="dos bandas"):
        cielo.indice_cambio({"B08": rejilla()}, {"B08": rejilla()}, CUADRADO, T, indice="ndvi", bandas=["B08"])


def test_lectura_dice_siempre_que_es_indicativa():
    r = {"indice": "brillo", "pixeles_validos": 100, "pct_cambio": 4.0, "pct_sube": 2.0, "pct_baja": 2.0}
    assert cielo.lectura(r, "2025-01-10", "2026-11-20") == (
        "Entre 2025-01-10 y 2026-11-20, no se ve un cambio apreciable. Es una inferencia satelital, indicativa.")
    assert "cambio extenso" in cielo.lectura(r | {"pct_cambio": 45.0, "pct_sube": 40.0, "pct_baja": 5.0})


# ---------- imagen_satelital ----------

def _sitio(base: Path, lugar: str, **extra) -> Path:
    carpeta = base / lugar / "cielo"
    carpeta.mkdir(parents=True)
    sitio = {"lugar": lugar, "lente": "mar", "estado": "listo", "indice": "brillo", "bandas": ["B08"],
             "proyecto": {"id": "123", "nombre": "Centro de cultivo Ejemplo"},
             "origen_poligono": "Concesión SUBPESCA (sintética)", "poligono": CUADRADO,
             "antes": {"fecha": "2025-01-10", "imagen": "antes.png", "nubes_pct": 2},
             "despues": {"fecha": "2026-11-20", "imagen": "despues.png", "nubes_pct": 0}} | extra
    (carpeta / "sitio.json").write_text(json.dumps(sitio), encoding="utf-8")
    return carpeta


def test_imagen_satelital_listo(tmp_path):
    carpeta = _sitio(tmp_path, "calbuco")
    r = cielo.indice_cambio({"B08": rejilla(0.02)}, {"B08": pintar(rejilla(0.02), range(2, 6), range(2, 6), 0.2)},
                            CUADRADO, T, bandas=["B08"])
    (carpeta / "resultado.json").write_text(json.dumps(r), encoding="utf-8")
    (carpeta / "antes.png").write_bytes(b"png")
    (carpeta / "despues.png").write_bytes(b"png")

    for consulta in ("123", "centro de cultivo ejemplo", "Calbuco", "mar"):
        out = cielo.imagen_satelital(consulta, base=tmp_path)
        assert out["estado"] == "listo", consulta
    assert out["tipo_dato"] == "inferencia satelital, indicativa" and out["certeza"] == "≈"
    assert out["antes"] == {"fecha": "2025-01-10", "imagen": "data/lentes/calbuco/cielo/antes.png",
                            "nubes_pct": 2, "escena": None}
    assert out["despues"]["imagen"] == "data/lentes/calbuco/cielo/despues.png"
    assert out["indice"]["pct_sube"] == 100.0
    assert out["lectura"].endswith("Es una inferencia satelital, indicativa.")
    assert out["advertencias"][0].startswith("Inferencia satelital, indicativa")
    assert any("16 píxeles" in a for a in out["advertencias"])  # menos de 25 → lectura débil
    assert out["fuente"]["producto"].startswith("Sentinel-2")


def test_imagen_satelital_pendiente_y_sin_sitio(tmp_path):
    _sitio(tmp_path, "mejillones", estado="pendiente", lente="industria", poligono=None,
           proyecto={"id": None, "nombre": None}, pendiente=["Elegir el proyecto"])
    out = cielo.imagen_satelital("mejillones", base=tmp_path)
    assert out["estado"] == "pendiente" and out["pendiente"] == ["Elegir el proyecto"]
    assert out["tipo_dato"] == cielo.TIPO_DATO and "sin dato" in out["mensaje"]

    nada = cielo.imagen_satelital("Proyecto que no existe", base=tmp_path)
    assert nada["estado"] == "sin_sitio" and nada["tipo_dato"] == cielo.TIPO_DATO
    assert nada["sitios_disponibles"] == ["mejillones: pendiente"]
    assert cielo.imagen_satelital("", base=tmp_path)["estado"] == "sin_sitio"
    assert cielo.imagen_satelital("x", base=tmp_path / "no-existe")["estado"] == "sin_sitio"


def test_sitios_del_repo_estan_pendientes_y_sin_coordenadas_inventadas():
    for lugar in ("estacion-central", "mejillones", "calbuco"):
        sitio = json.loads((cielo.BASE / lugar / "cielo" / "sitio.json").read_text(encoding="utf-8"))
        assert sitio["estado"] == "pendiente" and sitio["poligono"] is None and sitio["pendiente"]
        assert cielo.imagen_satelital(lugar)["estado"] == "pendiente"


def test_herramienta_para_claude():
    assert cielo.HERRAMIENTA["name"] == "imagen_satelital"
    assert cielo.HERRAMIENTA["input_schema"]["required"] == ["proyecto"]
    assert "indicativa" in cielo.HERRAMIENTA["description"]
