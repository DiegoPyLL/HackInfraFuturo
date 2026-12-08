# Tu cuadra, edificios 3D, simulación y antes y después

Herramientas del globo para mirar **un punto exacto** y no toda la comuna. Todas usan datos abiertos, sin llave y sin gasto.

| Herramienta | Qué muestra | De dónde sale | Certeza |
|---|---|---|---|
| **Tu cuadra** | Personas, viviendas, hogares, edades y cómo van a trabajar, a menos de 300 m, 500 m o 1 km. Proyectos con evaluación ambiental, salud, Carabineros y plazas. | Manzanas del Censo 2024 (INE). Lo demás, de `data/lentes/`. | ✔ el censo y la salud · ≈ Carabineros y plazas |
| **Consultorio** | Las personas inscritas en el consultorio a cuyo territorio pertenece el punto. | Territorios operacionales de la atención primaria (MINSAL, SITS), en vivo. | ✔ |
| **Colegios** | Vacantes que ofrecieron los colegios con aporte del Estado a menos de 1 km. | Sistema de Admisión Escolar (MINEDUC), precargado en `data/comunas/sae.csv`. | ✔ |
| **Altura permitida** | La altura máxima de edificación de la zona, con su constructibilidad y densidad. | Planes reguladores en GeoIDE (MINVU), en vivo. | ✔ donde está publicada · «sin dato» donde no |
| **Edificios en 3D** | La planta de cada edificio, levantada. Se pinta por pisos, por el año en que aparece o contra lo que permite el plan. | Plantas y pisos anotados: OpenStreetMap. Altura del resto y año: Open Buildings 2.5D Temporal de Google Research. | ≈ |
| **¿Y si aquí se levanta un edificio?** | Sombra el 21 de junio, a cuánta gente le quita sol, cuánta gente llegaría, cómo se movería, plazas por persona, cuánto crece la lista del consultorio, vacantes de colegios y si supera la altura permitida. | Lo que escribe la persona + las fuentes de arriba + posición del sol (NOAA). | ≈ simulación |
| **¿Qué significa y qué puedo hacer?** | Lee lo recolectado y la simulación, dice qué conviene mirar y lo canaliza: denuncia, observación ciudadana o solicitud de transparencia, con el organismo, el plazo y el borrador. | Reglas en código sobre los datos de arriba + los canales verificados de «Toma acción». La explicación en simple la escribe la IA si está disponible. | La de cada dato |
| **Antes y después** | El mapa partido por una línea que se arrastra: un año a cada lado, de 2018 a 2024 (el mosaico de 2017 no cubre Chile). | Mosaicos anuales Sentinel-2 cloudless de EOX. | ≈ |

El **enlace** de la página guarda la cámara y el punto (`#v=lat,lon,altura,rumbo,inclinación&p=lat,lon,radio`). Una **guía de tres pasos** aparece la primera vez. Desde la ficha de un permiso de edificación, «Simular este edificio» parte con sus pisos y sus unidades.

## Cómo se calcula

- **Qué manzanas entran.** Una manzana cuenta si su centro cae dentro del radio.
- **Sombra.** Edificio de planta rectangular y techo plano, sobre suelo plano, cada 30 minutos mientras el sol está a más de 10°. Una malla de puntos suma las horas de sombra de cada lugar.
- **Personas con menos sol.** Personas de cada manzana × la parte de esa manzana que queda a la sombra una hora o más.
- **Gente que llega.** Viviendas × el promedio de personas por hogar de las manzanas del radio (si no hay, el del país: 2,8).
- **Consultorio.** Personas nuevas ÷ personas inscritas en el consultorio del territorio. Supone que todas se inscriben ahí.
- **Colegios.** Vacantes de 1° básico a 4° medio de la etapa regular de admisión, sumadas por colegio.
- **Altura estimada.** Promedio, dentro de la planta de cada edificio, de la altura que estima el modelo de Google para 2023. Solo se usa donde OpenStreetMap no trae pisos ni altura.
- **Desde qué año se ve.** Si en 2016 el modelo no veía un edificio y después sí, el primer año en que lo ve. Si había algo bajo y hoy es al menos 9 m más alto, el año en que crece.
- **Contra lo permitido.** Altura del edificio − altura máxima de su zona. Con altura anotada, «supera» si pasa por más de 1 m; con altura estimada, «parece superar» si pasa por más de 6 m.

## De los datos a la denuncia

`hif/zona/interpretar.py` trabaja en tres capas, de la más firme a la más blanda:

1. **Señales**, con reglas en código y sin IA. Cada una lleva su cifra, su fuente y su certeza:
   - un proyecto en evaluación ambiental dentro del radio: todavía se puede opinar;
   - una instalación con procedimiento sancionatorio de la SMA dentro del radio;
   - un edificio que supera la altura que permite el plan (donde está publicada);
   - vecinos con una hora o más de sombra nueva (simulación);
   - menos de 10 m² de plaza por persona, el estándar del tablero (SIEDU, CNDU e INE);
   - sin dato de la altura permitida: se dice, no se calla.
2. **Pasos**, también con reglas. Cada señal que admite una acción va al organismo que corresponde, con el canal, el plazo, qué hacer si no responden y un borrador. Los canales son los de `hif/zona/actuar.py`, ya verificados. La persona completa el borrador y lo envía ella.
3. **Explicación en simple.** Si hay IA (Mistral), escribe de 3 a 5 frases con `prompts/zona/interpretar_cuadra.md`, y el código revisa que cada número del texto esté en los datos; si uno no está, el texto se descarta. Sin IA, sin saldo o en el sitio público, la explicación se arma con una plantilla desde las mismas señales, y la pantalla lo dice.

