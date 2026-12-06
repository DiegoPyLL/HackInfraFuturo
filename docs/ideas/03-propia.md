# PropIA · plan maestro: un agente que investiga las dudas de vivienda de tu zona, en todo Chile

**Autor:** Diego · integra **Letrero Claro** y **Carga de Barrio** (Rodrigo) · **Track:** Sociedad, Ciudades y Territorio

> **En una frase:** preguntas por cualquier lugar de Chile (o le sacas una foto al letrero de obra) y un agente busca en las fuentes oficiales que aplican a ese lugar, cruza lo que encuentra y te responde con una ficha verificada, lo que no sabe y el siguiente paso.

Esta es la idea unida. Las propuestas originales quedan como antecedente: [Letrero Claro](01-letrero-claro.md) y [Carga de Barrio](02-carga-de-barrio.md).

## La historia

En Estación Central miles de personas compraron sin saber qué se podía construir al lado. La comuna estuvo más de 40 años sin plan regulador propio, y en ese vacío aparecieron los «guetos verticales» (por ejemplo, Coronel Souper 3202: 42 pisos y 1.131 departamentos). Hoy rige su primer Plan Regulador Comunal (Decreto Alcaldicio N° 709, 15 de julio de 2025), que fija un máximo de 12 pisos y que la Corte de Apelaciones validó en agosto de 2026. Pero ya hay una norma nacional en litigio en el Tribunal Constitucional que, según el municipio, podría volver a permitir edificios hiperdensos.

Además, cada edificio aprobado parece razonable por separado, pero nadie suma lo que pasa cuando llegan los diez: no hay cupo en el colegio, no hay hora en el consultorio y la micro pasa llena.

Y no pasa solo en Santiago. En otras partes de Chile la misma duda tiene otra cara: quebradas en Antofagasta, tsunami en la costa, incendios en los cerros de Valparaíso. **La pregunta es la misma en todo el país; lo que cambia son las fuentes que hay que revisar para responderla.** Hoy cada persona arma su respuesta por separado, con PDFs, trámites y abogados, y cada una termina con una versión distinta del mismo lugar. De ahí sale buena parte de los conflictos.

## Las dudas de la zona

PropIA no es una app por tema. Es **un agente con una ficha** que resuelve las dudas que cualquiera tiene sobre un lugar:

| Duda | Qué investiga el agente | Viene de |
|---|---|---|
| ¿Qué se puede construir aquí? | Zona, usos permitidos y prohibidos y altura máxima del plan regulador que rige en el punto (comunal, intercomunal o metropolitano) | PropIA |
| ¿Qué viene a mi cuadra? | Proyectos aprobados y en trámite en el entorno | PropIA y Carga de Barrio |
| ¿Aguanta el barrio lo que viene? | Cuánta gente nueva llega y si alcanzan los colegios, el consultorio, las plazas y el transporte, según los estándares SIEDU. Muestra en qué edificio el barrio «se rebalsa» | Carga de Barrio |
| ¿Es un lugar seguro? | Áreas de riesgo del plan regulador y amenazas propias del lugar (inundación, tsunami, remoción en masa, incendio) | PropIA |
| ¿Qué es esa obra y está en regla? | Lo que dice el letrero (inmobiliaria, permiso, dirección) y los dictámenes de Contraloría y los fallos de la Corte Suprema sobre permisos en la comuna | Letrero Claro |
| ¿Qué puedo hacer? | El siguiente paso según quién pregunta, ya redactado | Letrero Claro y PropIA |
| ¿Me avisas si cambia algo? | Proyectos nuevos, cambios del plan y fallos que afecten la dirección | PropIA |

La persona pregunta con sus palabras («¿me van a poner un edificio al lado?») y el agente decide cuáles de estas dudas tiene que investigar.

## Cómo funciona la búsqueda agéntica

