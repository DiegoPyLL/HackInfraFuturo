"""Los dictámenes de la Contraloría al almacén (hif/lentes/contraloria.py). Sin red: Croma va simulado."""

from hif import almacen
from hif.http import ServiceError
from hif.lentes import contraloria as c


def dictamen(i="OF224694N26", **mas):
    return {"id": i, "number": i[:-3], "year": 2026, "issued_date": "2026-11-24",
            "subject": "Sobre el emplazamiento del COSAM de la comuna de La Reina.",
            "descriptors": ["consultorios", "COSAM"], "legal_sources": "dfl 458/75 vivie art/116 inc/1",
            "criterion": "applies", "statuses": ["new"],
            "related": [{"action": "Aplica", "dictamen_id": "E381854N23", "number": "E381854", "year": 2023}],
            "recipients": "Sra. Lisette García Gautier", "attorneys": "ECC APN", "origin": "División de Municipalidades",
            "official_url": c.URL.format(id=i), "source_document_url": f"https://www.contraloria.cl/pdfbuscador/dictamenes/{i}/pdf",
            "content": {"text": "Doña Lisette García Gautier, concejala de la Municipalidad de La Reina, solicita un "
                                "pronunciamiento sobre el permiso de edificación del inmueble. Contacto: 912345678."},
            "referenced_by": [], **mas}


class Croma:
    """Hace de `croma.call`: una página de resultados por tema y el dictamen por su id o su enlace."""

    def __init__(self, ids=("OF224694N26", "E100N25"), rechaza=()):
        self.ids, self.rechaza, self.llamadas = list(ids), set(rechaza), []

    def __call__(self, ruta, cuerpo):
        self.llamadas.append((ruta, cuerpo))
        if ruta == c.BUSCAR:
            filas = [{"id": i, "official_url": c.URL.format(id=i)} for i in self.ids]
            return {"total": len(filas), "total_pages": 1, "results": filas}
        pedido = cuerpo["dictamen_id"]
        if pedido in self.rechaza:
            raise ServiceError("croma", "HTTP 400 invalid_param: Debe ser el id del dictamen", 400)
        i = pedido.rsplit("/", 2)[-2] if pedido.startswith("http") else pedido
        return {"found": True, "dictamen": dictamen(i)}


def test_el_texto_lleva_la_ficha_y_no_los_nombres():
    t = c.texto(dictamen(statuses=["reconsidered"], referenced_by=[{"action": "Reconsidera", "number": "E9", "year": 2027}]))
    assert t.startswith("# Dictamen OF224694/2026 de la Contraloría General de la República")
    assert "- Materia: Sobre el emplazamiento del COSAM de la comuna de La Reina." in t
    assert "- Criterio: aplica jurisprudencia" in t and "- Estado: reconsiderado" in t
    assert "- Sobre otros dictámenes: aplica E381854/2023" in t and "- Lo modificaron después: reconsidera E9/2027" in t
    assert "permiso de edificación" in t
    for sobra in ("Lisette", "García Gautier", "ECC APN", "Sra."):
        assert sobra not in t, sobra


def test_la_comuna_sale_de_la_materia_o_del_texto():
    assert c.comuna_de("Sobre el COSAM de la comuna de La Reina.") == "la-reina"
    assert c.comuna_de("", "la Municipalidad de Estación Central y otros informaron") == "estacion-central"
    assert c.comuna_de("alcalde de Ñuñoa reclama") == "nunoa"
    assert c.comuna_de("Ministerio de Vivienda y Urbanismo") == ""


def test_traer_guarda_cada_dictamen_una_vez_aunque_salga_en_dos_temas():
    croma = Croma()
    cuenta = c.traer(["permiso de edificación", "plan regulador"], tope=50, llamar=croma, hilos=1, aviso=lambda _: None)
    assert (cuenta["busquedas"], cuenta["encontrados"], cuenta["nuevos"], cuenta["creditos"]) == (2, 2, 2, 4)
    p = almacen.pagina(c.URL.format(id="OF224694N26"))
    assert (p["fuente"], p["entidad"], p["comuna"]) == ("contraloria", "contraloria:OF224694N26", "la-reina")
    assert p["titulo"].startswith("Contraloría · dictamen OF224694/2026 · Sobre el emplazamiento")
    assert "[TELÉFONO]" in p["texto"] and "Lisette" not in p["texto"]
    assert almacen.buscar("permiso edificación", fuente="contraloria")["total"] == 2
    # la búsqueda pide desde la fecha y por página
    assert croma.llamadas[0] == (c.BUSCAR, {"query": "permiso de edificación", "from_date": "2018-01-01", "page": 1})


def test_lo_ya_guardado_no_se_vuelve_a_pagar():
    c.traer(["a"], tope=50, llamar=Croma(), hilos=1, aviso=lambda _: None)
    croma = Croma()
    cuenta = c.traer(["a"], tope=50, llamar=croma, hilos=1, aviso=lambda _: None)
    assert (cuenta["ya_guardados"], cuenta["nuevos"], cuenta["creditos"]) == (2, 0, 1)
    assert [r for r, _ in croma.llamadas] == [c.BUSCAR]


def test_un_id_que_croma_rechaza_se_pide_por_su_enlace():
    croma = Croma(ids=["0E8228N25"], rechaza={"0E8228N25"})
    cuenta = c.traer(["a"], tope=50, llamar=croma, hilos=1, aviso=lambda _: None)
    assert (cuenta["nuevos"], cuenta["fallidos"]) == (1, 0)
    assert croma.llamadas[-1] == (c.DICTAMEN, {"dictamen_id": c.URL.format(id="0E8228N25")})
    assert almacen.pagina(c.URL.format(id="0E8228N25")) is not None


def test_el_tope_detiene_y_una_falla_no_se_cobra():
    croma = Croma(ids=["A1N25", "B2N25", "C3N25"])
    cuenta = c.traer(["a"], tope=3, llamar=croma, hilos=1, aviso=lambda _: None)
    assert (cuenta["creditos"], cuenta["nuevos"], cuenta["sin_cupo"]) == (3, 2, 1)

    def falla(ruta, cuerpo):
        if ruta == c.BUSCAR:
            return {"total": 1, "total_pages": 1, "results": [{"id": "Z9N25"}]}
        raise ServiceError("croma", "HTTP 500", 500)

    avisos: list[str] = []
    cuenta = c.traer(["a"], tope=10, llamar=falla, hilos=1, aviso=avisos.append)
    assert (cuenta["fallidos"], cuenta["creditos"]) == (1, 1) and any("falla" in a for a in avisos)
