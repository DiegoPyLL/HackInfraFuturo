"""Noticias con Firecrawl (hif/zona/noticias.py) y el cambio de llave cuando una no tiene créditos. Sin red."""

from datetime import date

import pytest

from hif.http import ServiceError
from hif.services import firecrawl
from hif.zona import investigar, llm, noticias, paginas
from hif.zona.tipos import Clasificacion, Lugar

HOY = date(2026, 12, 7)
FILAS = [
    {"title": "Vitacura cierra los accesos al río Mapocho por \"alteración de sus aguas\" - BioBioChile",
     "url": "https://www.biobiochile.cl/noticias/nacional/region-metropolitana/2026/12/07/vitacura-cierra.shtml",
     "date": "10 hours ago"},
    {"title": "Aguas Andinas paraliza plantas por anomalías en Mapocho vinculadas a Los Bronces",
     "url": "https://www.df.cl/empresas/aguas-andinas-paraliza-plantas", "date": "5 days ago",
     "snippet": "La sanitaria detuvo seis plantas de agua potable. Los alcaldes pidieron certezas sobre los plazos y…"},
    {"title": "Vitacura descarta cortes de agua, pero mantiene alerta", "url": "https://portalmetropolitano.cl/vitacura-agua/",
     "date": "hace 3 días", "snippet": "Aguas Andinas informó que el suministro de agua potable está asegurado."},
    {"title": "Bus del transporte público se incendia en la Costanera Norte en Vitacura",
     "url": "https://www.24horas.cl/bus-vitacura", "date": "1 month ago"},
    {"title": "Evacúan sede de la Cruz Roja por incendio en Las Condes", "url": "https://www.emol.com/2026/11/30/x.html",
     "date": "1 week ago"},
    {"title": "Vitacura cierra los accesos al río Mapocho por \"alteración de sus aguas\"",
     "url": "https://otro.cl/copia", "date": "9 hours ago"},  # el mismo titular en otro medio
    {"title": "corto", "url": "https://x.cl/1"}, {"title": "Sin enlace del medio que se pueda citar aquí", "url": ""},
    {"title": "Vitacura: vecinos graban el río Mapocho con el agua turbia", "url": "https://www.instagram.com/reel/abc/"},
]


@pytest.fixture(autouse=True)
def sin_cache():
    noticias._cache.clear()
    firecrawl._de_respaldo = ""
    yield
    noticias._cache.clear()
    firecrawl._de_respaldo = ""


@pytest.mark.parametrize(("cuando", "url", "fecha"), [
    ("3 days ago", "", "2026-12-04"), ("hace 2 semanas", "", "2026-11-23"), ("a day ago", "", "2026-12-06"),
    ("10 hours ago", "", "2026-12-07"), ("ayer", "", "2026-12-06"), ("1 dic 2026", "", "2026-12-01"),
    ("Dec 1, 2026", "", "2026-12-01"), ("3 months ago", "", "2026-09-08"), ("", "", ""), ("pronto", "", ""),
    # la fecha del enlace es exacta y gana sobre «hace un mes»
    ("1 month ago", "https://radio.uchile.cl/2026/10/08/alerta-roja/", "2026-10-08"),
])
def test_la_fecha_de_una_noticia(cuando, url, fecha):
    assert noticias.fecha_de(cuando, url, HOY) == fecha


def test_los_hechos_son_el_titular_del_medio_con_su_enlace():
    hs = noticias.hechos(FILAS, "pista", HOY, comuna="Vitacura")
    primero = hs[0]
    assert primero.texto == 'Vitacura cierra los accesos al río Mapocho por "alteración de sus aguas".'  # sin «- BioBioChile»
    assert (primero.fecha, primero.tema, primero.busqueda) == ("2026-12-07", "agua", "pista")
    assert (primero.referencias[0].medio, primero.referencias[0].url) == ("biobiochile.cl", FILAS[0]["url"])
    # las que nombran la comuna van primero y por fecha; el titular repetido y los resultados sin título o enlace, no
    assert [h.referencias[0].medio for h in hs] == ["biobiochile.cl", "portalmetropolitano.cl", "24horas.cl", "df.cl", "emol.com"]
    # la bajada entra solo con sus frases completas, y una planta de agua potable es un tema de agua
    df = next(h for h in hs if h.referencias[0].medio == "df.cl")
    assert df.texto.endswith("vinculadas a Los Bronces. La sanitaria detuvo seis plantas de agua potable.") and df.tema == "agua"


