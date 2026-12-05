# Mistral AI: todo lo que hay que saber

Resumen de la documentación de Mistral (`docs.mistral.ai`), leída el 5 de diciembre de 2026, para el equipo de Hack Infra Futuro.

## Qué es Mistral, en una frase

**Un proveedor europeo de modelos de lenguaje con API propia: chat, razonamiento, visión, embeddings, OCR y audio, con modelos de pesos abiertos y precios bajos.**

- 19 modelos activos según el catálogo de hoy: 9 generalistas, 2 de embeddings, 2 de OCR, 5 de audio y 1 de moderación. Además sirve modelos de terceros (GLM de Z.ai, DeepSeek).
- La mayoría de sus modelos propios tienen **pesos abiertos** (Apache 2.0), así que también se pueden correr en infraestructura propia (vLLM, TGI).
- Habla español: está entre los idiomas con «rendimiento fuerte esperado», tanto en los modelos de texto como en OCR.

## Los 5 conceptos que explican todo

| # | Concepto | En simple |
|---|---|---|
| 1 | **Studio** | La consola de desarrolladores, https://console.mistral.ai. Ahí se crean las llaves y está el playground |
| 2 | **Modo gratis ≠ API** | El modo gratis **no incluye API**: cada llamada a un modelo responde `402` (código `2314`). Para usar la API hay que activar **pay-as-you-go con créditos prepagados** o tener un plan Pro, Education o Team |
| 3 | **Alias vs. versión fija** | `mistral-small-latest` apunta a la última versión y puede cambiar de comportamiento y precio; `mistral-small-2603` no cambia |
| 4 | **`reasoning_effort`** | El razonamiento se activa por request. Con razonamiento, la respuesta llega como **lista de bloques** (`thinking` + `text`), no como texto |
| 5 | **Formato nativo vs. OpenAI** | `/v1/...` es el formato propio de Mistral. Para el SDK `openai`, el endpoint correcto es `https://api.mistral.ai/openai/v1` |

## Los modelos que más nos sirven

| Modelo | Id | Contexto | USD por millón de tokens (entrada / salida) | Para qué |
|---|---|---|---|---|
| **Mistral Small 4** | `mistral-small-2603` (`mistral-small-latest`) | 256k | 0,15 / 0,60 | **Por defecto en `hif`.** Barato, lee imágenes y razona si se le pide |
| Mistral Large 4 | `mistral-large-4` (`mistral-large-latest`) | 1M | 0,70 / 2,10 (caché 0,07) | Respuestas difíciles; siempre razona |
| Ministral 3 (3B / 8B / 14B) | `ministral-8b-latest`, … | 256k | 0,10–0,20 / 0,10–0,20 | Clasificar o filtrar preguntas rápido y casi gratis |
| Mistral Embed | `mistral-embed` | 8k | 0,10 (solo entrada) | Búsqueda semántica sobre artículos de ley (1024 dimensiones) |
| OCR 4.1 | `mistral-ocr-latest` | — | USD 4 por 1000 páginas | PDF escaneados y capturas → markdown |
| Mistral Moderation 2 | `mistral-moderation-2603` | 128k | **gratis** | Filtrar contenido dañino |

La lista completa, con deprecados, retirados y sus reemplazos, está en **[modelos.md](modelos.md)**.

### Tres hallazgos que cambian lo que planeamos

1. **Una llave nueva no basta: hay que cargar créditos.** En modo gratis la llave se crea y `GET /v1/models` responde bien, pero el chat da `402`. Por eso `hif.services.mistral.check()` hace una llamada real de 1 token, que cuesta del orden de USD 0,000003, en vez de listar modelos. Hay que activar pay-as-you-go en el Admin Panel → Billing y ponerle un **tope de gasto a la llave**.
2. **`mistral-medium-latest` ya está deprecado.** Apunta a Medium 3.5, que se retira el 30-04-2027. Para calidad alta conviene `mistral-large-latest` (Large 4), que además es **más barato** (0,70 / 2,10 contra 1,50 / 7,50).
3. **El razonamiento cambia la forma de la respuesta.** Con `reasoning_effort: "high"`, con Large 4 o con GLM, `message.content` es una lista de bloques. El código que espera un texto (`content or ""`) se rompe; `mistral.text_of()` lo resuelve.

## Cuánto cuesta

| Operación | Precio |
|---|---|
| Chat: Small 4 | USD 0,15 entrada / 0,60 salida por millón de tokens |
| Prompt desde caché (`prompt_cache_key`) | 10 % del precio de entrada |
| Batch (asíncrono) | **50 % de descuento** |
| Endpoint regional (`api.eu` / `api.us`) | +10 % |
| Embeddings (`mistral-embed`) | USD 0,10 por millón de tokens |
| OCR 4.1 | USD 4 por 1000 páginas (USD 5 con anotaciones) |
| Moderación 2 | Gratis |

Como referencia, una respuesta de La Ley Clara con unos 6.000 tokens de entrada (la ley más la pregunta) y 800 de salida cuesta alrededor de **USD 0,0014** con Small 4, unas 700 respuestas por dólar.

## Archivos de esta carpeta

| Archivo | Contenido |
|---|---|
| [README.md](README.md) | Este resumen |
| [como-funciona.md](como-funciona.md) | Toda la mecánica: endpoints, llaves, planes, límites, modelos y alias, parámetros de chat, razonamiento, JSON, function calling, caché, batch, embeddings, OCR, visión, compatibilidad con OpenAI, regiones, errores, MCP y marcado de salidas |
| [modelos.md](modelos.md) | Los modelos activos, deprecados y retirados, con id, contexto, precio y reemplazo (generado con `python scripts/catalogo_mistral.py`) |
| [fuente/llms-full.txt](fuente/llms-full.txt) | La documentación original completa, 10 MB, para buscar con grep |

En [docs/vendor/mistral/](../docs/vendor/mistral/) están `llms.txt` (el índice de la documentación) y `openapi.yaml` (la especificación de todos los endpoints). Se actualizan con `python scripts/fetch.py --docs-only --only mistral`.

## Cómo lo usa hoy el proyecto

- [hif/services/mistral.py](../hif/services/mistral.py) es el cliente REST, con `httpx` y sin SDK. Tiene `ask()`, `chat()`, `embed()`, `models()`, `text_of()` y `check()`. Las llaves (`MISTRAL_API_KEY` y, de forma opcional, `MISTRAL_MODEL`) se declaran en [hif/config.py](../hif/config.py), y el servicio es opcional en `scripts/check.py`.
- [laleyclara/core/llm.py](../laleyclara/core/llm.py) ya acepta `mistral:<modelo>` en `LLM_CADENA`, a través del SDK `openai`. Hay dos detalles pendientes, según esta documentación:
  - Usa `base_url="https://api.mistral.ai/v1"` (formato nativo). Para el SDK `openai`, Mistral indica `https://api.mistral.ai/openai/v1`.
  - Si se activa `LLM_RAZONAMIENTO=high` con Mistral, `content` llega como lista y `_parsear()` falla. Con `none`, o sin la variable, funciona.

## Enlaces

- Documentación: https://docs.mistral.ai (índice para IA: https://docs.mistral.ai/llms.txt)
- Llaves: https://console.mistral.ai/api-keys
- Facturación, consumo y límites: https://admin.mistral.ai
- Precios: https://mistral.ai/pricing
- Referencia de la API: https://docs.mistral.ai/api
- Estado del servicio: https://status.mistral.ai
- Soporte: https://help.mistral.ai
