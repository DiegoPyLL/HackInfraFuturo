# Barrioscopio en internet

**Publicado desde el 8 de diciembre de 2026 en <https://barrioscopio.volutus.cl>.** La API y el MCP también responden en `https://api-barrioscopio.volutus.cl`.

## Cómo está publicado hoy

Todo en la cuenta de Cloudflare de Volutus, igual que la landing, más un computador que corre la API:

| Pieza | Dónde corre | Archivos |
|---|---|---|
| El globo (`dashboard/`) | **Cloudflare Workers**, dominio `barrioscopio.volutus.cl` | `dashboard/wrangler.jsonc`, `dashboard/worker/index.js` |
| La API (Rust delante de Python, en Docker) | **Un computador con Docker**. Hoy, el de un integrante del equipo; el destino es una máquina gratis de Oracle Cloud (Always Free, ARM, Santiago) cuando haya capacidad. Rust (`api-rust/`) responde las rutas ya migradas y le pasa el resto a Python: la API se está pasando a Rust ruta por ruta, sin cortar el sitio | `Dockerfile`, `api-rust/Dockerfile` |
| La entrada a la API | **Cloudflare Tunnel** `barrioscopio-api`, nombre `api-barrioscopio.volutus.cl`. Nada queda abierto a internet en el computador | El conector `cloudflared`, también en Docker |
| La copia de la bitácora y los pedidos | **Supabase** | `supabase/migraciones/` |

Cloudflare sirve el globo directamente. El Worker solo corre para `/api`, `/v1` y `/mcp`, que reenvía a la API por el túnel, pasando las respuestas en vivo tal cual y fijando la IP real de quien consulta (para el tope por IP).

**Si el computador de la API se apaga, el globo sigue abriendo pero las consultas no responden.** Para cambiar de computador no se toca ninguna dirección: se corre el mismo conector, con el mismo token del túnel, en la máquina nueva.

### Publicar una versión nueva: primero en local, después en producción

**Ningún cambio se prueba en producción.** `scripts/publicar.sh` lo ordena, en el computador que corre la API:

```bash
bash scripts/publicar.sh prueba        # 1. la API de prueba con el código de esta carpeta: http://127.0.0.1:8797
                                       #    (Rust delante; Python solo, para comparar: http://127.0.0.1:8798)
bash scripts/publicar.sh globo-local   # 2. el globo de prueba contra esa API: http://127.0.0.1:8788
                                       #    … se valida ahí, en celular y escritorio …
bash scripts/publicar.sh api           # 3. la API a producción, sin corte
bash scripts/publicar.sh globo         # 4. el globo a producción (pide CLOUDFLARE_API_TOKEN y CLOUDFLARE_ACCOUNT_ID)
bash scripts/publicar.sh estado        # qué corre y si responde
```

- La API de prueba usa las mismas llaves, pero no copia nada a Supabase y guarda en `data/prueba-vivo/`.
- `api` no corta el sitio: Python nuevo y Rust nuevo parten al lado de los actuales, y recién cuando Rust responde y llega a Python, Rust toma el nombre que busca el túnel (`barrioscopio-api`). Si algo no responde, producción queda como estaba.
- Rust y Python comparten una llave (`data/servidor/interno.llave`, se crea sola y no va en el repo) para que Python anote en la bitácora lo que atiende Rust.
- Si el computador se apaga o se cierra Docker Desktop, el sitio cae (Cloudflare muestra el error 1033). Al volver Docker, los contenedores parten solos. Para que Docker Desktop abra con Windows: Docker Desktop ▶ Settings ▶ General ▶ «Start Docker Desktop when you sign in to your computer».
- `BARRIOSCOPIO_DONAR_URL`: el enlace del botón «Donar» de la portada (solo https). Sin él, el apartado dice que el enlace estará pronto.

Lo que hace el script, a mano. El globo, desde `dashboard/`:

```bash
pnpm build
npx wrangler deploy
```

La API (los tres contenedores se reinician solos con Docker). El túnel llega a Rust, que se llama `barrioscopio-api` en la red; Rust busca a Python como `barrioscopio-python`:

```bash
docker network create barrioscopio
docker build -t lo-que-viene-api .
docker build -f api-rust/Dockerfile -t barrioscopio-rust .
docker run -d --name barrioscopio-python --network barrioscopio --restart unless-stopped --memory=1500m \
  -e PORT=10000 --env-file barrioscopio.env -v /var/lib/barrioscopio:/datos -e INTERNO_LLAVE=<llave> \
  -e MEJORAS_ARCHIVO=/datos/mejoras.jsonl -e CONSULTAS_DB=/datos/consultas.sqlite -e ALMACEN_DB=/datos/almacen.sqlite \
  lo-que-viene-api
docker run -d --name barrioscopio-api --network barrioscopio --restart unless-stopped --memory=256m \
  -e PYTHON_ORIGEN=http://barrioscopio-python:10000 -e INTERNO_LLAVE=<llave> barrioscopio-rust
docker run -d --name barrioscopio-tunel --network barrioscopio --restart unless-stopped \
  -e TUNNEL_TOKEN=<token del túnel> cloudflare/cloudflared:latest tunnel --no-autoupdate run
```

`barrioscopio.env` lleva, una por línea y sin comillas: `CESIUM_ION_TOKEN`, y si se quieren las noticias y la copia en Supabase, `FIRECRAWL_API_KEY`, `ZONA_PUBLICO_NOTICIAS=1`, `ZONA_NOTICIAS_TOPE_DIA=200`, `SUPABASE_URL` y `SUPABASE_SECRET_KEY`; y para la voz, `ELEVENLABS_API_KEY`, `ELEVENLABS_AGENT_ID`, `ELEVENLABS_VOICE_ID` y `ZONA_PUBLICO_VOZ=1`. Ese archivo y el token del túnel no van en el repo.

El resto de este documento explica el modo público y la alternativa con Render y Vercel, que quedó como plan de respaldo y no se usó.

## La alternativa: Render y Vercel

Hay dos piezas:

| Pieza | Dónde | Archivo |
|---|---|---|
| El globo (`dashboard/`, React + Vite) | **Vercel** | `dashboard/vercel.json` |
| La API (`hif/zona/api.py`, Python) | **Render** (u otro servicio con Docker) | `Dockerfile`, `render.yaml` |

Vercel sirve el globo y reenvía `/api/*`, `/v1/*` y `/mcp` a la API en Render. El frontend no cambia: sigue llamando a `/api`.

La API no va en Vercel por tres razones. Sus funciones tienen un tope de unos 250 MB y solo `data/lentes` pesa 485 MB. Además cortan las consultas largas. Y no mantienen la memoria entre llamadas, que la API usa como caché.

## Qué queda publicado y qué no

El servidor lleva solo el código (`hif/`, `prompts/`) y los datos que están en el repo (`data/lentes`, `data/comunas`, `data/grupos`, `data/salud`). No lleva llaves, ni el almacén de páginas, ni `data/cache`.

| Queda publicado | Dirección |
|---|---|
| El globo y la búsqueda, sobre las 345 comunas precargadas | `/` |
| Métricas, cómo se calcula el índice y salud de los datos | `/metricas`, `/indice`, `/salud-datos` |
| Documentación de la API (Swagger) | `/api/docs` |
| API por comuna y recurso | `/v1/comunas/{comuna}/{recurso}` |
| Servidor MCP, con 31 herramientas | `/mcp` |

| No funciona en el sitio público | Por qué |
|---|---|
| La búsqueda web de Mistral | Es pagada. La explicación «En simple» sí se puede encender, con tope diario: ver «La IA en el sitio público» |
| La voz: AnIA y el botón «Escuchar», salvo que se enciendan | Usa ElevenLabs, que es pagado. Se pueden encender, con topes diarios: ver «La voz en el sitio público» |
| Las noticias de los diarios, salvo que se enciendan | Se leen con Firecrawl, que es pagado. Se pueden encender solas, con tope diario: ver «Noticias en el sitio público» |
| Mensajes y reportes de vecinos | Sería escritura anónima sin moderación |
| El almacén: `/v1/almacen/*`, el expediente del SEIA en la ficha del mapa y los monitores | El texto guardado puede nombrar personas |
| El agente investigador (`encargo`) | Gasta en un modelo en cada corrida |

Cada una de estas funciones responde con un aviso claro en vez de fallar. Por ejemplo, la ficha del mapa dice «El detalle de los expedientes no se consulta en el sitio público».

