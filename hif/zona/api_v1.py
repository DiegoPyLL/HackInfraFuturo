"""Las rutas `/v1`: la API por comuna y recurso (hif/zona/recursos.py), con FastAPI y Pydantic v2.

    GET  /v1/comunas                                  las 346 y su cobertura
    GET  /v1/recursos                                 el catálogo: qué recursos hay, sus filtros y acciones
    GET  /v1/comunas/{comuna}                         ficha: índice, recursos y acciones disponibles
    GET  /v1/comunas/{comuna}/{recurso}               hospitales, proyectos, sanciones, derechos-agua, vivienda…
    POST /v1/comunas/{comuna}/preguntar               investigación con IA (Mistral)
    POST /v1/comunas/{comuna}/reclamar                a quién acudir y el borrador
    POST /v1/comunas/{comuna}/plan-de-accion          pasos con plazo legal
    POST /v1/comunas/{comuna}/comparar                frente a otras comunas, con el índice
    GET  /v1/proyectos/{id}                           seia:891 o sma:10522
    GET  /v1/proyectos/{id}/fiscalizacion             promesa (RCA) vs. historial (SMA)
    GET  /v1/proyectos/{id}/satelite                  Sentinel-2 antes y después (indicativo)

Validación y limpieza (lo que FastAPI y Pydantic hacen por cada petición, antes de tocar los datos):
- Cada parámetro tiene tipo, largo y rango; un parámetro desconocido (`?estdo=…`) es un 422, no se ignora en silencio.
- Los textos libres se recortan, pierden los caracteres de control y pasan por `privacidad.ocultar_datos` (RUT, correos,
  teléfonos) antes de llegar a la IA o a un borrador.
- Las respuestas se validan contra su modelo: lo que no está declarado no sale.
- Los errores no repiten lo que mandó el cliente.
- CORS abierto solo para `/v1` y solo para GET: cualquier sitio puede leer los datos públicos, nadie puede gastar
  nuestra IA desde otro sitio.

`tests/test_api_v1_fuzz.py` lo comprueba con Schemathesis, que genera peticiones válidas e inválidas desde la
especificación OpenAPI. Las rutas `/api/*` que usa el globo no cambian.
"""

from __future__ import annotations

import csv
import io
import json
import logging
import re
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, FastAPI, Path, Query, Request, Security
from fastapi.security import APIKeyHeader, APIKeyQuery, HTTPBearer
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, create_model
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from hif.privacidad import ocultar_datos
from hif.zona import hallazgos, lugar, publico, recursos

log = logging.getLogger("hif.zona.api_v1")

# ---------- tipos de entrada ----------

_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _limpiar(texto: str) -> str:
    """Sin caracteres de control, espacios repetidos ni datos personales (RUT, correos, teléfonos)."""
    return ocultar_datos(" ".join(_CONTROL.sub(" ", texto).split()))


TextoLibre = Annotated[str, AfterValidator(_limpiar)]
# Los patrones usan clases explícitas y no \w, \d ni \s: esas significan cosas distintas en Python y en JSON Schema
# (la especificación), y Schemathesis encuentra la diferencia.
LETRAS = "A-Za-zÀ-ÿ0-9_"  # letras con tildes y ñ, números y guion bajo
PATRON_COMUNA = rf"^[{LETRAS}.'’-][{LETRAS} .'’-]*$"       # empieza con algo visible
PATRON_COMUNA_RUTA = rf"^[{LETRAS} .'’-]+$"
PATRON_FILTRO = rf"^[{LETRAS}.,'’()/-][{LETRAS} .,'’()/-]*$"
VISIBLE = r"[A-Za-zÀ-ÿ0-9]"  # al menos una letra o un número: lo que el esquema puede exigir antes de limpiar
NombreComuna = Annotated[str, Field(min_length=1, max_length=60, pattern=PATRON_COMUNA,
                                    description="Nombre con o sin tildes (`ñuñoa`, `Ñuñoa`, `nunoa`), slug o CUT.",
                                    examples=["ñuñoa"])]
IdProyecto = Annotated[str, Path(pattern=r"^((seia|sma):)?[0-9]{1,12}$", max_length=17,
                                 description="`seia:<id>` (proyecto del SEIA), `sma:<id>` (unidad fiscalizable) o "
                                             "solo el número (SEIA).", examples=["seia:308"])]
Lente = Literal["ciudad", "industria", "mar"]
Perfil = Literal["vecino", "municipio", "profesional", "busco_vivir", "vivo_aqui", "trabajo_aqui", "construyo"]
TipoHallazgo = Literal[tuple(hallazgos.TIPOS)]  # type: ignore[valid-type]

ComunaPath = Annotated[str, Path(min_length=1, max_length=60, pattern=PATRON_COMUNA_RUTA,
                                 description="Nombre con o sin tildes (`ñuñoa`, `Ñuñoa`, `nunoa`), slug o código CUT "
                                             "(`13120`).", examples=["ñuñoa"])]
RecursoPath = Annotated[str, Path(min_length=1, max_length=40, pattern=r"^[a-z-]+$",
                                  description="El tema. Uno de: " + ", ".join(f"`{r}`" for r in recursos.CATALOGO),
                                  json_schema_extra={"enum": list(recursos.CATALOGO)}, examples=["hospitales"])]


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


FILTROS = sorted({f for r in recursos.CATALOGO.values() for f in r.filtros})


class _ConsultaBase(Entrada):
    cercanos: bool = Field(False, description="Incluir lo de las comunas vecinas que trae la precarga.")
    q: TextoLibre | None = Field(None, max_length=100, description="Texto a buscar en nombre, tipo, unidad, titular o "
                                                                   "dirección.")
    lat: float | None = Field(None, ge=-90, le=-17, description="Latitud (Chile). Con `lon`, ordena por distancia; sola, se ignora (lo dice `avisos`).")
    lon: float | None = Field(None, ge=-110, le=-66, description="Longitud (Chile).")
    radio: float = Field(0, ge=0, le=100_000, description="Con lat/lon: solo hasta estos metros (0 = sin tope).")
    limite: int = Field(recursos.LIMITE_DEFECTO, ge=1, le=recursos.LIMITE_MAXIMO, description="Filas por página.")
    desde: int = Field(0, ge=0, le=1_000_000, description="Desde qué fila (ver `siguiente`).")
    formato: Literal["json", "geojson", "csv"] = Field("json", description="`geojson`: FeatureCollection de puntos; "
                                                                           "`csv`: planilla con las filas de la página.")