1. **Ubica.** Dirección escrita, punto en el mapa o foto del letrero ▶ coordenadas, comuna y región.
2. **Elige las fuentes.** Según el lugar y la duda, decide qué capas aplican (el PRMS en Santiago, el PRI en Antofagasta, el plan comunal donde exista) y lo muestra en pantalla.
3. **Consulta.** Llama a sus herramientas y muestra en vivo qué fuente está revisando.
4. **Completa lo que falta.** Si una capa no existe o es más vieja que el último plan conocido, busca el documento oficial (la ordenanza del plan regulador, el Diario Oficial) y lo lee.
5. **Cruza.** Suma los proyectos contra los servicios, compara la capa con el documento vigente y junta la jurisprudencia de la comuna.
6. **Verifica.** Cada cita legal se comprueba contra el texto oficial vigente con chile-law. Si no calza, no se publica.
7. **Responde.** La ficha común con su nivel de certeza, la lectura según quién pregunta y el siguiente paso.

### Herramientas del agente

Todas se publican en el mismo servidor MCP de chile-law. Así, el agente de un corredor, de un banco o de un municipio puede consultar la misma ficha con las mismas garantías. Los nombres son tentativos.

| Herramienta | Qué hace | Fuente |
|---|---|---|
| `ubicar` | Dirección o punto ▶ coordenadas, comuna y región | Geocodificador (por elegir) |
| `leer_letrero` | Lee la foto del letrero: inmobiliaria, número de permiso, dirección. Si falla, se escribe a mano | Visión de Claude |
| `zona_normativa` | Zona, usos y decreto del plan que rige en el punto | GeoIDE MINVU (PRC, PRI, PRMS, PREMVAL, PRMC) |
| `leer_ordenanza` | Alturas, densidades y condiciones de la zona | Ordenanza del plan regulador (PDF) |
| `riesgos` | Áreas de riesgo del plan y otras amenazas | GeoIDE (áreas de riesgo) y fuentes por amenaza |
| `proyectos_cerca` | Proyectos aprobados y en trámite en un radio | SEIA, permisos INE, aportes de usuarios |
| `carga_barrio` | Gente nueva contra colegios, salud, plazas y transporte | MINEDUC, DEIS, OpenStreetMap, Censo 2024, SIEDU |
| `jurisprudencia` | Dictámenes y fallos sobre permisos en la comuna | Croma (Contraloría y Corte Suprema) |
| `normativa` | Artículos de ley con cita verificada | chile-law |
| `transporte` | Paraderos y metro cercanos | Croma (Red Movilidad) en Santiago; OpenStreetMap o GTFS en el resto |
| `senales_vecinos` | Lo que marcaron los vecinos de la zona | Base propia (SQLite) |

## Funciona en todo Chile: fuentes por capas

Nada se programa para una comuna. El agente usa lo que existe en cada lugar y dice qué le falta.

### Lo que comprobamos (5-dic-2026)

El GeoIDE del MINVU (`https://geoide.minvu.cl/server/rest/services/IPT`) publica 76 servicios sin clave:

- los **planes reguladores comunales de las 16 regiones** (`PRC_Antofagasta` … `PRC_Magallanes`; Santiago en `PRC_RM_Norte` y `PRC_RM_Sur`);
- **planes intercomunales** de varias regiones y los **metropolitanos** de Santiago (PRMS), Valparaíso (PREMVAL) y Concepción (PRMC);
- **límites urbanos**, **áreas de riesgo** de los planes, **patrimonio** y **áreas verdes**.

Tres consultas de prueba:

| Lugar | Qué devolvió | Qué enseña |
|---|---|---|
| Estación Central (`PRC_RM_Norte`, capa 7) | Zona Z-LBO, usos permitidos y prohibidos, y el decreto de origen: **Decreto 301, 29/09/1993** | La capa puede estar desactualizada: no es el PRC de 2025. Además no trae alturas ni densidades, que están en la ordenanza |
| Antofagasta (`IPT_AREA_RIESGO`) | 5 áreas, entre ellas zonas de quebrada por **remoción en masa** donde se prohíbe la vivienda | Las áreas de riesgo funcionan fuera de Santiago y responden «¿es un lugar seguro?» |
| Viña del Mar (`IPT_AREA_RIESGO`) | Ninguna área en la consulta de prueba | Hay huecos: la ficha tiene que decir «no hay dato» y no «no hay riesgo» |

