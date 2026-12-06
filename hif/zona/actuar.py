"""«Toma acción»: después del reporte, qué puede hacer la persona, ante quién, por qué canal y en qué plazo.

El reporte termina en un plan de pasos. Cada paso dice:

- **por qué** se propone: un dato oficial de la ficha con su fuente, un proyecto del SEIA o algo que declaró la persona
  (marcado como no verificado);
- **ante quién** y **por qué canal**: formulario web, teléfono, correo u oficina. Los canales de `CANALES` se revisaron
  en los sitios oficiales (ver `verificado` en cada uno);
- **en qué plazo** debe responder el organismo y **qué hacer si no responde** (a quién se reclama después);
- un **borrador** formal que la persona completa, firma y envía ella. Nunca enviamos nada por ella.

Los datos personales (nombre, RUT, correo, dirección) no pasan por aquí: la pantalla los pone en la carta dentro del
navegador. Lo que la persona describe pasa por `ocultar_datos` antes de entrar a un borrador.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any
from urllib.parse import quote_plus

from hif.privacidad import ocultar_datos

MAX_PASOS = 8
MAX_TEXTO = 600
MAX_DATOS = 80
MAX_PROYECTOS = 40
MAX_HALLAZGOS = 12
MAX_CITAS = 3
AVISO = ("Son borradores: revísalos, complétalos y envíalos tú. No enviamos nada por ti y tus datos personales no "
         "salen de este navegador.")
TRANSPARENCIA_URL = "https://www.portaltransparencia.cl"
CPLT_URL = "https://www.consejotransparencia.cl"
CONTRALORIA_URL = "https://www.contraloria.cl"

# ---------- canales oficiales ----------
# {comuna} se reemplaza por la comuna del reporte. `plazo.dias` cuenta días hábiles (lunes a viernes sin feriados).
CANALES: dict[str, dict[str, Any]] = {
    "transparencia": {
        "organismo": "Portal de Transparencia del Estado", "modo": "Solicitud de acceso a la información (Ley 20.285)",
        "web": {"etiqueta": "Hacer la solicitud en el Portal de Transparencia", "url": TRANSPARENCIA_URL},
        "presencial": "En la Oficina de Partes u OIRS del organismo al que le preguntas.",
        "como": ["Entra al Portal de Transparencia y elige el organismo (municipalidad, seremi, servicio).",
                 "Pega la solicitud y deja tu correo para la respuesta.",
                 "Guarda el número de la solicitud: con él haces el seguimiento."],
        "plazo": {"dias": 20, "texto": "20 días hábiles, prorrogables una vez por 10 días hábiles más (avisándote).",
                  "fundamento": "Ley 20.285, art. 14"},
        "si_no_responden": {"texto": "Si no responden en el plazo o niegan la información, puedes reclamar (amparo) "
                                     "ante el Consejo para la Transparencia dentro de 15 días hábiles.",
                            "organismo": "Consejo para la Transparencia", "url": CPLT_URL, "dias": 15,
                            "fundamento": "Ley 20.285, art. 24"},
        "verificado": TRANSPARENCIA_URL,
    },
    "sma": {
        "organismo": "Superintendencia del Medio Ambiente (SMA)", "modo": "Denuncia ambiental",
        "web": {"etiqueta": "Denunciar en el portal de la SMA (con ClaveÚnica)", "url": "https://denuncia.sma.gob.cl"},
        "telefono": {"numero": "+56226171860", "texto": "2 2617 1860", "horario": "de 9:00 a 13:00"},
        "correo": "oficinadepartes@sma.gob.cl",
        "presencial": "En una oficina regional de la SMA, con el formulario (ambiental o de ruido) firmado.",
        "como": ["Entra con ClaveÚnica al portal de denuncias de la SMA (o descarga el formulario y envíalo firmado "
                 "a oficinadepartes@sma.gob.cl).",
                 "Describe qué pasa, dónde y desde cuándo; si sabes, quién lo hace.",
                 "Adjunta fotos, videos o registros con fecha.",
                 "Elige que te notifiquen por correo y guarda el número de la denuncia."],
        "plazo": {"dias": 60, "texto": "La SMA debe informarte qué hizo con tu denuncia en un plazo no superior a "
                                       "60 días hábiles.",
                  "fundamento": "Ley Orgánica de la SMA (art. 2° de la Ley 20.417), art. 21"},
        "si_no_responden": {"texto": "Si pasan los 60 días hábiles sin respuesta, puedes reclamar la demora ante la "
                                     "Contraloría General de la República.",
                            "organismo": "Contraloría General de la República", "url": CONTRALORIA_URL},
        "verificado": "https://denuncia.sma.gob.cl",
    },
    "sea": {
        "organismo": "Servicio de Evaluación Ambiental (SEA)", "modo": "Observación ciudadana en el SEIA",
        "web": {"etiqueta": "Ver el proyecto en el SEIA", "url": "https://seia.sea.gob.cl"},
        "presencial": "En la dirección regional del SEA, por escrito.",
        "como": ["Abre la ficha del proyecto en el SEIA y revisa si tiene un proceso de participación ciudadana "
                 "abierto y hasta cuándo.",
                 "Presenta tu observación en línea o por escrito en la dirección regional del SEA.",
                 "Explica cómo te afecta: agua, aire, ruido, tránsito, mar, paisaje."],
        "plazo": {"texto": "Para un Estudio de Impacto Ambiental hay 60 días hábiles para observar desde que se "
                           "publica el extracto. Para una Declaración, 10 personas naturales afectadas o 2 "
                           "organizaciones pueden pedir que se abra la participación dentro de 10 días hábiles; si "
                           "se abre, hay 20 días hábiles para observar. El SEA responde las observaciones en la "
                           "resolución que califica el proyecto.",
                  "fundamento": "Ley 19.300, arts. 26 a 30 bis"},
        "si_no_responden": {"texto": "Si tu observación no fue debidamente considerada en la resolución, puedes "
                                     "presentar un recurso de reclamación dentro de 30 días desde su notificación.",
                            "organismo": "Director Ejecutivo del SEA o Comité de Ministros", "dias": 30,
                            "fundamento": "Ley 19.300, arts. 29 y 30 bis"},
        "colectivo": True,
        "verificado": "https://seia.sea.gob.cl",
    },
    "siss": {
        "organismo": "Superintendencia de Servicios Sanitarios (SISS)", "modo": "Reclamo contra la sanitaria",
        "web": {"etiqueta": "Reclamar en la SISS", "url": "https://www.siss.gob.cl/586/w3-propertyvalue-6438.html"},
        "telefono": {"numero": "800381800", "texto": "800 381 800"},
        "presencial": "Moneda 673, piso 9, Santiago, o en la oficina regional de la SISS.",
        "como": ["Ten a mano tu número de cliente y la boleta.",
                 "Si ya reclamaste a la sanitaria y no te respondió o no quedaste conforme, dilo y adjunta ese reclamo.",
                 "Entra con tu RUT o ClaveÚnica al sitio de la SISS y elige «Realizar un reclamo»."],
        "plazo": {"dias": 30, "texto": "Si no reclamaste antes a la sanitaria, ella te responde en 10 días hábiles. "
                                       "Si ya reclamaste, la SISS responde en 10 a 30 días hábiles.",
                  "fundamento": "SISS, «Reclame, denuncie»"},
        "verificado": "https://www.siss.gob.cl/586/w3-propertyvalue-6438.html",
    },
    "dga": {
        "organismo": "Dirección General de Aguas (DGA, MOP)", "modo": "Denuncia por infracción al Código de Aguas",
        "web": {"etiqueta": "Cómo denunciar en la DGA",
                "url": "https://dga.mop.gob.cl/tramites/denunciar/como-puedo-realizar-una-denuncia/"},
        "formulario": "https://dga.mop.gob.cl/uploads/sites/13/2024/11/Anexo1-Formulario-denuncia-autodenuncia.pdf",
        "presencial": "En la oficina regional o provincial de la DGA donde ocurre el hecho, con el formulario firmado.",
        "como": ["Descarga el formulario de denuncia de la DGA y complétalo (río o canal, sector, coordenadas si "
                 "las tienes).",
                 "Fírmalo y súbelo en la Oficina Virtual de la DGA con ClaveÚnica, con copia de tu carnet.",
                 "Guarda el número de ingreso."],
        "plazo": {"texto": "La fiscalización que nace de una denuncia dura como máximo 6 meses.",
                  "fundamento": "DGA, preguntas frecuentes"},
        "verificado": "https://dga.mop.gob.cl/tramites/denunciar/como-puedo-realizar-una-denuncia/",
    },
    "sernapesca": {
        "organismo": "Servicio Nacional de Pesca y Acuicultura (Sernapesca)", "modo": "Denuncia o consulta (SIAC)",
        "web": {"etiqueta": "Formulario en línea de Sernapesca", "url": "https://www.sernapesca.cl/centro-de-ayuda/"},
        "telefono": {"numero": "800320032", "texto": "800 320 032"},
        "correo": "informaciones@sernapesca.cl",
        "presencial": "En la oficina de Sernapesca más cercana.",
        "como": ["Entra al Centro de Ayuda de Sernapesca y elige el formulario en línea.",
                 "Indica el lugar, la fecha y qué pasó; puedes pedir reserva de identidad.",
                 "Si es un delito en el mar (por ejemplo, pesca con redes ilegales), llama también a la Armada, 137."],
        "plazo": {"dias": 10, "texto": "Sernapesca responde en 10 días hábiles.", "fundamento": "Sernapesca, SIAC"},
        "verificado": "https://www.sernapesca.cl/centro-de-ayuda/",
    },
    "dom": {
        "organismo": "Dirección de Obras Municipales de {comuna}", "modo": "Denuncia o consulta de obra",
        "presencial": "En la Dirección de Obras o la Oficina de Partes de la Municipalidad de {comuna}.",
        "como": ["Pide en la Dirección de Obras el permiso de edificación de la obra (número y fecha).",
                 "Si no tiene permiso o no cumple, presenta una denuncia fundada, con fotos y fechas.",
                 "Cualquier persona puede denunciar también ante el Juzgado de Policía Local (LGUC, art. 20)."],
        "plazo": {"texto": "No hay un plazo legal único: pide el número de ingreso y pregunta cuándo inspeccionan."},
        "si_no_responden": {"texto": "Cualquier persona puede denunciar la infracción directamente ante el Juzgado "
                                     "de Policía Local, con los medios de prueba que tenga.",
                            "organismo": "Juzgado de Policía Local de {comuna}",
                            "fundamento": "Ley General de Urbanismo y Construcciones, art. 20"},
        "busqueda": "Dirección de Obras Municipalidad de {comuna}",
        "verificado": "hif/normas/13560.json (LGUC, art. 20)",
    },
    "municipio": {
        "organismo": "Municipalidad de {comuna}", "modo": "Reclamo, sugerencia o mensaje (OIRS)",
        "presencial": "En la OIRS o la Oficina de Partes de la Municipalidad de {comuna}.",
        "como": ["Escribe a la OIRS de la municipalidad (en su sitio web o en persona).",
                 "Pide un número de ingreso.",
                 "Si es una pregunta formal, mejor hazla por Transparencia: tiene plazo legal."],
        "plazo": {"texto": "La OIRS no tiene un plazo legal único. Por Transparencia, son 20 días hábiles."},
        "busqueda": "OIRS Municipalidad de {comuna}",
        "verificado": "",
    },
    "lobby": {
        "organismo": "Plataforma de la Ley del Lobby", "modo": "Pedir una reunión (audiencia)",
        "web": {"etiqueta": "Pedir la audiencia en leylobby.gob.cl", "url": "https://www.leylobby.gob.cl/solicitud/audiencia"},
        "presencial": "En la Oficina de Partes u OIRS del organismo.",
        "como": ["Busca a la autoridad (alcalde, concejal, director de obras, seremi) en la plataforma.",
                 "Explica en dos frases de qué quieres hablar; puedes ir con tu junta de vecinos.",
                 "Una vez hecha, la reunión queda pública en el registro de audiencias."],
        "plazo": {"dias": 3, "texto": "La autoridad debe aceptar o rechazar la solicitud dentro de 3 días hábiles.",
                  "fundamento": "Reglamento de la Ley 20.730, art. 10"},
        "colectivo": True,
        "verificado": "https://www.leylobby.gob.cl/files/manual_juridico%20ley_lobby.pdf",
    },
    "senapred": {
        "organismo": "Servicio Nacional de Prevención y Respuesta ante Desastres (SENAPRED)",
        "modo": "Prepararte: vías de evacuación y puntos de encuentro",
        "web": {"etiqueta": "Abrir el Visor Chile Preparado", "url": "https://senapred.cl/visor-preparado/"},
        "como": ["Abre el Visor Chile Preparado y busca tu dirección.",
                 "Revisa la vía de evacuación y el punto de encuentro más cercanos.",
                 "Compártelo con tu familia y acuerden dónde juntarse."],
        "verificado": "https://senapred.cl/visor-preparado/",
    },
    "conservador": {
        "organismo": "Conservador de Bienes Raíces de {comuna}", "modo": "Certificado de gravámenes y prohibiciones",
        "presencial": "En el Conservador de Bienes Raíces que corresponde a {comuna} (varios tienen trámite en línea).",
        "como": ["Ten a mano la foja, el número y el año de la inscripción (están en la escritura) o el rol del predio.",
                 "Pide el certificado de hipotecas, gravámenes, prohibiciones e interdicciones.",
                 "Las servidumbres inscritas aparecen ahí."],
        "plazo": {"texto": "Es un trámite pagado; el Conservador te dice el plazo de entrega."},
        "busqueda": "Conservador de Bienes Raíces {comuna}",
        "verificado": "",
    },
    "salud": {
        "organismo": "Seremi de Salud de la región", "modo": "Denuncia sanitaria (OIRS de Salud)",
        "web": {"etiqueta": "Escribir a la OIRS de Salud", "url": "https://oirs.minsal.cl"},
        "presencial": "En la oficina de la Seremi de Salud de la región.",
        "como": ["Entra a la OIRS de Salud y elige la Seremi de tu región.",
                 "Describe el problema sanitario (olores, basura, plagas, agua) con lugar y fechas.",
                 "Guarda el número de la solicitud."],
        "plazo": {"texto": "Pide el número de la solicitud y pregunta el plazo de respuesta."},
        "verificado": "https://oirs.minsal.cl",
    },
}

EMERGENCIAS = [
    {"numero": "133", "nombre": "Carabineros"}, {"numero": "132", "nombre": "Bomberos"},
    {"numero": "131", "nombre": "Ambulancia (SAMU)"}, {"numero": "130", "nombre": "Incendios forestales (CONAF)"},
    {"numero": "137", "nombre": "Emergencias en el mar (Armada)"}, {"numero": "134", "nombre": "PDI"},
]

# el tipo de paso que corresponde a cada canal, para las acciones que llegan dichas en palabras
TIPO_CANAL = {"sma": "denuncia", "dga": "denuncia", "salud": "denuncia", "sea": "participacion", "lobby": "reunion",
              "transparencia": "solicitud", "conservador": "solicitud", "dom": "solicitud", "siss": "reclamo",
              "municipio": "reclamo", "sernapesca": "denuncia", "senapred": "prevencion"}
URGENCIA = {"alta": 0, "media": 1, "baja": 2}
ORIGEN = {"hallazgo": 0, "ficha": 1, "proyecto": 2, "respuesta": 3, "lente": 4, "general": 5}


class EntradaInvalida(ValueError):
    pass


# ---------- utilidades ----------

def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", (texto or "").lower()) if not unicodedata.combining(c))


def _limpio(texto: Any, largo: int = MAX_TEXTO) -> str:
    return ocultar_datos(" ".join(str(texto or "").split()))[:largo]


def _con_comuna(valor: Any, comuna: str) -> Any:
    if isinstance(valor, str):
        return valor.replace("{comuna}", comuna)
    if isinstance(valor, list):
        return [_con_comuna(v, comuna) for v in valor]
    if isinstance(valor, dict):
        return {k: _con_comuna(v, comuna) for k, v in valor.items()}
    return valor


def canal(id_: str, comuna: str = "") -> dict[str, Any]:
    """El canal con la comuna puesta. Si no hay web oficial única, una búsqueda web marcada como tal."""
    c = _con_comuna(CANALES[id_], comuna or "tu comuna")
    salida = {"id": id_, **{k: v for k, v in c.items() if k != "busqueda"}}
    if c.get("busqueda") and comuna:
        salida["buscar"] = {"etiqueta": f"Buscar «{c['busqueda']}» en la web",
                            "url": f"https://www.google.com/search?q={quote_plus(c['busqueda'])}"}
    return salida


def canal_para(*textos: str) -> str:
    """El canal que corresponde a un destinatario o un modo dicho en palabras («Solicitud de transparencia» manda)."""
    t = _sin_tildes(" ".join(textos))
    reglas = (("transparencia", r"transparencia|ley 20\.?285"), ("sma", r"superintendencia del medio ambiente|\bsma\b"),
              ("sea", r"evaluacion ambiental|\bsea\b|\bseia\b|observacion ciudadana"),
              ("sernapesca", r"sernapesca|pesca y acuicultura"), ("siss", r"\bsiss\b|servicios sanitarios|sanitaria"),
              ("dga", r"\bdga\b|general de aguas"),
              ("dom", r"obras municipales|\bdom\b|informaciones previas|permiso de edificacion"),
              ("conservador", r"conservador"), ("lobby", r"lobby|audiencia"), ("senapred", r"senapred|evacuacion"),
              ("salud", r"seremi de salud|\bminsal\b"), ("municipio", r"municipalidad|municipio|alcald|concejo"))
    return next((id_ for id_, patron in reglas if re.search(patron, t)), "transparencia")


def _paso(id_: str, *, tipo: str, titulo: str, canal_id: str, comuna: str, borrador: str, asunto: str = "",
          por_que: list[dict[str, Any]] | None = None, urgencia: str = "media", origen: str = "general",
          destinatario: str = "", url: str = "", nota: str = "",
          documentos: list[dict[str, str]] | None = None) -> dict[str, Any]:
    c = canal(canal_id, comuna)
    por_que = juntar_citas(por_que or [])[:MAX_CITAS]
    if url:  # la ficha del proyecto o el canal propio de la acción, antes que el genérico
        c["web"] = {"etiqueta": (c.get("web") or {}).get("etiqueta") or "Abrir el canal", "url": url}
    return {"id": id_, "tipo": tipo, "titulo": titulo, "destinatario": destinatario or c["organismo"],
            "asunto": asunto or titulo, "borrador": borrador, "por_que": por_que or [], "urgencia": urgencia,
            "origen": origen, "colectivo": bool(CANALES[canal_id].get("colectivo")), "nota": nota, "canal": c,
            "documentos": documentos or []}


_NOMBRE = re.compile(r"«([^»]{1,80})»")


def _y(nombres: list[str]) -> str:
    """«A», «B» y «C» (o «e» antes de un sonido i: «IPI» e «IPX»)."""
    citados = [f"«{n}»" for n in nombres]
    if len(citados) == 1:
        return citados[0]
    ultimo = nombres[-1]
    conj = "e" if re.match(r"(?i)h?i(?![aeouáéó])", _sin_tildes(ultimo)) else "y"
    return f"{', '.join(citados[:-1])} {conj} {citados[-1]}"


def juntar_citas(citas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Une los antecedentes verificados que solo cambian en el nombre entre «» y vienen de la misma fuente (y enlace): dos
    áreas de riesgo con la misma norma quedan en una línea («IPI» e «IPX») en vez de dos casi iguales."""
    salida: list[dict[str, Any]] = []
    grupos: dict[tuple[str, str, str], tuple[dict[str, Any], list[str]]] = {}
    for c in citas:
        texto = c.get("texto", "")
        nombres = _NOMBRE.findall(texto)
        if not c.get("verificado") or len(nombres) != 1:
            if c not in salida:
                salida.append(c)
            continue
        clave = (_NOMBRE.sub("«»", texto), c.get("fuente", ""), c.get("url", ""))
        if clave in grupos:
            if nombres[0] not in grupos[clave][1]:
                grupos[clave][1].append(nombres[0])
            continue
        copia = dict(c)
        grupos[clave] = (copia, nombres)
        salida.append(copia)
    for copia, nombres in grupos.values():
        if len(nombres) > 1:
            copia["texto"] = _NOMBRE.sub(lambda _m: _y(nombres), copia["texto"], count=1)
    return salida


