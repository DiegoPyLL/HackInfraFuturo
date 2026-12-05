"""«Investiga tu caso» (#9): el flujo de agentes con secretario de voz, sobre la plantilla (hif/flujo).

1. Cuadro de búsqueda: la persona cuenta su situación, escribiendo o dictando (voz del navegador o ElevenLabs Scribe).
2. Agente de contexto: si falta información, pregunta (máximo 3 por ronda y 2 rondas; se puede saltar).
3. Agente investigador: busca y lee por MCP (Firecrawl y Croma) y archiva solo citas literales verificadas.
4. Entrega: respuesta a la duda, fuentes utilizadas y seguimiento (próximos pasos, preguntas abiertas, seguir).
El secretario cuenta cada paso en voz alta (ElevenLabs por MCP o la voz del navegador) y también en texto.

La investigación corre en un hilo aparte y la pantalla solo lee sus eventos, así que una recarga no la corta.
Privacidad: lo que escribe la persona vive en st.session_state. A la bóveda (data/boveda, fuera del repo) va el caso
ya reformulado, sin RUT, correos ni teléfonos, y se puede borrar desde aquí.
"""
import base64
import queue
import sys
import textwrap
import threading
import time
import uuid
from html import escape

import streamlit as st

from core import guardrail, servicios
from modulos import comun, cuenta, voz
from modulos.comun import STATIC, encabezado

ESTADO, TRABAJO = "inv", "inv_trabajo"
LARGO = 1500
JS = STATIC / "secretario.js"
EJEMPLOS = {
    "Despido con licencia": "Me despidieron mientras estaba con licencia médica. ¿Pueden hacer eso y qué puedo hacer?",
    "Garantía de arriendo": "Terminé mi contrato de arriendo y el dueño no me quiere devolver la garantía. "
                            "¿Qué dice la ley y dónde reclamo?",
    "Celular en el colegio": "En el colegio de mi hija le quitaron el celular por una semana. ¿Pueden hacerlo?",
}
MODOS_VOZ = {"natural": "Voz natural (ElevenLabs)", "navegador": "Voz del navegador", "sin": "Solo texto"}
NOMBRES = {"contexto": "Contexto", "investigador": "Investigador", "revisor": "Revisor", "entrega": "Entrega",
           "flujo": "Flujo"}


# ---------- dependencias (las pruebas las reemplazan) ----------

def crear_flujo(escuchas):
    from hif.flujo import Flujo
    return Flujo(servicios=servicios.mcp, escuchas=escuchas)


def crear_secretario(flujo, al_narrar, voz_natural):
    from hif.flujo import Secretario
    return Secretario(cliente=flujo.cliente, servicios=servicios.mcp, al_narrar=al_narrar, voz=voz_natural)


def boveda():
    from hif.boveda import Boveda
    return Boveda()


def disponible():
    return servicios.disponible("firecrawl") or servicios.disponible("croma")


# ---------- estado ----------

def _nuevo():
    return {"fase": "relato", "relato": "", "respuestas": [], "aclaracion": None, "resultado": None,
            "dichas": [], "bitacora": [], "error": "", "aviso": "", "ultima_voz": None}


def _estado():
    return st.session_state.setdefault(ESTADO, _nuevo())


def _reiniciar():
    st.session_state[ESTADO] = _nuevo()
    st.session_state.pop("inv_relato", None)


def _usar_ejemplo():
    elegido = st.session_state.get("inv_ejemplo")
    if elegido:
        st.session_state["inv_relato"] = EJEMPLOS[elegido]


# ---------- vista ----------

def _avisar(texto):
    st.info(texto, title="La Ley Clara no sigue esa instrucción", icon=":material/balance:")


def render():
    encabezado("Nuevo · Investigar", "Investiga tu caso",
               "Cuéntanos qué te pasa. Un equipo de agentes busca en fuentes oficiales y te responde con las citas "
               "a la vista.")
    st.html(f'<div class="fc-instalador" hidden></div><script>{voz.incrustar_js(JS.read_text(encoding="utf-8"))}'
            '</script>', unsafe_allow_javascript=True)
    e = _estado()
    if st.session_state.get(TRABAJO):
        _en_vivo(st.session_state[TRABAJO], e)
        return
    if e["error"]:
        st.error(e["error"], title="No pudimos terminar", icon=":material/cloud_off:")
    if e["aviso"]:
        st.info(e["aviso"], icon=":material/info:")
    if e["fase"] == "preguntas":
        _preguntas(e)
    elif e["fase"] == "resultado" and e["resultado"]:
        _resultado(e)
    else:
        _cuadro(e)


