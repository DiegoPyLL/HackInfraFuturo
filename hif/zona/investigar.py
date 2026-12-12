"""El agente investigador de zonas, en cuatro etapas que se emiten como eventos (para mostrarlas en vivo):

1. Identificar el tipo de consulta, el perfil y la lente (ciudad, industria, mar). Si falta el lugar, se pregunta;
   si falta el perfil, se ofrece elegirlo sin detener la búsqueda.
2. Investigar: servicios públicos en paralelo (GeoIDE, INE, Sernageomin), los datos precargados de la lente (SEIA,
   SMA, SUBPESCA, MMA) y búsqueda web con Mistral (radar de problemas recientes y una búsqueda según el tipo).
3. Mostrar la ficha (cada dato con fuente, fecha, responsable y certeza; sin fuente no entra), los proyectos en el
   mapa por estado, el tablero de calidad de vida con escenarios, la promesa frente al historial y a quién preguntar.
4. Explicar en simple (Mistral), con citas verificadas por código contra la ficha (`hif.verify`).

    from hif.zona import investigar
    for evento in investigar.investigar("¿Qué van a construir cerca de mi casa?", "Buin"):
        print(evento["evento"])
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

from hif import calle, consultas
from hif.fuentes import Registro
from hif.http import ServiceError
from hif.verify import verificar
from hif.zona import clasificar as clasificador
from hif.zona import afectacion, herramientas, lentes, llm, noticias, paginas, plan, publico, radar, recolectar
from hif.zona.tipos import Clasificacion, Dato, Ficha, Hecho, Lugar

log = logging.getLogger(__name__)

PROMPTS = Path(__file__).resolve().parents[2] / "prompts" / "zona"
PROMPT_EXPLICAR = PROMPTS / "explicar.md"
# Radio mínimo de proyectos por lente: una planta o un centro de cultivo afecta más allá de la cuadra.
RADIO_MIN = {"ciudad": 0, "industria": 5000, "mar": 10000}
CIELO_RADIO_MIN = 2000  # la imagen satelital del sitio de la lente se muestra si queda a menos de esto (o del radio)
# Lo que se respira viene de más lejos que los proyectos «cerca»: la pluma toma las chimeneas a 15 km.
RADIO_AIRE = 15000
MAX_REPORTES = 20  # reportes de vecinos que viajan con la respuesta; el resumen cuenta todos
MAX_REPORTES_MAPA = 300  # puntos de la capa «Reportes de vecinos» del mapa
FUERA_DE_ALCANCE = ("Eso no lo podemos responder: no damos precios ni plusvalía, no damos veredictos legales sobre "
                    "casos personales y no opinamos de política. Sí podemos decirte qué permite la norma en un lugar, "
                    "qué se está construyendo cerca, qué riesgos hay y a quién preguntar.")


def _evento(evento: str, **datos: Any) -> dict[str, Any]:
    return {"evento": evento, **datos}


def _limpiar(texto: str) -> str:
    """Un dato o una noticia no puede cerrar su etiqueta y hacerse pasar por instrucciones."""
    return re.sub(r"<\s*/?\s*(documento|consulta|sin_datos)", lambda m: m.group(0).replace("<", "‹"), str(texto or ""),
                  flags=re.I)


# ---------- etapa 2: tareas en paralelo ----------

def _web(nombre: str, consulta: str, uso: llm.Uso) -> list[Hecho]:
    """La búsqueda web no es determinista: si vuelve sin hechos con enlace, se repite una vez."""
    hechos: list[Hecho] = []
    for intento in (1, 2):
        hechos = radar.hechos(llm.buscar_web(radar.INSTRUCCIONES, consulta, uso=uso, nombre=f"web:{nombre}:{intento}"),
                              nombre)
        if hechos:
            break
    return hechos


def _tareas(c: Clasificacion, lugar: Lugar, hoy: date, uso: llm.Uso) -> list[tuple[str, str, Any]]:
    tareas: list[tuple[str, str, Any]] = [(r.id, r.nombre, (r.funcion, lugar)) for r in recolectar.RECOLECTORES]
    if paginas.disponible():  # Firecrawl: las páginas sin API (web municipal y fichas del SEIA)
        tareas.append(("plan_web", "Plan regulador en la web municipal (Firecrawl)", (paginas.plan_web, lugar)))
        if not lentes.precarga_para(lugar.comuna, lugar.lat, lugar.lon):
            tareas.append(("seia_web", "Fichas del SEIA de la comuna (Firecrawl)", (paginas.seia_web, lugar)))
    if p := lentes.precarga_para(lugar.comuna, lugar.lat, lugar.lon):
        organismos = "SEIA, SMA, SUBPESCA y MMA" if (lentes.DATOS / p["slug"] / "concesiones_acuicultura.geojson").is_file() \
            else "SEIA y SMA"
        tareas.append(("precarga", f"{organismos} · datos precargados de {p['comuna']} ({p['generado']})",
                       (herramientas.datos_precarga, lugar)))
    if noticias.disponible():  # Firecrawl: los titulares de los diarios, literales (hif/zona/noticias.py)
        tareas.append(("noticias", "Noticias sobre tu pregunta (diarios, con Firecrawl)",
                       (noticias.pista, c.pregunta, lugar.comuna, hoy)))
        tareas.append(("radar", "Noticias recientes de la comuna (diarios, con Firecrawl)",
                       (noticias.del_radar, lugar.comuna, hoy)))
    if not llm.busqueda_web_disponible():
        return tareas
    lugar_txt = lugar.nombre if lugar.alcance != "comuna" else f"la comuna de {lugar.comuna}"
    if not noticias.disponible():  # sin Firecrawl, el radar lo hace la búsqueda web de Mistral
        tareas.append(("radar", "Radar de problemas recientes (búsqueda web)",
                       (_web, "radar", radar.consulta(lugar_txt, lugar.comuna, lugar.region_nombre, hoy), uso)))
    if pista := plan.pista(c.tipo, lugar=lugar_txt, comuna=lugar.comuna, region=lugar.region_nombre,
                           ano=str(hoy.year), ano_anterior=str(hoy.year - 1)):
        tareas.append(("pista", f"{plan.NOMBRES.get(c.tipo, 'Búsqueda')} (búsqueda web)", (_web, "pista", pista, uso)))
    return tareas


def _resumen_fuente(resultado: list) -> tuple[str, str]:
    if not resultado:
        return "sin_dato", "sin resultados"
    if isinstance(resultado[0], Hecho):
        return "ok", f"{len(resultado)} hecho{'s' if len(resultado) != 1 else ''} con enlace"
    if recolectar.sin_fuente(resultado):
        return "sin_dato", resultado[0].valor
    return "ok", f"{len(resultado)} dato{'s' if len(resultado) != 1 else ''}"


def _agrupar(hechos: list[Hecho], max_refs: int = 4) -> list[Hecho]:
    """Varios medios cuentan lo mismo el mismo día: una noticia del mismo tema y fecha, con todas sus fuentes."""
    salida: list[Hecho] = []
    por_clave: dict[tuple[str, str], Hecho] = {}
    # lo más nuevo primero y, en un mismo día, primero la noticia que responde la pregunta (`pista`): es su titular
    # el que queda, con los enlaces de las demás
    for h in sorted(hechos, key=lambda h: (h.fecha or "", h.busqueda == "pista"), reverse=True):
        h.texto = h.texto[:1].upper() + h.texto[1:]
        clave = (h.fecha, h.tema)
        previo = por_clave.get(clave) if h.fecha and h.tema else None
        if previo is None:
            por_clave[clave] = h
            salida.append(h)
            continue
        urls = {r.url for r in previo.referencias}
        previo.referencias += [r for r in h.referencias if r.url not in urls][:max(0, max_refs - len(previo.referencias))]
    return salida


def verificar_datos(datos: list[Dato], hoy: date) -> tuple[list[Dato], list[dict[str, str]]]:
    """Verificador de la ficha: un dato sin fuente no entra. Si es de un servicio en vivo y no trae fecha, lleva la
    fecha de la consulta (y se dice). «Sin dato» no es una afirmación: entra siempre, para decir qué falta."""
    buenos, descartados = [], []
    for d in datos:
        if d.certeza != "sin_dato" and not d.fuente.strip():
            descartados.append({"clave": d.clave, "etiqueta": d.etiqueta, "motivo": "sin fuente"})
            continue
        if not d.fecha:
            d.fecha = hoy.isoformat()
            d.extra.setdefault("fecha_es_consulta", True)
        buenos.append(d)
    return buenos, descartados


def herramientas_lente(c: Clasificacion, lugar: Lugar, datos: list[Dato]) -> dict[str, Any]:
    """Las herramientas del #33 sobre el lugar ya ubicado: proyectos, tablero, promesa vs. historial, reportes de
    vecinos (capa Calle, #38: anonimizados y no verificados; no se le pasan al modelo) y, si la lente tiene sitio
    satelital, la capa Cielo (#39). Cielo lee solo la caché: no suma una consulta en vivo a la respuesta."""
    radio = 0 if lugar.alcance == "comuna" else max(lugar.radio_m, RADIO_MIN.get(c.lente, 0))
    permisos = [p for d in datos if d.grupo == "permisos_radio" for p in d.puntos]
    proyectos = herramientas.buscar_proyectos(c.lente, lugar.lat, lugar.lon, radio, comuna=lugar.comuna,
                                              permisos=permisos)
    tablero = herramientas.indicadores(c.lente, lugar.comuna, lat=lugar.lat, lon=lugar.lon, datos=datos,
                                       proyectos=proyectos)
    promesa = herramientas.promesa_vs_historial(proyectos["precarga"], lugar.lat, lugar.lon, radio)
    aire = afectacion.afectacion(c.lente, lugar.lat, lugar.lon, max(radio, RADIO_AIRE) if radio else 0,
                                 comuna=lugar.comuna)
    radio_reportes = radio or max(lugar.radio_m, calle.RADIO_M)
    todos = calle.reportes_vecinos(lugar.lat, lugar.lon, radio_reportes, c.lente)
    if todos["total"]:  # la capa se suma a las del motor: el mapa común la dibuja como cualquier otra
        proyectos["capas"].append(calle.capa_reportes({**todos, "reportes": todos["reportes"][:MAX_REPORTES_MAPA]}))
    reportes = {**todos, "radio_m": radio_reportes, "reportes": todos["reportes"][:MAX_REPORTES]}
    return {"proyectos": proyectos, "tablero": tablero, "promesa": promesa, "afectacion": aire,
            "acciones": lentes.acciones(c.lente, lugar.comuna, proyectos["proyectos"], perfil=c.perfil, datos=datos),
            "reportes_vecinos": reportes,
            "cielo": _cielo(proyectos["precarga"], lugar, radio)}


def _cielo(slug: str, lugar: Lugar, radio: int) -> dict[str, Any] | None:
    """El sitio satelital de la lente, si tiene caché y queda cerca de lo que se preguntó (una comuna entera, o dentro
    del radio). Un error aquí no bota las otras herramientas de la lente."""
    if not slug:
        return None
    try:
        r = herramientas.imagen_satelital(zona=slug, en_vivo=False)
    except Exception as exc:  # noqa: BLE001
        log.warning("Cielo: %s", exc)
        return None
    if r.get("estado") != "listo":
        return None
    c = r.get("centro")
    if radio and c and lugar.lat is not None:
        if recolectar.distancia_m(lugar.lat, lugar.lon, c["lat"], c["lon"]) > max(radio, CIELO_RADIO_MIN):
            return None
    return r


def _perfil_prompt(perfil: str) -> str:
    ruta = PROMPTS / "perfiles" / f"{perfil}.md"
    return "\n\n" + ruta.read_text(encoding="utf-8") if ruta.is_file() else ""


# ---------- etapa 4: explicar con citas verificadas ----------

def _documentos(ficha: Ficha) -> str:
    bloques = []
    for f in ficha.fuentes():
        tipo = "prensa" if f.fuente_id.startswith("web:") else "dato oficial" if f.oficial else "dato aproximado"
        cuerpo = "\n".join(f"[{p.articulo}]\n{_limpiar(p.texto)}" for p in f.partes)
        bloques.append(f'<documento fuente_id="{f.fuente_id}" titulo="{_limpiar(f.titulo)}" tipo="{tipo}" '
                       f'oficial="{"si" if f.oficial else "no"}" fecha="{f.vigencia}">\n{cuerpo}\n</documento>')
    faltan = [d.valor for d in ficha.datos if d.certeza == "sin_dato"]
    faltan += [f"No respondió: {e['nombre']}." for e in ficha.errores]
    if faltan:
        bloques.append("<sin_datos>\n" + "\n".join(f"- {_limpiar(x)}" for x in faltan) + "\n</sin_datos>")
    activos = [f"{t.nombre} ({t.nota})" for t in ficha.radar if t.activo]
    bloques.append("Radar, temas activos: " + ("; ".join(activos) if activos else "ninguno"))
    return "\n\n".join(bloques)


def _verificar_puntos(puntos: Any, registro: Registro) -> tuple[list[dict], list[str]]:
    buenos, fallas = [], []
    for p in puntos if isinstance(puntos, list) else []:
        if not isinstance(p, dict) or not str(p.get("texto") or "").strip():
            continue
        citas = [{**c, "articulo": ""} for c in p.get("citas") or [] if isinstance(c, dict)]  # la etiqueta la pone el código
        revisadas = verificar(citas, registro)
        ok = []
        for v in revisadas:
            if v.ok:
                fuente = registro.get(v.cita["fuente_id"])
                ok.append({"fuente_id": fuente.fuente_id, "articulo": v.articulo_real, "titulo": fuente.titulo,
                           "texto_citado": v.cita.get("texto_citado"), "url": fuente.url, "oficial": fuente.oficial,
                           "fecha": fuente.vigencia, "advertencias": v.advertencias})
            else:
                fallas.append(f"«{v.cita.get('texto_citado')}» ({v.cita.get('fuente_id')}): {v.motivo}")
        if ok:
            buenos.append({"texto": str(p["texto"]).strip(), "citas": ok})
    return buenos, fallas


# Lo que ve la persona cuando no hay explicación. El motivo técnico va solo al log: es para el equipo.
SIN_EXPLICACION = ("La explicación en lenguaje simple no está disponible ahora. "
                   "La ficha de abajo trae los datos, cada uno con su fuente.")


def explicar(c: Clasificacion, ficha: Ficha, uso: llm.Uso | None = None) -> dict[str, Any]:
    if not llm.disponible():
        log.warning("Falta MISTRAL_API_KEY en .env: la ficha sale igual, sin la explicación.")
        return {"disponible": False, "motivo": SIN_EXPLICACION}
    registro = Registro()
    for f in ficha.fuentes():
        registro.agregar(f)
    # «Quilicura cerca del aeropuerto»: el modelo debe saber que el punto se infirió y cómo.
    ubicacion = f"Cómo ubicamos el lugar: {_limpiar(ficha.lugar.nota)}\n" if ficha.lugar.nota else ""
    entrada = (f"<consulta>\n{_limpiar(c.pregunta)}\n</consulta>\n"
               f"Tipo: {c.tipo} · Perfil: {c.perfil} · Lente: {lentes.LENTES.get(c.lente, {}).get('nombre', c.lente)}"
               f" · Lugar: {ficha.lugar.nombre} ({ficha.lugar.alcance}), comuna de "
               f"{ficha.lugar.comuna}, {ficha.lugar.region_nombre} · Hoy: {date.today().isoformat()}\n"
               f"{ubicacion}\n{_documentos(ficha)}")
    sistema = PROMPT_EXPLICAR.read_text(encoding="utf-8") + _perfil_prompt(c.perfil)
    datos = llm.json_chat(sistema, entrada, uso=uso, nombre="explicar")
    puntos, fallas = _verificar_puntos(datos.get("puntos"), registro)
    reintento = False
    if fallas and len(puntos) < 2:
        reintento = True
        datos = llm.json_chat(sistema, entrada + "\n\nTu respuesta anterior tenía citas que no calzan con los "
                              "documentos:\n" + "\n".join(f"- {f}" for f in fallas[:8]) +
                              "\nVuelve a responder copiando el texto literal (o elimina esos puntos).",
                              uso=uso, nombre="explicar:reintento")
        puntos, fallas = _verificar_puntos(datos.get("puntos"), registro)
    paso = datos.get("siguiente_paso") if isinstance(datos.get("siguiente_paso"), dict) else {}
    titular = str(datos.get("respuesta") or "").strip()
    if puntos and re.search(r"\d", titular):  # la frase principal no tiene cita: si trae cifras, se reemplaza
        titular = puntos[0]["texto"]
    return {"disponible": True,
            "respuesta": titular if puntos else
            "No pudimos comprobar una explicación con las fuentes. Revisa la ficha: cada dato trae su fuente.",
            "puntos": puntos,
            "no_sabemos": [str(x) for x in datos.get("no_sabemos") or [] if str(x).strip()][:5],
            "siguiente_paso": {k: str(paso.get(k) or "") for k in ("accion", "destinatario", "borrador")},
            "advertencias": [str(x) for x in datos.get("advertencias") or [] if str(x).strip()][:4],
            "citas_descartadas": len(fallas), "reintento": reintento,
            "modelo": llm.MODELO if llm.con_mistral() else llm.MODELO_RESPALDO}


# ---------- orquestador ----------

def _opciones_lugar() -> list[dict[str, str]]:
    """Los botones para elegir lugar: las comunas de la demo (las otras 48 precargadas se escriben)."""
    return [{"valor": p["comuna"], "etiqueta": f"{lentes.LENTES[p['lente']]['icono']} {p['comuna']}"}
            for s, p in lentes.precargas().items() if s in lentes.LENTE_DE_PRECARGA]


# cada consulta queda en la bitácora (hif/consultas.py), venga de la web, AnIA, /v1, el MCP o un script
@consultas.registrada
def investigar(pregunta: str, lugar: str = "", perfil: str = "", *, lente: str = "",
               hoy: date | None = None) -> Iterator[dict[str, Any]]:
    t0, uso, hoy = time.monotonic(), llm.Uso(), hoy or date.today()

    yield _evento("etapa", etapa=1, titulo="Identificar la consulta")
    c = clasificador.clasificar(pregunta, lugar, perfil, uso, lente=lente)
    # «¿Cuál es la comuna más segura de la quinta región?»: se responde con el ranking del CEAD (sin IA). Si la
    # pregunta nombra una región y no un lugar, el globo va a su capital.
    from hif.zona import ranking_seguridad
    pedido_ranking = ranking_seguridad.detectar(c.pregunta)
    if pedido_ranking and c.tipo == "fuera_de_alcance":  # la IA la descartaba: «comparar comunas» no es plusvalía
        c.tipo, c.motivo = "riesgos_y_alertas", "Quiere comparar las comunas de una región por casos policiales."
    # «¿Va a haber sol mañana a las 17:00?»: la IA la descartaba como «pronóstico del tiempo» y la tarjeta de la
    # portada (Plaza Ñuñoa) respondía que no. Se responde con el pronóstico por hora y la sombra (hif/zona/asoleo.py).
    from hif.zona import asoleo
    if c.tipo == "fuera_de_alcance" and asoleo.detectar(c.pregunta):
        c.tipo, c.motivo = "general", "Quiere saber si va a haber sol en un punto a una hora."
    if pedido_ranking and pedido_ranking.cut_reg and (not c.lugar or "region" in ranking_seguridad._sin_tildes(c.lugar)):
        c.lugar = ranking_seguridad.CAPITALES[pedido_ranking.cut_reg]
    yield _evento("clasificacion", **asdict(c), tipo_nombre=plan.NOMBRES.get(c.tipo, c.tipo),
                  perfil_nombre=plan.PERFILES.get(c.perfil, c.perfil), con_ia=bool(uso.llamadas))
    if c.tipo == "fuera_de_alcance":
        yield _evento("fuera_de_alcance", mensaje=FUERA_DE_ALCANCE)
        yield _evento("fin", segundos=round(time.monotonic() - t0, 1), uso=asdict(uso))
        return
    if not c.lugar:
        yield _evento("aclaracion", campo="lugar", bloquea=True,
                      pregunta="¿Dónde? Escribe una dirección, un sector o una comuna.",
                      opciones=_opciones_lugar())
        yield _evento("fin", segundos=round(time.monotonic() - t0, 1), uso=asdict(uso))
        return
    if c.perfil == "no_dice":
        yield _evento("aclaracion", campo="perfil", bloquea=False,
                      pregunta="¿Desde dónde preguntas? Con eso ordenamos la respuesta y el siguiente paso.",
                      opciones=[{"valor": k, "etiqueta": v} for k, v in plan.PERFILES.items() if k != "no_dice"])

    yield _evento("etapa", etapa=2, titulo="Investigar")
    try:
        ubicado = recolectar.geocodificar(c.lugar)
    except recolectar.SinLugar as exc:
        yield _evento("error", mensaje=str(exc))
        return
    except ServiceError as exc:
        yield _evento("error", mensaje=f"No pudimos ubicar el lugar (OpenStreetMap no respondió: {exc}).")
        return
    if publico.activo() and not lentes.precarga_para(ubicado.comuna, ubicado.lat, ubicado.lon):
        yield _evento("aclaracion", campo="lugar", bloquea=True, pregunta=publico.FUERA_DE_PRECARGAS,
                      opciones=_opciones_lugar())
        yield _evento("fin", segundos=round(time.monotonic() - t0, 1), uso=asdict(uso))
        return
    yield _evento("lugar", **asdict(ubicado), radio_m=ubicado.radio_m)
    c.lente, motivo_lente = lentes.elegir(c.lente, ubicado.comuna, ubicado.lat, ubicado.lon)
    precarga = lentes.precarga_para(ubicado.comuna, ubicado.lat, ubicado.lon)
    yield _evento("lente", lente=c.lente, motivo=motivo_lente, **lentes.LENTES[c.lente],
                  precarga=precarga["slug"] if precarga else "", precarga_comuna=precarga["comuna"] if precarga else "")

    tareas = _tareas(c, ubicado, hoy, uso)
    # «¿Va a haber sol en mi casa a las 12?»: el cielo y el sol de esa hora (hif/zona/asoleo.py), sin IA
    pedido_sol = asoleo.detectar(c.pregunta)
    if pedido_sol:
        tareas.append(("sol", asoleo.NOMBRE, (asoleo.datos, ubicado, pedido_sol)))
    for id_, nombre, _ in tareas:
        yield _evento("fuente", id=id_, nombre=nombre, estado="en_curso")
    datos: list[Dato] = []
    hechos: list[Hecho] = []
    errores: list[dict[str, str]] = []
    with ThreadPoolExecutor(max_workers=len(tareas)) as pool:
        inicio = time.monotonic()
        futuros = {pool.submit(t[2][0], *t[2][1:]): t for t in tareas}
        for futuro in as_completed(futuros):
            id_, nombre, _ = futuros[futuro]
            ms = int((time.monotonic() - inicio) * 1000)
            try:
                resultado = futuro.result()
            except Exception as exc:  # noqa: BLE001  (una fuente caída no bota la investigación)
                errores.append({"id": id_, "nombre": nombre, "detalle": str(exc)[:200]})
                yield _evento("fuente", id=id_, nombre=nombre, estado="error", ms=ms, detalle=str(exc)[:200])
                continue
            estado, detalle = _resumen_fuente(resultado)
            (hechos if resultado and isinstance(resultado[0], Hecho) else datos).extend(resultado)
            yield _evento("fuente", id=id_, nombre=nombre, estado=estado, ms=ms, detalle=detalle)
    vistos: set[str] = set()
    hechos = [h for h in hechos if not (h.referencias and (h.referencias[0].url in vistos or vistos.add(h.referencias[0].url)))]
    hechos = _agrupar(hechos)

    datos, descartados = verificar_datos(datos, hoy)
    ficha = Ficha(ubicado, datos, hechos, radar.evaluar(datos, hechos, hoy), errores)
    yield _evento("etapa", etapa=3, titulo="La ficha")
    yield _evento("ficha", **ficha.a_dict(), foco=list(plan.foco(c.tipo, c.perfil)), descartados=descartados)
    try:
        extra = herramientas_lente(c, ubicado, datos)
    except Exception as exc:  # noqa: BLE001  (las herramientas de la lente no botan la ficha)
        extra = {}
        yield _evento("fuente", id="lente", nombre="Herramientas de la lente", estado="error", ms=0, detalle=str(exc)[:200])
    if extra:
        yield _evento("proyectos", **extra["proyectos"])
        yield _evento("afectacion", **extra["afectacion"])
        yield _evento("tablero", **extra["tablero"])
        yield _evento("promesa", lente=c.lente, items=extra["promesa"])
        yield _evento("acciones", lente=c.lente, items=extra["acciones"])
        yield _evento("reportes_vecinos", **extra["reportes_vecinos"])
        if extra.get("cielo"):
            yield _evento("cielo", **extra["cielo"])

    yield _evento("etapa", etapa=4, titulo="En simple")
    try:
        # la pregunta por el sol se responde con el pronóstico y el cálculo, no con el modelo
        respuesta = ((asoleo.respuesta(ficha.datos, pedido_sol) if pedido_sol else None)
                     or (ranking_seguridad.respuesta(pedido_ranking, ubicado) if pedido_ranking else None)
                     or explicar(c, ficha, uso))
    except (ServiceError, ValueError, KeyError) as exc:
        log.warning("La explicación no se pudo generar (%s). La ficha sigue válida.", exc)
        respuesta = {"disponible": False, "motivo": SIN_EXPLICACION}
    if not respuesta.get("disponible") and not pedido_sol:
        # Sin respuesta escrita: la frase de una noticia que responde la pregunta, copiada tal cual y comprobada
        # (hif/zona/noticias.py · desde_la_prensa). Es prensa, no dato oficial.
        try:
            if prensa := noticias.desde_la_prensa(c.pregunta, [h for h in hechos if h.busqueda == "pista"],
                                                  ubicado.comuna):
                respuesta = {**respuesta, "prensa": prensa}
        except Exception as exc:  # noqa: BLE001  (leer la prensa nunca bota la respuesta)
            log.warning("No se pudo leer la prensa para responder (%s).", exc)
    yield _evento("respuesta", **respuesta)
    yield _evento("fin", segundos=round(time.monotonic() - t0, 1), uso=asdict(uso))


def investigar_todo(pregunta: str, lugar: str = "", perfil: str = "", *, lente: str = "") -> dict[str, Any]:
    """Lo mismo, sin eventos: un diccionario con la última versión de cada cosa (scripts, MCP, tests)."""
    salida: dict[str, Any] = {"fuentes": {}}
    for e in investigar(pregunta, lugar, perfil, lente=lente):
        if e["evento"] == "fuente":
            salida["fuentes"][e["id"]] = e
        elif e["evento"] != "etapa":
            salida[e["evento"]] = e
    return salida
