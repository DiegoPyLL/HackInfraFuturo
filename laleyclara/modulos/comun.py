"""Piezas de interfaz compartidas. Estilos en static/estilo.css; criterios en DESIGN.md."""
import sys
import time
import uuid
from html import escape
from pathlib import Path

import streamlit as st

from core import cache_respuestas, filtro, limites, metricas, votos
from core.citas import donde
from core.llm import ErrorLLM
from modulos import cuenta

STATIC = Path(__file__).resolve().parents[1] / "static"
PESTANAS = [":material/menu_book: Explícame", ":material/compare_arrows: Verifica esto",
            ":material/account_balance: Pregúntale al Estado"]
_MODULOS = {"explicar": "Explícame", "comparar": "Verifica esto", "preparar_solicitud": "Pregúntale al Estado"}


def estilos():
    # st.html sanea las etiquetas <style>; st.markdown las respeta.
    st.markdown(f"<style>{(STATIC / 'estilo.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def logo(px=32):
    return f'<img src="app/static/logo.svg" width="{px}" height="{px}" alt="">'


def encabezado(antetitulo, titulo, bajada):
    st.html(f'<div class="fc-seccion"><p class="fc-antetitulo">{escape(antetitulo)}</p>'
            f'<h2>{escape(titulo)}</h2><p class="fc-bajada">{escape(bajada)}</p></div>')


def permitir_consulta():
    """Comprueba el límite de uso. Muestra el aviso y devuelve False si no se permite."""
    tope = cuenta.permitir()
    if not tope:
        return True
    st.warning(cuenta.aviso_tope() if tope == limites.SESION
               else "Hay mucha gente consultando. Intenta en un minuto.",
               title="Un momento", icon=":material/hourglass_top:")
    return False


def repetido(firma, segundos=10):
    """True si la misma acción se pidió hace menos de `segundos` en esta sesión.

    Evita gastar dos consultas si alguien presiona dos veces el mismo botón. Solo se
    recuerda la última acción; no guarda el texto ni ningún dato de la persona.
    """
    ahora = time.monotonic()
    ultima = st.session_state.get("_ultima_accion") or (None, 0.0)
    if ultima[0] == firma and ahora - ultima[1] < segundos:
        return True
    st.session_state["_ultima_accion"] = (firma, ahora)
    return False


def _firma(funcion, args):
    """Identifica una consulta por función y por sus argumentos simples (texto, números)."""
    partes = [getattr(funcion, "__name__", str(funcion))]
    partes += [str(a) for a in args if isinstance(a, (str, int, float))]
    partes += [a["archivo"] for a in args if isinstance(a, dict) and a.get("archivo")]  # el documento también cuenta
    return "|".join(partes)


def ejecutar(funcion, *args, previo=None):
    """Llama a la IA con un indicador de espera. Si falla, avisa y devuelve None.

    El primer argumento de `funcion` es siempre el texto de la persona. Al resultado se le agrega
    lo necesario para votarlo: un id, ese texto (queda solo en la sesión) y con qué se generó.
    Si la consulta es un duplicado, devuelve `previo` (la respuesta que ya estaba en pantalla) para no borrarla.
    """
    if repetido(_firma(funcion, args)):
        st.toast("Ya hicimos esta consulta. Espera unos segundos.",
                 icon=":material/hourglass_top:")
        return previo
    nombre = getattr(funcion, "__name__", str(funcion))
    k, doc = _clave_cache(nombre, args)
    guardada = cache_respuestas.leer(k) if k else None
    if guardada:  # misma pregunta sobre la misma versión del documento: no se llama al modelo
        metricas.registrar("cache", nombre, 0.0, ok=True, acierto=True)
        cuenta.contar_consulta(_MODULOS.get(nombre, nombre))
        r, traza = guardada["respuesta"], guardada["traza"]
        r.update(id=uuid.uuid4().hex[:12], entrada=args[0], documento=st.session_state.get("doc_actual"),
                 traza=traza, desde_cache=True)
        return r
    if not permitir_consulta():
        return None
    try:
        with st.spinner("Leyendo el documento…"), metricas.medir("modelo", nombre):
            r = filtro.revisar_respuesta(funcion(*args))  # guardrail, capa 3
    except ErrorLLM as e:
        # El detalle técnico va solo a la consola de quien corre la app (nunca el texto de la persona).
        print(f"[La Ley Clara] Falló la llamada a la IA: {e}", file=sys.stderr)
        st.error("Intenta de nuevo en un momento.", title="No pudimos obtener respuesta", icon=":material/cloud_off:")
        return None
    cuenta.contar_consulta(_MODULOS.get(nombre, nombre))
    traza = votos.traza()
    if k and vale_guardar(r):
        cache_respuestas.guardar(k, nombre, args[0], doc, {"respuesta": dict(r), "traza": traza})
    r.update(id=uuid.uuid4().hex[:12], entrada=args[0], documento=st.session_state.get("doc_actual"), traza=traza)
    return r


def _clave_cache(nombre, args):
    """Clave del caché si la consulta es cacheable (texto + documento), o (None, None)."""
    doc = next((a for a in args if isinstance(a, dict) and a.get("fragmentos")), None)
    if not doc or not args or not isinstance(args[0], str):
        return None, None
    extras = [a for a in args[1:] if a is not doc and isinstance(a, (str, int, float, type(None)))]  # perfil…
    return cache_respuestas.clave(nombre, args[0], doc, extras), doc


def vale_guardar(r):
    """Solo se guardan respuestas completas. Una respuesta bloqueada o sin citas comprobadas se vuelve a intentar."""
    if r.get("bloqueada"):
        return False
    if r.get("categoria") in (filtro.OPINION, filtro.OTRO_TEMA, filtro.FUERA):
        return True
    return bool(r.get("frases") or r.get("comparaciones") or r.get("borrador"))


def _al_votar(r, pestana):
    valor = st.session_state.get(f"fc-pulgar-{r['id']}")
    if valor is None:
        return
    try:
        votos.votar(r, pestana, bueno=valor == 1)
    except OSError:
        st.toast("No pudimos guardar tu voto.", icon=":material/error:")
        return
    st.session_state.setdefault("votos", {})[r["id"]] = "bueno" if valor == 1 else "malo"


def _al_detallar(r):
    rid = r["id"]
    try:
        votos.detallar(r, st.session_state.get(f"fc-motivo-{rid}"), st.session_state.get(f"fc-autoriza-{rid}"))
    except OSError:
        st.toast("No pudimos guardar tu comentario.", icon=":material/error:")
    st.session_state["votos"][rid] = "listo"


def valorar(r, pestana):
    """Voto 👍/👎 bajo cada respuesta. Con 👎 pide el motivo y, solo si la persona autoriza, guarda el texto."""
    rid, estado = r["id"], st.session_state.get("votos", {}).get(r["id"])
    if r.get("desde_cache"):
        st.caption(":material/bolt: Respuesta guardada: alguien ya preguntó esto sobre esta misma versión del "
                   "documento. Si la ley cambia, se vuelve a consultar.")
    with st.container(key=f"fc-voto-{rid}"):
        if estado is None:
            st.caption("¿Te sirvió esta respuesta?")
            st.feedback("thumbs", key=f"fc-pulgar-{rid}", on_change=_al_votar, args=(r, pestana))
        elif estado == "malo":
            with st.form(f"fc-detalle-{rid}", border=False):
                st.pills("¿Qué falló?", votos.MOTIVOS, key=f"fc-motivo-{rid}")
                st.checkbox("Guardar mi pregunta y esta respuesta para mejorar el servicio. Solo las lee el equipo.",
                            key=f"fc-autoriza-{rid}")
                st.caption("Si escribiste datos personales, no lo marques. Igual ocultamos RUT, correos y teléfonos.")
                st.form_submit_button("Enviar", on_click=_al_detallar, args=(r,))
        else:
            st.caption("Gracias por tu voto.")
        st.caption(f"Generada con {r['traza']['modelo']} · instrucciones {r['traza']['version']}")


def aviso_otro_tema(doc):
    """El documento no trata el asunto preguntado: dice qué documento se lee, de qué trata y da un ejemplo."""
    trata = doc.get("trata_de")
    titulo = doc["titulo"].split("·")[0].strip()
    ejemplo = (doc.get("ejemplos") or {}).get("pregunta")
    texto = f"Estás leyendo {titulo}" + (f", que trata de {trata}." if trata else ".") + " No habla de este tema."
    if ejemplo:
        texto += f"\n\nPrueba con: «{ejemplo}»"
    st.info(texto, title="El documento no responde esta pregunta", icon=":material/search_off:")


def enlace_fuente(doc):
    if doc.get("fuente_url"):
        return (f'Fuente oficial: <a href="{escape(doc["fuente_url"])}" target="_blank" rel="noopener">'
                f'{escape(doc["fuente_nombre"])}</a>')
    return f"Fuente: {escape(doc['fuente_nombre'])}"


def mostrar_citas(citas, doc):
    """Cada cita en un expander. El texto literal va en serif y resaltado: es la voz del documento."""
    abrir = True  # se abre solo la primera cita verificada
    for c in citas:
        ok = c["verificada"]
        estado = "Cita verificada" if ok else "Cita no encontrada en el documento"
        with st.expander(f"{donde(c)} · {estado}", expanded=ok and abrir,
                         icon=":material/verified:" if ok else ":material/report:"):
            texto = f"<mark>{escape(c['texto_literal'])}</mark>" if ok else escape(c["texto_literal"])
            nota = enlace_fuente(doc) if ok else "Este texto no aparece en el documento. No lo tomes como cita."
            st.html(f'<blockquote class="fc-cita{"" if ok else " fc-cita--no"}">«{texto}»</blockquote>'
                    f'<p class="fc-cita-meta">{nota}</p>')
        abrir = abrir and not ok