def _cuadro(e):
    if not disponible():
        st.info("Para investigar hacen falta las llaves de Firecrawl o de Croma (python scripts/set_keys.py en la raíz).",
                icon=":material/key_off:")
    voz.dictar_natural("inv_relato", "Tu situación", LARGO)
    st.pills("Ejemplos", list(EJEMPLOS), key="inv_ejemplo", on_change=_usar_ejemplo)
    modos = [m for m in MODOS_VOZ if m != "natural" or servicios.disponible("elevenlabs")]
    with st.form("form_investigar"):
        relato = st.text_area("Tu situación", key="inv_relato", max_chars=LARGO, height=150,
                              placeholder="Ej: Me despidieron mientras estaba con licencia médica. ¿Pueden hacer eso?")
        voz.boton_dictar("Tu situación")
        st.radio("Voz del secretario", modos, format_func=MODOS_VOZ.get, horizontal=True, key="inv_voz",
                 help="El secretario cuenta en voz alta lo que van haciendo los agentes. Todo queda también en texto.")
        st.caption("No escribas tu nombre, RUT ni datos de contacto: no hacen falta. Si se escapan, los ocultamos "
                   "antes de enviar el texto a la IA.")
        enviar = st.form_submit_button("Investigar", type="primary", icon=":material/travel_explore:", width="stretch",
                                       disabled=not disponible())
    if enviar and relato.strip():
        _empezar(e, relato.strip())


def _empezar(e, relato):
    if guardrail.es_manipulacion(relato):  # capa 1 de La Ley Clara, antes que la caja del flujo
        _avisar("Eso parece un intento de cambiar cómo funcionamos. Cuéntanos tu situación y la investigamos.")
        return
    if not comun.permitir_consulta():
        return
    cuenta.contar_consulta("Investiga tu caso")
    e.update(_nuevo(), relato=relato)

    def trabajo(flujo):
        a = flujo.aclarar(relato)
        return {"aclaracion": a, "resultado": flujo.investigar(a.caso) if a.listo else None}
    _lanzar(trabajo)


def _preguntas(e):
    a = e["aclaracion"]
    with st.container(border=True, key="fc-tarjeta-entendido"):
        st.html('<p class="fc-antetitulo">Lo que entendí</p>')
        st.markdown(a["entendido"])
    with st.form("form_preguntas"):
        st.html('<p class="fc-antetitulo">Para investigar bien, necesito saber</p>')
        claves = []
        for i, p in enumerate(a["preguntas"]):
            clave = f"inv_resp_{a['ronda']}_{i}"
            claves.append((p, clave))
            st.text_area(p["pregunta"], key=clave, max_chars=600, height=68, help=p["por_que"] or None,
                         placeholder=(" · ".join(p["opciones"]) if p["opciones"] else "Tu respuesta"))
            voz.boton_dictar(p["pregunta"])
        c1, c2 = st.columns(2)
        seguir = c1.form_submit_button("Responder y seguir", type="primary", icon=":material/arrow_forward:",
                                       width="stretch")
        saltar = c2.form_submit_button("Investigar con lo que hay", icon=":material/skip_next:", width="stretch")
    st.button("Empezar de nuevo", icon=":material/restart_alt:", on_click=_reiniciar)
    if not (seguir or saltar):
        return
    respuestas = e["respuestas"] + [{"ronda": a["ronda"], "pregunta": p["pregunta"],
                                     "respuesta": (st.session_state.get(clave) or "").strip() or "(prefiere no responder)"}
                                    for p, clave in claves]
    if any(guardrail.es_manipulacion(r["respuesta"]) for r in respuestas):
        _avisar("Una respuesta parece un intento de cambiar cómo funcionamos. Escríbela de otra forma.")
        return
    e.update(respuestas=respuestas, aviso="", error="")
    relato, forzar = e["relato"], bool(saltar)

    def trabajo(flujo):
        nueva = flujo.aclarar(relato, respuestas, forzar=forzar)
        return {"aclaracion": nueva, "resultado": flujo.investigar(nueva.caso) if nueva.listo else None}
    _lanzar(trabajo)


# ---------- la corrida en vivo ----------

