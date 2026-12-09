"""La especificación OpenAPI 3.1 de la API del globo (`hif/zona/api.py`) y su página Swagger.

    GET /api/openapi.json   la especificación (la sirve FastAPI con `combinar`)
    GET /api/docs           Swagger UI · GET /api/redoc   ReDoc (cargan sus archivos desde un CDN: necesitan red)

Las rutas /v1 (hif/zona/api_v1.py) las documenta FastAPI desde sus modelos Pydantic. Las /api del globo son
handlers de Starlette sin modelos, así que se describen aquí a mano; `tests/test_openapi.py` falla si una queda sin
describir.

Cada operación lleva `x-gasto`: qué servicio pagado puede usar (ninguno, mistral, firecrawl, elevenlabs). Sirve para
decidir qué se publica abierto y qué va con llave o con tope, y le dice a un agente qué llamadas son baratas.
"""

from __future__ import annotations

from typing import Any

VERSION = "0.1.0"

DESCRIPCION = """\
**Lo que viene**: qué se construye, qué se prometió y qué se ha cumplido en un lugar de Chile, con fuente, fecha y
certeza en cada dato (✔ oficial · ≈ aproximado · ? sin confirmar).

- **Sin gasto** (`x-gasto: ninguno`): leen los datos precargados de `data/` (345 de las 346 comunas) o
  servicios públicos gratuitos. Responden en menos de un segundo o pocos segundos.
- **Con IA** (`x-gasto: mistral`, a veces `firecrawl`): la investigación completa clasifica la pregunta, recolecta,
  explica en simple y verifica cada cifra y cita con código antes de responder.

Las mismas herramientas están en el servidor MCP (`python -m hif.servidor_mcp`), para agentes.
Los reportes de vecinos son **anónimos y no verificados**: preséntalos como reportes, nunca como hechos."""

TAGS = [
    {"name": "Por comuna (v1)", "description": "La forma recomendada: `/v1/comunas/{comuna}/{recurso}` para leer y "
                                               "`POST /v1/comunas/{comuna}/{accion}` para actuar. Misma envoltura en "
                                               "cada respuesta: datos, fuentes, certeza, cobertura y lo que no sabemos."},
    {"name": "Por lugar (v1)", "description": "Para mapas y otros proyectos: un punto o un rectángulo en vez de una "
                                              "comuna. `/v1/lugar?lat&lon` dice en qué comuna cae el punto; "
                                              "`/v1/lugar/{recurso}` junta lo de todas las comunas que toca la zona, "
                                              "en JSON, GeoJSON o CSV."},
    {"name": "Proyectos (v1)", "description": "Un proyecto del SEIA o una unidad de la SMA, su fiscalización y su "
                                              "imagen satelital."},
    {"name": "Almacén (v1)", "description": "Las páginas que leímos de la web, guardadas con sus versiones: buscar "
                                            "por palabras, ver qué cambió y leer el texto literal. No está en el "
                                            "sitio público."},
    {"name": "Agente", "description": "La investigación completa de un lugar: pregunta en lenguaje natural ▶ "
                                      "reporte con fuentes, certezas, mapa y acciones. Usa IA."},
    {"name": "Herramientas", "description": "Las piezas que usa el agente, sueltas y sin IA: proyectos, indicadores, "
                                            "fiscalización, afectación, imagen satelital, reportes de vecinos."},
    {"name": "Comunas y métricas", "description": "Lo precargado: índice comparativo de las 346 comunas y el "
                                                  "inventario de las comunas con datos completos."},
    {"name": "Acción", "description": "Del hallazgo a la acción: a quién acudir, por qué canal, en qué plazo y con "
                                      "qué borrador. Nunca se envía nada en nombre de la persona."},
    {"name": "MCP", "description": "El servidor MCP en la misma app: ley chilena y las herramientas por comuna, para "
                                   "agentes (claude.ai, Claude Code y cualquier cliente MCP)."},
    {"name": "Pantalla", "description": "Rutas que solo usa el globo (configuración, voz, imágenes)."},
    {"name": "Bitácora", "description": "Cada consulta al sistema queda guardada, indexada y con su traza "
                                        "(hif/consultas.py, docs/CONSULTAS.md). Leerla pide estar en el servidor o la "
                                        "llave CONSULTAS_TOKEN; cada respuesta trae su id en X-Solicitud-Id."},
]

# ---------- piezas reutilizables ----------

LENTE = {"type": "string", "enum": ["ciudad", "industria", "mar"],
         "description": "ciudad (vivienda, normas, servicios) · industria (minería, energía, emisiones) · "
                        "mar (acuicultura, caletas, áreas protegidas)."}
CERTEZA = {"type": "string", "description": "oficial (✔), aproximado (≈) o sin_dato (?)."}
ERROR = {"type": "object", "properties": {"error": {"type": "string"}}, "required": ["error"]}


def _q(nombre: str, esquema: dict[str, Any], descripcion: str, requerido: bool = False,
       ejemplo: Any = None) -> dict[str, Any]:
    p: dict[str, Any] = {"name": nombre, "in": "query", "required": requerido, "schema": esquema,
                         "description": descripcion}
    if ejemplo is not None:
        p["example"] = ejemplo
    return p


def _obj(props: dict[str, Any], requeridos: list[str] | None = None, descripcion: str = "") -> dict[str, Any]:
    o: dict[str, Any] = {"type": "object", "properties": props}
    if requeridos:
        o["required"] = requeridos
    if descripcion:
        o["description"] = descripcion
    return o


def _s(descripcion: str = "", **extra: Any) -> dict[str, Any]:
    return {"type": "string", **({"description": descripcion} if descripcion else {}), **extra}


def _n(descripcion: str = "") -> dict[str, Any]:
    return {"type": "number", **({"description": descripcion} if descripcion else {})}


def _i(descripcion: str = "") -> dict[str, Any]:
    return {"type": "integer", **({"description": descripcion} if descripcion else {})}


def _lista(item: dict[str, Any], descripcion: str = "") -> dict[str, Any]:
    return {"type": "array", "items": item, **({"description": descripcion} if descripcion else {})}


def _ref(nombre: str) -> dict[str, Any]:
    return {"$ref": f"#/components/schemas/{nombre}"}


def _json(esquema: dict[str, Any], descripcion: str = "OK") -> dict[str, Any]:
    return {"description": descripcion, "content": {"application/json": {"schema": esquema}}}


def _cuerpo(esquema: dict[str, Any], ejemplo: Any = None) -> dict[str, Any]:
    contenido: dict[str, Any] = {"schema": esquema}
    if ejemplo is not None:
        contenido["example"] = ejemplo
    return {"required": True, "content": {"application/json": contenido}}


def _op(tag: str, resumen: str, descripcion: str, respuesta: dict[str, Any], *, gasto: str = "ninguno",
        parametros: list[dict[str, Any]] | None = None, cuerpo: dict[str, Any] | None = None,
        mcp: str | None = None, errores: tuple[int, ...] = (400,)) -> dict[str, Any]:
    op: dict[str, Any] = {"tags": [tag], "summary": resumen, "description": descripcion, "x-gasto": gasto,
                          "responses": {"200": respuesta}}
    if mcp:
        op["x-mcp"] = mcp
        op["description"] += f"\n\nEn el MCP: `{mcp}`."
    for codigo in errores:
        op["responses"][str(codigo)] = _json(ERROR, {400: "Entrada inválida", 403: "No disponible en el sitio público", 404: "No existe",
                                                     500: "Falló la investigación",
                                                     502: "El servicio externo falló",
                                                     503: "Falta la llave del servicio",
                                                     403: "Sin permiso para leer la bitácora",
                                                     429: "Demasiadas seguidas"}[codigo])
    if parametros:
        op["parameters"] = parametros
    if cuerpo:
        op["requestBody"] = cuerpo
    return op


