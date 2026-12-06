# Documentación técnica

Detalle de los componentes del repo: instalación, agente de zonas, agente de normativa, chile-law, La Ley Clara y servicios. Hasta el 6-dic era el `README.md` raíz; el README ahora presenta «Lo que viene».

## Setup

Requiere Python 3.11 o superior.

```bash
# con uv
uv sync

# o con venv + pip
python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"
```

Luego (con `uv`, antepón `uv run` a cada comando):

```bash
python scripts/set_keys.py   # pide cada llave sin mostrarla y escribe .env (permisos 600)
python scripts/check.py      # valida cada llave y muestra los créditos restantes
python scripts/fetch.py      # baja docs públicas a docs/vendor/ y datos de cada cuenta a data/
pytest                       # tests (incluye el vector oficial de la firma Payku)
```

`set_keys.py croma payku` carga solo esos servicios. `fetch.py --docs-only` funciona sin ninguna llave.

## Agente investigador de zonas (dashboard)

```bash
cd dashboard && pnpm install && pnpm dev   # API en 127.0.0.1:8765 + web en http://localhost:5173
python scripts/zona.py "Buin" "¿Qué van a construir cerca de mi casa?" --perfil vivo_aqui   # lo mismo en la terminal
```

Solo necesita `MISTRAL_API_KEY` en `.env`. Sin la llave, la ficha sale igual (clasificación por reglas, sin búsqueda web ni explicación). Con `FIRECRAWL_API_KEY` se suman dos recolectores para las páginas que no tienen API ([hif/zona/paginas.py](../hif/zona/paginas.py)): el estado del plan regulador en la web municipal, que entra como extracto literal para citarlo y verificarlo, y, en comunas sin precarga, las fichas del SEIA, con estado, titular y fecha extraídos de la propia ficha (≈). Hacen una búsqueda por recolector y leen hasta 3 fichas, con caché de un día. `ZONA_FIRECRAWL=0` los apaga. Un enlace como `http://localhost:5173/?lugar=Buin&pregunta=¿Qué van a construir?&perfil=vivo_aqui` corre la consulta al abrirlo.

| Etapa | Qué hace | Con qué |
|---|---|---|
| 1. Identificar | Tipo de consulta (qué viene, qué se puede construir, riesgos, participación…), perfil y lugar | `mistral-small-latest`, JSON ([prompts/zona/clasificar.md](../prompts/zona/clasificar.md)); reglas si falla |
| 2. Investigar | En paralelo: plan regulador comunal e intercomunal, áreas de riesgo y patrimonio (GeoIDE MINVU), permisos de edificación (INE), relaves (Sernageomin), ubicación (OpenStreetMap) y dos búsquedas web: el radar de problemas recientes y una según el tipo (SEIA, plan regulador…) | Servicios públicos sin llave · `web_search` de Mistral (Conversations API) |
| 3. Ficha | Cada dato con fuente, fecha, responsable y certeza (✔ oficial, ≈ aproximado, ? sin dato). Radar: incendios, inundaciones, relaves, vertederos y quemas, agua. La prensa siempre va marcada como no oficial | [hif/zona/recolectar.py](../hif/zona/recolectar.py), [hif/zona/radar.py](../hif/zona/radar.py) |
| 4. En simple | Respuesta, 2 a 4 puntos según el perfil, lo que no sabemos y un siguiente paso con borrador. Cada punto se cita contra la ficha y se verifica con `hif/verify.py`: «807 viviendas» pasa, «870» no | `mistral-medium-latest` ([prompts/zona/explicar.md](../prompts/zona/explicar.md)) |

Funciona en todo Chile: la región decide qué servicios de GeoIDE se consultan ([hif/zona/territorio.py](../hif/zona/territorio.py), que lee el registro de fuentes [fuentes.csv](../hif/zona/fuentes.csv) y el de planes reguladores conocidos [planes.csv](../hif/zona/planes.csv); sumar un territorio es agregar una fila). La API ([hif/zona/api.py](../hif/zona/api.py)) entrega cada etapa como un evento NDJSON, para mostrar el avance en vivo. Tests sin red con respuestas reales guardadas: `pytest tests/test_zona.py tests/test_zona_lentes.py`.

### Lo que viene (#33): lentes, contrato del chatbot y herramientas

Un solo motor para el dashboard y para el chat «Lo que viene» ([chatbot/](../chatbot/)):