def _lanzar(trabajo):
    """Arranca el flujo en un hilo. La pantalla lo sigue en _en_vivo, aunque Streamlit vuelva a dibujar."""
    from hif.flujo import ErrorFlujo
    modo = st.session_state.get("inv_voz") or ("natural" if servicios.disponible("elevenlabs") else "navegador")
    eventos, narraciones, salida = queue.Queue(), queue.Queue(), {}

    def correr():
        secretario = None
        try:
            flujo = crear_flujo([eventos.put])
            if modo != "sin":
                try:
                    secretario = crear_secretario(flujo, narraciones.put, modo == "natural")
                    flujo.escuchas.append(secretario.escuchar)
                except Exception as exc:  # noqa: BLE001  (sin secretario, la investigación sigue en texto)
                    print(f"[La Ley Clara] Secretario no disponible: {exc}", file=sys.stderr)
            salida["valor"] = trabajo(flujo)
        except ErrorFlujo as exc:
            salida["error"] = str(exc)
        except Exception as exc:  # noqa: BLE001
            print(f"[La Ley Clara] Falló la investigación: {exc!r}", file=sys.stderr)
            salida["error"] = "No pudimos terminar la investigación. Intenta de nuevo en un momento."
        finally:
            if secretario:
                secretario.cerrar(espera=30)
            salida["fin"] = True

    threading.Thread(target=correr, name="la-ley-clara-investigar", daemon=True).start()
    st.session_state[TRABAJO] = {"eventos": eventos, "narraciones": narraciones, "salida": salida, "modo": modo,
                                 "vistos": [], "dichas": []}
    st.rerun()


def _linea_html(texto, audio, modo, id_linea):
    fuente = f' data-fc-src="data:audio/mpeg;base64,{base64.b64encode(audio).decode()}"' if audio else ""
    return (f'<div class="fc-secretario-linea" data-fc-id="{id_linea}" data-fc-modo="{modo}"'
            f' data-fc-texto="{escape(texto, quote=True)}"{fuente} hidden></div>')


def _cabecera_secretario(texto):
    return ('<div class="fc-secretario" data-estado="esperando">'
            '<span class="fc-secretario-avatar" aria-hidden="true"></span>'
            '<div class="fc-secretario-cuerpo"><p class="fc-antetitulo">Secretario</p>'
            f'<p class="fc-secretario-texto" role="status" aria-live="polite">{escape(texto)}</p></div>'
            '<button type="button" data-fc-accion="silenciar-secretario" aria-pressed="false">'
            '<span>Silenciar al secretario</span></button></div>')


def _en_vivo(t, e):
    # Mientras corre, Streamlit deja atenuado lo de la pantalla anterior (formularios ya enviados): se oculta.
    st.markdown('<style>[data-testid="stElementContainer"][data-stale="true"] { display: none !important; }</style>',
                unsafe_allow_html=True)
    with st.container(key="fc-tarjeta-secretario"):
        actual = st.empty()
        actual.html(_cabecera_secretario(t["dichas"][-1] if t["dichas"] else "Estoy armando el equipo para tu caso…"))
        audios = st.container()  # se agregan, no se reemplazan: así el navegador alcanza a tomar cada frase
    with st.status("Los agentes están trabajando en tu caso…", expanded=True) as estado:
        for linea in t["vistos"]:  # si la página se volvió a dibujar, la bitácora se repone
            st.markdown(linea)
        while True:
            hubo = False
            while not t["eventos"].empty():
                ev = t["eventos"].get_nowait()
                linea = f"**{NOMBRES.get(ev.agente, ev.agente)}** · {escape(ev.texto)}"
                t["vistos"].append(linea)
                st.markdown(linea)
                hubo = True
            while not t["narraciones"].empty():
                n = t["narraciones"].get_nowait()
                t["dichas"].append(n.texto)
                actual.html(_cabecera_secretario(n.texto))
                id_linea = uuid.uuid4().hex[:12]
                audios.html(_linea_html(n.texto, n.audio, t["modo"], id_linea))
                if n.audio or t["modo"] == "navegador":
                    e["ultima_voz"] = {"texto": n.texto, "id": id_linea, "audio": n.audio}
                hubo = True
            if t["salida"].get("fin") and t["eventos"].empty() and t["narraciones"].empty():
                break
            if not hubo:
                time.sleep(0.15)
        fallo = t["salida"].get("error")
        estado.update(label="No pudimos terminar" if fallo else "Listo", state="error" if fallo else "complete",
                      expanded=bool(fallo))
    time.sleep(0.6)  # deja que el navegador tome la última frase antes de redibujar
    _cerrar_trabajo(t, e)
    st.rerun()


def _cerrar_trabajo(t, e):
    st.session_state.pop(TRABAJO, None)
    e["bitacora"], e["dichas"] = t["vistos"], t["dichas"]
    salida = t["salida"]
    if salida.get("error"):
        e["error"] = salida["error"]
        return
    valor = salida.get("valor") or {}
    if valor.get("resultado") is not None:
        e.update(fase="resultado", resultado=valor["resultado"].a_dict(), error="", aviso="")
        return
    a = valor.get("aclaracion")
    if a is None:
        return
    if a.estado == "faltan_datos":
        e.update(fase="preguntas", aclaracion=a.a_dict())
    else:  # fuera de alcance, manipulación o rechazado por la caja: vuelve al cuadro con el motivo
        e.update(fase="relato", aviso=a.entendido or "No pudimos investigar ese relato.")