ZONA = _q("zona", _s(), "Comuna precargada (ver `GET /api/salud` → `precargas`). Si no hay lat/lon, se usa su "
                        "centroide.", ejemplo="Mejillones")
LAT = _q("lat", _n(), "Latitud (WGS84).", ejemplo=-23.1)
LON = _q("lon", _n(), "Longitud (WGS84).", ejemplo=-70.45)
RADIO = _q("radio", _i(), "Radio en metros. 0 = toda la comuna precargada.", ejemplo=5000)

# ---------- esquemas ----------

FUENTE = _obj({"fuente": _s("Servicio u organismo."), "url": _s(format="uri"), "responsable": _s(),
               "fecha": _s("Fecha del dato o de la consulta.")})

PROYECTO = _obj({
    "id": _s("seia:<id>, sma:<id>, subpesca:<id>, ine:<id>…"), "tipo": _s(), "nombre": _s(), "titular": _s(),
    "estado": _s("aprobado · en_tramite · en_construccion · sancionado · fiscalizado · otro"),
    "estado_fuente": _s("El estado tal como lo dice la fuente."), "fecha": _s(), "url": _s(format="uri"),
    "lat": _n(), "lon": _n(), "certeza": CERTEZA, "ubicacion": _s("exacta o aproximada (≈)."),
    "inversion_mmusd": _n(), "tipologia": _s(), "procedimientos": _i("Procedimientos sancionatorios de la SMA."),
    "multa_uta": _n(), "fiscalizaciones": _i(), "fuente": _s(), "responsable": _s(), "fecha_consulta": _s(),
})

CAPA = _obj({"id": _s(), "titulo": _s(), "geojson": {"type": "object", "description": "FeatureCollection."},
             "fuente": _s(), "fecha": _s()}, descripcion="Capa del mapa, con su fuente y fecha.")

PROYECTOS = _obj({
    "lente": LENTE, "precarga": _s("Comuna precargada usada, si hubo."), "lat": _n(), "lon": _n(), "radio_m": _i(),
    "fecha": _s(),
    "resumen": _obj({k: _i() for k in ("aprobado", "en_tramite", "en_construccion", "sancionado", "fiscalizado",
                                       "otros_estados", "sin_ubicacion_precisa")}),
    "proyectos": _lista(_ref("Proyecto")), "capas": _lista(_ref("Capa")),
    "no_sabemos": _lista({"type": "object"}, "Lo que falta, con la solicitud de transparencia sugerida."),
})

INDICADORES = _obj({
    "lente": LENTE, "zona": _s(), "precarga": _s(),
    "tablero": _lista(_obj({
        "dimension": _s("Aire, Agua, Verde y ecosistema, Servicios, Seguridad, Conectividad, Ruido y luz, …"),
        "nombre": _s(), "indicador": _s(), "valor": _s("«Sin dato» si falta: nunca «no hay»."), "certeza": CERTEZA,
        "estandar": _s("La norma o referencia con que se compara."), "fuente": _s(), "url": _s(), "fecha": _s(),
        "responsable": _s(), "nota": _s(),
        "solicitud": {"type": ["object", "null"], "description": "Solicitud de transparencia sugerida si falta."}})),
    "escenarios": _lista(_obj({
        "indicador": _s(), "unidad": _s(), "hoy": _n(), "con_aprobados": _n("Si se construye lo aprobado."),
        "con_en_tramite": _n("Si además se aprueba lo que está en trámite."), "estandar": _s(), "fuente": _s(),
        "url": _s(), "fecha": _s(), "certeza": CERTEZA, "nota": _s()})),
})

FISCALIZACION = _obj({
    "encontrado": {"type": "boolean"}, "precarga": _s(), "proyecto": _s(), "titular": _s(), "id": _s(),
    "unidad_sma": _obj({"id": _s(), "nombre": _s(), "categoria": _s(), "subcategoria": _s(), "link": _s(),
                        "lat": _n(), "lon": _n()}),
    "compromiso_rca": _lista(_obj({"descripcion": _s(), "detalle": _s(), "url": _s(), "id_seia": _s()}),
                             "Lo que prometió (RCA). El detalle está en el PDF enlazado."),
    "fiscalizaciones": _obj({"total": _i(), "por_anio": {"type": "object"}, "ultimas": _lista({"type": "object"})}),
    "sanciones": _lista(_obj({"expediente": _s(), "tipo": _s(), "estado": _s(), "inicio": _s(), "termino": _s(),
                              "pdc": _s("Programa de cumplimiento."), "multa_uta": {"type": ["number", "null"]},
                              "url": _s(), "sancion": {"type": "boolean"}})),
    "multa_total_uta": _n(), "fuentes": _lista(_ref("Fuente")), "fecha": _s(),
}, descripcion="Promesa (RCA del SEIA) frente a historial (fiscalizaciones y sanciones de la SMA).")

RESPUESTA_AGENTE = _obj({
    "respuesta": _s("Texto en simple (Markdown). Cada cifra fue comparada con los datos antes de mostrarse."),
    "citas": _lista(_obj({"norma": _s(), "articulo": _s(), "texto": _s("Literal, verificado contra la fuente."),
                          "url": _s(), "oficial": {"type": "boolean"}, "fecha": _s()})),
    "advertencias": _lista(_s()), "fuentes": _lista(_ref("Fuente")),
    "lente": LENTE, "mapa": _obj({"centro": _lista(_n()), "zoom": _i(), "capas": _lista(_ref("Capa"))}),
    "ficha": {"type": "object", "description": "Los datos por capa (norma, construcción, entorno, alertas, "
                                               "conectividad), cada uno con fuente, fecha y certeza."},
    "tablero": INDICADORES["properties"]["tablero"], "escenarios": INDICADORES["properties"]["escenarios"],
    "promesa_vs_historial": _lista({"type": "object"}, "Proyectos cercanos con su RCA frente a la fiscalización."),
    "no_sabemos": _lista({"type": "object"}, "Lo que no se pudo saber y la solicitud de transparencia para pedirlo."),
    "acciones": _lista({"type": "object"}, "Qué puede hacer la persona."),
    "aclaracion": {"type": ["object", "null"], "description": "Si falta el lugar o el perfil, qué preguntar."},
})

SALUD = _obj({
    "ok": {"type": "boolean"}, "ia": {"type": "boolean", "description": "Hay MISTRAL_API_KEY."},
    "firecrawl": {"type": "boolean"},
    "noticias": {"type": "boolean", "description": "Se buscan noticias de los diarios (Firecrawl). En el sitio público, solo con ZONA_PUBLICO_NOTICIAS=1 y mientras quede cupo del día."},
    "globo": _s("google3d · ion · osm"), "voz": {"type": "boolean"},
    "narrar": {"type": "boolean"},
    "donar": {"type": "string", "description": "El enlace para donar (BARRIOSCOPIO_DONAR_URL), o vacío."},
    "narrar_solo": {"type": "boolean", "description": "El reporte se lee en voz alta solo, sin tocar «Escuchar». En el sitio público, no: cada lectura gasta el cupo de voz."},
    "modelo": _s(), "modelo_rapido": _s(),
    "tipos": {"type": "object", "description": "Tipos de consulta que entiende el agente."},
    "perfiles": {"type": "object"}, "lentes": {"type": "object"},
    "precargas": {"type": "object", "description": "slug ▶ {comuna, centroide, lente, generado}: las comunas con "
                                                   "datos completos."},
    "estados": {"type": "object"}, "ejemplos": _lista({"type": "object"}),
})