## Modo público: sin gasto

La imagen de Docker trae `ZONA_PUBLICO=1` (`hif/zona/publico.py`). Con el modo encendido:

- **Solo las comunas precargadas.** Son 345: todas las del país menos Antártica. Se responde sobre una de ellas o sobre un punto a menos de 25 km. Si se pide otro lugar, la app ofrece elegir una comuna precargada.
- **Cero gasto en servicios pagados**, aunque las llaves estén en el entorno: no se usa la IA, Firecrawl, ElevenLabs ni el modelo del agente. La ficha sale completa, con fuentes, pero sin la explicación «En simple» y sin voz. La IA, las noticias y la voz se pueden encender una por una, cada una con su tope diario (ver abajo).
- **No se guardan mensajes ni reportes de vecinos.**
- **Los titulares que son personas naturales salen como «titular persona natural»**, también en `/v1` y en `/mcp`. Solo en Calbuco hay más de 200. Se usa el mismo criterio que SNIFA (`hif.lentes.snifa.titular`).
- **Tope de consultas por IP cada 10 minutos** (`ZONA_TOPE_IP`: 20 por defecto; `scripts/publicar.sh` lo deja en 60). Así no se sobrecargan los servicios públicos que se consultan en vivo, como OpenStreetMap, GeoIDE o INE. Las consultas de «Tu cuadra» van en una cuenta aparte, con un tope cuatro veces mayor. El MCP tiene el suyo: 300 peticiones por IP cada hora (`MCP_TOPE_IP_HORA`).

- **Llaves para agentes** (`hif/llaves.py`, opcional). Con `API_LLAVES=exigir`, `/v1` y `/mcp` piden una llave y cada llave tiene su tope diario; quien trae llave no pasa por los topes por IP. En Render gratis el disco no dura: las llaves van en la variable `API_LLAVES_FIJAS` (`python scripts/llaves.py fijas`). Ver `docs/API-Y-AGENTE.md`, sección 8.

Sin `ZONA_PUBLICO`, la app funciona igual que en la demo local.

### La IA en el sitio público (opcional)

Con `ZONA_PUBLICO_IA=1` y una llave de IA (`GOOGLE_API_KEY`, o `MISTRAL_API_KEY` si la cuenta tiene plan), el reporte trae la explicación «En simple» y la IA entiende la pregunta (tipo, lugar, perfil). Sin ella, cerca de la mitad de las preguntas salían «sin respuesta» y la gente pedía «aprender a responder» lo que la ficha ya tenía (9-dic-2026).

- **Quién redacta:** Mistral si su cuenta tiene plan; si no, Gemini 2.5 Flash, y si Gemini está saturado (503), Gemini 3.5 Flash (`hif/zona/llm.py`). Las reglas no cambian: cada cifra y cada cita se comprueban contra las fuentes.
- **Tope:** `ZONA_IA_LLAMADAS_DIA` (300 por defecto). Una pregunta usa 2 o 3 llamadas. Al llegar al tope, la ficha sale sin explicación hasta el día siguiente y `/api/salud` dice `"ia": false`.
- **La búsqueda web de Mistral sigue apagada:** las noticias las trae Firecrawl.
- **Privacidad:** la pregunta y la ficha van a Google o a Mistral (`docs/PRIVACIDAD.md`).

### Noticias en el sitio público (opcional)

Con `ZONA_PUBLICO_NOTICIAS=1` y `FIRECRAWL_API_KEY`, el reporte muestra los titulares de los diarios sobre lo preguntado y sobre la comuna, marcados «no es dato oficial». Mistral, ElevenLabs y el resto de Firecrawl siguen apagados.

- **Gasto:** cada búsqueda cuesta 2 créditos de Firecrawl, y una pregunta hace de 3 a 6 búsquedas: 6 a 12 créditos. Si no hay una respuesta escrita, además lee hasta 2 noticias para sacar la frase que responde (5 créditos cada una). Lo repetido en una hora no se vuelve a cobrar.
- **Límite por minuto:** el plan actual de Firecrawl permite unas 10 búsquedas por minuto. Si se pasa, la app espera lo que indica Firecrawl (hasta 25 s) y reintenta una vez.
- **Tope:** `ZONA_NOTICIAS_TOPE_DIA` fija cuántos créditos se pueden gastar al día (200 por defecto, unas 20 a 30 preguntas nuevas). Al llegar al tope, el reporte sale sin noticias hasta el día siguiente.
- `/api/salud` dice `"noticias": true` cuando están encendidas y queda cupo.

