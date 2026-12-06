# Demo en la mesa · «Lo que viene»

> ⚠️ **El chat «Lo que viene» se quitó el 6-dic-2026: la demo ahora es la búsqueda sobre el globo** (`dashboard/`). El guion de 3 minutos y las respuestas esperadas de abajo se escribieron para el chat en `--demo`, con respuestas precalculadas. La app investiga en vivo y puede mostrar otras cifras y otro orden. **Vuelve a ensayar el guion en la app antes de la mesa** y corrige las cifras que cambien.

Track 01 · Sociedad, Ciudades y Territorio. El jurado evalúa en la mesa, con el software funcionando: **la demo es el pitch**. Este documento sigue el guion y los números de [PITCH.md](PITCH.md) (PR #65). Todos los datos son del 5 de diciembre de 2026 y vienen de los archivos de `data/lentes/`.

> **«¿Qué viene a mi territorio y cómo me cambia la vida? La respuesta está repartida en siete organismos del Estado. Lo que viene la junta sobre un globo, con la fuente de cada número.»**

## Qué mostramos

Mostramos una **búsqueda sobre un globo 3D**. Cada consulta lleva el globo al lugar de la pregunta. Cada número muestra su fuente, su fecha y su nivel de certeza (✔ ≈ ?).

Es **un motor con tres lentes**. Una lente es un territorio con sus propias fuentes y capas del mapa. El flujo de la conversación y las reglas sobre los datos son iguales en las tres.

| Lente | Persona | Qué muestra |
|---|---|---|
| 🐟 **Calbuco** (mar) | Pescador artesanal | Concesiones de salmón, sanciones y lo que no se sabe del fondo marino |
| 🏙️ **Estación Central** (ciudad) | Vecina | Proyectos con evaluación ambiental, la calidad del aire y las instalaciones fiscalizadas |
| ⛏️ **Mejillones** (industria) | Vecino | Proyectos en calificación, el aire que ya no se mide y lo que cada proyecto prometió frente a lo que el Estado le fiscalizó |

Debajo hay **8 bases de datos de 7 organismos**:

- **SEA**, Servicio de Evaluación Ambiental: el **SEIA** (Sistema de Evaluación de Impacto Ambiental), donde está cada proyecto y su **RCA** (Resolución de Calificación Ambiental, que fija lo que el proyecto se comprometió a hacer).
- **SMA**, Superintendencia del Medio Ambiente: los datos abiertos de **SNIFA** (su sistema de fiscalización) y las fichas de cada procedimiento sancionatorio.
- **INE**, Instituto Nacional de Estadísticas: el Censo 2024.
- **Ministerio del Medio Ambiente**: **SINCA**, la red pública que mide la calidad del aire.
- **DGA**, Dirección General de Aguas: los derechos de agua.
- **SERNAGEOMIN**, Servicio Nacional de Geología y Minería: los depósitos de relaves.
- **SUBPESCA**, Subsecretaría de Pesca y Acuicultura: las concesiones de acuicultura.

El jurado también puede consultar estos datos desde su propio Claude, por **MCP** (Model Context Protocol, el estándar con que un asistente de IA se conecta a herramientas externas).

## 30 minutos antes de cada mesa

Hazlo en el computador que presenta, en este orden:

1. **Levanta la app** en una terminal y déjala abierta:
   ```sh
   cd dashboard && npx pnpm install && npx pnpm dev   # API en 127.0.0.1:8765 + web en http://localhost:5173
   ```
   Abre http://localhost:5173. Con `MISTRAL_API_KEY` en `.env` suma la búsqueda web y la explicación en simple; sin la llave, la ficha sale igual. Con `ELEVENLABS_API_KEY` y `ELEVENLABS_AGENT_ID`, la portada es la conversación con AnIA.
2. **Haz una consulta de prueba** por lente (Calbuco, Estación Central y Mejillones) y revisa que lleguen los 4 pasos y la respuesta.
3. **Publica el MCP**, si no está arriba: `scripts/publicar_mcp.sh`, y deja esa terminal abierta. En otra terminal, `uv run python scripts/probar_mcp_publico.py https://rekindle-backtrack-prancing.ngrok-free.dev/mcp` tiene que terminar en `Todo OK`. La instalación y los detalles están en [PUBLICAR_MCP.md](PUBLICAR_MCP.md).
4. **Ten a mano el QR del conector**, impreso o en el celular: [docs/demo/qr-conector-chile-law.png](demo/qr-conector-chile-law.png). El QR abre `https://rekindle-backtrack-prancing.ngrok-free.dev/mcp`.
5. **Prepara el hotspot del celular**: datos móviles encendidos y la red guardada en el computador. Así te cambias en segundos si falla el wifi del evento.
6. **Deja la pantalla lista**: la app en la portada y en pantalla completa, y el video de respaldo abierto en otra ventana.

## Guion de 3 minutos

Una persona habla y otra maneja el computador. **El bloque de Calbuco va completo, sin cortes.** Escribe cada pregunta tal como aparece aquí. Cada pregunta del bloque de 1:30 nombra la comuna: así el chat cambia de lente.

| Tiempo | Qué se dice | Qué se muestra |
|---|---|---|
| 0:00–0:20 | «Un pescador de Calbuco quiere saber qué le pasa a su mar. Para saber si las salmoneras cumplen, tendría que revisar cuatro portales. Nadie lo hace.» | La portada del chat. |
| 0:20–0:45 | Se escribe: **«Vivo en Calbuco. ¿Cuántas salmoneras hay cerca y cuáles quieren crecer?»** | **45 concesiones de salmón** (de 223 de acuicultura) y **4 solicitudes nuevas**; 3 de ellas son de Cermaq en Isla Puluqui. El mapa va a Calbuco. Fuente: SUBPESCA. |
| 0:45–1:05 | Se escribe: **«¿Alguna ha sido sancionada?»** «Juntamos lo que prometió con lo que el Estado le fiscalizó.» | **Una multa de 8.914 UTA, unos $7.787 millones** (expediente D-103-2018, centro Punta Redonda, Isla Guar). La causa fue un escape masivo de peces, que incumplió las RCA 2040/2001 y 539/2011. Fuente: SMA, SNIFA. |
| 1:05–1:30 | Se escribe: **«¿Cómo está el fondo marino donde están?»** «No hay dato, y el chat lo dice.» | «No hay dato público por centro». El humedal Caicaén tiene **8 concesiones de salmón a menos de 2 km**. Abajo aparece **la solicitud a Sernapesca, lista para enviar**: la persona la revisa y la envía ella misma. |
| 1:30–2:05 | «El mismo motor en dos ciudades, con la misma pregunta.» Se escribe: **«¿Cómo está el aire en Estación Central?»** y después **«¿Cómo está el aire en Mejillones?»** | Estación Central: la comuna no tiene estación. En Parque O'Higgins, a 3,5 km, el **MP10 es 64,8 µg/m³N y el límite anual es 50**. Mejillones: **solo se miden óxidos de nitrógeno; CO, MP10, O₃ y SO₂ se dejaron de medir**, así que no hay datos públicos actuales para compararlos con la norma. |
| 2:05–2:35 | «Debajo hay un sistema: 8 bases de datos de 7 organismos. Sumar una comuna es un comando.» | La ficha de la respuesta: cada dato con su fuente, su organismo, su fecha y su certeza ✔ ≈ ?. |
| 2:35–3:00 | «Chile tiene 346 comunas. Esto es información para participar a tiempo, no para frenar proyectos.» | El mapa de Calbuco. Si el jurado quiere probar, pasa el **QR**. |

Términos del guion:
- **UTA**: unidad tributaria anual, la unidad en que la SMA fija las multas.
- **MP10**: material particulado de 10 micrones o menos. **MP2,5**: de 2,5 micrones o menos. **SO₂**: dióxido de azufre.
- **µg/m³N**: microgramos por metro cúbico normalizado.

**Qué no decimos:**
- Que algo «va a empeorar».
- Que algo está bien donde no hay dato.
- Que Estación Central *incumple* la norma del aire. El promedio de un año es orientativo, y la norma se evalúa con tres años. Decimos «supera el límite anual».
- Que una empresa es culpable. La sanción la decide la SMA.
- Que funciona algo que todavía no está en `main`, como el satélite o la voz.

### Las preguntas de cada lente

Estas son las preguntas exactas de `demo.json` (y de `demo_mar.json` en Calbuco), con el dato principal de cada respuesta. Sirven para el ensayo y para seguir la conversación si el jurado pregunta otra cosa.

**Calbuco** · `data/lentes/calbuco/demo_mar.json` (las del guion)

| Pregunta | Dato principal |
|---|---|
| Vivo en Calbuco. ¿Cuántas salmoneras hay cerca y cuáles quieren crecer? | 223 concesiones de acuicultura, 45 de salmónidos; 27 solicitudes en trámite, 4 de salmónidos |
| ¿Cómo está el fondo marino donde están? | No hay dato público por centro; 8 concesiones de salmón a menos de 2 km del humedal Caicaén |
| ¿Alguna ha sido sancionada? | 5 procedimientos contra centros de acuicultura; el mayor, 8.914 UTA (D-103-2018) |

**Calbuco** · `data/lentes/calbuco/demo.json`

| Pregunta | Dato principal |
|---|---|
| Vivo en Calbuco. ¿Qué proyectos hay cerca de mi casa y cuáles vienen? | 36.474 habitantes; 427 proyectos en el SEIA desde 1993, 308 aprobados y 0 en calificación |
| ¿Esas empresas cumplen lo que prometieron? | La SMA fiscaliza 242 instalaciones: 582 fiscalizaciones y 19 procedimientos sancionatorios |
| ¿Cómo está el aire y qué cambia con lo que viene? | No hay estación SINCA en la comuna; la más cercana, Mirasol, está a 37 km |
| ¿Y el agua? ¿Quién la usa? | 405 derechos de agua de la DGA, por 5.155,4 l/s |

**Estación Central** · `data/lentes/estacion-central/demo.json`

| Pregunta | Dato principal |
|---|---|
| Vivo en Estación Central. ¿Qué proyectos hay cerca de mi casa y cuáles vienen? | 181.049 habitantes; 2 proyectos en calificación: Ruta 78 (US$ 915 millones) y Ruta 68 (US$ 570 millones) |
| ¿Esas empresas cumplen lo que prometieron? | La SMA fiscaliza 119 instalaciones: 86 fiscalizaciones y 22 procedimientos sancionatorios |
| ¿Cómo está el aire y qué cambia con lo que viene? | Parque O'Higgins, a 3,5 km: MP10 64,8 µg/m³N (límite anual 50) y MP2,5 20,7 (límite 20) |
| ¿Y el agua? ¿Quién la usa? | 17 derechos de agua de la DGA, por 589,7 l/s |

**Mejillones** · `data/lentes/mejillones/demo.json`

| Pregunta | Dato principal |
|---|---|
| Vivo en Mejillones. ¿Qué proyectos hay cerca de mi casa y cuáles vienen? | 14.084 habitantes; 7 proyectos en calificación; el mayor, El Abra, de US$ 7.500 millones |
| ¿Esas empresas cumplen lo que prometieron? | La SMA fiscaliza 96 instalaciones: 490 fiscalizaciones y 12 procedimientos sancionatorios |
| ¿Cómo está el aire y qué cambia con lo que viene? | Hoy solo se miden óxidos de nitrógeno, bajo la norma; CO, MP10, O₃ y SO₂ se dejaron de medir |
| ¿Y el agua? ¿Quién la usa? | 3 derechos de agua de la DGA (9,6 l/s); en el SEIA hay 9 proyectos de desalación |

**Colina** · `data/lentes/colina/demo.json`

| Pregunta | Dato principal |
|---|---|
| Vivo en Colina. ¿Qué proyectos hay cerca de mi casa y cuáles vienen? | 173.293 habitantes; 491 proyectos en el SEIA desde 1993, 239 aprobados y 6 en calificación |
| ¿Esas empresas cumplen lo que prometieron? | La SMA fiscaliza 142 instalaciones: 275 fiscalizaciones y 15 procedimientos sancionatorios |
| ¿Cómo está el aire y qué cambia con lo que viene? | No hay estación SINCA en la comuna; la más cercana, Quilicura, está a 8,3 km (MP10 58,96 µg/m³N, norma anual 50) |
| ¿Y el agua? ¿Quién la usa? | 1.202 derechos de agua de la DGA, por 21.724,2 l/s |
| ¿Se va a instalar un data center cerca de mi casa y qué pasa con el agua y el ruido? | 4 data centers en el SEIA (el primero, EdgeConneX, aprobado) |

**Preguntas sugeridas para el jurado en su Claude**, por MCP. No están probadas contra el MCP publicado: ensáyalas antes en un Claude propio.
- «¿Qué proyectos hay cerca del centro de Mejillones y alguno tiene sanciones de la SMA?» (herramientas `buscar_proyectos` y `fiscalizacion`)
- «¿Qué prometió la salmonera de Punta Redonda, en Calbuco, y qué le fiscalizó la SMA?» (`fiscalizacion`)
- «¿Cómo está el aire en Estación Central? Dime la fuente y la fecha.» (`indicadores`)

## Si algo falla

| Falla | Plan B |
|---|---|
| Se cae la red | La app consulta fuentes en vivo (GeoIDE, INE, Sernageomin) y el globo baja sus imágenes de internet: sin red, la investigación queda incompleta. Cámbiate al hotspot del celular. |
| El modelo no responde | Sin Mistral, la ficha sale igual, con la clasificación por reglas, pero sin la explicación en simple. Sigue con la ficha y los pliegues del detalle. |
| El túnel de ngrok no responde | Corre de nuevo `scripts/publicar_mcp.sh`: la URL no cambia. Si el túnel no vuelve, muestra el MCP desde Claude Code local: `claude mcp add chile-law -- uv run python -m hif.servidor_mcp`. |
| Fallan todos los anteriores | Muestra **el video grabado** de la demo completa (ver abajo), que ya está abierto en otra ventana. |

## Grabar el video

**Plazo: antes del cierre de entregas, el domingo 6 de diciembre a las 13:00.** La plataforma del evento abre la ventana de entrega de 13:00 a 13:45. No lo dejes para el final.

- **OBS Studio** (Linux): una escena con la ventana del navegador, en 1080p y sin audio del sistema. Agrega el micrófono si alguien narra. Graba en MP4 o MKV.
- **Grabador de GNOME**: `Ctrl+Shift+Alt+R` abre la herramienta de captura. Elige grabar la pantalla o una ventana. Para detener, usa el botón rojo de la barra superior. El video queda en formato WebM en la carpeta `Screencasts`, dentro de Vídeos. Prueba antes con una grabación corta.
- Sigue el guion de arriba en la app. La investigación puede tardar de 30 a 45 s por lugar: corta las esperas al editar. El video dura entre 2,5 y 3 minutos.
- Guarda el video en `out/` (esa carpeta no va al repo) y súbelo donde lo pida la entrega.

## Preguntas probables del jurado

- **¿De dónde salen los datos del SEIA y de la SMA?** Del SEIA, el buscador público de proyectos del SEA (`seia.sea.gob.cl`), que entrega los datos en JSON sin clave. De la SMA, los datos abiertos de SNIFA (`snifa.sma.gob.cl/DatosAbiertos`): las instalaciones fiscalizadas con su ubicación, las fiscalizaciones y los procedimientos sancionatorios con su multa en UTA. El código unifica las dos fuentes con el identificador de cada proyecto en el SEIA. Lo que incumplió cada centro sale de la ficha de su procedimiento. Leímos todo el 5 de diciembre de 2026, y cada respuesta enlaza a su fuente.
- **¿Qué pasa con un dato sin fuente?** No se muestra. Cada número sale con su fuente, su fecha y el organismo responsable. Si no hay dato público, la app lo dice y prepara una solicitud al organismo. Ejemplo: Sernapesca no publica el estado del fondo marino de cada centro en Calbuco, y la app ofrece el borrador para pedírselo. «Sin dato» nunca significa «sin riesgo».
- **¿Qué significa la certeza ✔ ≈ ?** ✔ es un dato oficial del lugar y vigente. ≈ es un dato aproximado: de una zona general, de una capa antigua o leído de un PDF. ? significa que no hay dato público. En el mapa, ✔ marca la ubicación oficial de la SMA y ≈ una ubicación aproximada. Ejemplo: en Mejillones, 179 proyectos tienen ubicación ✔ y 471 ≈, porque el SEIA no publica coordenadas.
- **¿Por qué no usar el SEIA directamente?** Cada servicio publica solo sus datos, y ninguno permite buscar por dirección. Nosotros juntamos esos datos.
- **¿Y los edificios de Estación Central?** No pasan por el SEIA: los permisos los da la Dirección de Obras Municipales. La app lo dice y ofrece pedir el Certificado de Informaciones Previas.
- **¿Sirve para frenar proyectos?** No. También muestra quién cumplió: en Mejillones, 6 casos terminaron sin multa. En Calbuco, una salmonera terminó su procedimiento sin multa porque cumplió un programa de cumplimiento.
- **¿Por qué no un chat de IA cualquiera?** Un chat de IA general inventa números. Aquí el código calcula cada número desde la fuente.
- **¿Cuánto es la multa en pesos?** 8.914 UTA × $873.624 (UTA de diciembre, según el SII) = unos $7.787 millones.
- **¿Funciona en otra comuna?** Sí, se agrega con un comando. Hoy están Calbuco, Estación Central y Mejillones.