ConsultaRecurso = create_model(  # los filtros exactos de todos los recursos; cada respuesta dice cuáles aplican
    "ConsultaRecurso", __base__=_ConsultaBase,
    **{f: (str | None, Field(None, min_length=1, max_length=80, pattern=PATRON_FILTRO,
                             description="Filtro exacto, sin importar tildes ni mayúsculas. Solo en los recursos que "
                                         "lo listan en `filtros_posibles`.")) for f in FILTROS})


class PreguntarIn(Entrada):
    pregunta: TextoLibre = Field(min_length=1, max_length=500, pattern=VISIBLE,
                                 examples=["¿Qué edificios vienen cerca del estadio?"])
    lugar: TextoLibre | None = Field(None, max_length=200, description="Dirección o referencia dentro de la comuna.")
    perfil: Perfil | None = None
    lente: Lente | None = None


class EncargoIn(Entrada):
    encargo: TextoLibre = Field(min_length=1, max_length=1000, pattern=VISIBLE, examples=[
        "¿Qué proyectos están en calificación ambiental y qué historial de sanciones tienen sus titulares?"])
    max_pasos: int | None = Field(None, ge=1, le=15, description="Turnos del modelo para leer (por defecto 10).")
    max_usd: float | None = Field(None, gt=0, le=2, description="Tope de gasto del modelo, en dólares (por defecto "
                                                                "0,50).")


class ReclamarIn(Entrada):
    descripcion: TextoLibre = Field(min_length=1, max_length=500, pattern=VISIBLE,
                                    examples=["Una obra trabaja con maquinaria de noche"])
    tipo: TipoHallazgo = "otro"  # type: ignore[valid-type]


class CompararIn(Entrada):
    con: list[NombreComuna] = Field(min_length=1, max_length=9, examples=[["providencia", "la florida"]])


class _Libre(BaseModel):
    """Piezas del reporte que manda la pantalla: se aceptan campos extra (los acota y limpia hif/zona/actuar.py)."""
    model_config = ConfigDict(extra="allow", str_strip_whitespace=True, str_max_length=1500)


class PlanIn(Entrada):
    lugar: dict[str, str] | None = Field(None, description="{nombre?}; la comuna sale de la ruta.")
    datos: list[_Libre] = Field([], max_length=80, description="{clave, etiqueta, valor, fuente, url, fecha, hallazgo}")
    proyectos: list[_Libre] = Field([], max_length=40, description="{nombre, estado, tipo, url, titular, multa_uta…}")
    hallazgos: list[_Libre] = Field([], max_length=12, description="{tipo, descripcion}")
    sugerido: _Libre | None = None
    acciones: list[_Libre] = Field([], max_length=8)


# ---------- tipos de salida ----------

class FuenteDato(BaseModel):
    fuente: str
    url: str = ""
    responsable: str = ""
    fecha: str = Field("", description="Corte del dato.")
    consultado: str = Field("", description="Cuándo lo leímos.")
    certeza: str = Field("", description="oficial · aproximado · sin_confirmar (vacío si la fuente no lo dice).")
    nota: str = ""


class ComunaRef(BaseModel):
    slug: str
    nombre: str
    cut: str | None = None
    region: str | None = None
    centroide: list[float] | None = None
    datos_al: str | None = None
    antiguedad_dias: int | None = Field(None, description="Días desde `datos_al`: lo precargado es una foto de ese día.")


class NoSabemos(BaseModel):
    que: str
    por_que: str
    como: str = Field("", description="Cómo conseguirlo.")


class RespuestaRecurso(BaseModel):
    comuna: ComunaRef
    recurso: str
    titulo: str
    descripcion: str
    cobertura: Literal["completa", "parcial", "sin_datos"]
    total: int = Field(description="Filas después de los filtros.")
    desde: int
    mostrados: int
    datos: list[dict[str, Any]] = Field(description="Una fila por elemento, cada una con su `certeza`.")
    resumen: dict[str, Any] = Field({}, description="Conteos (por estado, categoría…) y `fuera_de_la_comuna`.")
    fuentes: list[FuenteDato]
    certeza: str | None = Field(None, description="oficial · aproximado · sin_confirmar · mixta")
    consultado: str | None = None
    no_sabemos: list[NoSabemos]
    avisos: list[str] = Field(description="Lo que hay que decir al mostrar estos datos.")
    filtros_posibles: list[str] = []
    siguiente: str | None = Field(None, description="URL de la próxima página.")


class RecursoRef(BaseModel):
    id: str
    grupo: str
    titulo: str
    descripcion: str
    url: str
    disponible: bool


class AccionRef(BaseModel):
    id: str
    url: str
    metodo: str
    descripcion: str


class Ficha(BaseModel):
    comuna: ComunaRef
    cobertura: Literal["completa", "parcial"]
    poblacion: float | None = None
    indice: dict[str, Any] | None = None
    recursos: list[RecursoRef]
    acciones: list[AccionRef]
    no_sabemos: list[NoSabemos]


class ComunaFila(BaseModel):
    slug: str
    nombre: str
    cut: str | None = None
    region: str | None = None
    cobertura: Literal["completa", "parcial"]
    url: str


class Comunas(BaseModel):
    total: int
    completas: int
    comunas: list[ComunaFila]


class RecursoCatalogo(BaseModel):
    id: str
    grupo: str
    titulo: str
    descripcion: str
    filtros: list[str]
    todas_las_comunas: bool = Field(description="True si está también en comunas sin precarga.")
    ejemplo: str


class Catalogo(BaseModel):
    recursos: list[RecursoCatalogo]
    acciones: list[AccionRef]
    certezas: dict[str, str]


class PuntoRef(BaseModel):
    lat: float
    lon: float


class RecursoCerca(BaseModel):
    id: str
    titulo: str
    url: str
    disponible: bool


class Donde(BaseModel):
    punto: PuntoRef
    comuna: ComunaRef
    cobertura: Literal["completa", "parcial"]
    ficha: str | None = Field(None, description="La ficha de la comuna en `/v1/comunas`.")
    cerca: list[RecursoCerca] = Field(description="Lo que se puede pedir alrededor del punto, a 1 km.")
    fuentes: list[FuenteDato]
    avisos: list[str]


class ComunaTocada(BaseModel):
    slug: str
    nombre: str
    cut: str | None = None
    precargada: bool