def _cita(d: dict[str, Any]) -> dict[str, Any]:
    return {"texto": d.get("valor", ""), "fuente": d.get("fuente", ""), "url": d.get("url", ""),
            "fecha": d.get("fecha", ""), "verificado": True}


def _declarado(texto: str) -> dict[str, Any]:
    return {"texto": texto, "fuente": "Lo declaraste tú", "url": "", "fecha": "", "verificado": False}


# ---------- pasos según lo que declaró la persona ----------

def _por_hallazgo(h: dict[str, str], comuna: str, i: int) -> dict[str, Any] | None:
    tipo, d = h["tipo"], h["descripcion"]
    if not d:
        return None
    t = _sin_tildes(d)
    pq = [_declarado(d)]
    base = dict(comuna=comuna, por_que=pq, origen="hallazgo", urgencia="alta")
    lugar = comuna or "[comuna]"
    if tipo == "contaminacion" or (tipo in ("aire", "otro") and re.search(r"ruido|humo|polvo|olor|derrame|vierte|bota", t)):
        if re.search(r"basura|microbasural|plaga|ratones|zancudos|fosa", t):
            return _paso(f"h{i}", tipo="denuncia", titulo="Denunciar el problema sanitario a la Seremi de Salud",
                         canal_id="salud", asunto=f"Denuncia sanitaria en {lugar}",
                         borrador=(f"Denuncio un problema sanitario en [dirección o sector], comuna de {lugar}: {d}. "
                                   f"Lo he observado desde [fecha], en [horario]. Solicito que la Seremi de Salud "
                                   f"fiscalice y me informe de las medidas adoptadas."), **base)
        return _paso(f"h{i}", tipo="denuncia", titulo="Denunciar a la empresa ante la Superintendencia del Medio Ambiente",
                     canal_id="sma", asunto=f"Denuncia ambiental en {lugar}",
                     borrador=(f"Denuncio que la empresa o instalación [nombre de la empresa], ubicada en [dirección o sector], comuna de "
                               f"{lugar}, genera lo siguiente: {d}. Lo he observado desde [fecha], en [horario y "
                               f"frecuencia]. Solicito que la Superintendencia del Medio Ambiente fiscalice si cumple su "
                               f"Resolución de Calificación Ambiental y las normas de emisión que le aplican, que se me "
                               f"considere como interesado en el procedimiento que se inicie y que se me informe del "
                               f"resultado. Adjunto [fotos, videos o registros con fecha]."), **base)
    if tipo == "aire":
        return _paso(f"h{i}", tipo="solicitud", titulo="Pedir las mediciones del aire y el plan para tu zona",
                     canal_id="transparencia", destinatario="Seremi del Medio Ambiente de la región",
                     asunto=f"Calidad del aire en {lugar}",
                     borrador=(f"Solicito, conforme a la Ley 20.285, los registros de calidad del aire (MP10, MP2,5 y "
                               f"SO2) de las estaciones de monitoreo más cercanas a {lugar} de los últimos 12 meses, y "
                               f"saber si existe un plan de prevención o descontaminación que aplique a la zona y en qué "
                               f"estado está. Motivo: {d}"), **base)
    if tipo == "agua":
        if re.search(r"corte|presion|suministro|boleta|cuenta|cobro|potable|turbia|alcantarillado|colector", t):
            return _paso(f"h{i}", tipo="reclamo", titulo="Reclamar a la sanitaria y a la SISS", canal_id="siss",
                         asunto=f"Reclamo por el servicio de agua en {lugar}",
                         borrador=(f"Reclamo contra la empresa sanitaria [nombre de la sanitaria] por el servicio en [dirección], comuna "
                                   f"de {lugar}, número de cliente [número]: {d}. Ocurre desde [fecha]. Solicito que la "
                                   f"SISS revise el caso y ordene a la empresa regularizar el servicio."), **base)
        if re.search(r"pozo|extra|camion|rio|canal|estero|napa|derecho|riego|seco", t):
            return _paso(f"h{i}", tipo="denuncia", titulo="Denunciar una extracción de agua a la DGA", canal_id="dga",
                         asunto=f"Denuncia por extracción de aguas en {lugar}",
                         borrador=(f"Denuncio una posible infracción al Código de Aguas en [sector, río o canal], comuna "
                                   f"de {lugar}: {d}. Lo he observado desde [fecha]. Solicito que la Dirección General "
                                   f"de Aguas fiscalice y me informe del resultado."), **base)
        return _paso(f"h{i}", tipo="solicitud", titulo="Preguntar por el agua de tu sector", canal_id="transparencia",
                     destinatario="Dirección General de Aguas (DGA) o Superintendencia de Servicios Sanitarios (SISS)",
                     asunto=f"Agua en {lugar}",
                     borrador=(f"Solicito, conforme a la Ley 20.285, información sobre [derechos de agua otorgados / "
                               f"calidad del agua potable / cortes de suministro] en {lugar}. Motivo: {d}"), **base)
    if tipo == "alcantarillado":
        return _paso(f"h{i}", tipo="reclamo", titulo="Reclamar por el alcantarillado a la sanitaria y a la SISS",
                     canal_id="siss", asunto=f"Reclamo por alcantarillado en {lugar}",
                     borrador=(f"Reclamo por el servicio de alcantarillado en [dirección o sector], comuna de {lugar}: {d}. "
                               f"Ocurre desde [fecha]. Solicito que la SISS revise si el sector está dentro del territorio "
                               f"operacional de una sanitaria, si tiene factibilidad de alcantarillado y, si corresponde, que "
                               f"ordene a la empresa [nombre de la sanitaria] regularizar el servicio."), **base)
    if tipo == "ruido":
        return _paso(f"h{i}", tipo="denuncia", titulo="Denunciar el ruido ante la Superintendencia del Medio Ambiente",
                     canal_id="sma", asunto=f"Denuncia por ruido en {lugar}",
                     borrador=(f"Denuncio ruido proveniente de [nombre o tipo de fuente: faena, local, industria], ubicada "
                               f"en [dirección o sector] de {lugar}, que se escucha en [horario y días]: {d}. Solicito una "
                               f"medición conforme al D.S. 38/2011 del Ministerio del Medio Ambiente y que se me informe "
                               f"del resultado."),
                     nota="La SMA fiscaliza el ruido de fuentes fijas (empresas, faenas, locales). Si es ruido de vecinos o "
                          "de una fiesta, acude a la municipalidad o a Carabineros (133).", **base)
    if tipo == "luz":
        return _paso(f"h{i}", tipo="denuncia", titulo="Denunciar luz que incumple la norma lumínica", canal_id="sma",
                     asunto=f"Denuncia por norma lumínica en {lugar}",
                     borrador=(f"Denuncio luminarias o avisos de [nombre o tipo: faena, empresa, letrero] en [dirección o "
                               f"sector] de {lugar}, que emiten luz hacia el cielo o hacia las viviendas: {d}. Solicito que "
                               f"se fiscalice el cumplimiento del D.S. 1/2022 del Ministerio del Medio Ambiente (norma "
                               f"lumínica) y que se me informe del resultado."), **{**base, "urgencia": "media"})
    if tipo == "seguridad":
        return _paso(f"h{i}", tipo="solicitud", titulo="Pedir el plan de seguridad para tu sector",
                     canal_id="transparencia", destinatario=f"Municipalidad de {lugar} (Dirección de Seguridad Pública)",
                     asunto=f"Seguridad en {lugar}",
                     borrador=(f"Solicito, conforme a la Ley 20.285, el plan comunal de seguridad pública de {lugar} y las "
                               f"medidas previstas o ejecutadas para el sector de [dirección o sector] (patrullajes, "
                               f"luminarias, cámaras). Motivo: {d}"),
                     nota="Si ocurre un delito o una emergencia, llama a Carabineros (133) o a la PDI (134).",
                     **{**base, "urgencia": "media"})
    if tipo == "obra":
        return _paso(f"h{i}", tipo="denuncia", titulo="Preguntar por el permiso de la obra y denunciarla si no lo tiene",
                     canal_id="dom", asunto=f"Obra en [dirección], {lugar}",
                     borrador=(f"Solicito a la Dirección de Obras Municipales de {lugar} informar si la obra ubicada en "
                               f"[dirección] cuenta con permiso de edificación vigente (número, fecha, destino y altura "
                               f"aprobados) y, si no lo tiene o no lo cumple, fiscalizarla y denunciarla ante el Juzgado "
                               f"de Policía Local conforme al artículo 20 de la Ley General de Urbanismo y "
                               f"Construcciones. Motivo: {d}. Adjunto [fotos con fecha]."), **base)
    if tipo == "servidumbre":
        return _paso(f"h{i}", tipo="solicitud", titulo="Pedir el certificado de gravámenes y prohibiciones",
                     canal_id="conservador", asunto="Certificado de hipotecas, gravámenes y prohibiciones",
                     borrador=(f"Solicito copia de la inscripción de dominio con certificado de hipotecas, gravámenes, "
                               f"prohibiciones e interdicciones del inmueble ubicado en [dirección], rol [rol], comuna de "
                               f"{lugar} (inscripción a fojas [foja], número [número], año [año]), incluyendo las "
                               f"servidumbres inscritas. Motivo: {d}"), **{**base, "urgencia": "media"})
    if tipo == "riesgo":
        return _paso(f"h{i}", tipo="solicitud", titulo="Preguntar si tu sector está en riesgo y qué se está haciendo",
                     canal_id="transparencia", destinatario=f"Municipalidad de {lugar}", asunto=f"Riesgo en {lugar}",
                     borrador=(f"Solicito, conforme a la Ley 20.285, saber si el sector de [dirección o sector], comuna "
                               f"de {lugar}, está en un área de riesgo del plan regulador o del plan comunal de "
                               f"emergencia, y qué obras o medidas de mitigación existen o están planificadas. "
                               f"Motivo: {d}"), **base)
    return _paso(f"h{i}", tipo="reclamo", titulo="Escribirle a la municipalidad", canal_id="municipio",
                 asunto=f"Reclamo o consulta vecinal en {lugar}",
                 borrador=(f"Me dirijo a la Municipalidad de {lugar} para informar lo siguiente, ocurrido en "
                           f"[dirección o sector]: {d}. Solicito que se revise y se me informe qué medidas se tomarán y "
                           f"en qué plazo."), **{**base, "urgencia": "media"})


