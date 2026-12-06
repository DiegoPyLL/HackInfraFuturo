# Demo en la mesa · «Lo que viene»

Track 01 · Sociedad, Ciudades y Territorio. El jurado evalúa en la mesa con el software corriendo: **la demo es el pitch**. Este documento sigue el guion y los números de [PITCH.md](PITCH.md) (PR #65). Todos los datos son del 5 de diciembre de 2026 y salen de `data/lentes/`.

> **«¿Qué viene a mi territorio y cómo me cambia la vida? La respuesta está repartida en siete organismos del Estado. Lo que viene la junta en un chat con mapa, con la fuente de cada número.»**

## Qué mostramos

Un **chat con mapa**. Cada respuesta mueve el mapa, y cada número trae su fuente, su fecha y su nivel de certeza (✔ ≈ ?). Es **un motor con tres lentes**: cambian las fuentes y las capas; el flujo y las garantías son los mismos.

| Lente | Persona | Qué muestra |
|---|---|---|
| 🐟 **Calbuco** (mar) | Pescador artesanal | Concesiones de salmón, sanciones de la SMA y lo que no se sabe del fondo marino |
| 🏙️ **Estación Central** (ciudad) | Vecina | Proyectos del SEIA, el aire (SINCA) y las instalaciones que fiscaliza la SMA |
| ⛏️ **Mejillones** (industria) | Vecino | Proyectos en calificación, el aire que ya no se mide y promesa (RCA) vs. historial (SMA) |

Debajo hay **8 bases de datos de 7 organismos**: SEA (SEIA), SMA (datos abiertos y fichas de SNIFA), INE (Censo 2024), Ministerio del Medio Ambiente (SINCA), DGA, SERNAGEOMIN y SUBPESCA. El jurado también puede consultarlas desde su propio Claude, por MCP.

## 30 minutos antes de cada mesa

1. **El chat**, en una terminal que queda abierta:
   ```sh
   uv run python -m chatbot.servidor --demo     # datos precargados: sin llaves ni créditos
   ```
   Abre http://localhost:8080. Para la demo usamos `--demo`: responde al instante con los datos de `data/lentes/` y no depende del modelo. Sin `--demo` responde el agente real (Claude + Croma), que gasta créditos. Más detalles en [chatbot/README.md](../chatbot/README.md).
2. **Ensayo automático**, en otra terminal:
   ```sh
   uv run python scripts/ensayo_lo_que_viene.py
   ```
   Revisa que el chat responda las preguntas del guion en las tres lentes. Si falla, no se empieza la mesa hasta arreglarlo o pasar al plan B.
3. **El MCP**, si no está arriba: `scripts/publicar_mcp.sh` (deja esa terminal abierta). Desde otra terminal, `uv run python scripts/probar_mcp_publico.py https://rekindle-backtrack-prancing.ngrok-free.dev/mcp` tiene que terminar en `Todo OK`. Instalación y detalles en [PUBLICAR_MCP.md](PUBLICAR_MCP.md).
4. **QR del conector** a mano, impreso o en el celular: [docs/demo/qr-conector-chile-law.png](demo/qr-conector-chile-law.png) (`https://rekindle-backtrack-prancing.ngrok-free.dev/mcp`).
5. **Hotspot del celular**: datos encendidos y la red ya guardada en el computador, para cambiarse en segundos si falla el wifi del evento.
6. **Pestaña limpia**: el chat en la portada, en pantalla completa, y el video de respaldo abierto en otra ventana.

## Guion de 3 minutos

Una persona habla y otra maneja el computador. **Calbuco no se corta.** Las preguntas se escriben tal como aparecen aquí: cada pregunta del bloque de 1:30 nombra la comuna, y así el chat cambia de lente.

| Tiempo | Qué se dice | Qué se muestra |
|---|---|---|
| 0:00–0:20 | «Un pescador de Calbuco quiere saber qué le pasa a su mar. Para saber si las salmoneras cumplen, tendría que revisar cuatro portales. Nadie lo hace.» | La portada del chat. |
| 0:20–0:45 | Se escribe: **«Vivo en Calbuco. ¿Cuántas salmoneras hay cerca y cuáles quieren crecer?»** | **45 concesiones de salmón** (de 223 de acuicultura) y **4 solicitudes nuevas**, 3 de ellas de Cermaq en Isla Puluqui. El mapa se va a Calbuco. Fuente: SUBPESCA. |
| 0:45–1:05 | Se escribe: **«¿Alguna ha sido sancionada?»** «Juntamos lo que prometió con lo que el Estado le fiscalizó.» | **Una multa de 8.914 UTA, unos $7.787 millones** (expediente D-103-2018, centro Punta Redonda, Isla Guar): un escape masivo que incumplió las RCA 2040/2001 y 539/2011. Fuente: SMA, SNIFA. |
| 1:05–1:30 | Se escribe: **«¿Cómo está el fondo marino donde están?»** «No hay dato, y el chat lo dice.» | «No hay dato público por centro». El humedal Caicaén tiene **8 concesiones de salmón a menos de 2 km**. Abajo, **la solicitud a Sernapesca, lista para enviar**: la persona la revisa y la envía. |
| 1:30–2:05 | «El mismo motor en dos ciudades, con la misma pregunta.» Se escribe: **«¿Cómo está el aire en Estación Central?»** y luego **«¿Cómo está el aire en Mejillones?»** | Estación Central: no hay estación en la comuna; en Parque O'Higgins, a 3,5 km, **MP10 64,8 µg/m³N con un límite anual de 50**. Mejillones: **MP10 y SO₂ sin medición pública** (MP10 desde 2009, SO₂ desde 2008). |
| 2:05–2:35 | «Debajo hay un sistema: 8 bases de datos de 7 organismos. Sumar una comuna es un comando.» | La ficha de la respuesta: cada dato con fuente, organismo, fecha y certeza ✔ ≈ ?. |
| 2:35–3:00 | «Chile tiene 346 comunas. Esto es información para participar a tiempo, no para frenar proyectos.» | El mapa de Calbuco. Si el jurado quiere probar, se pasa el **QR**. |

**Qué no decimos:** que algo «va a empeorar»; que algo está bien donde no hay dato; que Estación Central *incumple* la norma del aire (el promedio de un año es orientativo y la norma se evalúa con tres años: se dice «supera el límite anual»); que una empresa es culpable (la sanción es de la SMA); ni que funciona algo que todavía no está en `main`, como el satélite o la voz.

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

**Ojo:** el chat todavía no guarda el historial. Una pregunta que no nombra la comuna («¿Alguna ha sido sancionada?») no sabe en qué lente va. Hasta que se fusione el PR #75 hay que nombrar la comuna en cada pregunta, por ejemplo «¿Alguna salmonera de Calbuco ha sido sancionada?». Con el PR #75, el chat recuerda la comuna de la respuesta anterior y Calbuco responde cada pregunta según su tema.

**Preguntas sugeridas para el jurado en su Claude** (por MCP; ensayarlas antes en un Claude propio):
- «¿Qué proyectos hay cerca del centro de Mejillones y alguno tiene sanciones de la SMA?» (`buscar_proyectos` y `fiscalizacion`)
- «¿Qué prometió la salmonera de Punta Redonda, en Calbuco, y qué le fiscalizó la SMA?» (`fiscalizacion`)
- «¿Cómo está el aire en Estación Central? Dime la fuente y la fecha.» (`indicadores`)

## Si algo falla

| Falla | Plan B |
|---|---|
| Se cae la red | `--demo` no necesita internet para responder: los datos están precargados en `data/lentes/`. Pasar al hotspot del celular. Sin red, el mapa base (teselas de OpenStreetMap y Leaflet de unpkg) no carga: la tarjeta del mapa avisa y el resto de la respuesta funciona. |
| El modelo no responde | La demo corre en `--demo`, sin modelo: las respuestas salen de los datos precargados. Si se había levantado el agente real, reiniciar con `uv run python -m chatbot.servidor --demo`. |
| El túnel de ngrok no responde | Volver a correr `scripts/publicar_mcp.sh`: la URL no cambia. Si no vuelve, mostrar el MCP desde Claude Code local (`claude mcp add chile-law -- uv run python -m hif.servidor_mcp`). |
| Todo lo anterior | **El video grabado** de la demo completa (ver abajo), abierto en otra ventana. |

## Grabar el video

**Antes del cierre de entregas: domingo 6 de diciembre a las 13:00.** La plataforma del evento abre la ventana de entrega de 13:00 a 13:45; no lo dejamos para el final.

- **OBS Studio** (Linux): una escena con la ventana del navegador, 1080p, sin audio del sistema, con el micrófono si se narra. Grabar en MP4 o MKV.
- **Grabador de GNOME**: `Ctrl+Shift+Alt+R` abre la captura de pantalla; elegir grabar la pantalla o una ventana. Se detiene con el botón rojo de la barra superior. Guarda un WebM en la carpeta `Screencasts` dentro de Vídeos. Probarlo antes con una grabación corta.
- Seguir el guion de arriba con `--demo` corriendo, para que no haya esperas. Entre 2,5 y 3 minutos.
- Guardar en `out/` (no va al repo) y subirlo donde pida la entrega.

## Preguntas probables del jurado

- **¿De dónde salen los datos del SEIA y la SMA?** Del SEIA, el buscador público de proyectos del Servicio de Evaluación Ambiental (`seia.sea.gob.cl`), que responde JSON sin clave. De la SMA, los datos abiertos de SNIFA (`snifa.sma.gob.cl/DatosAbiertos`): instalaciones fiscalizadas con su ubicación, fiscalizaciones y procedimientos sancionatorios con su multa en UTA. Los dos se unen por el código del proyecto en el SEIA. Lo que incumplió cada centro sale de la ficha de cada procedimiento. Todo se leyó el 5 de diciembre de 2026 y cada respuesta enlaza a la fuente.
- **¿Qué pasa con un dato sin fuente?** No se muestra. Ningún número sale sin su fuente, su fecha y el organismo responsable. Si no hay dato público, el chat lo dice y prepara la solicitud: en Calbuco, el fondo marino de cada centro no se publica, y el chat ofrece pedírselo a Sernapesca. «Sin dato» nunca es «sin riesgo».
- **¿Qué significa la certeza ✔ ≈ ?** ✔ es un dato oficial del lugar y vigente. ≈ es aproximado: una zona general, una capa más vieja o un valor leído de un PDF. ? es que no hay dato público. En el mapa, ✔ es la ubicación oficial de la SMA y ≈ una ubicación aproximada: por ejemplo, en Mejillones 179 proyectos tienen ubicación ✔ y 471 ≈, porque el SEIA no publica coordenadas.
- **¿Por qué no usar el SEIA directamente?** Cada servicio publica lo suyo, y ninguno se busca por dirección. Nosotros los juntamos.
- **¿Y los edificios de Estación Central?** No pasan por el SEIA: los permisos los da la Dirección de Obras. El chat lo dice y ofrece pedir el Certificado de Informaciones Previas.
- **¿Sirve para frenar proyectos?** No. También muestra quién cumplió: en Mejillones, 6 casos se cerraron sin multa. En Calbuco, una salmonera cerró su procedimiento cumpliendo un programa de cumplimiento, sin multa.
- **¿Por qué no un chat de IA cualquiera?** Inventa números. Aquí los calcula el código desde la fuente.
- **¿Y la multa en pesos?** 8.914 UTA × $873.624 (UTA de diciembre, SII) = unos $7.787 millones.
- **¿Funciona en otra comuna?** Sí, con un comando. Hoy están Calbuco, Estación Central y Mejillones.
