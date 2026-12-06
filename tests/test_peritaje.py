"""Peritaje ciudadano: recolectores nuevos (tsunami, volcán, quebradas, agua, contaminación, servicios y datos de la
comuna), el índice comparativo validado contra el ICVU y la validación de cada texto contra su base.

Sin red: los servicios ArcGIS y Overpass se simulan con los atributos reales que devolvieron el 6-dic-2026; los
archivos nacionales son los de data/nacional/ (scripts/precargar_nacional.py).
"""

import pytest

from hif.zona import cercanos, clasificar, herramientas, indice, lentes, peritaje, radar, recolectar, validar
from hif.zona.tipos import Dato, Lugar

IQUIQUE = Lugar("Iquique", -20.214, -70.155, comuna="Iquique", alcance="punto")
PUCON = Lugar("Pucón", -39.282, -71.955, comuna="Pucón", alcance="punto")
BUIN = Lugar("Buin", -33.73, -70.74, comuna="Buin", alcance="comuna")

hay_nacional = pytest.mark.skipif(not cercanos.tabla("censo2024_comunas"),
                                  reason="faltan los archivos de data/nacional (scripts/precargar_nacional.py)")


def servicios_falsos(respuestas: dict[str, object]):
    """`recolectar._get` simulado: la primera subcadena de URL que calce decide la respuesta. Una respuesta puede
    depender de si se pidió con radio (distance) o en el punto exacto."""
    def falso(servicio, url, params):
        for clave, r in respuestas.items():
            if clave in url:
                if isinstance(r, Exception):
                    raise r
                if isinstance(r, tuple):  # (en el punto, con radio)
                    return r[1] if params.get("distance") else r[0]
                return r
        return {"features": []}
    return falso


def feats(*atributos):
    return {"features": [{"attributes": a} for a in atributos]}


# ---------- clasificación de riesgo y radar ----------

@pytest.mark.parametrize("nombre, tema", [
    ("Riesgo de Origen Natural, Área de Inundación y Protección de Cauces Naturales INUNDACIÓN", "inundacion"),
    ("Zona de inundación por quebradas", "inundacion"),
    ("Quebrada El Carmen", "remocion"),
    ("Área de riesgo por remoción en masa", "remocion"),
    ("Área inundable por tsunami", "tsunami"),
    ("Riesgo por actividad volcánica", "volcanico"),
    ("Área de riesgo antrópico", "industrial"),
    ("ZR-1 Riesgo de incendio", "incendios"),
    ("Riesgo territorio costero", ""),  # sin palabra clave: sin tema (antes caía en «inundación»)
])
def test_tema_de_riesgo_segun_oguc(nombre, tema):
    assert recolectar._tema_riesgo(nombre) == tema


def test_radar_distingue_tsunami_volcan_y_aluvion():
    assert radar.tema_de("Alerta de tsunami en Iquique tras sismo") == "tsunami"
    assert radar.tema_de("Sernageomin sube la alerta del volcán Villarrica") == "volcanico"
    assert radar.tema_de("Aluvión en la quebrada de Macul") == "remocion"
    assert radar.tema_de("Desborde del río Maipo en Buin") == "inundacion"
    assert {"remocion", "tsunami", "volcanico"} <= {t[0] for t in radar.TEMAS}


@pytest.mark.parametrize("pregunta, tipo", [
    ("¿Hay colegios y consultorio cerca?", "impacto_entorno"),
    ("¿Tiene alcantarillado e internet satelital?", "impacto_entorno"),
    ("¿Llega el tsunami a mi casa?", "riesgos_y_alertas"),
    ("¿Hay mucha delincuencia?", "riesgos_y_alertas"),
])
def test_clasificar_temas_nuevos(pregunta, tipo):
    assert clasificar.por_reglas(pregunta).tipo == tipo


# ---------- recolectores en vivo (simulados) ----------

def test_tsunami_dentro_del_area_con_profundidad_shoa(monkeypatch):
    monkeypatch.setattr(recolectar, "_get", servicios_falsos({
        "Amenaza_por_Tsunami": feats({"sector": "Iquique", "comuna": "Iquique"}),
        "SIIT/Tsunamis": feats({"inund_mts": "Profundidad de la inundación: 4 a 6 m",
                                "folderpath": "CITSU_Iquique_3ra_Ed_2012/CITSU_Iquique_3ra_Ed_2012"})}))
    zona, profundidad = peritaje.tsunami(IQUIQUE)
    assert zona.extra["hallazgo"] and zona.tema == "tsunami" and "sector Iquique" in zona.valor
    assert "4 a 6 m" in profundidad.valor and "CITSU Iquique 3ra Ed 2012" in profundidad.valor
    assert profundidad.certeza == "aproximado"  # copia de 2017 de la BCN


def test_tsunami_cerca_y_lejos(monkeypatch):
    monkeypatch.setattr(recolectar, "_get", servicios_falsos({
        "Amenaza_por_Tsunami": ({"features": []}, feats({"sector": "Calbuco"}))}))
    [d] = peritaje.tsunami(IQUIQUE)
    assert "empieza a menos de 1,0 km" in d.valor and not d.extra.get("hallazgo")
    monkeypatch.setattr(recolectar, "_get", servicios_falsos({}))
    [d] = peritaje.tsunami(IQUIQUE)
    assert "no está en un área de evacuación" in d.valor