def test_a_la_pregunta_solo_entra_de_otra_comuna_lo_que_es_del_mismo_tema():
    filas = FILAS + [{"title": "Cortes de luz en Osorno: serán el 21, 22 y 23 de noviembre", "url": "https://elvacanudo.cl/luz"}]
    hs = noticias.hechos(filas, "pista", HOY, comuna="Vitacura", tema_pregunta="agua")
    medios = [h.referencias[0].medio for h in hs]
    assert "df.cl" in medios  # Aguas Andinas y el Mapocho: no nombra a Vitacura, pero es del agua
    assert "elvacanudo.cl" not in medios and "emol.com" not in medios  # la luz de Osorno y el incendio de Las Condes, no
    # una pregunta sin tema de riesgo («¿qué se construye?») se queda solo con lo que nombra la comuna
    hs = noticias.hechos(filas, "pista", HOY, comuna="Vitacura", tema_pregunta="")
    assert all("vitacura" in h.texto.lower() for h in hs) and len(hs) == 3


def test_una_busqueda_vacia_se_repite_una_vez_y_no_se_guarda(monkeypatch):
    respuestas = [{"news": []}, {"news": FILAS[:2]}, {"news": []}, {"news": []}]
    llamadas = []

    def search(consulta, limite, **opciones):
        llamadas.append(consulta)
        return respuestas[len(llamadas) - 1]

    monkeypatch.setattr(firecrawl, "search", search)
    assert len(noticias.buscar("agua Vitacura")) == 2 and len(llamadas) == 2
    assert noticias.buscar("otra cosa") == [] and len(llamadas) == 4
    monkeypatch.setattr(firecrawl, "search", lambda *a, **k: {"news": FILAS[:1]})
    assert len(noticias.buscar("otra cosa")) == 1  # lo vacío no quedó en la caché


def test_el_radar_solo_cuenta_la_comuna_y_los_temas_de_riesgo():
    hs = noticias.hechos(FILAS, "radar", HOY, comuna="Vitacura", solo_comuna=True, con_tema=True)
    # fuera: el incendio de Las Condes (otra comuna), el bus (no es un incendio forestal) y lo de Aguas Andinas sin «Vitacura»
    assert [h.referencias[0].medio for h in hs] == ["biobiochile.cl", "portalmetropolitano.cl"]
    assert all(h.tema == "agua" and h.busqueda == "radar" for h in hs)


def test_buscar_pide_noticias_de_chile_y_no_paga_dos_veces(monkeypatch):
    llamadas = []

    def search(consulta, limite, **opciones):
        llamadas.append((consulta, limite, opciones))
        return {"news": FILAS[:3]}

    monkeypatch.setattr(firecrawl, "search", search)
    hs = noticias.pista("¿Qué pasó con el agua?", "Vitacura", HOY)
    assert len(hs) == 3 and llamadas[0][0] == "agua Vitacura"
    assert llamadas[0][2]["sources"] == ["news"] and llamadas[0][2]["country"] == "CL" and llamadas[0][2]["tbs"] == "qdr:m"
    noticias.pista("¿Qué pasó con el agua?", "Vitacura", HOY)
    assert len(llamadas) == 1  # la segunda sale de la caché
    # el radar: lo último de la comuna (un mes) y sus emergencias (un año), con palabras sueltas y sin «OR»
    noticias.del_radar("Vitacura", HOY)
    assert sorted((c, o["tbs"]) for c, _, o in llamadas[1:]) == [("Vitacura", "qdr:m"), ("Vitacura emergencia", "qdr:y")]
    # si la pregunta ya nombra la comuna, no se repite: es la misma búsqueda, y sale de la caché
    noticias.pista("agua en vitacura", "Vitacura", HOY)
    assert len(llamadas) == 3


def test_un_enlace_de_paso_de_google_se_cambia_por_el_del_diario(monkeypatch):
    de_paso = "https://www.google.com/url?opi=1&q=CAES"
    monkeypatch.setattr(noticias, "_destino", lambda u: "https://puranoticia.pnt.cl/vitacura-agua" if u == de_paso else "")
    filas = noticias._con_enlace_propio([
        {"title": "Vitacura descarta cortes de agua pese a paralización de plantas", "url": de_paso},
        {"title": "Otra noticia que Google no deja resolver hasta su medio", "url": de_paso + "2"},
        FILAS[0]])
    assert [f["url"] for f in filas] == ["https://puranoticia.pnt.cl/vitacura-agua", FILAS[0]["url"]]


