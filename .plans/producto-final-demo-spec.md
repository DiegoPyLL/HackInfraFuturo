# Especificación: producto final y demo · «Ley Chile, lista para agentes»

Resultado de la entrevista del 5-dic-2026 (skill `/interview`). Cierre de entregas: **domingo 6-dic, 10:30**. Equipo: una persona + Claude.

> **Cambio de track (5-dic, tarde):** los tracks oficiales cambiaron y el equipo quedó inscrito en
> **«Sociedad, Ciudades y Territorio»** («La información con que se planifican las ciudades está dispersa y es ilegible.
> Construye software que la ordene y la haga entendible»). La arquitectura no cambia; cambia el contenido de la demo:
> la **Ley General de Urbanismo y Construcciones** (precargada, con los transitorios de las leyes 20.958, 21.718 y 21.442)
> reemplaza al Código del Trabajo como documento principal, y la pregunta estrella pasa a ser **«¿Qué tiene que aportar
> al espacio público un proyecto inmobiliario?»**. Guion vigente: [docs/DEMO.md](../docs/DEMO.md); pitch:
> [docs/PITCH.md](../docs/PITCH.md). Lo laboral de abajo queda como segundo ejemplo.

## 1. Objetivo

Ganar el track **Agent-ready government** de Hack Infra Futuro: *"Datos y sistemas públicos que un agente pueda consultar y usar."*

**Propuesta:** cualquier agente (el Claude del jurado, el de otro equipo o el nuestro) consulta la ley chilena a través de nuestro servidor MCP y **nunca cita algo que no esté en el texto oficial vigente**. Croma entrega datos; nosotros entregamos la **capa de confianza**:

1. **Citas verificadas por código:** una cita se acepta solo si está literal en el artículo oficial. Si no calza, se devuelve el pasaje correcto más cercano.
2. **Versión:** toda respuesta dice de qué versión es el texto y desde cuándo rige, y avisa si la ley cambió.
3. **Cobertura:** Croma para leyes recientes, reformas y contexto; Firecrawl sobre bcn.cl para lo que Croma no tiene (el Código del Trabajo, por ejemplo).
4. **Contexto:** cómo se aplica la ley (fallos, Dirección del Trabajo, SUSESO, Contraloría, TC).

La Ley Clara es el **cliente para personas** de esa misma capa.

## 2. Decisiones de la entrevista

| Tema | Decisión |
|---|---|
| Quién consume en la demo | **Ambos**: primero La Ley Clara en un flujo guiado, después el jurado conecta el MCP en su claude.ai y pregunta lo que quiera |
| Alcance | **Toda Ley Chile**; la demo profundiza en **derecho laboral** |
| Pregunta estrella | **"¿Cuántas horas es mi jornada hoy?"** (Ley 40 horas, reducción por etapas) |
| Leyes que Croma no tiene | **Firecrawl sobre bcn.cl**. El Código del Trabajo se **precarga** como índice por artículo antes de la demo |
| Texto sin fecha de versión (Firecrawl) | **Se verifica y se advierte**: "fuente oficial leída el AAAA-MM-DD, sin fecha de versión" |
| Cita que no calza | **Rechazo + pasaje oficial más cercano** con su artículo, para que el agente se corrija |
| Acceso | **Público con límites**: tope por IP y tope diario global de **500 créditos de Croma + USD 10 de Claude** |
| Herramienta con nuestro Claude (`ask_chile_law`) | **Sí, con límite**; las protagonistas son las de datos y verificación |
| Idioma de las herramientas | **Nombres en inglés y descripciones bilingües**; el contenido y las respuestas, en español |
| Publicación | **Túnel desde un notebook** con **ngrok y dominio estático gratis** (la URL sobrevive a reinicios) |
| Plan B | **Video grabado**, **respuestas en caché** (preguntas de la demo ensayadas) y **modo sin red** |
| Imprescindible (no se corta) | MCP público con herramientas nuevas · Código del Trabajo precargado · evaluación con número · La Ley Clara usando el MCP |

## 3. Cobertura laboral (comprobado el 5-dic contra Croma real)

| Norma | Croma | Fuente en el producto |
|---|---|---|
| Código del Trabajo (DFL 1 de 2002, idNorma 207436) | ❌ (Croma no tiene ningún código) | **Índice precargado** vía Firecrawl desde bcn.cl |
| Ley 21.561 (40 horas) | ✅ vigente desde 2025-07-11 | Croma |
| Ley 21.643 (Ley Karin) | ✅ vigente desde 2025-01-03 | Croma (+ PDF guardado) |
| Ley 21.220 (teletrabajo) | ✅ | Croma |
| Ley 21.327 (modernización de la DT) | ✅ | Croma |
| Ley 16.744 (accidentes del trabajo) | ❌ | Firecrawl en vivo con caché (o precarga si hay tiempo) |
| Dictámenes DT, SUSESO, fallos, TC, Contraloría | ✅ | Croma (`como_se_aplica`, ya en `main`) |

