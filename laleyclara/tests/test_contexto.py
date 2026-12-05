"""«Cómo se aplica esta ley»: fallos y dictámenes vía Croma, simulado (sin red ni créditos)."""
import pytest

from core import contexto, metricas, servicios
from modulos import contexto as modulo


@pytest.mark.parametrize("titulo, numero", [
    ("Ley 19.628 · Sobre protección de la vida privada", "19628"),
    ("Ley 21.450 · Aprueba ley sobre integración social", "21450"),
    ("Ley N° 16.744 sobre accidentes del trabajo", "16744"),
    ("Ley 19.496 · Protección de los consumidores (texto refundido, DFL 3 de 2019)", "19496"),
    ("EJEMPLO FICTICIO · Proyecto de ley que crea la Tarjeta «Muévete»", None),
    ("DFL 1 · Código del Trabajo", None),
])
def test_numero_de_la_ley(titulo, numero):
    assert contexto.numero_ley({"titulo": titulo}) == numero


def test_con_puntos():
    assert contexto.con_puntos("19628") == "19.628" and contexto.con_puntos("1234") == "1.234"


RESULTADOS = {
    "pjud_supreme_court_rulings_search": [{"case_number": "13194-2026", "case_title": "SILVA CON FISCO", "ruling_date": "2026-10-01",
                                           "matters": ["DATOS PERSONALES"], "outcome": "RECHAZA", "document_url": "https://files.croma/x.pdf"}],
    "tc_cl_rulings_search": [{"rol": "16770", "caption": "Requerimiento de inaplicabilidad", "sentence_date": "2025-05-02",
                              "procedure_name": "Inaplicabilidad", "outcome": "Rechaza", "source_document_url": "https://www.tcchile.cl/x"}],
    "contraloria_cl_dictamenes_search": [{"number": "E152884", "year": 2021, "issued_date": "2021-10-01",
                                          "subject": "Tratamiento de datos por municipios", "official_url": "https://www.contraloria.cl/x"}],
    "dt_cl_pronouncements_search": [],
    "suseso_dictamenes_search": [{"title": "Dictamen 150250-2026", "issued_date": "2026-01-10", "summary": "Licencias",
                                  "official_url": "https://www.suseso.cl/x"}],
}


@pytest.fixture
def croma(monkeypatch):
    """Croma encendido; cada herramienta responde RESULTADOS, salvo el contraloria con puntos (para probar la 2.ª variante)."""
    monkeypatch.setattr(servicios, "disponible", lambda s: s == "croma")
    llamadas = []
    herramientas = list(RESULTADOS)

    def buscar_herramienta(nombre, palabras):
        return next(h for h in herramientas if all(p in h for p in palabras))

    def call(nombre, herramienta, args):
        llamadas.append((herramienta, args["query"]))
        if herramienta.startswith("contraloria") and "." in args["query"]:
            return {"results": []}  # Contraloría escribe "Ley 19628": con puntos no encuentra
        return {"results": RESULTADOS[herramienta], "total": 1000 if herramienta.startswith("pjud") else 40,
                "total_is_exact": not herramienta.startswith("pjud")}

    monkeypatch.setattr(servicios.mcp, "buscar_herramienta", buscar_herramienta)
    monkeypatch.setattr(servicios.mcp, "call", call)
    monkeypatch.setattr(servicios.mcp, "datos", lambda r: r)
    return llamadas


def test_busca_en_las_cinco_fuentes_y_lee_cada_formato(croma):
    r = contexto.buscar({"titulo": "Ley 19.628 · Sobre protección de la vida privada"})
    assert r["numero"] == "19628"
    por = {f["clave"]: f for f in r["fuentes"]}
    assert list(por) == ["corte_suprema", "tribunal_constitucional", "contraloria", "direccion_trabajo", "suseso"]
    cs = por["corte_suprema"]["items"][0]
    assert cs["titulo"] == "SILVA CON FISCO" and "Rol 13194-2026" in cs["detalle"] and cs["url"].startswith("https://")
    assert por["contraloria"]["items"][0]["titulo"] == "Dictamen E152884/2021"
    assert por["tribunal_constitucional"]["items"][0]["url"] == "https://www.tcchile.cl/x"
    assert por["direccion_trabajo"]["items"] == [] and por["direccion_trabajo"]["total"] == 0
    assert por["suseso"]["total"] == 40 and por["suseso"]["exacto"]
    assert por["corte_suprema"]["total"] == 1000 and not por["corte_suprema"]["exacto"]  # Croma topa el conteo


def test_prueba_sin_puntos_solo_si_con_puntos_no_encuentra(croma):
    contexto.buscar({"titulo": "Ley 19.628"})
    assert ("contraloria_cl_dictamenes_search", "ley 19.628") in croma
    assert ("contraloria_cl_dictamenes_search", "ley 19628") in croma
    assert ("pjud_supreme_court_rulings_search", "ley 19628") not in croma  # con puntos ya encontró
    creditos = sum(m["creditos"] for m in metricas.leer())
    assert creditos == len(croma)  # cada búsqueda queda medida con su crédito


def test_la_direccion_del_trabajo_pide_solo_dictamenes(croma, monkeypatch):
    vistos = []
    original = servicios.mcp.call
    monkeypatch.setattr(servicios.mcp, "call", lambda n, h, a: vistos.append(a) or original(n, h, a))
    contexto.buscar({"titulo": "Ley 19.628"}, fuentes=["direccion_trabajo"])
    assert all(a["type"] == "dictamen" and a["per_page"] == contexto.POR_FUENTE for a in vistos)


def test_una_fuente_caida_no_bota_a_las_demas(croma, monkeypatch):
    original = servicios.mcp.call

    def call(nombre, herramienta, args):
        if herramienta.startswith("tc_cl"):
            raise servicios.ServiceError("croma", "timeout")
        return original(nombre, herramienta, args)

    monkeypatch.setattr(servicios.mcp, "call", call)
    por = {f["clave"]: f for f in contexto.buscar({"titulo": "Ley 19.628"})["fuentes"]}
    assert por["tribunal_constitucional"]["error"] and por["corte_suprema"]["items"]


def test_sin_croma_o_sin_numero_no_busca(monkeypatch):
    assert contexto.buscar({"titulo": "Ley 19.628"}) is None  # conftest apaga los sponsors
    monkeypatch.setattr(servicios, "disponible", lambda s: True)
    assert contexto.buscar({"titulo": "Ejemplo ficticio"}) is None


def test_el_item_escapa_html_y_solo_enlaza_https():
    html = modulo._item({"titulo": "<script>x</script>", "fecha": "2026-01-01", "detalle": "a & b",
                         "url": "javascript:alert(1)"})
    assert "<script>" not in html and "&lt;script&gt;" in html and "a &amp; b" in html
    assert "href" not in html
    assert 'href="https://ok.cl/x"' in modulo._item({"titulo": "t", "url": "https://ok.cl/x"})
    assert "href" not in modulo._item({"titulo": "t", "url": None})
