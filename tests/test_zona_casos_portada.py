"""Los casos de la portada (dashboard/src/componentes/Inicio.tsx, CASOS): cada tarjeta es un lugar y una pregunta reales
que el motor responde. Aquí se cuida, sin red, lo que cada una necesita para seguir respondiendo. Dos consultan
servicios en vivo y se probaron a mano el 8-dic-2026: la de la altura (Av. La Dehesa 1201, Lo Barnechea: 14 m, GeoIDE)
y la del antes y después (Alameda 3500, Estación Central: +119 % de personas desde 2017 y edificios por año)."""

import json
import re

from hif import config
from hif.zona import asoleo, comunas, lentes, metricas

PORTADA = (config.ROOT / "dashboard" / "src" / "componentes" / "Inicio.tsx").read_text(encoding="utf-8")


def _casos() -> list[dict[str, str]]:
    """Las consultas que la portada manda al motor, leídas del código de la página."""
    return [{"lugar": lugar, "pregunta": pregunta}
            for lugar, pregunta in re.findall(r'consulta: \{ lugar: "([^"]+)", pregunta: "([^"]+)"', PORTADA)]


def test_la_portada_trae_cinco_casos_y_dos_son_consultas():
    assert len(re.findall(r"\{ etiqueta: ", PORTADA)) == 5
    assert [c["lugar"] for c in _casos()] == ["Mejillones", "Plaza Ñuñoa, Ñuñoa"]


def test_caso_real_mejillones_tiene_proyectos_por_venir_y_sanciones():
    assert "mejillones" in lentes.precargas()
    fila = next(f for f in metricas.calcular()["lentes"] if f["slug"] == "mejillones")
    assert fila["lente"] == "industria"
    assert fila["en_calificacion"] > 0, "sin proyectos en calificación la pregunta «qué viene» queda sin respuesta"
    assert fila["sancionatorios"] > 0 and fila["fiscalizaciones"] > 0


def test_caso_del_sol_se_reconoce_como_pregunta_por_el_sol():
    pregunta = next(c["pregunta"] for c in _casos() if "sol" in c["pregunta"])
    pedido = asoleo.detectar(pregunta)
    assert pedido and pedido.horas == (17,) and pedido.dia == 1  # mañana: nunca queda en el pasado
    assert "nunoa" in lentes.precargas()  # el sitio público responde solo cerca de una comuna precargada


def test_caso_de_comparar_comunas_tiene_seguridad_en_la_region_de_santiago():
    caso = re.search(r'clase: "comunas", comuna: "([^"]+)", indicador: "([^"]+)"', PORTADA)
    assert caso, "la portada ya no trae el caso de comparar comunas"
    mapa = comunas.mapa(comuna=caso.group(1))
    assert mapa["disponible"] and caso.group(2) in {i["id"] for i in mapa["indicadores"]}
    assert len(mapa["geojson"]["features"]) >= 50  # las 52 comunas de la Región Metropolitana
    assert json.dumps(mapa["indicadores"], ensure_ascii=False).count("Seguridad") >= 1


def test_casos_de_tu_cuadra_apuntan_a_una_comuna_precargada_y_a_un_dato_que_existe():
    """«Tu cuadra» se abre en un punto y pone primero un dato: la clave tiene que ser una de las que entrega la API."""
    from hif.zona import cuadra, norma

    codigo = (config.ROOT / "hif" / "zona" / "cuadra.py").read_text(encoding="utf-8") +              (config.ROOT / "hif" / "zona" / "norma.py").read_text(encoding="utf-8")
    assert cuadra and norma
    casos = re.findall(r'clase: "cuadra", lat: (-?[\d.]+), lon: (-?[\d.]+), nombre: "([^"]+)",\s+primero: "([^"]+)"', PORTADA)
    assert len(casos) == 2
    for lat, lon, nombre, primero in casos:
        assert -56 < float(lat) < -17 and -76 < float(lon) < -66, nombre
        assert f'"clave": "{primero}' in codigo or f"'{primero}" in codigo or f'"{primero}' in codigo, primero
