# Idea 4 (mashup) · «Lo que viene»: un chat, tres territorios

**Autor:** Rodrigo, integrando las ideas de Diego, Jorge y las anteriores · **Track:** Sociedad, Ciudades y Territorio

> **¿Qué proyectos vienen cerca de mi casa y cómo cambia mi calidad de vida?**
> Un chatbot con mapa que responde esa pregunta para tres territorios muy distintos de Chile, con fuentes oficiales, citas verificadas y lo que prometió cada proyecto contrastado con lo que el Estado le ha fiscalizado.

## La historia: tres personas, una pregunta

| | 🏙️ **Ciudad** | ⛏️ **Industria y minería** | 🐟 **Mar y acuicultura** |
|---|---|---|---|
| **Persona** | Vecina de Estación Central | Vecino de Mejillones | Pescador artesanal en Calbuco (Los Lagos) |
| **Su pregunta** | «¿Cuánta gente nueva llega a mi barrio y alcanzan las plazas, el agua, los colegios y el consultorio?» | «Con todos estos proyectos alrededor, ¿mi calidad de vida mejora o empeora?» | «¿Qué le hacen las salmoneras al mar del que vivo y qué dice la regulación?» |
| **Qué viene** | Edificios (permisos de edificación, SEIA) y obras públicas (BIP, Mercado Público) | Proyectos industriales, portuarios, energéticos y mineros con RCA (SEIA) | Concesiones de acuicultura (SUBPESCA) y sus ampliaciones (SEIA) |
| **Lo que más le importa** | Densidad, áreas verdes, agua, servicios, transporte | Aire, agua, empleo, compromisos de cada proyecto | Estado del fondo marino, antibióticos, mortalidades, floraciones algales, su caleta |

No son tres productos. Es **un motor con tres lentes**: cambian las fuentes, las capas del mapa y los indicadores; el flujo, la interfaz y las garantías son los mismos.

**Relación con el [plan maestro de PropIA](ideas/03-propia.md):** PropIA es el motor (un agente para todo Chile, con registro de fuentes y certeza ✔ ≈ ?). Lo que viene son tres lentes de ese motor para la demo. La pregunta «¿qué viene y cómo me cambia la vida?» es una de las dudas de PropIA, llevada a la industria y al mar, donde el riesgo no es solo urbanístico.

## Qué toma de cada idea del equipo

