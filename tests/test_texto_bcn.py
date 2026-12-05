"""Corte por artículo y limpieza de notas al margen del texto de bcn.cl (con los casos reales del Código del Trabajo)."""
from hif.normativa import indice, texto_bcn

# Fragmentos reales de la página del Código del Trabajo en bcn.cl (5-dic-2026), recortados.
MUESTRA = """Ley Chile - dfl 1 (16-ene-2003) M. del Trabajo y Previsión Social

 TITULO PRELIMINAR

 Artículo 1.o Las relaciones laborales entre L. 18620 ART. PRIMERO Art. 1º los empleadores y los trabajadores se regularán por este Código y por sus leyes complementarias.

NOTA:
 El artículo 2º de la LEY 19945 interpreta el presente inciso.

 Artículo 9 bis.- En Ley 21327 Art. 1 N° 1 D.O. 30.04.2021 conformidad a lo dispuesto en el artículo 515, el empleador deberá registrar los contratos.

 Capítulo IV

 DE LA JORNADA DE TRABAJO

 Artículo 22.- Ley 21561 Art. 1 N° 1 a) D.O. 26.04.2023 La duración de la jornada ordinaria de trabajo no excederá de cuarenta horas semanales.

 Queda Ley 21561 Art. 1 N° 1 b) D.O. 26.04.2023 rán excluidos de la limitación de jornada los gerentes.

 Art. 30. Se entiende por jornada L. 19.250 extraordinaria la que excede del máximo legal.

 Artículo 152 Ley 21220 Art. Único N° 2 quáter G.- Las partes podrán pactar la modalidad de trabajo a distancia o teletrabajo.

 Artículo 152 quinqu Ley 21431 Art. único N° 2 D.O. 11.03.2022 ies A.- Del aviso previo por terminación del contrato.

 Artículo 161.- Sin perjuicio de lo señalado en Ley 19759 Art. único N° 5, letras a) y b) D.O. 05.10.2001 los artículos precedentes, el empleador podrá poner término al contrato.

 Artículo 183-AA.- La usuaria que contrate a un trabajador de servicios transitorios responderá.

 Artículo 211-A.- La Ley 21643 Art. 1 N° 9 D.O. 15.01.2024 s trabajadoras y los trabajadores tienen derecho a que el empleador adopte medidas. Las trabajadoras deben ser protegidas.

 Art. 519. Se entiende por la Inspección del Trabajo la que corresponda. Sus actas quedarán a disposición.

 Art. 1o Las disposiciones de este Código L. 18.620 Art. 1º TRANSITORIO no alteran las normas previsionales.

 Anótese, tómese razón, regístrese, comuníquese y publíquese.- RICARDO LAGOS ESCOBAR
"""


def _por_etiqueta():
    return {a.articulo: a for a in texto_bcn.parsear(MUESTRA)}


def test_corta_por_articulo_con_sufijos_y_transitorios():
    arts = texto_bcn.parsear(MUESTRA)
    assert [a.articulo for a in arts] == [
        "Artículo 1", "Artículo 9 bis", "Artículo 22", "Artículo 30", "Artículo 152 quáter G",
        "Artículo 152 quinquies A", "Artículo 161", "Artículo 183-AA", "Artículo 211-A", "Artículo 519",
        "Artículo 1 transitorio"]
    assert arts[-1].transitorio and not arts[0].transitorio


def test_quita_las_notas_al_margen_y_las_guarda_aparte():
    a = _por_etiqueta()
    assert a["Artículo 1"].texto == ("Las relaciones laborales entre los empleadores y los trabajadores se regularán por "
                                     "este Código y por sus leyes complementarias.")
    assert a["Artículo 1"].modificaciones == ["L. 18620 ART. PRIMERO Art. 1º"]
    assert a["Artículo 9 bis"].texto.startswith("En conformidad a lo dispuesto en el artículo 515")
    assert a["Artículo 30"].texto == "Se entiende por jornada extraordinaria la que excede del máximo legal."
    assert a["Artículo 161"].texto.startswith("Sin perjuicio de lo señalado en los artículos precedentes, el empleador")
    assert a["Artículo 1 transitorio"].texto == "Las disposiciones de este Código no alteran las normas previsionales."
    assert not any("D.O." in x.texto or "L. 1" in x.texto for x in a.values())


def test_une_palabras_partidas_por_una_nota():
    a = _por_etiqueta()
    assert "Quedarán excluidos de la limitación de jornada" in a["Artículo 22"].texto
    assert a["Artículo 22"].modificaciones == ["Ley 21561 Art. 1 N° 1 a) D.O. 26.04.2023",
                                               "Ley 21561 Art. 1 N° 1 b) D.O. 26.04.2023"]
    assert a["Artículo 211-A"].texto.startswith("Las trabajadoras y los trabajadores tienen derecho")


def test_separa_notas_bcn_y_titulos():
    a = _por_etiqueta()
    assert a["Artículo 1"].notas_bcn[0] == "NOTA:" and "LEY 19945" in a["Artículo 1"].notas_bcn[1]
    assert "NOTA" not in a["Artículo 1"].texto
    assert a["Artículo 22"].seccion == "Capítulo IV · DE LA JORNADA DE TRABAJO"
    assert "JORNADA DE TRABAJO" not in a["Artículo 9 bis"].texto


def test_indice_del_codigo_del_trabajo_precargado():
    norma = indice.cargar("código del trabajo")
    assert norma and norma["norm_id"] == "207436" and indice.cargar("DFL 1 de 2002") is norma
    assert norma["control"]["etiquetas_repetidas"] == [] and norma["control"]["restos_de_notas"] == 0
    art22 = indice.articulo(norma, "art. 22")
    assert art22["texto"].startswith("La duración de la jornada ordinaria de trabajo no excederá de cuarenta horas semanales")
    assert indice.articulo(norma, "Artículo 152 quáter G")["articulo"] == "Artículo 152 quáter G"
    assert indice.articulo(norma, "1 transitorio")["transitorio"]
    assert indice.articulo(norma, "999") is None
    assert "Artículo 31" in [a["articulo"] for a in indice.buscar(norma, "horas extraordinarias")]
    assert "21.561" in norma["advertencia"]