def test_la_investigacion_busca_noticias_con_firecrawl_aunque_no_haya_ia(monkeypatch):
    c = Clasificacion("¿Qué pasó con el agua en Vitacura?", "general", lugar="Vitacura")
    lugar = Lugar("Vitacura", -33.39, -70.57, "Vitacura", "13", "Metropolitana de Santiago", "Vitacura", alcance="comuna")
    monkeypatch.setattr(paginas, "disponible", lambda: True)
    monkeypatch.setattr(llm, "busqueda_web_disponible", lambda: False)
    tareas = {t[0]: t for t in investigar._tareas(c, lugar, HOY, llm.Uso())}
    assert tareas["noticias"][2] == (noticias.pista, c.pregunta, "Vitacura", HOY)
    assert tareas["radar"][2] == (noticias.del_radar, "Vitacura", HOY) and "pista" not in tareas
    # con IA y con Firecrawl: las noticias siguen siendo de Firecrawl; la IA solo suma su búsqueda de contexto
    monkeypatch.setattr(llm, "busqueda_web_disponible", lambda: True)
    tareas = {t[0]: t for t in investigar._tareas(c, lugar, HOY, llm.Uso())}
    assert tareas["radar"][2][0] is noticias.del_radar and tareas["pista"][2][0] is investigar._web
    # sin Firecrawl, el radar vuelve a la búsqueda web de la IA
    monkeypatch.setattr(paginas, "disponible", lambda: False)
    tareas = {t[0]: t for t in investigar._tareas(c, lugar, HOY, llm.Uso())}
    assert "noticias" not in tareas and tareas["radar"][2][0] is investigar._web


# ---------- Firecrawl: con qué llave se lee y se busca ----------

class _Respuesta:
    def __init__(self, codigo, cuerpo):
        self.status_code, self._cuerpo, self.is_error, self.text = codigo, cuerpo, codigo >= 400, str(cuerpo)

    def json(self):
        return self._cuerpo


class _Cliente:
    def __init__(self, llave, registro):
        self.llave, self.registro = llave, registro

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def post(self, ruta, json):
        self.registro.append((self.llave, ruta))
        if self.llave.endswith("sin-saldo"):
            return _Respuesta(402, {"success": False, "code": "insufficient_credits"})
        return _Respuesta(200, {"data": {"news": [], "llave": self.llave}})


@pytest.fixture
def llaves(monkeypatch, tmp_path):
    """Arma las llaves: `llaves(archivo, shell, respaldo=…)` deja una en el .env del proyecto, otra exportada y,
    si se pide, la de respaldo."""
    registro: list[tuple[str, str]] = []

    def armar(archivo: str, shell: str, cliente=_Cliente, respaldo: str = ""):
        env = tmp_path / ".env"
        if archivo:
            env.write_text(f"FIRECRAWL_API_KEY='{archivo}'", encoding="utf-8")
        monkeypatch.setenv("FIRECRAWL_API_KEY", shell)
        monkeypatch.setenv("FIRECRAWL_API_KEY_RESPALDO", respaldo)
        monkeypatch.setattr(firecrawl.config, "ENV_FILE", env)
        monkeypatch.setattr(firecrawl.config, "ENV_LOCAL", tmp_path / ".env.local")
        monkeypatch.setattr(firecrawl, "_http", lambda llave="": cliente(llave or shell, registro))
        return registro

    return armar


def test_se_lee_y_se_busca_con_la_llave_del_env_aunque_haya_otra_en_la_shell(llaves):
    registro = llaves("fc-del-proyecto", "fc-personal")
    assert firecrawl.search("agua vitacura", 5)["llave"] == "fc-del-proyecto"
    assert firecrawl.scrape("https://seia.sea.gob.cl/x")["llave"] == "fc-del-proyecto"
    assert [k for k, _ in registro] == ["fc-del-proyecto", "fc-del-proyecto"]
    assert firecrawl._llave() == "fc-del-proyecto" and firecrawl._de_respaldo == ""


