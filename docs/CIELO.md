# Capa Cielo (#39): Sentinel-2 antes y después

Capa **extra** de [Lo que viene](../ideas/04-lo-que-viene.md), tomada de la idea de Jorge, con un sitio por lente. Todo lo que entrega es **inferencia satelital, indicativa** (certeza ≈). Nunca se presenta como dato oficial ni como prueba de avance o de incumplimiento.

## Decisiones (Jorge, 2026-12-05)

- **Tres sitios**, uno por lente. Reemplaza la decisión anterior de «Copernicus Browser a mano y un solo sitio».
- **Vía: Earth Search de Element 84**, un catálogo STAC sobre AWS Open Data, colección `sentinel-2-c1-l2a`, en formato COG. Se eligió por tres razones:
  - **No pide cuenta ni credenciales**, así que el jurado puede usar la herramienta por MCP.
  - **Se consulta por código** para cualquier proyecto de Chile.
  - **Lee solo la ventana del polígono** de cada COG, no la escena entera.
- Copernicus Browser es manual y no escala. Copernicus Data Space y Sentinel Hub piden cuenta y OAuth.
- **Caché en el repo:** la demo no depende de la red. `imagen_satelital` lee la caché y solo consulta en vivo si falta.

## Cómo funciona

```
sitio.json (persona)  ──►  cielo_stac.preparar  ──►  resultado.json + antes.png + despues.png  ──►  imagen_satelital
 polígono, ventanas        busca en STAC, elige        caché en data/lentes/<lugar>/cielo/          lee la caché;
 de fecha, índice          por nube en el polígono                                                   en vivo si falta
```

1. Para cada momento (antes y después), busca escenas de la ventana de fechas con menos de N% de nube en la escena entera.
2. Para las 8 escenas con menos nube, lee la banda **SCL** solo en la ventana del polígono. Calcula qué % del polígono tiene nube, sombra, cirro o falta de dato (clases 0, 1, 3, 8, 9 y 10) y se queda con la escena más despejada. Exige el mismo UTM en las dos fechas para que los píxeles calcen.
3. Pasa los valores a reflectancia con la escala y el offset que publica el STAC (×0,0001 − 0,1). Los píxeles con nube no se cuentan.
4. Calcula el índice: **brillo** (promedio de bandas) o **NDVI**. Entrega el % del polígono que sube o baja más allá del umbral y cuántas hectáreas son.
5. Escribe las miniaturas (asset `visual`), las escenas con su fecha, su % de nube y su URL STAC, la malla y los límites en WGS84 para superponerlas en el mapa.

| Pieza | Dónde |
|---|---|
| Índice y `imagen_satelital` (Python puro, sin dependencias) | `hif/lentes/cielo.py` |
| Cliente STAC y lectura por ventana (extra opcional `cielo`) | `hif/lentes/cielo_stac.py` |
| Script para preparar o refrescar la caché | `scripts/preparar_cielo.py` |
| Tests (15; el de `preparar` corre sin red con COG locales y se salta sin el extra) | `tests/test_cielo.py` |

```bash
uv sync --extra cielo
uv run python scripts/preparar_cielo.py --todos            # solo los sitios sin caché
uv run python scripts/preparar_cielo.py calbuco --forzar   # recalcular uno
```

Las dependencias (`pystac-client` y `rasterio`) van en `[project.optional-dependencies] cielo`, no en las obligatorias: el CI y el chat funcionan sin ellas leyendo la caché.

## Los tres sitios

