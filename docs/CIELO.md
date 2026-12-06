# Capa Cielo (#39): Sentinel-2 antes y después

Capa **extra** de [Lo que viene](../ideas/04-lo-que-viene.md), tomada de la idea de Jorge. Se hace **solo si el núcleo de los tres casos funciona** y no puede quitarle tiempo. Depende de #34 (Ciudad), #35 (Industria) y #36 (Mar).

Todo lo que entrega es **inferencia satelital, indicativa** (certeza ≈). Nunca se presenta como dato oficial ni como prueba de incumplimiento.

## Qué hay hecho

| Pieza | Dónde | Estado |
|---|---|---|
| Índice de cambio dentro de un polígono (brillo o NDVI, % de píxeles que cambian) | `hif/lentes/cielo.py` | ✔ Python puro, probado con rejillas sintéticas |
| Herramienta `imagen_satelital(proyecto)` y su definición para Claude/MCP (`cielo.HERRAMIENTA`) | `hif/lentes/cielo.py` | ✔ Lista; **falta conectarla** al agente de las lentes cuando exista |
| Script que lee los GeoTIFF y escribe `resultado.json` | `scripts/preparar_cielo.py` | ✔ Probado con GeoTIFF sintéticos |
| Un `sitio.json` por lugar | `data/lentes/{estacion-central,mejillones,calbuco}/cielo/` | ⏳ Los tres **pendientes**: sin proyecto ni polígono |
| Tests | `tests/test_cielo.py` | ✔ 11 tests |

`imagen_satelital` busca por id SEIA, nombre del proyecto, lugar o lente, y responde con tres estados: `listo` (imágenes, índice, frase para el chat y advertencias), `pendiente` o `sin_sitio`. Los tres llevan `tipo_dato = "inferencia satelital, indicativa"`. En los dos últimos el chat debe decir que **no hay imagen**, no que no hubo cambios.

## Los tres sitios: qué está definido y qué no

No se inventó ninguna coordenada. Revisé las ramas de las lentes (`feat/lente-mejillones`, `feat/lente-calbuco-datos`, `feat/areas-protegidas`):