# ---------- resultado ----------

def _cita(h):
    origen = "Fuente oficial" if h["oficial"] else "Fuente NO oficial"
    articulo = f' · {escape(h["articulo"])}' if h.get("articulo") else ""
    return (f'<blockquote class="fc-cita">«<mark>{escape(h["texto"])}</mark>»</blockquote>'
            f'<p class="fc-cita-meta">{origen}: <a href="{escape(h["url"], quote=True)}" target="_blank" '
            f'rel="noopener">{escape(h["titulo_fuente"] or h["url"])}</a>{articulo}</p>')


def _con_respaldo(items, por_id):
    for item in items:
        st.markdown(f"- {item['texto']}")
        citas = [por_id[x] for x in item["hallazgos"] if x in por_id]
        with st.expander(f"De dónde sale · {len(citas)} cita{'s' if len(citas) != 1 else ''} verificada"
                         f"{'s' if len(citas) != 1 else ''}", icon=":material/verified:", expanded=False):
            st.html("".join(_cita(h) for h in citas))


def texto_para_escuchar(r):
    partes = [r["respuesta_corta"]] + [p["texto"] for p in r["puntos"]]
    if r["proximos_pasos"]:
        partes.append("Próximos pasos. " + " ".join(p["texto"] for p in r["proximos_pasos"]))
    return " ".join(partes)


def _resultado(e):
    r = e["resultado"]
    por_id = {h["id"]: h for h in r["hallazgos"]}
    if e.get("ultima_voz") and e["ultima_voz"].get("audio"):  # por si el navegador no alcanzó a tomar la última frase
        u = e["ultima_voz"]
        st.html(_linea_html(u["texto"], u["audio"], "natural", u["id"]))
    with st.container(border=True, key="fc-tarjeta-investigacion"):
        st.html('<p class="fc-antetitulo">Respuesta a tu duda</p>')
        voz.boton_escuchar(texto_para_escuchar(r), key="investigar")
        st.html(f'<p class="fc-respuesta-corta">{escape(r["respuesta_corta"])}</p>')
        if r["puntos"]:
            st.html('<p class="fc-antetitulo">Por qué</p>')
            _con_respaldo(r["puntos"], por_id)
        for a in r["advertencias"]:
            st.warning(a, icon=":material/info:")

    st.html('<p class="fc-antetitulo fc-antetitulo--seccion">Fuentes utilizadas</p>')
    if r["fuentes"]:
        filas = "".join(
            f'<li><a href="{escape(f["url"], quote=True)}" target="_blank" rel="noopener">{escape(f["titulo"])}</a>'
            f'<span class="fc-pill{"" if f["oficial"] else " fc-pill--aviso"}">'
            f'{"Oficial" if f["oficial"] else "No oficial"}</span>'
            f'<span class="fc-fuente-meta">{escape(f["dominio"])} · {len(f["hallazgos"])} cita'
            f'{"s" if len(f["hallazgos"]) != 1 else ""}</span></li>' for f in r["fuentes"])
        st.html(f'<ul class="fc-fuentes">{filas}</ul>')
    else:
        st.caption("Ninguna fuente respaldó una respuesta.")

    with st.container(border=True, key="fc-tarjeta-seguimiento"):
        st.html('<p class="fc-antetitulo">Seguimiento de tu caso</p>')
        if r["proximos_pasos"]:
            st.markdown("**Lo que describen las fuentes que puedes hacer**")
            _con_respaldo(r["proximos_pasos"], por_id)
        if r["preguntas_abiertas"]:
            st.markdown("**Lo que quedó sin responder**")
            for p in r["preguntas_abiertas"]:
                st.markdown(f"- {p}")
        with st.form("form_seguir", border=False):
            pregunta = st.text_input("Otra pregunta sobre tu caso", max_chars=300,
                                     placeholder="Ej: ¿Y si tenía contrato a plazo fijo?")
            seguir = st.form_submit_button("Seguir investigando", icon=":material/manage_search:")
        if seguir and pregunta.strip():
            _seguir(e, r["investigacion"], pregunta.strip())

    _mapa(r)
    _acciones(e, r)


