# Croma: todo lo que hay que saber

Resumen de **toda** la documentación de Croma (`docs.usecroma.com`), leída el 5 de diciembre de 2026, para el equipo de Hack Infra Futuro.

## Qué es Croma, en una frase

**Una API y un servidor MCP que entregan datos oficiales de gobiernos (leyes, fallos, registros de empresas, sanciones, licitaciones) como JSON tipado, con una sola llave.**

- 12 países o ámbitos, **158 fuentes** y **470 endpoints** según el catálogo vivo de hoy. La página de introducción dice 145 y 436, porque está desactualizada.
- Cada endpoint es también una **herramienta MCP**, así que Claude o cualquier agente lo puede llamar directo.
- Es sponsor de Hack Infra. Para todos: 1 mes Hobby (20.000 créditos). Premios: 1.º lugar 3 meses Pro por integrante; 2.º y 3.º, 2 meses Standard. Ver [docs/BASES.md](../docs/BASES.md).

## Los 5 conceptos que explican todo

| # | Concepto | En simple |
|---|---|---|
| 1 | **Dataset** (1 crédito) | Croma guarda una copia completa de la fuente y la actualiza sola. Responde en milisegundos, aunque la fuente esté caída, y cada respuesta trae `as_of`, la fecha hasta la que está al día. **Todo Chile funciona así.** |
| 2 | **Live** (10 créditos) | Croma consulta la fuente en el momento. Es más lento, depende de la fuente y trae un dato por llamada. |
| 3 | **Lookup** (10 créditos) | Un punto intermedio: la primera vez lee la fuente y guarda la respuesta; las siguientes, dentro de un plazo, responden desde la copia. |
| 4 | **Monitor** | Una búsqueda guardada que Croma vuelve a correr sola y que manda por correo lo nuevo o lo que cambió. Ejemplo: avisar cuando cambie una ley. |
| 5 | **MCP** | `https://api.croma.run/mcp`, que se usa con la misma llave que la API. Las herramientas se llaman como el endpoint, por ejemplo `leychile_norm`. |

## Lo que más nos sirve en Chile

Chile tiene **11 fuentes y 48 endpoints**. Casi todos son *dataset* y cuestan 1 crédito:

| Fuente | Qué trae | Volumen |
|---|---|---|
| **Ley Chile (BCN)** | Leyes, códigos, DFL, DL, decretos y tratados. Texto vigente artículo por artículo, **historial de versiones** y qué normas la modificaron | Toda la base de BCN |
| Poder Judicial | Fallos de la Suprema, las Cortes de Apelaciones y los tribunales civiles, penales, de familia y laborales | ~4,65 millones |
| Contraloría | Dictámenes, con su estado (reconsiderado, aplicado…) | ~158.000 desde 1949 |
| SII | Oficios, circulares, resoluciones y jurisprudencia tributaria | ~18.400 |
| SII Mapas | Avalúo fiscal de una propiedad por rol (*lookup*) | Todo Chile |
| CMF | Normas, dictámenes y sanciones del regulador financiero | ~9.250 |
| Dirección del Trabajo | Dictámenes y ordinarios laborales | ~13.000 |
| SUSESO | Dictámenes de seguridad social (licencias, accidentes) | ~16.100 |
| Tribunal Constitucional | Sentencias, con votos y disidencias | ~13.000 |
| Tribunales Tributarios y Aduaneros | Sentencias | ~15.000 |
| Red Movilidad | Paraderos, recorridos y salidas de buses, Metro y trenes de Santiago; llegadas en vivo | 12.600 paraderos |

Detalle completo en **[chile.md](chile.md)**.

### Tres hallazgos que cambian lo que planeamos