class RespuestaLugar(BaseModel):
    zona: dict[str, Any] = Field(description="`circulo` (centro y radio_m) o `rectangulo` (bbox).")
    recurso: str
    titulo: str
    descripcion: str
    comunas: list[ComunaTocada] = Field(description="Las comunas que toca la zona y que se leyeron.")
    total: int
    desde: int
    mostrados: int
    datos: list[dict[str, Any]] = Field(description="Más cerca primero. Cada fila trae `comuna`, `distancia_m` (al "
                                                    "centro) y su `certeza`.")
    resumen: dict[str, Any]
    fuentes: list[FuenteDato]
    certeza: str | None = None
    consultado: str | None = None
    no_sabemos: list[NoSabemos]
    avisos: list[str]
    filtros_posibles: list[str] = []
    siguiente: str | None = Field(None, description="URL de la próxima página.")


class ProyectoOut(BaseModel):
    proyecto: dict[str, Any]
    comuna: ComunaRef
    relacionados: dict[str, str]


class ComparacionFila(BaseModel):
    comuna: ComunaRef
    puntaje: float | None = None
    lugar: int | None = None
    de: int | None = None
    dimensiones: dict[str, Any] | None = None
    percentiles: dict[str, Any] | None = None
    valores: dict[str, Any] | None = None


class Comparacion(BaseModel):
    comunas: list[ComparacionFila]
    mejor: str | None
    desconocidas: list[dict[str, Any]]
    fuentes: list[FuenteDato]
    avisos: list[str]


class AccionReclamo(BaseModel):
    titulo: str
    destinatario: str
    canal: str
    url: str = ""
    borrador: str


class Reclamo(BaseModel):
    tipo: str
    etiqueta: str
    descripcion: str
    aviso: str = ""
    lugar: str = ""
    accion: AccionReclamo


class LecturaRef(BaseModel):
    id: str = Field(description="`f1`, `f2`…: el orden en que el agente leyó.")
    herramienta: str
    argumentos: dict[str, Any]


class HallazgoVerificado(BaseModel):
    texto: str
    certeza: Literal["oficial", "aproximado", "sin_confirmar", ""] = Field(
        description="La del dato. Nunca mayor que la que declara la fuente.")
    cita: str = Field("", description="Texto literal de la lectura, comprobado.")
    fuentes: list[LecturaRef] = Field(description="Las lecturas en que se apoya: con ellas se puede repetir la consulta.")


class HallazgoDescartado(BaseModel):
    texto: str
    motivos: list[str]


class LecturaHecha(LecturaRef):
    error: bool = False
    caracteres: int = 0


class VerificacionAgente(BaseModel):
    hallazgos: int
    verificados: int
    descartados: int
    cifras: int = Field(description="Cifras de los hallazgos que se comprobaron contra lo leído.")
    correcciones: int = Field(description="1 si el verificador devolvió la respuesta al modelo para corregirla.")


class ModeloAgente(BaseModel):
    proveedor: str
    modelo: str


class TokensAgente(BaseModel):
    entrada: int
    salida: int
    cache: int


class Investigacion(BaseModel):
    estado: Literal["verificado", "parcial", "sin_respuesta"] = Field(
        description="`verificado`: todo pasó. `parcial`: se eliminó algo que no calzaba (ver `descartados` y "
                    "`avisos`). `sin_respuesta`: se acabaron los pasos o el gasto antes de responder.")
    encargo: str
    comuna: str
    respuesta: str
    hallazgos: list[HallazgoVerificado]
    descartados: list[HallazgoDescartado]
    no_sabemos: list[str]
    acciones: list[str]
    avisos: list[str]
    lecturas: list[LecturaHecha] = Field(description="Todo lo que el agente leyó, en orden.")
    verificacion: VerificacionAgente
    modelo: ModeloAgente
    pasos: int
    tokens: TokensAgente
    costo_usd: float


class Plan(BaseModel):
    model_config = ConfigDict(extra="allow")
    pasos: list[dict[str, Any]]
    emergencias: list[dict[str, Any]] = []
    aviso: str = ""


class ErrorV1(BaseModel):
    error: str
    sugerencias: list[str] = []


class ProblemaCampo(BaseModel):
    campo: str
    problema: str


class ErrorValidacion(BaseModel):
    error: str
    detalle: list[ProblemaCampo]


class NoEncontrado(Exception):
    def __init__(self, error: str, sugerencias: list[str] | None = None, status: int = 404):
        super().__init__(error)
        self.error, self.sugerencias, self.status = error, sugerencias or [], status


def _no_encontrado(exc: LookupError, que: str) -> NoEncontrado:
    sugerencias = getattr(exc, "sugerencias", [])
    texto = f"No conozco {que} «{getattr(exc, 'nombre', exc)}»."
    if sugerencias:
        texto += " ¿Quisiste decir " + " o ".join(f"«{s}»" for s in sugerencias) + "?"
    return NoEncontrado(texto, sugerencias)


DEMASIADAS = {429: {"model": ErrorV1, "description": "Demasiadas consultas desde esta IP (solo en el sitio público)"}}
ERRORES = {400: {"model": ErrorV1, "description": "El cuerpo no es JSON válido"},
           404: {"model": ErrorV1, "description": "No existe (con sugerencias)"},
           422: {"model": ErrorValidacion, "description": "Parámetros inválidos"}}

# La llave de la API (hif/llaves.py). La valida y la cuenta el middleware `llaves.Llaves`; aquí solo se declara, para
# que la especificación la muestre y Swagger ofrezca «Authorize». Es opcional salvo con API_LLAVES=exigir.
_LLAVE = "Llave de la API (`lqv_…`): la crea el equipo con `scripts/llaves.py`. Opcional, salvo que el servidor la exija."
LLAVE = [Security(HTTPBearer(auto_error=False, scheme_name="LlaveBearer", description=_LLAVE)),
         Security(APIKeyHeader(name="X-API-Key", auto_error=False, scheme_name="LlaveCabecera",
                               description=_LLAVE)),
         Security(APIKeyQuery(name="llave", auto_error=False, scheme_name="LlaveUrl", description=_LLAVE))]
ERRORES_LLAVE = {401: {"model": ErrorV1, "description": "Falta la llave o no es válida (hif/llaves.py)"},
                 429: {"model": ErrorV1, "description": "La llave pasó su tope de hoy, o demasiadas consultas desde "
                                                        "esta IP en el sitio público"}}

