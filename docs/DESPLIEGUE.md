# Desplegar «Lo que viene» en internet

Hay dos piezas:

| Pieza | Dónde | Archivo |
|---|---|---|
| El globo (`dashboard/`, React + Vite) | **Vercel** | `dashboard/vercel.json` |
| La API (`hif/zona/api.py`, Python) | **Render** (u otro servicio con Docker) | `Dockerfile`, `render.yaml` |

Vercel sirve el globo y reenvía `/api/*` a la API en Render. El frontend no cambia: sigue llamando a `/api`.

La API no va en Vercel por tres razones. Sus funciones tienen un tope de unos 250 MB y solo `data/lentes` pesa 179 MB. Además cortan las consultas largas. Y no mantienen la memoria entre llamadas, que la API usa como caché.

## Modo público: sin gasto

La imagen de Docker trae `ZONA_PUBLICO=1` (`hif/zona/publico.py`). Con el modo encendido:

- **Solo las 52 comunas precargadas.** Se responde sobre las 16 capitales regionales, el Gran Santiago, Mejillones, Calbuco y Colina, o sobre un punto a menos de 25 km de una de ellas. Si se pide otro lugar, la app ofrece elegir una comuna precargada.
- **Cero gasto en servicios pagados**, aunque las llaves estén en el entorno: no se usa Mistral, Firecrawl ni ElevenLabs. La ficha sale completa, con fuentes, pero sin la explicación «En simple» y sin voz.
- **No se guardan mensajes ni reportes de vecinos**, para evitar escritura anónima sin moderación en un sitio abierto.
- **Los titulares que son personas naturales salen como «titular persona natural».** Solo en Calbuco hay más de 200. Se usa el mismo criterio que SNIFA (`hif.lentes.snifa.titular`).
- **Tope de 20 consultas por IP cada 10 minutos** (`ZONA_TOPE_IP`). Así no se sobrecargan los servicios públicos que se consultan en vivo, como OpenStreetMap, GeoIDE o INE.

Sin `ZONA_PUBLICO`, la app funciona igual que en la demo local.

## Paso a paso

### 1. API en Render

1. Crea una cuenta en [render.com](https://render.com) y conecta GitHub.
2. Elige **New ▶ Blueprint** y selecciona este repo. Render lee `render.yaml` y crea el servicio `lo-que-viene-api`, con plan Starter (512 MB, unos USD 7 al mes).
3. Opcional: en **Environment**, agrega `CESIUM_ION_TOKEN` para el globo 3D. Sin ese token, el globo usa OpenStreetMap.
4. Espera a que termine el build. Para probar, abre `https://lo-que-viene-api.onrender.com/api/salud`: debe responder `"publico": true` y `"ia": false`.

Si Render le asigna otra URL al servicio, porque el nombre ya estaba ocupado, cópiala en `dashboard/vercel.json`.

### 2. Globo en Vercel

1. Crea una cuenta en [vercel.com](https://vercel.com) y elige **Add New ▶ Project** con este repo.
2. En **Root Directory**, elige `dashboard`. Vercel lee `dashboard/vercel.json`, que define el build con pnpm, la salida en `dist` y el reenvío de `/api`.
3. Haz clic en **Deploy**. El sitio queda en `https://<proyecto>.vercel.app`, y la página de métricas en `/metricas`.

El plan Hobby de Vercel es gratis, pero solo para uso no comercial. Si el sitio se usa con fines comerciales, corresponde el plan Pro.

### 3. Dominio

1. Compra el dominio. Un `.cl` se compra en [NIC Chile](https://www.nic.cl); otros dominios, en Vercel o en cualquier registrador.
2. En Vercel, entra a **Project ▶ Settings ▶ Domains**, agrega el dominio y sigue las instrucciones de DNS. En NIC Chile, apunta los registros que indique Vercel. HTTPS queda activo solo.
3. Si usas `CESIUM_ION_TOKEN` o una llave de Google Maps para el navegador, restringe el token o la llave a tu dominio en la consola del servicio.

## Llaves

En modo público **no hace falta ninguna llave pagada**. La única útil es `CESIUM_ION_TOKEN`, que es opcional. Las llaves se cargan en el panel de Render; no van en el repo ni en el chat.

## Antes de abrir el sitio a personas reales

- **`data/nacional` no está en el repo.** Sin esa carpeta, las celdas nacionales (escuelas, emisiones RETC) salen como «sin dato». Para incluirlas, genera la carpeta con `scripts/precargar_nacional.py` y súbela al servidor: en Render, con un disco persistente, o versionándola si no trae datos personales.
- **Privacidad:** `docs/PRIVACIDAD.md` pide una revisión legal antes de usar la app con personas reales. El modo público reduce las transferencias de datos, porque no envía nada a Mistral, ElevenLabs ni Firecrawl. Las direcciones que se buscan siguen yendo a OpenStreetMap.

## Probar la imagen en local

```bash
docker build -t lo-que-viene-api .
docker run -p 8765:8765 lo-que-viene-api
curl localhost:8765/api/salud
```

Sin Docker:

```bash
ZONA_PUBLICO=1 python -m hif.zona.api --host 0.0.0.0 --port 8765
```