| Lente | Sitio | Fuente | Polígono | Antes → después (nube en el polígono) | Índice | Lectura |
|---|---|---|---|---|---|---|
| Industria (#35) | **Terminal de Graneles en Complejo Portuario Mejillones**, SEIA 2131976603, RCA 0369/2017 | `proyectos.geojson` (SEIA + SMA); unidad SMA 534 con 14 fiscalizaciones entre 2016 y 2026 | **≈** recuadro de 500 × 500 m sobre el punto de la unidad SMA 534, que es todo el complejo y no el terminal | 2018-09-29 (0%) → 2025-12-21 (0%) | brillo RGB | baja en el 35% del recuadro, unas 8,7 ha |
| Mar (#36) | **8 concesiones de salmón cerca del humedal urbano Caicaén** (las de la acción de la demo, `acciones.json`) | `concesiones_acuicultura.geojson` (SUBPESCA) | **✔** polígonos oficiales de las concesiones | 2019-03-30 (0%) → 2026-01-02 (0%) | brillo del infrarrojo (nir) | sube en el 6%, unas 2,3 ha (cambio localizado): en 2026 se ven módulos de balsas que en 2019 no estaban |
| Ciudad (#34) | **Edificio Conde del Maule 4181**, SEIA 2140899836, RCA 347/2019 | `proyectos.geojson` (SEIA + SMA); unidad SMA 19716, fiscalizada en 2022 por la norma de ruido | **≈** recuadro de 200 × 200 m sobre el punto de la unidad SMA 19716 | 2018-09-16 (0%) → 2025-10-26 (0%) | brillo RGB | sube en el 35% del recuadro, unas 1,4 ha: techos claros nuevos y bloques de sombra |

**Por qué estos sitios y qué tan firmes son:**
- **Mejillones.** Se eligió un proyecto aprobado con evidencia de operación (fiscalizaciones). Los parques solares aprobados (Lince, Angamos) se verían mucho mejor, pero no tienen fiscalizaciones, así que en el repo no hay prueba de que estén construidos. El recuadro es aproximado e incluye otras instalaciones del complejo y agua de la bahía: la lectura vale como **indicio de que el sitio cambió**, no como medida del terminal.
- **Calbuco.** Todas las concesiones son anteriores a Sentinel-2. El antes y el después no muestra una obra nueva: muestra si hay balsas en el agua en cada fecha (ciclos de cultivo y descansos sanitarios). Se diría: «en enero de 2026 había balsas donde en marzo de 2019 no se veían».
- **Estación Central.** Tiene RCA de 2019 y una fiscalización de ruido en 2022, típica de una obra en curso, así que el «antes» de 2018 debería ser previo a la obra. Es el único edificio aprobado con coordenadas propias y evidencia de fiscalización. **Hallazgo para #34:** los otros edificios aprobados marcados ✔ comparten una coordenada genérica de la SMA (-33.4590774, -70.6990045; 12 unidades distintas), así que en el mapa de la lente aparecen todos en el mismo punto. Deberían ir como ≈.
- **Las dos fechas.** La colección armonizada (`c1`) parte a mediados de 2018 en los tres sitios, y en 2022 tiene un hueco. Se usó `c1` en las dos fechas para que la radiometría sea comparable, aunque el «antes» de Mejillones puede mostrar la obra ya iniciada.

## Dónde está conectada

| Dónde | Cómo | En vivo |
|---|---|---|
| Agente de zonas (`hif/zona/investigar.py`) | Si la lente tiene sitio con caché, emite el evento `cielo` después de `acciones` | No: solo caché, para no sumarle 20 s a la respuesta |
| Contrato del chatbot (`hif/zona/contrato.py`) | Campo `cielo` (o `null`), **aparte** de la ficha, las fuentes y las citas | No |
| API de zonas (`hif/zona/api.py`) | `GET /api/herramientas/imagen_satelital?zona=Calbuco` (o `?proyecto=seia:2131976603`) y `GET /api/cielo/<lugar>/{antes,despues}.png` | Sí, si falta la caché |
| Servidor MCP (`hif/servidor_mcp.py`) | Herramienta `imagen_satelital(proyecto, zona)`; la descripción obliga a presentarla como indicativa | Sí, si falta la caché |

Cada imagen trae `imagen` (ruta en el repo) y `url` (la ruta que sirve la API). La explicación con Mistral **no** recibe la capa Cielo: no se cita como dato.

## Qué falta

- **Chatbot:** dibujar `cielo.antes.url` y `cielo.despues.url` lado a lado, o sobre el mapa con `limites_imagen`, con la etiqueta «Inferencia satelital, indicativa», separada de los datos oficiales (✔) y de los reportes de vecinos.
- **Proyecto arbitrario (opcional):** `cielo_stac.preparar` ya acepta cualquier polígono. Para «cualquier proyecto de Chile» falta un sitio generado al vuelo con un recuadro ≈ alrededor del punto SEIA/SMA, con la misma advertencia que Mejillones. Cada consulta en vivo tarda de 15 a 25 s.
