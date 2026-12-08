"""La ficha y el expediente del SEIA al almacén (hif/lentes/seia_expediente.py). Sin red: Firecrawl va simulado."""

import json

from hif import almacen
from hif.lentes import seia_expediente as se

ID = "2168781721"
FICHA = f"""Comparador de Proyectos (0)

Aún no seleccionas proyectos.

Limpiar

Enviar selección

![](https://seia.sea.gob.cl/template/default/gob/img/logo-res.png)

- [![](https://seia.sea.gob.cl/img/person.svg) Usuario/a no registrado/a](https://seia.sea.gob.cl/perfil.php)

## Ficha del Proyecto: Extensión de la Faena Minera

UbicaciónPlazos

Monto de Inversión

###### 1.500,0000 Millones de Dólares

Estado Actual

En Calificación

Encargado/a

###### [Jorge Rivera Montaño](mailto:jrivera@sea.gob.cl)

Registro de Estados del Proyecto

| Estado | Documento | Número | Fecha | Autor | Acciones |
| --- | --- | --- | --- | --- | --- |
| En Calificación | [Resolución de Admisibilidad](https://seia.sea.gob.cl/documentos/documento.php?idDocumento=2169000873)![](https://seia.sea.gob.cl/images/certd.gif) | 20260100130 | 08/07/2026 | Servicio Evaluación Ambiental, I Región de Tarapaca | ![](https://seia.sea.gob.cl/img/go.svg) |

Descripción del Proyecto

###### Producción de cátodos de cobre a 65 km de Pozo Almonte.

Información de Contacto

## Titular

###### Compañía Minera Cerro Colorado Ltda

## Representante Legal

###### Sandra Moreira Barahona

Los Militares 5777
"""


def expediente(firma: str = "2026/12/07/97ec-90b3", filas: str = "") -> str:
    return f"""## Ficha del Proyecto: Extensión de la Faena Minera

Volver

Estimado, los documentos con el ícono ![Icono Documento](https://seia.sea.gob.cl/img/icons/sea/certd.gif) poseen firma electrónica.

Documento - {firma}

[VER INFORMACIóN FIRMA](https://seia.sea.gob.cl/firmar/certificado/modalFirma.php?docId={firma} "Información de Firma") IMPRIMIR

* * *

###### Folio: 2026-01-35

|  | N° | Folio | Documento | Remitido Por | Destinado A | Fecha de Generación/<br> Fecha de Of. Partes | Acciones |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 |  | 2026-01-35-1 | [Estudio de impacto ambiental](https://seia.sea.gob.cl/documentos/documento.php?idDocumento=2168781726)![](https://seia.sea.gob.cl/images/certd.gif) [![](https://seia.sea.gob.cl/images/attach2.gif)](https://seia.sea.gob.cl/elementosFisicos/enviados.php?id_documento=2168781726) | Compañía Minera Cerro Colorado Ltda... | Servicio Evaluación Ambiental, I Región de Tarapaca | 01/07/2026 16:23:51 | ![](https://seia.sea.gob.cl/img/go.svg) |
| 2 |  | 2026-01-35-2 | [Notificación de documento](https://seia.sea.gob.cl/documentos/documento.php?idDocumento=2169009582) | Servicio Evaluación Ambiental, I Región de Tarapaca | Sandra Moreira Barahona | 08/07/2026 16:58:59 | ![](https://seia.sea.gob.cl/img/go.svg) |
| 3 |  | 2026-01-35-3 | [Observación ciudadana](https://seia.sea.gob.cl/documentos/documento.php?idDocumento=2169009999) | Juan Pérez Soto | SEREMI de Salud, Región de Tarapacá | 09/08/2026 10:00:00 | ![](https://seia.sea.gob.cl/img/go.svg) |
| 4 | Icsara PAC | 2026-01-35-4 | [Anexo Participación Ciudadana](https://seia.sea.gob.cl/archivos/2026/11/24/Anexo_PAC.pdf "Documento digital (id_documento=2170248225)")![](https://seia.sea.gob.cl/images/ap.gif) | Servicio Evaluación Ambiental, I Región de Tarapaca | 24 destinatarios | 24/11/2026 15:45:48 | ![](https://seia.sea.gob.cl/img/go.svg) |
{filas}
- Firmado por: SERVICIO DE EVALUACIÓN AMBIENTAL Fecha-Hora: 07-12-2026 11:29:34:602 UTC -03:00

#### Simbología

- ![Firmado](https://seia.sea.gob.cl/img/icons/sea/certd.gif)El documento posee firma electrónica.
"""


