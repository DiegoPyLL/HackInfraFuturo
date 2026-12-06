# La API, el MCP y el agente: qué ofrecemos de verdad

Mapa de lo que tiene «Lo que viene» recopilado, qué se puede ofrecer con eso, cuál es nuestra diferencia y cómo pasar
de una búsqueda con IA a una solución agéntica. Cifras al 6 de diciembre de 2026, de `GET /api/metricas`.

Documentación de los endpoints: `GET /api/docs` (Swagger UI) y `GET /api/openapi.json`, con la API corriendo
(`cd dashboard && npx pnpm dev`, o `python -m hif.zona.api`). La especificación está en
[hif/zona/openapi.py](../hif/zona/openapi.py); [tests/test_openapi.py](../tests/test_openapi.py) falla si una ruta queda
sin documentar.

## 1. Lo que tenemos

**52 comunas con datos completos** (Gran Santiago, las capitales regionales y los casos de la demo): ~9,9 millones de
habitantes, cerca de la mitad del país. Las **346 comunas** tienen el índice comparativo.

| Qué | Cuánto (52 comunas) | Fuente |
|---|---|---|
| Proyectos evaluados | 17.298 (9.033 aprobados, 119 en calificación) | SEIA |
| Unidades fiscalizables | 9.974 | SMA · SNIFA |
| Fiscalizaciones | 16.361 | SMA |
| Procedimientos sancionatorios | 1.961 (496 en curso), 73.262 UTA en multas | SMA · SNIFA (1.917 fichas leídas con Firecrawl) |
| Derechos de agua | 20.489 | DGA |
| Establecimientos de salud | 10.909 | MINSAL |
| Áreas verdes, luz nocturna, cobertura, comisarías, relaves, calidad del agua… | ~117.000 registros | OSM, NASA VIIRS, SUBTEL, Carabineros, Sernageomin, DGA, SISS |
| Datos con certeza marcada | 50.163: 19.760 ✔ oficiales, 23.762 ≈ aproximados, 6.641 ? sin confirmar | Todas |
| Fuentes consultadas en vivo | 69 (planes reguladores de todas las regiones, intercomunales, riesgos, alertas, minería, aeródromos…) | [hif/zona/fuentes.csv](../hif/zona/fuentes.csv) |
| Canales de acción | 12 organismos, con plazo legal y fundamento (Transparencia 20 días hábiles, SMA 60, SISS 30, Sernapesca 10, Lobby 3…) | [hif/zona/actuar.py](../hif/zona/actuar.py) |
| Ley chilena | Ley Chile (BCN) vía Croma, con citas verificadas literalmente | [hif/servidor_mcp.py](../hif/servidor_mcp.py) |
| Pruebas del código | 464 | `tests/` |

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
| ¿Qué proyectos vienen cerca de este punto? | Sí, en las 52 comunas; en el resto, solo con fuentes en vivo | `proyectos` |
| ¿Esta empresa o proyecto ha cumplido? | Sí, si está en el SEIA y tiene unidad SMA | `fiscalizacion` |
| ¿Cómo está mi comuna frente a otras? | Sí, en las 346 | `comunas`, `comparar_comunas` |
| ¿Cuánto empeoraría el tablero si se construye lo aprobado? | Sí, en las 52, como escenario | `indicadores` |
| ¿Qué dice la ley sobre esto? | Sí, con cita literal verificada | `chile_law_*`, `verify_citation` |
| ¿A quién reclamo y en qué plazo? | Sí, para 12 organismos | `hallazgo`, `actuar` |
| ¿Qué se respira y de dónde viene? | Indicativo: es un modelo, no una medición | `afectacion` |
| ¿La obra avanzó o cumplió? (satélite) | Indicativo (≈): nunca sirve como prueba | `imagen_satelital` |
| ¿Qué dicen los vecinos? | Todavía no: hay 0 reportes reales | `reportes` |