## 4. Arquitectura

```
claude.ai del jurado ─┐
otro agente ──────────┼─ HTTPS ─▶ ngrok (dominio fijo) ─▶ servidor MCP "chile-law" (notebook, streamable HTTP)
La Ley Clara ─────────┘                                         │
                                                                 ├─ Croma (MCP alojado): normas, versiones, artículos, contexto
                                                                 ├─ Índice precargado: Código del Trabajo (snapshot bcn.cl vía Firecrawl)
                                                                 ├─ Firecrawl en vivo: otras normas que Croma no tiene
                                                                 ├─ PDF oficiales del catálogo
                                                                 ├─ Caché por versión + métricas + presupuesto diario
                                                                 └─ Claude (solo ask_chile_law)
```

- **Lógica compartida en `hif/`.** Hoy `historial`, `contexto`, el caché y las métricas viven en `laleyclara/core/`. Se mueven o reexportan a un paquete `hif/normativa/` (fuentes, historial, contexto, verificación y presupuesto), que usan el MCP y La Ley Clara. **No se duplica código.**
- **Servidor:** `hif/servidor_mcp.py` (FastMCP) pasa a soportar `--http`, con transporte streamable HTTP en el puerto 8000. Se sigue soportando stdio para Claude Desktop/Code.
- **La Ley Clara usa el MCP:** sus llamadas de datos van al servidor MCP local (`http://localhost:8000/mcp`) con el cliente de `hif/mcp.py`. Si el servidor no está, cae a las llamadas directas actuales (modo sin red y plan B).

## 5. Contrato de las herramientas del MCP

Ley = `norm_id` de BCN, `"Ley 21561"` o un nombre común conocido (`"Código del Trabajo"`). Todas devuelven `source` (`croma` | `bcn_snapshot` | `bcn_live` | `pdf`), `version_date` o `read_date`, `official_url` y `warnings[]`.

| Herramienta | Qué hace | Usa IA | Costo |
|---|---|---|---|
| `chile_law_search(query, number?, type?)` | Busca normas: Croma + nombres comunes del índice local | No | 1 crédito |
| `chile_law_read(law, article?, offset?, limit?)` | Texto vigente por artículo, con la fecha de versión de cada uno | No | 0–1 |
| `chile_law_search_articles(query, law?)` | Busca dentro de los artículos (Croma `articles-search` + índice local) | No | 0–1 |
| `verify_citation(law, article, quoted_text)` | **Determinista.** `ok`, motivo y, si falla, **el pasaje oficial más cercano con su artículo**. Sin tolerancia en números, plazos ni negaciones (regla actual de `hif/verify.py`) | No | 0–1 |
| `chile_law_history(law)` | Versiones: qué ley la cambió, desde cuándo y qué artículos tocó (ya en `main`) | No | 1–2 |
| `chile_law_current_version(law, since?)` | Fecha de la versión vigente y si cambió desde `since`. Sirve para que un agente sepa si su texto está viejo | No | 1 |
| `chile_law_in_practice(law)` | Fallos y dictámenes que la mencionan (ya en `main`) | No | 5–10 |
| `ask_chile_law(question)` | Respuesta completa con citas verificadas (agente actual, `consultar_normativa`) | Sí | Claude + créditos |

- **Descripciones bilingües:** primero en inglés y después en español, con una línea de ejemplo por herramienta.
- **Presupuesto y límites** (`hif/normativa/presupuesto.py`): un contador diario persistido (SQLite) de créditos y USD. Pasado el tope, las herramientas responden un error estructurado `budget_exceeded` (bilingüe) con la hora de reinicio. Tope por IP (por ejemplo 60 llamadas/hora) mediante un middleware de Starlette. `verify_citation` sobre texto ya cacheado no gasta nada.
- **Advertencias obligatorias:** texto sin fecha de versión (Firecrawl), norma derogada, artículo derogado, norma recortada por largo, y "la versión vigente es posterior a la que citas".

## 6. Precarga del Código del Trabajo

- `scripts/precargar_norma.py 207436 --nombre "Código del Trabajo"`: lee bcn.cl con Firecrawl, corta por artículo con `documento.fragmentar` y guarda `data/normas/207436.json` con `read_date`, la URL y los fragmentos (sin texto de usuarios). Va al repo: es texto oficial público.
- **Revisión manual de calidad:** que existan los artículos clave (22 sobre jornada, 159–161 sobre despido, 2 y 211-A y siguientes sobre acoso) y que no haya cortes falsos. Si Firecrawl no lo trae completo, se suma el PDF oficial de la BCN como fuente del índice.
- El índice también lo usa La Ley Clara como documento del catálogo.

## 7. Evaluación: el número del pitch

