"""Qué significa lo que encontramos en tu cuadra y qué puedes hacer: de los datos a la denuncia, cuando corresponde.

    interpretar({lat, lon, radio, simulacion?, permiso?})  → {interpretacion, senales, plan}

Tres capas, de la más firme a la más blanda:

1. **Señales** (reglas en código, sin IA). De lo recolectado en «Tu cuadra» (cuadra.py, norma.py, capacidad.py y, si
   la hay, la simulación) salen las cosas que conviene mirar: proyectos en evaluación ambiental donde todavía se puede
   opinar, instalaciones con sanción de la SMA, un edificio que supera la altura que permite el plan, poca plaza por
   persona. Cada señal lleva su cifra, su fuente y su certeza.
2. **Pasos** (reglas en código, sin IA). Cada señal que admite una acción se canaliza al organismo que corresponde,
   con el canal, el plazo y el borrador de «Toma acción» (hif/zona/actuar.py, cuyos canales están verificados). La
   persona revisa el borrador y lo envía ella: aquí nunca se envía nada.
3. **Interpretación** (IA, si está disponible). Mistral explica en simple qué significa y por dónde partir
   (prompts/zona/interpretar_cuadra.md). El código revisa que **cada número** del texto esté en los datos; si no, si la
   IA falla o si no hay llave (sitio público), el texto se arma con una plantilla desde las mismas señales.

Qué no hace: no decide si algo es ilegal. Un edificio que supera la altura de hoy pudo aprobarse con una norma
anterior: por eso el paso es pedir el permiso y revisar, y denunciar solo si no lo tiene o no lo cumple.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from hif import config
from hif.zona import actuar, capacidad, cuadra, llm, norma, publico, simular
from hif.zona.comparar import numeros

log = logging.getLogger("hif.zona.interpretar")

PROMPT = config.ROOT / "prompts" / "zona" / "interpretar_cuadra.md"
ESTANDAR_VERDE_M2 = 10  # m² de área verde pública por habitante (SIEDU, CNDU e INE): el mismo del tablero
MAX_TEXTO = 900
MAX_PASOS = 6
GRAVEDAD = {"alta": 0, "media": 1, "info": 2}
AVISO = ("Las señales salen de reglas escritas en código sobre datos oficiales; la explicación en simple puede "
         "escribirla una IA, y sus cifras se revisan contra esos datos. No reemplaza una asesoría legal.")


class EntradaInvalida(ValueError):
    pass


def normalizar(cuerpo: Any) -> dict[str, Any]:
    if not isinstance(cuerpo, dict):
        raise EntradaInvalida("Se espera un objeto JSON con lat y lon.")
    try:
        lat, lon, radio = cuadra.validar(cuerpo.get("lat"), cuerpo.get("lon"), cuerpo.get("radio"))
    except ValueError as exc:
        raise EntradaInvalida(str(exc)) from None
    sim = cuerpo.get("simulacion")
    entrada_sim = None
    if isinstance(sim, dict):
        try:
            entrada_sim = simular.normalizar({**sim, "lat": lat, "lon": lon, "radio": radio})
        except simular.EntradaInvalida as exc:
            raise EntradaInvalida(str(exc)) from None
    return {"lat": lat, "lon": lon, "radio_m": radio, "simulacion": entrada_sim,
            "permiso": " ".join(str(cuerpo.get("permiso") or "").split())[:200]}


def _senal(clave: str, gravedad: str, titulo: str, texto: str, *, certeza: str = "oficial", fuente: str = "",
           url: str = "") -> dict[str, str]:
    return {"clave": clave, "gravedad": gravedad, "titulo": titulo, "texto": texto, "certeza": certeza,
            "fuente": fuente, "url": url}


def _cita(texto: str, fuente: str, url: str = "", fecha: str = "", verificado: bool = True) -> dict[str, Any]:
    return {"texto": texto, "fuente": fuente, "url": url, "fecha": fecha, "verificado": verificado}


def _n(n: float, uno: str, varios: str) -> str:
    return f"{cuadra._miles(n)} {uno if n == 1 else varios}"


def analizar(e: dict[str, Any]) -> dict[str, Any]:
    """Las señales y los pasos, sin IA. Todo sale de datos con fuente o de lo que la persona escribió (y se dice)."""
    lat, lon, radio = e["lat"], e["lon"], e["radio_m"]
    m, dist = cuadra._miles, cuadra._distancia
    resumen = cuadra.resumen(lat, lon, radio)
    comuna = (resumen.get("comuna") or {}).get("comuna", "")
    lugar = comuna or "[comuna]"
    try:
        regla: dict[str, Any] | None = norma.norma(lat, lon, 0)
    except cuadra.SinServicio:
        regla = None
    sim = simular.simular(e["simulacion"]) if e["simulacion"] else None
    senales: list[dict[str, str]] = []
    pasos: list[dict[str, Any]] = []
    obras = resumen["proyectos"]
    lista = obras["lista"]
    if publico.activo():
        lista = publico.anonimizar(lista)

    # --- proyectos: todavía se puede opinar, o ya fueron sancionados ---
    en_tramite = [p for p in lista if p["estado"] == "en_tramite"]
    sancionados = [p for p in lista if p["estado"] == "sancionado"]
    base_seia = {"fuente": "SEIA y SMA (precarga)", "url": "https://seia.sea.gob.cl/busqueda/buscarProyecto.php"}
    if en_tramite:
        nombres = ", ".join(f"«{p['nombre']}»" for p in en_tramite[:2])
        senales.append(_senal(
            "en_tramite", "alta", "Todavía puedes opinar sobre un proyecto",
            f"A menos de {dist(radio)} hay {_n(len(en_tramite), 'proyecto', 'proyectos')} en evaluación ambiental: {nombres}. "
            "Mientras está en evaluación, la ciudadanía puede presentar observaciones.", **base_seia))
    if sancionados:
        nombres = ", ".join(f"«{p['nombre']}»" for p in sancionados[:2])
        senales.append(_senal(
            "sancionados", "media", "Hay instalaciones con sanción ambiental cerca",
            f"A menos de {dist(radio)} hay {_n(len(sancionados), 'instalación', 'instalaciones')} con un procedimiento "
            f"sancionatorio de la Superintendencia del Medio Ambiente (SMA): {nombres}.", **base_seia))
    pasos += actuar._por_proyectos(
        [{"nombre": p["nombre"], "estado": p["estado"], "tipo": p.get("tipo") or "", "url": p.get("url") or "",
          "titular": p.get("titular") or "", "fuente": p.get("fuente") or "", "fecha": p.get("fecha") or "",
          "multa_uta": float(p.get("multa_uta") or 0), "procedimientos": float(p.get("procedimientos") or 0)}
         for p in lista], comuna)

    # --- la altura que permite el plan ---
    zona = (regla or {}).get("zona") or {}
    tope = zona.get("altura_max_m")
    fila_norma = (regla or {}).get("datos", [{}])[0]
    if regla is None:
        senales.append(_senal("norma", "info", "No pudimos leer el plan regulador",
                              "GeoIDE (MINVU) no respondió ahora: no sabemos qué altura permite el plan en este punto.",
                              certeza="sin_dato", fuente="GeoIDE MINVU"))
    elif tope and sim:
        alto = sim["entrada"]["altura_m"]
        alto_txt, tope_txt = m(alto, 0 if float(alto).is_integer() else 1), m(tope, 0 if float(tope).is_integer() else 1)
        que = f"el edificio del permiso ({e['permiso']})" if e["permiso"] else "el edificio que simulaste"
        if alto > tope:
            senales.append(_senal(
                "altura", "alta" if e["permiso"] else "media", "El edificio supera la altura que permite el plan",
                f"El plan regulador permite hasta {tope_txt} m en la zona {zona.get('codigo')} y {que} mediría {alto_txt} m"
                + (" (altura supuesta: pisos × 2,7 m)" if sim["entrada"]["altura_supuesta"] else "") + ". "
                + ("Eso no lo hace ilegal: el permiso pudo aprobarse con una norma anterior. Conviene pedirlo y revisar."
                   if e["permiso"] else "Es una simulación tuya, no un proyecto real."),
                certeza="aproximado", fuente=fila_norma.get("fuente", ""), url=fila_norma.get("url", "")))
            if e["permiso"]:
                pasos.append(actuar._paso(
                    "altura", tipo="denuncia", titulo="Pedir el permiso de edificación y revisar su altura",
                    canal_id="dom", comuna=comuna, origen="ficha", urgencia="alta",
                    por_que=[_cita(f"El plan regulador de {lugar} fija {tope_txt} m de altura máxima en la zona "
                                   f"{zona.get('codigo')}.", fila_norma.get("fuente", "GeoIDE MINVU"),
                                   fila_norma.get("url", ""), fila_norma.get("fecha", "")),
                             _cita(f"El permiso del INE indica: {e['permiso']}.", "INE · Permisos de edificación 2022–2023")],
                    asunto="Consulta por la altura de un permiso de edificación en [dirección]",
                    borrador=(f"Solicito a la Dirección de Obras Municipales de {lugar} que me informe el número, la fecha, "
                              f"el destino, el número de pisos y la altura aprobada del permiso de edificación del predio "
                              f"ubicado en [dirección]. El plan regulador comunal fija para esa zona "
                              f"({zona.get('codigo')}) una altura máxima de edificación de {tope_txt} m, según publica "
                              f"el MINVU. Si la obra supera esa altura, solicito que se indique la norma con que se "
                              f"aprobó. Si no cuenta con permiso o no lo cumple, solicito que se fiscalice, conforme al "
                              f"artículo 20 de la Ley General de Urbanismo y Construcciones."),
                    nota="Superar la altura de hoy no es una infracción si el permiso se aprobó con una norma anterior."))
        else:
            senales.append(_senal("altura", "info", "El edificio cabe en la altura que permite el plan",
                                  f"El plan permite hasta {tope_txt} m en la zona {zona.get('codigo')} y {que} mediría "
                                  f"{alto_txt} m.", certeza="aproximado", fuente=fila_norma.get("fuente", ""),
                                  url=fila_norma.get("url", "")))
    elif tope:
        tope_txt = m(tope, 0 if float(tope).is_integer() else 1)
        senales.append(_senal("norma", "info", "Altura que permite el plan aquí",
                              f"El plan regulador permite construir hasta {tope_txt} m en esta zona ({zona.get('codigo')}).",
                              fuente=fila_norma.get("fuente", ""), url=fila_norma.get("url", "")))
    elif zona:
        doc = zona.get("documento") or {}
        origen = " ".join(x for x in (doc.get("tipo"), doc.get("numero")) if x) or "su decreto"
        senales.append(_senal(
            "norma", "info", "No se sabe qué altura permite el plan aquí",
            f"Este punto está en la zona {zona.get('codigo')} del plan regulador de {lugar}, pero la altura máxima de "
            "esa zona no está publicada como dato abierto.", certeza="sin_dato", fuente=fila_norma.get("fuente", ""),
            url=fila_norma.get("url", "")))
        pasos.append(actuar._paso(
            "normas", tipo="solicitud", titulo="Pedir la altura y las normas de tu zona", canal_id="transparencia",
            destinatario=f"Municipalidad de {lugar}", comuna=comuna, origen="ficha", urgencia="baja",
            por_que=[_cita(f"El punto está en la zona {zona.get('codigo')} del plan regulador de {lugar} ({origen}).",
                           fila_norma.get("fuente", "GeoIDE MINVU"), fila_norma.get("url", ""))],
            asunto=f"Normas urbanísticas de la zona {zona.get('codigo')} en {lugar}",
            borrador=(f"Solicito, conforme a la Ley 20.285, las normas urbanísticas vigentes de la zona "
                      f"{zona.get('codigo')} del Plan Regulador Comunal de {lugar} ({origen}), aplicables al predio de "
                      f"[dirección]: altura máxima de edificación, coeficiente de constructibilidad, coeficiente de "
                      f"ocupación de suelo y densidad máxima; y copia de la ordenanza local vigente con sus "
                      f"modificaciones."),
            nota="Para un predio propio, lo más rápido es el Certificado de Informaciones Previas, en la Dirección de Obras."))
    else:  # GeoIDE respondió, pero no tiene una zona del plan en este punto
        senales.append(_senal("norma", "info", "No se sabe qué altura permite el plan aquí",
                              fila_norma.get("detalle") or "GeoIDE no tiene una zona del plan regulador en este punto.",
                              certeza="sin_dato", fuente=fila_norma.get("fuente", "GeoIDE MINVU"), url=fila_norma.get("url", "")))

    # --- lo que cambiaría un edificio (simulación) ---
    if sim:
        sombra = sim["sombra"]
        if sombra.get("personas"):
            senales.append(_senal(
                "sombra", "media" if e["permiso"] else "info", "Vecinos con menos sol en invierno",
                f"Simulación: unas {m(sombra['personas'])} personas viven donde la sombra del edificio duraría una hora o "
                "más el 21 de junio. Es la sombra nueva como máximo: no descuenta la de los edificios que ya existen.",
                certeza="aproximado", fuente="Simulación con manzanas del Censo 2024 (INE)"))
            if e["permiso"]:
                pasos.append(actuar._paso(
                    "expediente", tipo="solicitud", titulo="Pedir el expediente del permiso: sombra e impacto vial",
                    canal_id="transparencia", destinatario=f"Dirección de Obras Municipales de {lugar}", comuna=comuna,
                    origen="ficha", urgencia="media",
                    por_que=[_cita(f"El permiso del INE indica: {e['permiso']}.", "INE · Permisos de edificación 2022–2023"),
                             _cita(f"Según nuestra simulación, unas {m(sombra['personas'])} personas tendrían una hora o "
                                   "más de sombra nueva el 21 de junio.", "Simulación (no es un dato del proyecto)",
                                   verificado=False)],
                    asunto="Expediente del permiso de edificación en [dirección]",
                    borrador=(f"Solicito, conforme a la Ley 20.285, copia del expediente del permiso de edificación del "
                              f"proyecto ubicado en [dirección], comuna de {lugar}: el permiso con su número y fecha, los "
                              f"planos de emplazamiento y de elevaciones, el estudio de sombras o de asoleamiento si lo "
                              f"hay, y el informe de mitigación de impacto vial si se exigió.")))
        gente = sim["gente"]
        frases = {f["clave"]: f for f in sim["frases"]}
        if "salud" in frases:
            senales.append(_senal("consultorio", "info", "Más personas para el consultorio", frases["salud"]["texto"],
                                  certeza="aproximado", fuente=frases["salud"]["fuente"], url=frases["salud"]["url"]))
        if "colegios" in frases:
            senales.append(_senal("colegios", "info", "Escolares que llegarían y vacantes cercanas",
                                  frases["colegios"]["texto"], certeza="aproximado", fuente=frases["colegios"]["fuente"],
                                  url=frases["colegios"]["url"]))
        if gente.get("nuevas") and gente.get("hoy"):
            senales.append(_senal("gente", "info", "Más gente en el barrio", frases["gente"]["texto"],
                                  certeza="aproximado", fuente=frases["gente"]["fuente"], url=frases["gente"]["url"]))

    # --- plazas por persona, contra el estándar del tablero ---
    personas = ((resumen["poblacion"].get("totales") or {}).get("personas")) or 0
    verde = resumen.get("verde_m2")
    if verde is not None and personas:
        por_persona = verde / personas
        if por_persona < ESTANDAR_VERDE_M2:
            senales.append(_senal(
                "plazas", "media", "Poca plaza por persona",
                f"A menos de {dist(radio)} hay {m(por_persona, 1)} m² de plazas y parques por persona que vive aquí. El "
                f"estándar de referencia es {m(ESTANDAR_VERDE_M2)} m² por habitante (SIEDU, CNDU e INE). Son las plazas "
                "dibujadas en OpenStreetMap: puede faltar alguna.",
                certeza="aproximado", fuente="OpenStreetMap · INE, Censo 2024"))
            pasos.append(actuar._paso(
                "plazas", tipo="solicitud", titulo="Preguntar qué plazas y áreas verdes vienen para tu sector",
                canal_id="transparencia", destinatario=f"Municipalidad de {lugar}", comuna=comuna, origen="ficha",
                urgencia="baja",
                por_que=[_cita(f"A menos de {dist(radio)} hay {m(por_persona, 1)} m² de plazas y parques por persona; el "
                               f"estándar es {m(ESTANDAR_VERDE_M2)} m² por habitante.",
                               "OpenStreetMap · INE, Censo 2024 · SIEDU (CNDU e INE)", verificado=False)],
                asunto=f"Áreas verdes del sector de [dirección], {lugar}",
                borrador=(f"Solicito, conforme a la Ley 20.285: (1) el catastro de áreas verdes públicas del sector de "
                          f"[dirección], comuna de {lugar}, con su superficie y su estado de mantención; y (2) los "
                          f"proyectos de nuevas plazas o áreas verdes previstos para ese sector, con su plazo y su "
                          f"financiamiento.")))

    senales.sort(key=lambda s: GRAVEDAD[s["gravedad"]])
    vistos: set[str] = set()
    unicos = []
    for p in sorted(pasos, key=lambda p: actuar.URGENCIA[p["urgencia"]]):
        if p["id"] not in vistos:
            vistos.add(p["id"])
            unicos.append(p)
    plan = {"pasos": unicos[:MAX_PASOS] + actuar._generales(comuna), "emergencias": actuar.EMERGENCIAS,
            "aviso": actuar.AVISO, "comuna": comuna, "lugar": comuna}
    return {"punto": {"lat": lat, "lon": lon}, "radio_m": radio, "comuna": comuna, "senales": senales, "plan": plan,
            "datos": resumen["datos"] + ((regla or {}).get("datos") or []), "con_accion": len(unicos),
            "simulado": bool(sim), "permiso": e["permiso"]}


def plantilla(a: dict[str, Any]) -> str:
    """La interpretación sin IA: lo más importante primero y el primer paso, con las mismas palabras de las señales."""
    lugar = f" en {a['comuna']}" if a["comuna"] else ""
    importantes = [s for s in a["senales"] if s["gravedad"] != "info"]
    partes = [f"Revisamos {cuadra._distancia(a['radio_m'])} alrededor de tu punto{lugar}."]
    if importantes:
        partes.append(f"Hay {_n(len(importantes), 'cosa', 'cosas')} que conviene mirar.")
        partes += [s["texto"] for s in importantes[:2]]
    else:
        partes.append("No encontramos nada que pida una acción urgente.")
        partes += [s["texto"] for s in a["senales"][:1]]
    if a["con_accion"]:
        primero = a["plan"]["pasos"][0]
        plazo = (primero["canal"].get("plazo") or {}).get("texto", "")
        partes.append(f"Por dónde partir: {primero['titulo'][0].lower()}{primero['titulo'][1:]}, ante {primero['destinatario']}."
                      + (f" Plazo de respuesta: {plazo}" if plazo else ""))
    partes.append("Abajo está cada paso con su borrador: lo revisas y lo envías tú.")
    return " ".join(partes)


def _entrada_ia(a: dict[str, Any]) -> str:
    datos = "\n".join(f"- {d['etiqueta']}: {d['valor']}" + (f" ({d['detalle']})" if d.get("detalle") else "")
                      + f" [{d['certeza']}]" for d in a["datos"])
    senales = "\n".join(f"- [{s['gravedad']}, {s['certeza']}] {s['titulo']}: {s['texto']}" for s in a["senales"]) \
        or "- (ninguna)"
    pasos = "\n".join(f"- {p['titulo']} · ante {p['destinatario']} · plazo: {(p['canal'].get('plazo') or {}).get('texto', 'sin plazo legal único')}"
                      for p in a["plan"]["pasos"][:a["con_accion"] or 1])
    contexto = f"Comuna: {a['comuna'] or 'sin comuna'}. Radio: {cuadra._distancia(a['radio_m'])}." \
        + (f" La persona llegó desde un permiso de edificación del INE: {a['permiso']}." if a["permiso"] else "") \
        + (" Hay una simulación de un edificio (no es un dato del proyecto)." if a["simulado"] else "")
    return f"{contexto}\n\n<datos>\n{datos}\n</datos>\n\n<senales>\n{senales}\n</senales>\n\n<pasos>\n{pasos}\n</pasos>"


def interpretar(cuerpo: Any) -> dict[str, Any]:
    """Señales, pasos e interpretación. Nunca falla por la IA: sin ella (o con una cifra que no está en los datos) el
    texto se arma con la plantilla y `con_ia` va en False con el motivo."""
    e = cuerpo if isinstance(cuerpo, dict) and "radio_m" in cuerpo and "permiso" in cuerpo else normalizar(cuerpo)
    a = analizar(e)

    def respaldo(motivo: str) -> dict[str, Any]:
        return {"texto": plantilla(a), "con_ia": False, "motivo": motivo}

    if not llm.disponible():
        interpretacion = respaldo("Sin IA en este sitio: la explicación se armó con las señales.")
    else:
        entrada = _entrada_ia(a)
        try:
            r = llm.json_chat(PROMPT.read_text(encoding="utf-8"), entrada, max_tokens=600, nombre="interpretar_cuadra")
            texto = " ".join(str(r.get("interpretacion") or "").split())
            inventados = numeros(texto) - numeros(entrada) - numeros(json.dumps(a["senales"], ensure_ascii=False))
            if not texto:
                interpretacion = respaldo("La IA no devolvió una explicación: se armó con las señales.")
            elif inventados:
                log.warning("interpretar: cifras que no están en los datos: %s", sorted(inventados))
                interpretacion = respaldo("La explicación con IA traía cifras que no están en los datos: se armó con las señales.")
            else:
                if len(texto) > MAX_TEXTO:
                    corte = texto[:MAX_TEXTO]
                    fin = max(corte.rfind(". "), corte.rfind("? "), corte.rfind("! "))
                    texto = corte[: fin + 1] if fin > 0 else corte
                interpretacion = {"texto": texto, "con_ia": True, "motivo": ""}
        except Exception as exc:  # noqa: BLE001  (sin IA queda la plantilla, con las mismas señales)
            sin_saldo = getattr(exc, "status", None) == 402
            log.warning("interpretar: la IA no respondió (%s)", str(exc)[:160])
            interpretacion = respaldo("La cuenta de la IA (Mistral) no tiene saldo: la explicación se armó con las señales."
                                      if sin_saldo else "La IA no respondió: la explicación se armó con las señales.")
    return {**{k: v for k, v in a.items() if k != "datos"}, "interpretacion": interpretacion, "aviso": AVISO}
