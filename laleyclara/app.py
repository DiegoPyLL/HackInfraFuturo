"""La Ley Clara: entender, verificar y preguntar sobre un documento público oficial.

Ejecutar con:  streamlit run app.py
La cuenta es opcional y por defecto está desactivada (ver modulos/cuenta.py). Lo que escribe la persona vive
solo en st.session_state; se guarda únicamente si ella lo autoriza al votar una respuesta (ver core/votos.py).
"""
import os
from html import escape

import streamlit as st

from core import documento, ley_chile
from core.llm import ErrorLLM, cadena
from modulos import accesibilidad, buscar_ley, contexto, cuenta, explicame, historial, panel, transparencia, verifica
from modulos.comun import PESTANAS, STATIC, enlace_fuente, estilos, logo

st.set_page_config(page_title="La Ley Clara", page_icon=str(STATIC / "favicon.svg"), layout="centered")
estilos()


@st.cache_data(show_spinner=False)
def cargar_documento(archivo):
    return documento.cargar(archivo)


@st.cache_data(show_spinner="Trayendo el texto oficial desde Ley Chile…", ttl=6 * 3600, max_entries=30)
def cargar_externa(archivo):
    return ley_chile.cargar(archivo)  # la caché evita gastar créditos de Croma o Firecrawl en cada recarga


def inicio():
    catalogo = documento.listar()
    if not catalogo:
        st.error("No hay documentos registrados en data/documentos/catalogo.yaml.")
        st.stop()
    titulos = {d["titulo"]: d["archivo"] for d in catalogo}
    buscar_ley.render()
    externa = st.session_state.get("ley_externa")
    if externa:  # la norma buscada en Ley Chile va primero y queda elegida
        titulos = {externa["titulo"]: externa["id"], **{t: a for t, a in titulos.items() if a != externa["id"]}}
    opciones = list(titulos)
    predeterminado = next((d["titulo"] for d in catalogo if d.get("predeterminado")), None)
    if os.getenv("DOCUMENTO_PREDETERMINADO", "1") == "0":  # las pruebas abren el primero de la lista
        predeterminado = None
    inicial = 0 if externa or predeterminado not in opciones else opciones.index(predeterminado)
    elegido = st.selectbox("Documento", opciones, index=inicial) if len(titulos) > 1 else next(iter(titulos))
    archivo = titulos[elegido]
    if st.session_state.get("doc_actual") != archivo:  # al cambiar de documento se borran los resultados
        for clave in ("exp", "ver", "est", "faq_abierta", "ver_texto", "ver_recortado", "ver_archivo",
                      "ver_camara", "ver_camara_activa"):
            st.session_state.pop(clave, None)
        st.session_state["doc_actual"] = archivo
    if ley_chile.es_externa(archivo):
        try:
            doc = cargar_externa(archivo)
        except ley_chile.ErrorLey as e:
            st.session_state.pop("ley_externa", None)
            st.error(str(e), icon=":material/cloud_off:")
            st.button("Volver a las leyes guardadas", icon=":material/arrow_back:")
            st.stop()
    else:
        doc = cargar_documento(archivo)

    # El documento es el protagonista: nombre y fuente oficial siempre arriba.
    pills = ['<span class="fc-pill fc-pill--aviso">Ejemplo ficticio · no es un documento oficial</span>'] if doc.get("ficticio") else []
    if doc.get("derogada"):
        pills.append('<span class="fc-pill fc-pill--aviso">Norma derogada · ya no está vigente</span>')
    if doc.get("origen"):
        pills.append(f'<span class="fc-pill">Texto vigente vía {escape(doc["origen"])}</span>')
    try:
        modelos = [m for _, m in cadena()]
        respaldo = f" (+{len(modelos) - 1} de respaldo)" if len(modelos) > 1 else ""
        detalle = escape(" → ".join(modelos) + " · Detalle en DECLARACION_IA.md")
        pills.append(f'<span class="fc-pill" title="{detalle}">IA: {escape(modelos[0])}{respaldo}</span>')
    except ErrorLLM as e:
        st.error(str(e))
    st.html(f'<section class="fc-doc"><p class="fc-antetitulo">Estás leyendo</p><h1>{escape(doc["titulo"])}</h1>'
            f'<p class="fc-fuente">{enlace_fuente(doc)}</p><div class="fc-pills">{"".join(pills)}</div></section>')

    if doc.get("recortado"):
        st.warning("Esta norma es muy larga y solo cargamos su primera parte. Si tu duda es sobre un artículo del final, "
                   "revisa el texto oficial.", icon=":material/content_cut:")
    if doc.get("advertencias"):
        st.warning(" ".join(doc["advertencias"]), title="Sobre esta fuente", icon=":material/info:")
    st.info("**Esta herramienta usa inteligencia artificial.** Puede equivocarse: revisa el texto oficial y decide tú.",
            icon=":material/smart_toy:")

    historial.aviso_desactualizado(doc)  # el PDF guardado es anterior a la versión vigente
    historial.render(doc)  # qué leyes la modificaron y qué artículos tocaron
    contexto.render(doc)  # fallos y dictámenes sobre la ley, solo si la persona los pide

    tab1, tab2, tab3 = st.tabs(PESTANAS, key="pestana", on_change="rerun")
    with tab1:
        explicame.render(doc)
    with tab2:
        verifica.render(doc)
    with tab3:
        transparencia.render(doc)


PAGINA_INICIO = st.Page(inicio, title="La Ley Clara", default=True)
PAGINA_CALIDAD = st.Page(panel.render, title="Calidad de las respuestas · La Ley Clara", url_path="calidad")

st.html(f'<header class="fc-marca">{logo(44)}<div><p class="fc-logotipo">La Ley <mark>Clara</mark></p>'
        '<p class="fc-lema">La ley en simple, con la cita a la vista.</p></div></header>')
accesibilidad.render_panel()
cuenta.render()
pagina = st.navigation([PAGINA_INICIO, PAGINA_CALIDAD], position="hidden")
pagina.run()
if pagina.url_path == PAGINA_CALIDAD.url_path:
    st.page_link(PAGINA_INICIO, label="Volver a La Ley Clara", icon=":material/arrow_back:")
else:
    st.page_link(PAGINA_CALIDAD, label="Cómo nos va", icon=":material/insights:")

st.html(f'<footer class="fc-pie">{logo(16)}<span>Solo explica el documento. No opina ni recomienda.</span></footer>')
