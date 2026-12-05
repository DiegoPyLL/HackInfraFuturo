"""Los casos del issue #7 para hif/verify.py."""
from hif.fuentes import Fuente, Parte, Registro
from hif.verify import verificar, verificar_cita

ART14 = ("La autoridad o jefatura o jefe superior del órgano o servicio de la Administración del Estado, requerido, "
         "deberá pronunciarse sobre la solicitud, sea entregando la información solicitada o negándose a ello, en un "
         "plazo máximo de veinte días hábiles, contado desde la recepción de la solicitud.")
ART15 = "Cuando la información solicitada esté permanentemente a disposición del público, se comunicará al solicitante."


def registro(url="https://www.bcn.cl/leychile/navegar?idNorma=276363", derogada=False):
    r = Registro()
    r.agregar(Fuente("croma:276363", "Ley 20.285", url, [Parte("Artículo 14", ART14), Parte("Artículo 15", ART15),
                                                          Parte("Artículo 16", "Derogado por la ley que corresponda en cada caso.", derogada=True)],
                     derogada=derogada))
    return r


def cita(texto, articulo="Artículo 14", fuente_id="croma:276363"):
    return {"fuente_id": fuente_id, "norma": "Ley 20.285", "articulo": articulo, "texto_citado": texto}


def test_cita_correcta_pasa():
    r = verificar_cita(cita("en un plazo máximo de veinte días hábiles, contado desde la recepción"), registro())
    assert r.ok and r.articulo_real == "Artículo 14" and r.advertencias == []


def test_texto_inventado_falla():
    r = verificar_cita(cita("en un plazo máximo de treinta días corridos desde la recepción"), registro())
    assert not r.ok and "no aparece" in r.motivo


def test_articulo_equivocado_con_texto_real_falla():
    r = verificar_cita(cita("en un plazo máximo de veinte días hábiles", articulo="Artículo 15"), registro())
    assert not r.ok and "Artículo 14" in r.motivo


def test_fuente_inexistente_falla():
    r = verificar_cita(cita("en un plazo máximo de veinte días hábiles", fuente_id="croma:999"), registro())
    assert not r.ok and "no se leyó" in r.motivo


def test_dominio_no_oficial_pasa_marcado():
    r = verificar_cita(cita("en un plazo máximo de veinte días hábiles"), registro(url="https://blog.ejemplo.com/ley"))
    assert r.ok and "fuente no oficial" in r.advertencias


def test_tildes_espacios_y_comillas_no_importan():
    r = verificar_cita(cita("«EN UN   PLAZO maximo de veinte dias habiles»", articulo="art. 14°"), registro())
    assert r.ok


def test_difuso_tolera_un_error_minimo_pero_no_un_cambio_de_sentido():
    assert verificar_cita(cita("deberá pronunciarse sobre la solicitd, sea entregando la informacion solicitada o negandose a ello"), registro()).ok
    for cambio in ("en un plazo máximo de cuarenta días hábiles, contado desde la recepción",
                   "en un plazo máximo de veinte días corridos, contado desde la recepción",
                   "deberá pronunciarse sobre la solicitud, sea entregando la información solicitada o negándose a eso"):
        assert not verificar_cita(cita(cambio), registro()).ok, cambio


def test_derogada_avisa():
    assert "la norma está derogada" in verificar_cita(cita("en un plazo máximo de veinte días hábiles"), registro(derogada=True)).advertencias
    r = verificar_cita(cita("Derogado por la ley que corresponda en cada caso", articulo="Artículo 16"), registro())
    assert r.ok and "Artículo 16 está derogado" in r.advertencias


def test_largo_de_la_cita():
    assert not verificar_cita(cita("veinte días hábiles"), registro()).ok
    assert len(verificar([cita("x" * 3), None], registro())) == 2