### Cobertura por capa

| Capa | Fuente | Cobertura | Si falta o está vieja |
|---|---|---|---|
| Zona y usos del plan | GeoIDE: PRC, PRI y metropolitanos | ✅ 16 regiones | Busca la ordenanza; si no la encuentra, marca ? y ofrece pedir el CIP |
| Altura y densidad | Ordenanza del plan (PDF) | Cada municipio, sin repositorio central | ≈ con la página citada; si no hay, ? y CIP |
| Límite urbano, áreas de riesgo, patrimonio | GeoIDE | ✅ Nacional, con huecos | Dice «sin dato» y la fuente donde preguntar |
| Otras amenazas | SHOA (tsunami), SENAPRED, SERNAGEOMIN, CONAF | Por verificar | La ficha dice qué amenaza no revisó |
| Dictámenes y fallos | Croma | ✅ Nacional | — |
| Normativa con citas verificadas | chile-law (MCP del repo) | ✅ Nacional | — |
| Predio (rol, avalúo, destino) | SII vía Croma | Nacional, solo por rol; faltan roles reales | Se omite |
| Colegios, salud, población, plazas | MINEDUC, DEIS + FONASA, Censo 2024 (INE), OpenStreetMap | Nacional, por verificar | La sección dice qué servicio no midió |
| Estándares de servicios | SIEDU (CNDU / INE) | Por verificar cuántas comunas cubre. No inventar umbrales | Muestra el dato sin juzgar si alcanza |
| Proyectos que vienen | SEIA, permisos INE (georreferenciados, semestrales), aportes | Nacional, por verificar | La suma se presenta como «al menos» |
| Transporte | Red Movilidad (Croma) | ✅ Gran Santiago (40 paraderos y el metro en 600 m de Metro San Alberto Hurtado); OpenStreetMap o GTFS en otras ciudades, por verificar | Dice qué no midió |
| Alertas normativas | Tribunal Constitucional, Diario Oficial, prensa | Por verificar; en la demo se cargan a mano, con su fuente | — |

### La regla de adaptación

- Un **registro de fuentes** (un archivo de datos) dice qué servicio cubre qué región o comuna, desde qué fecha y quién responde por él. Sumar un territorio o una fuente nueva es agregar una fila, no programar.
- Cada dato lleva fuente, fecha, organismo responsable y un nivel de certeza:
  - ✔ dato oficial del punto y vigente;
  - ≈ dato aproximado: zona general, capa más vieja que el último plan conocido o valor leído de un PDF;
  - ? no hay dato público; el informe dice cómo pedirlo.
- Si la fecha de la capa es anterior al último plan conocido, el agente la baja a ≈ y lo dice.

Por eso la misma app sirve en Estación Central, en Antofagasta o en Puerto Montt, y no inventa lo que no sabe.

## La ficha de la zona: una sola verdad

La ficha es igual para todos y para cualquier lugar. Lo que cambia según el lugar es qué secciones tienen datos.

| Sección | Qué muestra |
|---|---|
| Qué se puede construir | Zona, usos, altura, el decreto que la fija y su fecha |
| Qué viene | Proyectos cercanos como puntos en el mapa |
| ¿Alcanza el barrio? | Cada servicio contra su estándar y el gráfico del edificio donde el barrio se rebalsa. Ninguno por sí solo lo habría mostrado |
| Riesgos del lugar | Áreas de riesgo y amenazas, o «sin dato» con la fuente donde preguntar |
| Qué han dicho Contraloría y la Corte | Dictámenes y fallos sobre permisos en la comuna (en Estación Central: 78 dictámenes y 48 fallos, verificados en Croma el 5-dic) |
| Entorno | Transporte y plazas |

## Quién pregunta y qué se lleva

