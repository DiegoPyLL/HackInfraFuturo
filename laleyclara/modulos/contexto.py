"""«Cómo se aplica esta ley»: fallos y dictámenes que mencionan la ley, desde fuentes oficiales vía Croma.

Se busca solo cuando la persona lo pide (cada fuente gasta 1 o 2 créditos de Croma) y el resultado queda en caché un día.
Son registros oficiales tal como los publica cada organismo: La Ley Clara no los resume ni los interpreta.
"""
from html import escape

import streamlit as st

from core import contexto, servicios

LARGO_DETALLE = 220


@st.cache_data(show_spinner="Buscando en tribunales y organismos…", ttl=24 * 3600, max_entries=100)
def _buscar(numero, titulo):
    return contexto.buscar({"titulo": titulo})


def _recortar(texto, limite=LARGO_DETALLE):
    texto = " ".join(str(texto or "").split())
    return texto if len(texto) <= limite else texto[:limite].rsplit(" ", 1)[0] + "…"


def _item(it):
    titulo = escape(_recortar(it.get("titulo"), 120))
    enlace = (f' <a href="{escape(it["url"], quote=True)}" target="_blank" rel="noopener">Ver documento oficial</a>'
              if (it.get("url") or "").startswith("https://") else "")
    fecha = f'<span class="fc-contexto-fecha">{escape(it["fecha"])}</span> · ' if it.get("fecha") else ""
    detalle = f'<br><span class="fc-contexto-detalle">{escape(_recortar(it.get("detalle")))}</span>' if it.get("detalle") else ""
    return f"<li>{fecha}<strong>{titulo}</strong>{detalle}{enlace}</li>"


def render(doc):
    numero = contexto.numero_ley(doc)
    if not numero or not servicios.disponible("croma"):
        return
    with st.expander(f"Cómo se aplica la Ley {contexto.con_puntos(numero)}: fallos y dictámenes",
                     icon=":material/gavel:", expanded=bool(st.session_state.get(f"ctx_{numero}"))):
        st.caption("Corte Suprema, Tribunal Constitucional, Contraloría, Dirección del Trabajo y SUSESO. "
                   "Registros oficiales tal como los publica cada organismo, vía Croma.")
        if not st.session_state.get(f"ctx_{numero}"):
            if st.button("Buscar fallos y dictámenes", icon=":material/search:", key=f"ctx_btn_{numero}"):
                st.session_state[f"ctx_{numero}"] = True
                st.rerun()
            return
        r = _buscar(numero, doc["titulo"])
        if not r:
            st.info("No pudimos buscar ahora. Intenta en un rato.", icon=":material/cloud_off:")
            return
        con_algo = [f for f in r["fuentes"] if f["items"]]
        if not con_algo and not any(f["error"] for f in r["fuentes"]):
            st.info("No encontramos fallos ni dictámenes que mencionen esta ley.", icon=":material/search_off:")
        for f in r["fuentes"]:
            if f["error"]:
                st.caption(f"{f['nombre']}: {f['error']}")
                continue
            if not f["items"]:
                continue
            cuantos = f"{f['total']:,}".replace(",", ".")
            total = (f" · {cuantos} en total" if f.get("exacto", True) else f" · más de {cuantos}")                 if f["total"] > len(f["items"]) else ""
            st.html(f'<section class="fc-contexto"><p class="fc-antetitulo">{escape(f["nombre"])}</p>'
                    f'<p class="fc-contexto-que">{escape(f["que_es"])}{escape(total)}</p>'
                    f'<ul class="fc-contexto-lista">{"".join(_item(it) for it in f["items"])}</ul></section>')
        st.caption("Estos documentos no los escribe ni los resume La Ley Clara. Ábrelos en la fuente para leerlos completos.")