# ---------- pasos según la ficha (datos oficiales) ----------

def _por_ficha(datos: list[dict[str, Any]], comuna: str) -> list[dict[str, Any]]:
    pasos: list[dict[str, Any]] = []
    por_clave: dict[str, list[dict[str, Any]]] = {}
    for d in datos:
        por_clave.setdefault(d["clave"].split(".")[0], []).append(d)
    lugar = comuna or "[comuna]"
    riesgos = [d for d in por_clave.get("riesgo", []) if d["hallazgo"]]
    dentro = [d for d in riesgos if "DENTRO" in d["valor"] or "tu lugar" in d["etiqueta"]]
    if riesgos:
        pasos.append(_paso("riesgo", tipo="solicitud",
                           titulo="Pedir las medidas de mitigación del área de riesgo", canal_id="transparencia",
                           destinatario=f"Municipalidad de {lugar}", comuna=comuna, origen="ficha",
                           urgencia="alta" if dentro else "media", por_que=[_cita(d) for d in (dentro or riesgos)[:8]],
                           asunto=f"Área de riesgo en {lugar}",
                           borrador=(f"Solicito, conforme a la Ley 20.285: (1) el estudio de riesgo que respalda el área "
                                     f"de riesgo del plan regulador que afecta al sector de [dirección o sector], comuna "
                                     f"de {lugar}; (2) las obras o medidas de mitigación ejecutadas o planificadas, con "
                                     f"su plazo; y (3) el plan comunal de emergencia vigente para ese riesgo.")))
    alertas = [d for k in ("tsunami", "volcan") for d in por_clave.get(k, []) if d["hallazgo"]]
    if alertas:
        pasos.append(_paso("evacuacion", tipo="prevencion", titulo="Conocer tu vía de evacuación y tu punto de encuentro",
                           canal_id="senapred", comuna=comuna, origen="ficha", urgencia="alta",
                           por_que=[_cita(d) for d in alertas[:2]], borrador=""))
    relaves = [d for d in por_clave.get("relaves", []) if d["hallazgo"]]
    if relaves:
        pasos.append(_paso("relaves", tipo="solicitud", titulo="Pedir el estado de los relaves cercanos",
                           canal_id="transparencia",
                           destinatario="Servicio Nacional de Geología y Minería (Sernageomin)", comuna=comuna,
                           origen="ficha", urgencia="media", por_que=[_cita(relaves[0])],
                           asunto=f"Depósitos de relaves cerca de {lugar}",
                           borrador=(f"Solicito, conforme a la Ley 20.285, respecto de los depósitos de relaves "
                                     f"ubicados cerca de [dirección o sector], comuna de {lugar}: su estado (activo, "
                                     f"inactivo o abandonado), las últimas inspecciones de estabilidad física y química, "
                                     f"su plan de cierre aprobado y si existe un responsable vigente.")))
    saturada = [d for d in por_clave.get("contaminacion", []) if d["clave"].endswith("zona_saturada") and d["hallazgo"]]
    if saturada:
        pasos.append(_paso("plan_aire", tipo="solicitud", titulo="Preguntar cómo avanza el plan de descontaminación",
                           canal_id="transparencia", destinatario="Seremi del Medio Ambiente de la región",
                           comuna=comuna, origen="ficha", urgencia="media", por_que=[_cita(saturada[0])],
                           asunto=f"Plan de descontaminación que aplica a {lugar}",
                           borrador=(f"Solicito, conforme a la Ley 20.285, el último informe de avance del plan de "
                                     f"prevención o descontaminación atmosférica que aplica a la comuna de {lugar}, con "
                                     f"las medidas cumplidas y pendientes, y las mediciones de las estaciones de "
                                     f"monitoreo de la comuna del último año.")))
    agua = [d for d in por_clave.get("agua", []) if d["hallazgo"]]
    if agua:
        pasos.append(_paso("agua", tipo="solicitud", titulo="Preguntar a la DGA por el agua de tu zona",
                           canal_id="transparencia", destinatario="Dirección General de Aguas (DGA, MOP)", comuna=comuna,
                           origen="ficha", urgencia="baja", por_que=[_cita(d) for d in agua[:2]],
                           asunto=f"Disponibilidad de agua en {lugar}",
                           borrador=(f"Solicito, conforme a la Ley 20.285, respecto de la comuna de {lugar}: los derechos "
                                     f"de aprovechamiento de aguas otorgados en los últimos 5 años (titular, caudal y "
                                     f"ubicación), las medidas adoptadas bajo el decreto de escasez o la restricción "
                                     f"vigente, y las fiscalizaciones por extracción no autorizada en el mismo período.")))
    plan = por_clave.get("plan_comunal", [])
    elaborando = [d for d in plan if d["clave"].endswith("en_elaboracion")]
    if elaborando:
        pasos.append(_paso("plan_regulador", tipo="participacion", titulo="Participar en el nuevo plan regulador",
                           canal_id="municipio", comuna=comuna, origen="ficha", urgencia="media",
                           por_que=[_cita(elaborando[0])], asunto=f"Participación en el plan regulador de {lugar}",
                           borrador=(f"Solicito a la Municipalidad de {lugar} que me informe el calendario de "
                                     f"participación del nuevo plan regulador comunal (consulta de la imagen objetivo, "
                                     f"exposición del anteproyecto y audiencias públicas), dónde se pueden revisar sus "
                                     f"documentos y cómo presentar observaciones, y que me inscriba para recibir los "
                                     f"avisos en el correo que indico.")))
    return pasos