- **Set:** `tests/casos_laborales.json`, con 20 preguntas laborales cotidianas: jornada, horas extra, vacaciones, despido e indemnización, finiquito, Ley Karin, teletrabajo, licencias, accidentes y fuero. No lleva respuestas de referencia.
- **Corrida:** cada pregunta a **Claude solo** (sin herramientas) y a **Claude + MCP**. A los dos se les pide responder con sus citas en JSON `{ley, articulo, texto}`.
- **Medición automática con `verify_citation`:**
  - % de citas **inexistentes o no literales**;
  - % de citas a **texto no vigente** (por ejemplo, decir 45 horas);
  - costo y latencia por respuesta.
- **Salida:** `docs/EVALUACION.md` con la tabla y una frase para el pitch ("Claude solo: X% de citas que no están en la ley; con chile-law: 0% llegan sin verificar"). El script reutiliza `scripts/evaluar_agente.py`.

## 8. Guion de la demo (3 minutos en la mesa)

1. **(20 s) El problema.** "Los agentes citan leyes que no existen o que ya cambiaron." Mostrar el número de la evaluación.
2. **(60 s) La Ley Clara.** Pregunta estrella: "¿Cuántas horas es mi jornada hoy?". Respuesta con cita verificada del texto vigente y su fecha. Abrir **"¿Qué cambió en esta ley?"** para mostrar la reducción por etapas, y **"Cómo se aplica"** para mostrar los dictámenes de la DT.
3. **(30 s) La cita inventada.** Se le pasa a `verify_citation` una cita falsa ("la jornada máxima es de 45 horas"): la rechaza y devuelve el artículo correcto.
4. **(60 s) El jurado prueba.** Le pasamos la URL del conector (con QR): agrega el MCP en su claude.ai y pregunta lo que quiera de derecho laboral.
5. **(10 s) Cierre.** "Cualquier agente, cualquier ley chilena, ninguna cita sin verificar." Mostrar las métricas de costo y caché.

## 9. Plan B

- **Respuestas en caché:** correr las preguntas de la demo antes de las 13:00 del domingo, para que queden cacheadas por versión y respondan sin llamadas externas.
- **Modo sin red:** La Ley Clara local con el Código precargado y el caché. Sin servidor MCP, cae a las llamadas directas.
- **Video:** grabar la demo completa funcionando antes de las 10:30.

## 10. Orden de trabajo

1. Precarga del Código del Trabajo y revisión de sus artículos clave.
2. `hif/normativa/` + herramientas nuevas en el MCP + `verify_citation` con pasaje cercano + presupuesto y límites.
3. Transporte HTTP + ngrok con dominio fijo + **prueba real desde claude.ai** como conector.
4. La Ley Clara consumiendo el MCP (con caída a llamadas directas).
5. Evaluación de 20 preguntas y `docs/EVALUACION.md`.
6. Ensayo, caché tibia, video y pitch.

## 11. Criterios de aceptación

- Desde un claude.ai que no es del equipo se agrega el conector y "¿cuántas horas es mi jornada hoy?" responde con una cita verificada, la fecha de versión y la URL oficial.
- `verify_citation` con "45 horas" falla y devuelve el pasaje vigente correcto.
- Pasado el tope diario, las herramientas responden `budget_exceeded` sin botar el servidor.
- La Ley Clara responde lo mismo pasando por el MCP, y también con el servidor apagado.
- `docs/EVALUACION.md` existe con el número, y las pruebas (`pytest`) y el CI pasan.

## 12. Riesgos y pendientes

- **Pregunta estrella, comprobada con el texto oficial el 5-dic:** el **artículo 22 del Código** (texto refundido de la BCN) ya dice *"no excederá de cuarenta horas semanales"*. Pero el **artículo primero transitorio de la Ley 21.561** (publicada el 26-04-2023, vía Croma) dice que la jornada *"se reducirá a cuarenta y cuatro horas al primer año; cuarenta y dos horas al tercer año y cuarenta horas al quinto año, contados desde la publicación"*. **Hoy (6-dic-2026) rigen 42 horas; las 40 recién en abril de 2028.** Un agente que solo lee el Código responde «40», que hoy es incorrecto. Esto es el centro de la demo: la herramienta que lee el art. 22 debe advertir que una ley posterior gradúa su aplicación y apuntar al transitorio.
- **bcn.cl puede bloquear a Firecrawl** o servir la página armada con JavaScript. Mitigación: la precarga se hace una vez y queda en el repo, y el PDF oficial sirve de respaldo.
- **ngrok gratis** muestra una página de advertencia a los navegadores. Los clientes MCP no la ven, pero hay que probarlo con claude.ai. Si molesta, se envía el header `ngrok-skip-browser-warning`.
- **Pendientes de terceros:** la API-KEY de la BCN (formulario enviado), los monitores de Croma (pedir que los habiliten en el evento), la cuenta de ngrok, el secreto `CROMA_API_KEY` para el workflow de vigilancia, y cambiar la llave de Croma después del evento.