1. **Croma guarda el historial de versiones de cada ley.** `leychile_norm` trae `versions[]` (cada versión con las normas que la cambiaron), `current_version_date`, `modified_by_ids` y copias del **XML y el PDF originales de la BCN** (`xml_url`, `document_versions[]`). Eso sirve para el caché por versión del [issue #13](https://github.com/DiegoPyLL/HackInfraFuturo/issues/13).
2. **Se puede monitorear una ley.** Un monitor sobre `leychile_norm` revisa todos los días a las 06:40 (hora de Santiago) y avisa qué cambió. Cuesta 1 crédito por ejecución y es la invalidación automática que pensamos para el caché.
3. **Croma informa qué tan fresco es su dato.** Cada respuesta trae `as_of`, y Croma relee la BCN todos los días (las normas nuevas y las que modifican) más una revisión completa al mes. Con eso medimos la frescura contra la BCN directa en el [issue #12](https://github.com/DiegoPyLL/HackInfraFuturo/issues/12).

## Cuánto cuesta

| Operación | Créditos |
|---|---|
| Endpoint *dataset* (todo Ley Chile, todo Chile salvo 2) | **1** |
| Endpoint *live* o *lookup* | **10** |
| Búsqueda web, research | 10 |
| Respuesta desde caché (`X-Cache: HIT`), request fallido, consultar el estado de un job, enviar feedback | **0** |
| Batch de N ítems | N × el costo unitario |
| Ejecución de un monitor | Lo mismo que una llamada al endpoint |

El saldo viene en cada respuesta, en los headers `X-RateLimit-Limit`, `X-RateLimit-Remaining` y `X-RateLimit-Reset`. Sin créditos, la API responde `402 plan_limit_reached`.

Con los 20.000 créditos del plan Hobby alcanzan para unas **20.000 llamadas a Ley Chile**. Una ley larga de 2.000 artículos gasta 4 créditos con `limit=500`.

## Archivos de esta carpeta

| Archivo | Contenido |
|---|---|
| [README.md](README.md) | Este resumen |
| [como-funciona.md](como-funciona.md) | Toda la mecánica: autenticación, créditos, límites, modos de respuesta, jobs asíncronos, batch, monitores, conexiones, errores, versionado, MCP y Croma Legal |
| [chile.md](chile.md) | Las 11 fuentes chilenas en detalle, con Ley Chile a fondo, y cómo se conectan con La Ley Clara |
| [referencia-chile-global.md](referencia-chile-global.md) | Los 59 endpoints de Chile y Global con **todos** sus parámetros y un ejemplo de request (generado) |
| [catalogo.md](catalogo.md) | Los **470 endpoints** de los 12 países: herramienta MCP, modo, costo y qué hace (generado) |
| [fuente/llms-full.txt](fuente/llms-full.txt) | La documentación original completa, 2,3 MB, para buscar con grep |

Ya estaban en el repo: [docs/vendor/croma/](../docs/vendor/croma/), con `llms.txt`, `openapi.json` y `catalog.json`.

## Cómo lo usa hoy el proyecto

- [hif/services/croma.py](../hif/services/croma.py) es el cliente REST: Ley Chile (`norms-search`, `norm`, `articles-search`), sanciones de la CMF, Poder Judicial, búsqueda web y extracción.
- [hif/mcp.py](../hif/mcp.py) se usa vía MCP desde La Ley Clara y el agente con `croma_laws_search`, `croma_articles_search` y `croma_law`.
- [laleyclara/core/ley_chile.py](../laleyclara/core/ley_chile.py) es «Buscar otra ley»: Croma es la fuente principal y Firecrawl el respaldo.

## Enlaces

- Documentación: https://docs.usecroma.com (en español: https://docs.usecroma.com/es/introduction)
- Guía de Ley Chile: https://docs.usecroma.com/guides/chile/leychile
- Consola, llaves y saldo: https://platform.usecroma.com
- Catálogo vivo (público): https://api.croma.run/catalog
- OpenAPI: https://api.croma.run/openapi
- MCP: `https://api.croma.run/mcp`
- Cambios: https://usecroma.com/en/changelog
- Soporte: support@usecroma.com y la comunidad de WhatsApp (enlace en la introducción de la documentación)