router = APIRouter(prefix="/v1", responses={**ERRORES, **ERRORES_LLAVE}, dependencies=LLAVE)
TAG_COMUNA, TAG_PROYECTO = "Por comuna (v1)", "Proyectos (v1)"


def _extra(gasto: str = "ninguno", mcp: str | None = None) -> dict[str, Any]:
    return {"x-gasto": gasto, **({"x-mcp": mcp} if mcp else {})}


def _frenar(request: Request) -> None:
    """En el sitio público (ZONA_PUBLICO=1), el mismo tope por IP que /api/preguntar para lo que consulta servicios
    públicos en vivo."""
    if publico.limitado(request):
        raise NoEncontrado(publico.DEMASIADAS, status=429)


def _resolver(comuna: str) -> dict[str, Any]:
    try:
        return recursos.resolver(comuna)
    except recursos.ComunaDesconocida as exc:
        raise _no_encontrado(exc, "la comuna") from None


# ---------- lectura ----------

@router.get("/comunas", tags=[TAG_COMUNA], response_model=Comunas, summary="Las 346 comunas",
            openapi_extra=_extra(mcp="comuna"))
async def comunas() -> dict[str, Any]:
    """Cada comuna con su slug, región y cobertura: `completa` si tiene todos los recursos, `parcial` si solo el índice
    y los precios."""
    filas = await run_in_threadpool(recursos.listar)
    return {"total": len(filas), "completas": sum(1 for f in filas if f["cobertura"] == "completa"), "comunas": filas}


@router.get("/recursos", tags=[TAG_COMUNA], response_model=Catalogo, summary="Catálogo de recursos y acciones",
            openapi_extra=_extra())
async def catalogo() -> dict[str, Any]:
    """Qué se puede pedir de cada comuna, con qué filtros, y qué acciones hay. Las certezas: ✔ oficial, ≈ aproximado,
    ? sin confirmar."""
    return {"recursos": [{"id": r.id, "grupo": r.grupo, "titulo": r.titulo, "descripcion": r.descripcion,
                          "filtros": list(r.filtros), "todas_las_comunas": r.todas,
                          "ejemplo": f"/v1/comunas/nunoa/{r.id}"} for r in recursos.CATALOGO.values()],
            "acciones": [{"id": a, "url": f"/v1/comunas/{{comuna}}/{a}", "metodo": "POST", "descripcion": d}
                         for a, d in recursos.ACCIONES.items()],
            "certezas": {"oficial": "✔ dato de la fuente oficial, tal cual",
                         "aproximado": "≈ inferido (por ejemplo, la ubicación) o de una fuente no oficial",
                         "sin_confirmar": "? no verificado (por ejemplo, reportes de vecinos)"}}


@router.get("/comunas/{comuna}", tags=[TAG_COMUNA], response_model=Ficha, summary="Ficha de una comuna",
            openapi_extra=_extra(mcp="comuna"))
async def ficha(comuna: ComunaPath) -> dict[str, Any]:
    """Población, puntaje del índice comparativo y los recursos y acciones con su URL y si hay datos. Un agente
    debería empezar aquí."""
    try:
        return await run_in_threadpool(recursos.ficha, comuna)
    except recursos.ComunaDesconocida as exc:
        raise _no_encontrado(exc, "la comuna") from None


# ---------- acciones ----------

@router.post("/comunas/{comuna}/preguntar", tags=[TAG_COMUNA], summary="Preguntar sobre la comuna (IA)",
             response_model=dict[str, Any], openapi_extra=_extra("mistral, firecrawl", "investigar_zona"),
             responses={500: {"model": ErrorV1, "description": "Falló la investigación"}, **DEMASIADAS})
async def preguntar(request: Request, comuna: ComunaPath, cuerpo: Annotated[PreguntarIn, Body()]) -> Any:
    """La investigación completa, acotada a la comuna: clasifica, recolecta (también fuentes en vivo), explica en
    simple y verifica cada cifra y cita con código. Tarda de 10 a 60 s. Responde en el contrato de `POST
    /api/preguntar`. En el sitio público no usa IA (la ficha sale sin la explicación) y tiene tope por IP."""
    from hif.zona import contrato
    _frenar(request)
    c = _resolver(comuna)
    lugar = f"{cuerpo.lugar}, {c['nombre']}" if cuerpo.lugar else c["nombre"]
    try:
        return publico.anonimizar(await run_in_threadpool(
            contrato.preguntar, cuerpo.pregunta, cuerpo.perfil or "", lugar, cuerpo.lente or c.get("lente") or ""))
    except Exception:
        log.exception("preguntar falló")
        raise NoEncontrado("Algo falló en la investigación. Intenta de nuevo en un momento.", status=500) from None


@router.post("/comunas/{comuna}/encargo", tags=[TAG_COMUNA], response_model=Investigacion,
             summary="Encargo al agente investigador (IA)", openapi_extra=_extra("claude, mistral, croma", "encargo"),
             responses={403: {"model": ErrorV1, "description": "No disponible en el sitio público"},
                        502: {"model": ErrorV1, "description": "El modelo no respondió (sin saldo, sin conexión…)"},
                        503: {"model": ErrorV1, "description": "No hay modelo configurado o se alcanzó el presupuesto "
                                                               "diario"}, **DEMASIADAS})
async def encargo(request: Request, comuna: ComunaPath, cuerpo: Annotated[EncargoIn, Body()]) -> dict[str, Any]:
    """Un encargo que el flujo fijo de `preguntar` no puede hacer: el agente decide qué leer, sigue pistas (un proyecto
    ▸ su fiscalización ▸ el expediente guardado ▸ el artículo de la ley) y responde con **hallazgos verificados por
    código**: cada cifra, cita y enlace tiene que estar en lo que leyó, y la certeza no supera la de la fuente. Lo
    que no calza vuelve una vez al modelo y, si vuelve a fallar, se elimina (queda en `descartados`).

    Usa las mismas herramientas del MCP. Tiene tope de pasos y de gasto, y tarda de 30 s a 2 min. No corre en el sitio
    público. `lecturas` muestra todo lo que leyó; `costo_usd`, lo que gastó el modelo."""
    from hif.zona import agente, cerebros
    _frenar(request)
    c = _resolver(comuna)
    if publico.activo():
        raise NoEncontrado("El agente investigador no corre en el sitio público.", status=403)
    try:
        r = await run_in_threadpool(lambda: agente.encargar(cuerpo.encargo, c["nombre"], max_pasos=cuerpo.max_pasos,
                                                            max_usd=cuerpo.max_usd))
    except cerebros.SinModelo as exc:
        raise NoEncontrado(str(exc), status=503) from None
    except cerebros.ModeloNoResponde as exc:
        raise NoEncontrado(f"El modelo no respondió. {exc}", status=502) from None
    if "error" in r:  # el presupuesto diario
        raise NoEncontrado(r["error"].get("mensaje") or "Se alcanzó el presupuesto diario.", status=503)
    return r