# ---------- pasos según los proyectos ----------

def _por_proyectos(proyectos: list[dict[str, Any]], comuna: str) -> list[dict[str, Any]]:
    pasos = []
    lugar = comuna or "[comuna]"
    en_tramite = [p for p in proyectos if p["estado"] == "en_tramite" and p["tipo"] in ("proyecto_seia", "")]
    for i, p in enumerate(en_tramite[:2]):
        pasos.append(_paso(f"seia{i}", tipo="participacion", titulo=f"Opinar sobre «{p['nombre']}»", canal_id="sea",
                           comuna=comuna, origen="proyecto", urgencia="alta", url=p["url"],
                           por_que=[{"texto": f"«{p['nombre']}»{' de ' + p['titular'] if p['titular'] else ''} está en "
                                              f"evaluación ambiental.", "fuente": p["fuente"] or "SEIA",
                                     "url": p["url"], "fecha": p["fecha"], "verificado": True}],
                           asunto=f"Observación ciudadana al proyecto «{p['nombre']}»",
                           borrador=(f"En el marco de la evaluación ambiental del proyecto «{p['nombre']}», en la comuna "
                                     f"de {lugar}, observo que [describe el efecto que te preocupa: agua, aire, ruido, "
                                     f"tránsito, mar, paisaje, salud] me afecta porque [vivo, trabajo o pesco a X metros "
                                     f"del proyecto]. Solicito que el titular informe cómo evaluó ese efecto y qué "
                                     f"medidas propone, y que esta observación sea respondida fundadamente en la "
                                     f"Resolución de Calificación Ambiental."),
                           nota="Para una Declaración (DIA), la participación se abre solo si la piden 10 personas "
                                "naturales afectadas o 2 organizaciones: comparte este paso con tus vecinos."))
    # el de mayor multa (o con más procedimientos): el que más pesa para la comuna, no el primero de la lista
    sancionados = sorted((p for p in proyectos if p["estado"] == "sancionado"),
                         key=lambda p: (-p["multa_uta"], -p["procedimientos"]))
    if sancionados:
        p = sancionados[0]
        pasos.append(_paso("sma_sancionado", tipo="denuncia",
                           titulo=f"Denunciar si «{p['nombre']}» sigue incumpliendo", canal_id="sma", comuna=comuna,
                           origen="proyecto", urgencia="media",
                           por_que=[{"texto": f"«{p['nombre']}» ya tiene un procedimiento sancionatorio en la SMA.",
                                     "fuente": p["fuente"] or "SMA (SNIFA)", "url": p["url"], "fecha": p["fecha"],
                                     "verificado": True}],
                           asunto=f"Denuncia por incumplimiento de «{p['nombre']}»",
                           borrador=(f"Denuncio que la unidad fiscalizable «{p['nombre']}», en la comuna de {lugar}, "
                                     f"estaría incumpliendo [la condición de su RCA, su programa de cumplimiento o la "
                                     f"norma] porque [qué viste, cuándo y dónde]. Esta unidad ya registra un "
                                     f"procedimiento sancionatorio. Solicito que se fiscalice, que se me considere "
                                     f"interesado y que se me informe del resultado. Adjunto [fotos, videos o "
                                     f"registros].")))
    return pasos