def test_volcan_nombra_el_mas_cercano_y_el_mas_peligroso(monkeypatch):
    monkeypatch.setattr(recolectar, "_get", servicios_falsos({
        "FeatureServer/2": feats({"peligro": "Alto", "volcan": None}),
        "FeatureServer/3": feats({"volcan": "Huelemolle", "lat": -39.2975, "long": -71.8046, "categoria": "Moderada"},
                                 {"volcan": "Villarrica", "lat": -39.42, "long": -71.939, "categoria": "Muy Alta"})}))
    [d] = peritaje.volcan(PUCON)
    assert d.clave == "volcan.peligro" and d.extra["hallazgo"] and "peligro volcánico alto" in d.valor
    assert "Huelemolle" in d.valor and "mayor peligrosidad cerca es el volcán Villarrica" in d.valor


def test_quebradas_si_overpass_cae_dice_sin_dato(monkeypatch):
    monkeypatch.setattr(recolectar, "_get", servicios_falsos({"overpass": RuntimeError("502 Gateway Timeout")}))
    [d] = peritaje.quebradas(IQUIQUE)
    assert d.certeza == "sin_dato" and "no respondió" in d.valor
    monkeypatch.setattr(recolectar, "_get", servicios_falsos({"overpass": {"elements": [
        {"tags": {"waterway": "stream", "name": "Quebrada de Macul"}, "center": {"lat": -20.2145, "lon": -70.155}}]}}))
    [d] = peritaje.quebradas(IQUIQUE)
    assert d.tema == "remocion" and "Quebrada de Macul" in d.valor and d.certeza == "aproximado"
    assert peritaje.quebradas(BUIN) == []  # una comuna entera no tiene «300 m alrededor»


def test_agua_escasez_vigente_acuifero_y_sanitaria(monkeypatch):
    monkeypatch.setattr(recolectar, "_get", servicios_falsos({
        "Decretos_Escasez": feats({"VIGENTE": "SI", "NUM_DECRETO": 61, "ANO_DECRETO": 2026, "TERRITORIO": "Provincia",
                                   "NOM_TERRITORIO": "Llanquihue", "FT_CADUCIDAD": "05-10-2026",
                                   "FECHA_CADUCIDAD": 1790000000000, "FECHA_DECRETO": 1775000000000}),
        "Areas_de_Restriccion": feats({"TIPO_LIMIT": "Zona de Prohibicion", "SHAC": "Santiago Central",
                                       "NOM_ACUIF": "Rio Maipo", "RES_DGA": 286}),
        "Territorios_Operacionales": feats({"EMPRESA": "AGUAS ANDINAS", "LOCALIDAD": "GRAN SANTIAGO"})}))
    datos = {d.clave: d for d in peritaje.agua(IQUIQUE)}
    assert datos["agua.escasez"].extra["hallazgo"] and "N° 61 de 2026" in datos["agua.escasez"].valor
    assert "no se otorgan nuevos derechos" in datos["agua.acuifero"].valor and datos["agua.acuifero"].extra["hallazgo"]
    assert "Aguas Andinas" in datos["agua.sanitaria"].valor and "NCh 409" in datos["agua.sanitaria"].advertencia


def test_agua_fuera_de_la_sanitaria_busca_el_apr(monkeypatch):
    apr = {"features": [{"attributes": {"NOMBRE_SSR": "SAN RAFAEL", "LATITUD": -20.2200, "LONGITUD": -70.155,
                                        "CANT_ARR": 263}}]}
    monkeypatch.setattr(recolectar, "_get", servicios_falsos({"DOH/APR": apr}))
    datos = {d.clave: d for d in peritaje.agua(IQUIQUE)}
    rural = datos["agua.rural"]
    assert "fuera de los territorios operacionales" in rural.valor and "«San Rafael»" in rural.valor
    assert "263 arranques" in rural.valor
    assert "no registra decretos de escasez" in datos["agua.escasez"].valor


def test_contaminacion_zona_saturada_y_ruido(monkeypatch):
    monkeypatch.setattr(recolectar, "_get", servicios_falsos({
        "MapServer/8": feats({"nombre_zon": "Temuco y Padre las Casas", "zona_decla": "Saturada",
                              "contaminan": "MP10 diaria - MP 2.5 diaria", "decreto_zo": "D.S. Nº 35 de 2005",
                              "fecha_de_p": 1357776000000}),
        "MapServer/9": feats({"Zona": "Zona III", "Limite_dia": 65, "Limite_noche": 50})}))
    sat, ruido = peritaje.contaminacion(IQUIQUE)
    assert sat.extra["hallazgo"] and "«Saturada»" in sat.valor and "MP10 diaria, MP 2.5 diaria" in sat.valor
    assert "65 dB(A) de día" in ruido.valor and "50 dB(A) de noche" in ruido.valor


# ---------- archivos nacionales ----------

