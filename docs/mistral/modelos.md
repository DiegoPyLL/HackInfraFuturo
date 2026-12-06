# Catálogo de modelos de Mistral

Generado desde https://docs.mistral.ai/models el 2026-12-05 con `python scripts/catalogo_mistral.py`.
**19 modelos activos**, 29 deprecados y 19 retirados. Los precios son de lista, en USD, para la API serverless de Mistral.

- **Estado**: `GA` es estable y sin cambios silenciosos; `Public Preview` y `Labs` pueden cambiar sin aviso.
- **Ids**: el primero es la versión fija; los alias `-latest` o de familia apuntan a la última y pueden cambiar de comportamiento y de precio. Ver [como-funciona.md](como-funciona.md#modelos-alias-y-ciclo-de-vida).
- **Contexto**: entrada más salida, en tokens.
- 🔗 = modelo de terceros servido por Mistral.

## Modelos activos

### Generalistas (texto, imagen, razonamiento, herramientas)

| Modelo | Ids | Estado | Contexto | Precio (USD) | Entra → sale | Pesos |
| - | - | - | - | - | - | - |
| GLM 5.3 🔗 | `zai-glm-5-3`, `zai-glm-5`, `zai-glm-latest` | GA | 1M | entrada 1.4/M tokens · entrada en caché 0.14/M tokens · salida 4.4/M tokens | text → reasoning, text | abiertos (MIT) |
| GLM 5.3 Flash 🔗 | `zai-glm-5-3-flash` | GA | 1M | entrada 0.15/M tokens · entrada en caché 0.03/M tokens · salida 0.5/M tokens | text, image → reasoning, text | abiertos (MIT) |
| GLM-5.4 🔗 | `zai-glm-5-4` | GA | 1M | entrada 1.4/M tokens · entrada en caché 0.14/M tokens · salida 4.4/M tokens | text → text, reasoning | cerrados |
| Ministral 3 (14B) | `ministral-14b-2512`, `ministral-14b-latest` | GA | 256k | entrada 0.2/M tokens · salida 0.2/M tokens | text, image → text | abiertos (Apache 2.0) |
| Ministral 3 (3B) | `ministral-3b-2512`, `ministral-3b-latest` | GA | 256k | entrada 0.1/M tokens · salida 0.1/M tokens | text, image → text | abiertos (Apache 2.0) |
| Ministral 3 (8B) | `ministral-8b-2512`, `ministral-8b-latest` | GA | 256k | entrada 0.15/M tokens · salida 0.15/M tokens | text, image → text | abiertos (Apache 2.0) |
| Mistral Large 4 | `mistral-large-4`, `mistral-large-4-0`, `mistral-large-latest` | GA | 1M | entrada 0.7/M tokens · entrada en caché 0.07/M tokens · salida 2.1/M tokens | text, image → reasoning, text | abiertos (Mistral Ecosystem Open Weight License) |
| Mistral Small 4 | `mistral-small-2603`, `mistral-small-latest` | GA | 256k | entrada 0.15/M tokens · salida 0.6/M tokens | text, image → reasoning, text | abiertos (Apache 2.0) |
| DeepSeek V4.1 Flash 1017 🔗 | `deepseek-v4-1-flash-1017` | Public Preview | 1M | entrada 0.3/M tokens · entrada en caché 0.007/M tokens · salida 1.2/M tokens | text, image → reasoning, text | abiertos (MIT) |

### Embeddings

| Modelo | Ids | Estado | Contexto | Precio (USD) | Entra → sale | Pesos |
| - | - | - | - | - | - | - |
| Codestral Embed | `codestral-embed-2505`, `codestral-embed` | GA | 8k | entrada 0.15/M tokens | text → embeddings | cerrados |
| Mistral Embed | `mistral-embed-2312`, `mistral-embed` | GA | 8k | entrada 0.1/M tokens | text → embeddings | cerrados |

### OCR

| Modelo | Ids | Estado | Contexto | Precio (USD) | Entra → sale | Pesos |
| - | - | - | - | - | - | - |
| OCR 3 | `mistral-ocr-2512` | GA | — | entrada 2/1000 págs. · anotadas 3/1000 págs. | image, document → text, image | cerrados |
| OCR 4.1 | `mistral-ocr-4-1`, `mistral-ocr-4`, `mistral-ocr-latest` | GA | — | entrada 4/1000 págs. · anotadas 5/1000 págs. | image, document → text, image | cerrados |

### Audio

| Modelo | Ids | Estado | Contexto | Precio (USD) | Entra → sale | Pesos |
| - | - | - | - | - | - | - |
| Voxtral Small | `voxtral-small-2507`, `voxtral-small-latest` | GA | 32k | entrada 0.004/min · entrada 0.1/M tokens · salida 0.3/M tokens | audio, text → text | abiertos (Apache 2.0) |
| Voxtral Mini TTS 3 | `voxtral-mini-tts-3-0`, `voxtral-mini-tts-3` | Public Preview | — | entrada 13/M caracteres | text, audio → audio | cerrados |
| Voxtral Mini Transcribe 3 | `voxtral-mini-transcribe-3-0`, `voxtral-mini-transcribe-3`, `voxtral-mini-transcribe-latest` | Public Preview | 32k | entrada 0.0035/min | audio → text | cerrados |
| Voxtral Mini Transcribe Realtime 3 | `voxtral-mini-transcribe-realtime-3-0`, `voxtral-mini-transcribe-realtime-3`, `voxtral-mini-transcribe-realtime-latest` | Public Preview | — | entrada 0.008/min | audio → text | cerrados |
| Voxtral Small Transcribe 3 | `voxtral-small-transcribe-3-0`, `voxtral-small-transcribe-3`, `voxtral-small-transcribe-latest` | Public Preview | 32k | entrada 0.004/min | audio → text | cerrados |

### Moderación y seguridad

| Modelo | Ids | Estado | Contexto | Precio (USD) | Entra → sale | Pesos |
| - | - | - | - | - | - | - |
| Mistral Moderation 2 | `mistral-moderation-2603` | GA | 128k | gratis | text → scores | cerrados |

## Deprecados (siguen respondiendo hasta la fecha de retiro)

| Modelo | Ids | Se retira | Reemplazo | Precio (USD) |
| - | - | - | - | - |
| Ministral 3B | `ministral-3b-2410` | 2025-12-31 | Ministral 3 (3B) | entrada 0.04/M tokens · salida 0.04/M tokens |
| Ministral 8B | `ministral-8b-2410` | 2025-12-31 | Ministral 3 (8B) | entrada 0.1/M tokens · salida 0.1/M tokens |
| OCR | `mistral-ocr-2503` | 2025-12-31 | OCR 4.1 | — |
| Pixtral 12B | `pixtral-12b-2409` | 2025-12-31 | Ministral 3 (14B) | entrada 0.15/M tokens · salida 0.15/M tokens |
| Devstral Small 2 | `labs-devstral-small-2512`, `devstral-small-latest` | 2026-03-31 | Mistral Medium 3.5 | entrada 0.1/M tokens · salida 0.3/M tokens |
| Mistral Small Creative | `labs-mistral-small-creative` | 2026-04-30 | Ministral 3 (8B) | entrada 0.1/M tokens · salida 0.3/M tokens |
| Devstral Medium 1.0 | `devstral-medium-2507` | 2026-05-31 | Mistral Medium 3.5 | entrada 0.4/M tokens · salida 2/M tokens |
| Devstral Small 1.1 | `devstral-small-2507` | 2026-05-31 | Mistral Small 4 | entrada 0.1/M tokens · salida 0.3/M tokens |
| Mistral Large 2.1 | `mistral-large-2411` | 2026-05-31 | Mistral Medium 3.5 | entrada 2/M tokens · salida 6/M tokens |
| OCR 2 | `mistral-ocr-2505` | 2026-05-31 | OCR 4.1 | entrada 1/1000 págs. · anotadas 3/1000 págs. |
| Pixtral Large | `pixtral-large-2411`, `pixtral-large-latest` | 2026-05-31 | Mistral Medium 3.5 | entrada 2/M tokens · salida 6/M tokens |
| Voxtral Mini Transcribe | `voxtral-mini-2507` | 2026-05-31 | Voxtral Mini Transcribe 2 | entrada 0.002/min |
| Mistral Moderation | `mistral-moderation-2411` | 2026-06-30 | Mistral Moderation 2 | entrada 0.1/M tokens |
| Devstral 2 | `devstral-2512`, `devstral-latest`, `devstral-medium-latest` | 2026-07-31 | Mistral Medium 3.5 | entrada 0.4/M tokens · salida 2/M tokens |
| Magistral Medium 1.2 | `magistral-medium-2509`, `magistral-medium-latest` | 2026-07-31 | Mistral Medium 3.5 | entrada 2/M tokens · salida 5/M tokens |
| Magistral Small 1.2 | `magistral-small-2509`, `magistral-small-latest` | 2026-07-31 | Mistral Small 4 | entrada 0.5/M tokens · salida 1.5/M tokens |
| Mistral NeMo | `open-mistral-nemo-2407`, `open-mistral-nemo` | 2026-07-31 | Ministral 3 (8B) | entrada 0.15/M tokens · salida 0.15/M tokens |
| Mistral Small 3.2 | `mistral-small-2506` | 2026-07-31 | Mistral Small 4 | entrada 0.1/M tokens · salida 0.3/M tokens |
| Mistral Medium 3 | `mistral-medium-2505` | 2026-08-31 | Mistral Medium 3.5 | entrada 0.4/M tokens · salida 2/M tokens |
| Mistral Medium 3.1 | `mistral-medium-2508` | 2026-08-31 | Mistral Medium 3.5 | entrada 0.4/M tokens · salida 2/M tokens |
| Leanstral 1.5 | `labs-leanstral-1-5`, `labs-leanstral-2603` | 2026-09-30 | — | gratis |
| OCR 4.0 | `mistral-ocr-4-0` | 2026-09-30 | OCR 4.1 | entrada 4/1000 págs. · anotadas 5/1000 págs. |
| GLM 5.2 | `zai-glm-5-2`, `glm-5-2` | 2026-10-31 | GLM 5.3 | entrada 1.4/M tokens · entrada en caché 0.14/M tokens · salida 4.4/M tokens |
| Codestral | `codestral-2508`, `codestral-latest` | 2026-12-31 | — | entrada 0.3/M tokens · salida 0.9/M tokens |
| Mistral Large 3 | `mistral-large-2512`, `mistral-large-latest` | 2027-04-30 | Mistral Large 4 | entrada 0.5/M tokens · salida 1.5/M tokens |
| Mistral Medium 3.5 | `mistral-medium-3-5`, `mistral-medium-latest` | 2027-04-30 | Mistral Large 4 | entrada 1.5/M tokens · salida 7.5/M tokens |
| Voxtral Mini Transcribe 2 | `voxtral-mini-2602`, `voxtral-mini-latest` | 2027-04-30 | Voxtral Mini Transcribe 3 | entrada 0.003/min |
| Voxtral Mini Transcribe Realtime | `voxtral-mini-transcribe-realtime-2602`, `voxtral-mini-realtime-latest` | 2027-04-30 | Voxtral Mini Transcribe Realtime 3 | entrada 0.006/min |
| Voxtral TTS | `voxtral-mini-tts-2603`, `voxtral-mini-tts-latest` | 2027-04-30 | Voxtral Mini TTS 3 | entrada 16/M caracteres |

## Retirados

Una llamada a un id retirado responde `400 invalid_model` o la contesta su reemplazo, cobrada al precio del reemplazo.

| Modelo | Ids | Retirado | Reemplazo |
| - | - | - | - |
| Mistral 7B 0.3 | `open-mistral-7b` | 2025-03-30 | Ministral 3 (8B) |
| Mistral Large 2.0 | `mistral-large-2407` | 2025-03-30 | Mistral Large 3 |
| Mixtral 8x22B | `open-mixtral-8x22b` | 2025-03-30 | Mistral Small 4 |
| Mixtral 8x7B | `open-mixtral-8x7b` | 2025-03-30 | Mistral Small 4 |
| Codestral Mamba 7B | `open-codestral-mamba` | 2025-06-06 | Codestral 24.05 |
| Codestral 24.05 | `codestral-2405` | 2025-06-16 | Codestral |
| Mistral Large 1.0 | `mistral-large-2402` | 2025-06-16 | Mistral Large 3 |
| Mistral Medium 1.0 | `mistral-medium-2312` | 2025-06-16 | Mistral Medium 3.5 |
| Mistral Small 1.0 | `mistral-small-2402` | 2025-06-16 | Mistral Small 4 |
| Mistral Saba | `mistral-saba-2502`, `mistral-saba-latest` | 2025-09-30 | Mistral Small 4 |
| Devstral Small 1.0 | `devstral-small-2505` | 2025-11-30 | Mistral Medium 3.5 |
| Magistral Medium 1.0 | `magistral-medium-2506` | 2025-11-30 | Mistral Medium 3.5 |
| Magistral Medium 1.1 | `magistral-medium-2507` | 2025-11-30 | Mistral Medium 3.5 |
| Magistral Small 1.0 | `magistral-small-2506` | 2025-11-30 | Mistral Small 4 |
| Magistral Small 1.1 | `magistral-small-2507` | 2025-11-30 | Mistral Small 4 |
| Mistral Small 2.0 | `mistral-small-2409` | 2025-11-30 | Mistral Small 4 |
| Mistral Small 3.0 | `mistral-small-2501` | 2025-11-30 | Mistral Small 4 |
| Mistral Small 3.1 | `mistral-small-2503` | 2025-11-30 | Mistral Small 4 |
| Leanstral | `labs-leanstral-2603` | 2026-06-30 | Leanstral 1.5 |