Límites que hay que decir siempre:
- **Foto del 6 de diciembre.** Lo precargado no se actualiza solo, salvo dos monitores de Firecrawl (SEIA diario y
  SNIFA semanal), y lo que traen esos monitores no se guarda todavía. Ver la fase 2 en la sección 5.
- **El 47 % de los datos es aproximado (≈)**, casi siempre por la ubicación. Los proyectos sin coordenadas exactas se
  cuentan, pero no se filtran por radio.
- **Datos personales.** El SEIA, SUBPESCA y la DGA traen a personas naturales como titulares. Nunca se cruza ni se
  busca por persona, solo por empresa o proyecto ([PRIVACIDAD.md](PRIVACIDAD.md)).

## 4. El mapa: endpoint ▸ herramienta MCP ▸ datos ▸ gasto

| Endpoint | Herramienta MCP | Datos | Gasto |
|---|---|---|---|
| `POST /api/preguntar` | `investigar_zona` | Todo lo anterior y búsqueda web | Mistral, Firecrawl |
| `POST /api/investigar` (NDJSON) | — | Igual, en vivo | Mistral, Firecrawl |
| `GET /api/herramientas/proyectos` | `buscar_proyectos` | SEIA, SMA, SUBPESCA, MMA, INE | — |
| `GET /api/herramientas/indicadores` | `indicadores` | Tablero y escenarios | — |
| `GET /api/herramientas/fiscalizacion` | `fiscalizacion` | SEIA ▸ SMA ▸ SNIFA | — |
| `GET /api/herramientas/afectacion` | **falta** | RETC, SINCA, viento | — |
| `GET /api/herramientas/imagen_satelital` | `imagen_satelital` | Sentinel-2 (Earth Search) | — |
| `GET /api/herramientas/reportes` | `reportes_vecinos` | Capa Calle | — |
| `GET /api/comunas` | `comparar_comunas` (parcial: sin búsqueda por región) | Índice de las 346 | — |
| `GET /api/metricas` | **falta** | Inventario | — |
| `POST /api/hallazgo` | **falta** | 12 canales | — |
| `POST /api/actuar` | **falta** | 12 canales | — |
| `POST /api/comparar` | **falta** | Reportes ya hechos | Mistral |
| `POST /api/mensaje` | — (no se ofrece a agentes: escribe en el mapa público) | Capa Calle | — |
| `GET /api/salud` | **falta** (`lugares`: un agente no sabe qué comunas hay) | Catálogos | — |
| — | `chile_law_*` (8 herramientas) | Ley Chile vía Croma | Croma, Claude (`ask_chile_law`) |
| `/api/mapa/config`, `/api/voz/*`, `/api/cielo/*` | — (solo pantalla) | — | ElevenLabs (voz) |

Cada operación de Swagger lleva `x-gasto` y, si existe, `x-mcp`. El MCP se llama hoy `chile-law` y mezcla los dos
productos; hay que renombrarlo o separarlo.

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
| 1 | MCP completo: `afectacion`, `metricas`, `hallazgo`, `actuar`, `comparar`, `lugares`, y `comparar_comunas` por región; renombrar el servidor; montarlo en `/mcp` de la misma API | Que todo lo que hace la app lo pueda hacer un agente |
| 2 | **Almacén** (SQLite + búsqueda de texto FTS5): cada página leída con Firecrawl o por monitor se guarda con su fecha y hash, más una tabla de versiones y entidades enlazadas (proyecto ▸ unidad SMA ▸ sanción) | Dejar de perder lo que se scrapea; herramientas `cambios(desde)` y `buscar_en_lo_recolectado` |
| 3 | **Bucle del agente**: el modelo con *tool use* sobre las herramientas del MCP, con tope de pasos y de gasto, y el verificador como paso obligatorio antes de responder. El flujo fijo queda como camino rápido para preguntas simples | Que siga pistas y cruce fuentes por su cuenta |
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