def test_sin_llave_en_el_archivo_se_usa_la_de_la_shell(llaves):
    registro = llaves("", "fc-del-servidor")
    assert firecrawl.search("agua", 5)["llave"] == "fc-del-servidor"
    assert [k for k, _ in registro] == ["fc-del-servidor"]


def test_si_la_llave_del_env_no_tiene_creditos_sigue_con_la_otra(llaves):
    registro = llaves("fc-proyecto-sin-saldo", "fc-personal")
    assert firecrawl.search("agua vitacura", 5)["llave"] == "fc-personal"
    assert [k for k, _ in registro] == ["fc-proyecto-sin-saldo", "fc-personal"]
    # la siguiente llamada ya parte con la que tiene saldo
    firecrawl.search("otra", 5)
    assert [k for k, _ in registro][2:] == ["fc-personal"]


def test_la_llave_de_respaldo_va_antes_que_la_de_la_shell_y_se_prueban_todas(llaves):
    registro = llaves("fc-proyecto-sin-saldo", "fc-personal", respaldo="fc-de-otra-cuenta")
    assert firecrawl.search("agua", 5)["llave"] == "fc-de-otra-cuenta"
    assert [k for k, _ in registro] == ["fc-proyecto-sin-saldo", "fc-de-otra-cuenta"]
    # y si la de respaldo tampoco tiene, sigue hasta la última
    firecrawl._de_respaldo = ""
    registro = llaves("fc-proyecto-sin-saldo", "fc-personal", respaldo="fc-otra-sin-saldo")
    registro.clear()
    assert firecrawl.search("agua", 5)["llave"] == "fc-personal"
    assert [k for k, _ in registro] == ["fc-proyecto-sin-saldo", "fc-otra-sin-saldo", "fc-personal"]
    # con las tres agotadas, el error llega
    firecrawl._de_respaldo = ""
    llaves("fc-proyecto-sin-saldo", "fc-shell-sin-saldo", respaldo="fc-otra-sin-saldo")
    with pytest.raises(ServiceError) as e:
        firecrawl.search("agua", 5)
    assert e.value.status == 402


def test_sin_otra_llave_el_error_de_creditos_llega_tal_cual(llaves):
    llaves("fc-sin-saldo", "fc-sin-saldo")
    with pytest.raises(ServiceError) as e:
        firecrawl.search("agua", 5)
    assert e.value.status == 402 and firecrawl._de_respaldo == ""


def test_dos_lecturas_a_la_vez_con_la_llave_sin_creditos_terminan_las_dos_con_la_de_respaldo(llaves):
    """La segunda falla cuando la primera ya dejó la llave de respaldo: tiene que usarla, no rendirse."""
    class Tarde(_Cliente):
        def post(self, ruta, json):
            if self.llave.endswith("sin-saldo"):
                firecrawl._de_respaldo = "fc-personal"  # otra lectura ya cambió de llave mientras esta esperaba
            return super().post(ruta, json)

    llaves("fc-proyecto-sin-saldo", "fc-personal", Tarde)
    assert firecrawl.search("agua", 5)["llave"] == "fc-personal"


def test_los_monitores_siguen_con_la_llave_de_config(llaves):
    """Los monitores viven en una cuenta: no pasan por el cambio de llave."""
    usadas: list[str] = []

    class Monitores(_Cliente):
        def get(self, ruta, params=None):
            usadas.append(self.llave)
            return _Respuesta(200, {"data": []})

    llaves("fc-del-proyecto", "fc-personal", Monitores)
    assert firecrawl.monitores() == [] and usadas == ["fc-personal"]


def test_la_pregunta_se_busca_por_sus_palabras_clave():
    assert noticias.palabras_clave("¿Qué pasó con la infestación de conejos en Las Condes?", "Las Condes") ==         ["infestación", "conejos"]
    assert noticias.palabras_clave("¿Qué pasó con el agua?", "Vitacura") == ["agua"]
    assert noticias.palabras_clave("¿qué pasa en mi barrio?", "Ñuñoa") == []


