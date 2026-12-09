# Barrioscopio, por dentro

> El producto se llamó «Lo que viene» hasta el 8-dic-2026. Ese nombre sigue en la API (título de Swagger), en el servidor
> MCP `lo-que-viene`, en los monitores de Firecrawl y en varios documentos. Cambiarlo ahí queda pendiente.

La parte técnica que antes estaba en el README: qué hace cada pieza, las llaves, la API, el MCP, el agente investigador
y la bitácora. El README quedó para cualquier persona (issue #165).

## Qué hace, paso a paso

1. **Pregunta** en texto, conversando con AnIA (por texto o voz) o tocando un lugar en el globo. La búsqueda entiende una comuna, una dirección o «X, Santiago», y abre cada comuna en su ciudad (la cabecera de OpenStreetMap, `data/comunas/cabeceras.json`).
2. **Contexto:** detecta la lente (ciudad, industria, mar) y el lugar. Si falta algo, lo pregunta.
3. **Proyectos:** lo que viene en la zona, con su estado. La ficha de un proyecto muestra su expediente del SEIA, leído del almacén local (`GET /api/proyecto/expediente`).
4. **Promesa vs. historial:** la RCA del SEIA frente a las fiscalizaciones y sanciones de la SMA (`/api/herramientas/fiscalizacion`).
5. **Noticias:** [hif/zona/noticias.py](../hif/zona/noticias.py) busca con Firecrawl, por las palabras clave de la pregunta (y si en el último mes hay poco, en el último año), las que responden la pregunta. Si no hay respuesta escrita, `desde_la_prensa` lee la noticia que mejor calza (formato `query` de Firecrawl, modo `directQuote`) y muestra la frase que responde solo si está textual en la noticia y las de la comuna sobre los temas del radar. El texto es el titular literal del medio; no redacta ninguna IA.
6. **Calle:** reportes anónimos de vecinos, siempre marcados como no verificados.
7. **Tu cuadra:** manzanas del Censo 2017 y 2024, proyectos por año, consultorio, colegios, norma del plan regulador, edificios 3D y simulación de un edificio. Ver [CUADRA.md](CUADRA.md).
8. **Sol en un punto:** [hif/zona/asoleo.py](../hif/zona/asoleo.py) reconoce la pregunta, consulta el pronóstico por hora de Open-Meteo y [hif/zona/obstaculos.py](../hif/zona/obstaculos.py) descuenta la sombra de los edificios vecinos (400 m) y del relieve (30 km, Copernicus DEM). Sin modelo.
9. **Respuesta en simple:** la redacta Mistral; si Mistral no responde, Gemini, con la misma revisión de cifras y citas ([hif/zona/validar.py](../hif/zona/validar.py), [hif/verify.py](../hif/verify.py)).
10. **Acción:** 12 organismos con plazo legal y fundamento ([hif/zona/actuar.py](../hif/zona/actuar.py)). Solo borradores.

## Llaves

Sin ninguna, la ficha sale igual: clasificación por reglas, sin búsqueda web ni explicación en simple.
`python scripts/set_keys.py` pide las llaves sin mostrarlas, `python scripts/check.py` las valida y `GET /api/salud`
dice qué está activo. Todas las variables están en [.env.example](../.env.example).

| Llave | Qué suma |
|---|---|
| `MISTRAL_API_KEY` | La explicación en simple y la búsqueda web |
| `GOOGLE_API_KEY` | Gemini: redacta la explicación si Mistral no responde |
| `FIRECRAWL_API_KEY` | Las noticias, las fichas de la SMA y los expedientes del SEIA. `FIRECRAWL_API_KEY_RESPALDO` sigue con otra cuenta si la primera se queda sin créditos |
| `ELEVENLABS_API_KEY` y `ELEVENLABS_AGENT_ID` | La portada pasa a ser una conversación con AnIA, por texto o voz, y el botón «Escuchar» |
| `CESIUM_ION_TOKEN` | Relieve, edificios 3D y las tres vistas del mapa |
| `ANTHROPIC_API_KEY` o `CEREBRAS_API_KEY` | El agente investigador |
| `CROMA_API_KEY` | Ley chilena, fallos y dictámenes |

## API por comuna y recurso (`/v1`)

Documentada en `/api/docs` (Swagger), `/api/redoc` y `/api/openapi.json`. Detalle en [API-Y-AGENTE.md](API-Y-AGENTE.md).

```
GET  /v1/comunas/ñuñoa/hospitales                 un recurso de una comuna (proyectos, comisarías, plazas…)
GET  /v1/lugar?lat=-33.45&lon=-70.68               en qué comuna cae un punto
GET  /v1/lugar/proyectos?lat=…&lon=…&radio=2000    un recurso en un círculo o rectángulo, aunque cruce comunas (JSON, GeoJSON o CSV)
POST /v1/comunas/{comuna}/preguntar                la investigación completa
POST /v1/comunas/{comuna}/reclamar                 un problema ▶ organismo, canal, plazo y borrador
POST /v1/comunas/{comuna}/encargo                  el agente investigador
```

## Servidor MCP `lo-que-viene`

31 herramientas: la ley chilena con citas verificadas (`chile_law_*`, `verify_citation`), los lugares (`comuna`,
`cerca`, `buscar_proyectos`, `indicadores`, `fiscalizacion`, `comparar_comunas`, `tu_cuadra`, `simular_edificio`…), la
acción (`reclamar`, `plan_de_accion`), el almacén (`buscar_paginas`, `cambios_paginas`, `leer_pagina`) y el `encargo`.
Va montado en `/mcp` de la API, o por separado:

```bash
python -m hif.servidor_mcp                    # local (stdio)
python -m hif.servidor_mcp --http --port 8000 # HTTP en /mcp
```

Publicarlo: [PUBLICAR_MCP.md](PUBLICAR_MCP.md).

## Agente investigador

`encargo`: un modelo elige las herramientas, sigue pistas y responde solo lo que el código verificó contra lo leído
([hif/zona/verificador.py](../hif/zona/verificador.py)); lo que no calza se elimina y se dice. Usa Claude si hay
credenciales; si no, Cerebras, Mistral o cualquier servicio con el formato de OpenAI. Tiene tope de pasos y de gasto.
**Todavía no se ha probado con un modelo real:** las pruebas usan un modelo de guion con las herramientas de verdad.
Ver la sección 7 de [API-Y-AGENTE.md](API-Y-AGENTE.md).

## Almacén

Lo que se lee de la web con Firecrawl (fichas de la SMA, expedientes del SEIA) y los dictámenes de la Contraloría
(vía Croma) quedan en `data/almacen.sqlite`, con sus versiones y lo que cambió entre una y otra. Los monitores de
Firecrawl llegan solos, con un juicio de si el cambio importa. Respaldo diario en `data/respaldos/`.

## Bitácora de consultas

Cada pregunta, venga de la pantalla, de AnIA, de `/v1`, del MCP o de un script, queda guardada con lo que se pidió, lo
que entendió el motor, lo que respondió, cada fuente con su estado y la traza completa. Un mensaje del chat que empieza
con `/mejoras` queda como sugerencia para el equipo (`scripts/ver_mejoras.py`). Se lee en `/consultas`, por
`GET /api/consultas` o con `scripts/consultas.py`, solo desde el servidor o con la llave del equipo. Ver
[CONSULTAS.md](CONSULTAS.md).

## Publicar

Globo en Vercel, API en Render, modo público sin gasto: [DESPLIEGUE.md](DESPLIEGUE.md). Al 8-dic todo está listo en
`main`, pero todavía no está publicada. `python scripts/probar_imagen.py` construye la imagen de Docker y la prueba con
los límites de Render (512 MB, medio CPU).

## La marca

El logo, el favicon y la imagen para compartir salen de [scripts/marca.py](../scripts/marca.py) (`uv run scripts/marca.py`).
Los archivos quedan en [docs/marca/](marca/) y `dashboard/public/`. El símbolo es el rombo amarillo de las
señales de la calle con un lente adentro: amarillo `#FFD60A`, negro `#141414` y letra Bricolage Grotesque (OFL, en
`dashboard/src/fuentes/`). Los mismos colores son los tokens de [estilos.css](../dashboard/src/estilos.css): en claro la
acción es negra y el amarillo va en fondos suaves; en oscuro la acción es amarilla. El «aviso» pasó a naranjo para no
confundirse con la marca. En la app, el logo está en [Marca.tsx](../dashboard/src/componentes/Marca.tsx).

## Estructura

```
hif/zona/       motor: lentes, herramientas, Tu cuadra, sol, noticias, agente, API (/api y /v1)
hif/lentes/     precarga de datos por lente (SEIA, SMA, Censo, DGA, SINCA, Contraloría…)
hif/            verificación de citas, servidor MCP, almacén, bitácora, privacidad, clientes de servicios
data/lentes/    datos precargados de 345 comunas
data/comunas/   índices por comuna para comparar; data/grupos/: polígonos del Gran Santiago; data/salud/: salud de los datos
dashboard/      la app: búsqueda sobre el globo 3D (Vite + React + Cesium), pnpm dev
prompts/        instrucciones del modelo (las lee hif/prompts.py)
scripts/        precargas de datos, chequeos y utilidades
docs/           documentación, marca, capturas del README, láminas del pitch (PDF) y bases
Pantallas/      capturas de la app para el jurado
tests/          pruebas (pytest)
```