def _seguir(e, investigacion, pregunta):
    if guardrail.es_manipulacion(pregunta):
        _avisar("Esa pregunta parece un intento de cambiar cómo funcionamos. Escríbela de otra forma.")
        return
    if not comun.permitir_consulta():
        return
    cuenta.contar_consulta("Investiga tu caso")
    e.update(aviso="", error="")

    def trabajo(flujo):
        return {"resultado": flujo.investigar(investigacion=investigacion, nueva_pregunta=pregunta)}
    _lanzar(trabajo)


def dot(grafo):
    """El grafo de la investigación en DOT: caso, preguntas, hallazgos (menta: texto literal) y fuentes."""
    estilos = {"caso": 'shape=box style="rounded,filled" fillcolor="#1E1B4B" fontcolor="white"',
               "pregunta": 'shape=box style="rounded,filled" fillcolor="#EFEFF6" color="#4338CA"',
               "hallazgo": 'shape=note style=filled fillcolor="#5EEAD4" color="#1E1B4B"',
               "fuente": 'shape=box style="rounded" color="#1E1B4B"',
               "entrega": 'shape=box style="rounded,filled" fillcolor="#312E81" fontcolor="white"'}
    lineas = ['digraph G {', 'rankdir=LR; bgcolor="transparent";',
              'node [fontname="Helvetica" fontsize=11 margin="0.15,0.08"]; edge [color="#565478" arrowsize=.6];']
    for n in grafo["nodos"]:
        etiqueta = "\\n".join(textwrap.wrap(n["titulo"][:90], 26)).replace('"', "'")
        extra = ' style="rounded,dashed"' if n["tipo"] == "fuente" and n.get("oficial") is False else ""
        lineas.append(f'"{n["id"]}" [label="{etiqueta}" {estilos.get(n["tipo"], "")}{extra}];')
    lineas += [f'"{a["de"]}" -> "{a["a"]}";' for a in grafo["aristas"]]
    return "\n".join(lineas + ["}"])


def _mapa(r):
    try:
        grafo = boveda().grafo(r["investigacion"])
    except Exception:  # noqa: BLE001  (si se borró o la bóveda no está, el resultado igual se ve)
        return
    with st.expander("Mapa de la investigación", icon=":material/hub:"):
        st.caption("Cada hallazgo es una cita literal verificada; las flechas van a la pregunta que responde y a su "
                   "fuente. Las fuentes no oficiales tienen borde punteado.")
        st.graphviz_chart(dot(grafo))
        nombres = {n["id"]: f'{n["tipo"]}: {n["titulo"]}' for n in grafo["nodos"]}
        st.html('<ul class="fc-grafo-lista">' + "".join(
            f'<li>{escape(nombres.get(a["de"], a["de"]))} → {escape(nombres.get(a["a"], a["a"]))}</li>'
            for a in grafo["aristas"]) + "</ul>")


def _borrar(investigacion):
    try:
        boveda().borrar_investigacion(investigacion)
    except Exception as exc:  # noqa: BLE001
        print(f"[La Ley Clara] No se pudo borrar la investigación: {exc}", file=sys.stderr)
        st.toast("No pudimos borrar la investigación.", icon=":material/error:")
        return
    _reiniciar()
    st.toast("Borramos tu investigación.", icon=":material/delete:")


def _acciones(e, r):
    c = r.get("cuenta") or {}
    st.caption(f"{c.get('busquedas', 0)} búsquedas · {c.get('lecturas', 0)} lecturas · "
               f"{len(r['hallazgos'])} citas verificadas · {r.get('segundos', 0):.0f} s · "
               f"US${r.get('costo_usd', 0):.3f} · Investigación {r['investigacion']} (bóveda en Markdown, se abre con "
               "Obsidian)")
    c1, c2, c3 = st.columns(3)
    try:
        expediente = boveda().exportar(r["investigacion"])
    except Exception:  # noqa: BLE001
        expediente = ""
    if expediente:
        c1.download_button("Descargar investigación", expediente, file_name=f"{r['investigacion']}.md",
                           mime="text/markdown", icon=":material/download:", width="stretch")
    c2.button("Nueva investigación", icon=":material/add:", on_click=_reiniciar, width="stretch")
    c3.button("Borrar esta investigación", icon=":material/delete:", on_click=_borrar, args=(r["investigacion"],),
              width="stretch", key="inv_borrar")
    if e["dichas"]:
        with st.expander("Lo que dijo el secretario", icon=":material/record_voice_over:"):
            st.markdown("\n".join(f"{i}. {d}" for i, d in enumerate(e["dichas"], 1)))
    if e["bitacora"]:
        with st.expander(f"Bitácora de los agentes ({len(e['bitacora'])} pasos)", icon=":material/list_alt:"):
            for linea in e["bitacora"]:
                st.markdown(linea)