Todos los que tienen algo en juego en un lugar se hacen la misma pregunta, cada uno desde su lado. La ficha no cambia; el perfil cambia el orden, lo que se destaca y el siguiente paso. Nadie recibe una versión a su medida, y por eso la vecina y la inmobiliaria pueden confiar en la misma ficha: **misma verdad, distinta decisión**.

| Perfil | Qué va primero | Siguiente paso, ya redactado |
|---|---|---|
| **Busco dónde vivir** (compra o arriendo) | Qué se puede construir al frente y al lado, qué viene y los riesgos del lugar | Preguntas para el corredor o la inmobiliaria antes de firmar; solicitud del Certificado de Informaciones Previas (CIP) a la DOM |
| **Vivo aquí** (vecino o junta de vecinos) | Qué viene, si alcanza el barrio, en qué etapa está el plan y hasta cuándo se puede opinar | La que corresponda: copia del permiso por transparencia, reclamo ante la SEREMI de Vivienda, presentación a Contraloría, reclamo de ilegalidad ante la municipalidad u observación al plan. Con los vecinos que marcaron «a mí me pasa» |
| **Construyo o invierto** (inmobiliaria, arquitecto, propietario) | La norma vigente, el riesgo normativo, los dictámenes y fallos de la comuna y qué servicio del barrio se satura primero | Lista de puntos a revisar antes de ingresar el permiso; qué mejorar para que el proyecto no genere rechazo; solicitud del CIP |
| **Trabajo en el municipio** (DOM, SECPLAN, concejo) | Dónde se concentran los proyectos, qué servicio se satura y qué marcan los vecinos | Qué pedirle a cada proyecto y dónde invertir; respuesta tipo para atención al público. Va en el pitch, no en la demo |

El agente propone **un** paso, el que corresponde a la duda y al perfil, con destinatario según la comuna. Los plazos legales se verifican con chile-law antes de mostrarse.

## «A mí me pasa»: participación

Un solo mecanismo que une la firma colectiva de Letrero Claro y las señales de Carga de Barrio. Con un QR, el vecino deja su calle y cómo lo afecta (sol, tráfico, ruido, colegio, consultorio). La señal aparece en el mapa de la zona y, si alguien envía una carta, se suma a ella. En la demo, el jurado lo hace desde su celular.

## Vigilar esta cuadra

Te suscribes a una dirección y el agente te avisa si aparece un proyecto cerca, si cambia el plan regulador o si sale un fallo que la afecte. Así deja de ser algo que se usa una vez en la vida, y hay usuarios que vuelven seguido: inmobiliarias, corredores y municipios. Reutiliza la vigilancia diaria de leyes del repo. En la mesa no va a aparecer un permiso nuevo real: la alerta de la demo se dispara con un evento cargado (por ejemplo, la causa en el TC) y se dice que es simulada.

## La plataforma web

Un sitio pensado primero para el celular: se abre en la visita al departamento, con el corredor al lado, o en la reunión de la junta de vecinos. Funciona sin cuenta, habla en simple y cada informe queda en un link propio que se comparte (por ejemplo, a la familia por WhatsApp). La voz para escuchar el informe o dictar la pregunta sirve a personas mayores o a quien lee con dificultad.

| Pantalla | Qué ve el usuario |
|---|---|
| **Inicio** | «¿Qué quieres saber de tu zona?», un campo para la dirección o la pregunta, y el botón «Foto del letrero» |
| **¿Quién eres?** | Los perfiles y 2 o 3 preguntas cortas del agente (¿hijos?, ¿dónde trabajas?, ¿qué te preocupa?) |
| **Ficha** | El lugar en el mapa, las secciones de la ficha con su ✔, ≈ o ?, y el agente mostrando en vivo qué fuente revisa |
| **Informe** | La lectura según el perfil, el enlace a cada fuente oficial, el siguiente paso redactado y los botones «Escuchar», «Compartir», «A mí me pasa» y «Vigilar esta cuadra» |

## Demo (3 minutos)