HALLAZGO = _obj({
    "tipo": _s(), "etiqueta": _s(), "icono": _s(), "descripcion": _s(), "aviso": _s(), "lugar": _s(),
    "accion": _obj({"titulo": _s(), "destinatario": _s("Organismo."), "canal": _s(), "url": _s(),
                    "borrador": _s("Texto listo para enviar, sin datos personales.")}),
    "guardado": _s("Id del reporte anónimo, si se pidió guardar."), "error_guardar": _s(),
})

ESQUEMAS = {"Fuente": FUENTE, "Proyecto": PROYECTO, "Capa": CAPA, "Error": ERROR}

# ---------- rutas ----------

# ---------- la bitácora de consultas (hif/consultas.py, hif/zona/api_consultas.py) ----------
_ID_CONSULTA = {"name": "id", "in": "path", "required": True, "schema": _s(), "description": "Id de la consulta: "
                "el que trajo la respuesta de la investigación en la cabecera X-Solicitud-Id.",
                "example": "20261208-031522.123-a1b2c3"}
_FILTROS_CONSULTAS = [
    _q("q", _s(), "Palabras en la pregunta, el lugar, la comuna, el tipo o la respuesta (sin tildes ni mayúsculas)."),
    _q("estado", _s(enum=["en_curso", "respondida", "sin_respuesta", "aclaracion", "fuera_de_alcance", "error",
                          "cortada"]), "Cómo terminó."),
    _q("canal", _s(enum=["web", "api_v1", "mcp", "codigo"]), "Por dónde entró."),
    _q("origen", _s(enum=["pantalla", "agente", "enlace", "demo"]), "En la web: escrita en pantalla, pedida a AnIA o "
       "desde un enlace."),
    _q("tipo", _s(), "Tipo de consulta (ver /api/salud → tipos)."),
    _q("comuna", _s(), "Comuna donde quedó ubicado el lugar.", ejemplo="Las Condes"),
    _q("lente", _s(), "ciudad, industria o mar."),
    _q("sesion", _s(), "La sesión del navegador (cabecera X-Sesion): las consultas de una misma persona."),
    _q("visitante", _s(), "El seudónimo de quien preguntó (nunca la IP)."),
    _q("huella", _s(), "Las consultas con la misma pregunta escrita distinto."),
    _q("desde", _s(format="date-time"), "Desde esta fecha (ISO, UTC)."),
    _q("hasta", _s(format="date-time"), "Hasta esta fecha, sin incluirla."),
    _q("valorada", _s(enum=["util", "no_util"]), "Solo las que alguien marcó como útiles o no."),
]
_FILA_CONSULTA = _obj({"id": _s(), "inicio": _s(format="date-time"), "estado": _s(), "canal": _s(), "origen": _s(),
                       "pregunta": _s(), "lugar_pedido": _s(), "comuna": _s(), "tipo": _s(), "perfil": _s(),
                       "lente": _s(), "respuesta": _s(), "con_respuesta": _i(), "segundos": _n(), "fuentes_ok": _i(),
                       "fuentes_error": _i(), "sesion": _s(), "visitante": _s()})
BITACORA: dict[str, dict[str, Any]] = {
    "/api/consultas": {"get": _op(
        "Bitácora", "Buscar consultas",
        "Las consultas que se le han hecho al sistema, las más nuevas primero, con filtros y búsqueda por palabras. "
        "Pagina con `antes` = el `siguiente` de la respuesta anterior.",
        _json(_obj({"consultas": _lista(_FILA_CONSULTA), "siguiente": _s("Id para pedir la página siguiente")})),
        errores=(403,), parametros=[*_FILTROS_CONSULTAS, _q("limite", _i(), "Hasta 500.", ejemplo=50),
                                    _q("antes", _s(), "Paginación: las anteriores a este id.")])},
    "/api/consultas/resumen": {"get": _op(
        "Bitácora", "Qué pregunta la gente y qué no sabemos responder",
        "De los últimos `dias` días: totales (consultas, personas, tasa de respuesta, segundos mediana y p90, "
        "tokens), por día, estado, tipo, canal, origen y comuna; las preguntas frecuentes; las que nunca se "
        "respondieron (lo que hay que construir); cada fuente con su tasa de error; las valoraciones y la latencia "
        "de cada ruta.",
        _json(_obj({"totales": _obj({}), "frecuentes": _lista(_obj({})), "sin_respuesta": _lista(_obj({})),
                    "fuentes": _lista(_obj({})), "valoraciones": _obj({}), "rutas": _lista(_obj({}))})),
        errores=(403,), parametros=[_q("dias", _i(), "Ventana en días.", ejemplo=30)])},
    "/api/consultas/exportar": {"get": _op(
        "Bitácora", "Exportar consultas (JSON Lines o CSV)",
        "Todas las que calzan con los filtros, en orden, para una planilla o para evaluar el sistema.",
        {"description": "Un archivo", "content": {"application/x-ndjson": {"schema": _s()},
                                                  "text/csv": {"schema": _s()}}},
        errores=(403,), parametros=[*_FILTROS_CONSULTAS, _q("formato", _s(enum=["jsonl", "csv"]), "Formato.")])},
    "/api/consultas/{id}": {"get": _op(
        "Bitácora", "Una consulta, con su trazabilidad",
        "Lo que se pidió, lo que entendió el motor, lo que respondió, cada fuente con su estado y sus milisegundos, "
        "las valoraciones, el request que la trajo y cuántas veces se hizo la misma pregunta. Con `traza=1`, cada "
        "evento que vio la pantalla, en orden.",
        _json(_obj({"id": _s(), "estado": _s(), "pregunta": _s(), "respuesta": _s(), "fuentes": _lista(_obj({})),
                    "valoraciones": _lista(_obj({})), "traza": _lista(_obj({}))})),
        errores=(403, 404), parametros=[_ID_CONSULTA, _q("traza", _s(enum=["1", "0"]), "Incluir la traza.")])},
    "/api/consultas/{id}/valoracion": {"post": _op(
        "Bitácora", "¿Te sirvió esta respuesta?",
        "Quien hizo la consulta dice si le sirvió y, si quiere, qué le faltó. Sin RUT, correos, teléfonos ni nombres "
        "(se quitan antes de guardar). En el sitio público se guarda solo el sí o el no.",
        _json(_obj({"ok": {"type": "boolean"}, "comentario_guardado": {"type": "boolean"}})),
        errores=(400, 404, 429), parametros=[_ID_CONSULTA],
        cuerpo=_cuerpo(_obj({"util": {"type": "boolean"}, "comentario": _s(maxLength=600)}, ["util"]),
                       {"util": False, "comentario": "No dijo a qué hora pasa el camión"}))},
    "/api/solicitudes": {"get": _op(
        "Bitácora", "Cada request a la API",
        "Ruta, método, código, milisegundos, bytes, canal, seudónimo de quien llamó y versión del código. Los más "
        "nuevos primero.",
        _json(_obj({"solicitudes": _lista(_obj({}))})), errores=(403,),
        parametros=[_q("ruta", _s(), "Prefijo de la ruta.", ejemplo="/api/investigar"),
                    _q("estado", _i(), "Código HTTP."), _q("visitante", _s(), "Seudónimo."),
                    _q("desde", _s(format="date-time"), "Desde (ISO, UTC)."), _q("limite", _i(), "Hasta 1000.")])},
}