def proyecto(**mas):
    return {"id": ID, "nombre": "Extensión de la Faena Minera", "estado": "En Calificación", "presentacion": "EIA",
            "fecha_presentacion": "01/07/2026", "comunas": ["alto-hospicio", "pozo-almonte"], **mas}


class Firecrawl:
    """Hace de `firecrawl.scrape`: entrega lo que se le diga por tipo de página y anota cada llamada."""

    def __init__(self, ficha=FICHA, expedientes=None):
        self.ficha, self.expedientes, self.llamadas = ficha, list(expedientes or [expediente()]), []

    def __call__(self, url, formats=("markdown",), **opciones):
        self.llamadas.append((url, opciones))
        if "fichaPrincipal" in url:
            return {"markdown": self.ficha}
        return {"markdown": self.expedientes.pop(0) if len(self.expedientes) > 1 else self.expedientes[0]}


# ---------- qué proyectos ----------

def test_proyectos_no_se_repiten_y_recuerdan_sus_comunas(tmp_path):
    for comuna, filas in (("alto-hospicio", [proyecto(), {"id": "9", "estado": "Aprobado"}]),
                          ("pozo-almonte", [proyecto()]), ("rota", "no es una lista")):
        (tmp_path / comuna).mkdir()
        (tmp_path / comuna / "seia_proyectos.json").write_text(json.dumps(filas), encoding="utf-8")
    todos = se.proyectos(tmp_path)
    assert [p["id"] for p in todos] == [ID, "9"]
    assert todos[0]["comunas"] == ["alto-hospicio", "pozo-almonte"]


def test_elegir_pone_primero_lo_que_esta_en_tramite_los_estudios_y_lo_nuevo():
    todos = [
        {"id": "1", "estado": "Aprobado", "presentacion": "DIA", "fecha_presentacion": "01/03/2025", "comunas": ["a"]},
        {"id": "2", "estado": "En Calificación", "presentacion": "DIA", "fecha_presentacion": "01/02/2026", "comunas": ["a"]},
        {"id": "3", "estado": "En Calificación", "presentacion": "EIA", "fecha_presentacion": "01/01/2024", "comunas": ["b"]},
        {"id": "4", "estado": "En Admisión", "presentacion": "DIA", "fecha_presentacion": "01/11/2026", "comunas": ["b"]},
        {"id": "5", "estado": "Aprobado", "presentacion": "EIA", "fecha_presentacion": "01/03/2019", "comunas": ["a"]},
    ]
    assert [p["id"] for p in se.elegir(todos)] == ["3", "4", "2"]
    assert [p["id"] for p in se.elegir(todos, desde=2025)] == ["3", "4", "2", "1"]
    assert [p["id"] for p in se.elegir(todos, comunas=["a"])] == ["2"]
    # por id entra cualquiera, también uno que no está en la precarga
    assert [p["id"] for p in se.elegir(todos, ids=["5", "777", "no"])] == ["5", "777"]


# ---------- de la página al texto ----------

def test_limpiar_la_ficha_quita_menus_contacto_y_al_encargado():
    texto = se.limpiar(FICHA, "ficha")
    assert "Estado Actual" in texto and "En Calificación" in texto and "1.500,0000 Millones" in texto
    assert "Producción de cátodos de cobre" in texto and "Resolución de Admisibilidad" in texto
    for sobra in ("Comparador", "Usuario/a", "logo-res", "Rivera", "Moreira", "Los Militares", "Representante",
                  "UbicaciónPlazos", "certd.gif"):
        assert sobra not in texto, sobra