# ---------- pasos de la respuesta, de la lente y generales ----------

def _por_sugerido(s: dict[str, str], comuna: str) -> dict[str, Any] | None:
    if not s.get("accion") or not s.get("borrador"):
        return None
    c = canal_para(s.get("destinatario", ""), s.get("accion", ""))
    return _paso("sugerido", tipo=TIPO_CANAL.get(c, "reclamo"), titulo=s["accion"], canal_id=c,
                 destinatario=s.get("destinatario", ""), comuna=comuna, origen="respuesta", urgencia="alta",
                 borrador=s["borrador"])


def _por_lente(a: dict[str, str], comuna: str, i: int) -> dict[str, Any]:
    c = canal_para(a.get("canal", ""), a.get("destinatario", ""))
    tipo = TIPO_CANAL.get(c, "solicitud")
    return _paso(f"lente{i}", tipo=tipo, titulo=a["titulo"], canal_id=c, destinatario=a.get("destinatario", ""),
                 comuna=comuna, origen="lente", urgencia="baja", borrador=a.get("borrador", ""),
                 url=a.get("url", "") if c not in ("transparencia",) else "", documentos=a.get("documentos") or [])


def _generales(comuna: str) -> list[dict[str, Any]]:
    lugar = comuna or "[comuna]"
    return [
        _paso("reunion", tipo="reunion", titulo="Pedir una reunión con el alcalde o un concejal", canal_id="lobby",
              destinatario=f"Alcalde o concejal de {lugar}", comuna=comuna, urgencia="baja",
              asunto=f"Solicitud de audiencia: [tema] en {lugar}",
              borrador=(f"Solicito una audiencia para exponer, junto a [vecinos o junta de vecinos], la situación de "
                        f"[tema] en [sector], comuna de {lugar}, y conocer qué medidas puede tomar el municipio. Asistirán "
                        f"[número] personas.")),
        _paso("oirs", tipo="reclamo", titulo="Dejar un reclamo o sugerencia en la municipalidad", canal_id="municipio",
              comuna=comuna, urgencia="baja", asunto=f"Reclamo o sugerencia vecinal en {lugar}",
              borrador=(f"Me dirijo a la Municipalidad de {lugar} para [reclamar / sugerir] lo siguiente sobre "
                        f"[dirección o sector]: [qué pasa y desde cuándo]. Solicito que se me informe qué se hará y en "
                        f"qué plazo.")),
    ]