- **Lentes** ([hif/zona/lentes.py](../hif/zona/lentes.py)): ciudad 🏙️, industria y minería ⛏️, mar y acuicultura 🐟. Primero manda la pregunta, después los datos precargados del lugar ([data/lentes/](../data/lentes/): Mejillones, Calbuco) y, si no hay nada, ciudad.
- **Herramientas** ([hif/zona/herramientas.py](../hif/zona/herramientas.py)), las mismas en la API, el MCP y el motor:
  - `buscar_proyectos(lente, lat, lon, radio)`: proyectos del SEIA, unidades de la SMA, concesiones y solicitudes de acuicultura (SUBPESCA) y permisos del INE. Cada uno trae su estado: aprobado, en trámite, sancionado o fiscalizado. Lo que tiene ubicación aproximada (≈) se cuenta, pero no se dibuja.
  - `indicadores(lente, zona)`: tablero de calidad de vida con Aire, Agua, Verde y ecosistema, Servicios, Trabajo, Fiscalización y Riesgos. Trae escenarios «hoy · con lo aprobado · con lo que está en trámite» (por ejemplo, Calbuco: 223 ▶ 250 concesiones). «Sin dato» nunca se muestra como «no hay»: cada falta trae el borrador de la solicitud de transparencia.
  - `fiscalizacion(proyecto)`: lo que prometió (su RCA) frente a las fiscalizaciones y sanciones de la SMA.
- **Contrato del chatbot**: `POST /api/preguntar {"pregunta", "perfil": vecino|municipio|profesional, "lugar"?, "lente"?}` ([hif/zona/contrato.py](../hif/zona/contrato.py)). Devuelve lo que el chat ya dibuja (`respuesta`, `citas`, `fuentes`, `mapa`, `ficha`, `accion`) y además:
  - `lente`;
  - `mapa.capas[]`: GeoJSON con tipo, estado, fuente y fecha, junto con `encender` y `marcar`;
  - `tablero` y `escenarios`;
  - `promesa_vs_historial`;
  - `no_sabemos[{dato, solicitud}]`;
  - `acciones[]` («¿A quién le pregunto?»: observación SEIA, denuncia SMA y transparencia; solo borradores);
  - `aclaracion`: si falta el lugar, lo pregunta; si falta el perfil, ofrece elegirlo sin detener la búsqueda.
- **Herramientas sueltas por HTTP**: `GET /api/herramientas/{proyectos,indicadores,fiscalizacion}`. **Por MCP**: `buscar_proyectos`, `indicadores`, `fiscalizacion` e `investigar_zona` en `chile-law`.
- **Perfiles como prompts** ([prompts/zona/perfiles/](../prompts/zona/perfiles/)): busco dónde vivir, vivo aquí, trabajo aquí, construyo o invierto, y municipio. La ficha es la misma; cambian el orden y el siguiente paso.
- **Verificador**: un dato sin fuente no entra a la ficha. Un dato en vivo sin fecha lleva la de la consulta. Una cita que no es literal no se muestra. Por eso los datos precargados se escriben en frases cortas, fáciles de citar tal cual.

## Agente de normativa (issues #6 y #7)

Claude (`claude-opus-5-5`, effort `medium`) con cuatro herramientas que van a los sponsors por MCP: `buscar_norma`, `leer_norma` y `buscar_articulos` (Croma, Ley Chile) y `leer_pagina_oficial` (Firecrawl, para otros países). La respuesta final sale por la herramienta `responder`, con citas estructuradas.

**Ninguna cita llega a la persona sin pasar por código** ([hif/verify.py](../hif/verify.py)):

- El `fuente_id` existe en el registro de lo que el agente leyó en esa consulta.
- El texto citado está en la fuente después de normalizar tildes, mayúsculas y espacios. Tolera erratas leves, nunca en números, plazos, montos ni negaciones: "cuarenta días" no pasa por "veinte días".
- El texto está en el artículo que dice la cita.
- Un dominio no oficial pasa marcado como **fuente no oficial**. Una norma o un artículo derogado pasa con advertencia.
- Si una cita falla, el modelo tiene un intento para corregirla. Si vuelve a fallar, se elimina y la respuesta lo dice.

Las instrucciones viven en [prompts/](../prompts/): `base.md` y `fuera_de_contexto.md` siempre, y `modos/` (`busqueda`, `comparacion`, `voz`) según el caso. Van con caché de prompts. Lo que escribe la persona y lo que traen las herramientas va dentro de `<consulta>` y `<documento>`, y un documento no puede cerrar su propia etiqueta.