def test_si_el_ultimo_mes_trae_poco_se_busca_cada_palabra_en_el_ultimo_anio(monkeypatch):
    """Caso real (8-dic-2026): con la pregunta entera no salía nada; «conejos Las Condes» en un año trae la historia."""
    noticias._cache.clear()
    conejos = [{"title": "Vecinos denuncian masacre de conejos en Las Condes: retroexcavadoras destruyeron madrigueras",
                "url": "https://www.t13.cl/noticia/conejos-las-condes", "date": "Aug 14, 2026"},
               {"title": "Alertan plaga de conejos en Las Condes: vecinos advierten rápida reproducción",
                "url": "https://www.biobiochile.cl/2026/02/16/conejos.shtml", "date": "Feb 16, 2026"}]
    calor = [{"title": "Se acerca una ola de calor nocturna: así subirán las temperaturas en Santiago",
              "url": "https://www.chilevision.cl/calor", "date": "2 weeks ago"}]
    llamadas = []

    def search(consulta, limite, **opciones):
        llamadas.append((consulta, opciones["tbs"]))
        if opciones["tbs"] == "qdr:y" and consulta == "conejos Las Condes":
            return {"news": conejos}
        return {"news": calor if opciones["tbs"] == "qdr:m" else []}

    monkeypatch.setattr(firecrawl, "search", search)
    hs = noticias.pista("¿Qué pasó con la infestación de conejos en Las Condes?", "Las Condes", HOY)
    assert llamadas[0] == ("infestación conejos Las Condes", "qdr:m")
    assert {c for c, v in llamadas if v == "qdr:y"} == {"infestación Las Condes", "conejos Las Condes"}
    assert [h.fecha for h in hs] == ["2026-08-14", "2026-02-16"]  # la ola de calor no entra: no habla de conejos
    assert all("conejos" in h.texto for h in hs)


def test_si_el_ultimo_mes_alcanza_no_se_gasta_en_el_anio(monkeypatch):
    noticias._cache.clear()
    llamadas = []
    monkeypatch.setattr(firecrawl, "search", lambda c, l, **o: llamadas.append(o["tbs"]) or {"news": FILAS[:3]})
    assert len(noticias.pista("¿Qué pasó con el agua?", "Vitacura", HOY)) >= 2
    assert llamadas == ["qdr:m"]


def test_el_sitio_publico_busca_noticias_solo_si_se_enciende_y_con_tope_diario(monkeypatch):
    from hif import config
    noticias._cache.clear(); noticias._gasto.clear()
    monkeypatch.setattr(config, "missing", lambda servicio: [])
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    monkeypatch.delenv("ZONA_PUBLICO_NOTICIAS", raising=False)
    assert not noticias.disponible()  # el modo público no gasta, salvo que se pida
    monkeypatch.setenv("ZONA_PUBLICO_NOTICIAS", "1")
    monkeypatch.setenv("ZONA_NOTICIAS_TOPE_DIA", "4")  # dos búsquedas
    assert noticias.disponible()
    llamadas = []
    monkeypatch.setattr(firecrawl, "search", lambda c, l, **o: llamadas.append(c) or {"news": FILAS[:1]})
    for consulta in ("uno", "dos", "tres"):
        noticias.buscar(consulta)
    assert llamadas == ["uno", "dos"]  # la tercera ya no cabe en el cupo del día
    assert not noticias.disponible()
    noticias._gasto.clear()


def test_si_firecrawl_pide_esperar_por_su_limite_por_minuto_se_espera_y_se_reintenta(monkeypatch):
    from hif.http import ServiceError
    noticias._cache.clear()
    esperas, llamadas = [], []
    monkeypatch.setattr(noticias.time, "sleep", esperas.append)

    def search(consulta, limite, **o):
        llamadas.append(consulta)
        if len(llamadas) == 1:
            raise ServiceError("firecrawl", 'HTTP 429: {"error":"Rate limit exceeded. please retry after 14s"}', 429)
        return {"news": FILAS[:2]}

    monkeypatch.setattr(firecrawl, "search", search)
    assert len(noticias.buscar("conejos Las Condes")) == 2 and esperas == [15] and len(llamadas) == 2


def test_un_429_sin_tiempo_de_espera_o_muy_largo_no_se_espera(monkeypatch):
    from hif.http import ServiceError
    noticias._cache.clear()
    monkeypatch.setattr(noticias.time, "sleep", lambda s: (_ for _ in ()).throw(AssertionError("no debía esperar")))

    def search(consulta, limite, **o):
        raise ServiceError("firecrawl", "HTTP 429: retry after 300s", 429)

    monkeypatch.setattr(firecrawl, "search", search)
    with pytest.raises(ServiceError):
        noticias.buscar("otra consulta")


# ---------- respuesta desde la prensa ----------