El hilo: **el mismo agente resolviendo dudas en lugares distintos de Chile.**

1. **(20 s) El problema.** Coronel Souper 3202, Estación Central: 42 pisos al lado de casas de un piso.
2. **(50 s) «¿Qué se puede construir aquí?»** Una dirección real de Estación Central. El agente muestra qué fuentes elige, nota que la capa de GeoIDE es de 1993, busca el PRC de 2025 y lo dice. Si alcanza el tiempo, la misma dirección con «construyo»: cambian el orden y el siguiente paso, no los datos.
3. **(35 s) «¿Aguanta el barrio?»** El gráfico del edificio donde el barrio se rebalsa.
4. **(30 s) Otra región.** Una dirección en Antofagasta cerca de una quebrada: el agente usa otras fuentes, aparece la sección de riesgos y los ✔, ≈ y ? dicen qué sabe y qué no.
5. **(20 s) La foto.** Foto a un letrero de obra ▶ la obra se suma a la misma ficha, con el paso redactado.
6. **(25 s) El jurado prueba.** Escanea un QR y pregunta por **su propia zona**, donde sea en Chile, o marca «a mí me pasa».

## Qué queda fuera

Para que sea una idea y no muchos temas:

- Contaminación visual desde Google Maps o Street View.
- El mapa de la comuna pintado por perfil (para quien todavía no tiene dirección).
- Las cinco cartas a la vez: el agente propone una.
- El municipio en la demo: queda en el pitch.

## Por qué nos gusta

- Es una sola pregunta que se hace todo el mundo, en cualquier parte de Chile: ¿qué pasa con mi zona?
- La búsqueda agéntica es real: el agente elige fuentes distintas según el lugar, nota cuando una capa está vieja y busca el documento vigente. No es «una IA que explica leyes».
- Sirve para todos sin atacar a nadie: la vecina y la inmobiliaria ven la misma ficha. Le cae bien a un jurado donde está la CChC.
- Suma lo que nadie suma: el efecto acumulado de los proyectos sobre colegios, salud y transporte.
- Termina en una acción y vuelve con las alertas.
- Reutiliza lo que ya funciona: chile-law, la verificación de citas, la voz y la vigilancia de leyes.
- Toca todos los ejes del track: normativa urbana, datos desconectados, impacto en el barrio, participación ciudadana y entender y decidir.

## Lo que nos preocupa

**Resuelto con esta versión:**

- **Usuario por validar.** El arrendatario entra en «busco dónde vivir», así que no importa si la mayoría compra o arrienda.
- **Frecuencia.** «Vigilar esta cuadra» hace que vuelva.
- **CChC auspicia.** La inmobiliaria es usuaria, no adversaria.
- **Escala.** GeoIDE cubre las 16 regiones y el nivel de certeza dice qué falta en cada lugar.

**Sigue abierto:**

- **Alcance.** Muchas dudas en una noche. Mitigación: es un solo motor y una sola ficha; un perfil es un prompt, no otra app. La demo muestra tres perfiles como máximo.
- **Capas viejas o con huecos.** La capa de Estación Central cita un decreto de 1993; en Viña del Mar la capa de riesgo no devolvió áreas. Se responde con la fecha del decreto y ✔, ≈ o ?, nunca con un «no hay riesgo».
- **Alturas solo en PDF.** Hay que leer la ordenanza de cada plan. Para la demo, se dejan verificadas a mano las zonas de las direcciones elegidas.
- **Datos de servicios y proyectos.** Vienen de varias fuentes; si no llegan, la sección queda incompleta. La lista de proyectos queda corta (el SEIA solo trae los grandes), así que la suma se presenta como «al menos».
- **Transporte fuera de Santiago.** Red Movilidad cubre solo el Gran Santiago.
- **Tiempo y costo de consultas en vivo.** Caché por punto y direcciones de la demo precargadas.
- **Responsabilidad.** No reemplaza el CIP ni es asesoría legal. Cada informe lo dice y ofrece la solicitud del CIP.
- **Datos personales.** Solo datos del terreno y agregados, nunca del propietario (Ley 19.628, modificada por la Ley 21.719, vigente desde el 1-dic-2026). Quien se suscribe o firma deja lo mínimo: un correo o su calle.
- **Front nuevo.** Una plataforma web desde cero en una noche es un riesgo (la [Ficha Territorial](ficha-territorial.md) ya lo advierte). Por eso hay un recorte definido.