@router.post("/comunas/{comuna}/reclamar", tags=[TAG_COMUNA], response_model=Reclamo,
             summary="Reclamar: a quién acudir", openapi_extra=_extra(mcp="reclamar"))
async def reclamar(comuna: ComunaPath, cuerpo: Annotated[ReclamarIn, Body()]) -> dict[str, Any]:
    """Un problema concreto ▶ el organismo competente, el canal y un borrador sin datos personales. No guarda ni envía
    nada."""
    c = _resolver(comuna)
    return hallazgos.hallazgo(cuerpo.tipo, cuerpo.descripcion, comuna=c["nombre"])


@router.post("/comunas/{comuna}/plan-de-accion", tags=[TAG_COMUNA], response_model=Plan, summary="Plan de acción",
             openapi_extra=_extra())
async def plan_de_accion(comuna: ComunaPath, cuerpo: Annotated[PlanIn, Body()]) -> dict[str, Any]:
    """Lo encontrado (datos, proyectos, hallazgos) ▶ pasos ante quién, por qué canal, en qué plazo legal y con qué
    fundamento, con borradores."""
    from hif.zona import actuar
    c = _resolver(comuna)
    entrada = cuerpo.model_dump(exclude_none=True)
    entrada["lugar"] = {**(entrada.get("lugar") or {}), "comuna": c["nombre"]}
    try:
        return actuar.plan(actuar.normalizar(entrada))
    except actuar.EntradaInvalida as exc:
        raise NoEncontrado(str(exc), status=422) from None


@router.post("/comunas/{comuna}/comparar", tags=[TAG_COMUNA], response_model=Comparacion,
             summary="Comparar con otras comunas", openapi_extra=_extra(mcp="comparar_con"))
async def comparar(comuna: ComunaPath, cuerpo: Annotated[CompararIn, Body()]) -> dict[str, Any]:
    """Puntaje, lugar, dimensiones y valores del índice comparativo (validado contra el ICVU 2025), tal cual: sin
    IA."""
    c = _resolver(comuna)
    return await run_in_threadpool(recursos.comparar, c["nombre"], cuerpo.con)


# La ruta genérica va después de las acciones: así un método equivocado en /reclamar dice «Allow: POST».

def _csv(r: dict[str, Any]) -> str:
    filas = r["datos"]
    columnas: list[str] = []
    for f in filas:
        columnas += [k for k in f if k not in columnas]
    salida = io.StringIO()
    w = csv.DictWriter(salida, fieldnames=columnas or ["sin_datos"], extrasaction="ignore")
    w.writeheader()
    for f in filas:
        w.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for k, v in f.items()})
    return salida.getvalue()


@router.get("/comunas/{comuna}/{recurso}", tags=[TAG_COMUNA], response_model=RespuestaRecurso,
            summary="Un recurso de la comuna", openapi_extra=_extra(mcp="consultar"),
            responses={200: {"content": {"application/geo+json": {"schema": {"type": "object"}},
                                         "text/csv": {"schema": {"type": "string"}}}}})
