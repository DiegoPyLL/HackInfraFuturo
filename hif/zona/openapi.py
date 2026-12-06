"""La especificación OpenAPI 3.1 de la API del globo (`hif/zona/api.py`) y su página Swagger.

    GET /api/openapi.json   la especificación
    GET /api/docs           Swagger UI (carga swagger-ui-dist desde jsDelivr: necesita red)

Se escribe a mano, al lado de las rutas, en vez de pasar la API a FastAPI: así los handlers que usa el dashboard no
cambian. Para que no se desfase, `tests/test_openapi.py` falla si una ruta de `api.app` no está aquí (o al revés).

Cada operación lleva `x-gasto`: qué servicio pagado puede usar (ninguno, mistral, firecrawl, elevenlabs). Sirve para
decidir qué se publica abierto y qué va con llave o con tope, y le dice a un agente qué llamadas son baratas.
"""

from __future__ import annotations

from typing import Any

VERSION = "0.1.0"

DESCRIPCION = """\
**Lo que viene**: qué se construye, qué se prometió y qué se ha cumplido en un lugar de Chile, con fuente, fecha y
certeza en cada dato (✔ oficial · ≈ aproximado · ? sin confirmar).

- **Sin gasto** (`x-gasto: ninguno`): leen los datos precargados de `data/` (52 comunas, índice de las 346) o
  servicios públicos gratuitos. Responden en menos de un segundo o pocos segundos.
- **Con IA** (`x-gasto: mistral`, a veces `firecrawl`): la investigación completa clasifica la pregunta, recolecta,
  explica en simple y verifica cada cifra y cita con código antes de responder.

Las mismas herramientas están en el servidor MCP (`python -m hif.servidor_mcp`), para agentes.
Los reportes de vecinos son **anónimos y no verificados**: preséntalos como reportes, nunca como hechos."""

TAGS = [
    {"name": "Por comuna (v1)", "description": "La forma recomendada: `/v1/comunas/{comuna}/{recurso}` para leer y "
                                               "`POST /v1/comunas/{comuna}/{accion}` para actuar. Misma envoltura en "
                                               "cada respuesta: datos, fuentes, certeza, cobertura y lo que no sabemos."},
    {"name": "Proyectos (v1)", "description": "Un proyecto del SEIA o una unidad de la SMA, su fiscalización y su "
                                              "imagen satelital."},
    {"name": "Agente", "description": "La investigación completa de un lugar: pregunta en lenguaje natural ▶ "
                                      "reporte con fuentes, certezas, mapa y acciones. Usa IA."},
    {"name": "Herramientas", "description": "Las piezas que usa el agente, sueltas y sin IA: proyectos, indicadores, "
                                            "fiscalización, afectación, imagen satelital, reportes de vecinos."},
    {"name": "Comunas y métricas", "description": "Lo precargado: índice comparativo de las 346 comunas y el "
                                                  "inventario de las 52 comunas con datos completos."},
    {"name": "Acción", "description": "Del hallazgo a la acción: a quién acudir, por qué canal, en qué plazo y con "
                                      "qué borrador. Nunca se envía nada en nombre de la persona."},
    {"name": "Pantalla", "description": "Rutas que solo usa el globo (configuración, voz, imágenes)."},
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
        op["responses"][str(codigo)] = _json(ERROR, {400: "Entrada inválida", 404: "No existe",
                                                     500: "Falló la investigación",
                                                     502: "El servicio externo falló",
                                                     503: "Falta la llave del servicio"}[codigo])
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
    "firecrawl": {"type": "boolean"}, "globo": _s("google3d · ion · osm"), "voz": {"type": "boolean"},
    "narrar": {"type": "boolean"}, "modelo": _s(), "modelo_rapido": _s(),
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
        "GeoJSON para pintar el mapa.",
        _json(_obj({"disponible": {"type": "boolean"}, "region": _s(), "region_nombre": _s(),
                    "regiones": _lista(_obj({"cut_reg": _s(), "region": _s()})),
                    "indicadores": _lista(_obj({"id": _s(), "tipo": _s(), "nombre": _s(), "unidad": _s(),
                                                "fuente": _s(), "url": _s(), "fecha": _s()})),
                    "generado": _s(), "nota": _s(), "limites": _ref("Fuente"),
                    "geojson": {"type": "object"}})),
        mcp="comparar_comunas", errores=(),
        parametros=[_q("comuna", _s(), "Una comuna (devuelve su región).", ejemplo="Mejillones"),
                    _q("region", _s(), "Código CUT de región (`02`) o `todas`.")])},
    "/api/metricas": {"get": _op(
        "Comunas y métricas", "Inventario de lo precargado",
        "Todo lo que hay listo, sin red: por comuna (población, proyectos SEIA por estado, unidades SMA, "
        "sancionatorios, fiscalizaciones, multas, derechos de agua, conteo de certezas), las fuentes con su número "
        "de registros, los canales de acción con plazo y fundamento legal, y las pruebas del código.",
        _json(_obj({"generado": _s(), "grupos": _lista(_s()), "lentes": _lista({"type": "object"}),
                    "fuentes": _lista({"type": "object"}), "canales": _lista({"type": "object"}),
                    "vecinos": {"type": "object"}, "comunas_con_indice": _i(), "indice_fuentes": _i(),
                    "pruebas": {"type": ["object", "null"]}})), errores=())},
    "/api/hallazgo": {"post": _op(
        "Acción", "Registrar un hallazgo y saber a quién acudir",
        "Lo que la persona declara (agua turbia, ruido de noche, una obra sin letrero) ▶ el organismo competente, el "
        "canal y un borrador listo. Si `guardar` es true, además queda como reporte anónimo en el mapa.",
        _json(HALLAZGO),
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
                    "aviso": _s()})),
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
    "/api/cielo/{lugar}/{archivo}": {"get": _op(
        "Pantalla", "Miniatura satelital",
        "Las imágenes guardadas de la capa Cielo (antes y después).",
        {"description": "Imagen.", "content": {"image/png": {"schema": {"type": "string", "format": "binary"}}}},
        errores=(404,),
        parametros=[{"name": "lugar", "in": "path", "required": True, "schema": _s(), "example": "calbuco"},
                    {"name": "archivo", "in": "path", "required": True, "schema": _s(), "example": "antes.png"}])},
    "/api/openapi.json": {"get": _op(
        "Pantalla", "Esta especificación", "OpenAPI 3.1.", _json({"type": "object"}), errores=())},
    "/api/docs": {"get": _op(
        "Pantalla", "Swagger UI", "Esta página.",
        {"description": "HTML.", "content": {"text/html": {"schema": _s()}}}, errores=())},
}