# ---------- entrada y plan ----------

def normalizar(cuerpo: Any) -> dict[str, Any]:
    """Lo que manda la pantalla, acotado y limpio. Lanza `EntradaInvalida` si no se entiende."""
    if not isinstance(cuerpo, dict):
        raise EntradaInvalida("Se espera un objeto JSON.")
    texto = lambda v, n=200: _limpio(v, n)  # noqa: E731
    lugar = cuerpo.get("lugar") if isinstance(cuerpo.get("lugar"), dict) else {}
    datos = []
    for d in (cuerpo.get("datos") or [])[:MAX_DATOS] if isinstance(cuerpo.get("datos"), list) else []:
        if isinstance(d, dict) and d.get("clave"):
            extra = d.get("extra") if isinstance(d.get("extra"), dict) else {}
            datos.append({"clave": texto(d["clave"], 80), "etiqueta": texto(d.get("etiqueta"), 120),
                          "valor": texto(d.get("valor"), MAX_TEXTO), "fuente": texto(d.get("fuente")),
                          "url": texto(d.get("url"), 400), "fecha": texto(d.get("fecha"), 40),
                          "hallazgo": bool(extra.get("hallazgo") or d.get("hallazgo"))})
    proyectos = []
    for p in (cuerpo.get("proyectos") or [])[:MAX_PROYECTOS] if isinstance(cuerpo.get("proyectos"), list) else []:
        if isinstance(p, dict) and p.get("nombre"):
            proyectos.append({"nombre": texto(p["nombre"]), "estado": texto(p.get("estado"), 30),
                              "tipo": texto(p.get("tipo"), 40), "url": texto(p.get("url"), 400),
                              "titular": texto(p.get("titular")), "fuente": texto(p.get("fuente")),
                              "fecha": texto(p.get("fecha"), 40), "multa_uta": _numero(p.get("multa_uta")),
                              "procedimientos": _numero(p.get("procedimientos"))})
    hallazgos = []
    for h in (cuerpo.get("hallazgos") or [])[:MAX_HALLAZGOS] if isinstance(cuerpo.get("hallazgos"), list) else []:
        if isinstance(h, dict) and h.get("descripcion"):
            hallazgos.append({"tipo": texto(h.get("tipo"), 30) or "otro", "descripcion": texto(h["descripcion"], MAX_TEXTO)})
    sugerido = cuerpo.get("sugerido") if isinstance(cuerpo.get("sugerido"), dict) else {}
    acciones = [a for a in (cuerpo.get("acciones") or []) if isinstance(a, dict) and a.get("titulo")][:8] \
        if isinstance(cuerpo.get("acciones"), list) else []
    return {
        "comuna": texto(lugar.get("comuna") or cuerpo.get("comuna"), 80),
        "lugar": texto(lugar.get("nombre"), 120) if lugar else texto(cuerpo.get("lugar"), 120),
        "datos": datos, "proyectos": proyectos, "hallazgos": hallazgos,
        "sugerido": {k: texto(sugerido.get(k), 1500) for k in ("accion", "destinatario", "borrador")},
        "acciones": [{**{k: texto(a.get(k), 1500) for k in ("titulo", "canal", "destinatario", "url", "borrador")},
                      "documentos": _documentos(a.get("documentos"))} for a in acciones],
    }