async def recurso(comuna: ComunaPath, recurso: RecursoPath,
                  consulta: Annotated[ConsultaRecurso, Query()]) -> Any:  # type: ignore[valid-type]
    """Lo precargado de la comuna sobre un tema, con fuente, fecha y certeza en cada fila. Por defecto, solo lo que
    está dentro de la comuna (`resumen.fuera_de_la_comuna` dice cuánto hay cerca). Los titulares que no son empresa u
    organismo salen como «titular persona natural»."""
    rec = recursos.CATALOGO.get(recurso)
    filtros = {f: getattr(consulta, f) for f in (rec.filtros if rec else ()) if getattr(consulta, f)}
    try:
        r = await run_in_threadpool(lambda: recursos.consultar(
            comuna, recurso, filtros=filtros, cercanos_=consulta.cercanos, q=consulta.q or "", lat=consulta.lat,
            lon=consulta.lon, radio_m=consulta.radio, limite=consulta.limite, desde=consulta.desde))
    except recursos.ComunaDesconocida as exc:
        raise _no_encontrado(exc, "la comuna") from None
    except recursos.RecursoDesconocido as exc:
        raise _no_encontrado(exc, "el recurso") from None
    if consulta.formato == "geojson":
        return JSONResponse(recursos.geojson(r), media_type="application/geo+json")
    if consulta.formato == "csv":
        nombre = f"{r['comuna']['slug']}-{r['recurso']}.csv"
        return Response(_csv(r), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{nombre}"'})
    return r


# ---------- por lugar ----------

TAG_LUGAR = "Por lugar (v1)"
LatChile = Annotated[float, Query(ge=-56, le=-17, description="Latitud (Chile continental e insular).",
                                  examples=[-33.4569])]
LonChile = Annotated[float, Query(ge=-110, le=-66, description="Longitud.", examples=[-70.5979])]
PuntualPath = Annotated[str, Path(min_length=1, max_length=40, pattern=r"^[a-z-]+$",
                                  description="Un recurso que son puntos en el mapa: " +
                                              ", ".join(f"`{r}`" for r in recursos.PUNTUALES),
                                  json_schema_extra={"enum": list(recursos.PUNTUALES)}, examples=["hospitales"])]
ZONA_INVALIDA = {400: {"model": ErrorV1, "description": "Falta la zona, es muy grande o el recurso no es de puntos"}}


class _ConsultaLugarBase(Entrada):
    lat: float | None = Field(None, ge=-56, le=-17, description="Centro del círculo (con `lon` y `radio`).")
    lon: float | None = Field(None, ge=-110, le=-66)
    radio: float = Field(1000, ge=1, le=lugar.RADIO_MAXIMO_M, description="Metros alrededor del centro.")
    bbox: str | None = Field(None, max_length=120, pattern=r"^\s*-?\d+(\.\d+)?(\s*,\s*-?\d+(\.\d+)?){3}\s*$",
                             description="En vez del círculo: `oeste,sur,este,norte` en grados (lo que se ve en un "
                                         "mapa). Media diagonal de hasta 30 km.",
                             examples=["-70.65,-33.47,-70.58,-33.42"])
    q: TextoLibre | None = Field(None, max_length=100, description="Texto a buscar en nombre, tipo, unidad, titular o "
                                                                   "dirección.")
    limite: int = Field(recursos.LIMITE_DEFECTO, ge=1, le=recursos.LIMITE_MAXIMO, description="Filas por página.")
    desde: int = Field(0, ge=0, le=1_000_000, description="Desde qué fila (ver `siguiente`).")
    formato: Literal["json", "geojson", "csv"] = Field("json", description="`geojson`: FeatureCollection de puntos; "
                                                                           "`csv`: planilla con las filas de la página.")


FILTROS_PUNTUALES = sorted({f for r in recursos.PUNTUALES for f in recursos.CATALOGO[r].filtros})
ConsultaLugar = create_model(
    "ConsultaLugar", __base__=_ConsultaLugarBase,
    **{f: (str | None, Field(None, min_length=1, max_length=80, pattern=PATRON_FILTRO,
                             description="Filtro exacto. Solo en los recursos que lo listan en `filtros_posibles`."))
       for f in FILTROS_PUNTUALES})


@router.get("/lugar", tags=[TAG_LUGAR], response_model=Donde, summary="En qué comuna cae un punto",
            openapi_extra=_extra(mcp="cerca"))
async def donde(lat: LatChile, lon: LonChile) -> dict[str, Any]:
    """La comuna que contiene el punto, según los límites oficiales precargados (sin red), y lo que se puede pedir
    alrededor. Para pasar de una coordenada de tu mapa al resto de la API."""
    try:
        return await run_in_threadpool(lugar.donde, lat, lon)
    except lugar.FueraDeChile:
        raise NoEncontrado(f"El punto {lat}, {lon} no cae en ninguna comuna (¿está en el mar o al revés lat y lon?).")\
            from None


@router.get("/lugar/{recurso}", tags=[TAG_LUGAR], response_model=RespuestaLugar,
            summary="Un recurso alrededor de un punto o dentro de un rectángulo", openapi_extra=_extra(mcp="cerca"),
            responses={**ZONA_INVALIDA,
                       200: {"content": {"application/geo+json": {"schema": {"type": "object"}},
                                         "text/csv": {"schema": {"type": "string"}}}}})
async def recurso_en_lugar(request: Request, recurso: PuntualPath,
                           consulta: Annotated[ConsultaLugar, Query()]) -> Any:  # type: ignore[valid-type]
    """Lo precargado sobre un tema en un círculo (`lat`, `lon`, `radio`) o un rectángulo (`bbox`), aunque cruce
    varias comunas: junta todas las que toca, quita lo repetido y ordena por distancia al centro. Cada fila dice en
    qué comuna cae. Misma envoltura que `/v1/comunas/{comuna}/{recurso}`."""
    rec = recursos.CATALOGO.get(recurso)
    filtros = {f: getattr(consulta, f, None) for f in (rec.filtros if rec else ()) if getattr(consulta, f, None)}
    bbox = tuple(float(x) for x in consulta.bbox.split(",")) if consulta.bbox else None
    if bbox is None and (consulta.lat is None or consulta.lon is None):
        raise NoEncontrado("Falta la zona: lat y lon (con radio), o bbox=oeste,sur,este,norte.", status=400)
    try:
        r = await run_in_threadpool(lambda: lugar.consultar(
            recurso, lat=consulta.lat, lon=consulta.lon, radio_m=consulta.radio, bbox=bbox, filtros=filtros,
            q=consulta.q or "", limite=consulta.limite, desde=consulta.desde))
    except recursos.RecursoDesconocido as exc:
        raise _no_encontrado(exc, "el recurso") from None
    except lugar.RecursoNoPuntual:
        raise NoEncontrado(f"«{recurso}» es de toda la comuna, no son puntos: pídelo en /v1/comunas/{{comuna}}/"
                           f"{recurso}. Por lugar: {', '.join(recursos.PUNTUALES)}.", status=400) from None
    except lugar.ZonaMuyGrande as exc:
        raise NoEncontrado(str(exc), status=400) from None
    hay_mas = r.pop("hay_mas")
    r["siguiente"] = (f"{request.url.path}?{request.url.include_query_params(desde=r['desde'] + r['mostrados']).query}"
                      if hay_mas else None)
    if consulta.formato == "geojson":
        return JSONResponse(recursos.geojson(r), media_type="application/geo+json")
    if consulta.formato == "csv":
        return Response(_csv(r), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="lugar-{r["recurso"]}.csv"'})
    return r


# ---------- proyectos ----------

@router.get("/proyectos/{id}", tags=[TAG_PROYECTO], response_model=ProyectoOut,
            summary="Un proyecto o unidad fiscalizable", openapi_extra=_extra(mcp="proyecto"))
async def proyecto(id: IdProyecto) -> dict[str, Any]:
    """Lo que hay del proyecto en lo precargado y la comuna donde está."""
    r = await run_in_threadpool(recursos.proyecto, id)
    if r is None:
        raise NoEncontrado(f"No encontré «{id}» en lo precargado. Usa seia:<id> o sma:<id>.")
    return r


@router.get("/proyectos/{id}/fiscalizacion", tags=[TAG_PROYECTO], response_model=dict[str, Any],
            summary="Promesa vs. historial", openapi_extra=_extra(mcp="fiscalizacion"))
async def fiscalizacion(id: IdProyecto) -> dict[str, Any]:
    """Lo que prometió en su RCA frente a fiscalizaciones, sancionatorios y multas de la SMA."""
    from hif.zona import herramientas
    base = await run_in_threadpool(recursos.proyecto, id)
    if base is None:
        raise NoEncontrado(f"No encontré «{id}» en lo precargado. Usa seia:<id> o sma:<id>.")
    return publico.anonimizar(await run_in_threadpool(herramientas.fiscalizacion, base["proyecto"]["id"],
                                                     base["comuna"]["slug"]))


@router.get("/proyectos/{id}/satelite", tags=[TAG_PROYECTO], response_model=dict[str, Any],
            summary="Imagen satelital antes y después", openapi_extra=_extra(mcp="imagen_satelital"),
            responses=DEMASIADAS)
async def satelite(request: Request, id: IdProyecto) -> dict[str, Any]:
    """Sentinel-2 con índice de cambio. Indicativo (≈): nunca es prueba de avance ni de incumplimiento. Si la imagen
    no está guardada, se consulta Earth Search (gratis, sin cuenta)."""
    from hif.zona import herramientas
    _frenar(request)
    base = await run_in_threadpool(recursos.proyecto, id)
    if base is None:
        raise NoEncontrado(f"No encontré «{id}» en lo precargado. Usa seia:<id> o sma:<id>.")
    return publico.anonimizar(await run_in_threadpool(herramientas.imagen_satelital, base["proyecto"]["id"], ""))


# ---------- almacén: lo recolectado de la web (hif/almacen.py) ----------

TAG_ALMACEN = "Almacén (v1)"
FECHA = r"^[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$"
FuenteAlmacen = Annotated[str | None, Query(max_length=60, pattern=rf"^[{LETRAS}.:-]+$",
                                            description="`snifa`, `seia`, `bcn`, `municipio`, `gob`, `web`… (un "
                                                        "prefijo como `municipio` incluye todos sus sitios).")]
ComunaAlmacen = Annotated[str | None, Query(max_length=60, pattern=PATRON_COMUNA,
                                            description="Comuna, con o sin tildes.")]
EntidadAlmacen = Annotated[str | None, Query(max_length=20, pattern=r"^(seia|sma|snifa):[0-9]{1,12}$",
                                             description="`seia:<id>`, `sma:<id>` o `snifa:<id>`.")]
UrlAlmacen = Annotated[str, Query(min_length=10, max_length=2000, pattern=r"^https?://[!#-;=?-~À-ÿ]+$",
                                  description="La URL de la página, tal como aparece en una búsqueda.")]
FechaAlmacen = Annotated[str | None, Query(pattern=FECHA, description="Solo los cambios vistos desde esta fecha "
                                                                    "(AAAA-MM-DD).", examples=["2026-12-01"])]
NO_PUBLICO = {403: {"model": ErrorV1, "description": "No disponible en el sitio público"}}


class PaginaRef(BaseModel):
    url: str
    fuente: str
    comuna: str = ""
    entidad: str = ""
    titulo: str = ""
    leido: str = Field(description="Última vez que se leyó.")
    cambio: str = Field(description="Cuándo se vio por última vez un texto distinto.")
    versiones: int
    extracto: str = Field("", description="Texto literal de la página; «…» marca las palabras buscadas.")


class BusquedaAlmacen(BaseModel):
    consulta: str
    total: int
    desde: int = 0
    palabras: Literal["todas", "alguna"] = Field("todas", description="`alguna`: ninguna página tenía todas las "
                                                                       "palabras, así que se muestran las que tienen alguna.")
    resultados: list[PaginaRef]


class CambioDeFondo(BaseModel):
    tipo: str = Field("", description="`added`, `removed` o `changed`.")
    antes: str = ""
    despues: str = ""
    razon: str = ""


class CambioRef(BaseModel):
    url: str
    fuente: str
    comuna: str = ""
    entidad: str = ""
    titulo: str = ""
    primera: str = Field("", description="Primera vez que se leyó la página (vacío si no tenemos su texto).")
    cambio: str = Field(description="Cuándo se vio el cambio.")
    versiones: int = 0
    estado: Literal["cambio", "nueva", "quitada"] = "cambio"
    detectado_por: Literal["lectura", "monitor"] = Field(
        "lectura", description="`lectura`: lo vimos al volver a leer la página. `monitor`: lo detectó un monitor de "
                               "Firecrawl, que revisa la página con un horario.")
    monitor: str = Field("", description="El nombre del monitor que lo detectó.")
    importa: bool | None = Field(None, description="El juicio del monitor contra su objetivo: `false` es ruido (un "
                                                   "contador que avanza, un cambio de formato). `null`: nadie lo juzgó.")
    confianza: str = Field("", description="`high`, `medium` o `low`.")
    razon: str = Field("", description="Por qué importa o no, según el monitor (en inglés, tal como lo entrega).")
    cambios_de_fondo: list[CambioDeFondo] = []
    lineas: list[str] = Field([], description="Las líneas quitadas (-) y agregadas (+), literales.")
    menciona: list[str] = Field([], description="Las entidades (`seia:<id>`…) que nombran esas líneas.")
    con_texto: bool = Field(False, description="Si guardamos el texto de la versión nueva (se ve con `/v1/almacen/"
                                               "diferencia`).")


class CambiosAlmacen(BaseModel):
    desde: str
    total: int
    descartados: int = Field(0, description="Con `importantes=true`: cuántos cambios quedaron fuera por ser ruido "
                                            "según el monitor.")
    cambios: list[CambioRef]


class VersionRef(BaseModel):
    hash: str
    leido: str


class PaginaAlmacen(BaseModel):
    url: str
    fuente: str
    comuna: str = ""
    entidad: str = ""
    titulo: str = ""
    hash: str
    primera: str
    ultima: str
    cambio: str
    lecturas: int
    versiones: int
    historial: list[VersionRef]
    texto: str = Field("", description="El texto vigente, literal: se puede citar con su URL y su fecha.")
    texto_cortado: bool = False


class DiferenciaAlmacen(BaseModel):
    url: str
    versiones: int
    de: VersionRef | None = None
    a: VersionRef | None = None
    quitadas: int = 0
    agregadas: int = 0
    cambios: list[str] = Field(description="Líneas quitadas (-) y agregadas (+).")
    cortado: bool = False
    nota: str = ""


class FuenteAlmacenFila(BaseModel):
    fuente: str
    paginas: int
    versiones: int
    lecturas: int
    con_cambios: int
    desde: str
    hasta: str


class MonitoresAlmacen(BaseModel):
    revisiones: int = Field(0, description="Revisiones de los monitores de Firecrawl ya traídas al almacén.")
    ultima_revision: str = ""
    traida: str = Field("", description="Cuándo se trajeron por última vez.")
    novedades: int = Field(0, description="Cambios que anotaron los monitores.")
    importantes: int = 0
    descartadas: int = Field(0, description="Los que el monitor juzgó como ruido.")


class EstadoAlmacen(BaseModel):
    monitores: MonitoresAlmacen = MonitoresAlmacen()
    existe: bool
    megas: float = 0
    paginas: int
    versiones: int
    con_cambios: int = 0
    fuentes: list[FuenteAlmacenFila]


def _almacen():
    """El almacén, o un 403 en el sitio público: el texto guardado puede nombrar personas."""
    from hif import almacen
    if not almacen.consultable():
        raise NoEncontrado("El almacén de páginas no se consulta en el sitio público.", status=403)
    return almacen


@router.get("/almacen", tags=[TAG_ALMACEN], response_model=EstadoAlmacen, summary="Qué hay guardado",
            responses=NO_PUBLICO, openapi_extra=_extra())
async def almacen_estado() -> dict[str, Any]:
    """Cuántas páginas, versiones y cambios hay por fuente, y entre qué fechas se leyeron."""
    return await run_in_threadpool(_almacen().estado)


@router.get("/almacen/buscar", tags=[TAG_ALMACEN], response_model=BusquedaAlmacen,
            summary="Buscar en lo recolectado", responses=NO_PUBLICO, openapi_extra=_extra(mcp="buscar_paginas"))
async def almacen_buscar(q: Annotated[TextoLibre, Query(max_length=200, description="Palabras: tienen que estar "
                                                                                      "todas. Sin tildes ni mayúsculas.")] = "",
                         fuente: FuenteAlmacen = None, comuna: ComunaAlmacen = None, entidad: EntidadAlmacen = None,
                         limite: Annotated[int, Query(ge=1, le=50)] = 10,
                         desde: Annotated[int, Query(ge=0, le=100_000)] = 0) -> dict[str, Any]:
    """Las páginas que leímos de la web (fichas del SNIFA, expedientes del SEIA, sitios municipales…) que contienen
    las palabras, con un extracto literal, su URL y la fecha en que se leyó. Sin palabras pero con algún filtro, lista
    lo guardado. Es para buscar por tema, lugar o proyecto: nunca para ubicar a una persona."""
    a = _almacen()
    return await run_in_threadpool(lambda: a.buscar(q, fuente=fuente or "", comuna=comuna or "",
                                                    entidad=entidad or "", limite=limite, desde=desde))


@router.get("/almacen/cambios", tags=[TAG_ALMACEN], response_model=CambiosAlmacen, summary="Qué cambió",
            responses=NO_PUBLICO, openapi_extra=_extra(mcp="cambios_paginas"))
async def almacen_cambios(desde: FechaAlmacen = None,
                          fuente: FuenteAlmacen = None, comuna: ComunaAlmacen = None, entidad: EntidadAlmacen = None,
                          limite: Annotated[int, Query(ge=1, le=200)] = 50,
                          importantes: Annotated[bool, Query(description="Dejar fuera lo que un monitor juzgó como "
                                                                         "ruido (`importa: false`).")] = False,
                          ) -> dict[str, Any]:
    """La bitácora de cambios, lo más reciente primero: una fila por cambio visto. Un cambio lo vemos nosotros al
    volver a leer una página, o lo detecta un monitor de Firecrawl (hoy: el buscador del SEIA de Calbuco y Mejillones,
    cada día, y siete sancionatorios graves del SNIFA, cada semana), que además dice si importa y por qué, y entrega
    las líneas que cambiaron. `entidad` también encuentra los cambios que nombran ese proyecto en un listado. Con
    `/v1/almacen/diferencia` se ven las líneas de una página cuyo texto guardamos."""
    a = _almacen()
    return await run_in_threadpool(lambda: a.cambios(desde or "", fuente=fuente or "", comuna=comuna or "",
                                                     entidad=entidad or "", limite=limite, importantes=importantes))


@router.get("/almacen/pagina", tags=[TAG_ALMACEN], response_model=PaginaAlmacen, summary="Una página guardada",
            responses=NO_PUBLICO, openapi_extra=_extra(mcp="leer_pagina"))
async def almacen_pagina(url: UrlAlmacen) -> dict[str, Any]:
    """El texto vigente de la página (literal, hasta 20.000 caracteres), sus fechas y la lista de versiones."""
    a = _almacen()
    r = await run_in_threadpool(a.pagina, url)
    if r is None:
        raise NoEncontrado("Esa página no está en el almacén. Búscala con /v1/almacen/buscar.")
    return r


@router.get("/almacen/diferencia", tags=[TAG_ALMACEN], response_model=DiferenciaAlmacen,
            summary="Qué líneas cambiaron en una página", responses=NO_PUBLICO,
            openapi_extra=_extra(mcp="leer_pagina"))
async def almacen_diferencia(url: UrlAlmacen) -> dict[str, Any]:
    """Las líneas quitadas y agregadas entre las dos últimas versiones guardadas."""
    a = _almacen()
    r = await run_in_threadpool(a.diferencia, url)
    if r is None:
        raise NoEncontrado("Esa página no está en el almacén. Búscala con /v1/almacen/buscar.")
    return r


# ---------- instalación en la app ----------

class _CorsSoloV1:
    """CORS abierto para GET en /v1 (datos públicos); el resto de la app queda como estaba."""

    def __init__(self, app: ASGIApp):
        self.app = app
        self.cors = CORSMiddleware(app, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"],
                                   max_age=3600)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope.get("path", "").startswith("/v1/"):
            await self.cors(scope, receive, send)
        else:
            await self.app(scope, receive, send)


def instalar(app: FastAPI) -> None:
    app.include_router(router)

    @app.exception_handler(NoEncontrado)
    async def _error(_: Request, exc: NoEncontrado) -> JSONResponse:
        return JSONResponse({"error": exc.error, "sugerencias": exc.sugerencias}, status_code=exc.status)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> Response:
        if not request.url.path.startswith("/v1/"):  # las rutas /api siguen como siempre
            return await http_exception_handler(request, exc)
        mensaje = {400: "El cuerpo no es JSON válido.", 404: "No existe esa ruta. Mira /v1/recursos.",
                   405: "Método no permitido en esta ruta."}.get(exc.status_code, str(exc.detail)[:200])
        return JSONResponse({"error": mensaje, "sugerencias": []}, status_code=exc.status_code,
                            headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def _invalido(_: Request, exc: RequestValidationError) -> JSONResponse:
        detalle = [{"campo": ".".join(str(x) for x in e.get("loc", ()) if x not in ("body", "query", "path")) or "-",
                    "problema": str(e.get("msg", ""))[:200]} for e in exc.errors()]
        return JSONResponse({"error": "Parámetros inválidos.", "detalle": detalle}, status_code=422)

    app.add_middleware(_CorsSoloV1)