| Lente | Lugar | Polígono disponible | Problema |
|---|---|---|---|
| Ciudad (#34) | Estación Central | Ninguno: no hay datos de la lente Ciudad en ninguna rama | Falta elegir el paño y sacar su polígono (predio o manzana) de una fuente citable |
| Industria (#35) | Mejillones | Ninguno: `proyectos.geojson` solo trae **puntos** (SEIA/SMA) | `relaves.json` tiene un solo depósito en la comuna (Michilla, **inactivo**, un punto): no sirve para ver una ampliación |
| Mar (#36) | Calbuco | ✔ Polígonos de **solicitudes** de concesión (`solicitudes_acuicultura.geojson`); las concesiones otorgadas están en la capa `SRMPUB_ACUICULTURA/MapServer/1` de SUBPESCA | Falta elegir el sector |

## Lo que no es viable tal como lo pide el issue

- **Proyectos en calificación no se ven desde el satélite.** Los proyectos que muestra la demo de Mejillones como «lo que viene» (El Abra, NorQuim, Mantos Blancos) todavía no existen en el terreno, así que no hay un «después» que mirar. Cielo sirve para proyectos **aprobados y construidos en los últimos 1 a 3 años**. Hay que elegir otro proyecto, no el protagonista de la demo.
- **Mar es el sitio más débil.** Una balsa jaula mide de 30 a 50 m, es decir de 3 a 5 píxeles. Se ve un módulo completo, pero no el detalle. El NDVI no sirve en el agua. El brillo del infrarrojo (B08) distingue las balsas del agua oscura, pero cambia con el oleaje, el reflejo del sol y las floraciones algales. Además, Los Lagos tiene mucha nube y encontrar dos fechas despejadas puede costar.
- **Polígonos.** Mejillones y Estación Central no tienen área de proyecto. Dibujar el polígono a ojo en el Browser es rápido, pero entonces la certeza baja y hay que decirlo (`origen_poligono`: «dibujado sobre la imagen»).
- **Tiempo.** Con el polígono listo, cada sitio toma unos 30 a 45 minutos a mano. **Decidido (Jorge, 2026-12-05): un solo sitio**, el que muestre el cambio más claro (probablemente un paño en Estación Central o una planta o puerto construido en Mejillones), y dejar los otros dos como `pendiente`.

## Cómo conseguir las imágenes (para que Jorge decida)

No creé cuentas ni descargué imágenes.

| Vía | Cuenta | Costo | Tiempo para 1 sitio | A favor | En contra |
|---|---|---|---|---|---|
| **1. Copernicus Browser, a mano** (recomendada) | Sí: cuenta gratis de Copernicus Data Space, con correo; toma minutos | Gratis | 20 a 30 min | Se ven las nubes antes de elegir la fecha; exporta el PNG en color natural y el GeoTIFF de bandas desde la misma pantalla; no hay que escribir código | Es manual; hay que exportar las dos fechas con el mismo recuadro |
| 2. API de Sentinel Hub en Copernicus Data Space (Process API) | Sí: la misma cuenta más un cliente OAuth | Gratis hasta 10.000 unidades de proceso y 10.000 solicitudes al mes; un sitio pequeño gasta muy poco | 1 a 2 h la primera vez (evalscript, autenticación) | Repetible | No vale la pena para tres sitios fijos |
| 3. Earth Search de Element 84 (STAC, archivos COG en AWS) | **No** | Gratis | 1 a 2 h la primera vez (pystac-client y rasterio) | Sin cuenta: sirve de respaldo si falla el registro | Las nubes se eligen solo por metadatos; hay más código |

**Decidido (Jorge, 2026-12-05):** vía 1, Copernicus Browser a mano. Si el registro falla el día del evento, se usa la vía 3.

## Checklist del día del evento (por sitio)

Empezar solo cuando el núcleo de los casos funcione.

**Antes (una vez)**
- [ ] Jorge crea la cuenta gratis de Copernicus Data Space (vía 1, ya aprobada).
- [ ] Elegir **el único sitio** de la demo con quien lleva esa lente; los otros dos quedan como `pendiente`.

**Por sitio**
1. [ ] **Elegir el proyecto** junto con quien lleva la lente (#34, #35 o #36). Debe estar aprobado y construido en los últimos 1 a 3 años. Anotar su id SEIA y su nombre en `sitio.json` → `proyecto`.
2. [ ] **Polígono.** Usar una fuente citable (concesión SUBPESCA, predio, área del expediente SEIA). Guardarlo como GeoJSON en lon/lat (WGS84) en `sitio.json` → `poligono`, y escribir de dónde salió en `origen_poligono`. Si se dibujó a mano, decirlo ahí.
3. [ ] **Copernicus Browser** (https://browser.dataspace.copernicus.eu): colección Sentinel-2 **L2A**, filtro de nubes al 10% o menos, rango de fechas.
4. [ ] **Fecha «antes»**: anterior al inicio de la obra. **Fecha «después»**: la más reciente que esté despejada. Comprobar con la vista en color natural que no haya nubes **dentro del polígono**. En Mejillones, ojo con la camanchaca. En Calbuco, buscar marea y viento parecidos en las dos fechas.
5. [ ] Dibujar un **recuadro un poco mayor que el polígono** y usar **el mismo recuadro** para las dos fechas.
6. [ ] Descargar el **PNG en color natural** de cada fecha → `antes.png` y `despues.png`.
7. [ ] Descargar el **GeoTIFF analítico** de cada fecha: bandas **B02, B03, B04 y B08**, en este orden, CRS **WGS84 (EPSG:4326)**, resolución de 10 m → `antes.tif` y `despues.tif`. Si viene en 16 bits, `factor_escala` = 10000. Si viene en float de 32 bits con valores de 0 a 1, `factor_escala` = 1.
8. [ ] Completar en `sitio.json`: `fecha`, `escena` (id del producto) y `nubes_pct` de cada fecha, y el índice:
   - Ciudad y desierto: `brillo` con `["B02","B03","B04"]`.
   - Mar: `brillo` con `["B08"]`.
   - Con vegetación (raro en estos tres sitios): `ndvi` con `["B08","B04"]`.
9. [ ] Calcular: `uv run --with rasterio python scripts/preparar_cielo.py <lugar>`. Revisar que `pixeles_validos` sea 25 o más y que la frase tenga sentido al mirar los dos PNG.
10. [ ] Poner `"estado": "listo"` y probar `imagen_satelital("<lugar>")`.
11. [ ] Commit de `sitio.json`, `resultado.json` y los PNG. **No** subir los `.tif`: son pesados y se regeneran.

## Por conectar (otros issues)

- Registrar `cielo.HERRAMIENTA` y `cielo.imagen_satelital` en el agente de las lentes y en el servidor MCP, junto a `buscar_proyectos` e `indicadores`.
- En el chatbot: mostrar `antes.imagen` y `despues.imagen` lado a lado con la etiqueta «Inferencia satelital, indicativa», separada de los datos oficiales (✔) y de los reportes de vecinos.