```bash
python scripts/agente.py "¿Cuánto plazo tiene un organismo para responder una solicitud de transparencia?"
python scripts/evaluar_agente.py --si     # tests/casos_agente.json contra la API real (gasta tokens y créditos)
python -m hif.servidor_mcp                # chile-law: la ley chilena como servidor MCP (--http para publicarlo)
```

**chile-law: la ley chilena lista para agentes** ([hif/servidor_mcp.py](../hif/servidor_mcp.py)). Servidor MCP que cualquier agente puede conectar: consulta normas chilenas y nunca cita algo que no esté en el texto oficial vigente. Las herramientas tienen nombres en inglés y descripciones en inglés y español; el contenido va en español.

```bash
python -m hif.servidor_mcp                    # stdio: claude mcp add chile-law -- python -m hif.servidor_mcp
python -m hif.servidor_mcp --http --port 8000 # HTTP en /mcp; se publica con: ngrok http --url=https://<dominio> 8000 (o scripts/publicar_mcp.ps1)
```

En claude.ai: Settings → Connectors → Add custom connector → `https://<dominio>/mcp`. Guía completa (ngrok con dominio fijo, prueba desde afuera y problemas comunes): [docs/PUBLICAR_MCP.md](../docs/PUBLICAR_MCP.md).

| Herramienta | Qué hace | Costo |
|---|---|---|
| `chile_law_search` | Busca normas (Ley Chile vía Croma + normas precargadas como el Código del Trabajo) | 1 crédito |
| `chile_law_read` | Lee artículos con su versión, las leyes que los modificaron y **los transitorios de leyes posteriores que gradúan su aplicación** | 0–2 |
| `chile_law_search_articles` | Busca dentro de los artículos | 0–1 |
| `verify_citation` | ¿Este texto está literal en este artículo? Sin IA; si falla, devuelve **el pasaje oficial más cercano** | 0–1 |
| `chile_law_history` | Qué leyes la modificaron, desde cuándo y qué artículos tocaron | 0–1 |
| `chile_law_current_version` | Versión vigente y si cambió desde una fecha | 0–1 |
| `chile_law_in_practice` | Fallos y dictámenes que la mencionan (Corte Suprema, TC, Contraloría, DT, SUSESO) | 5–10 |
| `ask_chile_law` | Respuesta completa con citas verificadas (usa nuestro Claude) | Claude |

Por qué importan los transitorios: el art. 22 del Código del Trabajo dice «cuarenta horas», pero el artículo primero transitorio de la Ley 21.561 fija 44, 42 y 40 horas por etapas. Hoy rigen 42. `chile_law_read` y `verify_citation` devuelven ese transitorio junto al artículo.

**Público con límites** ([hif/normativa/presupuesto.py](../hif/normativa/presupuesto.py)): tope diario de 500 créditos de Croma (`MCP_TOPE_CREDITOS`) y de USD 10 en Claude (`MCP_TOPE_USD`). Pasado el tope responde `budget_exceeded` sin botar el servidor. En HTTP hay además un tope de 300 peticiones por hora por IP (`MCP_TOPE_IP_HORA`). La capa compartida con La Ley Clara vive en [hif/normativa/](../hif/normativa/).

Cada paso registra tokens de entrada, salida y caché, y su costo en USD (`Respuesta.pasos`, `Respuesta.costo_usd`).

## La Ley Clara (laleyclara/)

La app lee las llaves del mismo `.env` de la raíz y usa a los sponsors **solo por MCP**, con el cliente de [hif/mcp.py](../hif/mcp.py): nunca llama sus APIs directamente.

