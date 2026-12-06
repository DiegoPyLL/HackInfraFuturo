# Pitch · Lo que viene

Track 01 · Sociedad, Ciudades y Territorio. El jurado evalúa en la mesa con el software corriendo: **la demo es el pitch**.

Rúbrica: Impacto 35% · Creatividad 25% · Funcionalidad 25% · Complejidad técnica 15% ([imagen](track/rubrica-evaluacion.png)).

## Fase 1: 3 minutos en la mesa

Un juez pasa por la mesa y en 3 minutos pide tres cosas (#127): un pitch con una presentación de apoyo que tenga link público, el flujo principal de punta a punta (en vivo si cabe en menos de 1 minuto) y por qué el proyecto es técnicamente complejo. Los 3 mejores de cada track repiten lo mismo en el escenario.

Las láminas [pitch-laminas.html](pitch-laminas.html) ([PDF](pitch-laminas.pdf)) siguen esos tres bloques, y cada una marca arriba en qué bloque va:

| Bloque | Láminas | Tiempo del guion |
|---|---|---|
| 01 · El problema | 2 y 3: el ICVU y don Luis | 0:00 – 0:30 |
| 02 · El flujo, en vivo | 4: el flujo y las preguntas. De respaldo, 5 a 7: las respuestas reales del chat | 0:30 – 1:45 |
| 03 · Por qué es complejo | 8: cruzar, verificar y escalar | 1:45 – 2:15 |
| Cierre | 9 | 2:15 – 2:50 |

El flujo va en vivo: con `--demo`, el servidor responde cada una de las cinco preguntas del guion en menos de 0,1 s (medido el 6-dic). En el navegador, las teclas 1, 2 y 3 saltan al comienzo de cada bloque y N muestra las notas del orador. Si el chat funciona, después de la lámina 4 se salta con la tecla 3.

Si se edita el HTML, el PDF se regenera con `uv run --with playwright python scripts/laminas_pdf.py`, que también avisa si algo se sale de su lámina (`--capturas <carpeta>` guarda un PNG por lámina).

## La frase

**«¿Qué viene a mi territorio y cómo me cambia la vida? La respuesta está repartida en siete organismos del Estado. Lo que viene la junta en un chat con mapa, con la fuente de cada número.»**

Un solo nombre: **Lo que viene**. «Volutus» es el diseño de la interfaz (#60) y «Chile Claro» es el nombre anterior: no se dicen.

## Guion (unos 2:50)

Una persona habla y otra maneja el computador. Calbuco no se corta. Todas las preguntas van en vivo, en el chat con `--demo` (sin red ni llaves).

| Tiempo | Qué se dice | Qué se muestra |
|---|---|---|
| 0:00 | **El marco.** «Según el Índice de Calidad de Vida Urbana de la propia Cámara Chilena de la Construcción, 39 comunas de Chile, casi 4 millones de personas, viven en el nivel más bajo. Y las que más retroceden son las ciudades intermedias: en diez años, las de nivel bajo pasaron de 12 a 18. Pero hay comunas que ni siquiera aparecen en ese índice: mide 99 de las 346 comunas del país. Calbuco no está.» | La portada del chat |
| 0:25 | **Calbuco.** «Según el catastro de caletas de Subpesca, en Calbuco hay casi 5 mil pescadores y pescadoras artesanales, en 31 caletas. Su pregunta es una sola: ¿qué le está pasando a nuestro mar? Para responderla tendrían que revisar cuatro portales del Estado. Ningún sindicato tiene tiempo para eso.» Pregunta: «¿Cuántas salmoneras hay cerca de Calbuco y cuáles quieren crecer?» | 45 concesiones de salmón y 4 solicitudes nuevas de salmónidos. El mapa no dibuja las concesiones: mostrar el texto |
| 0:45 | «¿Alguna ha sido sancionada?» «Juntamos lo que cada empresa prometió con lo que la Superintendencia le fiscalizó.» | El mayor caso: escape masivo de salmones (cita de la ficha SNIFA) y una multa de 8.914 UTA, ya pagada. Se dice «casi 9 mil UTA, unos 7.800 millones de pesos» |
| 1:00 | «¿Cómo está el fondo marino?» «No hay dato público por centro. El chat no inventa: lo dice y prepara la solicitud a Sernapesca.» | El «sin dato» y la solicitud a Sernapesca, lista para que la persona la envíe |
| 1:10 | **Dos ciudades.** «El mismo motor, la misma pregunta, en dos ciudades.» «¿Cómo está el aire en Estación Central?» → «El promedio del último año supera el límite anual de material particulado.» | MP10 64,8 µg/m³N con un límite anual de 50, en Parque O'Higgins, a 3,5 km. **Señalarlo con el cursor**: la respuesta nombra primero el NO₂ |
| 1:30 | «¿Y en Mejillones?», una comuna con varias centrales termoeléctricas → «El material particulado ya no se mide.» «En un caso el dato preocupa. En el otro, preocupa que no exista. Un vacío de información también es una respuesta.» | «Se dejaron de medir: CO, MP10, O₃, SO₂». No se dice el año: el chat no lo muestra (igual que `DEMO.md`, #131) |
| 1:45 | **El sistema.** «Debajo hay un sistema real: 8 bases de datos de 7 organismos del Estado, cruzadas por ubicación, con la fuente y la fecha de cada número. Los números salen de la fuente y los verifica el código: la IA no los inventa. Y está hecho para gente, no para expertos: se pregunta como se le pregunta a una persona, y un vecino puede dejar su reporte hablando. Además es infraestructura abierta: un municipio, un sindicato o una radio local puede conectarlo a sus propios sistemas.» | La ficha con fuente y fecha; `/calle` si sale en el video (si no, se omite «un vecino puede dejar su reporte hablando»); el QR del MCP |
| 2:15 | **Cierre.** «Los datos del Estado existen. Lo que falta es que lleguen a quien vive con las consecuencias. La brecha no es solo de infraestructura: es de poder entender y participar a tiempo. Hoy funciona en Calbuco, Mejillones, Estación Central y Colina, y sumar una comuna es un comando. Chile tiene 346. Esto no es para frenar proyectos. Es para que las caletas, los barrios y los pueblos se enteren antes. Esto es Lo que viene.» | El mapa de Calbuco |

Dónde suma cada criterio: Impacto en el marco del ICVU, en los pescadores de Calbuco y en el cierre; Creatividad en la multa, en el «sin dato» y en el contraste entre dos ciudades; Funcionalidad porque todo va en vivo; Complejidad en el bloque de 1:45.

Las preguntas de seguimiento («¿Alguna ha sido sancionada?») no nombran la comuna: el chat usa la lente de la respuesta anterior. Las preguntas del aire sí nombran la comuna, para que el chat cambie de lente.

## Números

Del 5 y 6 de diciembre de 2026. Las cifras de las lentes tienen su fuente en `data/lentes/`.

- **ICVU 2025 (CChC e Instituto de Estudios Urbanos UC, publicado en junio de 2026):** mide 99 de las 346 comunas (14.654.114 habitantes, 79,3% del país). 39 están en nivel bajo, con 3.998.196 habitantes (Figura 11). En las 29 ciudades intermedias, 25 están bajo el promedio y las de nivel bajo pasaron de 12 en 2015 a 18 en 2025 (Tablas 1 y 2, y Conclusiones). El índice incluye todas las comunas de 50 mil habitantes o más y 9 más chicas, la menor Chillán Viejo (32.688, Censo 2024). Mejillones (14.084) y Calbuco (36.474) no están entre las 99: no es por tamaño, porque Calbuco es más grande que Chillán Viejo y Lota. **Llevar el informe a mano** por si el jurado pregunta.
- **Pescadores de Calbuco:** 1.675 pescadoras y 3.169 pescadores (4.844) en 31 caletas, catastro de Subpesca 2019 (`data/lentes/calbuco/caletas.geojson`).
- **Calbuco:** 223 concesiones de acuicultura, 45 de salmónidos. 27 solicitudes en trámite, 4 de salmónidos. Multa mayor: Delifish Farming, centro Sur Punta Redonda, expediente D-103-2018: 8.909 UTA por el escape y 8.914 UTA en total del procedimiento (#131), pagada. Son $7.787 millones con la UTA de diciembre ($873.624, SII). Por eso se dice «casi 9 mil UTA». El humedal Caicaén tiene 8 concesiones de salmón a menos de 2 km.
- **Estación Central:** 181.049 habitantes. 2 proyectos en calificación en el SEIA: Ruta 78 (US$ 915 millones) y Ruta 68 (US$ 570 millones). No hay estación SINCA en la comuna; en Parque O'Higgins, a 3,5 km, el MP10 promedia 64,8 µg/m³N (límite anual: 50) y el MP2,5, 20,7 (límite: 20).
- **Mejillones:** el SEIA registra proyectos de al menos 4 centrales termoeléctricas (Angamos, Mejillones con su Unidad 2, CTM3 e Illapa): se dice «varias». 7 proyectos en calificación; el mayor es El Abra, de US$ 7.500 millones. El chat cuenta 4 estaciones SINCA en la comuna, que hoy miden solo óxidos de nitrógeno, bajo la norma. MP10 no se mide desde 2009 ni SO₂ desde 2008 (red pública, confirmado en SINCA).
- **El motor:** 8 bases de datos de 7 organismos. En Mejillones, 179 proyectos tienen ubicación exacta y 471 aproximada.

## Si pregunta el jurado

- **¿Por qué no usar el SEIA directamente?** Cada servicio publica lo suyo, y ninguno se busca por dirección. Nosotros los juntamos.
- **¿Y los edificios de Estación Central?** No pasan por el SEIA: los permisos los da la Dirección de Obras. El chat lo dice y ofrece pedir el Certificado de Informaciones Previas.
- **¿Sirve para frenar proyectos?** No. También muestra quién cumplió: en Mejillones, 6 casos se cerraron sin multa.
- **¿Por qué no un chat de IA cualquiera?** Inventa números. Aquí los calcula el código desde la fuente.
- **¿Funciona en otra comuna?** Sí, con un comando. Hoy están Calbuco, Estación Central y Mejillones, y Colina para data centers (#79).
- **¿Y los datos personales?** No guardamos audio ni dirección. Los reportes de vecinos se guardan sin nombres ni datos de contacto, con ubicación aproximada, por 90 días. El modelo del chat ve como máximo 15, ya sin nombres ni datos de contacto. El aviso dice qué datos van a qué servicio y país (Ley 21.719): [PRIVACIDAD.md](PRIVACIDAD.md).
- **¿Por qué Calbuco y Mejillones?** Porque son invisibles dos veces: no están en los índices de calidad de vida y sus datos no los cruza nadie.

## Lo que no decimos

- Que algo «va a empeorar».
- Que algo está bien donde no hay dato.
- Que Estación Central incumple la norma del aire: el promedio de un año es orientativo, y la norma se evalúa con tres años. Se dice «supera el límite anual».
- Que el aire de Mejillones está «saturado»: lo que se mide hoy está bajo la norma. La historia es que el material particulado ya no se mide.
- Que una empresa es culpable: la sanción es de la SMA.
- Que el sistema «bloquea cualquier alucinación» o dice «qué normas se incumplen»: verifica citas y números contra la fuente, que es otra cosa.
- Que Calbuco o Mejillones quedan fuera del ICVU «por ser chicas»: el índice incluye comunas más chicas que Calbuco. Se dice «no están entre las 99».
- Que salud y medioambiente es la dimensión peor evaluada: venía del ICVU 2024, no se pudo verificar en su PDF y el informe 2025 no lo dice (su factor crítico es conectividad y movilidad).
- Cifras que no verificamos: «63% en conectividad», «46% en vivienda», «3,47 millones de pobres multidimensionales» (esa cifra es de pobreza por ingresos) y que Mejillones o Calbuco tengan «dolores críticos» en el ICVU (no están en el índice).

## Calle y Cielo (solo si pasan el ensayo sin red)

Las dos capas ya están en `main`: reportes de vecinos por voz (#38) e imagen satelital antes y después (#39). No entran al guion de 3 minutos. Si sobra tiempo o el jurado pregunta:

- **Cielo:** solo Calbuco tiene una señal clara (módulos de balsas que en 2019 no estaban). Se dice «inferencia satelital, indicativa». Mejillones y Estación Central dan señales débiles: no mostrarlas.
- **Calle:** se cargan solo los reportes del guion de demostración (`docs/demo/reportes-calle.csv`), marcados como tales. Nunca reportes reales de terceros.

## Pendiente

- [x] Mejillones en el chat (PR #59)
- [x] Estación Central con datos reales en el chat (PR #70)
- [x] Calbuco responde cada pregunta del pescador (PR #75). Verificado el 6-dic en `--demo`: 45 concesiones, 4 solicitudes, 8.914 UTA, «escape masivo» y la solicitud a Sernapesca
- [x] Dato de SINCA confirmado: MP10 hasta 2009 y SO₂ hasta 2008
- [x] Multa en pesos: 8.914 UTA × $873.624 = $7.787 millones
- [x] Fuentes oficiales del ICVU y de las cifras de cada lente: sección «Fuentes oficiales»
- [x] Mejillones: se dice solo «ya no se mide», sin el año (como el chat y `DEMO.md`)
- [x] ICVU contrastado con el documento 2025 (junio de 2026): se quitó la frase de salud y medioambiente (ICVU 2024, sin verificar) y se corrigió el umbral de 50 mil habitantes
- [ ] Publicar el video o las láminas con **link público** (lo pide la Fase 1, #127; el repo es privado)
- [x] Láminas en los tres bloques de la Fase 1 (#127)
- [ ] Grabar el **video demostrativo** de respaldo (ver «Video demostrativo»)
- [ ] Ensayar 3 veces con cronómetro, con las láminas y el chat en vivo

## Video demostrativo

La Fase 1 pide una presentación con link público, así que las láminas vuelven (ver «Fase 1»). El **video demostrativo** queda de respaldo por si falla el chat en vivo. Se graba del chat con `--demo` (sin red), siguiendo la columna «Qué se muestra» del guion.

- Una toma por bloque del guion: Calbuco (3 preguntas), aire en dos ciudades, la ficha con fuente y fecha, el QR del MCP.
- Con el cursor sobre el dato que se nombra (en Estación Central, el MP10, que no es lo primero de la respuesta).
- Sin datos personales en pantalla: ni direcciones reales ni reportes de terceros.
- Si fallan el chat y el video, las láminas 5 a 7 tienen las mismas respuestas, con los mismos datos.

El pitch de chile-law está en [pitch-chile-law.md](pitch-chile-law.md).

## Fuentes oficiales

**Marco de impacto (ICVU, CChC e Instituto de Estudios Urbanos y Territoriales UC)**
- [Documento ICVU 2025](https://estudiosurbanos.uc.cl/wp-content/uploads/2026/07/DOCUMENTO-ICVU-2025-1.pdf) (junio de 2026):
  - pp. 8-9, Figura 1: 99 de 346 comunas, 14.654.114 habitantes, 79,3% del país.
  - pp. 16-17, Figura 11: 39 comunas en nivel bajo (39,4%), 3.998.196 habitantes; 72 bajo el promedio (72,7%).
  - p. 20, Tablas 1 y 2: ciudades intermedias en nivel bajo, 41,4% en 2015 y 62,1% en 2025 (12 y 18 de 29).
  - Conclusiones (pp. 84-85): 25 de las 29 ciudades intermedias en nivel medio bajo o bajo.
- [Serie ICVU 2015-2025](https://estudiosurbanos.uc.cl/wp-content/uploads/2026/04/20260423-ICVU-2015_2025-1.pdf): la lista de las 99 comunas, que se cruzó con el [Censo 2024](https://censo2024.ine.gob.cl/estadisticas/) (`scripts/precargar_nacional.py icvu areas_verdes`). Están todas las comunas de 50 mil habitantes o más, y 9 más chicas: Chillán Viejo, Lota, Castro, Constitución, Concón, Molina, Penco, San Javier y San Vicente.
- El documento no fija un umbral de 50.000 habitantes: solo dice que las ciudades intermedias tienen menos de 250.000.

**Cifras de las lentes** (también en `data/lentes/*/fuentes.json`)
- Proyectos: [SEIA, buscador de proyectos](https://seia.sea.gob.cl/busqueda/buscarProyecto.php)
- Fiscalizaciones y sanciones: [SNIFA, datos abiertos](https://snifa.sma.gob.cl/DatosAbiertos) · [SNIFA, procedimientos sancionatorios](https://snifa.sma.gob.cl/Sancionatorio) (Punta Redonda: expediente D-103-2018)
- Aire: [SINCA](https://sinca.mma.gob.cl) · [Estación Parque O'Higgins](https://sinca.mma.gob.cl/index.php/estacion/index/key/D14) · Mejillones: estaciones en `data/lentes/mejillones/fuentes.json`
- Población: [Censo 2024, INE](https://censo2024.ine.gob.cl/estadisticas/)
- Agua: [DGA, derechos de agua](https://dga.mop.gob.cl/derechos-de-agua/derechos-registrados/) · [DGA, decretos de escasez hídrica](https://dga.mop.gob.cl/uploads/sites/13/2024/07/Decretos_zonas_escasez_historico_04-09-2026.xls)
- Relaves: [SERNAGEOMIN, catastro de relaves](https://www.sernageomin.cl/catastro-relaves.html)
- Ruido: [DS 38/2011 MMA, Ley Chile](https://www.bcn.cl/leychile/navegar?idNorma=1040928)
- Valor de la UTA para pasar la multa a pesos: SII, tabla de UTM y UTA 2026
