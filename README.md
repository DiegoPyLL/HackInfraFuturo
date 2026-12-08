# Lo que viene

> *No voy a dejar que no ganar un premio apague mis ideas. Lo que busco es ganar en conocimiento y disfrutar en esta experiencia.*
>
> — Rodrigo papi becker

**¿Qué proyectos vienen cerca de mi casa y cómo cambia mi calidad de vida?**

Una búsqueda sobre un globo 3D que responde esa pregunta para cualquier lugar de Chile, con fuentes oficiales chilenas. Junta lo que hoy está repartido en el SEIA, la Superintendencia del Medio Ambiente, el Censo, la DGA, SUBPESCA, el MINVU y Ley Chile. Contrasta lo que prometió cada proyecto con lo que el Estado le ha fiscalizado, y termina en un borrador para participar o reclamar a tiempo.

Hoy tiene precargadas **345 de las 346 comunas del país** (todas menos Antártica): los 18,5 millones de habitantes del Censo 2024, unos 1,07 millones de registros oficiales y 69 fuentes que se consultan en vivo.

Proyecto del track **Sociedad, Ciudades y Territorio** de [Hack Infra Futuro 2026](https://hackinfrafuturo.cl): *«La información con que se planifican las ciudades está dispersa y es ilegible. Construye software que la ordene y la haga entendible.»*

## El problema

Para saber qué se va a construir cerca de tu casa hay que revisar el SEIA proyecto por proyecto, cruzarlo a mano con las fiscalizaciones de la SMA, buscar el Censo y la ley que aplica. Cada sistema habla su propio idioma y ninguno suma el efecto de todos los proyectos juntos. La información existe, pero una persona no la puede leer, y se entera cuando el plazo para opinar ya pasó.

## Un motor, tres territorios

No son tres productos. Es un mismo motor con tres **lentes**: cambian las fuentes, las capas del mapa y los indicadores; el flujo y las garantías son los mismos. Las tres zonas de la demo:

| | 🏙️ Ciudad | ⛏️ Industria y minería | 🐟 Mar y acuicultura |
|---|---|---|---|
| **Lugar de la demo** | Estación Central | Mejillones | Calbuco |
| **Quién pregunta** | Una vecina | Un vecino | Un pescador artesanal |
| **Su pregunta** | ¿Cuánta gente nueva llega y alcanzan los servicios? | Con todos estos proyectos, ¿mi calidad de vida mejora o empeora? | ¿Qué le hacen las salmoneras al mar del que vivo? |
| **Población (Censo 2024)** | 181.049 | 14.084 | 36.474 |
| **Proyectos en el SEIA** | 310 | 650 | 427 |
| **Unidades fiscalizadas por la SMA** | 119 (22 sancionatorios) | 96 (12 sancionatorios) | 242 (19 sancionatorios) |

Cifras de la precarga del 5-dic-2026. Después se precargaron las capitales regionales, el Gran Santiago y el resto del país, todo en [data/lentes/](data/lentes/). Cada cifra lleva su fuente y su fecha.

## Qué hace

1. **Pregunta** en texto, conversando con AnIA (por texto o voz) o tocando un lugar en el globo. La búsqueda entiende una comuna, una dirección o «X, Santiago», y abre cada comuna en su ciudad (Isla de Pascua en Hanga Roa, no en el centro de la isla).
2. **Contexto:** detecta la lente y el lugar. Si falta algo, lo pregunta.
3. **Proyectos:** lo que viene en la zona, con su estado: aprobado, en trámite, sancionado o fiscalizado. La ficha de un proyecto muestra su **expediente del SEIA**: estado, inversión, documentos y los que entraron desde la última lectura.
4. **Promesa vs. historial:** lo que comprometió cada proyecto en su resolución ambiental (RCA, en el SEIA) frente a lo que la SMA le fiscalizó y sancionó.
5. **Lo que está pasando:** las noticias de los diarios sobre la pregunta y sobre los problemas recientes de la comuna (cortes de agua, incendios, aluviones…). Salen con el titular literal, el medio y la fecha, marcadas «En la prensa · no es dato oficial».
6. **Calle:** reportes y mensajes anónimos de vecinos, siempre marcados como no verificados.
7. **Tu cuadra:** la persona toca un punto del mapa y ve cuánta gente vive alrededor (manzanas del Censo 2024) y **cuánto cambió desde el Censo 2017** («Barrio nuevo» si antes no había nadie), qué proyectos hay y **cuántos ingresaron cada año**, cuántas personas tiene inscritas su consultorio, cuántas vacantes ofrecen los colegios cercanos y la altura que permite el plan regulador donde el MINVU la publica. Ve los edificios en 3D, pintados por pisos, por el año en que aparecen o contra lo permitido, y puede simular un edificio: la sombra el día con menos sol y la gente que llegaría. **Antes y después** parte el mapa en dos años de imágenes de satélite. Ver [docs/CUADRA.md](docs/CUADRA.md).
8. **¿Va a haber sol?** «¿Va a haber sol en mi casa de Manuel Barrios 4479 a las 12?» se responde con el pronóstico por hora en ese punto, la sombra de los edificios vecinos (hasta 400 m) y la del relieve (hasta 30 km), y las horas de sol directo del día. Lo arma el código, sin IA, y dice lo que no sabe (los árboles).
9. **Respuesta en simple:** texto, globo con capas, ficha, citas verificadas y **lo que no sabemos**. Al final, «¿Te sirvió?».
10. **Acción:** «¿A quién le pregunto?» redacta una observación en el SEIA, una denuncia a la SMA o una solicitud de transparencia, entre 12 organismos, con su plazo legal y fundamento. Es solo un borrador: la persona lo revisa y lo envía ella.

Lo simulado y lo estimado van marcados ≈ y dicen cómo se calcularon.

## El globo

- **Capas:** cobertura móvil (SUBTEL), comisarías y delitos (Carabineros, CEAD), luz nocturna (NASA), alcantarillado y calidad del agua, plazas y áreas verdes, salud; en Mejillones, la **pluma** de lo que sale de las chimeneas con el viento hora a hora.
- **Comunas:** pinta y compara las 346 comunas con el índice de calidad de vida, por percentil nacional. La página `/indice` explica cómo se calcula; los pesos parten iguales y la persona los puede cambiar. El **precio de la vivienda** (SII y Aguila) va como eje aparte y no entra al puntaje.
- **Clima:** pronóstico de lluvia y temperatura de todas las comunas (Open-Meteo, sin llave).
- **Tres vistas del mapa:** satélite, satélite con nombres y calles, o mapa de calles. Edificios de maqueta con sombra, la luz del sol según la hora real, relieve sombreado y mar con oleaje. Una leyenda chica dice qué está pintado.
- **En el celular:** el mapa arriba y los resultados en una hoja que se arrastra; Capas, Comunas, Clima, Tu cuadra y la ficha abren como hojas que se bajan con el dedo.

Otras páginas:

| Página | Qué muestra |
|---|---|
| `/metricas` | Cuánto dato hay, por fuente y por comuna |
| `/indice` | ¿Cómo se calcula? El índice comparativo, paso a paso, con pesos ajustables |
| `/salud-datos` | Qué sabemos de cada comuna, en un mapa, y qué datos no cuadran |
| `/consultas` | La bitácora de consultas (solo para el equipo) |
| `/api/docs` | La documentación de la API (Swagger) |

## Fuentes y nivel de certeza

Cada dato muestra su **fuente, fecha, organismo responsable y nivel de certeza**:

- **✔ oficial:** dato oficial del punto y vigente.
- **≈ aproximado:** zona general, capa más antigua que el último plan conocido o valor leído de un PDF.
- **? sin dato:** no hay dato público. Nunca se muestra como «no hay riesgo»: se ofrece la solicitud de transparencia.

Fuentes que usa hoy: SEIA y SMA (SNIFA), Censo 2017 y 2024 (INE), DGA (derechos de agua), SINCA (calidad del aire), Sernageomin (relaves), SUBPESCA (concesiones de acuicultura), áreas protegidas (MMA), GeoIDE del MINVU (planes reguladores y áreas de riesgo), MINSAL, MINEDUC, SUBTEL, Carabineros y CEAD, SISS, SII, Open-Meteo, OpenStreetMap, Red Movilidad, y Ley Chile, Contraloría y la Corte Suprema vía [Croma](https://croma.run). Lista completa: [hif/zona/fuentes.csv](hif/zona/fuentes.csv).

**Ninguna cita llega a la persona sin pasar por código** ([hif/verify.py](hif/verify.py), [hif/zona/validar.py](hif/zona/validar.py)): si el texto citado no está literal en la fuente oficial, no se muestra. Las cifras no toleran ni una diferencia: «807 viviendas» pasa, «870» no.

## Probar la demo

Requiere Python 3.11 o superior, y Node con pnpm. Requisitos completos y qué hace cada módulo: [docs/MODULOS.md](docs/MODULOS.md).

```bash
uv sync                                           # o: python -m venv .venv && pip install -e ".[dev]"
cd dashboard && npx pnpm install && npx pnpm dev  # API en 127.0.0.1:8765 + web en http://localhost:5173
```

Escribe un lugar de Chile y una pregunta, o toca el globo. Preguntas para empezar:

- «Vivo en Mejillones, ¿qué proyectos vienen y cómo cambia mi calidad de vida?»
- «¿Qué le hacen las salmoneras al mar de Calbuco?»
- «¿Cuánta gente nueva llega a Estación Central y alcanzan los servicios?»
- «¿Va a haber sol en Plaza Ñuñoa a las 17:00?»

Un link abre la app con la consulta ya hecha, útil para un QR: `http://localhost:5173/?lugar=Calbuco&pregunta=¿Qué le hacen las salmoneras al mar?`

**Llaves.** Sin ninguna, la ficha sale igual: clasificación por reglas, sin búsqueda web ni explicación en simple. `python scripts/set_keys.py` pide las llaves sin mostrarlas, `python scripts/check.py` las valida y `GET /api/salud` dice qué está activo. Todas las variables están en [.env.example](.env.example).

| Llave | Qué suma |
|---|---|
| `MISTRAL_API_KEY` | La explicación en simple y la búsqueda web |
| `GOOGLE_API_KEY` | Gemini: redacta la explicación si Mistral no responde |
| `FIRECRAWL_API_KEY` | Las noticias, las fichas de la SMA y los expedientes del SEIA. `FIRECRAWL_API_KEY_RESPALDO` sigue con otra cuenta si la primera se queda sin créditos |
| `ELEVENLABS_API_KEY` y `ELEVENLABS_AGENT_ID` | La portada pasa a ser una conversación con AnIA, por texto o voz, y el botón «Escuchar» |
| `CESIUM_ION_TOKEN` | Relieve, edificios 3D y las tres vistas del mapa |
| `ANTHROPIC_API_KEY` o `CEREBRAS_API_KEY` | El agente investigador (ver más abajo) |
| `CROMA_API_KEY` | Ley chilena, fallos y dictámenes |

**Publicarla en internet** (globo en Vercel, API en Render, modo público sin gasto): ver [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md). Al 8-dic todo está listo en `main`, pero todavía no está publicada. `python scripts/probar_imagen.py` construye la imagen de Docker y la prueba con los límites de Render (512 MB, medio CPU).

## Para otros agentes: API, MCP y agente investigador

**API por comuna y recurso** (`/v1`), documentada en `/api/docs`:

```
GET  /v1/comunas/ñuñoa/hospitales           un recurso de una comuna (proyectos, comisarías, plazas…)
GET  /v1/lugar?lat=-33.45&lon=-70.68         en qué comuna cae un punto
GET  /v1/lugar/proyectos?lat=…&lon=…&radio=2000   un recurso en un círculo o rectángulo, aunque cruce comunas (JSON, GeoJSON o CSV)
POST /v1/comunas/{comuna}/preguntar          la investigación completa
POST /v1/comunas/{comuna}/reclamar           un problema ▶ organismo, canal, plazo y borrador
POST /v1/comunas/{comuna}/encargo            el agente investigador
```

**Servidor MCP `lo-que-viene`**, con 31 herramientas: la ley chilena con citas verificadas (`chile_law_*`, `verify_citation`), los lugares (`comuna`, `cerca`, `buscar_proyectos`, `indicadores`, `fiscalizacion`, `comparar_comunas`, `tu_cuadra`, `simular_edificio`…), la acción (`reclamar`, `plan_de_accion`), el almacén (`buscar_paginas`, `cambios_paginas`, `leer_pagina`) y el `encargo`. Va montado en `/mcp` de la API, o por separado:

```bash
python -m hif.servidor_mcp                    # local (stdio)
python -m hif.servidor_mcp --http --port 8000 # HTTP en /mcp
```

**Agente investigador** (`encargo`): un modelo elige las herramientas, sigue pistas y responde solo lo que el código verificó contra lo leído ([hif/zona/verificador.py](hif/zona/verificador.py)); lo que no calza se elimina y se dice. Usa Claude si hay credenciales; si no, Cerebras, Mistral o cualquier servicio con el formato de OpenAI. Tiene tope de pasos y de gasto. Todavía no se ha probado con un modelo real: las pruebas usan un modelo de guion con las herramientas de verdad.

**Almacén:** lo que se lee de la web con Firecrawl (fichas de la SMA, expedientes del SEIA, dictámenes de la Contraloría vía Croma) queda guardado en `data/almacen.sqlite`, con sus versiones y lo que cambió entre una y otra. Los monitores de Firecrawl llegan solos al almacén, con un juicio de si el cambio importa. Respaldo diario en `data/respaldos/`.

Detalle de todo esto: [docs/API-Y-AGENTE.md](docs/API-Y-AGENTE.md). Publicar el MCP: [docs/PUBLICAR_MCP.md](docs/PUBLICAR_MCP.md).

## Bitácora de consultas

Cada pregunta, venga de la pantalla, de AnIA, de `/v1`, del MCP o de un script, queda guardada con lo que se pidió, lo que entendió el motor, lo que respondió, cada fuente con su estado y la traza completa para reproducirla paso a paso. Así se sabe qué pregunta la gente, qué no sabemos responder y qué fuente falla. «¿Te sirvió?» alimenta lo mismo.

Un mensaje en el chat que empieza con **`/mejoras`** no va a AnIA: queda como sugerencia para el equipo (`scripts/ver_mejoras.py`).

Se lee en `/consultas`, por `GET /api/consultas` o con `scripts/consultas.py`, solo desde el servidor o con la llave del equipo. Ver [docs/CONSULTAS.md](docs/CONSULTAS.md).

## Privacidad

- No guardamos el audio: se descarta después de transcribirlo.
- **La IP nunca se guarda:** la bitácora usa un seudónimo. A las preguntas y comentarios se les quitan RUT, correos, teléfonos y nombres. La dirección que se escribe en una consulta sí queda en la bitácora, con las coordenadas redondeadas a unos 10 m. Las consultas se borran al año y los registros de cada request a los 90 días.
- Los reportes de vecinos se guardan sin RUT, correos, teléfonos ni nombres, con una ubicación aproximada (unos 100 m en ciudad y 500 m en industria y mar), por 90 días.
- Lo que se guarda en el almacén no lleva datos de contacto ni nombres de personas naturales. En el sitio público, los titulares que son personas naturales salen como «titular persona natural».

El aviso [docs/PRIVACIDAD.md](docs/PRIVACIDAD.md) explica qué datos van a cada servicio externo y a qué país, según la Ley 21.719. No reemplaza una revisión legal.

## Límites y cuidados

- **Explica, no asesora:** no da asesoría legal ni reemplaza el Certificado de Informaciones Previas.
- **No es un sitio del Gobierno de Chile:** no usa sus colores ni sus marcas.
- **Distingue el dato oficial del reporte de vecinos y de la prensa,** que siempre van marcados como no verificados.
- **Nunca envía nada a nombre de la persona:** entrega el borrador, el organismo y el plazo.
- **No es una herramienta para frenar proyectos:** es información para decidir y participar a tiempo, para vecinos, municipios e inmobiliarias.

## Equipo

[Marbeck-one](https://github.com/Marbeck-one) (Rodrigo) · [DiegoPyLL](https://github.com/DiegoPyLL) (Diego) · [JorgeSaurio](https://github.com/JorgeSaurio) (Jorge) · [Vafcen](https://github.com/Vafcen) (Vincent)

## Más documentación

| | |
|---|---|
| [docs/MODULOS.md](docs/MODULOS.md) | **Requisitos, la lógica de punta a punta y qué hace cada módulo** |
| [docs/FLUJOS.md](docs/FLUJOS.md) | Cómo funciona la app: la investigación por etapas, AnIA, «Toma acción» y el globo |
| [docs/CUADRA.md](docs/CUADRA.md) | «Tu cuadra»: cómo se calcula cada cosa y qué tan confiable es |
| [docs/INDICE.md](docs/INDICE.md) | El índice comparativo de comunas |
| [docs/API-Y-AGENTE.md](docs/API-Y-AGENTE.md) | La API `/v1`, el MCP, el almacén, las noticias y el agente investigador |
| [docs/CONSULTAS.md](docs/CONSULTAS.md) | La bitácora de consultas |
| [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) | Publicar en Vercel y Render, modo público y memoria |
| [docs/PRIVACIDAD.md](docs/PRIVACIDAD.md) | Qué datos van a cada servicio y a qué país |
| [docs/TECNICO.md](docs/TECNICO.md) | Instalación completa, agente de zonas, agente de normativa, chile-law y servicios |
| [docs/DISENO.md](docs/DISENO.md) | El diseño del producto y qué tomó de cada idea del equipo |
| [docs/BASES.md](docs/BASES.md) | Bases del evento |

```
hif/zona/       motor: lentes, herramientas, Tu cuadra, sol, noticias, agente, API (/api y /v1)
hif/lentes/     precarga de datos por lente (SEIA, SMA, Censo, DGA, SINCA, Contraloría…)
hif/            verificación de citas, servidor MCP, almacén, bitácora, privacidad, clientes de servicios
data/lentes/    datos precargados de 345 comunas
data/comunas/   índices por comuna para comparar; data/grupos/: polígonos del Gran Santiago; data/salud/: salud de los datos
dashboard/      la app: búsqueda sobre el globo 3D (Vite + React + Cesium), pnpm dev
prompts/        instrucciones del modelo (las lee hif/prompts.py)
scripts/        precargas de datos, chequeos y utilidades
docs/           documentación, láminas del pitch (PDF) y bases
Pantallas/      capturas de la app para el jurado
tests/          pruebas (pytest)
```