## Stack

Plataforma web: front en el navegador y una API que corre el agente. Reutiliza el agente con citas verificadas de `hif/`.

| Parte | Herramienta |
|---|---|
| Planes y riesgos | GeoIDE MINVU consultado en vivo por punto, con caché |
| Preparar datos (una vez) | Python + GeoPandas: colegios, salud, Censo y OpenStreetMap de todo Chile ▶ GeoParquet |
| Consultas espaciales | DuckDB con extensión `spatial` (servicios y proyectos en un radio) |
| Registro de fuentes | Un archivo de datos: capa, servicio, cobertura, fecha y responsable |
| Agente | Claude con el loop de `hif/agente.py`. La normativa se consulta en el MCP chile-law, así que toda cita se verifica contra el texto oficial. Cada perfil es un prompt en `prompts/` |
| Herramientas del territorio | En el mismo servidor MCP de chile-law (`hif/servidor_mcp.py`), para que otros agentes las usen |
| Foto del letrero | Visión de Claude |
| API | FastAPI: `POST /consulta` (lugar, duda y perfil), `GET /ficha?lat=&lon=`, `GET /informe/{id}` con streaming (SSE) para mostrar al agente trabajando, `POST /senal` y `POST /vigilar` |
| Front | Vite + React + TypeScript, pensado para celular |
| Mapa y gráficos | MapLibre GL + Recharts |
| Voz | ElevenLabs con el módulo de La Ley Clara (`laleyclara/core/voz_natural.py`) |
| Vigilancia | Suscripciones en SQLite y un job diario que reutiliza `laleyclara/core/vigilancia.py` y el workflow `vigilar-leyes.yml`; aviso por correo |
| Informes y señales | SQLite (cada informe con su link) |
| Publicar | ngrok con el dominio fijo del equipo, o Cloudflare Tunnel |

**Imprescindible para la demo:** cualquier dirección de Chile ▶ zona y usos de GeoIDE con la fecha del decreto ▶ áreas de riesgo ▶ carga del barrio con su gráfico ▶ ficha con ✔, ≈ o ? ▶ informe con citas verificadas y siguiente paso redactado. De 3 a 5 direcciones de al menos dos regiones precargadas en caché.

**Deseable:** leer alturas desde la ordenanza, la foto del letrero, «a mí me pasa» con QR, «Vigilar esta cuadra» con una alerta simulada y la voz.

**Recorte si se complica:** un círculo de 1 km en vez de la zona a pie, el informe sin streaming, la voz del navegador en vez de ElevenLabs y «Vigilar» que solo guarda la suscripción. Si el front no llega, la misma API se muestra desde una página de la app Streamlit de `laleyclara/`.

## De dónde viene cada parte

| Idea | Qué aporta al plan maestro | Spec |
|---|---|---|
| **PropIA** | La pregunta, el agente que investiga, los perfiles, el siguiente paso, la vigilancia y los niveles de certeza | Este documento |
| **[Letrero Claro](01-letrero-claro.md)** | La foto del letrero como forma de entrar, la jurisprudencia de Contraloría y la Corte, las cartas y la firma colectiva | letrero-claro-spec.md (especificación archivada en el historial de git) |
| **[Carga de Barrio](02-carga-de-barrio.md)** | La suma de proyectos contra colegios, salud, plazas y transporte, los estándares SIEDU, el gráfico de rebalse y las señales de vecinos | carga-de-barrio-spec.md (especificación archivada en el historial de git) |
| **[Ficha Territorial](ficha-territorial.md)** | Las fuentes, quién responde por cada dato y las pruebas de GeoIDE | — |
