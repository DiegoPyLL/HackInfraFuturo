# Demo en la mesa · track «Sociedad, Ciudades y Territorio»

> «La información con que se planifican las ciudades está dispersa y es ilegible. Construye software que la ordene y la haga entendible.»

**Qué mostramos:** la normativa con que se planifica y construye una ciudad, ordenada y entendible.
- **chile-law** (servidor MCP) ordena la Ley General de Urbanismo y Construcciones artículo por artículo, junto a las leyes que la gradúan, los fallos y dictámenes que la aplican y su historial. Cualquier agente lo usa.
- **La Ley Clara** la hace entendible para un vecino, un municipio o una inmobiliaria, con cada frase respaldada por una cita verificada.

## 30 minutos antes de cada mesa

1. **Publicar el MCP**, si no está arriba: `powershell -ExecutionPolicy Bypass -File scripts\publicar_mcp.ps1` (deja esa terminal abierta).
2. **Ensayo automático**: `cd laleyclara` y `python scripts/ensayo_demo.py`. Tiene que terminar en «Todo listo para la mesa»:
   - el MCP responde desde internet;
   - La Ley Clara carga la LGUC vía MCP;
   - la pregunta estrella trae los arts. 175 y 179 y el transitorio de la Ley 20.958;
   - las 7 respuestas de la demo quedan **en caché** (responden al instante aunque falle la red o el modelo).
3. **La app**: `cd laleyclara` y `streamlit run app.py`. Abre la LGUC por defecto.
4. **QR del conector** a mano: [docs/demo/qr-conector-chile-law.png](demo/qr-conector-chile-law.png) (`https://rekindle-backtrack-prancing.ngrok-free.dev/mcp`).
5. **Respaldo de conexión**: celular con datos listo para compartir internet.

## Guion de 3 minutos

| Tiempo | Qué se dice | Qué se muestra |
|---|---|---|
| 0:00–0:20 | «Para saber qué puede construirse en un terreno o qué debe aportar un edificio al barrio, hay que juntar una ley de 1975 modificada decenas de veces, leyes posteriores que la aplican por etapas, dictámenes de Contraloría y el avalúo del SII. Esa información existe, pero nadie la puede leer junta.» | La LGUC abierta en La Ley Clara: «Texto vigente vía chile-law (MCP)». |
| 0:20–1:10 | «Una vecina pregunta: ¿qué tiene que aportar al espacio público un proyecto inmobiliario?» | **Explícame** con la pregunta de ejemplo y el perfil *Vecino/a*. La respuesta, frase por frase, con las citas de los arts. 175 y 179 **y el transitorio de la Ley 20.958**, que cambia el destino de los aportes en comunas sin plan regulador. |
| 1:10–1:40 | «Ninguna frase sale sin su texto oficial. Si alguien dice algo falso, lo comparamos.» | **Verifica esto** con «Los edificios nuevos no pagan nada por el impacto que generan en el barrio»: la comparación con el texto oficial. |
| 1:40–2:00 | «Y si la ley no responde, preparamos la pregunta al Estado.» | **Pregúntale al Estado**: «¿Cuánto ha recaudado mi municipio por aportes al espacio público y en qué obras lo gastó?», con el borrador de solicitud de transparencia. |
| 2:00–2:45 | «Todo esto está disponible para cualquier agente. Agréguenlo a su Claude.» | Pasar el **QR**. En el claude.ai del jurado: Settings → Connectors → Add custom connector → la URL. Que pregunten lo que quieran sobre urbanismo. |
| 2:45–3:00 | «La normativa de la ciudad, ordenada y entendible, para personas y para agentes. Sin una cita inventada.» | Panel de métricas (`python scripts/metricas.py`): latencia, créditos y respuestas desde caché. |

**Preguntas sugeridas para el jurado en su Claude.** Las herramientas que usan están probadas contra el MCP; ensayarlas en un Claude propio antes de la mesa:
- «¿Necesito permiso de la municipalidad para ampliar mi casa? Cita la ley.»
- «¿Qué aportes al espacio público exige la Ley General de Urbanismo y desde cuándo rigen?»
- «Verifica esta cita: 'Los proyectos que conlleven crecimiento urbano por densificación no deberán realizar aportes al espacio público' (LGUC, art. 175).» `verify_citation` la rechaza y devuelve el texto real: «Los proyectos que conlleven crecimiento urbano por densificación deberán dar cumplimiento a lo dispuesto en el artículo 70…».
- «¿Cómo ha aplicado Contraloría la Ley 20.958?» (`chile_law_in_practice`: 45 dictámenes de Contraloría, 2 fallos de la Corte Suprema y 2 del TC).

## Si algo falla

| Falla | Plan B |
|---|---|
| Se cae la red | La Ley Clara funciona sin MCP: carga la LGUC directo desde el índice precargado, y las respuestas de la demo salen de la caché. Pasar a hotspot del celular. |
| El túnel de ngrok no responde | Volver a correr `scripts\publicar_mcp.ps1`; la URL no cambia. Mostrar el MCP desde Claude Code local (`claude mcp add chile-law -- python -m hif.servidor_mcp`). |
| El modelo no responde | Las 7 preguntas de la demo están en caché. Para otra pregunta, mostrar el video. |
| Todo lo anterior | **Video grabado** de la demo completa (ver abajo). |

## Grabar el video (antes del cierre de entregas, 10:30)

- **Windows**: Win + G (Xbox Game Bar) → grabar, o OBS Studio si está instalado. 1080p, sin audio del sistema.
- Seguir el guion de arriba, con la caché tibia para que no haya esperas. 2,5 a 3 minutos.
- Guardar en `out/` (no va al repo) y subirlo donde pida la entrega.

## Preguntas probables del jurado

- **¿En qué se diferencia de preguntarle a ChatGPT?** El modelo solo no sabe qué versión de la ley rige ni cita literal. Cada cita nuestra se verifica con código contra el texto oficial; si no está literal, no se muestra. Además leemos los transitorios de las leyes posteriores: la Ley 20.958 cambia cuándo y cómo se aplican los arts. 175 a 179.
- **¿De dónde salen los datos?** Ley Chile, de la Biblioteca del Congreso Nacional (leído desde bcn.cl). Las leyes que la modifican, dictámenes de Contraloría, fallos y el avalúo del SII vienen de Croma (sponsor). Todo con enlace oficial.
- **¿Qué pasa cuando la ley cambia?** Una vigilancia diaria detecta la versión nueva, borra las respuestas guardadas de esa ley y avisa (workflow «Vigilar leyes»). El caché es por versión: nunca entrega una respuesta de un texto que ya cambió.
- **¿Escala a otras normas?** Sí: `scripts/precargar_norma.py <idNorma>` agrega cualquier norma de Ley Chile en minutos (así entraron la LGUC y el Código del Trabajo). Lo que Croma ya tiene se lee directo.
- **¿Cuánto cuesta operarlo?** Las lecturas cuestan 1 crédito de Croma y quedan en caché. El MCP público tiene un tope diario (500 créditos + USD 10) y por IP.
- **¿Y la Ordenanza General (OGUC)?** Es el siguiente paso: la página de bcn.cl carga su texto por partes y requiere otra forma de lectura. Las leyes que la modifican ya están en Croma.