| Idea | Autor | Qué se lleva al mashup | Qué se deja |
|---|---|---|---|
| **Ficha Territorial** | Rodrigo | La **base**: chatbot al estilo America.gov, mapa y ficha **dentro de la respuesta**, organismo responsable por dato, citas verificadas con chile-law, «¿A quién le pregunto?» | Plusvalía y SUBTEL quedan como tarjetas opcionales de la lente Ciudad |
| **Carga de Barrio** | Rodrigo | El **efecto acumulado**: sumar todos los proyectos y mostrar en cuál se cruza la línea, con estándares **SIEDU** | Isócronas a pie (si no alcanza el tiempo, radio fijo) |
| **PropIA · plan maestro** | Diego | El **motor para todo Chile**: el agente elige las fuentes según el lugar, con un **registro de fuentes** (sumar un territorio es agregar una fila) y **niveles de certeza ✔ ≈ ?** («sin dato» nunca es «sin riesgo»). Los **perfiles** (busco dónde vivir · vivo aquí · construyo o invierto · municipio), **«A mí me pasa»**, **«Vigilar esta cuadra»** y el agente que muestra en vivo qué fuente revisa. La sección **«¿Es un lugar seguro?»** con las áreas de riesgo de GeoIDE (✔ probado en Antofagasta). **Estación Central** como demo urbana | El mapa de la comuna por perfil y la contaminación visual (los recorta el mismo plan maestro) |
| **¿Y mi obra?** | Jorge | **Papel, Calle y Cielo**: (1) BIP + Mercado Público para las obras públicas de la zona; (2) **reportes de vecinos por voz** en el mapa; (3) **Sentinel-2 antes y después**, que en minería y salmoneras vale aún más. El **semáforo con nivel de confianza** | El seguimiento del atraso de cada obra como producto central (queda como capa de la lente Ciudad) |
| **Letrero Claro** | Rodrigo | La **foto como entrada**: sacarle foto al letrero de una obra o al cartel de una concesión y que el chat la reconozca | La firma colectiva (queda como borrador de observación o reclamo) |
| **Flujo ideal (#9)** | Equipo | Agente de contexto que pregunta cuando falta información, investigador que guarda lo que encuentra, **secretario por voz** que narra los hallazgos (ElevenLabs) | El grafo de investigación completo (roadmap) |

## Qué hace la app

```
1. PREGUNTA    texto, voz o foto · «vivo en Mejillones, ¿qué pasa con mi barrio?»
2. CONTEXTO    el agente detecta la lente (ciudad · industria · mar) y el lugar; si falta algo, pregunta (perfil, dirección)
3. PROYECTOS   busca lo que viene en un radio: aprobado, en trámite, en construcción, sancionado
4. INDICADORES calidad de vida en tres escenarios: HOY · CON LO APROBADO · CON TODO LO EN TRÁMITE
5. CRUCE       lo que prometió cada proyecto (RCA) vs. lo que el Estado le fiscalizó y sancionó (SMA)
               + reportes de vecinos (Calle) + imagen satelital antes/después (Cielo)
6. RESPUESTA   texto en simple + mapa con capas + ficha + citas ✔ + «lo que no sabemos»
7. ACCIÓN      «¿A quién le pregunto?»: borrador de observación en el SEIA, solicitud de transparencia
               o denuncia a la SMA. La persona lo revisa y lo envía ella
```

**El chat maneja el mapa**: cada respuesta prende capas, hace zoom y marca proyectos. Una pregunta de seguimiento («¿y esa salmonera ha sido sancionada?») vuelve a mover el mapa.

### Tablero de calidad de vida (el mismo para las tres lentes)

| Dimensión | Ciudad | Industria y minería | Mar y acuicultura |
|---|---|---|---|
| **Aire** | Tráfico y ruido de ejes | MP10, MP2,5 y SO₂ (SINCA) contra la norma | n/a |
| **Agua** | Factibilidad sanitaria, matrices | Derechos de agua (DGA), desaladoras | Calidad del agua y del fondo marino (INFA) |
| **Verde y ecosistema** | m² de área verde por habitante (SIEDU) | Áreas protegidas, humedales | Áreas protegidas y ECMPO (Ley Lafkenche) |
| **Servicios** | Colegios, CESFAM, transporte (SIEDU) | Salud y vivienda para la población que llega | Caletas, conectividad |
| **Trabajo** | Comercio local | Empleo comprometido en la RCA | Pesca artesanal (registro de SERNAPESCA) vs. empleo salmonero |
| **Fiscalización** | Contraloría y fallos (Croma) | Sanciones y procedimientos SMA | Sanciones SMA, antibióticos y mortalidades (SERNAPESCA) |

Cada celda muestra **valor, estándar o norma de referencia, fuente, fecha, organismo responsable y nivel de certeza** (de PropIA):
- ✔ dato oficial del punto y vigente;
- ≈ aproximado: zona general, capa más vieja que el último plan conocido o valor leído de un PDF;
- ? no hay dato público; se ofrece la solicitud de transparencia.

Hay una fila más, **Riesgos del lugar**: áreas de riesgo del plan regulador (GeoIDE, 16 regiones), tsunami en la costa (SHOA) y remoción en masa (SERNAGEOMIN). Pesa en las tres lentes: quebradas en Antofagasta y tsunami en Mejillones y Calbuco.

**Lo que sigue después de la respuesta** (de PropIA): «A mí me pasa» (el vecino marca cómo lo afecta, con QR) y «Vigilar esta cuadra» (aviso si aparece un proyecto nuevo, una sanción o un cambio del plan; reutiliza la vigilancia diaria de leyes).

### Escenarios, no predicciones

La proyección se muestra como **Hoy → Con lo aprobado → Con todo lo en trámite**, con el **efecto acumulado** de Carga de Barrio: en qué proyecto se cruza el estándar. Nunca «va a empeorar»: «con estos 7 proyectos aprobados, las áreas verdes bajan de X a Y m² por habitante; el estándar SIEDU es Z».

## Datos por lente (marcar ✔ cuando se pruebe)

| Lente | Fuente | Qué da | Estado |
|---|---|---|---|
| Todas | **SEIA** (e-seia) | Proyectos por comuna: estado, tipo, titular, inversión | ✔ Endpoint JSON `buscarProyectoResumenAction.php` sin clave (receta en #42). Sin coordenadas: se unen con la SMA por `IdSea` |
| Todas | **SMA · SNIFA** | Unidades fiscalizables con lat/lon e `IdSea`, sancionatorios con multa en UTA, fiscalizaciones | ✔ CSV en carpetas públicas de Drive, al 05-12-26 (receta en #42) |
| Todas | **chile-law** (Ley Chile, Contraloría, Corte Suprema vía Croma) | Ley 19.300, LGUC, LGPA, RAMA; dictámenes y fallos por comuna | ✔ Integrado |
| Todas | **Censo 2024** (INE) | Población y hogares por manzana o comuna | Por verificar |
| Todas | **BIP + Mercado Público** (idea de Jorge) | Obras públicas de la zona y sus licitaciones | Ticket de Mercado Público por pedir (Clave Única) |
| Todas | **Sentinel-2** (Copernicus) | Imagen antes y después de 1 sitio por lente | Extra; preparar de antemano |
| Ciudad | **INE** permisos de edificación georreferenciados | Edificios que vienen | Por verificar |
| Todas | **GeoIDE MINVU** (`IPT`, 76 servicios) | PRC de las 16 regiones, PRI, metropolitanos, límites urbanos, **áreas de riesgo** | ✔ Probado por Diego. Ojo: en Estación Central la capa cita el Decreto 301 de 1993, no el PRC de 2025 → ≈ y se dice |
| Ciudad | **Croma · Red Movilidad** | Paraderos y recorridos | ✔ Probado |
| Ciudad | **SIEDU**, OSM, MINEDUC, DEIS | Estándares, áreas verdes, colegios, salud | Por verificar |
| Industria | **SINCA** (MMA) | Calidad del aire por estación | Por verificar que haya estación en Mejillones |
| Industria | **SERNAGEOMIN** | Faenas y depósitos de relaves | Por verificar |
| Industria | **DGA** | Derechos de agua | Por verificar |
| Mar | **SUBPESCA** | Concesiones de acuicultura (capa geográfica), ECMPO | Por verificar |
| Mar | **SERNAPESCA** | INFA, mortalidades, uso de antimicrobianos, caletas | Por verificar |

**Regla:** se precarga **un lugar por lente** (Estación Central, Mejillones, Calbuco) a archivos de datos. En la demo solo se consulta; en vivo van el chat y Croma. Ningún número sin fuente y fecha.

## Stack

Se construye sobre lo que ya existe y no se abre un frontend nuevo:

- **Interfaz:** el chatbot «Chile Claro» (`chatbot/`, rama `feat/chatbot`). Su contrato ya trae `mapa`, `ficha` y `accion`; se le suman `lente`, capas GeoJSON, escenarios y «promesa vs. historial».
- **Agente:** `hif.agente` (Claude con herramientas) + **chile-law** para citas verificadas.
- **Herramientas nuevas:** `buscar_proyectos`, `indicadores`, `fiscalizacion`, `reportes_vecinos`, `imagen_satelital`, publicadas también por MCP para que el jurado las use desde su Claude.
- **Datos:** Python (GeoPandas) → GeoParquet/GeoJSON por lente en `data/lentes/`.

## Cómo encaja con la rúbrica

| Criterio | Peso | Por qué suma |
|---|---|---|
| Impacto | 35% | Tres territorios y tres tipos de comunidad (urbana, industrial, costera), no solo Santiago |
| Creatividad | 25% | Promesa (RCA) vs. historial (SMA) + efecto acumulado + Papel, Calle y Cielo |
| Funcionalidad | 25% | Mismo flujo de punta a punta en tres lugares reales, con caché de respaldo |
| Complejidad técnica | 15% | Agente con herramientas y MCP, datos geoespaciales de varias fuentes, citas verificadas con código, satélite |

## Lo que nos preocupa

- **Alcance.** Tres lentes en una noche es mucho. Orden de prioridad: Ciudad completa → Industria → Mar. Si no alcanza, la tercera lente va con datos precargados y menos indicadores.
- **SEIA y SMA no están en Croma.** Es lo primero que se verifica esta noche.
- **CChC auspicia.** Se presenta como información para decidir y participar a tiempo, no para frenar proyectos: la ficha también muestra lo que cada proyecto aporta (empleo, mitigaciones, obras).
- **Que se lea como acusación.** Distinguir siempre dato oficial, reporte de vecinos (no verificado) e inferencia satelital (indicativa).
- **Datos personales (Ley 21.719, vigente).** Reportes anonimizados; la dirección no se le pasa al modelo.

Issues: épica y una por caso en GitHub, etiqueta `lo-que-viene`.
