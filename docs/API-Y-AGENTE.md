# La API, el MCP y el agente: qué ofrecemos de verdad

Mapa de lo que tiene «Lo que viene» recopilado, qué se puede ofrecer con eso, cuál es nuestra diferencia y cómo pasar
de una búsqueda con IA a una solución agéntica. Cifras al 6 de diciembre de 2026, de `GET /api/metricas`.

**La forma recomendada de usar la API es por comuna y recurso:** `GET /v1/comunas/ñuñoa/hospitales`. Ver la sección 4.

Documentación de los endpoints: `GET /api/docs` (Swagger UI), `GET /api/redoc` (ReDoc) y `GET /api/openapi.json`,
con la API corriendo (`cd dashboard && npx pnpm dev`, o `python -m hif.zona.api`). FastAPI genera la parte `/v1`
desde sus modelos; las rutas `/api` del globo se describen en [hif/zona/openapi.py](../hif/zona/openapi.py), y
[tests/test_openapi.py](../tests/test_openapi.py) falla si una queda sin documentar.

## 1. Lo que tenemos

**345 de las 346 comunas tienen datos completos** (todas menos Antártica): los 18,5 millones de habitantes del Censo
2024. Las 346 tienen el índice comparativo.

| Qué | Cuánto (345 comunas) | Fuente |
|---|---|---|
| Proyectos evaluados | 65.939 (32.498 aprobados, 493 en calificación) | SEIA |
| Unidades fiscalizables | 22.516 | SMA · SNIFA |
| Fiscalizaciones | 60.085 | SMA |
| Procedimientos sancionatorios | 3.637 (959 en curso), 301.686 UTA en multas | SMA · SNIFA (3.548 fichas leídas con Firecrawl) |
| Derechos de agua | 155.168 | DGA |
| Establecimientos de salud | 22.204 | MINSAL |
| Áreas verdes, relaves, internet fija, comisarías, delitos, calidad del agua, sanitarias, cobertura móvil, luz nocturna | En todas o casi todas (ver la tabla de recursos en la sección 4) | OSM, Sernageomin, SUBTEL, Carabineros, CEAD, DGA, SISS, NASA |
| Registros en total | ~1,07 millones | `GET /api/metricas` |
| Fuentes consultadas en vivo | 69 (planes reguladores de todas las regiones, intercomunales, riesgos, alertas, minería, aeródromos…) | [hif/zona/fuentes.csv](../hif/zona/fuentes.csv) |
| Canales de acción | 12 organismos, con plazo legal y fundamento (Transparencia 20 días hábiles, SMA 60, SISS 30, Sernapesca 10, Lobby 3…) | [hif/zona/actuar.py](../hif/zona/actuar.py) |
| Ley chilena | Ley Chile (BCN) vía Croma, con citas verificadas literalmente | [hif/servidor_mcp.py](../hif/servidor_mcp.py) |

## 2. Nuestra diferencia

Los datos son públicos: cualquiera puede bajar el SEIA o el SNIFA. Lo que no existe en ninguna parte es esto:

1. **El cruce entre promesa e historial.** El SEIA dice qué se aprobó y la SMA qué se fiscalizó y sancionó, pero ningún
   sitio los muestra juntos. Nosotros unimos el proyecto con su unidad fiscalizable, sus fiscalizaciones y sus multas
   (`promesa_vs_historial`, `/api/herramientas/fiscalizacion`).
2. **El futuro de un lugar.** Lo aprobado que todavía no se construye y lo que está en trámite, convertido en escenarios
   del tablero: hoy, con lo aprobado y con lo que está en trámite. De ahí viene el nombre «Lo que viene».
3. **La certeza de cada dato.** Cada dato dice si es ✔ oficial, ≈ aproximado o ? sin confirmar, con su fuente y su fecha.
   El texto de la IA pasa por código antes de mostrarse ([validar.py](../hif/zona/validar.py), [verify.py](../hif/verify.py)):
   una cifra o una cita que no está en los datos se quita. Un agente puede confiar en lo que le damos.
4. **Del hallazgo a la acción.** No terminamos en un dato. Indicamos ante qué organismo acudir, por qué canal, en qué
   plazo legal y con qué fundamento, y entregamos el borrador. Nunca enviamos nada a nombre de la persona.
5. **Lo que no sabemos también se dice.** Cuando falta un dato aparece «Sin dato», con la solicitud de transparencia
   sugerida para pedirlo, y nunca «no hay».

En una frase: **le decimos a cualquier persona o agente qué viene a su barrio, si quienes lo construyen han cumplido
antes y qué puede hacer al respecto, con cada dato comprobable.**

## 3. Lo que podemos ofrecer, y lo que no

| Pregunta | ¿Responde bien? | Con qué |
|---|---|---|
| ¿Qué proyectos vienen cerca de este punto? | Sí, en 345 comunas | `/v1/comunas/{c}/proyectos` |
| ¿Esta empresa o proyecto ha cumplido? | Sí, si está en el SEIA y tiene unidad SMA | `fiscalizacion` |
| ¿Cómo está mi comuna frente a otras? | Sí, en las 346 | `/v1/comunas/{c}/comparar` |
| ¿Qué hospitales, comisarías o plazas hay? | Sí, en 345 comunas | `/v1/comunas/{c}/hospitales`… |
| ¿Cuánto empeoraría el tablero si se construye lo aprobado? | Sí, como escenario | `/v1/comunas/{c}/indicadores` |
| ¿Qué dice la ley sobre esto? | Sí, con cita literal verificada | `chile_law_*`, `verify_citation` |
| ¿A quién reclamo y en qué plazo? | Sí, para 12 organismos | `hallazgo`, `actuar` |
| ¿Qué se respira y de dónde viene? | Indicativo: es un modelo, no una medición | `afectacion` |
| ¿La obra avanzó o cumplió? (satélite) | Indicativo (≈): nunca sirve como prueba | `imagen_satelital` |
| ¿Qué dicen los vecinos? | Todavía no: hay 0 reportes reales | `reportes` |

Límites que hay que decir siempre:
- **Foto del 6 de diciembre.** Lo precargado no se actualiza solo. Lo único que se vigila son dos monitores de
  Firecrawl (el buscador del SEIA de Calbuco y Mejillones, cada día, y siete sancionatorios del SNIFA, cada semana);
  lo que detectan queda en el almacén (sección 6), pero no corrige los datos precargados.
- **Muchas ubicaciones son aproximadas (≈).** En las primeras 52 comunas fue el 47 % de los datos. Cada fila trae su
  certeza, y lo que no tiene coordenadas exactas se cuenta, pero no se filtra por distancia.