| Servidor MCP | Cómo corre | Requisito |
|---|---|---|
| Firecrawl | Local, `npx -y firecrawl-mcp` (stdio) | Node 18+ |
| ElevenLabs | Local, `uvx --from elevenlabs-mcp elevenlabs-mcp` (stdio) | [uv](https://docs.astral.sh/uv/) |
| Croma | Alojado, `https://api.croma.run/mcp` (streamable HTTP, `Authorization: Bearer`) | Internet |

Croma no publica un servidor MCP local. Los locales igual llaman a la nube de su sponsor con tu llave: MCP cambia el protocolo, no quita la red. Cada servidor se levanta una vez y queda vivo mientras corre la app. Recibe solo su propia llave y las variables de proxy y certificados, nunca las llaves de los demás.

```bash
python scripts/check_mcp.py   # levanta los 3 servidores y lista sus herramientas, sin gastar créditos
```

| Sponsor | Qué hace en la app | Dónde | Sin llave |
|---|---|---|---|
| **Claude** | Explica, compara y redacta; filtro de alcance y jueza opcional | `core/llm.py` (cadena `LLM_CADENA`) | No funciona |
| **Croma** (MCP) | «Buscar otra ley»: cualquier norma de Ley Chile, texto vigente artículo por artículo | `core/ley_chile.py`, `modulos/buscar_ley.py` | Solo las leyes precargadas |
| **Firecrawl** (MCP local) | Respaldo de Croma: lee la norma desde bcn.cl. Solo dominios oficiales (defensa contra prompt injection) | `core/ley_chile.py` | Sin respaldo |
| **ElevenLabs** (MCP local) | «Escuchar con voz natural» (TTS) y «Dictar con voz natural» (Scribe) | `core/voz_natural.py`, `modulos/voz.py` | Voz del navegador |
| Payku | Todavía nada: el desafío del track se anuncia el sábado a las 13:00 | | |

Las citas se verifican igual para leyes de Croma que para los PDF: el texto citado tiene que estar literal en un artículo, o no se muestra. Las normas de Ley Chile no tienen páginas, así que la cita indica solo el artículo.

```bash
pip install -e .                          # la plantilla (hif)
cd laleyclara
pip install -r requirements-dev.txt
streamlit run app.py                      # desde laleyclara/: ahí está .streamlit/config.toml
python -m pytest -q                       # sin red: los sponsors se simulan
```

Créditos: cada búsqueda y cada norma nueva gastan 1 crédito de Croma (la app las guarda en caché 6 horas); cada lectura con voz natural, hasta 2.500 caracteres de ElevenLabs (también en caché).

## Servicios

El stack es lo que aparece en la página oficial del evento, más Claude como LLM. Ningún sponsor ofrece un LLM general.

| Servicio | Módulo | Para qué | Auth | Validación en `check.py` |
|---|---|---|---|---|
| **Claude** (Anthropic) | [claude.py](../hif/services/claude.py) | Cerebro del agente (`claude-opus-5-5`) | `ANTHROPIC_API_KEY` o `ant auth login` | `models.retrieve`, gratis |
| Mistral AI *(opcional)* | [mistral.py](../hif/services/mistral.py) | LLM alternativo, embeddings y OCR ([mistral/](../mistral/README.md)) | Bearer | Respuesta de 1 token (~USD 0,000003); su lista de modelos no detecta el modo gratis |
| **Payku** | [payku.py](../hif/services/payku.py) | Cobros, webhooks y pagos (track de sponsor) | Bearer token público + firma HMAC con el privado | Consulta de una transacción inexistente, gratis |
| **Croma** | [croma.py](../hif/services/croma.py) | Leyes, fallos, sanciones CMF, SII, Contraloría; búsqueda y extracción web | Bearer | 1 búsqueda dataset = **1 crédito** |
| **Firecrawl** | [firecrawl.py](../hif/services/firecrawl.py) | Scraping y búsqueda web | Bearer | Saldo de créditos, gratis |
| **ElevenLabs** | [elevenlabs.py](../hif/services/elevenlabs.py) | Texto a voz y transcripción | `xi-api-key` | Suscripción, gratis |
| Wallbit *(opcional)* | [wallbit.py](../hif/services/wallbit.py) | Datos de mercado y saldos, **solo lectura** | `X-API-Key` | Saldo (no muestra montos) |
| Buk *(opcional)* | [buk.py](../hif/services/buk.py) | RR.HH.: roles, áreas, colaboradores | `auth_token` + tenant | 1 rol |

Cada módulo expone `check()`, `fetch()` y sus funciones de dominio. Ejemplos: `payku.create_transaction(...)`, `croma.laws_search("protección de datos")`, `croma.pjud_search("supreme-court", "despido")`, `firecrawl.scrape(url)`, `elevenlabs.tts(texto, voice_id)`, `claude.ask(prompt)` y `mistral.ask(prompt)`.

**Fuera del código**
- Wispr Flow: su API es de acceso exclusivo; el beneficio del evento es la app de dictado. Úsenla para programar.
- CENIA / Latam-GPT: solo existe en 70B y no cabe en nuestro hardware (ver el [issue #2](https://github.com/DiegoPyLL/HackInfraFuturo/issues/2)).
- Markip, CChC, UDD y SmartPlus Robotics: no tienen API.
- Flyra y las APIs gratis de gobierno (datos.gob.cl, Mercado Público, CMF, mindicador) no están en la página. Se pueden sumar con el mismo patrón: una entrada en `config.SPECS` y un módulo en `hif/services/`.

## Cuentas opcionales del chat (hif/cuentas.py)

Las cuentas son opcionales: el chat, el mapa, el globo y `/calle` funcionan igual sin sesión. Con sesión, el servidor guarda cada pregunta del chat y del globo en `data/cuentas.sqlite`. La base se crea sola al arrancar. Las rutas están en `chatbot/cuentas_web.py`.

- **Correo y contraseña:** `hashlib.scrypt` con sal por usuario y mínimo de 10 caracteres. Los errores de entrada no dicen si el correo existe.
- **Sesión:** cookie firmada con HMAC (`SESION_SECRETO`), `HttpOnly`, `SameSite=Lax` y `Secure` cuando el pedido llega por https. Sin `SESION_SECRETO`, el servidor usa un secreto al azar y las sesiones se pierden al reiniciar.
- **Google (OpenID Connect):** el botón aparece solo si `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` existen. Para crearlos:
  1. En [Google Cloud Console](https://console.cloud.google.com/apis/credentials), configura la pantalla de consentimiento (tipo «Externo») con los permisos `openid`, `email` y `profile`.
  2. Crea un «ID de cliente de OAuth» de tipo «Aplicación web».
  3. En «URI de redireccionamiento autorizados», agrega `<URL_BASE_PUBLICA>/auth/google/callback`. Por ejemplo, `https://tu-tunel.ngrok-free.dev/auth/google/callback`. Para probar en tu computador, agrega también `http://localhost:8080/auth/google/callback`.
  4. Copia el ID y el secreto en tu `.env` (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`) y define `URL_BASE_PUBLICA` con la URL del túnel, sin `/` final.
- **Vincular Google borra la contraseña.** El registro con correo no comprueba el correo. Si la cuenta se quedara con su contraseña, alguien podría registrar el correo de otra persona y entrar a su historial cuando esa persona use Google. Por eso, al vincular, `entrar_con_google` borra la contraseña y cambia la generación de sesión: las cookies anteriores dejan de valer.
- **Sin red al arrancar:** el servidor solo habla con Google cuando alguien pulsa «Continuar con Google». El ensayo (`scripts/ensayo_lo_que_viene.py`) sigue pasando sin red.

## Seguridad y créditos

- `.env` y `data/` están en `.gitignore`. Nunca commitees llaves; `.env.example` es solo la plantilla.
- Payku usa **sandbox** salvo que `PAYKU_ENV=production`. Las tarjetas de prueba están en `docs/vendor/payku/payku-docs-es.md` ("Tarjetas de prueba").
- Payku responde HTTP 200 incluso cuando falla. El cliente revisa `status` y `message_error` y lanza `ServiceError`.
- **Wallbit mueve dinero real y no tiene sandbox.** El cliente solo hace GET. Nunca llamen a `DELETE /api-key`: revoca la llave.
- Es probable que los créditos de los sponsors se entreguen en el evento. Antes, usen los planes gratis y revisen el saldo con `check.py`. En Croma, los endpoints *live* cuestan 10 créditos y los *dataset* 1.

## Estructura

```
hif/config.py         almacén de llaves: SPECS, get(), missing(), status()
hif/http.py           cliente httpx compartido + ServiceError
hif/mcp.py            cliente MCP de los sponsors (lo usa laleyclara/)
hif/agente.py         loop del agente con verificación de citas dentro del loop
hif/verify.py         verificación dura de citas · hif/fuentes.py registro de fuentes
hif/servidor_mcp.py   chile-law: servidor MCP público (8 herramientas)
hif/normativa/        capa compartida: fuentes, índice precargado, verificación, historial, contexto, presupuesto
hif/normas/           normas precargadas por artículo (Código del Trabajo)
prompts/              instrucciones del agente, versionadas
hif/services/         un módulo por servicio + REGISTRY
scripts/              set_keys.py · check.py · fetch.py
docs/BASES.md         bases del evento
docs/vendor/          docs públicas de cada API (OpenAPI, catálogos, markdown para IA)
croma/, mistral/      resumen y mecánica de cada proveedor, catálogo y documentación original
data/                 datos de cada cuenta (no se commitea)
tests/                firma Payku y configuración
laleyclara/           la app (Streamlit): core/, modulos/, data/documentos, tests/
hif/cuentas.py        cuentas opcionales del chat: usuarios, historial (SQLite), scrypt, sesión y Google
hif/zona/             agente investigador de zonas: clasificar, recolectar, radar, investigar, lentes, herramientas, contrato, api
dashboard/            dashboard local del agente de zonas (Vite + React + Leaflet), pnpm dev
```