PATHS: dict[str, dict[str, Any]] = {
    "/api/preguntar": {"post": _op(
        "Agente", "Investigar un lugar (respuesta completa)",
        "La investigación entera en una respuesta: clasifica la pregunta, recolecta de las fuentes públicas y de lo "
        "precargado, arma la ficha y la explica en simple. Antes de responder, el código compara cada cifra y cita "
        "con los datos; lo que no calza se quita. Tarda de 10 a 60 s.",
        _json(RESPUESTA_AGENTE), gasto="mistral, firecrawl", mcp="investigar_zona", errores=(400, 500),
        cuerpo=_cuerpo(_obj({"pregunta": _s(maxLength=500), "lugar": _s("Dirección, comuna o referencia "
                                                                         "(«cerca del metro Pajaritos»).",
                                                                         maxLength=200),
                             "perfil": _s("vecino · municipio · profesional (o busco_vivir, vivo_aqui, "
                                          "trabajo_aqui, construyo)."),
                             "lente": LENTE}, ["pregunta"]),
                       {"pregunta": "¿Qué proyectos industriales vienen y qué han cumplido los que ya están?",
                        "lugar": "Mejillones", "perfil": "vecino", "lente": "industria"}))},
    "/api/investigar": {"post": _op(
        "Agente", "Investigar un lugar (eventos en vivo)",
        "Lo mismo que `/api/preguntar`, pero responde **NDJSON**: un evento JSON por línea a medida que avanza "
        "(`etapa`, `clasificacion`, `aclaracion`, `dato`, `explicacion`, `fin`, `error`…). Es lo que usa el globo "
        "para mostrar el avance.",
        {"description": "Eventos, uno por línea.",
         "content": {"application/x-ndjson": {"schema": _obj({"evento": _s()}, ["evento"])}}},
        gasto="mistral, firecrawl",
        cuerpo=_cuerpo(_obj({"pregunta": _s(maxLength=500), "lugar": _s(maxLength=200), "perfil": _s(),
                             "lente": LENTE}, ["pregunta"]),
                       {"pregunta": "¿Qué van a construir cerca de mi casa?", "lugar": "Buin"}))},
    "/api/herramientas/proyectos": {"get": _op(
        "Herramientas", "Proyectos cerca de un punto",
        "Proyectos, concesiones y permisos cerca de un punto, cada uno con su estado (aprobado, en trámite, en "
        "construcción, sancionado, fiscalizado). Junta SEIA, SMA, SUBPESCA y MMA precargados y, en la lente ciudad, "
        "permisos de edificación del INE en vivo. Lo de ubicación aproximada (≈) se cuenta pero no se filtra por "
        "radio.",
        _json(PROYECTOS), mcp="buscar_proyectos",
        parametros=[_q("lente", LENTE, "Lente.", ejemplo="industria"), LAT, LON, RADIO, ZONA])},
    "/api/herramientas/indicadores": {"get": _op(
        "Herramientas", "Tablero de calidad de vida y escenarios",
        "El tablero de una comuna por dimensión, cada valor con su estándar, fuente y fecha, y los escenarios: hoy, "
        "con lo aprobado y con lo que está en trámite. Lo que falta dice «Sin dato» con la solicitud de "
        "transparencia sugerida.",
        _json(INDICADORES), mcp="indicadores",
        parametros=[_q("lente", LENTE, "Lente.", ejemplo="industria"), ZONA, LAT, LON], errores=())},
    "/api/herramientas/fiscalizacion": {"get": _op(
        "Herramientas", "Promesa vs. historial de un proyecto",
        "Lo que un proyecto prometió en su RCA frente a lo que encontró la SMA: fiscalizaciones por año, "
        "procedimientos sancionatorios, multas y programas de cumplimiento.",
        _json(FISCALIZACION), mcp="fiscalizacion",
        parametros=[_q("proyecto", _s(), "Id SEIA (`seia:891`), id SMA (`sma:10522`) o parte del nombre.", True,
                       "seia:891"), ZONA])},
    "/api/herramientas/afectacion": {"get": _op(
        "Herramientas", "Afectación: qué se respira y hacia dónde lo lleva el viento",
        "Las fuentes de emisión cercanas (hoy, aprobadas, en trámite) con su contaminante e intensidad, el viento "
        "por hora y lo que miden las estaciones SINCA. Es un modelo indicativo, no una medición.",
        _json(_obj({"lente": LENTE, "precarga": _s(), "lat": _n(), "lon": _n(), "radio_m": _i(), "fecha": _s(),
                    "fuentes": _lista({"type": "object"}, "Fuentes de emisión con contaminante, altura, "
                                                          "intensidad, escenario y certeza."),
                    "conteo": _obj({"hoy": _i(), "aprobado": _i(), "en_tramite": _i()}),
                    "sin_ubicacion": _obj({"hoy": _i(), "aprobado": _i(), "en_tramite": _i()}),
                    "viento": {"type": ["object", "null"], "description": "Viento por hora (solo si hay fuentes)."},
                    "aire": {"type": "object", "description": "Estaciones SINCA y lo que miden."},
                    "nota": _s()})),
        mcp="afectacion",
        parametros=[_q("lente", LENTE, "Lente (por defecto industria).", ejemplo="industria"), LAT, LON, RADIO,
                    ZONA])},
    "/api/herramientas/imagen_satelital": {"get": _op(
        "Herramientas", "Imagen satelital antes y después",
        "Sentinel-2 antes y después del sitio de un proyecto, con un índice de cambio. **Inferencia satelital, "
        "indicativa (≈)**: nunca es prueba de avance ni de incumplimiento. Cada escena trae fecha, % de nubes y su "
        "URL STAC para revisarla.",
        _json({"type": "object"}), mcp="imagen_satelital",
        parametros=[_q("proyecto", _s(), "Id SEIA, nombre del proyecto o lugar.", ejemplo="seia:2131976603"),
                    _q("zona", _s(), "Comuna precargada, si no hay proyecto.", ejemplo="Calbuco")])},
    "/api/herramientas/reportes": {"get": _op(
        "Herramientas", "Reportes de vecinos (no verificados)",
        "Lo que contaron vecinos por voz o texto: tema, gravedad, fecha y un punto aproximado (~100 m en ciudad, "
        "~500 m en industria y mar). Anónimos (sin nombres, RUT, correos ni teléfonos), se guardan 90 días y **no "
        "están verificados**.",
        _json(_obj({"total": _i(), "reportes": _lista({"type": "object"}), "resumen": {"type": "object"},
                    "capa": _ref("Capa")})), mcp="reportes_vecinos",
        parametros=[_q("lente", LENTE, "Lente."), LAT, LON, _q("radio", _n(), "Radio en metros (por defecto "
                                                                                 "1000)."),
                    ZONA, _q("proyecto", _s(), "Id de un proyecto de `/api/herramientas/proyectos`.")])},
    "/api/comunas": {"get": _op(
        "Comunas y métricas", "Comunas comparadas",
        "El índice comparativo de las 346 comunas (Censo 2024, CEAD, RETC, SINIM, MINSAL, MINEDUC), validado contra "
        "el ICVU 2025, sobre los límites oficiales: puntaje 0–100, ranking y percentil por dimensión. Devuelve "
        "GeoJSON para pintar el mapa y `contornos`, el borde exterior de la región (vacío en todo Chile).",
        _json(_obj({"disponible": {"type": "boolean"}, "region": _s(), "region_nombre": _s(),
                    "regiones": _lista(_obj({"cut_reg": _s(), "region": _s()})),
                    "indicadores": _lista(_obj({"id": _s(), "tipo": _s(), "nombre": _s(), "unidad": _s(),
                                                "fuente": _s(), "url": _s(), "fecha": _s()})),
                    "generado": _s(), "nota": _s(), "limites": _ref("Fuente"),
                    "geojson": {"type": "object"}})),
        mcp="comparar_comunas", errores=(),
        parametros=[_q("comuna", _s(), "Una comuna (devuelve su región).", ejemplo="Mejillones"),
                    _q("region", _s(), "Código CUT de región (`02`) o `todas`.")])},
    "/api/clima": {"get": _op(
        "Comunas y métricas", "Pronóstico del tiempo por comuna",
        "Pronóstico diario de 7 días (lluvia, temperatura, ráfagas, nieve, UV y estado del cielo) en el lugar poblado "
        "principal de cada comuna, de Open-Meteo (CC BY 4.0). Caché de 3 horas; sin red devuelve el último guardado "
        "con `desactualizado: true`. Es lo que pinta el filtro «Clima» del globo.",
        _json(_obj({"disponible": {"type": "boolean"}, "generado": _s(), "fechas": _lista(_s()),
                    "desactualizado": {"type": "boolean"}, "aviso": _s(),
                    "variables": _lista(_obj({"id": _s(), "nombre": _s(), "unidad": _s(),
                                              "cortes": _lista(_n()), "escala": _s()})),
                    "fuente": _s(), "url": _s(), "licencia": _s(), "nota": _s(),
                    "comunas": {"type": "object", "description": "Por CUT: comuna, lat, lon, origen, cielo y una "
                                                                 "lista de 7 valores por variable."}})),
        errores=())},
    "/api/cuadra": {"get": _op(
        "Herramientas", "Tu cuadra: lo que hay alrededor de un punto",
        "Un punto exacto del mapa en vez de toda la comuna. Suma las manzanas del Censo 2024 (INE) cuyo centro cae "
        "dentro del radio (personas, viviendas, hogares, edades y cómo van a trabajar) y cuenta, de lo precargado, "
        "los proyectos del SEIA y la SMA con coordenadas propias, la salud, Carabineros y las plazas. Suma las "
        "personas inscritas en el consultorio a cuyo territorio pertenece el punto (MINSAL) y las vacantes que "
        "ofrecieron los colegios con aporte del Estado a menos de 1 km (MINEDUC, Sistema de Admisión Escolar). Las "
        "manzanas y el consultorio se consultan en vivo, sin llave, y quedan en caché. Si el INE no responde, la "
        "población va como `sin_dato`. La fila `censos` compara las personas y viviendas del radio con las del Censo "
        "2017 (sus manzanas urbanas, del mismo servicio del INE), y `proyectos_por_anio` cuenta los proyectos del "
        "radio por año en que ingresaron.",
        _json(_obj({"punto": _obj({"lat": _n(), "lon": _n()}), "radio_m": _i(),
                    "comuna": {"type": ["object", "null"], "description": "cut, comuna y región del punto."},
                    "poblacion": _obj({"certeza": CERTEZA, "totales": {"type": ["object", "null"]}, "motivo": _s()}),
                    "datos": _lista(_obj({"clave": _s(), "etiqueta": _s(), "valor": _s(), "detalle": _s(),
                                          "certeza": CERTEZA, "fuente": _s(), "url": _s(), "fecha": _s(), "nota": _s()}),
                                    "Cada cifra, lista para mostrar, con su fuente."),
                    "proyectos": _obj({"total": _i(), "por_estado": {"type": "object"},
                                       "por_anio": {"type": "object", "description": "Año en que ingresaron ▶ cuántos."},
                                       "sin_fecha": _i(), "lista": _lista({"type": "object"})}),
                    "puntos": _lista({"type": "object"}, "Los servicios más cercanos, para marcarlos en el mapa."),
                    "manzanas": {"type": "object", "description": "FeatureCollection con las manzanas y sus personas."},
                    "aviso": _s()})),
        parametros=[_q("lat", _n(), "Latitud (WGS84).", True, ejemplo=-33.452),
                    _q("lon", _n(), "Longitud (WGS84).", True, ejemplo=-70.683),
                    _q("radio", _i(), "Radio en metros, de 100 a 1.500. Por defecto, 500.", ejemplo=500)],
        mcp="tu_cuadra")},
    "/api/cuadra/edificios": {"get": _op(
        "Herramientas", "Edificios alrededor de un punto",
        "La planta de cada edificio de OpenStreetMap (ODbL) dentro del radio, con sus pisos o su altura cuando están "
        "anotados, para dibujarlos en 3D. La mayoría de los edificios de Chile no trae altura: aquí van sin ella. "
        "Para estimarla desde satélite, `GET /api/cuadra/alturas`; para la altura que permite el plan regulador, "
        "`GET /api/cuadra/norma`.",
        _json(_obj({"total": _i(), "con_altura": _i(), "mas_alto": {"type": ["object", "null"]},
                    "altura_piso_m": _n("Metros por piso que se suponen cuando solo se sabe el número de pisos."),
                    "geojson": {"type": "object", "description": "FeatureCollection de polígonos."},
                    "fuente": _s(), "url": _s(), "licencia": _s(), "certeza": CERTEZA, "nota": _s()})),
        errores=(400, 502),
        parametros=[_q("lat", _n(), "Latitud (WGS84).", True, ejemplo=-33.452),
                    _q("lon", _n(), "Longitud (WGS84).", True, ejemplo=-70.683),
                    _q("radio", _i(), "Radio en metros, de 100 a 600. Por defecto, 300.", ejemplo=300)])},
    "/api/cuadra/alturas": {"get": _op(
        "Herramientas", "Altura estimada y año en que aparece cada edificio",
        "Para los edificios de OpenStreetMap del radio: la altura estimada en 2023 y, si en 2016 no estaba o era mucho "
        "más bajo, desde qué año se ve. Sale de Open Buildings 2.5D Temporal de Google Research (CC BY 4.0), que "
        "estima presencia y altura desde imágenes Sentinel-2 para cada año de 2016 a 2023. **Es una estimación de un "
        "modelo, no una medición**: en la prueba contra pisos anotados, la mitad quedó a menos de 4 m. Si el servidor "
        "no tiene instalado el lector de imágenes (extra `cielo`), responde `disponible: false`.",
        _json(_obj({"disponible": {"type": "boolean"}, "anio": _i(), "total": _i(), "con_estimacion": _i(), "nuevos": _i(),
                    "estimadas": {"type": "object", "description": "Por id del edificio: altura_m, pisos, desde (año) y "
                                                                   "cambio (`nuevo` o `crecio`)."},
                    "fuente": _s(), "licencia": _s(), "url": _s(), "certeza": CERTEZA, "nota": _s()})),
        errores=(400, 502),
        parametros=[_q("lat", _n(), "Latitud (WGS84).", True, ejemplo=-33.452),
                    _q("lon", _n(), "Longitud (WGS84).", True, ejemplo=-70.683),
                    _q("radio", _i(), "Radio en metros, de 100 a 600. Por defecto, 300.", ejemplo=300)])},
    "/api/cuadra/norma": {"get": _op(
        "Herramientas", "Altura que permite el plan regulador en un punto",
        "La zona del plan regulador comunal en el punto (GeoIDE, MINVU). Donde el MINVU publica las normas por zona "
        "(las comunas que han actualizado su plan desde 2025), entrega la **altura máxima de edificación**, la "
        "constructibilidad y la densidad, y los polígonos de las zonas del radio con su altura. Donde no, va como "
        "`sin_dato` con la zona, el decreto que aprobó el plan y su enlace en Ley Chile (buscado por número y fecha): "
        "no se lee de ordenanzas antiguas, porque han sido modificadas. Siempre se confirma con el Certificado de "
        "Informaciones Previas de la Dirección de Obras.",
        _json(_obj({"certeza": CERTEZA, "zona": {"type": ["object", "null"]}, "decreto": {"type": ["object", "null"]},
                    "datos": _lista({"type": "object"}, "La fila lista para mostrar, con su fuente."),
                    "zonas": {"type": ["object", "null"], "description": "FeatureCollection de las zonas con altura "
                                                                         "máxima (`altura_max_m`), si está publicada."},
                    "aviso": _s()})),
        errores=(400, 502),
        parametros=[_q("lat", _n(), "Latitud (WGS84).", True, ejemplo=-33.398),
                    _q("lon", _n(), "Longitud (WGS84).", True, ejemplo=-71.693),
                    _q("radio", _i(), "Radio en metros para los polígonos de las zonas. Por defecto, 300.", ejemplo=300)])},
    "/api/cuadra/simular": {"post": _op(
        "Herramientas", "Simular un edificio en un punto",
        "Qué le cambia al barrio un edificio de esos pisos y esas viviendas: la sombra el 21 de junio (cada 30 "
        "minutos, con el sol a más de 10°), a cuántas personas les quita una hora o más de sol, cuánta gente "
        "llegaría, cómo se movería, cuántos m² de plaza quedarían por persona, cuánto crecería la lista de inscritos "
        "del consultorio, las vacantes de los colegios cercanos y, donde está publicada, si supera la altura que "
        "permite el plan regulador. Es una **simulación** (≈) con lo que "
        "la persona escribe y con las manzanas del Censo 2024: cada frase dice cómo se calculó. No es un dato del "
        "proyecto ni reemplaza su estudio de sombras o de impacto vial.",
        _json(_obj({"entrada": {"type": "object"}, "certeza": CERTEZA,
                    "frases": _lista(_obj({"clave": _s(), "texto": _s(), "certeza": CERTEZA, "como": _s("Cómo se calculó."),
                                           "fuente": _s(), "url": _s()})),
                    "sombra": {"type": "object", "description": "Un polígono por cada media hora, el área y las "
                                                                "personas con 1 hora o más de sombra, y los supuestos."},
                    "gente": {"type": "object"}, "manzanas": {"type": "object"},
                    "no_sabemos": _lista(_s()), "aviso": _s()})),
        cuerpo=_cuerpo(_obj({"lat": _n(), "lon": _n(), "pisos": _i("De 1 a 80. Por defecto, 20."),
                             "viviendas": _i("De 0 a 5.000. Por defecto, 200."),
                             "frente_m": _n("Ancho de la planta, de este a oeste. Por defecto, 30."),
                             "fondo_m": _n("Largo de la planta, de norte a sur. Por defecto, 30."),
                             "altura_m": _n("Altura real, si se conoce. Si falta: pisos × 2,7 m."),
                             "giro": _n("Grados que la planta está girada en el sentido del reloj."),
                             "radio": _i("Radio en metros para contar a los vecinos. Por defecto, 500.")}, ["lat", "lon"]),
                       {"lat": -33.452, "lon": -70.683, "pisos": 20, "viviendas": 300}),
        mcp="simular_edificio")},
    "/api/cuadra/interpretar": {"post": _op(
        "Acción", "Interpretar lo encontrado en un punto y canalizarlo",
        "De los datos a la acción. Con lo recolectado en «Tu cuadra» (y la simulación, si viene), entrega: "
        "**señales** (lo que conviene mirar: proyectos en evaluación donde todavía se puede opinar, instalaciones con "
        "sanción de la SMA, un edificio que supera la altura que permite el plan, poca plaza por persona), sacadas con "
        "reglas en código y cada una con su fuente; **pasos** con el organismo, el canal, el plazo y el borrador "
        "(denuncia, observación ciudadana o solicitud de transparencia); y una **interpretación** en simple. La "
        "interpretación la escribe Mistral si está disponible, y el código revisa que cada cifra esté en los datos; si "
        "no, se arma con una plantilla (`con_ia: false`). No decide si algo es ilegal y nunca envía nada por la persona.",
        _json(_obj({"comuna": _s(), "radio_m": _i(),
                    "interpretacion": _obj({"texto": _s(), "con_ia": {"type": "boolean"}, "motivo": _s()}),
                    "senales": _lista(_obj({"clave": _s(), "gravedad": _s("alta · media · info"), "titulo": _s(),
                                            "texto": _s(), "certeza": CERTEZA, "fuente": _s(), "url": _s()})),
                    "plan": _obj({"pasos": _lista({"type": "object"}, "Como en `POST /api/actuar`: título, "
                                                                      "destinatario, canal, plazo y borrador."),
                                  "emergencias": _lista({"type": "object"}), "aviso": _s()}),
                    "con_accion": _i("Cuántos de los pasos salen de una señal (los demás son generales)."),
                    "aviso": _s()})),
        gasto="mistral",
        cuerpo=_cuerpo(_obj({"lat": _n(), "lon": _n(), "radio": _i(),
                             "simulacion": {"type": "object", "description": "pisos, viviendas, frente_m, fondo_m y "
                                                                             "altura_m, como en `/api/cuadra/simular`."},
                             "permiso": _s("El permiso de edificación del INE del que viene la simulación, si viene "
                                           "de uno: habilita los pasos ante la Dirección de Obras.")}, ["lat", "lon"]),
                       {"lat": -33.398, "lon": -71.693, "radio": 300, "simulacion": {"pisos": 8, "viviendas": 60},
                        "permiso": "2023 · Edificio · 60 unidades · 8 pisos"}),
        mcp="interpretar_cuadra")},
    "/api/proyecto/expediente": {"get": _op(
        "Herramientas", "El expediente de un proyecto del SEIA, de lo ya guardado",
        "Lo que el almacén local tiene de un proyecto: su estado, la inversión, de qué se trata, cuántos documentos "
        "tiene el expediente, los últimos y los que entraron desde la lectura anterior. No sale a la red ni gasta: lee "
        "lo que dejó `scripts/leer_seia.py`. Responde `disponible: false` con su `motivo` si el proyecto todavía no se "
        "ha leído o si es el sitio público, donde el almacén no se consulta.",
        _json(_obj({"disponible": {"type": "boolean"}, "id": _s(), "motivo": _s(), "url": _s(), "fuente": _s(),
                    "certeza": CERTEZA, "leido": _s("Cuándo se leyó del SEIA (ISO 8601, UTC)."), "estado": _s(),
                    "inversion": _s(), "presentacion": _s(), "descripcion": _s(),
                    "documentos": {"type": "object", "description": "`total`, `primero` y `ultimos` (fecha, documento, "
                                                                    "de, url). Quien remite va con su nombre solo si "
                                                                    "es un organismo o una empresa."},
                    "novedades": {"type": "object", "description": "Los documentos que entraron entre las dos últimas "
                                                                   "lecturas (`desde`, `hasta`, `documentos`)."}})),
        parametros=[_q("id", _s(), "El id del proyecto en el SEIA, con o sin el prefijo `seia:`.", True,
                       ejemplo="seia:2168781721")])},
    "/api/metricas": {"get": _op(
        "Comunas y métricas", "Inventario de lo precargado",
        "Todo lo que hay listo, sin red: por comuna (población, proyectos SEIA por estado, unidades SMA, "
        "sancionatorios, fiscalizaciones, multas, derechos de agua, conteo de certezas), las fuentes con su número "
        "de registros, los canales de acción con plazo y fundamento legal, y las pruebas del código.",
        _json(_obj({"generado": _s(), "grupos": _lista(_s()), "lentes": _lista({"type": "object"}),
                    "fuentes": _lista({"type": "object"}), "canales": _lista({"type": "object"}),
                    "vecinos": {"type": "object"}, "comunas_con_indice": _i(), "indice_fuentes": _i(),
                    "pruebas": {"type": ["object", "null"]}})), mcp="inventario", errores=())},
    "/api/hallazgo": {"post": _op(
        "Acción", "Registrar un hallazgo y saber a quién acudir",
        "Lo que la persona declara (agua turbia, ruido de noche, una obra sin letrero) ▶ el organismo competente, el "
        "canal y un borrador listo. Si `guardar` es true, además queda como reporte anónimo en el mapa.",
        _json(HALLAZGO), mcp="reclamar",
        cuerpo=_cuerpo(_obj({"tipo": _s("agua, aire, ruido, obra, basura, otro…"), "descripcion": _s(),
                             "lugar": _s(maxLength=200), "guardar": {"type": "boolean", "default": False},
                             "lat": _n(), "lon": _n()}, ["descripcion"]),
                       {"tipo": "agua", "descripcion": "Sale agua turbia de la llave desde el lunes",
                        "lugar": "Mejillones"}))},
    "/api/actuar": {"post": _op(
        "Acción", "Plan de acción del reporte («Toma acción»)",
        "Desde lo encontrado en un reporte, los pasos posibles: ante quién (SMA, municipio, Transparencia, "
        "Contraloría…), por qué canal, en qué plazo legal y con qué fundamento, con borradores. Sin datos "
        "personales: la carta se firma en el navegador.",
        _json(_obj({"pasos": _lista({"type": "object"}), "emergencias": _lista({"type": "object"}),
                    "aviso": _s()})), mcp="plan_de_accion",
        cuerpo=_cuerpo(_obj({"lugar": _obj({"comuna": _s()}),
                             "datos": _lista(_obj({"clave": _s(), "etiqueta": _s(), "valor": _s(), "fuente": _s(),
                                                   "url": _s(), "fecha": _s(), "hallazgo": {"type": "boolean"}})),
                             "proyectos": _lista(_obj({"nombre": _s(), "estado": _s(), "tipo": _s(), "url": _s(),
                                                       "titular": _s(), "multa_uta": _n(),
                                                       "procedimientos": _n()})),
                             "hallazgos": _lista(_obj({"tipo": _s(), "descripcion": _s()})),
                             "sugerido": {"type": "object"}, "acciones": _lista({"type": "object"})})))},
    "/api/comparar": {"post": _op(
        "Acción", "Reporte conjunto de 2 a 6 lugares",
        "Un resumen comparativo de lugares ya investigados, en 3 a 5 frases. Las cifras del resumen se revisan con "
        "código contra las métricas enviadas.",
        _json(_obj({"resumen": _s(), "con_ia": {"type": "boolean"}, "motivo": _s()})), gasto="mistral",
        cuerpo=_cuerpo(_obj({"lugares": _lista(_obj({"nombre": _s(), "pregunta": _s(), "respuesta": _s(),
                                                     "metricas": {"type": "object"}, "puntos": _lista(_s()),
                                                     "hallazgos": _lista(_s()), "accion": _s()}, ["nombre"]),
                                               "Entre 2 y 6 lugares.")}, ["lugares"])))},
    "/api/mensaje": {"post": _op(
        "Acción", "Mensaje anónimo a los vecinos",
        "Queda en el mapa como reporte de la capa Calle, sin RUT, correos ni teléfonos (se quitan antes de "
        "guardar). No verificado.",
        _json(_obj({"id": _s(), "texto": _s(), "verificado": {"type": "boolean", "const": False}})),
        errores=(400, 502),
        cuerpo=_cuerpo(_obj({"texto": _s(), "lat": _n(), "lon": _n(), "lugar": _s(maxLength=200)}, ["texto"])))},
    **BITACORA,
    "/api/mejoras": {
        "post": _op(
            "Acción", "Sugerir una mejora al equipo",
            "Lo que la persona escribe con `/mejoras` en el chat: no va a AnIA, queda guardado para que el equipo lo "
            "revise e implemente, con el lugar y la pregunta que estaba mirando. Sin RUT, correos, teléfonos ni "
            "nombres tras un tratamiento (se quitan antes de guardar). No se guarda la IP.",
            _json(_obj({"id": _s(), "texto": _s(), "guardada": {"type": "boolean", "const": True}})),
            cuerpo=_cuerpo(_obj({"texto": _s(maxLength=1000), "lugar": _s(maxLength=200), "pregunta": _s(maxLength=200),
                                 "pantalla": _s(maxLength=40)}, ["texto"]),
                           {"texto": "que se pueda descargar el mapa en PDF", "lugar": "Vitacura"})),
        "get": _op(
            "Acción", "Las sugerencias guardadas",
            "Para el equipo: las sugerencias de `/mejoras`, la más nueva primero. En el sitio público responde 403.",
            _json(_obj({"mejoras": _lista({"type": "object"}), "archivo": _s()})), errores=(403,))},
    "/api/salud": {"get": _op(
        "Pantalla", "Estado y catálogos",
        "Qué servicios hay (IA, Firecrawl, voz, globo), las comunas precargadas, los tipos de consulta, perfiles, "
        "lentes, estados y preguntas de ejemplo. Un agente debería leerla primero.",
        _json(SALUD), errores=())},
    "/api/mapa/config": {"get": _op(
        "Pantalla", "Proveedor del globo",
        "Solo llaves de navegador, restringidas por dominio: Google 3D si hay, si no Cesium ion, si no "
        "OpenStreetMap.",
        _json(_obj({"proveedor": _s("google3d · ion · osm"), "google_key": {"type": ["string", "null"]},
                    "cesium_token": {"type": ["string", "null"]}})), errores=())},
    "/api/voz/sesion": {"get": _op(
        "Pantalla", "Abrir la conversación por voz",
        "URL firmada para conversar con el agente de voz de ElevenLabs desde el navegador.",
        _json(_obj({"signed_url": _s()})), gasto="elevenlabs", errores=(502, 503))},
    "/api/voz/leer": {"post": _op(
        "Pantalla", "Leer el reporte en voz alta",
        "Convierte frases del reporte en audio MP3.",
        {"description": "Audio.", "content": {"audio/mpeg": {"schema": {"type": "string", "format": "binary"}}}},
        gasto="elevenlabs", errores=(400, 502, 503),
        cuerpo=_cuerpo(_obj({"frases": _lista(_obj({"tono": _s(), "texto": _s()}))}, ["frases"])))},
    "/api/indice/metodo": {"get": _op(
        "Comunas y métricas", "Cómo se calcula el índice",
        "Cada paso del índice comparativo con datos reales, la validación de cada indicador contra el ICVU 2025 y lo "
        "necesario para cambiar los pesos en el navegador (página /indice). Sin red: lee data/comunas/.",
        _json({"type": "object"}), errores=(),
        parametros=[_q("comuna", _s(), "La comuna del ejemplo (por omisión, Estación Central).", ejemplo="Calbuco")])},
    "/api/salud-datos": {"get": _op(
        "Comunas y métricas", "Salud de los datos",
        "La última medición guardada (data/salud/estado.json, hif/zona/salud_datos.py): qué sabemos de cada comuna y "
        "qué no está en línea. Sin red.",
        _json({"type": "object"}), errores=())},
    "/api/salud-datos/limites": {"get": _op(
        "Comunas y métricas", "Polígonos de las comunas",
        "Los polígonos de las 345 comunas con su código, para pintar el mapa de la salud de los datos. Sin red.",
        _json({"type": "object"}), errores=())},
    "/api/salud-datos/historial": {"get": _op(
        "Comunas y métricas", "Historial de la salud de los datos",
        "Una línea por medición (data/salud/historial.jsonl): cómo avanza lo que sabemos. Sin red.",
        _json(_obj({"mediciones": _lista({"type": "object"})})), errores=())},
    **{ruta: {
        "post": _op(
            "MCP", titulo,
            que + "\n\nJSON-RPC 2.0 del protocolo MCP, sin sesiones: `initialize`, `tools/list`, `tools/call`, "
            "`resources/templates/list`, `resources/read`… Herramientas: `comuna`, `consultar`, `proyecto`, "
            "`comparar_con`, `reclamar`, `plan_de_accion`, `inventario`, las de zona y las de ley chilena (`chile_law_*`). Plantilla de recursos: "
            "`comuna://{comuna}/{recurso}`.\n\nNo se usa desde Swagger: se conecta un cliente MCP. En claude.ai: "
            "Settings → Connectors → Add custom connector → `https://<host>/mcp`. En Claude Code: `claude mcp add "
            "--transport http lo-que-viene https://<host>/mcp`. Tope de peticiones por IP por hora "
            "(`MCP_TOPE_IP_HORA`, 300 por defecto), o el de la llave si se manda una (`Authorization: Bearer`, "
            "`X-API-Key` o `?llave=` en la URL, para los clientes que solo aceptan una dirección). Cada herramienta "
            "declara si solo lee y qué gasta (`annotations`, `_meta.costo`).",
            {"description": "Respuesta JSON-RPC (como evento SSE o JSON, según `Accept`).",
             "content": {"text/event-stream": {"schema": _s()}, "application/json": {"schema": {"type": "object"}}}},
            gasto="mistral, firecrawl, croma, claude", errores=(400,),
            cuerpo=_cuerpo(_obj({"jsonrpc": _s(const="2.0"), "id": {"type": ["integer", "string"]},
                                 "method": _s(), "params": {"type": "object"}}, ["jsonrpc", "method"]),
                           {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})),
        "get": _op("MCP", "No aplica (sin sesiones)", "El modo sin sesiones no abre un canal GET: responde 405 o 406.",
                   {"description": "No se usa."}, errores=()),
        "delete": _op("MCP", "No aplica (sin sesiones)", "Sin sesiones no hay nada que cerrar: responde 405.",
                      {"description": "No se usa."}, errores=()),
    } for ruta, titulo, que in (
        ("/mcp", "Servidor MCP (streamable HTTP): todo",
         "Las 31 herramientas: ley chilena y lugares. Para un agente que quiere una sola cosa, mejor `/mcp/ley` o "
         "`/mcp/lugares`: menos herramientas, mejor elegidas."),
        ("/mcp/ley", "Servidor MCP: solo ley chilena",
         "Las 8 herramientas de ley chilena (`chile_law_*`, `verify_citation`, `ask_chile_law`)."),
        ("/mcp/lugares", "Servidor MCP: solo lugares de Chile",
         "Las 19 herramientas de lugares (`comuna`, `consultar`, `cerca`, `tu_cuadra`, `proyecto`, `fiscalizacion`, "
         "`plan_de_accion`, `encargo`…), sin las cuatro antiguas por lente, que otra hace mejor."))},
    "/api/cielo/{lugar}/{archivo}": {"get": _op(
        "Pantalla", "Miniatura satelital",
        "Las imágenes guardadas de la capa Cielo (antes y después).",
        {"description": "Imagen.", "content": {"image/png": {"schema": {"type": "string", "format": "binary"}}}},
        errores=(404,),
        parametros=[{"name": "lugar", "in": "path", "required": True, "schema": _s(), "example": "calbuco"},
                    {"name": "archivo", "in": "path", "required": True, "schema": _s(), "example": "antes.png"}])},
}