- **Datos personales.** El SEIA, SUBPESCA y la DGA traen a personas naturales como titulares. La API `/v1` muestra
  solo los titulares que se reconocen como empresa u organismo; los demás salen como «titular persona natural»
  (`privacidad.titular_publico`). En Calbuco, por ejemplo, se ocultan 135 de 200 titulares de derechos de agua. Nunca
  se cruza ni se busca por persona ([PRIVACIDAD.md](PRIVACIDAD.md)).

## 4. La API por comuna y recurso (`/v1`)

La forma recomendada, para personas y agentes. Se lee como se pregunta: *la comuna y lo que quiero saber*.

```
GET  /v1/comunas                          las 346, con su cobertura
GET  /v1/recursos                         el catálogo: recursos, filtros, acciones y qué significa cada certeza
GET  /v1/comunas/ñuñoa                    ficha: población, índice, recursos y acciones (un agente parte aquí)
GET  /v1/comunas/ñuñoa/hospitales         un recurso
GET  /v1/lugar/hospitales?lat&lon&radio   el mismo recurso alrededor de un punto, aunque cruce comunas
POST /v1/comunas/ñuñoa/preguntar          una acción
GET  /v1/proyectos/seia:308               un proyecto, y /fiscalizacion o /satelite
```

**Recursos** (lectura, sin IA ni gasto, en 345 comunas salvo donde se indica):

| Grupo | Recursos |
|---|---|
| Salud | `salud`, `hospitales`, `cesfam`, `urgencias`, `clinicas` |
| Seguridad | `comisarias`, `delitos` |
| Proyectos | `proyectos`, `unidades-fiscalizables`, `sanciones` (343) |
| Agua | `derechos-agua`, `calidad-agua`, `sanitario` |
| Entorno | `aire`, `areas-verdes` (339), `relaves`, `luz` (344) |
| Conectividad | `internet` (342), `cobertura-movil` |
| Población | `censo`, `indicadores`, `indice` (346), `vivienda` (346: SII en todas; precio de mercado en ~107) |
| Vecinos | `reportes` |

**Acciones** (POST): `preguntar` (con IA: Mistral y Firecrawl), `reclamar` (organismo, canal y borrador; no guarda ni
envía nada), `plan-de-accion` y `comparar` (con el índice, sin IA).

**Parámetros de los recursos:** `?cercanos=true` (incluye lo de las comunas vecinas que trae la precarga), `?q=texto`,
filtros exactos como `?estado=en_tramite` (cada respuesta dice cuáles admite en `filtros_posibles`), `?lat&lon&radio`
(ordena por distancia), `?limite&desde` (paginación) y `?formato=geojson` o `?formato=csv` (planilla para descargar).
Cualquier sitio web puede leer `/v1` con GET (CORS abierto); las acciones POST y las rutas `/api` no.

**La misma envoltura en todas las respuestas**, para que la fuente y la certeza vengan siempre:

```json
{
  "comuna": {"slug": "nunoa", "nombre": "Ñuñoa", "cut": "13120", "datos_al": "2026-12-06"},
  "recurso": "hospitales", "cobertura": "completa", "total": 1, "mostrados": 1,
  "datos": [{"nombre": "Hospital Carabineros", "direccion": "Simón Bolívar 2200", "urgencia": true,
             "certeza": "oficial", "lat": -33.45, "lon": -70.61}],
  "resumen": {"por_categoria": {"hospital": 1}, "fuera_de_la_comuna": 31},
  "fuentes": [{"fuente": "MINSAL · Establecimientos de salud de Chile (febrero 2026)", "certeza": "oficial", "…": "…"}],
  "certeza": "oficial", "no_sabemos": [], "avisos": [], "filtros_posibles": ["prestador"], "siguiente": null
}
```

### Por lugar: un punto o un rectángulo, sin saber la comuna

Lo que otro proyecto tiene casi siempre es una coordenada o lo que se ve en su mapa, no el nombre de una comuna:

```
GET /v1/lugar?lat=-33.4569&lon=-70.5979                        en qué comuna cae el punto y qué se puede pedir ahí
GET /v1/lugar/hospitales?lat=-33.4569&lon=-70.5979&radio=3000  los hospitales a 3 km, crucen o no el límite comunal
GET /v1/lugar/proyectos?bbox=-70.65,-33.47,-70.58,-33.42       lo que cae en el rectángulo (oeste,sur,este,norte)
```

La comuna sale de los límites oficiales precargados (`data/comunas/limites/`, sin red). La consulta junta lo de todas
las comunas que toca la zona, quita lo repetido (las precargas traen también lo de las vecinas) y ordena por distancia
al centro. Cada fila dice en qué `comuna` cae y su `distancia_m`, y `resumen.por_comuna` cuenta cuántas hay en cada
una. Misma envoltura, filtros, paginación (`siguiente`) y formatos (`json`, `geojson`, `csv`) que por comuna.

Solo sirve para los recursos que son puntos en el mapa (`recursos.PUNTUALES`: salud, comisarías, proyectos, unidades
de la SMA, agua, aire, plazas, relaves y reportes). Los que son de toda la comuna (censo, índice, delitos…) responden
400 y dicen dónde pedirlos. La zona tiene tope (radio de 20 km, rectángulo de 30 km de media diagonal, 40 comunas)
para que una consulta no lea medio país: lo más pesado, 20 km en el centro de Santiago, tarda 1 a 2 segundos y ocupa
unos 36 MB. En el MCP es la herramienta `cerca(lat, lon, recurso, radio | bbox)`; sin `recurso`, dice la comuna.

Un nombre mal escrito devuelve 404 con sugerencias («ñuñuoa» ▸ «Ñuñoa», «hospital» ▸ «hospitales»). Para sumar un
recurso basta una entrada en `CATALOGO` de [hif/zona/recursos.py](../hif/zona/recursos.py): aparece solo en la API, en
Swagger y en el MCP.

**En el MCP** (`https://<host>/mcp`, en la misma app que la API), el mismo árbol: la herramienta `comuna` (ficha), la herramienta `consultar(comuna, recurso, filtros…)`,
`proyecto`, `comparar_con`, `reclamar`, `plan_de_accion`, `afectacion`, `inventario`, y la plantilla de recursos
`comuna://{comuna}/{recurso}`. Son pocas
herramientas genéricas que el agente puede explorar, en vez de una por tema.

### Cómo se construye y se valida

Antes de cerrar la API buscamos qué usan los desarrolladores a diario para crear y sanear endpoints (6 de diciembre
de 2026):