### La voz en el sitio público (opcional)

Con `ZONA_PUBLICO_VOZ=1`, `ELEVENLABS_API_KEY`, `ELEVENLABS_AGENT_ID` y `ELEVENLABS_VOICE_ID`, la portada pasa a ser la conversación con AnIA (por texto, o por voz con el micrófono) y el reporte muestra «Escuchar».

- **Topes:** `ZONA_VOZ_SESIONES_DIA` (40 conversaciones al día) y `ZONA_VOZ_CARACTERES_DIA` (3.000 caracteres de «Escuchar» al día), además del tope por IP. Al agotarse, `/api/salud` dice `"voz": false` o `"narrar": false`, la portada vuelve a la caja de búsqueda y todo lo demás sigue funcionando.
- **En el sitio público el reporte no se lee solo** (`"narrar_solo": false`): «Escuchar» suena cuando la persona lo toca. Fuera del sitio público, el reporte se lee al terminar, como antes.
- **El plan gratis de ElevenLabs trae 10.000 créditos al mes**, entre la conversación y la lectura, y en un sitio abierto se acaban rápido (el 9-dic-2026 se agotaron en minutos). La app pregunta el saldo a ElevenLabs cada 10 minutos: con menos de 200 créditos apaga la voz sola, la portada vuelve a la caja de búsqueda, y la voz regresa cuando el cupo se renueva o se pasa a un plan pagado. `python scripts/check.py` dice cuántos créditos quedan.

### Lo que la gente anota

El botón «Pedir que aprendamos a responderlo» aparece en el reporte cuando no hay una respuesta escrita a la pregunta, y después de un «No» en «¿Te sirvió?». Cada pedido queda en las sugerencias del equipo (`MEJORAS_ARCHIVO`) con la pregunta, el lugar y el id de la consulta en la bitácora (`CONSULTAS_DB`), que guarda la traza completa.

En el servidor, esos dos archivos tienen que vivir fuera del contenedor, o se pierden con cada versión nueva. `scripts/servidor/actualizar.sh` los deja en `/var/lib/barrioscopio`. Para leerlos, se bajan del servidor y:

```bash
MEJORAS_ARCHIVO=mejoras.jsonl uv run python scripts/ver_mejoras.py --pendientes docs/PENDIENTES.md
CONSULTAS_DB=consultas.sqlite uv run python scripts/consultas.py ver <id> --traza
```

### La copia en Supabase (opcional)

Con `SUPABASE_URL` y `SUPABASE_SECRET_KEY`, cada consulta, cada «¿Te sirvió?» y cada pedido «aprender a responder» se copian además a Supabase, en segundo plano (`hif/services/supabase.py`). Si Supabase falla, la app sigue igual. Así el equipo los ve en el panel de Supabase, sin bajar archivos del servidor:

- `preguntas_pendientes`: lo que la gente pidió que aprendamos a responder, lo más pedido primero, con las consultas para ver su traza.
- `consultas_por_dia`: cuántas consultas, cuántas respondidas, desde la prensa o sin respuesta.
- Las tablas `consultas`, `valoraciones` y `mejoras`.

Para prepararlo, una vez: en el proyecto de Supabase, **SQL Editor**, pegar y correr [`supabase/migraciones/0001_barrioscopio.sql`](../supabase/migraciones/0001_barrioscopio.sql). Las tablas quedan con RLS y sin políticas: solo la llave secreta las lee. `python scripts/check.py` dice si están las tablas y cuántas filas tienen. La llave secreta va solo en el servidor, nunca en el navegador ni en el repo.

## Paso a paso

### 0. Quién conecta el repo

El repo es de la cuenta personal de DiegoPyLL. Render y Vercel se conectan a GitHub con una aplicación que solo puede instalar el dueño de la cuenta: con permiso de escritura no basta. Hay dos caminos:

- **Diego crea los dos servicios** (pasos 1 y 2) con su cuenta de GitHub. Es lo más simple.
- **Otra persona despliega desde un fork** del repo en su propia cuenta. En ese caso, el fork hay que mantenerlo al día con `main`.