@hay_nacional
def test_datos_de_la_comuna_calbuco_y_mejillones():
    calbuco = {d.clave: d for d in peritaje.datos_comuna("Calbuco")}
    assert {"censo.agua", "censo.alcantarillado", "censo.internet", "seguridad.comuna", "luminica.norma",
            "indice.comuna"} <= set(calbuco)
    assert calbuco["calidad_vida.icvu"].certeza == "sin_dato"  # menos de 50 mil habitantes: fuera del ICVU
    assert "satelital" in calbuco["censo.internet"].valor
    assert "no mide victimización" in calbuco["seguridad.comuna"].advertencia
    mejillones = {d.clave: d for d in peritaje.datos_comuna("Mejillones")}
    assert "Área Astronómica" in mejillones["luminica.norma"].valor
    ec = {d.clave: d for d in peritaje.datos_comuna("Estación Central")}
    assert "medio alto" in ec["calidad_vida.icvu"].valor


@hay_nacional
def test_servicios_de_una_comuna_cuentan_y_conjugan():
    datos = {d.clave: d for d in peritaje.servicios(BUIN)}
    assert "hospital," in datos["salud.comuna"].valor or "1 hospital" in datos["salud.comuna"].valor
    assert "retenes" in datos["carabineros.comuna"].valor and "comisaría" in datos["carabineros.comuna"].valor


@hay_nacional
def test_servicios_cercanos_traen_puntos_para_el_mapa():
    lugar = Lugar("Estación Central", -33.4489, -70.6833, comuna="Estación Central", alcance="punto")
    datos = {d.clave: d for d in peritaje.servicios(lugar)}
    assert {p["tipo"] for p in datos["escuelas.cercanas"].puntos} == {"escuela"}
    assert "Hospital San Juan de Dios" in datos["salud.cercana"].valor
    assert datos["carabineros.cercano"].puntos[0]["tipo"] == "comisaria"


@hay_nacional
def test_cada_texto_de_cada_comuna_calza_con_su_base():
    informe = validar.todas()
    assert informe["frases"] > 3000 and informe["fallas"] == []
    assert "ICVU 2025" in informe["sin_dato"]["Calbuco"]  # lo que no hay, se dice


@hay_nacional
def test_el_validador_detecta_un_numero_que_no_sale_de_la_base():
    d = next(d for d in peritaje.datos_comuna("Calbuco") if d.clave == "censo.alcantarillado")
    malo = Dato(d.clave, d.capa, d.etiqueta, d.valor.replace("33,0 %", "38,0 %"), d.fuente)
    assert validar.validar_dato(d, "Calbuco")["ok"]
    assert validar.validar_dato(malo, "Calbuco")["sobran"] == ["38,0"]


@hay_nacional
def test_indice_comparativo_ordena_como_el_icvu():
    v = indice.validar_icvu()
    assert v["comunas_comparadas"] == 99 and v["spearman"] > 0.3
    promedios = [v["por_nivel"][n]["puntaje_promedio"] for n in ("Bajo", "Medio bajo", "Medio alto", "Alto")]
    assert promedios == sorted(promedios)  # sube con el nivel del ICVU
    buin = indice.de_comuna("Buin")
    assert any("dudoso" in f for f in buin["faltan"])  # áreas verdes declaradas con un salto de 63 veces


@hay_nacional
def test_tablero_con_filas_del_peritaje_y_sin_dato_con_solicitud():
    t = herramientas.indicadores("industria", "Mejillones", lat=-23.091, lon=-70.4114)
    por = {(c["dimension"], c["indicador"]) for c in t["tablero"]}
    assert ("ruido_luz", "Norma lumínica (D.S. 1/2022)") in por
    assert ("seguridad", "Casos policiales por 100 mil habitantes (CEAD)") in por
    assert all(c["solicitud"] for c in t["tablero"] if c["certeza"] == "sin_dato")


# ---------- checklist del predio ----------

def test_checklist_solo_si_compra_o_construye_y_suma_riesgos():
    riesgo = Dato("tsunami.zona", "alertas", "Tsunami · tu lugar", "El lugar está dentro…", "SENAPRED",
                  extra={"hallazgo": True})
    sanitaria = Dato("agua.sanitaria", "entorno", "Agua", "El lugar está dentro del territorio operacional de "
                                                           "Aguas Andinas (localidad Gran Santiago): …", "SISS")
    acciones = lentes.acciones("ciudad", "Buin", perfil="busco_vivir", datos=[riesgo, sanitaria])
    checklist = acciones[-1]
    nombres = [d["nombre"] for d in checklist["documentos"]]
    assert checklist["titulo"].startswith("Documentos para revisar") and acciones[0]["titulo"] != checklist["titulo"]
    assert "Revisar las áreas de riesgo en el CIP" in nombres and "Certificado de no expropiación del SERVIU" in nombres
    agua = next(d for d in checklist["documentos"] if "factibilidad" in d["nombre"])
    assert agua["donde"] == "Aguas Andinas"
    assert not any("documentos" in a for a in lentes.acciones("ciudad", "Buin", perfil="vivo_aqui"))