ARTICULO = ("# El misterio de los conejos de Las Condes\n\nComo si se tratara de una atracción natural, hace casi un año, "
            "los vecinos de Padre Hurtado, en Las Condes, se apostaban en las rejas que circundan un sitio eriazo "
            "ubicado en el cuadrante conformado por Visviri, Alonso de Camargo y Padre Hurtado.\n\nOtro párrafo.")


def _hechos_conejos():
    from hif.zona.tipos import Hecho, Referencia
    url = "https://www.latercera.com/nacional/noticia/el-misterio-de-los-conejos-de-las-condes/"
    return [Hecho("El misterio de los conejos de Las Condes: presentan querella.", "2026-08-13", "", "pista",
                  [Referencia("El misterio de los conejos de Las Condes", url, "latercera.com")]),
            Hecho("Se acerca una ola de calor nocturna.", "2026-11-30", "", "pista",
                  [Referencia("Ola de calor", "https://www.chilevision.cl/calor", "chilevision.cl")])]


def test_la_respuesta_desde_la_prensa_es_la_frase_textual_de_la_noticia(monkeypatch):
    noticias._lecturas.clear()
    leidas = []

    def preguntar(url, pregunta, modo="directQuote"):
        leidas.append(url)
        return ('"Como si se tratara de una atracción natural, hace casi un año, los vecinos de Padre Hurtado, en Las '
                'Condes, se apostaban en las rejas que circundan un sitio eriazo ubicado en el cuadrante conformado por '
                'Visviri, Alonso de Camargo y Padre Hurtado."', ARTICULO)

    monkeypatch.setattr(noticias, "disponible", lambda: True)
    monkeypatch.setattr(firecrawl, "preguntar_pagina", preguntar)
    r = noticias.desde_la_prensa("En que calle de las condes hubo una infestation de conejos?", _hechos_conejos(),
                                 "Las Condes")
    assert r["medio"] == "latercera.com" and r["fecha"] == "2026-08-13"
    assert r["frase"].endswith("Visviri, Alonso de Camargo y Padre Hurtado.")
    assert len(leidas) == 1 and "latercera" in leidas[0]  # la de la ola de calor no habla de conejos: no se lee
    noticias.desde_la_prensa("En que calle de las condes hubo una infestation de conejos?", _hechos_conejos(),
                             "Las Condes")
    assert len(leidas) == 1  # la misma pregunta a la misma noticia sale de la caché


def test_lo_que_no_esta_textual_en_la_noticia_no_se_muestra(monkeypatch):
    noticias._lecturas.clear()
    monkeypatch.setattr(noticias, "disponible", lambda: True)
    monkeypatch.setattr(firecrawl, "preguntar_pagina",
                        lambda url, p, modo="directQuote": ("Los conejos estaban en la calle Apoquindo con Manquehue.", ARTICULO))
    assert noticias.desde_la_prensa("¿en qué calle hubo conejos?", _hechos_conejos(), "Las Condes") is None
    noticias._lecturas.clear()
    monkeypatch.setattr(firecrawl, "preguntar_pagina", lambda url, p, modo="directQuote": ("", ARTICULO))
    assert noticias.desde_la_prensa("¿en qué calle hubo conejos?", _hechos_conejos(), "Las Condes") is None


def test_de_una_respuesta_con_dos_parrafos_queda_el_que_es_textual():
    respuesta = ("Los vecinos de Padre Hurtado, en Las Condes, se apostaban en las rejas que circundan un sitio eriazo.\n\n"
                 "Esta frase la inventó el modelo y no está en la noticia.")
    pagina = "Antes. Los vecinos de Padre Hurtado, en Las Condes, se apostaban en las rejas que circundan un sitio eriazo. Después."
    assert noticias._textual(respuesta, pagina) == ("Los vecinos de Padre Hurtado, en Las Condes, se apostaban en las "
                                                    "rejas que circundan un sitio eriazo.")


def test_leer_una_noticia_respeta_el_tope_del_sitio_publico(monkeypatch):
    noticias._lecturas.clear(); noticias._gasto.clear()
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    monkeypatch.setenv("ZONA_NOTICIAS_TOPE_DIA", "4")  # menos que una lectura (5 créditos)
    monkeypatch.setattr(noticias, "disponible", lambda: True)
    monkeypatch.setattr(firecrawl, "preguntar_pagina",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("no debía leer")))
    assert noticias.desde_la_prensa("¿en qué calle hubo conejos?", _hechos_conejos(), "Las Condes") is None
    noticias._gasto.clear()


