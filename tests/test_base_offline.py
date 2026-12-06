"""Mapa base sin red (#72): reglas de scripts/precargar_base_offline.py, sin red ni shapely."""
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("precargar_base_offline", RAIZ / "scripts" / "precargar_base_offline.py")
pb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pb)


def test_tierra_a_la_izquierda_de_la_costa():
    # Costa que va de oeste a este: lo que queda al norte (izquierda) es tierra; al sur, mar.
    a, b = (-73.0, -41.8), (-72.9, -41.8)
    assert pb.a_la_izquierda((-72.95, -41.7), a, b)
    assert not pb.a_la_izquierda((-72.95, -41.9), a, b)


def test_tramo_mas_cercano():
    lineas = [[(0.0, 0.0), (1.0, 0.0)], [(0.0, 5.0), (1.0, 5.0), (2.0, 5.0)]]
    assert pb.tramo_mas_cercano((1.5, 4.0), lineas) == ((1.0, 5.0), (2.0, 5.0))
    assert pb.tramo_mas_cercano((0.5, 0.2), lineas) == ((0.0, 0.0), (1.0, 0.0))


def test_consulta_urbana_suma_calles_y_barrios():
    ciudad = (-33.50, -70.76, -33.42, -70.64)   # ~15 km de diagonal
    costa = (-41.92, -73.60, -41.53, -72.83)     # ~78 km
    assert pb.es_urbana(ciudad) and not pb.es_urbana(costa)
    q_ciudad, q_costa = pb.consulta(ciudad, True), pb.consulta(costa, False)
    assert "tertiary" in q_ciudad and "suburb" in q_ciudad and "neighbourhood" not in q_ciudad
    assert "tertiary" not in q_costa and "coastline" in q_costa
    assert "(-41.92,-73.6,-41.53,-72.83)" in q_costa  # Overpass: sur, oeste, norte, este
