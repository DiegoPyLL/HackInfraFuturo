"""«Buscar otra ley»: cualquier norma de Ley Chile, no solo los PDF precargados.

Busca con Croma. Si no hay llave de Croma pero sí de Firecrawl, acepta el enlace de la norma en bcn.cl.
La norma elegida queda en st.session_state["ley_externa"] y app.py la agrega al selector de documentos.
"""
import streamlit as st

from core import ley_chile, servicios


@st.cache_data(show_spinner="Buscando en Ley Chile…", ttl=6 * 3600, max_entries=200)
def _buscar(consulta):
    return ley_chile.buscar(consulta)  # cada búsqueda nueva cuesta 1 crédito de Croma; la caché evita repetirla


def _elegir(ley):
    st.session_state["ley_externa"] = {"id": ley["id"], "titulo": ley["titulo_corto"]}
    st.session_state.pop("ley_resultados", None)


def render():
    con_croma, con_web = servicios.disponible("croma"), servicios.disponible("firecrawl")
    if not (con_croma or con_web):
        return
    ayuda = "Nombre, número o tema" if con_croma else "Enlace de la norma en bcn.cl"
    with st.expander("Buscar otra ley en Ley Chile", icon=":material/travel_explore:",
                     expanded=bool(st.session_state.get("ley_resultados"))):
        with st.form("form_buscar_ley", border=False):
            consulta = st.text_input(ayuda, max_chars=300,
                                     placeholder="Ej: Ley 21.719, protección de datos, licencias médicas" if con_croma
                                     else "Ej: https://www.bcn.cl/leychile/navegar?idNorma=1141599")
            buscar = st.form_submit_button("Buscar", icon=":material/search:")
        consulta = consulta.strip()
        if buscar and consulta:
            if consulta.startswith("http"):
                if not con_web or not ley_chile.oficial(consulta):
                    st.warning("Solo podemos abrir enlaces de sitios oficiales, como bcn.cl.", icon=":material/link_off:")
                else:
                    _elegir({"id": ley_chile.WEB + consulta, "titulo_corto": consulta})
                    st.rerun()
            elif not con_croma:
                st.info("Pega el enlace de la norma en bcn.cl.", icon=":material/link:")
            else:
                try:
                    st.session_state["ley_resultados"] = _buscar(consulta)
                except servicios.ServiceError:
                    st.warning("Ley Chile no respondió. Intenta en un rato.", icon=":material/cloud_off:")
        resultados = st.session_state.get("ley_resultados")
        if resultados == []:
            st.info("No encontramos normas con esas palabras. Prueba con el número o con menos palabras.",
                    icon=":material/search_off:")
        for ley in resultados or []:
            titulo = ley["titulo"] if len(ley["titulo"]) <= 110 else ley["titulo"][:107].rsplit(" ", 1)[0] + "…"
            detalle = " · ".join(x for x in (ley["fecha"][:4], "derogada" if ley["derogada"] else "") if x)
            ley = {**ley, "titulo_corto": f"{ley['nombre']} · {titulo}"}
            st.button(f"**{ley['nombre']}** · {titulo}" + (f" ({detalle})" if detalle else ""), key=f"ley-{ley['id']}",
                      on_click=_elegir, args=(ley,), width="stretch")
        st.caption("Texto vigente desde la Biblioteca del Congreso Nacional, vía Croma"
                   + (" (Firecrawl de respaldo)." if con_web else "."))