# ---------- /v1: por comuna y recurso (hif/zona/recursos.py) ----------

def _v1() -> dict[str, dict[str, Any]]:
    from hif.zona import recursos

    catalogo = recursos.CATALOGO
    grupos: dict[str, list[str]] = {}
    for r in catalogo.values():
        grupos.setdefault(r.grupo, []).append(f"`{r.id}`")
    tabla = "\n".join(f"- **{g}**: {', '.join(ids)}" for g, ids in grupos.items())
    filtros = sorted({f for r in catalogo.values() for f in r.filtros})
    comuna = {"name": "comuna", "in": "path", "required": True, "schema": _s(), "example": "ñuñoa",
              "description": "Nombre con o sin tildes (`ñuñoa`, `Ñuñoa`, `nunoa`), slug o código CUT (`13120`)."}
    id_proyecto = {"name": "id", "in": "path", "required": True, "schema": _s(), "example": "seia:308",
                   "description": "`seia:<id>` (proyecto del SEIA) o `sma:<id>` (unidad fiscalizable)."}
    accion = lambda resumen, desc, cuerpo, respuesta, gasto="ninguno", ejemplo=None: {"post": _op(
        "Por comuna (v1)", resumen, desc, respuesta, gasto=gasto, errores=(400, 404),
        parametros=[comuna], cuerpo=_cuerpo(cuerpo, ejemplo))}
    return {
        "/v1/comunas": {"get": _op(
            "Por comuna (v1)", "Las 346 comunas",
            "Cada comuna con su slug, región y cobertura (`completa` si tiene todos los recursos, `parcial` si solo "
            "el índice). También lista los recursos y acciones que existen.",
            _json(_obj({"total": _i(), "completas": _i(), "comunas": _lista(_obj({
                "slug": _s(), "nombre": _s(), "cut": _s(), "region": _s(), "cobertura": _s(), "url": _s()})),
                "recursos": _lista(_s()), "acciones": _lista(_s())})), errores=())},
        "/v1/comunas/{comuna}": {"get": _op(
            "Por comuna (v1)", "Ficha de una comuna",
            "Población, puntaje del índice comparativo y la lista de recursos y acciones, con su URL y si hay datos. "
            "Un agente debería empezar aquí.",
            _json(_obj({"comuna": _ref("Comuna"), "cobertura": _s(), "poblacion": _n(), "indice": {"type": ["object", "null"]},
                        "recursos": _lista(_obj({"id": _s(), "grupo": _s(), "titulo": _s(), "descripcion": _s(),
                                                 "url": _s(), "disponible": {"type": "boolean"}})),
                        "acciones": _lista(_obj({"id": _s(), "url": _s(), "metodo": _s(), "descripcion": _s()})),
                        "no_sabemos": _lista(_ref("NoSabemos"))})),
            parametros=[comuna], errores=(404,))},
        "/v1/comunas/{comuna}/{recurso}": {"get": _op(
            "Por comuna (v1)", "Un recurso de la comuna",
            "Lo precargado de la comuna sobre un tema, con fuente, fecha y certeza.\n\n" + tabla +
            "\n\nPor defecto, solo lo que está dentro de la comuna (`resumen.fuera_de_la_comuna` dice cuánto hay "
            "cerca). Los titulares que no son empresa u organismo salen como «Persona natural (no se muestra)».",
            _json(_ref("Recurso")), errores=(404,),
            parametros=[comuna,
                        {"name": "recurso", "in": "path", "required": True, "example": "hospitales",
                         "schema": {"type": "string", "enum": list(catalogo)}, "description": "El tema."},
                        _q("cercanos", {"type": "boolean"}, "Incluir lo de las comunas vecinas que trae la precarga."),
                        _q("q", _s(), "Texto a buscar en nombre, tipo, unidad, titular o dirección."),
                        *[_q(f, _s(), "Filtro exacto (sin tildes ni mayúsculas). Solo en los recursos que lo "
                                      "listan en `filtros_posibles`.") for f in filtros],
                        _q("lat", _n(), "Con lon: ordena por distancia y agrega `distancia_m`."),
                        _q("lon", _n(), "Longitud."), _q("radio", _n(), "Con lat/lon: solo hasta estos metros."),
                        _q("limite", _i(), f"Máximo por página (por defecto {recursos.LIMITE_DEFECTO}, tope "
                                           f"{recursos.LIMITE_MAXIMO})."),
                        _q("desde", _i(), "Desde qué fila (paginación; ver `siguiente`)."),
                        _q("formato", _s(enum=["json", "geojson"]), "`geojson`: FeatureCollection de puntos.")])},
        "/v1/comunas/{comuna}/preguntar": accion(
            "Preguntar sobre la comuna (IA)",
            "La investigación completa, acotada a la comuna: clasifica, recolecta (también fuentes en vivo), explica "
            "en simple y verifica cada cifra y cita con código. Tarda de 10 a 60 s.",
            _obj({"pregunta": _s(maxLength=500), "lugar": _s("Dirección o referencia dentro de la comuna.",
                                                             maxLength=200),
                  "perfil": _s("vecino · municipio · profesional"), "lente": LENTE}, ["pregunta"]),
            _json(RESPUESTA_AGENTE), gasto="mistral, firecrawl",
            ejemplo={"pregunta": "¿Qué edificios vienen cerca del Estadio Nacional?", "perfil": "vecino"}),
        "/v1/comunas/{comuna}/reclamar": accion(
            "Reclamar: a quién acudir",
            "Un problema concreto ▶ el organismo competente, el canal y un borrador sin datos personales. No guarda ni "
            "envía nada.",
            _obj({"descripcion": _s(maxLength=500), "tipo": _s("agua, aire, ruido, obra, basura, otro…")},
                 ["descripcion"]),
            _json(HALLAZGO), ejemplo={"tipo": "ruido", "descripcion": "Una obra trabaja con maquinaria de noche"}),
        "/v1/comunas/{comuna}/plan-de-accion": accion(
            "Plan de acción",
            "Lo encontrado (datos, proyectos, hallazgos) ▶ pasos ante quién, por qué canal, en qué plazo legal y con "
            "qué fundamento, con borradores.",
            PATHS["/api/actuar"]["post"]["requestBody"]["content"]["application/json"]["schema"],
            _json(_obj({"pasos": _lista({"type": "object"}), "emergencias": _lista({"type": "object"}),
                        "aviso": _s()})),
            ejemplo={"hallazgos": [{"tipo": "agua", "descripcion": "Sale agua turbia de la llave"}]}),
        "/v1/comunas/{comuna}/comparar": accion(
            "Comparar con otras comunas",
            "Puntaje, lugar, dimensiones y valores del índice comparativo (validado contra el ICVU 2025), tal cual: "
            "sin IA.",
            _obj({"con": _lista(_s(), "De 1 a 9 comunas.")}, ["con"]),
            _json(_obj({"comunas": _lista({"type": "object"}), "mejor": _s(), "desconocidas": _lista({"type": "object"}),
                        "fuentes": _lista(_ref("Fuente")), "avisos": _lista(_s())})),
            ejemplo={"con": ["providencia", "la florida", "la pintana"]}),
        "/v1/proyectos/{id}": {"get": _op(
            "Proyectos (v1)", "Un proyecto o unidad fiscalizable",
            "Lo que hay del proyecto en lo precargado y la comuna donde está.",
            _json(_obj({"proyecto": _ref("Proyecto"), "comuna": _ref("Comuna"), "relacionados": {"type": "object"}})),
            parametros=[id_proyecto], errores=(404,))},
        "/v1/proyectos/{id}/fiscalizacion": {"get": _op(
            "Proyectos (v1)", "Promesa vs. historial",
            "Lo que prometió en su RCA frente a fiscalizaciones, sancionatorios y multas de la SMA.",
            _json(FISCALIZACION), parametros=[id_proyecto], errores=(), mcp="fiscalizacion")},
        "/v1/proyectos/{id}/satelite": {"get": _op(
            "Proyectos (v1)", "Imagen satelital antes y después",
            "Sentinel-2 con índice de cambio. Indicativo (≈): nunca es prueba de avance ni de incumplimiento.",
            _json({"type": "object"}), parametros=[id_proyecto], errores=(), mcp="imagen_satelital")},
    }


