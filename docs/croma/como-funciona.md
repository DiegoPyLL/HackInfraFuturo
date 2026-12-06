# Cómo funciona Croma

La mecánica completa de la API y el MCP, según la documentación oficial del 5 de diciembre de 2026. Cada sección enlaza a su página original.

---

## 1. Llamar a un endpoint

Todos los endpoints de datos son **`POST`** a `https://api.croma.run/<país>/<fuente>/<operación>/v<N>`, con un cuerpo JSON. ([quickstart](https://docs.usecroma.com/quickstart))

```bash
curl https://api.croma.run/cl/leychile/norms-search/v1 \
  -H "Authorization: Bearer $CROMA_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{ "query": "protección de datos personales", "type": "ley" }'
```

- Si todo sale bien, la respuesta es `{ "data": … }`. No hay objeto `meta`: el saldo y el id del request vienen en los headers.
- Los prefijos de país son `co`, `pe`, `mx`, `br`, `us`, `cl`, `sv`, `bo`, `jp`, `gt`, `ve` y `global`.
- Los campos siempre van en inglés y en `snake_case`.
- Que no haya resultados **nunca es un 404**. Un registro que no existe devuelve `200` con `found: false`, y una búsqueda sin coincidencias devuelve una lista vacía.

## 2. Autenticación

([authentication](https://docs.usecroma.com/authentication))

- Las llaves se crean en https://platform.usecroma.com. La llave completa se muestra **una sola vez**.
- Se mandan en el header `Authorization: Bearer croma_live_…`. Las de prueba empiezan con `croma_test_…`.
- Las llaves son **de la organización**, no de una persona: el uso, los límites y la facturación son de la organización. Una llave personal recibe `401 personal_api_key_not_allowed`.
- Una llave revocada o mal formada recibe `401 invalid_api_key`.
- `/catalog` y `/openapi` son **públicos** y no piden llave.

## 3. Créditos

([credits](https://docs.usecroma.com/credits))

Cada organización tiene un saldo mensual de créditos según su plan. Hay plan gratis, sin tarjeta, y los precios están en https://usecroma.com/pricing.

| Request | Créditos |
|---|---|
| Live (consulta la fuente en el momento) | 10 |
| Dataset (copia que mantiene Croma) | 1 |
| Lookup | 10 (se cobra como live) |

**Gratis:** las respuestas desde caché (`X-Cache: HIT` o `cache_hit: true`), aunque igual necesitas saldo para que acepten el request; los requests fallidos; consultar el estado de un job; y enviar feedback.

**Headers de saldo en cada respuesta:**

```http
X-RateLimit-Limit: 1500          # créditos que da el plan al mes
X-RateLimit-Remaining: 1490      # lo que queda después de esta llamada
X-RateLimit-Reset: 2026-10-01T00:00:00.000Z
```

Sin saldo, la API responde `402` con `billing_error` / `plan_limit_reached` y un `upgrade_url`. Un administrador también puede ponerle un tope mensual a cada miembro (`402 member_limit_reached`) o restringirle fuentes (`403 source_not_allowed`).

## 4. Límites de velocidad

([rate-limits](https://docs.usecroma.com/rate-limits))

- Son **por organización**: tener más llaves no da más cupo.
- En general, el único límite son los créditos. En el **plan gratis** hay además topes por hora:

| Grupo | Plan gratis | Planes pagados |
|---|---|---|
| Extract y Generate | 60/hora | Sin tope |
| Web Search | 100/hora | Sin tope |
| Research | 10/hora | Sin tope |
| Consultar jobs (`GET /jobs/:id`) | 600/minuto, cupo propio | Igual |
| Feedback | 20/hora | Igual |

- El catálogo marca casi todos los endpoints con `"100 requests / 24h"`, que es el límite diario del plan gratis.
- Al pasarse del límite, la API responde `429 rate_limited` con `Retry-After`.
- Otros headers: `RateLimit-Policy` (formato IETF), `X-Request-Id` (para soporte) y `X-Cache: HIT|MISS`.
- El limitador **deja pasar** los requests si su backend falla. En ese caso no vienen los headers `X-RateLimit-*`, así que no hay que contar con que siempre estén.
- **Reintentar siempre es seguro**: todo es una consulta y nada se escribe. Se puede mandar un `Idempotency-Key` para trazar los reintentos.

## 5. Los tres modos de respuesta

### Dataset

([datasets](https://docs.usecroma.com/datasets))

Croma mantiene una **copia completa y organizada** de la fuente.

- Responde en milisegundos y **nunca** pasa a ser un job asíncrono.
- **Sigue respondiendo aunque la fuente esté caída** o en mantención.
- Busca en todo lo que la fuente ha publicado, no un registro por llamada.
- Cada respuesta trae `as_of`, la fecha hasta la que está al día. Cada dataset se actualiza con su propio calendario.
- Las búsquedas son paginadas y traen siempre los mismos campos:

| Campo | Qué es |
|---|---|
| `results[]` | Los registros de esta página |
| `count` | Cuántos trae esta página |
| `page`, `per_page` | La página y su tamaño (casi siempre `per_page` va de 1 a 50) |
| `total` | Cuántos coinciden. Tiene un tope a partir del cual deja de contar |
| `total_is_exact` | `false` si `total` llegó al tope |
| `total_pages` | Seguir paginando más allá si `total_is_exact` es `false` |

### Live

([live-lookups](https://docs.usecroma.com/live-lookups))

Consulta la fuente **en el momento** de la llamada.

- Trae lo que la fuente dice ahora, un registro por llamada.
- Tarda unos segundos; los más lentos son jobs asíncronos (sección 6).
- Una consulta idéntica reciente puede salir del caché sin costo.
- Si la fuente falla, la API responde `5xx` con `upstream_error` y el código `<fuente>_upstream`. Se puede reintentar.

### Lookup

([datasets#lookups](https://docs.usecroma.com/datasets#lookups))

Lee **un registro por su clave**. La primera vez consulta la fuente y guarda la respuesta; dentro de la ventana de frescura responde desde la copia, y pasada la ventana vuelve a la fuente. Croma también relee las respuestas guardadas con un calendario propio.

- Cada respuesta trae `checked_at` y `served_from`, que puede ser `copy`, `upstream` o `stale` (la fuente no respondió y se usó lo guardado, con una advertencia).
- En Chile solo **SII Mapas** usa este modo, con una ventana de 30 días.

## 6. Jobs asíncronos

([async-jobs](https://docs.usecroma.com/async-jobs))

Algunos endpoints *live* lentos (de Colombia, Perú, México y Brasil; **ninguno de Chile**) funcionan como jobs, y hay tres formas de recibir el resultado:

| Modo | Qué mandas | Qué recibes |
|---|---|---|
| Esperar en línea (por defecto) | Nada, o `Prefer: wait=N` (máximo 55 s) | `200 {data}` si alcanza a terminar; si no, `202` |
| Consultar | `Prefer: wait=0` | `202` al tiro, y después `GET /jobs/:id` hasta que termine (respetando `Retry-After`) |
| Callback | `callback_url` (HTTPS público) en el cuerpo | `202` y después un `POST` a tu URL, firmado con `x-croma-signature: sha256=<hmac>` |

- El envoltorio del job es `{ job: {id, status, endpoint, created_at, finished_at, status_url}, data, error }`.
- Los estados son `queued`, `running`, `completed`, `failed`, `canceled` y `expired`.
- **Por MCP siempre se espera en línea**: la herramienta devuelve el resultado terminado.

## 7. Batch

([batch](https://docs.usecroma.com/batch))

- El cuerpo es `{ "items": [ … ] }`, de 1 a 50 ítems, y cada ítem es el mismo cuerpo que recibe el endpoint individual.
- Siempre responde `200` con `results[]` (en el mismo orden, cada uno con `status`, `data` o `error`, y `cache_hit`) más un `summary`.
- Un ítem mal formado hace fallar **todo** el request con `400`. Un ítem cuya fuente falla falla **solo**.
- Cada ítem cobra como una llamada. Los duplicados se deduplican y el caché es el mismo del endpoint individual.
- Hoy solo existe para Rama Judicial (Colombia).

## 8. Monitores

([monitors](https://docs.usecroma.com/monitors), [monitors-mcp](https://docs.usecroma.com/monitors-mcp), [monitors-sources](https://docs.usecroma.com/monitors-sources))

Un monitor es **una consulta guardada** que Croma corre según un calendario y que manda lo nuevo por correo, a un máximo de 3 destinatarios.

```bash
curl -X POST https://api.croma.run/monitors -H "Authorization: Bearer $CROMA_API_KEY" -H "Content-Type: application/json" -d '{
  "name": "Ley 19.628 cambió",
  "endpoint": "leychile_norm",
  "query": { "norm_id": "141599" },
  "schedule": { "cadence": "source" },
  "recipients": ["equipo@ejemplo.cl"],
  "notify": "on_new",
  "language": "es"
}'
```

- **Qué reporta:** sobre una búsqueda, los resultados nuevos. Sobre un registro, los **cambios** (`changes[]` con `path`, `before` y `after`) y los ítems nuevos en sus listas.
- **Cuándo corre:**
  - `source` corre justo después de que Croma actualiza ese dataset (solo para *dataset*).
  - `hourly`, `daily` (a la hora `at`) o `weekly` (el día `weekday`).
  - Un endpoint *live* solo acepta `daily` o `weekly`, y no se puede revisar más seguido de lo que se actualiza la fuente.
- **La primera ejecución** guarda lo que ya existe (hasta 500 filas) y manda un correo de bienvenida. Desde ahí, solo reporta lo nuevo.
- **Filtro de relevancia:** `relevance` es una instrucción en lenguaje natural que filtra las filas antes de enviarlas. Las descartadas quedan guardadas con `relevant: false`.
- **Gestión:** `GET /monitors`, `GET/PATCH/DELETE /monitors/{id}`, `POST /monitors/{id}/run`, `GET /monitors/{id}/runs` y `GET /monitors/{id}/matches`.
- **Herramientas MCP:** `create_monitor`, `list_monitors`, `get_monitor`, `update_monitor`, `run_monitor`, `list_monitor_matches` y `delete_monitor`.
- **Límites:** 20 monitores por organización, 3 destinatarios cada uno y 500 filas nuevas por ejecución (si hay más, la marca como `truncated`). Crear y gestionar monitores es gratis; cada ejecución cobra como una llamada. Sin saldo, la ejecución queda como `skipped_plan_limit`.
- En Chile se pueden monitorear los 48 endpoints. Ley Chile se revisa a las 06:40, el Poder Judicial entre las 06:00 y las 07:30 y la Contraloría a las 07:30 (hora de Santiago); las llegadas en vivo de Red Movilidad y SII Mapas, a diario o semanalmente (ver [chile.md](chile.md)).

## 9. Conexiones (fuentes que piden iniciar sesión)

([connections](https://docs.usecroma.com/connections), [connections-mcp](https://docs.usecroma.com/connections-mcp), [connections-sources](https://docs.usecroma.com/connections-sources))

Algunas fuentes solo responden a una persona con sesión iniciada: SUNARP en Perú, y DIAN y Bancolombia en Colombia. Para usarlas, se registra **la cuenta propia** una vez como *conexión*.

- Las credenciales se cifran al llegar, solo las abre un servicio aislado y **nunca** se devuelven ni quedan en los logs.
- Desde un agente se usa `<fuente>_connect`, que entrega un enlace a la consola válido por 30 minutos; la persona escribe ahí sus datos, nunca en el chat.
- Si hay varias cuentas, rotan cuando una llega a su cupo diario (SUNARP). En DIAN y Bancolombia cada cuenta lee su propia información, así que hay que indicar `connection_id`.
- **No aplica a Chile.**

## 10. Errores

([errors](https://docs.usecroma.com/errors))

El formato es `{ "error": { "type", "code", "message", "param?", "details?" } }`. Conviene decidir según el **status** y el `code`.

| Status | `code` | Cuándo |
|---|---|---|
| 400 | `invalid_param` | El cuerpo no pasó la validación (ver `param` y `details`) |
| 400 | `too_many_results` | La consulta es demasiado amplia |
| 401 | `invalid_api_key` / `personal_api_key_not_allowed` | Problema con la llave |
| 402 | `plan_limit_reached` / `member_limit_reached` | Sin créditos |
| 403 | `source_not_allowed` | Un administrador bloqueó esa fuente |
| 404 | `endpoint_not_found` / `job_not_found` | No existe el endpoint o el job (nunca significa "sin resultados") |
| 405 | `method_not_allowed` | Los endpoints de datos son `POST` |
| 410 | `endpoint_retired` | Endpoint retirado; el header `Link` indica el sucesor |
| 429 | `rate_limited` | Tope por hora; respetar `Retry-After` |
| 5xx | `<fuente>_upstream` | La fuente del gobierno falló; se puede reintentar |
| 500 | `internal_error` | Error interno |

Para reportar un problema, mandar el `X-Request-Id`.

## 11. Versionado

([versioning](https://docs.usecroma.com/versioning))

- La versión va en la ruta (`/v1`). Dentro de una versión, el contrato **solo crece**: endpoints nuevos, campos opcionales nuevos y valores nuevos en conjuntos abiertos.
- Requiere `/v2` cualquier cambio que rompa: quitar o renombrar campos, cambiar un tipo, volver obligatorio un campo o cambiar un código de error.
- **Deprecación:** se avisa con al menos 90 días en el changelog. Mientras tanto, cada respuesta trae los headers `Deprecation`, `Sunset` y `Link: rel="successor-version"`. Después de la fecha, el endpoint responde `410` por al menos 90 días más.
- Hoy hay dos endpoints deprecados, ninguno de Chile: `/co/siata/v1` y `/mx/scjn/tesis-browse/v1`.
- Las herramientas MCP siguen el mismo calendario que sus endpoints.

## 12. MCP

([mcp-server](https://docs.usecroma.com/mcp-server))

- **URL:** `https://api.croma.run/mcp`, por Streamable HTTP.
- **Autenticación:** los clientes interactivos (Claude, ChatGPT, Cursor) usan OAuth con la cuenta de Croma. Desde código se usa `Authorization: Bearer <la misma llave de la API>`, que comparte créditos y límites.
- **Nombres:** el id del endpoint con `_`, por ejemplo `leychile_norms_search`, `leychile_norm`, `leychile_articles_search`, `pjud_supreme_court_rulings_search` o `contraloria_cl_dictamenes_search`. La lista completa está en [catalogo.md](catalogo.md).
- **Herramientas extra:** las 7 de monitores, `submit_feedback` y las de conexiones. Solo las de monitores y conexiones escriben algo.
- **Plantilla:** [croma-chat-template](https://github.com/croma-ai/croma-chat-template), un chat en Next.js con el AI SDK. Demo en https://chat.usecroma.com.
- Hay plugin para Perplexity (`croma-labs/croma-perplexity`) y se agrega a Claude en un clic desde la página del MCP.

En el proyecto, [hif/mcp.py](../../hif/mcp.py) busca las herramientas por palabras clave (`buscar_herramienta("croma", ("leychile", "norm"))`), así que no depende del nombre exacto.

## 13. Herramientas globales (web)

([guides/global](https://docs.usecroma.com/guides/global/web-search))

| Endpoint | Qué hace | Costo y límite (plan gratis) |
|---|---|---|
| `POST /global/web-search/v1` | Búsqueda web con IA: url, título, autor, fecha, `highlights[]` y `score` | 10 créditos · 100/hora |
| `POST /global/extract/markdown/v1` | Convierte una página en Markdown limpio (`scope: main/full`, `effort: min/standard/max`) | 10 créditos · 60/hora (compartido) |
| `POST /global/extract/json/v1` | Saca un objeto tipado de una página, según un JSON Schema; solo lo que está en la página | 10 créditos · 60/hora (compartido) |
| `POST /global/generate/json/v1` | Genera un objeto (resumen, clasificación) a partir de una página; tratarlo como borrador | 10 créditos · 60/hora (compartido) |
| `POST /global/research/v1` | Informe en Markdown con citas numeradas y la lista de fuentes | 10 créditos · 10/hora |
| GLEIF (3 endpoints) | Identificadores LEI de ~3,4 millones de entidades, con sus matrices | Dataset · 1 crédito |
| World Bank (3 endpoints) | ~1.500 indicadores de América Latina desde 1960, pobreza y Gini | Dataset · 1 crédito |

Extract cumple el mismo rol que Firecrawl en el proyecto: podría servir de respaldo con la misma llave.

## 14. Feedback

([feedback](https://docs.usecroma.com/feedback))

- `POST /feedback` con `{ type: issue|question|request, content, request_id? }`, o la herramienta MCP `submit_feedback`.
- Es gratis, Croma no lo responde y el límite es 20 por hora. No incluir datos personales.

## 15. Croma Legal (otro producto)

([legal/introduction](https://docs.usecroma.com/legal/introduction))

- Es una API distinta, en `https://api.legal.usecroma.com`, con **otras llaves** que se sacan de legal.usecroma.com.
- Sirve para seguir la **cartera de juicios propia** (Colombia): procesos, actuaciones, demandados, analítica y exportaciones a CSV o JSONL de hasta 100.000 filas.
- Tiene su propio MCP con SQL de solo lectura sobre la cartera.
- **No sirve para Hack Infra**: es para clientes que ya tienen juicios cargados en Croma Legal.
