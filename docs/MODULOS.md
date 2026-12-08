# Requisitos, lógica y módulos

Guía para leer, mantener y evaluar el código de «Lo que viene». Las notas de cada módulo salen del docstring o comentario inicial de su archivo: si cambias lo que hace un módulo, actualiza ese texto y vuelve a generar esta tabla.

## Requisitos

| Qué | Versión | Para qué |
|---|---|---|
| Python | 3.11 o superior | Motor (`hif/`), API, precargas y pruebas |
| [uv](https://docs.astral.sh/uv/) o pip | — | Instalar dependencias (`uv sync` o `pip install -e ".[dev]"`) |
| Node | 20 o superior, con pnpm (`npx pnpm`) | La app web (`dashboard/`) |
| Llaves en `.env` | Opcionales (ver `.env.example`) | Sin llaves la app funciona con los datos precargados. `MISTRAL_API_KEY` suma búsqueda web y explicación en simple; `ELEVENLABS_API_KEY` + `ELEVENLABS_AGENT_ID`, la conversación por voz (AnIA); `FIRECRAWL_API_KEY`, leer páginas sin API; `CESIUM_ION_TOKEN`, terreno y edificios 3D |

```bash
uv sync                                            # dependencias de Python
cd dashboard && npx pnpm install && npx pnpm dev   # API en 127.0.0.1:8765 + web en http://localhost:5173
python -m pytest -q                                # pruebas (desde la raíz)
python scripts/check.py                            # qué llaves y servicios responden
```

Dependencias de Python: [pyproject.toml](../pyproject.toml). De la web: [dashboard/package.json](../dashboard/package.json).

## La lógica, de punta a punta

1. **La persona pregunta** en la web (`dashboard/`): un lugar de Chile y una pregunta, por texto o por voz, o toca una comuna precargada en el globo.
2. **La API** ([hif/zona/api.py](../hif/zona/api.py)) recibe `POST /api/preguntar` y lanza la investigación, que emite eventos para mostrar el avance en vivo.
3. **Etapa 1, clasificar** ([clasificar.py](../hif/zona/clasificar.py)): tipo de consulta, perfil (busco vivir, construyo, municipio) y lugar. Con Mistral si hay llave; si no, por reglas. El lugar se ubica con Nominatim y se entienden referencias como «cerca del metro» ([referencia.py](../hif/zona/referencia.py)).
4. **Etapa 2, recolectar** ([recolectar.py](../hif/zona/recolectar.py), [herramientas.py](../hif/zona/herramientas.py)): sin IA, cada recolector consulta una fuente pública (GeoIDE, INE, Sernageomin, SEIA, SMA…) o los datos precargados de `data/lentes/<comuna>/`. [plan.py](../hif/zona/plan.py) decide qué buscar según la consulta y [territorio.py](../hif/zona/territorio.py) qué fuentes aplican al lugar.
5. **Etapa 3, armar la ficha** ([contrato.py](../hif/zona/contrato.py)): proyectos que vienen, lo prometido frente al historial de fiscalización, servicios cercanos e indicadores (temas). Cada dato lleva su fuente y su certeza: ✔ oficial, ≈ inferido, ? no verificado.
6. **Etapa 4, explicar** ([investigar.py](../hif/zona/investigar.py), [llm.py](../hif/zona/llm.py)): el resumen «en simple». Antes de mostrarlo, [validar.py](../hif/zona/validar.py) compara el texto con los datos reales y [verify.py](../hif/verify.py) revisa que las citas legales estén literales en la ley.
7. **Toma acción** ([actuar.py](../hif/zona/actuar.py)): qué puede hacer la persona, ante quién, por qué canal y en qué plazo, con borradores listos. No enviamos nada en su nombre.

Más detalle con diagramas: [FLUJOS.md](FLUJOS.md). Instalación completa y servicios: [TECNICO.md](TECNICO.md).

## Datos

| Carpeta | Qué guarda | Cómo se regenera |
|---|---|---|
| `data/lentes/<comuna>/` | Proyectos SEIA, historial SMA, Censo, agua, aire y capas por comuna (`resumen.json` + `fuentes.json`) | `scripts/precargar_lente.py`, `scripts/precargar_capitales.py` |
| `data/comunas/` | Índice comparativo de las 346 comunas | `scripts/precargar_comunas.py` |
| `data/salud/` | Salud de los datos: estado de cada dato en cada comuna (`estado.json`) y una línea por medición (`historial.jsonl`) | `scripts/medir_salud_datos.py` (sin red; correrlo después de cada precarga) |
| `data/grupos/` | Polígonos unidos del Gran Santiago | `scripts/precargar_grupos.py` |
| `data/nacional/` | Colegios, salud, Carabineros, etc. (no se versiona) | `scripts/precargar_nacional.py` |
| `data/almacen.sqlite` | Las páginas leídas de la web, con versiones y búsqueda (no se versiona) | Se llena solo al leer con Firecrawl; `scripts/importar_almacen.py` carga las fichas del SNIFA ya bajadas `scripts/traer_monitores.py` lo que detectaron los monitores y `scripts/leer_seia.py` los expedientes del SEIA y `scripts/leer_contraloria.py` los dictámenes de la Contraloría. Respaldo diario en `data/respaldos/` |
| `prompts/` | Instrucciones del modelo, en Markdown | Se editan a mano: cambiar el comportamiento es editar texto, no código |

## Cómo agregar algo

- **Un indicador nuevo en el globo:** crea un archivo en `hif/zona/temas/` con `capas(z)` y `celdas(z)`; se descubre solo, sin tocar `herramientas.py`. Copia uno corto, como `comisarias.py`.
- **Una comuna nueva:** agrégala en `hif/lentes/capitales.py` (o en `comunas_resto.json`) y corre la precarga.
- **Un servicio externo nuevo:** un módulo en `hif/services/` con `check()` y `fetch()`, y su llave en `.env.example`.
- **Pruebas:** una por módulo en `tests/test_<módulo>.py`. Usan fixtures guardadas en `tests/fixtures/`, así que no dependen de la red.

## Módulos

### `hif/zona/`: Motor de zonas: la investigación que ve la persona

| Módulo | Qué hace |
|---|---|
| [actuar.py](../hif/zona/actuar.py) | «Toma acción»: después del reporte, qué puede hacer la persona, ante quién, por qué canal y en qué plazo. |
| [aereo.py](../hif/zona/aereo.py) | Aeródromos, helipuertos, rutas aéreas (aerovías) y zonas sin drones de la DGAC cerca de un lugar. |
| [afectacion.py](../hif/zona/afectacion.py) | Afectación (#45): de dónde sale lo que se respira, hacia dónde lo lleva el viento y qué miden las estaciones. |
| [alturas.py](../hif/zona/alturas.py) | Altura estimada desde satélite de cada edificio y desde qué año se ve (Google Open Buildings 2.5D, ≈). Necesita el extra `cielo`. |
| [api.py](../hif/zona/api.py) | API local del agente de zonas, para el dashboard (`dashboard/`, `pnpm dev`). |
| [capacidad.py](../hif/zona/capacidad.py) | Colegios cercanos con sus cupos y vacantes (MINEDUC, SAE) y personas inscritas en el consultorio del territorio (MINSAL). |
| [cercanos.py](../hif/zona/cercanos.py) | Archivos nacionales precargados (data/nacional/, scripts/precargar_nacional.py): colegios, salud, Carabineros, emisiones del RETC y datos por comuna (Censo 2024, CEAD, ICVU, norma lumínica). |
| [clasificar.py](../hif/zona/clasificar.py) | Etapa 1: identificar el tipo de consulta, el perfil y el lugar. Mistral rápido con salida JSON. |
| [comparar.py](../hif/zona/comparar.py) | El resumen comparativo del reporte conjunto: varios lugares ya investigados, en 3 a 5 frases. |
| [comunas.py](../hif/zona/comunas.py) | Comunas comparadas (#128): el índice comparativo de las 346 comunas (hif/zona/indice.py, #119) sobre sus límites oficiales, para pintarlas en el globo y ver cuáles están mejor y peor en cada indicador. |
| [cuadra.py](../hif/zona/cuadra.py) | «Tu cuadra»: lo que hay alrededor de un punto exacto (manzanas del Censo 2024, proyectos, salud, Carabineros y plazas), cada cifra con su fuente. Ver [CUADRA.md](CUADRA.md). |
| [contrato.py](../hif/zona/contrato.py) | El contrato de respuesta de `POST /api/preguntar` (#33), armado desde la investigación de zona. |
| [edificios.py](../hif/zona/edificios.py) | Edificios de OpenStreetMap alrededor de un punto, con pisos o altura cuando están anotados, para verlos en 3D. |
| [geo.py](../hif/zona/geo.py) | Geometría plana mínima en Python puro: metros alrededor de un punto, punto dentro de un polígono, área y envolvente convexa. |
| [hallazgos.py](../hif/zona/hallazgos.py) | Lo que la persona declara mientras conversa con el agente del globo: hallazgos. |
| [herramientas.py](../hif/zona/herramientas.py) | Las herramientas del agente (#33). Son las mismas para el motor, la API y otros agentes (por MCP): |
| [indice.py](../hif/zona/indice.py) | Índice comparativo de comunas, armado con las mismas bases oficiales que usa la búsqueda, y su validación contra el ICVU 2025 (CChC e Instituto de Estudios Urbanos UC), un índice independiente. |
| [interpretar.py](../hif/zona/interpretar.py) | De los datos de «Tu cuadra» a la acción: señales (reglas), pasos con canal, plazo y borrador, y una explicación en simple (IA con cifras verificadas, o plantilla). |
| [investigar.py](../hif/zona/investigar.py) | El agente investigador de zonas, en cuatro etapas que se emiten como eventos (para mostrarlas en vivo): |
| [lentes.py](../hif/zona/lentes.py) | Las tres lentes de «Lo que viene» (#33): ciudad, industria y minería, mar y acuicultura. |
| [lugar.py](../hif/zona/lugar.py) | Consultas por lugar (`/v1/lugar`): en qué comuna cae un punto (límites oficiales, sin red) y un recurso en un círculo o rectángulo aunque cruce comunas. |
| [llm.py](../hif/zona/llm.py) | Las dos llamadas a Mistral del agente de zonas: JSON (clasificar, explicar) y búsqueda web (Conversations API). |
| [metricas.py](../hif/zona/metricas.py) | Métricas de todo lo que «Lo que viene» tiene listo (ruta `/api/metricas`, página `/metricas`). |
| [mineria.py](../hif/zona/mineria.py) | Minería cerca de un lugar, de Sernageomin: instalaciones mineras, pasivos ambientales mineros y proyectos de exploración (SIGEX). |
| [norma.py](../hif/zona/norma.py) | La altura que permite el plan regulador en un punto, donde el MINVU la publica; si no, la zona y el decreto del plan. |
| [paginas.py](../hif/zona/paginas.py) | Firecrawl en la recolección de datos: leer las páginas que no tienen API. |
| [peritaje.py](../hif/zona/peritaje.py) | Peritaje ciudadano: lo que revisa un perito, además de la norma y los proyectos, con fuentes oficiales. |
| [plan.py](../hif/zona/plan.py) | Qué hace el agente según el tipo de consulta: qué buscar en la web además del radar y qué mostrar primero. |
| [mejoras.py](../hif/zona/mejoras.py) | Las sugerencias que deja la gente con `/mejoras` en el chat: van al equipo, no a AnIA. Se guardan en `data/mejoras.jsonl` sin datos personales; se leen con `scripts/ver_mejoras.py` o `GET /api/mejoras`. |
| [noticias.py](../hif/zona/noticias.py) | Noticias recientes de un lugar, buscadas con Firecrawl en los diarios: las que responden la pregunta de la persona y las de la comuna que tocan un tema del radar. El texto es el titular del medio, literal. |
| [radar.py](../hif/zona/radar.py) | Radar de problemas recientes del territorio: inundaciones, aluviones, tsunami, volcanes, incendios, relaves, vertederos y quemas, agua. |
| [recolectar.py](../hif/zona/recolectar.py) | Etapa 2a: recolección automática, sin IA. Cada recolector consulta un servicio público en vivo y devuelve `Dato`s. |
| [referencia.py](../hif/zona/referencia.py) | Lugares relativos: «Quilicura cerca del aeropuerto», «frente a la plaza de Buin». |
| [referencias.py](../hif/zona/referencias.py) | Puntos de referencia y distancias en el lugar que dice la persona. |
| [salud_datos.py](../hif/zona/salud_datos.py) | Salud de los datos: qué sabemos de cada comuna, qué falta traer y qué no está en línea (ruta `/api/salud-datos`, página `/salud-datos`). |
| [simular.py](../hif/zona/simular.py) | Simular un edificio en un punto: sombra el 21 de junio, gente que llega, traslados y plazas, con las cuentas a la vista (≈). |
| [sol.py](../hif/zona/sol.py) | Posición del sol (fórmulas de la NOAA) y la sombra de un edificio sobre suelo plano. |
| [territorio.py](../hif/zona/territorio.py) | Qué fuentes aplican a cada lugar, leídas del registro de fuentes (`fuentes.csv`) y del registro de planes reguladores conocidos (`planes.csv`). Sumar un territorio o una fuente es agregar una fila: no hay que programar. |
| [tipos.py](../hif/zona/tipos.py) | Tipos del agente investigador de zonas. |
| [validar.py](../hif/zona/validar.py) | Validación de los textos de la búsqueda contra la base real de donde salen. |
| [voz.py](../hif/zona/voz.py) | El agente de ElevenLabs del globo: conversa (por texto o por voz), anota hallazgos e investiga. |

### `hif/zona/temas/`: Temas del globo y del tablero (un archivo por indicador, se descubren solos)

| Módulo | Qué hace |
|---|---|
| [aereo.py](../hif/zona/temas/aereo.py) | Tema «aéreo» del globo y del tablero: aeródromos, helipuertos, zonas sin drones y rutas aéreas (aerovías) de la DGAC. |
| [alcantarillado.py](../hif/zona/temas/alcantarillado.py) | Alcantarillado (#107): dónde se tratan y se descargan las aguas servidas de la zona. |
| [areas_verdes.py](../hif/zona/temas/areas_verdes.py) | Plazas y parques en el globo (#113): polígonos de OpenStreetMap precargados en data/lentes/<slug>/areas_verdes.geojson. |
| [calidad_agua.py](../hif/zona/temas/calidad_agua.py) | Calidad del agua (#106): las estaciones donde se mide, coloreadas según cumplan o no la norma, y una celda. |
| [cobertura_movil.py](../hif/zona/temas/cobertura_movil.py) | Cobertura de red móvil declarada por las operadoras ante SUBTEL (#111): capas del globo y celda `conectividad`. |
| [comisarias.py](../hif/zona/temas/comisarias.py) | Capa «comisarias» del globo (#109): cuarteles de Carabineros y de la PDI de la lente. |
| [luz.py](../hif/zona/temas/luz.py) | Luz nocturna (#105): el brillo nocturno VIIRS como imagen del globo y como celda del tablero (`ruido_luz`). |
| [mineria.py](../hif/zona/temas/mineria.py) | Tema «minería» del globo y del tablero: instalaciones mineras, pasivos ambientales mineros y exploración (SIGEX) de Sernageomin. |
| [salud.py](../hif/zona/temas/salud.py) | Capa «salud» del globo (#110): hospitales, urgencias, atención primaria (CESFAM, CECOSF, postas) y clínicas. |
| [seguridad.py](../hif/zona/temas/seguridad.py) | Capa «seguridad» del globo (#108): la comuna coloreada según su tasa de casos policiales frente a su región. |

### `hif/lentes/`: Precarga de datos por comuna (SEIA, SMA, Censo, DGA, SINCA…)

| Módulo | Qué hace |
|---|---|
| [aip.py](../hif/lentes/aip.py) | Aeródromos, helipuertos y rutas aéreas del AIP Chile (DGAC), para la precarga nacional. |
| [calidad_agua.py](../hif/lentes/calidad_agua.py) | Calidad del agua (#106): dónde se mide y, si hay resultados abiertos, si cumple la norma. |
| [capitales.py](../hif/lentes/capitales.py) | Las 16 capitales regionales y las comunas del Gran Santiago como lentes precargadas, por población (Censo 2024). |
| [censo.py](../hif/lentes/censo.py) | Censo 2024 (INE): población, viviendas y hogares de una comuna, desde los tabulados .xlsx publicados. |
| [cielo.py](../hif/lentes/cielo.py) | Capa Cielo de «Lo que viene» (#39): Sentinel-2 antes y después de un sitio por lente. |
| [cielo_stac.py](../hif/lentes/cielo_stac.py) | Capa Cielo (#39): Sentinel-2 en vivo desde Earth Search (STAC + COG en AWS Open Data, sin cuenta). |
| [conectividad.py](../hif/lentes/conectividad.py) | Internet fija en el hogar (SUBTEL, #99): conexiones fijas residenciales por comuna y proveedores de la región. |
| [datacenters.py](../hif/lentes/datacenters.py) | Data centers en una comuna precargada (#79): proyectos del SEIA, agua (DGA), ruido (norma) y promesa vs. historial. |
| [demo.py](../hif/lentes/demo.py) | Respuestas precalculadas a las 3 preguntas de la demo (y la del agua, si hay datos de la DGA) de una lente (#35, #36, #34), solo con los datos precargados. |
| [dga.py](../hif/lentes/dga.py) | DGA (Dirección General de Aguas): derechos de aprovechamiento de aguas concedidos en una comuna. |
| [luz.py](../hif/lentes/luz.py) | Luz nocturna de «Lo que viene» (#105): radiancia VIIRS de NASA Black Marble, leída de NASA GIBS sin cuenta. |
| [pistas.py](../hif/lentes/pistas.py) | Pistas de los aeródromos (OpenStreetMap), para dibujar la zona donde la DGAC prohíbe volar drones. |
| [precarga.py](../hif/lentes/precarga.py) | Une SEIA (lo que viene / lo prometido) con SMA (el historial) para una comuna y escribe data/lentes/<slug>/. |
| [relaves.py](../hif/lentes/relaves.py) | SERNAGEOMIN · Catastro Nacional de Depósitos de Relaves 2026, desde el servicio ArcGIS público que usa https://www.sernageomin.cl/catastro-relaves.html (capa CD_R2026, con lat/lon WGS84 y estado 2026). |
| [seia.py](../hif/lentes/seia.py) | SEIA (Servicio de Evaluación Ambiental): proyectos de una comuna desde el buscador público. |
| [sernageomin.py](../hif/lentes/sernageomin.py) | Minería de Sernageomin para la precarga nacional: instalaciones mineras, pasivos ambientales mineros y proyectos de exploración del SIGEX. |
| [sinca.py](../hif/lentes/sinca.py) | SINCA (Ministerio del Medio Ambiente): estaciones de calidad del aire de una comuna y sus series diarias. |
| [sma.py](../hif/lentes/sma.py) | SMA · SNIFA datos abiertos: unidades fiscalizables, sancionatorios y fiscalizaciones de una comuna. |
| [snifa.py](../hif/lentes/snifa.py) | SMA · SNIFA, fichas de procedimientos sancionatorios: qué hechos consideró la SMA en cada procedimiento. |
| [contraloria.py](../hif/lentes/contraloria.py) | Contraloría: los dictámenes sobre permisos, planes reguladores y obras, traídos con Croma y guardados en el almacén, sin destinatario ni nombres de personas. |
| [seia_expediente.py](../hif/lentes/seia_expediente.py) | SEIA: la ficha y el expediente (lista de documentos) de cada proyecto, leídos con Firecrawl y guardados en el almacén, sin datos de contacto ni nombres de personas. |

### `hif/normativa/`: Normativa chilena: leyes por artículo y verificación de citas

| Módulo | Qué hace |
|---|---|
| [contexto.py](../hif/normativa/contexto.py) | Una ley con su contexto: cómo la aplican los tribunales y los organismos (vía Croma, 1 crédito por búsqueda). Lo usan el MCP y La Ley Clara. |
| [fuentes.py](../hif/normativa/fuentes.py) | Resuelve cualquier ley chilena a un formato único: artículos con texto oficial, versión o fecha de lectura y advertencias. |
| [historial.py](../hif/normativa/historial.py) | Historial de versiones de una norma (Ley Chile vía Croma): qué ley la cambió, desde cuándo y qué artículos tocó. |
| [indice.py](../hif/normativa/indice.py) | Normas precargadas: texto oficial leído una vez desde bcn.cl, cortado por artículo y guardado en hif/normas/. |
| [presupuesto.py](../hif/normativa/presupuesto.py) | Presupuesto diario y tope por IP del servidor MCP público (chile-law). |
| [texto_bcn.py](../hif/normativa/texto_bcn.py) | Corta por artículo el texto de una norma leída desde la página de Ley Chile (bcn.cl) y le quita las notas al margen. |
| [verificacion.py](../hif/normativa/verificacion.py) | verify_citation: comprueba sin IA si una cita está literal en el artículo oficial y, si no, entrega el pasaje correcto. |

### `hif/services/`: Clientes de servicios externos (cada uno con check() y fetch())

| Módulo | Qué hace |
|---|---|
| [base.py](../hif/services/base.py) | Tipos compartidos por todos los clientes de servicios. |
| [buk.py](../hif/services/buk.py) | Buk: plataforma de RR.HH. (sponsor). Opcional: necesita el tenant de una empresa cliente. |
| [cesium.py](../hif/services/cesium.py) | Cesium ion: terreno mundial, edificios OSM 3D e imagen satelital para el globo del dashboard (#45). |
| [claude.py](../hif/services/claude.py) | Claude (Anthropic): el cerebro del agente. |
| [croma.py](../hif/services/croma.py) | Croma: datos de gobierno para agentes (Ley Chile, PJUD, CMF, SII, Contraloría…). |
| [elevenlabs.py](../hif/services/elevenlabs.py) | ElevenLabs: voz (texto a voz, transcripción y agentes de voz). |
| [firecrawl.py](../hif/services/firecrawl.py) | Firecrawl: búsqueda web y extracción de sitios a datos estructurados. |
| [google_maps.py](../hif/services/google_maps.py) | Google Maps Platform: geocoding (dirección ↔ coordenadas) y Street View, siempre acotado a Chile. |
| [mistral.py](../hif/services/mistral.py) | Mistral AI: modelos de lenguaje y embeddings. |
| [nominatim.py](../hif/services/nominatim.py) | Nominatim (OpenStreetMap): buscador de direcciones gratuito, sin cuenta ni llave. Acotado a Chile. |
| [payku.py](../hif/services/payku.py) | Payku: pasarela de pagos (track de sponsor). Usa sandbox salvo que `PAYKU_ENV=production`. |
| [wallbit.py](../hif/services/wallbit.py) | Wallbit: neobanco con API pública. **Este cliente es de solo lectura a propósito.** |

### `hif/`: Núcleo compartido

| Módulo | Qué hace |
|---|---|
| [agente.py](../hif/agente.py) | Agente de normativa (#6 y #7): Claude con herramientas que van a Croma y Firecrawl por MCP. |
| [calle.py](../hif/calle.py) | Capa Calle de «Lo que viene» (issue #38): reportes de vecinos por voz, en el mapa, junto al proyecto más cercano. |
| [config.py](../hif/config.py) | Almacén central de llaves API. |
| [fuentes.py](../hif/fuentes.py) | Registro de las fuentes que el agente leyó en una consulta (#7). |
| [almacen.py](../hif/almacen.py) | El almacén: cada página que leemos de la web queda guardada, con sus versiones, y se puede buscar. Lleva la bitácora de qué cambió. |
| [zona/agente.py](../hif/zona/agente.py) | El agente investigador: un modelo elige herramientas del MCP, sigue pistas y responde solo lo que pasa el verificador. Con topes de pasos y de gasto. |
| [zona/verificador.py](../hif/zona/verificador.py) | Revisa con código cada hallazgo del agente contra lo que leyó: cifras, cita literal, enlaces y certeza. |
| [zona/cerebros.py](../hif/zona/cerebros.py) | Los modelos que pueden mover el agente (Claude, Cerebras, Mistral o cualquier servicio con el formato de OpenAI), detrás de una misma interfaz, con su costo. |
| [monitores.py](../hif/monitores.py) | Trae al almacén lo que detectan los monitores de Firecrawl (SEIA diario, SNIFA semanal): el texto y el cambio, con el juicio de si importa. |
| [http.py](../hif/http.py) | Cliente HTTP compartido y errores comunes de los servicios externos. |
| [mcp.py](../hif/mcp.py) | Los sponsors por MCP: un cliente local que habla con el servidor MCP de cada uno. |
| [privacidad.py](../hif/privacidad.py) | Oculta datos personales (RUT, correos, teléfonos y nombres de personas) antes de guardar un texto. |
| [prompts.py](../hif/prompts.py) | Arma el system prompt del agente desde prompts/ (#6). Cambiar el comportamiento = editar Markdown, no código. |
| [servidor_mcp.py](../hif/servidor_mcp.py) | chile-law: la ley chilena lista para agentes, como servidor MCP. Cualquier agente (claude.ai, Claude Code, el de otro equipo) consulta normas chilenas y nunca cita algo que no esté en el texto oficial vigente. |
| [verify.py](../hif/verify.py) | Verificación dura de citas (#7): ninguna cita llega a la persona (ni a la voz) sin pasar por aquí. |

### `dashboard/src/`: La app web (React + Cesium)

| Módulo | Qué hace |
|---|---|
| [App.tsx](../dashboard/src/App.tsx) | Pantalla principal: junta la portada, la conversación, el globo y la ficha, y maneja el flujo de la consulta. |
| [actuar.ts](../dashboard/src/actuar.ts) | «Toma acción» después del reporte: el plan de pasos (hif/zona/actuar.py), la carta firmada, los plazos en días hábiles y el seguimiento de lo que la persona ya envió. Los datos personales y los trámites viven solo en est… |
| [agente.ts](../dashboard/src/agente.ts) | Hook `useAgente`: la conversación con AnIA (agente de ElevenLabs) por texto o voz. |
| [api.ts](../dashboard/src/api.ts) | Prefijo de la API: "/api", que Vite pasa a la API local en Python (hif/zona/api.py). |
| [componentes/Acciones.tsx](../dashboard/src/componentes/Acciones.tsx) | «¿A quién le pregunto?»: borradores por lente. Nunca se envían solos: la persona los revisa y los manda. */ |
| [componentes/Actuar.tsx](../dashboard/src/componentes/Actuar.tsx) | Panel «Toma acción»: qué puede hacer la persona según lo encontrado, con borradores. |
| [componentes/BarraConsulta.tsx](../dashboard/src/componentes/BarraConsulta.tsx) | La consulta del lugar que se está mirando (no hay en el reporte conjunto). */ |
| [componentes/ControlAfectacion.tsx](../dashboard/src/componentes/ControlAfectacion.tsx) | Controles de afectación del aire: escenario, hora y rumbo del viento. |
| [componentes/ControlCapas.tsx](../dashboard/src/componentes/ControlCapas.tsx) | Las capas del aire no vienen en `proyectos.capas`: el globo las dibuja aparte y las prende con estas llaves. */ |
| [componentes/ControlComunas.tsx](../dashboard/src/componentes/ControlComunas.tsx) | Botón «Comunas»: compara las comunas por el índice nacional y las pinta en el globo. |
| [componentes/Conversacion.tsx](../dashboard/src/componentes/Conversacion.tsx) | La conversación con AnIA en pantalla (mensajes, micrófono, lugares que menciona). |
| [componentes/FichaVista.tsx](../dashboard/src/componentes/FichaVista.tsx) | Muestra la ficha de la zona: datos con su fuente y su nivel de certeza. |
| [componentes/Guia.tsx](../dashboard/src/componentes/Guia.tsx) | Guía de tres pasos, la primera vez que la persona llega al mapa. |
| [componentes/Inicio.tsx](../dashboard/src/componentes/Inicio.tsx) | Portada: perfiles (busco vivir, construyo, municipio), sugerencias de preguntas y buscador. |
| [componentes/Mapa.tsx](../dashboard/src/componentes/Mapa.tsx) | Mapa 2D del lugar con los proyectos y la marca seleccionada. |
| [componentes/Proyectos.tsx](../dashboard/src/componentes/Proyectos.tsx) | Lista de proyectos que vienen y «lo prometido vs. el historial» de fiscalización. |
| [componentes/Recorrido.tsx](../dashboard/src/componentes/Recorrido.tsx) | El avance de la investigación por etapas, con las fuentes revisadas. |
| [componentes/Reporte.tsx](../dashboard/src/componentes/Reporte.tsx) | Piezas del reporte: hallazgos, citas con su fuente y lectura en voz alta. |
| [componentes/ReporteConjunto.tsx](../dashboard/src/componentes/ReporteConjunto.tsx) | Los lugares que resume (si cambian, hay que pedirlo de nuevo). */ |
| [componentes/Simple.tsx](../dashboard/src/componentes/Simple.tsx) | La explicación «en simple» de la respuesta. |
| [componentes/Tablero.tsx](../dashboard/src/componentes/Tablero.tsx) | Tablero de indicadores (salud, seguridad, conectividad, calidad de vida…). |
| [componentes/comun.tsx](../dashboard/src/componentes/comun.tsx) | Colores, estados y piezas compartidas por los componentes. |
| [comunas.ts](../dashboard/src/comunas.ts) | Escala divergente de las comunas (#128): percentil nacional en 5 clases, de peor (rojo) a mejor (azul), con gris al medio («cerca de la mediana»). Azul: rampa secuencial documentada de la skill dataviz (pasos 250 y 550).… |
| [conjunto.ts](../dashboard/src/conjunto.ts) | Reporte conjunto: compara varios lugares ya investigados en una tabla de métricas. |
| [estado.ts](../dashboard/src/estado.ts) | Estado de la consulta (fase, etapa, fuentes) y su reductor. |
| [cuadra.ts](../dashboard/src/cuadra.ts) | Lo que AnIA recibe cuando revisa «Tu cuadra»: señales, pasos y las reglas para contarlo. |
| [globo/Cuadra.tsx](../dashboard/src/globo/Cuadra.tsx) | «Tu cuadra» en el globo: elegir un punto, sus datos, los edificios en 3D pintados por pisos y la simulación de un edificio con su sombra. |
| [globo/Expediente.tsx](../dashboard/src/globo/Expediente.tsx) | El expediente del SEIA dentro de la ficha de un proyecto: estado, inversión, últimos documentos y los que entraron desde la lectura anterior, desde el almacén local. |
| [globo/Division.tsx](../dashboard/src/globo/Division.tsx) | «Antes y después»: el mapa partido por una línea que se arrastra, con el mosaico Sentinel-2 de un año a cada lado. |
| [globo/Globo.tsx](../dashboard/src/globo/Globo.tsx) | El globo 3D (Cesium): capas, lentes precargadas, pluma de afectación y encuadres. |
| [globo/Navegacion.tsx](../dashboard/src/globo/Navegacion.tsx) | Controles de navegación del globo (acercar, girar, volver). |
| [globo/camara.ts](../dashboard/src/globo/camara.ts) | Más cerca de esto la cámara se mete en el suelo; más lejos, Chile ya cabe entero (#132). */ |
| [globo/colores.ts](../dashboard/src/globo/colores.ts) | Colores de estado (bueno · aviso · serio), siempre con su etiqueta de % de la norma. Sin Cesium: van al bundle inicial. */ |
| [globo/enlace.ts](../dashboard/src/globo/enlace.ts) | El enlace recuerda la cámara del globo y el punto de «Tu cuadra» (`#v=…&p=…`). |
| [globo/etiquetas.ts](../dashboard/src/globo/etiquetas.ts) | Etiquetas que no se pisan: si dos chocan en pantalla, se ve la de más prioridad (y, a igual prioridad, la más cercana a la cámara). Las demás se esconden hasta que haya espacio; su dato sigue en la ficha al tocarlas. En … |
| [globo/pluma.ts](../dashboard/src/globo/pluma.ts) | Pluma de partículas (modelo lagrangiano simple, ≈ ilustrativo). Sin Cesium: posiciones en metros en el marco local de cada fuente (x este, y norte, z altura sobre el suelo de la fuente). Cada partícula sale de una chimen… |
| [investigaciones.ts](../dashboard/src/investigaciones.ts) | Varias investigaciones en paralelo (hasta 3) y el reporte conjunto. |
| [main.tsx](../dashboard/src/main.tsx) | Punto de entrada: monta la app en la página. |
| [metricas/Metricas.tsx](../dashboard/src/metricas/Metricas.tsx) | metricas: métricas de todo lo que «Lo que viene» tiene listo (hif/zona/metricas.py), más los trámites de esta persona, que se cuentan aquí mismo con lo guardado en el navegador (nunca van al servidor). |
| [reporte.ts](../dashboard/src/reporte.ts) | El reporte corto: la pregunta de la persona, la respuesta directa y lo que encontramos, en un minuto. |
| [tipos.ts](../dashboard/src/tipos.ts) | Espejo de hif/zona/tipos.py y de los eventos de hif/zona/investigar.py. |
| [voces.ts](../dashboard/src/voces.ts) | Un solo canal para la narración de los reportes («▶ Escuchar» y la respuesta que suena sola): nunca suenan dos |

### `scripts/`: Precargas, chequeos y utilidades

| Módulo | Qué hace |
|---|---|
| [agente.py](../scripts/agente.py) | Pregúntale al agente de normativa desde la terminal. |
| [capturar_pantallas.mjs](../scripts/capturar_pantallas.mjs) | Capturas del globo «¿Qué pasa en tu zona?» para Pantallas/ (jurado y video de respaldo). Usa Playwright sin interfaz (headless) y no agrega dependencias: recibe la ruta de playwright-core por variable de entorno. Usa un … |
| [cargar_audios.py](../scripts/cargar_audios.py) | Carga en lote los audios de prueba de la capa Calle (issue #38): los 20 a 30 que graba el equipo para la demo. |
| [catalogo_mistral.py](../scripts/catalogo_mistral.py) | Genera docs/mistral/modelos.md: todos los modelos de Mistral con su id, estado, contexto y precio. |
| [check.py](../scripts/check.py) | Valida cada llave y muestra su estado y los créditos restantes. |
| [check_mcp.py](../scripts/check_mcp.py) | Levanta el servidor MCP de cada sponsor y lista sus herramientas. No llama ninguna herramienta: no gasta créditos. |
| [crear_agente_voz.py](../scripts/crear_agente_voz.py) | Crea (o actualiza) el agente de ElevenLabs del globo «¿Qué pasa en tu zona?». |
| [demo_mar.py](../scripts/demo_mar.py) | Precalcula las 3 preguntas de la demo de la lente «Mar» (issue #36) y las guarda en data/lentes/<slug>/demo_mar.json. |
| [evaluar_agente.py](../scripts/evaluar_agente.py) | Corre tests/casos_agente.json contra el agente REAL (Claude + Croma/Firecrawl por MCP). GASTA tokens y créditos. |
| [evaluar_citas.py](../scripts/evaluar_citas.py) | Evaluación del pitch: ¿cuántas citas legales inventa Claude solo y cuántas con chile-law? (paso 5 de la especificación). |
| [fetch.py](../scripts/fetch.py) | Obtiene lo necesario de cada servicio. |
| [laminas_pdf.py](../scripts/laminas_pdf.py) | Genera docs/pitch-laminas.pdf desde docs/pitch-laminas.html y revisa que ninguna lámina se desborde (#127). |
| [precargar_acuicultura.py](../scripts/precargar_acuicultura.py) | Precarga las capas de acuicultura de una comuna costera para la lente «Mar» de Lo que viene (issue #36). |
| [precargar_areas_protegidas.py](../scripts/precargar_areas_protegidas.py) | Precarga las áreas protegidas oficiales del Ministerio del Medio Ambiente alrededor de una lente de Lo que viene. |
| [precargar_areas_verdes.py](../scripts/precargar_areas_verdes.py) | Precarga las plazas y parques de OpenStreetMap de una lente de Lo que viene, para la capa del globo (#113). |
| [precargar_base_offline.py](../scripts/precargar_base_offline.py) | Arma el mapa base sin red de cada lente: tierra y mar, rutas principales y nombres de localidades (#72). |
| [precargar_calidad_agua.py](../scripts/precargar_calidad_agua.py) | Precarga las estaciones de calidad del agua (DGA y, en el mar, POAL de DIRECTEMAR) de una o más lentes (#106). |
| [precargar_capitales.py](../scripts/precargar_capitales.py) | Precarga las capitales regionales y el Gran Santiago como lentes, de la más poblada a la menos. |
| [precargar_cobertura.py](../scripts/precargar_cobertura.py) | Precarga la cobertura móvil 4G y 5G que declaran las operadoras ante SUBTEL, recortada a la comuna de cada lente (#111). |
| [precargar_comisarias.py](../scripts/precargar_comisarias.py) | Cuarteles de Carabineros y de la PDI de cada lente, para la capa «comisarias» del globo (#109). |
| [precargar_sae.py](../scripts/precargar_sae.py) | Cupos y vacantes de cada colegio, del Sistema de Admisión Escolar del MINEDUC, a `data/comunas/sae.csv`. |
| [precargar_comunas.py](../scripts/precargar_comunas.py) | Comunas comparadas en el globo (#128): el índice comparativo de las 346 comunas y sus límites oficiales, en data/comunas/ (versionado: la demo no sale a la red). |
| [precargar_conectividad.py](../scripts/precargar_conectividad.py) | Precarga la internet fija en el hogar (SUBTEL, #99) en una o más lentes. |
| [precargar_grupos.py](../scripts/precargar_grupos.py) | Une las capas de polígonos de las comunas de una ciudad en un solo archivo por capa (data/grupos/<grupo>/). |
| [precargar_lente.py](../scripts/precargar_lente.py) | Precarga los datos de una lente de «Lo que viene» (#42): proyectos SEIA + historial SMA de una comuna. |
| [precargar_luz.py](../scripts/precargar_luz.py) | Precarga la luz nocturna (radiancia VIIRS de NASA Black Marble, vía NASA GIBS) de una o más lentes (#105). |
| [precargar_nacional.py](../scripts/precargar_nacional.py) | Precarga nacional del «peritaje ciudadano»: lo que la búsqueda lee de archivos porque la fuente oficial no tiene un servicio que se pueda consultar por coordenadas. |
| [precargar_norma.py](../scripts/precargar_norma.py) | Precarga una norma desde su página oficial en Ley Chile (bcn.cl): la lee, la corta por artículo y la guarda. |
| [precargar_salud.py](../scripts/precargar_salud.py) | Hospitales, CESFAM, urgencias y clínicas de cada lente, para la capa «salud» del globo (#110). |
| [precargar_seguridad.py](../scripts/precargar_seguridad.py) | Casos policiales del CEAD y límite comunal de cada lente, para la capa «seguridad» del globo (#108). |
| [precargar_snifa.py](../scripts/precargar_snifa.py) | Precarga el detalle de los procedimientos sancionatorios de la SMA (fichas SNIFA) en una o más lentes. |
| [ver_mejoras.py](../scripts/ver_mejoras.py) | Muestra las sugerencias que dejó la gente con `/mejoras` en el chat, la más nueva primero, con el lugar y la pregunta que estaba mirando. |
| [leer_contraloria.py](../scripts/leer_contraloria.py) | Trae con Croma los dictámenes de la Contraloría sobre permisos, planes reguladores y obras, y los guarda en el almacén, con un tope de créditos. |
| [leer_seia.py](../scripts/leer_seia.py) | Lee con Firecrawl la ficha y el expediente de los proyectos del SEIA (en trámite primero) y los guarda en el almacén, con un tope de créditos. |
| [precargar_territorio_sanitario.py](../scripts/precargar_territorio_sanitario.py) | Precarga el territorio operacional de las sanitarias (SISS) alrededor de una o más lentes (#107). |
| [precargar_transitorios.py](../scripts/precargar_transitorios.py) | Precalcula, para cada artículo de una norma precargada, los artículos transitorios de las leyes que lo modificaron y que lo mencionan (hif.normativa.fuentes.transitorios_relacionados), y los guarda en su JSON de hif/norm… |
| [preparar_cielo.py](../scripts/preparar_cielo.py) | Prepara la caché de la capa Cielo (#39): data/lentes/<lugar>/cielo/{antes,despues}.png y resultado.json. |
| [probar_mcp_publico.py](../scripts/probar_mcp_publico.py) | Prueba el servidor MCP chile-law como lo haría un cliente externo (claude.ai, otro agente): por HTTP, desde afuera. |
| [redactar_solicitud_sernapesca.py](../scripts/redactar_solicitud_sernapesca.py) | Redacta el borrador de solicitud de transparencia a Sernapesca para la lente «Mar» de Lo que viene (issue #36). |
| [set_keys.py](../scripts/set_keys.py) | Guarda las llaves API en `.env` (permisos 600). Los secretos no se muestran al escribirlos. |
| [validar_textos.py](../scripts/validar_textos.py) | Valida cada texto de la búsqueda contra la base real y el índice comparativo contra el ICVU. |
| [zona.py](../scripts/zona.py) | Prueba el agente investigador de zonas en la terminal, etapa por etapa. |