def test_limpiar_el_expediente_quita_la_firma_y_los_nombres_de_personas():
    texto = se.limpiar(expediente(), "expediente")
    assert "Estudio de impacto ambiental" in texto and "01/07/2026 16:23:51" in texto
    assert "Compañía Minera Cerro Colorado Ltda..." in texto and "SEREMI de Salud, Región de Tarapacá" in texto
    assert "24 destinatarios" in texto and texto.count("persona natural") == 2
    for sobra in ("docId", "97ec-90b3", "Firmado por", "Simbología", "Moreira", "Pérez", "attach2", "go.svg"):
        assert sobra not in texto, sobra


def test_la_firma_de_la_pagina_no_cuenta_como_cambio():
    assert se.limpiar(expediente("2026/12/07/97ec-90b3"), "expediente") == \
        se.limpiar(expediente("2026/12/08/aaaa-bbbb"), "expediente")


def test_documentos_del_expediente():
    docs = se.documentos(expediente())
    assert [d["n"] for d in docs] == [1, 2, 3, 4]
    assert docs[0] == {"n": 1, "numero": "", "folio": "2026-01-35-1", "documento": "Estudio de impacto ambiental",
                       "url": "https://seia.sea.gob.cl/documentos/documento.php?idDocumento=2168781726",
                       "de": "Compañía Minera Cerro Colorado Ltda...",
                       "para": "Servicio Evaluación Ambiental, I Región de Tarapaca", "fecha": "2026-07-01"}
    assert docs[2]["de"] == "persona natural" and docs[1]["para"] == "persona natural"
    assert docs[3]["numero"] == "Icsara PAC" and docs[3]["url"].endswith("Anexo_PAC.pdf")
    assert se.documentos(se.limpiar(expediente(), "expediente")) == docs  # lo guardado se puede volver a leer


# ---------- leer y guardar ----------

def test_leer_guarda_las_dos_paginas_limpias(monkeypatch):
    fc = Firecrawl()
    avisos: list[str] = []
    cuenta = se.leer([proyecto()], tope=10, scrape=fc, hilos=1, aviso=avisos.append)
    assert (cuenta["nuevas"], cuenta["creditos"], cuenta["fallidas"], cuenta["vacias"]) == (2, 2, 0, 0)
    paginas = {p["url"]: p for p in almacen.de_entidad(f"seia:{ID}")}
    assert set(paginas) == {se.URL["ficha"].format(id=ID), se.URL["expediente"].format(id=ID)}
    exp = almacen.pagina(se.URL["expediente"].format(id=ID))
    assert (exp["fuente"], exp["comuna"], exp["titulo"]) == ("seia", "alto-hospicio",
                                                               "SEIA · expediente · Extensión de la Faena Minera")
    assert "Estudio de impacto ambiental" in exp["texto"] and "docId" not in exp["texto"] and "Moreira" not in exp["texto"]
    # las dos se piden sin caché y esperando a que aparezca su contenido
    opciones = {("ficha" if "fichaPrincipal" in u else "expediente"): o for u, o in fc.llamadas}
    assert {t: o["actions"] for t, o in opciones.items()} == {
        "ficha": [{"type": "wait", "selector": ".sg-row-file-data"}],
        "expediente": [{"type": "wait", "selector": "#tbldocumentos tbody tr"}]}
    assert all(o["maxAge"] == 0 for o in opciones.values())
    assert almacen.buscar("impacto ambiental", fuente="seia")


def test_lo_recien_leido_no_se_vuelve_a_pagar():
    se.leer([proyecto()], tope=10, scrape=Firecrawl(), hilos=1, aviso=lambda _: None)
    fc = Firecrawl()
    cuenta = se.leer([proyecto()], tope=10, scrape=fc, hilos=1, aviso=lambda _: None)
    assert cuenta["por_leer"] == 0 and cuenta["creditos"] == 0 and fc.llamadas == []
    assert se.leer([proyecto()], tope=10, dias=0, scrape=fc, hilos=1, aviso=lambda _: None)["iguales"] == 2


