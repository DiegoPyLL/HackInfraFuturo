# Cómo funciona Mistral

La mecánica completa de la API de Mistral según la documentación oficial del 5 de diciembre de 2026. Cada sección enlaza a su página original. Para buscar algo que no esté aquí: `grep -n "texto" mistral/fuente/llms-full.txt`.

---

## 1. Llamar a la API

Casi todo es un `POST` con cuerpo JSON a `https://api.mistral.ai/v1/<recurso>`. ([quickstart](https://docs.mistral.ai/getting-started/quickstarts/studio/activate-and-generate-api-key))

```bash
curl https://api.mistral.ai/v1/chat/completions \
  -H "Authorization: Bearer $MISTRAL_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "mistral-small-latest",
    "messages": [{"role": "user", "content": "¿Qué dice el artículo 22 del Código del Trabajo?"}]
  }'
```

La respuesta trae el texto en `choices[0].message.content`, junto con `id`, `model`, `usage` (tokens de entrada y de salida) y `finish_reason` (`stop`, `length`, `tool_calls`…).

**Endpoints que nos importan** (la lista completa está en [docs/vendor/mistral/openapi.yaml](../../docs/vendor/mistral/openapi.yaml)):

| Endpoint | Para qué |
|---|---|
| `POST /v1/chat/completions` | Chat: texto, imágenes, razonamiento, herramientas y JSON |
| `POST /v1/responses` | Lo mismo con el formato Responses de OpenAI, sin estado ([§15](#15-compatibilidad-con-openai-y-responses-api)) |
| `POST /v1/embeddings` | Vectores para búsqueda semántica |
| `POST /v1/ocr` | PDF o imagen → markdown ([§13](#13-ocr)) |
| `POST /v1/moderations`, `/v1/chat/moderations` | Clasificar contenido dañino |
| `POST /v1/fim/completions` | Completar código entre un prefijo y un sufijo (Codestral) |
| `POST /v1/audio/transcriptions`, `/v1/audio/speech` | Voz a texto y texto a voz |
| `GET /v1/models` | Modelos a los que tiene acceso la llave |
| `/v1/files`, `/v1/batch/jobs` | Subir archivos y correr lotes con 50 % de descuento ([§11](#11-batch)) |
| `/v1/agents`, `/v1/conversations`, `/v1/libraries` | Agentes con estado, conectores y bibliotecas de documentos (beta) |

## 2. Autenticación y llaves

([crear llave](https://docs.mistral.ai/getting-started/quickstarts/studio/activate-and-generate-api-key) · [API keys](https://docs.mistral.ai/admin/identity-access/api-keys))

- Las llaves se crean en **Studio**: https://console.mistral.ai/api-keys → `New key`. Se les pone nombre, **fecha de vencimiento** y alcance de conectores.
- La llave completa se muestra **una sola vez**.
- Se manda como `Authorization: Bearer <llave>`. Los SDK y los ejemplos la leen de `MISTRAL_API_KEY`, el mismo nombre que usamos en `.env`.
- Las llaves son **del workspace**. Cada workspace tiene sus llaves, su consumo y sus topes de gasto, pero la facturación es de la organización.
- Una llave ausente, inválida o vencida responde `401` con `{"detail": "Invalid API Key"}`, sin `code`.
- La Admin API (usuarios, workspaces, uso) usa otra llave, con header `x-api-key`, y **solo existe en planes Enterprise**.

## 3. Planes y facturación

([usage limits](https://docs.mistral.ai/admin/billing-usage/usage-limits) · [glosario](https://docs.mistral.ai/resources/glossary))

> **Lo más importante:** el **modo gratis ya no incluye API.** Se puede crear la llave, pero cada llamada a un modelo responde `402` con código `2314` (`You need a subscription to access this API.`). En modo gratis, `GET /v1/models` responde bien, por eso nuestro `check()` hace una llamada de 1 token en vez de listar modelos.

| Modo | API |
|---|---|
| **Free** (por defecto, sin tarjeta) | No. Solo una cuota mensual para probar Vibe y Studio. Los modelos de chat tienen límite `0` |
| **Pay-as-you-go** | Sí. Se paga por token con **créditos prepagados**, sin compromiso mensual. Se activa en el Admin Panel → Billing |
| **Pro, Education, Team** | Sí, con uso mensual incluido. Lo que exceda se cobra de los créditos si pay-as-you-go está activo |
| **Enterprise** | Además: Admin API, Priority Tier y límites a medida |

- Precios de cada modelo: [modelos.md](modelos.md). Página oficial: https://mistral.ai/pricing.
- Se pueden poner **topes de gasto** a la organización, a un workspace, a un grupo, a un usuario o a **una llave** (Admin Panel → Billing → Limits). Al llegar al tope, la API responde `402` (códigos `2309` a `2313`). Conviene ponerle uno a la llave del hackathon.
- El consumo por modelo, por día y por workspace se ve en https://admin.mistral.ai/organization/usage.

## 4. Límites de velocidad

([known limitations](https://docs.mistral.ai/resources/known-limitations) · [usage limits](https://docs.mistral.ai/admin/billing-usage/usage-limits))

- Son **por organización y por modelo**: tener más llaves no da más cupo.
- Se miden por separado **requests por segundo** y **tokens por minuto**. Audio se mide en segundos por minuto y por mes, y OCR en páginas por minuto.
- Los límites propios se ven en https://admin.mistral.ai/plateforme/limits. Para pedir más hay que escribir a soporte con modelos, RPS y tokens esperados.
- Al pasarse, la API responde `429` (código `1300`). Hay que mirar `Retry-After` y los headers `x-ratelimit-limit-*` y `x-ratelimit-remaining-*`.
- Si `x-ratelimit-limit-req-minute` es `0`, la cuenta está en modo gratis: **reintentar no sirve**.
- Los lotes (batch) **no cuentan** contra los límites en tiempo real.

## 5. Modelos, alias y ciclo de vida

([model lifecycle](https://docs.mistral.ai/inference/model-lifecycle))

Cada modelo pasa por estas etapas:

| Etapa | Qué significa | Cambios silenciosos | Aviso antes de retirarlo |
|---|---|---|---|
| **Labs** (prefijo `labs-`) | Experimental, no para producción. Puede ser gratis | Sí | 1 mes |
| **Public Preview** | Casi final; mismo precio que GA | Sí | 1 mes |
| **General Availability** | Estable | **No** | **6 meses** |
| **Deprecated** | Anunciado su retiro; sigue respondiendo | No | — |
| **Retired** | Responde `400 invalid_model`, o lo contesta su reemplazo **al precio del reemplazo** | — | — |

Los modelos de terceros (GLM, DeepSeek) tienen solo 1 mes de aviso.

**Cómo se nombran los modelos:**

| Formato | Ejemplo | Apunta a |
|---|---|---|
| `nombre-latest` | `mistral-small-latest` | La última versión, aunque cambie de generación |
| `nombre-mayor` | `mistral-medium-3` | La última versión menor de esa generación |
| `nombre-mayor-menor` o `nombre-AAMM` | `mistral-medium-3-5`, `mistral-small-2603` | Una versión fija |

> Un alias puede cambiar **el comportamiento y el precio** sin aviso. Para una demo o una evaluación reproducible conviene fijar la versión, por ejemplo `MISTRAL_MODEL=mistral-small-2603`.

Hoy (5 de diciembre de 2026):

- `mistral-small-latest` apunta a **Mistral Small 4**: GA, 256k de contexto, USD 0,15 / 0,60 por millón de tokens (entrada / salida), lee imágenes y razona. Es el modelo por defecto de `hif`.
- `mistral-large-latest` apunta a **Mistral Large 4**: GA, 1M de contexto, USD 0,70 / 2,10, y siempre razona.
- `mistral-medium-latest` apunta a **Mistral Medium 3.5**, que **ya está deprecado** (se retira el 30-04-2027 y lo reemplaza Large 4).
- Los Magistral (razonamiento) están deprecados: hoy se usa `reasoning_effort` con Small 4 o Medium 3.5.

## 6. Chat completions: parámetros

([chat completions](https://docs.mistral.ai/inference/conversations/chat-completion) · [sampling](https://docs.mistral.ai/inference/sampling) · [referencia](https://docs.mistral.ai/api/endpoint/chat))

- `messages`: lista con roles `system` (opcional), `user`, `assistant` y `tool`.
- `max_tokens`: tope de salida. El contexto cuenta **entrada más salida**, y un prompt más largo que el contexto responde `400` (código `3059`).
- `temperature` y `top_p`: con `temperature: 0` hay que mandar `top_p: 1`; si no, responde `400` (código `3054`), y algunos modelos traen `top_p` por defecto menor a 1.
- `stream: true` manda la respuesta por partes (`chat.completion.chunk`). Para recibir el uso de tokens hay que pedir `stream_options.include_usage`. La conexión se corta tras **10 minutos** sin actividad.
- `prompt_cache_key` ([§10](#10-caché-de-prompts)), `reasoning_effort` ([§7](#7-razonamiento)), `response_format` ([§8](#8-salidas-estructuradas)), `tools` y `tool_choice` ([§9](#9-function-calling)).
- `service_tier`: `standard_only` por defecto, o `auto` para usar Priority Tier si el contrato lo incluye (Enterprise).
- `422` significa que un campo sobra o está mal; por ejemplo `store`, que mandan algunos clientes de OpenAI (`Extra inputs are not permitted`). El detalle viene en `detail[].loc` y `detail[].msg`.

## 7. Razonamiento

([reasoning](https://docs.mistral.ai/inference/conversations/reasoning))

Se controla con `reasoning_effort` en el mismo request de chat. Los valores que acepta cada modelo son distintos:

| Modelo | Valores | Si no se manda |
|---|---|---|
| Mistral Small 4 (`mistral-small-2603`), Medium 3.5 | `none`, `high` | — |
| Mistral Large 4 | `low`, `medium`, `high` (no acepta `none`) | `high` |
| GLM 5.3 y 5.3 Flash | `low`, `high`, `max` | — |

Un valor no aceptado responde `400` (código `3051`).

> **Cambia la forma de la respuesta.** Con razonamiento, `message.content` deja de ser un texto y pasa a ser una **lista de bloques**: `{"type": "thinking", "thinking": [...]}` con el razonamiento y `{"type": "text", "text": "..."}` con la respuesta. Con `none` (Small, Medium) vuelve a ser un texto simple. Large 4 y GLM **siempre** devuelven lista. `hif.services.mistral.text_of()` junta solo los bloques `text`.

## 8. Salidas estructuradas

([structured outputs](https://docs.mistral.ai/inference/conversations/structured-output) · [JSON mode](https://docs.mistral.ai/inference/conversations/structured-output/json-mode) · [custom](https://docs.mistral.ai/inference/conversations/structured-output/custom))

**Modo JSON**: `"response_format": {"type": "json_object"}`. El modelo siempre devuelve un JSON válido, pero:

- **Hay que pedir JSON en el prompt.** Si no, el modelo puede quedarse emitiendo espacios sin fin.
- No garantiza ningún esquema.

**Esquema propio** (más confiable, y la opción recomendada):

```json
"response_format": {
  "type": "json_schema",
  "json_schema": {
    "name": "respuesta",
    "schema": { "type": "object", "properties": { "articulo": {"type": "string"} }, "required": ["articulo"] },
    "strict": true
  }
}
```

Con el SDK de Python se le puede pasar un modelo de Pydantic y leer `message.parsed`.

## 9. Function calling

([function calling](https://docs.mistral.ai/inference/conversations/function-calling))

El intercambio tiene cinco pasos: tú defines `tools` (esquemas JSON) → el usuario pregunta → el modelo devuelve `tool_calls` con argumentos → tú ejecutas la función y devuelves un mensaje `role: "tool"` con `tool_call_id` → el modelo responde con ese resultado.

- `tool_choice`: `auto` (por defecto, el modelo decide), `any` (obliga a usar alguna herramienta, pero no elige cuál) o `none`.
- `parallel_tool_calls`: permite varias llamadas en un mismo turno, que pueden llegar en cualquier orden.
- Hasta **128 herramientas** por request. Sus descripciones cuentan como tokens.

## 10. Caché de prompts

([prompt caching](https://docs.mistral.ai/inference/conversations/advanced/prompt-caching))

- Los tokens de un prefijo ya visto se cobran al **10 % del precio de entrada**, salvo que el modelo tenga otro precio de caché (ver [modelos.md](modelos.md)).
- Para aprovecharla hay que mandar el mismo `prompt_cache_key` (un id de conversación o de sesión, **nunca datos personales**) y mantener igual el inicio del prompt: el system prompt y el texto de la ley van primero.
- Lo que se sirvió desde caché aparece en `usage.prompt_tokens_details.cached_tokens`.
- La caché trabaja en bloques de 64 tokens: un prompt de menos de 64 tokens nunca usa la caché. La clave **no garantiza** que haya acierto.

## 11. Batch

([batch processing](https://docs.mistral.ai/inference/batch-processing))

- Cuesta **50 % menos**, es asíncrono y no consume los límites en tiempo real.
- Se sube un `.jsonl` con una línea por request (`{"custom_id": "0", "body": {...}}`) a `/v1/files`, se crea el job en `/v1/batch/jobs` con el endpoint y el modelo, y después se baja el archivo de resultados.
- Límites: hasta 512 MB y **100.000 requests** por lote. El lote se procesa dentro de 24 h y los resultados se pueden bajar durante **24 h**.
- Sirve para evaluaciones masivas, como `scripts/evaluar_citas.py`, si las corremos con Mistral.

## 12. Embeddings

([text embeddings](https://docs.mistral.ai/inference/embeddings/text-embeddings) · [code embeddings](https://docs.mistral.ai/inference/embeddings/code-embeddings))

- `mistral-embed`: vectores de **1024 dimensiones**, hasta 8k tokens de entrada, USD 0,10 por millón de tokens. Lo usa `mistral.embed()`.
- `codestral-embed` para código: permite elegir la dimensión y el tipo de dato.
- `POST /v1/embeddings` recibe `{"model": "mistral-embed", "input": ["texto 1", "texto 2"]}` y devuelve `data[].embedding` con su `index`.

## 13. OCR

([OCR](https://docs.mistral.ai/studio/document-processing/basic-ocr) · [referencia](https://docs.mistral.ai/api/endpoint/ocr))

```bash
curl https://api.mistral.ai/v1/ocr \
  -H "Authorization: Bearer $MISTRAL_API_KEY" -H "Content-Type: application/json" \
  -d '{"model": "mistral-ocr-latest",
       "document": {"type": "document_url", "document_url": "https://www.bcn.cl/…/ley.pdf"},
       "table_format": "markdown"}'
```

- Recibe `document_url` (PDF, PPTX, DOCX…) o `image_url` (PNG, JPG, AVIF…), o un archivo subido a `/v1/files` (hasta 512 MB, que se guarda 30 días).
- Devuelve `pages[]` con el markdown de cada página. `table_format` puede ser `null`, `markdown` o `html`, e `include_image_base64` agrega las imágenes.
- `mistral-ocr-latest` (OCR 4.1) cuesta USD 4 por 1000 páginas, o USD 5 con anotaciones estructuradas. OCR 3 cuesta la mitad.
- Podría leer PDF escaneados de la BCN o las capturas de «Verifica esto», que hoy solo leen Google y Anthropic.

## 14. Visión

([vision](https://docs.mistral.ai/inference/conversations/vision))

- Small 4, Large 4, los Ministral 3 y GLM 5.3 Flash leen imágenes (ver la columna «Entra → sale» de [modelos.md](modelos.md)).
- La imagen va en `messages[].content` como `{"type": "image_url", "image_url": {"url": "https://…"}}` (también acepta el URL directo como texto) o como data URL en base64.
- Hasta 20 MB por imagen, en PNG, JPG, GIF o WEBP.

## 15. Compatibilidad con OpenAI y Responses API

([OpenAI compatibility](https://docs.mistral.ai/inference/conversations/chat-completion) · [Responses API](https://docs.mistral.ai/inference/conversations/responses) · [migración](https://docs.mistral.ai/resources/migration-guides))

- **Endpoint para clientes de OpenAI:** `https://api.mistral.ai/openai/v1` (public preview). Es el que corresponde al SDK `openai`, con `base_url="https://api.mistral.ai/openai/v1"` y la llave de Mistral. Ahí los errores vienen dentro de un objeto `error`, como espera OpenAI.
- `https://api.mistral.ai/v1/chat/completions` usa el **formato nativo de Mistral**, que se parece al de OpenAI pero no es igual: rechaza campos que no conoce, como `store`, y con razonamiento devuelve bloques.
- **Responses API** (`POST /v1/responses`): es el formato Responses de OpenAI, **sin estado** (cada vez se manda todo el historial en `input`). Acepta texto, imágenes, archivos, JSON con `text.format`, funciones, streaming y `reasoning.effort`. Para contar tokens antes de mandar está `POST /v1/responses/input_tokens`.

## 16. Inferencia regional

([regional inference](https://docs.mistral.ai/inference/regional-inference))

| Endpoint | Dónde se procesa | Recargo |
|---|---|---|
| `api.mistral.ai` | Sin región comprometida | No |
| `api.eu.mistral.ai` | Unión Europea y EFTA | +10 % |
| `api.us.mistral.ai` | Estados Unidos | +10 % |

Un endpoint regional solo sirve los modelos alojados en esa región. Las llaves, la facturación y la analítica siguen siendo globales.

## 17. Errores

([error glossary](https://docs.mistral.ai/resources/error-glossary))

La mayoría de los errores tienen esta forma:

```json
{ "object": "error", "message": "Rate limit exceeded", "type": "rate_limited", "param": null, "code": "1300", "raw_status_code": 429 }
```

Hay excepciones: `401` devuelve `{"detail": "Invalid API Key"}`, `422` devuelve `{"detail": [...]}` y el endpoint compatible con OpenAI anida el error dentro de `error`.

| HTTP | `code` | Causa | Qué hacer |
|---|---|---|---|
| 400 | `1500` | Modelo inexistente, mal escrito o ausente | Revisar `model`; `GET /v1/models` lista los válidos |
| 400 | `3051` | Argumento no aceptado (p. ej. un `reasoning_effort` inválido, demasiadas imágenes) | Cambiar el argumento que nombra el mensaje |
| 400 | `3054` | `temperature: 0` con `top_p` < 1 | Mandar `top_p: 1` |
| 400 | `3059` | El prompt supera el contexto | Acortar o dividir |
| 401 | — | Llave ausente, inválida o vencida | Revisar `MISTRAL_API_KEY` |
| 402 | `2314` | **Modo gratis: el plan no incluye API** | Activar pay-as-you-go con créditos |
| 402 | `2308` | Sin créditos | Recargar el saldo o activar la recarga automática |
| 402 | `2303` | Se acabó el uso incluido y pay-as-you-go está apagado | Activar pay-as-you-go |
| 402 | `2309`–`2313` | Se alcanzó un tope de gasto (organización, workspace, grupo, usuario o llave) | Esperar a que se renueve o subir el tope |
| 403 | — / `2305`–`2307` | El plan no incluye el modelo, o la organización está inactiva o bloqueada | Revisar el plan o escribir a soporte |
| 422 | — | Falta un campo, sobra uno o un tipo está mal | Leer `detail[].loc` y `detail[].msg` |
| 429 | `1300` | Límite de velocidad (o límite `0` en modo gratis) | Reintentar con backoff; si el límite es `0`, no sirve |
| 429 / 503 | `3505`, `3801` | El modelo está sin capacidad (no es tu límite) | Reintentar con backoff o usar otro modelo un rato |
| 500 / 502 / 503 / 504 | `1000`, `1100`, `3800` | Falla del servidor o timeout | Reintentar con backoff; ver https://status.mistral.ai |

Para los errores pasajeros (429, 500, 502, 503 y 504), la documentación recomienda **backoff exponencial**: esperar `2^intento + aleatorio` segundos. Los SDK oficiales ya reintentan solos.

## 18. MCP

([MCP](https://docs.mistral.ai/resources/mcp))

Mistral tiene un servidor MCP en `https://api.mistral.ai/mcp` (streamable HTTP, con `Authorization: Bearer <MISTRAL_API_KEY>`). Expone el **workspace de Studio** (agentes, bibliotecas, etc.) como herramientas para un agente. No es para llamar modelos, así que no reemplaza a `hif/services/mistral.py`.

## 19. Marcado de salidas (EU AI Act)

([output marking](https://docs.mistral.ai/resources/ai-act-output-marking) · [watermarking](https://docs.mistral.ai/inference/watermarking))

- Desde el **2 de diciembre de 2026**, Mistral puede marcar lo que genera con una marca de agua estadística en el texto y con Content Credentials (C2PA) en los archivos.
- En la API viene **apagado** y se activa por request con el parámetro `watermarking`.
- `POST /v1/watermarking/detect` y https://mistral.ai/verify/ revisan si un contenido tiene la marca.
- El código, las transcripciones y los resultados de OCR nunca se marcan.

## 20. SDK oficiales

([SDK clients](https://docs.mistral.ai/resources/sdks))

- Python: `pip install mistralai`. La v2 se importa con `from mistralai.client import Mistral` y es la que soporta `reasoning_effort`. La v1 usaba `from mistralai import Mistral`.
- TypeScript: `npm install @mistralai/mistralai`.
- En este repo **no usamos el SDK**: `hif/services/mistral.py` llama a la API con `httpx`, como los demás servicios, para no sumar dependencias.