COMUNA = _obj({"slug": _s(), "nombre": _s(), "cut": {"type": ["string", "null"]},
               "region": {"type": ["string", "null"]}, "centroide": {"type": ["array", "null"], "items": _n()},
               "datos_al": {"type": ["string", "null"]}})
NO_SABEMOS = _obj({"que": _s(), "por_que": _s(), "como": _s("Cómo conseguirlo.")})
FUENTE_V1 = _obj({"fuente": _s(), "url": _s(), "responsable": _s(), "fecha": _s("Corte del dato."),
                  "consultado": _s("Cuándo lo leímos."), "certeza": CERTEZA, "nota": _s()})
RECURSO = _obj({
    "comuna": _ref("Comuna"), "recurso": _s(), "titulo": _s(), "descripcion": _s(),
    "cobertura": _s("completa · parcial (comuna sin precarga) · sin_datos (la precarga no trae este archivo)"),
    "total": _i("Filas después de los filtros."), "desde": _i(), "mostrados": _i(),
    "datos": _lista({"type": "object"}, "Una fila por elemento, cada una con `certeza`."),
    "resumen": {"type": "object", "description": "Conteos (por estado, categoría…) y `fuera_de_la_comuna`."},
    "fuentes": _lista(FUENTE_V1), "certeza": {"type": ["string", "null"], "description": "oficial · aproximado · "
                                                                                      "sin_confirmar · mixta"},
    "consultado": {"type": ["string", "null"]}, "no_sabemos": _lista(_ref("NoSabemos")),
    "avisos": _lista(_s(), "Lo que hay que decir al mostrar estos datos."),
    "filtros_posibles": _lista(_s()), "siguiente": {"type": ["string", "null"], "description": "Próxima página."},
})
ESQUEMAS.update({"Comuna": COMUNA, "NoSabemos": NO_SABEMOS, "Recurso": RECURSO})
PATHS.update(_v1())


def especificacion(servidor: str = "") -> dict[str, Any]:
    """La especificación completa. `servidor`: la URL base que verá Swagger (por defecto, la misma de la página)."""
    return {
        "openapi": "3.1.0",
        "info": {"title": "Lo que viene · API", "version": VERSION, "description": DESCRIPCION,
                 "license": {"name": "Datos: los de cada fuente pública citada"}},
        "servers": [{"url": servidor or "/"}],
        "tags": TAGS,
        "paths": PATHS,
        "components": {"schemas": ESQUEMAS},
    }


SWAGGER_HTML = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Lo que viene · API</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css">
</head>
<body>
  <div id="swagger"></div>
  <script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    SwaggerUIBundle({url: "/api/openapi.json", dom_id: "#swagger", deepLinking: true,
                     docExpansion: "list", defaultModelsExpandDepth: 0, tryItOutEnabled: false});
  </script>
</body>
</html>
"""