def test_un_documento_nuevo_queda_como_cambio_con_sus_lineas():
    se.leer([proyecto()], tope=10, scrape=Firecrawl(), hilos=1, aviso=lambda _: None)
    nueva = ("| 5 | 2026010099 | 2026-01-35-5 | [ICSARA](https://seia.sea.gob.cl/documentos/documento.php?idDocumento=1) "
             "| Servicio Evaluación Ambiental, I Región de Tarapaca | Compañía Minera Cerro Colorado Ltda... "
             "| 20/12/2026 09:00:00 | ![](https://seia.sea.gob.cl/img/go.svg) |")
    fc = Firecrawl(expedientes=[expediente("2026/12/20/cccc-dddd", nueva)])
    cuenta = se.leer([proyecto()], tope=10, dias=0, scrape=fc, hilos=1, aviso=lambda _: None)
    assert (cuenta["cambios"], cuenta["iguales"]) == (1, 1)
    d = almacen.diferencia(se.URL["expediente"].format(id=ID))
    assert (d["agregadas"], d["quitadas"]) == (1, 0)
    assert d["cambios"][0].startswith("+| 5 | 2026010099 | 2026-01-35-5 | [ICSARA](")  # el folio no es un teléfono


def test_una_lista_que_no_cargo_se_reintenta_y_si_sigue_vacia_no_se_guarda():
    vacia = "## Ficha del Proyecto: X\n\nFecha de Generación\n\n#### Simbología\n"
    fc = Firecrawl(expedientes=[vacia, expediente()])  # la segunda vez sí carga
    cuenta = se.leer([proyecto()], tope=10, solo=("expediente",), scrape=fc, hilos=1, aviso=lambda _: None)
    assert (cuenta["nuevas"], cuenta["creditos"]) == (1, 2)
    assert fc.llamadas[1][1]["actions"][-1] == {"type": "wait", "milliseconds": se.REINTENTO_MS}

    otro = proyecto(id="42")
    fc = Firecrawl(expedientes=[vacia])
    avisos: list[str] = []
    cuenta = se.leer([otro], tope=10, solo=("expediente",), scrape=fc, hilos=1, aviso=avisos.append)
    assert (cuenta["vacias"], cuenta["nuevas"], cuenta["creditos"]) == (1, 0, 2)
    assert almacen.pagina(se.URL["expediente"].format(id="42")) is None and "no se guarda" in avisos[0]


def test_una_ficha_a_medias_tambien_se_reintenta():
    class AMedias(Firecrawl):
        def __call__(self, url, formats=("markdown",), **opciones):
            self.llamadas.append((url, opciones))
            return {"markdown": FICHA if len(self.llamadas) > 1 else "## Ficha del Proyecto: X"}

    fc = AMedias()
    cuenta = se.leer([proyecto()], tope=10, solo=("ficha",), scrape=fc, hilos=1, aviso=lambda _: None)
    assert (cuenta["nuevas"], cuenta["creditos"]) == (1, 2)
    assert [len(o["actions"]) for _, o in fc.llamadas] == [1, 2]


def test_el_tope_detiene_la_lectura():
    tres = [proyecto(id=str(i)) for i in (1, 2, 3)]
    fc = Firecrawl()
    cuenta = se.leer(tres, tope=3, scrape=fc, hilos=1, aviso=lambda _: None)
    assert cuenta["creditos"] == 3 and len(fc.llamadas) == 3 and cuenta["sin_cupo"] == 3
    assert cuenta["nuevas"] == 3


def test_una_pagina_que_falla_no_detiene_las_demas():
    def scrape(url, formats=("markdown",), **opciones):
        if "fichaPrincipal" in url:
            raise RuntimeError("HTTP 500")
        return {"markdown": expediente()}

    avisos: list[str] = []
    cuenta = se.leer([proyecto()], tope=10, scrape=scrape, hilos=1, aviso=avisos.append)
    assert (cuenta["fallidas"], cuenta["nuevas"]) == (1, 1) and any("falla" in a for a in avisos)


# ---------- respaldo ----------