def especificacion(servidor: str = "") -> dict[str, Any]:
    """Solo las rutas /api escritas a mano (sin las /v1, que genera FastAPI). La completa: `combinar(app)`."""
    return {
        "openapi": "3.1.0",
        "info": {"title": "Lo que viene · API", "version": VERSION, "description": DESCRIPCION,
                 "license": {"name": "Datos: los de cada fuente pública citada"}},
        "servers": [{"url": servidor or "/"}],
        "tags": TAGS,
        "paths": PATHS,
        "components": {"schemas": ESQUEMAS},
    }


def combinar(app: Any) -> dict[str, Any]:
    """La especificación de toda la API: lo que FastAPI genera de las rutas /v1 (Pydantic) más las /api de aquí."""
    from fastapi.openapi.utils import get_openapi

    generada = get_openapi(title="Lo que viene · API", version=VERSION, description=DESCRIPCION, routes=app.routes,
                           tags=TAGS)
    base = especificacion()
    base["paths"] = {**generada.get("paths", {}), **PATHS}
    comunes = generada.get("components", {}).get("schemas", {})
    choque = set(comunes) & set(ESQUEMAS)
    assert not choque, f"Esquemas con el mismo nombre en Pydantic y en openapi.py: {choque}"
    base["components"] = {"schemas": {**ESQUEMAS, **comunes}}
    seguridad = generada.get("components", {}).get("securitySchemes")
    if seguridad:  # la llave de la API (hif/llaves.py), declarada en las rutas /v1
        base["components"]["securitySchemes"] = seguridad
        from hif import llaves
        if llaves.modo() == "opcional":  # sin llave también se entra: el requisito vacío lo dice en la especificación
            for operaciones in base["paths"].values():
                for operacion in operaciones.values():
                    if isinstance(operacion, dict) and operacion.get("security"):
                        operacion["security"] = [*operacion["security"], {}]
    return base