**AnIA** usa lo mismo con su herramienta `revisar_cuadra` (hif/zona/voz.py): cuando la persona pregunta por su cuadra, por un punto que marcó o por qué pasaría si ahí se construye un edificio, la pantalla abre «Tu cuadra», interpreta y le entrega a AnIA las señales, los pasos con su plazo y las reglas para contarlo (`dashboard/src/cuadra.ts`). Si la persona está en el chat de la portada, con el mapa tapado, AnIA le dice que toque «Ver el mapa» para ver el panel. Después de cambiar esa herramienta o el prompt hay que correr `python scripts/crear_agente_voz.py` para actualizar el agente en ElevenLabs.

Lo que no hace:

- **No decide si algo es ilegal.** Un edificio que supera la altura de hoy pudo aprobarse con una norma anterior: el paso es pedir el permiso y revisar, y denunciar solo si no lo tiene o no lo cumple.
- **No manda a denunciar por un edificio inventado.** La denuncia ante la Dirección de Obras solo aparece si la simulación viene de un permiso de edificación real (INE).
- **No envía nada** ni guarda datos personales: el borrador lleva `[dirección]` para que la persona lo complete.

## Qué tan confiable es cada cosa

- **Altura permitida.** El MINVU la publica por zona solo en las comunas que han actualizado su plan desde 2025. Al 7-dic-2026 son cuatro, revisadas las 483 capas del país: Lo Barnechea, El Quisco, Puerto Varas y Nueva Imperial. El código no las nombra: lee la altura donde la capa la traiga, así que las próximas entran solas. En el resto se entrega la zona, el decreto que aprobó el plan y su enlace en Ley Chile, buscado por número y fecha.
- **Por qué no se lee de la ordenanza.** En la Región Metropolitana, 38 de los 53 registros de planes que GeoIDE da como vigentes son anteriores a 2018 (Ñuñoa, 1989; Santiago, 1990) y han sido modificados: su texto traería alturas derogadas. Los planes nuevos ya no publican la ordenanza en el Diario Oficial: remiten a la web municipal. Una altura equivocada es peor que ninguna.
- **Altura estimada.** Es la salida de un modelo sobre imágenes de satélite, no una medición. Contra los pisos anotados en OpenStreetMap en el centro de Estación Central (20 edificios), 10 quedaron a menos de 4 m y 1 a más de 15. Siempre va marcada como estimada.
- **Año en que aparece.** Es cuándo el modelo empieza a ver el edificio, no la fecha de su permiso ni de su recepción.
- **Superar lo permitido no es ser ilegal.** Un edificio pudo aprobarse con una norma anterior. La pantalla lo dice junto a la leyenda.
- **Colegios.** Son las vacantes ofrecidas al empezar el proceso de admisión, no los cupos que quedan hoy, y no están los colegios particulares pagados.
- **Consultorio.** Se sabe cuántas personas tiene inscritas, no cuántas más puede atender: su capacidad no se publica. Hay territorio publicado para 647 establecimientos; fuera de ellos no se muestra.
- **Antes y después.** Sentinel-2 tiene píxeles de 10 m: se ve un barrio nuevo o una obra grande, no un edificio solo. Para un edificio, sirve el modo «Nuevos».

## Reglas

- La simulación **no es un dato del proyecto** ni reemplaza su estudio de sombras o de impacto vial.
- La altura permitida siempre se confirma con el Certificado de Informaciones Previas de la Dirección de Obras.
- El INE publica las manzanas agregadas y con resguardo del secreto estadístico. Aquí solo se suman.
- Si una fuente no responde, ese dato va como «sin dato» con el motivo, y lo demás se entrega igual. Las respuestas quedan en `data/cache/cuadra/`.
- **Licencias.** OpenStreetMap: ODbL. Open Buildings 2.5D: CC BY 4.0. Sentinel-2 cloudless de EOX: CC BY-NC-SA 4.0, es decir, **uso no comercial**; si el sitio pasa a tener un uso comercial hay que cambiar esa fuente.

## Para que funcione en el servidor

- La altura estimada necesita `rasterio`, que está en el extra opcional `cielo`. El `Dockerfile` instala sin extras, así que en el sitio público esa parte responde `disponible: false` y la pantalla sigue con las alturas de OpenStreetMap. Para encenderla: `uv sync --frozen --no-dev --extra cielo` en el `Dockerfile` (suma unos 100 MB a la imagen; no se probó en el servidor de 512 MB).
- Las vacantes de colegios se actualizan una vez al año: `uv run python scripts/precargar_sae.py`.

## Dónde está

| Pieza | Dónde |
|---|---|
| Datos del punto | `hif/zona/cuadra.py` · `GET /api/cuadra` · MCP `tu_cuadra` |
| Colegios y consultorio | `hif/zona/capacidad.py` · `scripts/precargar_sae.py` |
| Altura permitida | `hif/zona/norma.py` · `GET /api/cuadra/norma` |
| Edificios | `hif/zona/edificios.py` · `GET /api/cuadra/edificios` |
| Altura estimada y año | `hif/zona/alturas.py` · `GET /api/cuadra/alturas` |
| Simulación | `hif/zona/simular.py`, `sol.py`, `geo.py` · `POST /api/cuadra/simular` · MCP `simular_edificio` |
| Interpretar y canalizar | `hif/zona/interpretar.py` · `prompts/zona/interpretar_cuadra.md` · `POST /api/cuadra/interpretar` · MCP `interpretar_cuadra` |
| Pantalla | `dashboard/src/globo/Cuadra.tsx`, `Division.tsx`, `enlace.ts` y `componentes/Guia.tsx` |
| Pruebas (sin red) | `tests/test_zona_cuadra.py` |

En el sitio público estas rutas tienen su propio tope por IP, aparte del de las preguntas.