| Qué | Para qué | Reputación | Decisión |
|---|---|---|---|
| [FastAPI](https://github.com/fastapi/fastapi) | Crear los endpoints y generar OpenAPI/Swagger desde los tipos | ~105.000 ⭐, MIT, el framework de APIs más usado en Python | **Usado** en `/v1`. Está construido sobre Starlette, así que las rutas `/api` del globo siguen igual |
| [Pydantic v2](https://github.com/pydantic/pydantic) | Validar y limpiar lo que entra y lo que sale | ~30.000 ⭐, MIT, la base de FastAPI | **Usado**: cada parámetro y cuerpo tiene tipo, largo, rango y patrón |
| [Schemathesis](https://github.com/schemathesis/schemathesis) | Probar la API con peticiones generadas desde su OpenAPI, válidas e inválidas | ~3.900 ⭐, MIT | **Usado** en `tests/test_api_v1_fuzz.py` |
| Skill `fastapi-expert` ([Jeffallan/claude-skills](https://github.com/Jeffallan/claude-skills), ~12.600 ⭐, MIT) | Guía para que un agente escriba APIs con FastAPI | Comunidad; Anthropic no publica una skill oficial para esto | **Tomamos su flujo** (esquemas ▸ endpoints ▸ seguridad ▸ pruebas ▸ revisar `/docs`). No la instalamos: su contenido es sobre JWT y bases de datos SQL, que no usamos |

Lo que hace `/v1` con cada petición, antes de tocar los datos ([hif/zona/api_v1.py](../hif/zona/api_v1.py)):

- **Tipos, largos, rangos y patrones** en cada parámetro: la comuna solo admite letras, espacios, puntos, apóstrofes y
  guiones; `lat` y `lon` tienen que caer en Chile; `limite` va de 1 a 1.000.
- **Un parámetro desconocido es un error (422)**, no se ignora: `?estdo=aprobado` avisa en vez de devolver todo sin
  filtrar.
- **Los cuerpos rechazan campos de más**, y los textos libres pierden los caracteres de control y los datos personales
  (RUT, correos y teléfonos, con `privacidad.ocultar_datos`) antes de llegar a la IA o a un borrador.
- **Las respuestas se validan contra su modelo**: lo que no está declarado no sale.
- **Los errores no repiten lo que mandó el cliente** y tienen siempre la forma `{"error", "sugerencias"}` o
  `{"error", "detalle": [{campo, problema}]}`.
- **Titulares**: los que no son empresa u organismo salen como «titular persona natural».

Schemathesis encontró 4 problemas reales mientras armábamos esto, y quedaron corregidos:

1. `lat` sin `lon` daba un 422 que la especificación no podía anunciar. Ahora se ignora y se avisa.
2. Un método equivocado en `/reclamar` respondía `Allow: GET`. La ruta genérica quedó después de las acciones.
3. Un cuerpo que no es JSON daba un 400 sin documentar y con otro formato.
4. Un texto de solo espacios cumplía la especificación, pero quedaba vacío al limpiarlo.

Corre con 30 casos por endpoint en la suite normal; se probó también con 150.

### En el sitio público

Con `ZONA_PUBLICO=1` (el despliegue de [DESPLIEGUE.md](DESPLIEGUE.md)), `/v1` y `/mcp` siguen las mismas reglas que el
globo ([hif/zona/publico.py](../hif/zona/publico.py)):

- No se usa Mistral, Firecrawl ni ElevenLabs: `preguntar` e `investigar_zona` entregan la ficha sin la explicación.
- `preguntar` y `satelite` tienen el tope por IP de `ZONA_TOPE_IP`; `/mcp`, el de `MCP_TOPE_IP_HORA`.
- Los titulares que son personas naturales salen como «titular persona natural», con un solo criterio en la API, en
  `/v1` y en el MCP.
- Memoria: el índice de proyectos guarda solo en qué comuna está cada uno y la caché de archivos está acotada. Con el
  índice cargado la API ocupa unos 110 MB (antes, más de 240), dentro de los 512 MB del servidor.
- Las herramientas de ley (`chile_law_*`, `ask_chile_law`) no dependen de este modo: usan Croma y Claude solo si sus
  llaves están en el servidor, y entonces las limita el presupuesto diario de
  [presupuesto.py](../hif/normativa/presupuesto.py).

### Las rutas `/api/*` (las del globo)

Siguen igual. Esta es su correspondencia con el MCP:

| Endpoint | Herramienta MCP | Gasto |
|---|---|---|
| `POST /api/preguntar` | `investigar_zona` | Mistral, Firecrawl |
| `POST /api/investigar` (NDJSON) | — | Mistral, Firecrawl |
| `GET /api/herramientas/proyectos` | `buscar_proyectos` | — |
| `GET /api/herramientas/indicadores` | `indicadores` | — |
| `GET /api/herramientas/fiscalizacion` | `fiscalizacion` | — |
| `GET /api/herramientas/afectacion` | `afectacion` | — |
| `GET /api/herramientas/imagen_satelital` | `imagen_satelital` | — |
| `GET /api/herramientas/reportes` | `reportes_vecinos` | — |
| `GET /api/comunas` | `comparar_con` | — |
| `GET /api/metricas` | `inventario` | — |
| `POST /api/hallazgo` | `reclamar` | — |
| `POST /api/actuar` | `plan_de_accion` | — |
| `POST /api/comparar` | **falta** | Mistral |
| `POST /v1/comunas/{comuna}/encargo` | `encargo` | Claude o Mistral, Croma |
| `POST /api/mensaje` | — (no se ofrece a agentes: escribe en el mapa público) | — |
| — | `chile_law_*` (8 herramientas) | Croma, Claude (`ask_chile_law`) |
| `/api/salud`, `/api/mapa/config`, `/api/voz/*`, `/api/cielo/*` | — (solo pantalla) | ElevenLabs (voz) |

Estas rutas no tienen modelos Pydantic, así que se describen a mano en [hif/zona/openapi.py](../hif/zona/openapi.py) y se juntan con lo que genera FastAPI en una sola especificación (`/api/openapi.json`, `/api/docs`, `/api/redoc`). Cada operación lleva `x-gasto` y, si existe, `x-mcp`.

## 5. De la búsqueda a la solución agéntica

### Dónde estamos

Hoy, `investigar` es un **flujo fijo**: clasificar ▸ recolectar ▸ armar ficha ▸ explicar. La IA interviene en dos
puntos y el camino es siempre el mismo. Funciona bien para una pregunta, pero no sigue pistas, no recuerda nada y no
actúa por iniciativa propia.

### A dónde vamos

Un agente que **decide qué herramientas usar, sigue pistas y vuelve sobre un caso**. Nuestras garantías actuales son
sus barandas: certeza, verificación de citas, privacidad y nunca enviar a nombre de nadie.

```mermaid
flowchart LR
    P[Persona, municipio<br/>u otro agente] -->|pregunta o encargo| A{Agente<br/>planifica}
    A -->|elige| H[Herramientas<br/>proyectos · fiscalización · indicadores<br/>ley · satélite · comunas]
    H --> A
    A -->|pregunta| M[(Almacén<br/>páginas, versiones,<br/>casos)]
    M --> A
    A --> V[Verificador<br/>cifras y citas contra los datos]
    V -->|lo que pasa| R[Reporte con certeza<br/>y plan de acción]
    V -->|lo que no pasa| A
    W[Monitores<br/>SEIA · SNIFA · web] -->|cambió algo| M
    M -->|cambio relevante<br/>en un caso| A
```

Cuatro encargos que el flujo fijo no puede hacer:

1. **Investigar siguiendo pistas.** «¿Qué viene a Mejillones?» ▸ encuentra un proyecto aprobado ▸ ve que su titular
   tiene sanciones en otra comuna ▸ busca la norma infringida ▸ verifica la cita ▸ lo marca como hallazgo. Hoy cada uno
   de esos pasos existe por separado; falta el bucle que los encadene.
2. **Peritar un proyecto.** Comparar lo que prometió la RCA con las fiscalizaciones, el satélite y los reportes
   vecinales, y entregar hallazgos con certeza. [peritaje.py](../hif/zona/peritaje.py) es la base.
3. **Vigilar.** «Avísame si cambia algo en mi comuna». Los monitores detectan el cambio, el agente decide si importa (por
   ejemplo, se abrió un período de participación ciudadana) y avisa con la acción y su plazo.
4. **Seguir un caso.** La persona envió una solicitud de transparencia. El agente recuerda el plazo de 20 días hábiles y,
   si vence sin respuesta, propone el amparo ante el Consejo para la Transparencia con el borrador listo.

### Qué falta construir, por fases

| Fase | Qué | Por qué |
|---|---|---|
| 1 | ✔ API `/v1` por comuna y recurso, con `comuna`, `consultar`, `proyecto`, `comparar_con`, `reclamar` y `comuna://` en el MCP. ✔ Montado en `/mcp` de la misma API, con `afectacion`, `inventario` y `plan_de_accion`; el servidor se llama `lo-que-viene` | Que todo lo que hace la app lo pueda hacer un agente |
| 2 | ✔ **Almacén** ([hif/almacen.py](../hif/almacen.py), sección 6): cada página leída con Firecrawl queda guardada con su fecha, sus versiones y un índice de búsqueda. `/v1/almacen/*` y, en el MCP, `buscar_paginas`, `cambios_paginas` y `leer_pagina`. ✔ Lo que detectan los monitores de Firecrawl llega solo al almacén ([hif/monitores.py](../hif/monitores.py)), con el juicio de si importa | Dejar de perder lo que se scrapea y poder ver qué cambió |
| 3 | ✔ **Bucle del agente** ([hif/zona/agente.py](../hif/zona/agente.py), sección 7): el modelo con *tool use* sobre 16 herramientas del MCP, con tope de pasos y de gasto, y el verificador como paso obligatorio antes de responder. `POST /v1/comunas/{comuna}/encargo` y, en el MCP, `encargo`. El flujo fijo (`preguntar`) queda como camino rápido para preguntas simples. Falta: probarlo con un modelo real (sección 7) y mostrarlo en la pantalla | Que siga pistas y cruce fuentes por su cuenta |
| 4 | **Casos y vigilancia**: un caso guarda el lugar, el proyecto, las acciones tomadas y sus plazos, y los monitores despiertan al agente cuando algo cambia | Que actúe por iniciativa propia y haga seguimiento |

Lo que no haría:
- **LangChain u otro framework de agentes.** El bucle de *tool use* con el SDK del modelo son unas 200 líneas. Nuestro
  valor está en las herramientas y en el verificador, no en la orquestación.
- **RAG sobre trozos sueltos.** Las preguntas son de lugar y de entidad, así que primero se filtra por comuna, proyecto
  o fecha, y la búsqueda semántica queda solo como complemento dentro del almacén.
- **Buscar por persona.** Solo por empresa, proyecto o lugar.

### Gasto

Por ahora, lo que se puede abrir sin llave es todo lo marcado `x-gasto: ninguno`, que lee datos precargados. Lo que usa
Mistral, Firecrawl o Claude va con tope diario (hoy [presupuesto.py](../hif/normativa/presupuesto.py) cubre Croma y
Claude; falta sumar Mistral y Firecrawl) y, en público, con llave por cliente.

## 5 bis. Las noticias: lo que está pasando ahora

Los datos oficiales llegan con meses de desfase: si alguien pregunta por un corte de agua de esta semana, la respuesta
está en los diarios. [hif/zona/noticias.py](../hif/zona/noticias.py) los busca con Firecrawl en cada investigación
(`POST /api/investigar`, y por ahí también AnIA):

| Búsqueda | Qué trae | Ventana |
|---|---|---|
| La pregunta de la persona + su comuna | Las noticias que la responden | Un mes |
| La comuna | Lo último que se publicó de ella | Un mes |
| La comuna + «emergencia» | Incendios, aluviones, cortes y alertas | Doce meses |

Son 2 créditos de Firecrawl por búsqueda, 6 por investigación; la misma búsqueda no se paga dos veces en una hora.

- **No redacta ninguna IA.** Lo que se muestra es el titular tal como lo escribió el medio, con su bajada si viene, su
  fecha y su enlace. Va marcado «Prensa · no oficial» y nunca se mezcla con los datos oficiales.
- **Qué entra.** A la pregunta: lo que nombra la comuna y, de otras comunas, solo lo del mismo tema (a una pregunta
  por el agua en Vitacura entra «Aguas Andinas detuvo seis plantas», no «Cortes de luz en Osorno»). Al radar de la
  comuna: solo lo que la nombra y toca uno de sus temas. Las redes sociales no cuentan como medio.
- **Dónde se ve.** En «Tu reporte» («En la prensa · no es dato oficial», hasta cuatro), en el detalle de la ficha y en
  el aviso que recibe AnIA, que las cuenta nombrando el medio y la fecha.
- **Sin Firecrawl**, el radar vuelve a la búsqueda web de Mistral (`llm.buscar_web`), como antes.

Dos cosas que conviene saber del buscador (probadas el 7-dic-2026): con `OR` o paréntesis devuelve enlaces de paso de
Google en vez del enlace del diario, y muchos no se pueden resolver, así que las búsquedas van con palabras sueltas; y
a veces responde vacío, por lo que una búsqueda sin resultados se repite una vez y no se guarda en la caché.

**La llave de Firecrawl.** Leer y buscar se hacen con la llave del proyecto, la del `.env` (o `.env.local`), **aunque
haya otra exportada en la shell**. Es la única llave que no sigue la regla general de «lo exportado gana»: la variable
personal de quien desarrolla, la que usa su editor, le quitaba el lugar a la del proyecto. Sin llave en el archivo (un
servidor que solo tiene variables de entorno) se usa la exportada. Si la llave en uso se queda sin créditos (HTTP 402),
se sigue con la siguiente en vez de fallar: primero `FIRECRAWL_API_KEY_RESPALDO` (una llave de otra cuenta, opcional) y
al final la exportada en la shell. El error llega solo si todas están agotadas
([hif/services/firecrawl.py](../hif/services/firecrawl.py)).
Los monitores no cambian de llave: viven en una cuenta y solo esa los ve.

## 5 ter. `/mejoras`: lo que la gente le pide al equipo

En el chat, un mensaje que empieza con `/mejoras` (o `/mejora`) **no va a AnIA**: queda guardado para que el equipo
lo implemente, y el hilo confirma «Tu sugerencia le llegó al equipo». Bajo la caja del chat hay una pista que lo dice,
y al escribir «/» la pista explica a dónde va.

- **Dónde queda:** `data/mejoras.jsonl` (fuera de git), una por línea, con la fecha, el lugar y la pregunta que la
  persona estaba mirando. Se lee con `uv run python scripts/ver_mejoras.py` o con `GET /api/mejoras`.
- **Privacidad:** se quitan RUT, correos, teléfonos y los nombres tras «don», «señora», etc. No se guarda la IP.
- **Sitio público:** se pueden dejar (con tope por IP), pero no leer (`GET` responde 403). En Render el disco se borra
  con cada despliegue: hay que bajarlas antes, o pasarlas a la base de datos de la siguiente iteración.

## 6. El almacén: lo que leemos de la web no se pierde

Antes, lo que traía Firecrawl en una investigación se usaba y se perdía, y las fichas del SNIFA quedaban como archivos
sueltos. Ahora toda lectura pasa por [hif/almacen.py](../hif/almacen.py): el cliente de Firecrawl
([hif/services/firecrawl.py](../hif/services/firecrawl.py)) guarda cada página que lee, sin que quien la pidió tenga
que hacer nada.

**Qué guarda** (un archivo SQLite, `data/almacen.sqlite`, fuera de git; sin servidor ni dependencias):

| Tabla | Qué tiene |
|---|---|
| `paginas` | La URL, la fuente (`snifa`, `seia`, `municipio:…`, `gob:…`, `web:…`), la comuna, la entidad (`snifa:2491`, `seia:308`, `sma:17971`, sacada de la URL), cuándo se leyó por primera y por última vez y cuándo cambió |
| `versiones` | El texto de cada versión distinta, comprimido. Leer dos veces lo mismo no duplica; un texto distinto es una versión nueva |
| `texto` | Índice de búsqueda (FTS5) sobre la versión vigente: sin tildes ni mayúsculas, y «ruido» encuentra «ruidos» |
| `novedades` | La bitácora de cambios: una fila por cambio visto, con quién lo detectó (una lectura nuestra o un monitor), si importa, por qué, y las líneas que cambiaron |
| `revisiones` | Qué revisiones de los monitores ya se trajeron, para no repetirlas |

**Para qué sirve:**

| Pregunta | Cómo |
|---|---|
| ¿En qué sancionatorios se habla de olores, riles o ruido nocturno? | `GET /v1/almacen/buscar?q=…&comuna=…` · MCP `buscar_paginas` |
| ¿Qué páginas tenemos de este proyecto? | `GET /v1/almacen/buscar?entidad=seia:308` (también en `relacionados.paginas` de `/v1/proyectos/{id}`) |
| ¿Qué cambió desde el lunes? | `GET /v1/almacen/cambios?desde=2026-12-01` · MCP `cambios_paginas` |
| ¿Qué cambió que importe, sin el ruido? | `GET /v1/almacen/cambios?importantes=true` (en el MCP es lo que viene por defecto) |
| ¿Qué cambió de este proyecto? | `GET /v1/almacen/cambios?entidad=seia:2169918270`: también encuentra el cambio visto en el listado de la comuna |
| ¿Qué líneas cambiaron en esta ficha? | `GET /v1/almacen/diferencia?url=…` · MCP `leer_pagina(url, diferencia=True)` |
| ¿Qué decía la fuente, literal, para citarla? | `GET /v1/almacen/pagina?url=…` · MCP `leer_pagina` |

Cada resultado trae el extracto **literal**, la URL y la fecha de lectura, que es lo que necesita el verificador de
citas. Si ninguna página tiene todas las palabras, se muestran las que tienen alguna y la respuesta lo dice
(`palabras: "alguna"`).

**Cargar lo que ya estaba en disco** (las 3.537 fichas del SNIFA, sin gastar créditos ni salir a la red):

```bash
uv run python scripts/importar_almacen.py            # data/cache/snifa ▸ data/almacen.sqlite (~65 MB, 1 a 2 minutos)
uv run python scripts/importar_almacen.py --estado   # qué hay guardado
```

**Leer los expedientes del SEIA** (1 crédito de Firecrawl por página, dos por proyecto):

```bash
uv run python scripts/leer_seia.py --ver          # qué leería y cuántos créditos, sin gastar nada
uv run python scripts/leer_seia.py --tope 100     # los proyectos en trámite de todo el país, hasta 100 créditos
uv run python scripts/leer_seia.py --comuna estacion-central --desde 2024 --tope 60
uv run python scripts/leer_seia.py --solo expediente --dias 1 --tope 400   # releer las listas de documentos
```

La precarga trae una fila por proyecto. [hif/lentes/seia_expediente.py](../hif/lentes/seia_expediente.py) guarda lo
que esa fila no trae: **la ficha** (descripción, inversión, estado y cuándo cambió) y **el expediente** (la lista de
documentos: quién presentó qué y cuándo). Es lo que cambia mientras un proyecto se evalúa, así que al releer, el
almacén dice qué documento entró (`/v1/almacen/diferencia`, `/v1/almacen/cambios?entidad=seia:<id>`).

- **Orden.** Primero los proyectos en trámite, que es donde todavía se puede opinar; después los estudios (EIA) antes
  que las declaraciones (DIA), y lo más nuevo primero. `--tope` es obligatorio y la corrida se puede cortar y retomar.
- **Las páginas se llenan solas después de abrirse** (la lista de documentos siempre; la ficha, a veces). No se espera
  un tiempo fijo: se espera a que aparezca el elemento que trae el contenido. Si una llega a medias, se reintenta una
  vez y, si sigue así, no se guarda: quedaría como una versión y la lectura siguiente parecería un cambio.
- **Lo que no se guarda.** Los menús, la firma electrónica de la página (cambia sin que cambie el expediente), los
  datos de contacto del titular, su representante y su consultor, y el nombre de la persona encargada en el SEA. En la
  lista de documentos, quien remite o recibe queda con su nombre solo si es un organismo o una empresa; si no, como
  «persona natural».
- **Límite.** Un proyecto que cruza varias comunas queda anotado en una sola (la primera por orden alfabético): se
  encuentra por `entidad=seia:<id>` o por palabras, no siempre por comuna.

**En el mapa.** Al tocar un proyecto del SEIA, su ficha muestra «Expediente en el SEIA»: el estado, la inversión,
cuántos documentos tiene, los últimos con su enlace, los que entraron desde la lectura anterior y de qué se trata
([Expediente.tsx](../dashboard/src/globo/Expediente.tsx)). Sale de `GET /api/proyecto/expediente?id=seia:<id>`, que lee
el almacén sin salir a la red. Si el proyecto no se ha leído, o es el sitio público, la ficha queda como antes.

**Traer los dictámenes de la Contraloría** (con Croma: 1 crédito por búsqueda de 20 resultados y 1 por dictamen):

```bash
uv run python scripts/leer_contraloria.py --tope 300                  # los temas de siempre, desde 2018
uv run python scripts/leer_contraloria.py --tema "humedal urbano" --tope 40
```

[hif/lentes/contraloria.py](../hif/lentes/contraloria.py) busca diez temas (permiso de edificación, plan regulador
comunal, Dirección de Obras, recepción definitiva, evaluación de impacto ambiental…) y guarda cada dictamen con su
ficha (fecha, materia, normas en que se basa, si genera o aplica jurisprudencia, su estado, los dictámenes que cita y
los que lo modificaron) y el texto completo. Un dictamen puede quedar reconsiderado: al traerlo de nuevo, el almacén
lo muestra como cambio. No se guardan el destinatario ni las iniciales de los abogados, y del texto se quitan los
nombres que vienen tras «don», «doña» o «señor». La comuna se saca de la materia o del texto cuando la nombra.
Se leen con Croma y no con Firecrawl porque Croma ya los tiene ordenados; para una página cualquiera, el lector de
Croma cuesta 10 créditos y Firecrawl 1.

**Respaldo.** `almacen.respaldar()` deja una copia en `data/respaldos/almacen-AAAAMMDD.sqlite`, una por día, y conserva
las tres últimas. `leer_seia.py` y `leer_contraloria.py` la hacen antes de escribir. Es una copia en el mismo disco: protege de un archivo dañado
o borrado por error, no de perder el computador.

**Datos personales.** Al guardar se quitan RUT, correos y teléfonos. Los nombres no se pueden quitar de forma
confiable, así que el almacén **no se consulta en el sitio público** (`ZONA_PUBLICO=1` responde 403) y la búsqueda es
por tema, lugar o proyecto, nunca para ubicar a una persona. El archivo no va al repo ni a la imagen de Docker.

### Los monitores: los cambios llegan solos

Un monitor de Firecrawl es una lista de páginas que Firecrawl vuelve a leer con un horario. En cada revisión dice qué
páginas cambiaron y, contra el objetivo que le escribimos, si el cambio importa. Hay dos, en la cuenta de Firecrawl
del proyecto:

| Monitor | Qué mira | Cada cuánto | Qué le pedimos que avise |
|---|---|---|---|
| SEIA: proyectos nuevos | El buscador del SEIA de Calbuco y de Mejillones (2 páginas) | Todos los días, 08:00 | Un proyecto nuevo o un cambio de estado. Que ignore el contador de días legales |
| SNIFA: casos abiertos graves | 7 fichas de sancionatorios de esas dos comunas | Los domingos | Un documento nuevo, un cambio de estado o una multa |

[hif/monitores.py](../hif/monitores.py) baja las revisiones que faltan y deja en el almacén **el texto** que leyó el
monitor (una versión más de la página) y **el cambio** en la bitácora: las líneas quitadas y agregadas, si importa
(`importa`), por qué (`razon`) y qué proyectos nombran esas líneas (`menciona`). Es solo lectura de lo que el monitor
ya hizo: **no gasta créditos**, y traer dos veces lo mismo no duplica.

- **Solo:** la app lo hace al partir y cada 6 horas (`MONITORES_CADA_H`; `0` lo apaga). No corre en el sitio público.
- **A mano:** `uv run python scripts/traer_monitores.py --cambios`.

Ejemplo real, del 7 de diciembre: el buscador de Mejillones cambió y el monitor lo juzgó como ruido, porque solo
avanzó el contador de días de dos proyectos. Queda anotado con `importa: false`, y `?importantes=true` lo deja fuera.

**Cuatro límites de los monitores:**

1. Firecrawl conserva el *texto* de cada lectura cerca de un día, y el *cambio* (líneas y juicio) entre 30 y 90 días.
   Si pasa más de un día sin traerlos, el cambio se anota igual, pero sin el texto completo de esa versión
   (`con_texto: false`). `scripts/traer_monitores.py --releer` lo recupera leyendo la página de nuevo, a un crédito
   por página.
2. Vigilan dos comunas y siete expedientes, no las 345 comunas. Agregar páginas es editar el monitor en Firecrawl
   (cada página revisada cuesta un crédito por revisión).
3. El juicio de «importa» lo hace el modelo de Firecrawl contra el objetivo escrito, y su razón viene en inglés. Es
   una ayuda para ordenar, no una verdad: lo descartado se guarda igual y se puede revisar.
4. Los monitores viven en la cuenta de Firecrawl que los creó. Con la llave de otra cuenta en `FIRECRAWL_API_KEY`
   no aparece ninguno y no llega nada (el script y el registro de la app lo dicen). Para los monitores, una llave
   exportada en la shell le gana a la del `.env`; para leer y buscar es al revés (sección 5 bis).

Un monitor y la app pueden leer la misma página con opciones distintas, y entonces el texto sale con otro formato.
Eso no cuenta como cambio: cada versión guarda qué lector la produjo, y un cambio se mide contra lo que vio ese mismo
lector la vez anterior.

**Lo que no hace todavía:** no hay búsqueda semántica, es por palabras. Nadie recibe un aviso cuando un monitor
detecta algo importante: queda en la bitácora para quien pregunte (el aviso es parte de la fase 4). `ALMACEN=0` apaga
el almacén y `ALMACEN_DB` cambia el archivo.

## 7. El agente investigador: un encargo, no una pregunta

`preguntar` es un flujo fijo: siempre los mismos pasos. Sirve para una pregunta y es rápido. Un **encargo** es otra
cosa: «¿qué proyectos están en calificación y qué historial tienen sus titulares?» necesita que alguien decida qué
leer según lo que va encontrando. Eso hace [hif/zona/agente.py](../hif/zona/agente.py).

```mermaid
flowchart LR
    E[Encargo<br/>+ comuna] --> M{Modelo}
    M -->|pide| H[16 herramientas del MCP<br/>comuna · consultar · proyecto · fiscalizacion<br/>almacén · ley · reclamar · plan]
    H -->|resultado f1, f2…| M
    M -->|responder| V[Verificador<br/>por código]
    V -->|no calza: una corrección| M
    V -->|calza| R[Hallazgos verificados<br/>con su lectura y su certeza]
    V -->|sigue sin calzar| D[Se elimina<br/>y se dice]
```

**Las tres piezas** (unas 800 líneas en total, sin ningún framework de agentes):

| Pieza | Qué hace | Dónde |
|---|---|---|
| Herramientas | Las mismas del servidor MCP, con el esquema que ve un agente de afuera, su presupuesto diario y sus reglas de privacidad. Quedan fuera las que son otro agente (`investigar_zona`, `ask_chile_law`) y `verify_citation`: verificar no es trabajo del modelo | `PERMITIDAS` en [agente.py](../hif/zona/agente.py) |
| Topes | 10 turnos para leer y US$ 0,50 de gasto del modelo (`AGENTE_MAX_PASOS`, `AGENTE_MAX_USD`; el encargo puede pedir menos). Al llegar al tope de pasos, o al 75 % del de gasto, deja de leer y responde con lo que tiene. Al 125 % no hay un turno más. El gasto también cuenta en el presupuesto diario (`MCP_TOPE_USD`) | [agente.py](../hif/zona/agente.py) |
| Verificador | La única forma de responder es la herramienta `responder`, y cada hallazgo se revisa con código | [verificador.py](../hif/zona/verificador.py) |

**Qué revisa el verificador, hallazgo por hallazgo:**

1. Que cite al menos una lectura de esta investigación, y que no sea un error de herramienta. Solo se afirma lo leído.
2. Que **cada cifra** esté en esas lecturas: un monto, una fecha, un id, un porcentaje. Acepta otro separador de
   miles y el redondeo a los decimales con que se escribe; no acepta sumas ni promedios que la lectura no traiga.
3. Que la **cita** literal, si trae una, esté en la lectura (sin contar tildes, mayúsculas ni signos de formato).
4. Que cada **enlace** esté en la lectura.
5. Que la **certeza** no supere la de la fuente: un reporte de vecinos nunca sale como «oficial», y la afectación del
   aire, que es un modelo, sale como «aproximado».

Lo que no pasa vuelve al modelo **una vez**, con el detalle, para que lo corrija. Si vuelve a fallar se elimina, queda
en `descartados` con el motivo y la respuesta lo avisa. El resumen se revisa igual; si no pasa, se reemplaza por los
hallazgos verificados.

**Lo que el verificador no ve**, y hay que decirlo: no revisa el razonamiento. Si el modelo junta dos datos ciertos en
una conclusión que no se sigue, pasa. Tampoco revisa los números chicos escritos en palabras («tres proyectos»), y un
número chico en cifras («3») casi siempre calza con algo. Atrapa cifras, citas y enlaces inventados, que es el error
que más daño hace; para lo demás, cada hallazgo muestra las lecturas en que se apoya, y con ellas se puede repetir la
consulta.

**El modelo** está detrás de una interfaz ([hif/zona/cerebros.py](../hif/zona/cerebros.py)), porque el bucle, las
herramientas y el verificador no dependen de él:

| Modelo | Credencial | Precio (entrada / salida por millón de tokens) |
|---|---|---|
| Claude Opus 5.5 (`claude-opus-5-5`) | `ant auth login`, o `ANTHROPIC_API_KEY` | US$ 4 / 20, con caché de prompts |
| Cerebras (`gpt-oss-120b`; `CEREBRAS_MODEL` lo cambia) | `CEREBRAS_API_KEY` | US$ 0,35 / 0,75. No es gratis: da US$ 5 de crédito por 30 días y pide un medio de pago |
| Mistral Large (`mistral-large-latest`) | `MISTRAL_API_KEY` | US$ 0,70 / 2,10 |
| Otro servicio con el formato de OpenAI (OpenRouter, Groq, GitHub Models, Ollama en el equipo) | `AGENTE_COMPATIBLE_URL`, `AGENTE_COMPATIBLE_MODELO` y, si hace falta, `AGENTE_COMPATIBLE_LLAVE` | No lo sabemos: el costo sale en 0 y el tope que frena es el de pasos |

Se usa el primero de esa lista que tenga credencial; `AGENTE_MODELO=claude|cerebras|mistral|compatible` fuerza uno.
`GET /api/salud` dice cuál se usaría (`investigador`).

Dos cosas del plan de prueba de Cerebras que el agente ya considera: admite 5 consultas por minuto con
`gpt-oss-120b` (si responde «demasiadas consultas», el agente espera y reintenta hasta cuatro veces), y su contexto es
de unos 65 mil tokens (el agente deja de leer cuando la conversación llega al 60 % de eso).

**Sobre los modelos gratis** (revisado el 7 de diciembre de 2026): ninguno de los que miramos es gratis sin letra
chica. Cerebras pide medio de pago. OpenRouter da 50 consultas al día en sus modelos `:free` (unos 4 o 5 encargos).
Google AI Studio es gratis, pero fuera de Europa usa lo que recibe para mejorar sus modelos, y el agente lee páginas
del almacén que nombran personas: con ese servicio habría que quitarle las herramientas del almacén. Un modelo en el
propio equipo (Ollama) es gratis y privado, pero con 8 GB de tarjeta de video solo entran modelos chicos.

**Cómo usarlo:**

```bash
uv run python scripts/encargo.py --modelo        # qué modelo lo movería, sin gastar
uv run python scripts/encargo.py "¿Qué proyectos están en calificación y qué historial tienen?" --comuna Mejillones
```

```http
POST /v1/comunas/mejillones/encargo
{"encargo": "¿Qué proyectos están en calificación y qué historial tienen?", "max_pasos": 8, "max_usd": 0.30}
```

La respuesta trae `estado` (`verificado`, `parcial` o `sin_respuesta`), `respuesta`, `hallazgos` (cada uno con su
certeza, su cita y las lecturas en que se apoya), `descartados`, `no_sabemos`, `acciones`, `lecturas` (todo lo que
leyó, en orden), `verificacion` (cuántos hallazgos y cifras se revisaron) y `costo_usd`. En el MCP es la herramienta
`encargo`. No corre en el sitio público.

**Estado al 8 de diciembre de 2026: probado con un modelo real.** Encargo: «¿Qué proyectos están en calificación
ambiental y qué historial de fiscalización tienen sus titulares?», en Mejillones, con tope de 6 pasos y US$ 0,25.

- La cuenta de Mistral del proyecto sigue sin saldo (402). El agente lo notó en el primer turno y empezó de nuevo con
  Gemini (`gemini-2.5-flash`, la misma llave `GOOGLE_API_KEY` del respaldo de redacción): `cerebros.ConRespaldo`.
- Usó 8 turnos: `comuna`, cinco `consultar` (proyectos, unidades fiscalizables, sanciones) y la respuesta. Leyó 6 fuentes.
- Costó US$ 0,05 (142 mil tokens de entrada, 65 mil de ellos de la caché).
- El verificador hizo su trabajo: de 2 hallazgos dejó 1 y eliminó el otro porque su cita literal era demasiado corta
  para comprobarla; corrigió una cifra. La respuesta salió como `parcial`, con el aviso.

Lo que la corrida enseña: con Gemini Flash el camino funciona, pero el modelo cita mal y pierde hallazgos buenos en el
verificador. Con un modelo mejor (Claude, o Mistral Large con saldo) deberían pasar más. Los adaptadores de Mistral y
Cerebras siguen sin recibir una respuesta real.

**Lo que no hace todavía:** no tiene pantalla (se usa por la API, el MCP o el script); no decide solo entre el camino
rápido y el encargo (lo elige quien llama); no recuerda encargos anteriores ni hace seguimiento, que es la fase 4.

## 8. Conectar un agente de otro: llaves, qué gasta cada herramienta y tres servidores

Para que un agente nuestro consulte la API bastaba con lo anterior. Para abrirla a agentes de otras personas faltaban
tres cosas, hechas el 8 de diciembre de 2026.

### Llaves por usuario, con tope diario (`hif/llaves.py`)

```bash
python scripts/llaves.py crear --nombre "Agente de Diego"              # 5.000 peticiones y 20 con IA al día
python scripts/llaves.py crear --nombre "Prueba" --tope-dia 200 --tope-ia 0
python scripts/llaves.py listar                                        # las llaves y su uso de hoy
python scripts/llaves.py revocar ab12cd34
```

La llave (`lqv_<id>_<secreto>`) se muestra una sola vez: en `data/llaves.sqlite` queda solo su huella. Se manda de
cualquiera de estas formas, a `/v1` y a `/mcp*`:

| Cómo | Para quién |
|---|---|
| `Authorization: Bearer lqv_…` | un agente o un script |
| `X-API-Key: lqv_…` | lo mismo, donde `Authorization` ya está ocupada |
| `https://<host>/mcp/lugares?llave=lqv_…` | clientes MCP que solo dejan pegar una dirección (claude.ai) |

- **`API_LLAVES=opcional`** (por defecto): sin llave se entra igual, con los topes por IP de siempre. Una credencial que
  se manda tiene que ser válida: si no, 401.
- **`API_LLAVES=exigir`**: `/v1` y `/mcp*` responden 401 sin llave. Es lo que va en un sitio abierto a agentes de otros.
  La pantalla (`/api/*`) no usa llave.
- **Topes por llave y por día** (hora de Chile): `tope_dia` peticiones en total y `tope_ia` llamadas que gastan nuestro
  modelo (`preguntar` y `encargo` en `/v1`; `ask_chile_law`, `investigar_zona` y `encargo` en el MCP). Pasado un tope,
  429 con `Retry-After` hasta la medianoche; lo que no gasta sigue disponible si el tope pasado es el de IA. Cada
  respuesta dice cuánto queda: `X-Cupo-Restante` y `X-Cupo-IA-Restante`.
- Quien trae llave no pasa por los topes por IP (un agente en la nube cambia de IP o comparte una).
- En la bitácora queda como `llave:<id>`; la llave misma nunca se guarda, ni la de la URL.
- En un servidor sin disco que dure (Render gratis), las llaves van en `API_LLAVES_FIJAS` (`scripts/llaves.py fijas`
  imprime el JSON, que solo trae huellas) y el uso del día se cuenta en memoria.

Lo que las llaves **no** cambian: en el sitio público (`ZONA_PUBLICO=1`) no se llama a ningún modelo ni se consulta
el almacén, con llave o sin ella. Abrir la IA o el almacén a quien tenga llave es una decisión aparte.

### Cada herramienta dice si solo lee y qué gasta

Todas las herramientas del MCP llevan las anotaciones estándar (`readOnlyHint`, `destructiveHint`, `idempotentHint`,
`openWorldHint`), un título, `_meta.costo` y una línea al final de su descripción. Con eso, un cliente como Claude o
ChatGPT sabe cuáles puede llamar sin preguntar y cuáles con cuidado.

| `costo` | Qué significa | Herramientas |
|---|---|---|
| `gratis` | datos precargados, ~1 s | `comuna`, `consultar`, `cerca`, `proyecto`, `fiscalizacion`, `comparar_con`, `reclamar`, `plan_de_accion`, `inventario`, `reportes_vecinos`, `buscar_paginas`, `cambios_paginas`, `leer_pagina` (y las antiguas por lente) |
| `en_vivo` | gratis, pero consulta servicios públicos en el momento: segundos | `tu_cuadra`, `interpretar_cuadra`, `simular_edificio`, `afectacion`, `imagen_satelital` |
| `creditos` | créditos de Croma, con tope diario compartido | `chile_law_*`, `verify_citation` |
| `ia` | nuestro modelo: tokens y de 30 s a 2 min; con tope por llave | `ask_chile_law`, `investigar_zona`, `encargo` |

Una herramienta nueva tiene que declarar su costo en `COSTOS` (`hif/servidor_mcp.py`): una prueba falla si no.

### Tres servidores: todo, solo ley, solo lugares

| Dirección | Qué trae | Para qué |
|---|---|---|
| `/mcp` | las 31 herramientas | compatibilidad: lo que ya estaba conectado sigue igual |
| `/mcp/ley` | las 8 de ley chilena | un agente legal |
| `/mcp/lugares` | 19 de lugares | un agente de territorio |

`/mcp/lugares` deja fuera las cuatro herramientas antiguas por lente, porque otra hace lo mismo mejor:
`buscar_proyectos` ▸ `cerca(lat, lon, recurso="proyectos")`; `indicadores` ▸ `consultar(comuna, "indicadores")`;
`comparar_comunas` ▸ `comparar_con`; `investigar_zona` ▸ `encargo`. Cada servidor tiene sus propias instrucciones de
entrada; las de lugares dicen por dónde empezar según lo que se tenga (un punto, una comuna, un proyecto), qué
herramientas gastan y que nunca se busca a una persona. Por stdio: `python -m hif.servidor_mcp --solo ley|lugares`.

### Los datos son una foto, y ahora lo dicen

Cada respuesta por comuna trae `comuna.datos_al` y `comuna.antiguedad_dias`. Las instrucciones del MCP le piden al
agente decirlo cuando importa (el estado de un proyecto puede haber cambiado).

**Pendiente, sin decidir:** actualizar lo precargado solo (hoy se corre a mano con los `scripts/precargar_*.py`), y
abrir el almacén en el sitio público, que depende de pasarlo a una base de datos en la nube y de qué hacer con los
nombres de personas que guarda.
