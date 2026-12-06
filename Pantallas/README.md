# Pantallas del globo «¿Qué pasa en tu zona?»

Capturas de cada funcionalidad del globo, tal como está en `main` el 6 de diciembre de 2026 (después de los PR #140 y #141). Sirven para el jurado y para el video de respaldo.

- **Escritorio:** 1440 × 900. **Celular:** 390 × 844. 28 imágenes PNG de 256 colores, unos 5 MB en total.
- **Sin llaves:** las capturas se hicieron sin `MISTRAL_API_KEY`, sin ElevenLabs y sin llaves de mapas. El mapa base es OpenStreetMap. Lo que necesita una llave se marca como **requiere llave**.
- **Cómo se abre cada pantalla:** con la app levantada (`cd dashboard && npx pnpm dev`, ver el [README](../README.md)), en `http://localhost:5173/`. Un enlace con `?lugar=…&pregunta=…` corre la consulta sin pasar por la portada.

## Portada

![Portada en escritorio](01-portada-escritorio.png)
**01 · Portada (escritorio).** La pregunta «¿Qué pasa en tu zona?», el lugar opcional, «¿Quién pregunta?» y un ejemplo por zona precargada, sobre el globo. Se llega abriendo la app.

![Portada en el celular](02-portada-celular.png)
**02 · Portada (celular).** La misma portada en una pantalla angosta.

> **AnIA (requiere llave):** con `ELEVENLABS_API_KEY` y `ELEVENLABS_AGENT_ID`, la portada es una conversación con AnIA, por texto o voz. Sin esas llaves, la portada busca directo, como en estas capturas.

## Una investigación: Mejillones (lente Industria)

![Investigando](03-investigando.png)
**03 · Investigando.** Los 4 pasos aparecen a la derecha mientras se revisan las fuentes en vivo. Se llega escribiendo la pregunta y «Mejillones» en la portada y tocando la flecha.

![Resultado y pluma](04-resultado-y-pluma.png)
**04 · Resultado y pluma simulada.** El reporte corto (pregunta, cifras clave, qué puedes hacer) y, sobre el globo, las chimeneas fiscalizadas con la pluma simulada (≈) según el viento de Open-Meteo y las estaciones SINCA (✔).

![Fuentes revisadas](05-fuentes-revisadas.png)
**05 · Fuentes revisadas.** Al tocar «Revisamos N fuentes…» se abren los pasos: cada fuente con su estado (con datos o sin datos) y su tiempo.

![Escenario en trámite y borrador](06-escenario-y-borrador.png)
**06 · Escenario «+ en trámite» y borrador.** El control de abajo cambia la pluma entre hoy, con lo aprobado y con lo que está en trámite; la barra mueve la hora del viento. A la derecha, «Ver borrador» abrió la observación para el SEIA, lista para copiar.

![Capas encendidas](07-capas-encendidas.png)
**07 · Panel de capas.** «Capas», arriba a la izquierda, con salud (MINSAL), cobertura móvil 4G y 5G (SUBTEL), comisarías y cuarteles, plazas y parques, y luz nocturna (VIIRS) encendidas. Cada capa muestra su fuente, su fecha y su certeza.

![Comparar comunas](08-comparar-comunas.png)
**08 · Comparar comunas.** «Comunas» pinta las comunas según un indicador (aquí, seguridad), en percentil frente a las 346 comunas del país. Lista las 4 mejores y las 4 peores de la región.

![En simple](09-en-simple-requiere-llave.png)
**09 · En simple (requiere llave).** Con «Ver todo el detalle» aparece «En simple». Sin `MISTRAL_API_KEY` dice que la explicación no está disponible ahora y remite a la ficha. Captura con el PR #139.

![Calidad de vida](10-calidad-de-vida.png)
**10 · Calidad de vida.** El pliegue «Calidad de vida»: aire, agua, verde, servicios, trabajo, fiscalización y riesgos, cada uno con su fuente y su certeza. «Sin dato» no quiere decir «no hay».

![Escenarios](11-escenarios-hoy-aprobado-en-tramite.png)
**11 · Tablero de escenarios.** La tabla de indicadores hoy, con lo aprobado y con lo que está en trámite, contra su estándar.

![Proyectos cerca](12-proyectos-cerca.png)
**12 · Proyectos cerca.** Los proyectos del SEIA de la zona con su estado. Cada uno se puede marcar en el globo.

![Promesa vs. historial](13-promesa-vs-historial.png)
**13 · Lo que prometieron.** Lo que cada empresa prometió en su RCA frente a lo que la SMA le fiscalizó y sancionó, con el enlace al expediente.

![Ficha completa](14-ficha-completa.png)
**14 · Ficha completa.** Todos los datos de la consulta, cada uno con su fuente, su fecha, su organismo responsable y su certeza (✔ ≈ ?).

![Toma acción](15-toma-accion.png)
**15 · Toma acción.** Al final del informe: los pasos ordenados, cada uno con por qué, dónde y cómo, el plazo legal y qué hacer si no responden.

![Carta lista](16-carta-lista.png)
**16 · La carta lista.** La carta de cada paso. Los datos personales se escriben en la pantalla y no salen del navegador. Se puede copiar, abrir en el correo o descargar en PDF.

![Mis trámites](17-mis-tramites.png)
**17 · Mis trámites.** «Ya lo envié» y luego «Anotar» suman el trámite a «Mis trámites», que cuenta los días hábiles que quedan. Se guarda solo en el navegador.

![Compartir y mensaje a los vecinos](18-compartir-y-mensaje-a-vecinos.png)
**18 · Compartir y mensaje a los vecinos.** Compartir el reporte (enlace, WhatsApp o correo) y dejar un mensaje anónimo en el mapa, marcado como no verificado. En la captura no se publicó nada.

![Varios lugares](19-varios-lugares.png)
**19 · Varios lugares a la vez.** «+ Otro lugar» corre la misma pregunta en otro lugar (aquí, Calbuco). Cada lugar tiene su pestaña con su avance. Al cambiar de lugar, «Comparar comunas» se apaga. Captura con `fix/globo-comparar-camara`.

![Reporte conjunto](20-reporte-conjunto.png)
**20 · Reporte conjunto.** Con 2 lugares listos aparece «Reporte de los 2»: los lugares lado a lado, con las mismas cifras. Sin IA, el resumen se arma solo con las cifras.

## Otras lentes y lugares

![Calbuco](21-lente-mar-calbuco.png)
**21 · Lente Mar: Calbuco.** La pregunta del pescador sobre concesiones nuevas y sanciones. Enlace: `?lugar=Calbuco&lente=mar&pregunta=…`.

![Estación Central](22-lente-ciudad-estacion-central.png)
**22 · Lente Ciudad: Estación Central.** «¿Cuánta gente nueva llega y alcanzan los servicios?». Enlace: `?lugar=Estación Central&lente=ciudad&pregunta=…`.

![Colina](23-data-centers-colina.png)
**23 · Data centers en Colina.** «¿Se va a instalar un data center cerca de mi casa y qué pasa con el agua y el ruido?». La cámara encuadra Colina, sus fuentes y la estación más cercana, a la izquierda del panel. Captura con `fix/globo-comparar-camara`.

## Celular

![Resultado en el celular](24-resultado-celular.png)
**24 · Resultado (celular).** La investigación de Mejillones en una pantalla angosta.

![Toma acción en el celular](25-toma-accion-celular.png)
**25 · Toma acción (celular).** El panel bajado hasta «Toma acción».

## Aviación, drones y minería (PR #141)

![Aéreo y drones](26-capas-aereo-y-drones.png)
**26 · Aeródromos, zonas sin drones y aerovías (DGAC).** En Calama, con la cámara alejada: el aeropuerto El Loa, su zona sin drones (DAN 151) y las aerovías punteadas. Se llega con «Capas» después de investigar Calama.

![Minería](27-capas-mineria.png)
**27 · Minería (Sernageomin).** Las instalaciones mineras, los pasivos ambientales mineros y la exploración informada al SIGEX, en la misma vista.

![Ficha de aviación y minería](28-ficha-aereo-y-mineria.png)
**28 · Ficha de aviación y minería.** Las frases citables de la ficha, por ejemplo los proyectos de exploración del SIGEX a menos de 10 km, con fuente y fecha.

## Qué quedó fuera

- **Chat «Lo que viene» y `/calle`:** el PR #140 los quitó de `main`.
- **Capa Cielo (satélite antes y después) y reportes de vecinos en el mapa:** el globo todavía no dibuja esos eventos (los ignora, ver `dashboard/src/estado.ts`). Por eso no hay captura.
- **AnIA (texto y voz) y la narración del reporte:** requieren llave de ElevenLabs.
- **«En simple» y la búsqueda web:** requieren `MISTRAL_API_KEY`. La captura 09 muestra el aviso.
- **Globo fotorrealista o satelital:** requiere `GOOGLE_MAPS_BROWSER_KEY` o `CESIUM_ION_TOKEN`. Las capturas usan OpenStreetMap.
- **Pistas de OpenStreetMap para las zonas sin drones:** Overpass respondió 502 al precargarlas. Sin pistas, cada zona sin drones es un círculo de 2 km (≈).

## Cómo volver a generarlas

El script [scripts/capturar_pantallas.mjs](../scripts/capturar_pantallas.mjs) usa Playwright sin interfaz (headless) y no agrega dependencias al repo. Usa un solo puerto: Playwright sirve el dashboard compilado desde el disco y pasa las llamadas a `/api` a la API en Python.

1. Compila el dashboard y deja `tsconfig.tsbuildinfo` como estaba:
   ```sh
   cd dashboard && npx -y pnpm@10 install --frozen-lockfile && npx -y pnpm@10 run build && cd ..
   git checkout -- dashboard/tsconfig.tsbuildinfo
   ```
2. Para las capas de aviación y minería, precarga los datos nacionales (quedan en `data/nacional/`, que no se versiona):
   ```sh
   uv run python scripts/precargar_nacional.py aerodromos aerovias pistas mineria pasivos sigex
   ```
3. Levanta la API: `uv run python -m hif.zona.api --port 8094`.
4. En otra terminal, corre el script con la ruta de un `playwright-core` ya instalado (con su Chromium):
   ```sh
   PLAYWRIGHT_CORE=/ruta/a/node_modules/playwright-core node scripts/capturar_pantallas.mjs
   ```
   `SOLO=portada,mejillones,lentes,aereo-mineria,celular` corre solo esos pasos. El script dibuja el globo con la GPU (`--use-angle=gl-egl`): la corrida completa tardó 245 s, contra 826 s sin GPU. Si el globo sale negro o en blanco, `GL=swiftshader` lo dibuja por software.
5. Comprime los PNG a 256 colores. Usa Pillow, que no es una dependencia del repo (aquí, el Python del sistema): el total bajó de 13 MB a 5 MB y el texto se sigue leyendo bien.
   ```sh
   python3 -c "from PIL import Image; import glob; [Image.open(f).convert('RGB').quantize(256, method=Image.Quantize.LIBIMAGEQUANT).save(f, optimize=True) for f in glob.glob('Pantallas/*.png')]"
   ```
6. Revisa cada imagen antes de subirla: ninguna puede mostrar llaves, tokens ni datos personales.