def _numero(valor: Any) -> float:
    try:
        return float(valor or 0)
    except (TypeError, ValueError):
        return 0.0


def _documentos(lista: Any) -> list[dict[str, str]]:
    """El checklist de documentos de una acción de la lente ({nombre, donde, para_que, url}), si viene."""
    if not isinstance(lista, list):
        return []
    return [{k: _limpio(d.get(k), 400) for k in ("nombre", "donde", "para_que", "url")}
            for d in lista[:12] if isinstance(d, dict) and d.get("nombre")]


def _clave_dup(p: dict[str, Any]) -> str:
    return _sin_tildes(p["titulo"])[:60]


def plan(e: dict[str, Any]) -> dict[str, Any]:
    """Los pasos ordenados (urgencia, luego origen: lo que declaraste primero), sin repetidos y como máximo 8."""
    comuna = e["comuna"]
    candidatos: list[dict[str, Any]] = []
    for i, h in enumerate(e["hallazgos"]):
        if p := _por_hallazgo(h, comuna, i):
            candidatos.append(p)
    candidatos += _por_ficha(e["datos"], comuna)
    candidatos += _por_proyectos(e["proyectos"], comuna)
    if p := _por_sugerido(e["sugerido"], comuna):
        candidatos.append(p)
    candidatos += [_por_lente(a, comuna, i) for i, a in enumerate(e["acciones"])]
    vistos: set[str] = set()
    unicos = []
    # una acción genérica (de la respuesta o de la lente) sobra si ya hay una concreta por el mismo canal: «Opinar
    # sobre un proyecto en evaluación» no aporta junto a «Opinar sobre «Planta X»». Transparencia no cuenta: cada
    # pregunta va a un organismo distinto.
    concretos = {(p["canal"]["id"], p["tipo"]) for p in candidatos if p["origen"] in ("hallazgo", "ficha", "proyecto")}
    for p in sorted(candidatos, key=lambda p: (URGENCIA[p["urgencia"]], ORIGEN[p["origen"]])):
        k = _clave_dup(p)
        generico = p["origen"] in ("respuesta", "lente") and p["canal"]["id"] != "transparencia" \
            and (p["canal"]["id"], p["tipo"]) in concretos
        if k not in vistos and not generico:
            vistos.add(k)
            unicos.append(p)
    pasos = unicos[:MAX_PASOS - 2] + _generales(comuna)
    return {"pasos": pasos, "emergencias": EMERGENCIAS, "aviso": AVISO, "comuna": comuna, "lugar": e["lugar"]}