### 1. API en Render

1. Crea una cuenta en [render.com](https://render.com) y conecta GitHub.
2. Elige **New ▶ Blueprint** y selecciona este repo. Render lee `render.yaml` y crea el servicio `lo-que-viene-api`, con plan Starter (512 MB, medio CPU, USD 7 al mes).
3. Opcional: en **Environment**, agrega `CESIUM_ION_TOKEN` para el globo 3D. Sin ese token, el globo usa OpenStreetMap.
4. Espera a que termine el build. No es inmediato, porque copia los 485 MB de `data/lentes`.

Si Render le asigna otra URL al servicio, porque el nombre ya estaba ocupado, cópiala en las tres reglas de `dashboard/vercel.json`.

Para una prueba sin pagar, cambia `plan: starter` por `plan: free` en `render.yaml`. El plan gratis también tiene 512 MB, pero se duerme cuando pasa un rato sin visitas y la primera consulta después de eso tarda en responder.

### 2. Globo en Vercel

1. Crea una cuenta en [vercel.com](https://vercel.com) y elige **Add New ▶ Project** con este repo.
2. En **Root Directory**, elige `dashboard`. Vercel lee `dashboard/vercel.json`, que define el build con pnpm, la salida en `dist` y los reenvíos a la API.
3. Haz clic en **Deploy**. El sitio queda en `https://<proyecto>.vercel.app`.

El plan Hobby de Vercel es gratis, pero solo para uso no comercial. Si el sitio se usa con fines comerciales, corresponde el plan Pro.

### 3. Comprobar que quedó bien

Primero la API sola, en la dirección de Render:

| Abre | Debe responder |
|---|---|
| `/api/salud` | `"publico": true`, `"ia": false`, `"firecrawl": false` y 345 comunas en `precargas` |
| `/api/docs` | La página de Swagger |
| `/v1/comunas/calbuco/proyectos` | La lista de proyectos de Calbuco |
| `/v1/almacen/buscar?q=agua` | Error 403: «El almacén de páginas no se consulta en el sitio público» |

Después el sitio completo, en la dirección de Vercel:

1. Abre el globo, busca «Ñuñoa» y espera a que la ficha llegue hasta el final. Es la consulta más pesada: unos 5 MB de respuesta. En un computador de escritorio tarda cerca de 30 segundos la primera vez; en el servidor puede tardar más.
2. Abre `/metricas`, `/indice` y `/salud-datos`.
3. Abre `/api/docs` y ejecuta una ruta de `/v1` con «Try it out».
4. Conecta el MCP desde un cliente: `claude mcp add --transport http lo-que-viene https://<dominio>/mcp`. Debe listar 31 herramientas.

Los reenvíos de `/v1` y `/mcp` en `vercel.json` son nuevos y todavía no se han probado en Vercel. Si el punto 3 o el 4 falla en la dirección de Vercel pero funciona en la de Render, el problema está en esos reenvíos; mientras tanto, se puede usar la dirección de Render para la API y el MCP.

### 4. Dominio

1. Compra el dominio. Un `.cl` se compra en [NIC Chile](https://www.nic.cl); otros dominios, en Vercel o en cualquier registrador.
2. En Vercel, entra a **Project ▶ Settings ▶ Domains**, agrega el dominio y sigue las instrucciones de DNS. En NIC Chile, apunta los registros que indique Vercel. HTTPS queda activo solo.
3. Si usas `CESIUM_ION_TOKEN` o una llave de Google Maps para el navegador, restringe el token o la llave a tu dominio en la consola del servicio.

## Cada cambio en `main` se publica solo

Una vez conectados, Render y Vercel vuelven a publicar con cada push a `main`. El equipo sube directo a `main` varias veces al día, así que conviene decidir esto antes de abrir el sitio:

- Dejarlo así: lo que entra a `main` queda en internet en pocos minutos, pase o no las pruebas.
- En Render, **Settings ▶ Auto-Deploy** permite esperar a que pase el CI o apagarlo y publicar a mano con **Manual Deploy**. En Vercel, el «Ignored Build Step» de **Settings ▶ Git** sirve para lo mismo.

Para volver atrás, las dos plataformas guardan las versiones anteriores: en Render, **Deploys ▶ Rollback**; en Vercel, **Deployments ▶ Promote to Production** sobre la versión buena.

## Memoria: cabe en 512 MB, con poco margen

Medido el 8 de diciembre de 2026 con la imagen de Docker, en un contenedor con los límites del plan Starter (512 MB y medio CPU), las 345 comunas, modo público y sin llaves. Las cifras son las de `scripts/probar_imagen.py`, en tres corridas en un equipo con Windows y una en GitHub Actions.

| Momento | Memoria |
|---|---|
| Recién partida | 116 a 121 MB |
| Después de una pregunta completa | 164 a 182 MB |
| Con 8 preguntas a la vez | 385 a 482 MB (máximo 492 MB) |

En ninguna corrida el contenedor se quedó sin memoria, pero con 8 preguntas simultáneas llegó a 20 MB del tope. El plan Starter alcanza para un uso tranquilo: unas pocas personas a la vez. Si se espera más gente, por ejemplo al mostrar el sitio en un evento, o si Render reinicia el servicio por memoria, el plan siguiente es Standard (2 GB, 1 CPU, USD 25 al mes): se cambia `plan: starter` por `plan: standard` en `render.yaml`.

Con medio CPU, las respuestas tardan más que en un computador de escritorio: una pregunta sola tarda de 7 a 9 segundos, y con 8 a la vez cada una tarda hasta 80 segundos.

## Llaves

En modo público **no hace falta ninguna llave pagada**, y lo recomendable es no cargar ninguna en Render: sin llaves, el gasto es cero aunque algo falle en el modo público. La única útil es `CESIUM_ION_TOKEN`, que es opcional. Las llaves se cargan en el panel de Render; no van en el repo ni en el chat.

## Antes de abrir el sitio a personas reales

- **`data/nacional` no está en el repo.** Sin esa carpeta, las celdas nacionales (colegios, salud, Carabineros, emisiones RETC, Censo por comuna) salen como «sin dato» y la IA no puede decir si alcanzan los servicios. **Antes de `scripts/publicar.sh api`, genérala** con `uv run python scripts/precargar_nacional.py todo` (unos 5 minutos; si Overpass está saturado, `pistas` falla y se repite sola después): la imagen de Docker la copia al construir.
- **Privacidad:** `docs/PRIVACIDAD.md` pide una revisión legal antes de usar la app con personas reales. El modo público reduce las transferencias de datos, porque no envía nada a Mistral, ElevenLabs ni Firecrawl. Las direcciones que se buscan siguen yendo a OpenStreetMap; con `ZONA_PUBLICO_IA=1`, la pregunta va también a la IA.
- **El almacén se queda en el equipo local** (`data/almacen.sqlite`). Pasarlo a una base de datos en la nube es un trabajo aparte y no es parte de este despliegue.

## Probar en local

### La imagen de Docker, como la correría Render

```bash
python scripts/probar_imagen.py
```

Construye la imagen y la arranca con 512 MB, medio CPU y `PORT=10000`, como Render. Después revisa que la API responda en modo público, que lo que no corre en el sitio avise en vez de fallar, que una pregunta llegue hasta el final y que ocho preguntas a la vez no dejen el contenedor sin memoria. Al final dice «La imagen funciona» o la lista de fallas. Si el puerto 8765 está ocupado, agrega `--puerto 8799`; para no volver a construir, `--sin-construir`.

GitHub corre la misma prueba (`.github/workflows/imagen.yml`) cada vez que cambian el `Dockerfile`, las dependencias, `hif/` o `prompts/`. Así se sabe antes de publicar si la imagen sigue funcionando.

En Windows, Docker Desktop necesita WSL 2 y la virtualización activa. Para instalar los dos hacen falta permisos de administrador y reiniciar el equipo una vez.

### La imagen a mano

```bash
docker build -t lo-que-viene-api .
docker run -p 8765:8765 lo-que-viene-api
curl localhost:8765/api/salud
```

### Sin Docker

```bash
ZONA_PUBLICO=1 python -m hif.zona.api --host 0.0.0.0 --port 8765
```

### El globo, como lo construye Vercel

Desde `dashboard/`:

```bash
pnpm build
pnpm exec vite preview
```
