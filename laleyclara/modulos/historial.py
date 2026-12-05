"""«¿Qué cambió en esta ley?»: línea de tiempo de las modificaciones, desde Ley Chile vía Croma.

Se busca solo cuando la persona lo pide (1 o 2 créditos de Croma) y queda en caché un día. Si el documento es un PDF
guardado y la ley cambió después de su versión, se avisa y se ofrece abrir la versión vigente.
"""
from datetime import date
from html import escape

import streamlit as st

from core import contexto, historial, servicios
from core.ley_chile import CROMA

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
MAX_ARTICULOS = 12


def fecha(iso):
    """"2025-12-31" -> "31 dic 2025"."""
    try:
        d = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return str(iso or "")
    return f"{d.day} {MESES[d.month - 1]} {d.year}"


@st.cache_data(show_spinner="Revisando el historial en Ley Chile…", ttl=24 * 3600, max_entries=100)
def _historial(archivo, titulo, fuente_nombre):
    try:
        return historial.de_documento({"archivo": archivo, "titulo": titulo, "fuente_nombre": fuente_nombre}), None
    except historial.ErrorHistorial as e:
        return None, str(e)


def _abrir(norm_id, titulo):
    st.session_state["ley_externa"] = {"id": f"{CROMA}{norm_id}", "titulo": titulo}
    st.session_state.pop("ley_resultados", None)


def _articulos(lista):
    if not lista:
        return ('<p class="fc-historial-nota">Hoy ningún artículo conserva el texto exacto de este cambio: '
                'lo volvió a modificar una ley posterior.</p>')
    extra = f" y {len(lista) - MAX_ARTICULOS} más" if len(lista) > MAX_ARTICULOS else ""
    return f'<p class="fc-historial-arts">{escape(", ".join(lista[:MAX_ARTICULOS]) + extra)}</p>'


def _linea_de_tiempo(h):
    filas = []
    for i, c in enumerate(h["cambios"]):
        vigente = ' <span class="fc-pill">Versión vigente</span>' if i == 0 else ""
        enlace = (f' · <a href="{escape(c["url"], quote=True)}" target="_blank" rel="noopener">ver en Ley Chile</a>'
                  if c.get("url") else "")
        titulo = f'<br><span class="fc-historial-titulo">{escape(c["titulo"])}</span>' if c.get("titulo") else ""
        filas.append(f'<li><p class="fc-historial-fecha">Desde el {escape(fecha(c["desde"]))}{vigente}</p>'
                     f'<p><strong>{escape(c["tipo"] or "Cambio")} por la {escape(c["ley"])}</strong>{enlace}{titulo}</p>'
                     f'{_articulos(c["articulos"])}</li>')
    for o in h["otras_fechas"]:
        filas.append(f'<li><p class="fc-historial-fecha">Texto con fecha {escape(fecha(o["desde"]))}</p>'
                     f'{_articulos(o["articulos"])}</li>')
    filas.append(f'<li><p class="fc-historial-fecha">{escape(fecha(h["publicacion"]))}</p>'
                 f'<p><strong>Publicación de la ley</strong></p>'
                 + (f'<p class="fc-historial-arts">Sin cambios desde entonces: {len(h["originales"])} artículos</p>'
                    if h["originales"] else "") + "</li>")
    return f'<ol class="fc-historial">{"".join(filas)}</ol>'


def aviso_desactualizado(doc):
    """Si el PDF guardado es anterior a la versión vigente, lo dice arriba.

    Se revisa solo para los PDF guardados que indican su versión: son pocos y la consulta queda en caché un día
    para todas las personas (2 créditos por PDF al día como máximo).
    """
    if (str(doc.get("archivo", "")).startswith(CROMA) or not historial.fecha_pdf(doc)
            or not contexto.numero_ley(doc) or not servicios.disponible("croma")):
        return
    h, _ = _historial(doc["archivo"], doc["titulo"], doc.get("fuente_nombre") or "")
    if not h or not h["documento_desactualizado"]:
        return
    leyes = ", ".join(dict.fromkeys(c["ley"] for c in h["cambios_posteriores"])) or "una norma posterior"
    st.warning(f"Este PDF es la versión del {fecha(h['fecha_documento'])}. La ley cambió después "
               f"({leyes}) y hoy rige la versión del {fecha(h['vigente_desde'])}.",
               title="Puede que este texto no esté al día", icon=":material/update:")
    st.button("Abrir la versión vigente", icon=":material/arrow_forward:", key=f"hist_vig_{doc['archivo']}",
              on_click=_abrir, args=(h["norm_id"], f"{h['nombre']} · versión vigente"))


def render(doc):
    if not contexto.numero_ley(doc) or not servicios.disponible("croma"):
        return
    clave = f"hist_{doc['archivo']}"
    with st.expander("¿Qué cambió en esta ley?", icon=":material/history:", expanded=clave in st.session_state):
        st.caption("Qué leyes la modificaron, desde cuándo rige cada cambio y qué artículos tocó. "
                   "Datos de Ley Chile (Biblioteca del Congreso Nacional), vía Croma.")
        if clave not in st.session_state:
            if st.button("Ver historial", icon=":material/history:", key=f"hist_btn_{doc['archivo']}"):
                st.session_state[clave] = _historial(doc["archivo"], doc["titulo"], doc.get("fuente_nombre") or "")
                st.rerun()
            return
        h, error = st.session_state[clave]
        if error:
            st.info(error, icon=":material/info:")
            return
        if not h["cambios"]:
            st.success(f"Esta ley no ha tenido modificaciones desde su publicación ({fecha(h['publicacion'])}).",
                       icon=":material/check_circle:")
            return
        st.html(f'<p class="fc-historial-resumen">{h["versiones"]} versiones · '
                f'vigente desde el {escape(fecha(h["vigente_desde"]))}</p>{_linea_de_tiempo(h)}')
        if h["parcial"]:
            st.caption("Es una norma muy larga: el detalle por artículo cubre solo su primera parte.")
        modificadoras = [c for c in h["cambios"] if c.get("norm_id")]
        if modificadoras:
            st.caption("Abrir una ley modificadora en La Ley Clara:")
            for i in range(0, len(modificadoras), 3):  # de a 3 por fila, en orden de la más reciente a la más antigua
                for col, c in zip(st.columns(3), modificadoras[i:i + 3]):
                    col.button(c["ley"], key=f"hist_abrir_{doc['archivo']}_{c['norm_id']}", icon=":material/open_in_new:",
                               on_click=_abrir, args=(c["norm_id"], f"{c['ley']} · {(c.get('titulo') or '')[:80]}".rstrip(" ·")))