def test_respaldar_copia_una_vez_al_dia_y_conserva_las_ultimas(tmp_path):
    assert almacen.respaldar(tmp_path / "r") is None  # todavía no hay almacén
    almacen.guardar("https://seia.sea.gob.cl/x", "hola")
    carpeta = tmp_path / "r"
    carpeta.mkdir()
    for dia in ("20200101", "20200102", "20200103"):
        (carpeta / f"almacen-{dia}.sqlite").write_bytes(b"vieja")
    copia = almacen.respaldar(carpeta, conservar=2)
    assert copia is not None and copia.is_file() and copia.stat().st_size > 1000
    assert sorted(a.name for a in carpeta.iterdir()) == ["almacen-20200103.sqlite", copia.name]
    antes = copia.stat().st_mtime_ns
    almacen.guardar("https://seia.sea.gob.cl/y", "otra")
    assert almacen.respaldar(carpeta, conservar=2) == copia and copia.stat().st_mtime_ns == antes


# ---------- lo guardado, para la ficha del mapa ----------

def test_resumen_del_expediente_para_la_ficha():
    assert se.resumen(f"seia:{ID}") == {"disponible": False, "id": ID,
                                        "motivo": "Este proyecto todavía no se ha leído del SEIA."}
    se.leer([proyecto()], tope=10, scrape=Firecrawl(), hilos=1, aviso=lambda _: None)
    r = se.resumen(f"seia:{ID}")
    assert r["disponible"] and r["estado"] == "En Calificación" and r["inversion"] == "1.500,0000 Millones de Dólares"
    assert r["descripcion"] == "Producción de cátodos de cobre a 65 km de Pozo Almonte." and r["certeza"] == "oficial"
    assert r["url"] == se.URL["expediente"].format(id=ID) and r["leido"].endswith("Z")
    d = r["documentos"]
    assert (d["total"], d["primero"]) == (4, "2026-07-01")
    # lo último primero, sin los avisos de notificación y sin nombres de personas
    assert [x["documento"] for x in d["ultimos"]] == ["Anexo Participación Ciudadana", "Observación ciudadana",
                                                      "Estudio de impacto ambiental"]
    assert d["ultimos"][1]["de"] == "persona natural" and "novedades" not in r


def test_resumen_dice_que_documentos_entraron_desde_la_lectura_anterior():
    se.leer([proyecto()], tope=10, scrape=Firecrawl(), hilos=1, aviso=lambda _: None)
    nueva = ("| 5 | 2026010099 | 2026-01-35-5 | [ICSARA](https://seia.sea.gob.cl/documentos/documento.php?idDocumento=1) "
             "| Servicio Evaluación Ambiental, I Región de Tarapaca | Compañía Minera Cerro Colorado Ltda... "
             "| 20/12/2026 09:00:00 | ![](https://seia.sea.gob.cl/img/go.svg) |")
    se.leer([proyecto()], tope=10, dias=0, scrape=Firecrawl(expedientes=[expediente("x", nueva)]), hilos=1,
            aviso=lambda _: None)
    r = se.resumen(ID)
    assert r["documentos"]["total"] == 5 and r["documentos"]["ultimos"][0]["documento"] == "ICSARA"
    assert [x["documento"] for x in r["novedades"]["documentos"]] == ["ICSARA"]
    assert r["novedades"]["documentos"][0]["fecha"] == "2026-12-20"


def test_ruta_del_expediente(monkeypatch):
    from starlette.testclient import TestClient

    from hif.zona import api
    cliente = TestClient(api.app)
    assert cliente.get("/api/proyecto/expediente").status_code == 400
    assert cliente.get("/api/proyecto/expediente?id=seia:abc").status_code == 400
    assert cliente.get(f"/api/proyecto/expediente?id=seia:{ID}").json()["disponible"] is False
    se.leer([proyecto()], tope=10, scrape=Firecrawl(), hilos=1, aviso=lambda _: None)
    assert cliente.get(f"/api/proyecto/expediente?id=seia:{ID}").json()["documentos"]["total"] == 4
    # en el sitio público el almacén no se consulta
    monkeypatch.setenv("ZONA_PUBLICO", "1")
    r = cliente.get(f"/api/proyecto/expediente?id=seia:{ID}").json()
    assert r["disponible"] is False and "sitio público" in r["motivo"]
