# Los tres flujos del producto

Qué hace cada puerta de entrada, cómo se conectan y qué falta. Sirve para repartir el trabajo. Estado al **6-dic-2026, 01:30**, revisado contra `main` y contra la demo corriendo (cada acción y destinatario de abajo salió de una pregunta real a `--demo`).

**Leyenda:** ✅ está en `main` · 🟡 hay un PR abierto · ⬜ falta.

| # | Flujo | Para qué | Dónde se abre |
|---|---|---|---|
| 1 | **«Lo que viene»**, el chat | Preguntarle en simple por tres territorios (Estación Central, Mejillones, Calbuco) y salir con un borrador para actuar | `http://localhost:8080/` |
| 2 | **«¿Qué pasa en tu zona?»**, el agente investigador | Investigar **cualquier lugar de Chile** en vivo, en 4 etapas, con ficha y tablero de calidad de vida | `http://localhost:8080/globo/` (o `pnpm dev` en `dashboard/`, :5173) |
| 3 | **`/globo/`**, el globo 3D | Ver dónde cae lo que se emite al aire: chimeneas, viento y estaciones, con la pluma simulada | Botón del chat en Mejillones → `/globo/?lugar=Mejillones&…` |

## Cómo se conectan

```mermaid
flowchart LR
    U(["Persona"]) --> CHAT["1 · Lo que viene<br/>chat · localhost:8080/"]
    U --> ZONA["2 · ¿Qué pasa en tu zona?<br/>dashboard · /globo/"]
    CHAT -- "botón «Ver la afectación<br/>del aire en 3D» (Mejillones)" --> GLOBO["3 · Globo 3D<br/>/globo/?lugar=Mejillones"]
    ZONA --- GLOBO
    CHAT --> DEMO[("Datos precargados<br/>data/lentes/")]
    ZONA --> MOTOR["Motor de zonas<br/>hif/zona/ · /globo/api"]
    GLOBO --> MOTOR
    MOTOR --> DEMO
    MOTOR --> VIVO["Fuentes en vivo<br/>GeoIDE · INE · Sernageomin<br/>Firecrawl · Open-Meteo"]
    CHAT -.-> CALLE["/calle · reportes de vecinos"]
```