def test_la_api_da_la_respuesta_de_la_prensa_como_texto():
    from hif.zona import contrato
    r = {"disponible": False, "motivo": "sin explicación",
         "prensa": {"frase": "un sitio eriazo ubicado en el cuadrante conformado por Visviri", "medio": "latercera.com",
                    "url": "https://www.latercera.com/x", "fecha": "2026-08-13", "titulo": "", "fuente": ""}}
    texto = contrato._texto(r)
    assert texto.startswith("Según latercera.com, 2026-08-13 (prensa, no es dato oficial): «un sitio eriazo")
    assert texto.endswith("https://www.latercera.com/x")


@pytest.mark.parametrize("pregunta, frase, sirve", [
    ("¿En qué calle de Las Condes hubo conejos?", "Habitantes del sector acusan que maquinaria pesada intervino un terreno", False),
    ("¿En qué calle de Las Condes hubo conejos?", "un sitio eriazo ubicado en el cuadrante conformado por Visviri y Padre Hurtado", True),
    ("¿Cuántos conejos había?", "una colonia de unos 200 conejos", True),
    ("¿Cuántos conejos había?", "vecinos preocupados por la colonia", False),
    ("¿Cuándo pasó?", "el 14 de agosto vecinos denunciaron", True),
    ("¿Cuándo pasó?", "vecinos denunciaron", False),
    ("¿Qué pasó con los conejos?", "cualquier frase de la noticia", True),
])
def test_la_frase_tiene_que_traer_lo_que_pide_la_pregunta(pregunta, frase, sirve):
    assert noticias.responde_lo_pedido(pregunta, frase) is sirve


def test_si_la_frase_no_trae_lo_pedido_se_lee_la_siguiente_noticia(monkeypatch):
    """Caso real (8-dic-2026): T13 devolvió una frase textual sobre el terreno, sin la calle; La Tercera sí la dice."""
    from hif.zona.tipos import Hecho, Referencia
    noticias._lecturas.clear()
    t13 = "https://www.t13.cl/noticia/conejos-las-condes"
    tercera = "https://www.latercera.com/nacional/noticia/el-misterio-de-los-conejos-de-las-condes/"
    hs = [Hecho("Vecinos denuncian masacre de conejos en Las Condes.", "2026-08-14", "", "pista",
                [Referencia("Masacre de conejos", t13, "t13.cl")]),
          Hecho("El misterio de los conejos de Las Condes: presentan querella.", "2026-08-13", "", "pista",
                [Referencia("El misterio de los conejos", tercera, "latercera.com")])]
    pagina_t13 = "Habitantes del sector acusan que maquinaria pesada intervino un terreno donde vivía una colonia de conejos."
    respuestas = {t13: (pagina_t13, pagina_t13), tercera: (ARTICULO.split("\n\n")[1], ARTICULO)}
    leidas = []

    def preguntar(url, pregunta, modo="directQuote"):
        leidas.append(url)
        return respuestas[url]

    monkeypatch.setattr(noticias, "disponible", lambda: True)
    monkeypatch.setattr(firecrawl, "preguntar_pagina", preguntar)
    r = noticias.desde_la_prensa("En que calle de las condes hubo una infestation de conejos?", hs, "Las Condes")
    assert leidas == [t13, tercera] and r["medio"] == "latercera.com" and "Padre Hurtado" in r["frase"]


def test_un_bus_que_se_quema_no_es_un_incendio_forestal():
    assert noticias.tema_de("Bus del transporte público se incendia en la Costanera Norte en Vitacura") != "incendios"


def test_una_pregunta_abierta_no_se_responde_con_una_frase_de_la_prensa(monkeypatch):
    """Caso real (9-dic-2026): «¿Qué le hacen las salmoneras al mar?» recibía una frase textual sobre una reunión."""
    noticias._lecturas.clear()
    monkeypatch.setattr(noticias, "disponible", lambda: True)
    monkeypatch.setattr(firecrawl, "preguntar_pagina",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("no debía leer ninguna noticia")))
    assert noticias.desde_la_prensa("¿Qué pasó con los conejos de Las Condes?", _hechos_conejos(), "Las Condes") is None