Los flujos 2 y 3 son **la misma app** (el dashboard de Diego, `dashboard/`). El 2 es la investigación completa y el 3 es su vista de afectación del aire sobre el globo. El chat la sirve compilada en `/globo/` (PR #94).

> ⚠️ **Brecha importante:** el chat (flujo 1) **no llama al motor de zonas**.
> - En modo demo (`--demo`) responde con `chatbot/demo.py` sobre los mismos datos precargados.
> - En modo real (sin `--demo`) usa el **agente legal** (`hif.agente`).
>
> Conectar el chat al motor `hif/zona` (contrato de #33) es trabajo pendiente. Mientras tanto, las lentes del chat solo existen en la demo.

---

## 1 · «Lo que viene»: el chat

**Quién lo usa:** una vecina de Estación Central, un vecino de Mejillones, un pescador de Calbuco. **Código:** [chatbot/](../chatbot/) · respuestas de la demo en [chatbot/demo.py](../chatbot/demo.py).

```mermaid
flowchart TD
    P["Pregunta escrita<br/>o lugar elegido en el mapa"] --> LUG{"¿Qué lugar?<br/>palabras clave"}
    LUG -->|"Calbuco, salmonera"| MAR["🐟 Mar · Calbuco"]
    LUG -->|"Mejillones"| IND["⛏️ Industria · Mejillones"]
    LUG -->|"construir, pisos, terreno"| LEG["🏙️ Respuesta legal<br/>LGUC art. 116 + mapa y ficha"]
    LUG -->|"Estación Central"| CIU["🏙️ Ciudad · Estación Central"]
    IND & CIU --> TEMA{"¿De qué habla?"}
    TEMA -->|"otra cosa"| T0["Qué proyectos vienen (SEIA)"]
    TEMA -->|"cumplir, sanción, multa"| T1["Promesa vs. historial (SMA)"]
    TEMA -->|"aire, humo, polvo"| T2["Calidad del aire (SINCA)"]
    TEMA -->|"agua, desaladora"| T3["Derechos de agua (DGA)"]
    T0 & T1 & T2 & T3 & MAR & LEG --> RESP["Respuesta en simple + mapa (también sin red)<br/>+ ficha + fuentes ✔ ≈ ?"]
    RESP --> ACC["¿A quién le pregunto?<br/>borrador para que la persona lo envíe"]
    IND --> BOTON["Botón «Ver la afectación del aire en 3D» → flujo 3"]
```

**Qué responde cada lente hoy** (verificado contra la demo):

| Lente | Datos precargados | Pregunta de prueba | Acción que propone |
|---|---|---|---|
| 🏙️ **Ciudad** · Estación Central | Censo 181.049 · SEIA 310 (2 en calificación) · SMA 119 (22 sancionatorios) · aire · agua · relaves | «¿Pueden construir un edificio de 30 pisos al lado?» | Pedir el **Certificado de Informaciones Previas** → DOM de Estación Central (con cita LGUC art. 116 ✔) |
| | | «¿Qué proyectos vienen a Estación Central?» | Opinar sobre un proyecto en evaluación → SEA RM |
| | | «¿Las empresas de Estación Central cumplen lo que prometieron?» | Preguntar por un programa de cumplimiento → SMA |
| | | «¿Cómo está el aire en Estación Central?» | Pedir una estación de monitoreo en la comuna → Seremi MMA RM |
| ⛏️ **Industria** · Mejillones | Censo 14.084 · SEIA 650 (7 en calificación) · SMA 96 (12 sancionatorios) · fichas SNIFA · aire · agua · relaves | «Vivo en Mejillones, ¿qué proyectos vienen?» | Opinar sobre un proyecto en evaluación → SEA Antofagasta, **+ botón al globo 3D** |
| | | «¿Las empresas de Mejillones cumplen lo que prometieron?» | Preguntar por un programa de cumplimiento → SMA |
| | | «¿Cómo está el aire en Mejillones?» | Pedir que se mida el aire → Seremi MMA Antofagasta |
| 🐟 **Mar** · Calbuco | Censo 36.474 · SEIA 427 · SMA 242 (19 sancionatorios) · SNIFA · concesiones y solicitudes (SUBPESCA) · ECMPO · áreas protegidas · caletas | «¿Qué le hacen las salmoneras al mar de Calbuco?» | Pedir a **Sernapesca** el estado ambiental de las salmoneras cerca del humedal Caicaén |

Las preguntas sobre agua responden con la DGA, pero todavía no proponen una acción.

| Pieza del flujo 1 | Estado | Issue / PR | Quién |
|---|---|---|---|
| Tres lentes con datos reales en la demo | ✅ | #34, #35, #36 | Rodrigo |
| Mapa que funciona sin red | ✅ | #72 (PR #86) | Rodrigo |
| Botón al globo 3D (Mejillones) | ✅ | PR #94 | Rodrigo, sobre el globo de Diego |
| Calle: reportes de vecinos en `/calle`, en el mapa y con contador en la ficha | ✅ | #38, #81 | Jorge, Rodrigo |
| Calbuco responde según la pregunta y el chat recuerda la comuna | 🟡 | PR #75 | Rodrigo |
| **Ciudad:** ¿alcanzan colegios, CESFAM, plazas y buses? (permisos INE, SIEDU, MINEDUC, DEIS, OSM, BIP) | ⬜ | #34 | Vafcen, Rodrigo |
| Una sola pantalla para la demo | 🟡 | #72 | Vafcen |
| Audios de demo para Calle (20 a 30) | ⬜ | #82 | Rodrigo |
| El chat real usa el motor de zonas | ⬜ | #33 | Diego |

---

## 2 · «¿Qué pasa en tu zona?»: el agente investigador

**Quién lo usa:** cualquier persona, para cualquier comuna de Chile; elige su perfil (busco dónde vivir, vivo aquí, trabajo aquí, construyo o invierto, municipio). **Código:** [hif/zona/](../hif/zona/) (motor y API) · [dashboard/](../dashboard/) (interfaz). Responde en streaming: cada etapa aparece apenas está lista.

```mermaid
flowchart TD
    Q["Lugar + pregunta + perfil"] --> E1["1 · Identificar la consulta<br/>tipo, perfil y lugar<br/>Mistral small · o reglas si no hay llave"]
    E1 --> LUGAR["Ubicación (OpenStreetMap)<br/>y lente: ciudad · industria · mar"]
    LUGAR --> E2["2 · Investigar en paralelo, en vivo"]
    E2 --> F1["Plan regulador comunal e intercomunal<br/>patrimonio · áreas de riesgo (GeoIDE MINVU)"]
    E2 --> F2["Permisos de edificación (INE)"]
    E2 --> F3["Relaves mineros (Sernageomin)"]
    E2 --> F4["Plan regulador en la web municipal<br/>y fichas SEIA (Firecrawl)"]
    E2 --> F5["SEIA y SMA precargados<br/>(si el lugar tiene precarga)"]
    F1 & F2 & F3 & F4 & F5 --> E3["3 · Ficha: cada dato con fuente, fecha,<br/>responsable y certeza ✔ ≈ ?"]
    E3 --> TAB["Tablero de calidad de vida<br/>aire · agua · verde · servicios · trabajo<br/>fiscalización · riesgos<br/>escenarios: hoy → aprobado → en trámite"]
    E3 --> PROM["Promesa (RCA) vs. historial (SMA)"]
    E3 --> AFEC["Afectación del aire → flujo 3"]
    TAB & PROM --> E4["4 · Explicar en simple según el perfil<br/>Mistral medium · cada cifra verificada"]
    E4 --> ACC2["Acciones: observación SEIA, denuncia SMA,<br/>transparencia · lo que no sabemos"]
```

**Cómo se ve (una sola pantalla sobre el globo):**

1. **Portada.** El globo queda de fondo, tras un velo claro. Arriba va la pregunta «¿Qué pasa en tu zona?» y una caja de texto con lugar opcional. Abajo, «¿Quién pregunta?» con los perfiles y un ejemplo por zona precargada.
2. **Investigando.** La consulta pasa a una píldora arriba, con el botón «Nueva consulta». A la derecha aparecen los 4 pasos, y en el paso 2 se ven las fuentes en vivo. Si falta el lugar, el paso 1 lo pregunta ahí mismo.
3. **Listo.** Los pasos se pliegan en una línea («Revisamos 9 fuentes en 38 s»). Debajo va **En simple**, luego las acciones, y el detalle en pliegues cerrados: calidad de vida, proyectos, promesa vs. historial y ficha completa.

Con `?lugar=…&pregunta=…`, como en el botón del chat, la pantalla se salta la portada.

**Con el agente de ElevenLabs, AnIA** (si hay `ELEVENLABS_API_KEY` y `ELEVENLABS_AGENT_ID` en `.env` o `.env.local`), la portada es una conversación, por texto o con el botón **Hablar**. AnIA abre con «¡Hola! Soy AnIA, ¿en qué te puedo ayudar?»:

- La persona se presenta, cuenta qué está haciendo y qué le preocupa.
- Cada cosa que **declara** (una servidumbre, una empresa que contamina, el aire) queda anotada con a quién acudir y un borrador. Lleva la marca «declaración tuya, no verificada» y se guarda como reporte de vecino anónimo solo si la persona lo pide.
- Cuando el agente sabe el lugar y la pregunta, empieza a investigar y **sigue conversando**. Cuando termina, cuenta el **reporte corto** en 3 o 4 frases y el globo vuela a ese lugar.

**Varios lugares a la vez** (por ejemplo Temuco, Copiapó y Vallenar):
- Si la persona nombra varios lugares, AnIA lanza una investigación por lugar. Corren en paralelo, hasta 3 a la vez; las demás esperan en fila.
- Arriba del globo hay una pestaña por lugar, con su avance (`2/4`, `✓`, `⚠`): tocarla lleva el panel y el globo a ese lugar. Los otros lugares quedan como pines en el globo.
- **+ Otro lugar** lanza la misma pregunta en otro lugar sin hablar con AnIA; ella se entera y lo cuenta al terminar.
- Con 2 o más lugares listos aparece **Reporte de los N**, que también se le puede pedir a AnIA. Trae los lugares lado a lado, una tabla con las mismas cifras en cada uno («—» es sin dato, no cero) y un resumen comparativo escrito con IA.
  - El código revisa cada número del resumen (`POST /api/comparar`, [hif/zona/comparar.py](../hif/zona/comparar.py)). Si alguno no está en los datos, o si no hay IA, el resumen se arma con las cifras.
  - **Descargar PDF** imprime solo el reporte.
- Con el plan gratis de Firecrawl (~10 lecturas por minuto), 3 lugares a la vez pueden dejar fuentes web sin dato; `ZONA_FIRECRAWL=0` las apaga. Mistral reintenta solo ante el límite de velocidad.

**La voz de AnIA:**
- El botón **Hablar** abre la voz. Después solo enciende o apaga el micrófono; aunque esté apagado, AnIA sigue respondiendo con voz.
- **Se la puede interrumpir:** el micrófono queda abierto mientras habla, y el navegador cancela el eco. Si la persona le habla encima, AnIA se calla y escucha; un «ajá» no la corta. El botón **Callar** (o la tecla Esc) la calla sin hablar.
- **No rellena silencios:** espera a que la persona termine la idea y no pregunta «¿sigues ahí?».
- **La respuesta suena sola y una voz a la vez:** cuando termina algo, la pantalla se lo avisa a AnIA solo cuando nadie está hablando, de a un lugar. Por voz lo dice ella. Por texto, además, se reproduce la narración del reporte, en fila, y se corta al escribir.
- En una sala con mucho eco, `?microfono=turnos` vuelve a pausar el micrófono mientras suena una voz (y queda el botón Callar).

El reporte corto (una frase, 3 cifras, 2 puntos con fuente, lo que declaraste y 1 acción) se puede **escuchar** con la voz `a7NxsR5B1mpwgpVa10g3` (`eleven_v4`). El resto queda tras **Ver todo el detalle**.

**Configuración del agente:** [hif/zona/voz.py](../hif/zona/voz.py). Espera 30 s de silencio antes de tomar el turno (antes eran 7), deja terminar la idea (`patient`), no usa muletillas y cada conversación dura hasta 30 min. Las herramientas responden al tiro: lo largo llega después como «[Aviso de la app]». **Si cambias la configuración o el prompt, vuelve a correr `python scripts/crear_agente_voz.py`**; el script también suma a los eventos del agente los que necesita la pantalla (`interruption`, `vad_score`, `agent_response_correction`).

**Toma acción**, al final de todo el informe ([hif/zona/actuar.py](../hif/zona/actuar.py), `POST /api/actuar`, y [dashboard/src/componentes/Actuar.tsx](../dashboard/src/componentes/Actuar.tsx)). Después del reporte y su detalle, la persona ve los pasos para resolver su problema, ordenados así: primero lo que declaró, después los riesgos de la ficha, luego los proyectos en trámite o sancionados, al final la sugerencia de la IA y las acciones de la lente. Cada paso trae:

- **Por qué:** el dato oficial con su fuente, o lo que declaró la persona, marcado como no verificado.
- **Dónde y cómo:** formulario web, teléfono, correo y oficina. Los canales se revisaron en los sitios oficiales el 6-dic-2026: SMA, SEA, Portal de Transparencia, SISS, DGA, Sernapesca, Ley del Lobby, OIRS de Salud y SENAPRED. Para la OIRS municipal, la DOM y el Conservador, que no tienen un sitio único, va una búsqueda web marcada como tal.
- **Plazo legal y qué hacer si no responden:**
  - Transparencia: 20 días hábiles más 10 de prórroga; si no responden, amparo ante el CPLT en 15 días hábiles.
  - SMA: 60 días hábiles; si no responde, reclamar ante la Contraloría.
  - SEIA: 60 o 20 días para observar; para abrir la participación en una DIA hacen falta 10 personas o 2 organizaciones.
  - Ley del Lobby: la autoridad responde en 3 días hábiles.
- **La carta lista:** se completa con los datos de la persona (nombre, RUT, correo y dirección, que **no salen del navegador**). Se puede copiar, abrir en el correo, descargar en PDF o mandar por WhatsApp a los vecinos.
- **«Ya lo envié»:** el trámite pasa a **Mis trámites**, que cuenta los días hábiles que quedan, avisa cuando vence, ofrece reclamar y deja un recordatorio `.ics`.

**AnIA acompaña la acción** (herramienta `tomar_accion`). Al contar cada resultado, ofrece «¿Quieres que te ayude a reclamar o a pedir esa información?». Si la persona acepta:

- AnIA abre «Toma acción», cuenta las dos o tres primeras opciones y pregunta cuál quiere.
- Con la elegida abre ese paso en el panel y dice ante quién va, por qué canal y en qué plazo responden.
- Pregunta, de a una cosa, qué pasa, dónde y desde cuándo, y lo suma a la carta.
- **No pide nombre, RUT ni correo**: la persona los escribe en la pantalla. AnIA no envía nada: la persona revisa la carta, la envía y toca «Ya lo envié».

Además, la sección permite **compartir el reporte** (WhatsApp, correo o enlace) y **dejar un mensaje anónimo a los vecinos** (`POST /api/mensaje`, capa Calle, no verificado), y muestra los números de emergencia.

Sin agente, la portada busca directo, como antes. Código: [hif/zona/voz.py](../hif/zona/voz.py), [hif/zona/hallazgos.py](../hif/zona/hallazgos.py), [prompts/zona/agente_voz.md](../prompts/zona/agente_voz.md), [dashboard/src/agente.ts](../dashboard/src/agente.ts) (turnos y avisos), [dashboard/src/investigaciones.ts](../dashboard/src/investigaciones.ts) (varios lugares) y [dashboard/src/conjunto.ts](../dashboard/src/conjunto.ts) (reporte conjunto).

| Pieza del flujo 2 | Estado | Nota |
|---|---|---|
| Una sola pantalla: portada → pasos → respuesta | ✅ | Rama `feat/una-pantalla` |
| Agente de ElevenLabs (texto y voz), hallazgos y reporte corto | ✅ | Rama `feat/una-pantalla`. Agente creado con `scripts/crear_agente_voz.py`; probado en vivo por texto y por voz |
| Varios lugares en paralelo, interrupciones, avisos y reporte conjunto con PDF | 🟡 | Rama `feat/una-pantalla`. Probado en vivo por texto con el agente actualizado (3 lugares a la vez, un hallazgo mientras corren, cada resultado contado solo y el reporte conjunto). Falta probar por voz: interrumpir y el eco con parlantes |
| Las 4 etapas en streaming, para cualquier lugar de Chile | ✅ | PR #61 |
| **Toma acción**: pasos con canal, plazo y carta; seguimiento; mensaje a los vecinos | 🟡 | Rama `feat/tomar-accion`. Probado contra Mejillones en vivo |
| Fuentes en vivo (GeoIDE, INE, Sernageomin, Firecrawl) | ✅ | Firecrawl es la más lenta; `ZONA_FIRECRAWL=0` la apaga |
| Servido por el chat en `/globo/` | ✅ | PR #94 · compilar una vez: `cd dashboard && npx pnpm install && npx pnpm build:globo` |
| **Etapa 4 (explicar en simple)** | ⬜ | Falta `MISTRAL_API_KEY` en el `.env` de la demo. Sin ella sale la ficha, sin explicación. La tiene Diego |
| Radar de prensa (búsqueda web) | ⬜ | También usa Mistral |

---

## 3 · `/globo/`: el globo 3D de afectación del aire

**Quién lo usa:** el vecino de Mejillones que tocó el botón del chat, o cualquiera que investigue en el flujo 2 una zona con fuentes emisoras precargadas (hoy, Mejillones). **Código:** [hif/zona/afectacion.py](../hif/zona/afectacion.py) · [dashboard/src/globo/](../dashboard/src/globo/) · [chatbot/globo.py](../chatbot/globo.py).

```mermaid
flowchart TD
    B["Botón del chat (Mejillones)<br/>o investigación del flujo 2"] --> URL["/globo/?lugar=Mejillones&lente=industria<br/>la consulta ya viene escrita"]
    URL --> INV["Corre la investigación del flujo 2<br/>vía /globo/api/investigar"]
    INV --> AF["Evento «afectacion»"]
    AF --> FU["Fuentes emisoras<br/>SEIA y SMA con ubicación ✔<br/>agrupadas por chimenea<br/>emisión tipo según DS 40"]
    AF --> VI["Viento hora a hora<br/>de ayer a mañana (Open-Meteo)"]
    AF --> ES["Estaciones SINCA ✔<br/>contra la norma · lo que dejó de medirse"]
    FU & VI --> PL["Pluma simulada ≈<br/>24.000 partículas"]
    PL & ES --> VISTA["Globo: escenarios hoy (31 fuentes) ·<br/>+ aprobados (60) · + en trámite<br/>control de la hora del viento"]
    VISTA --> MAPA{"Mapa base"}
    MAPA -->|"GOOGLE_MAPS_BROWSER_KEY<br/>con Map Tiles API"| G3["Google 3D fotorrealista"]
    MAPA -->|"CESIUM_ION_TOKEN"| ION["Satélite + relieve +<br/>edificios 3D (Cesium ion)"]
    MAPA -->|"sin llaves (hoy)"| OSM["OpenStreetMap plano"]
```

| Pieza del flujo 3 | Estado | Nota |
|---|---|---|
| Pluma, chimeneas, viento y estaciones SINCA en Mejillones | ✅ | PR #84 (Diego); dentro del chat con el PR #94 |
| Tarda en aparecer | ⚠️ | La pluma sale cuando termina la investigación (~30 a 45 s, por Firecrawl) |
| **Globo bonito** (satélite y relieve) | ⬜ | Token gratis de Cesium ion → `CESIUM_ION_TOKEN` en `.env`. O la llave de navegador de Google de Diego, con Map Tiles API |
| Afectación en Estación Central y Calbuco | ⬜ | Hoy solo Mejillones tiene las fuentes emisoras con ubicación |
| Satélite antes y después (Capa Cielo) | 🟡 | #39, PR #66 (Jorge) |

---

## Para correr los tres

```bash
uv sync
cd dashboard && npx pnpm install && npx pnpm build:globo && cd ..   # una vez, para los flujos 2 y 3
python -m chatbot.servidor --demo                                    # http://localhost:8080
```

- **Flujo 1:** `http://localhost:8080/` y las preguntas de la tabla de la lente.
- **Flujo 2:** `http://localhost:8080/globo/`. Escribe un lugar de Chile y una pregunta. Con el agente: pon `ELEVENLABS_API_KEY` en `.env.local`, corre `python scripts/crear_agente_voz.py`, pega el `ELEVENLABS_AGENT_ID` que te muestra y reinicia el servidor.
- **Flujo 3:** en el chat pregunta «Vivo en Mejillones, ¿qué proyectos vienen?» y toca **Ver la afectación del aire en 3D**.

## Pendientes, por persona

| Quién | Qué | Flujo |
|---|---|---|
| **Diego** | `MISTRAL_API_KEY` y la llave de navegador de Google (o un `CESIUM_ION_TOKEN`) para el `.env` de la demo · conectar el chat real al motor de zonas (#33) · hacer público el repo (#73) | 1, 2, 3 |
| **Vafcen** | Una sola pantalla para la demo (#72) · lente Ciudad: ¿alcanzan los servicios? (#34) · pitch y video (#40) | 1 |
| **Jorge** | Capa Cielo (#39, PR #66) · data centers (#79, propuesta) · integrar Calle al motor y al MCP (#85, sin asignar) | 1, 3 |
| **Rodrigo** | Calbuco según la pregunta (PR #75) · audios de Calle (#82) · entrega: hora de cierre, README (PR #87), datos personales (#73) | 1 |
