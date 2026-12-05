# Idea: Ficha Territorial

> Track 01 · **Sociedad, Ciudades y Territorio**: *«La información con que se planifican las ciudades está dispersa y es ilegible. Construye software que la ordene y la haga entendible.»*
>
> Lámina del track: [docs/track/track-01-sociedad-ciudades-territorio.png](../docs/track/track-01-sociedad-ciudades-territorio.png) · Rúbrica: [docs/track/rubrica-evaluacion.png](../docs/track/rubrica-evaluacion.png)

## En corto

**Ficha Territorial** es una webapp. Le das una dirección y te explica en simple tres cosas:
- qué normas rigen sobre ese terreno;
- quién vive ahí;
- cómo está cambiando el barrio.

**El problema:** la información con que se planifica la ciudad está repartida entre leyes, planes reguladores y bases de datos públicas, y hoy nadie la puede leer junta.

**Cómo lo resuelve:** con agentes de IA que hacen cuatro cosas:
- consultan las fuentes oficiales;
- cruzan los datos con la ley;
- verifican cada cita contra el texto vigente;
- dicen qué organismo responde por cada dato.

Se construye sobre lo que ya tenemos: **chile-law** (el MCP) y **La Ley Clara**.

---

## Preguntas prácticas

### ¿Qué es Ficha Territorial?
Una webapp con agentes de IA. El usuario busca una dirección o un rol del SII y la app le muestra:
- **un mapa** con su terreno;
- **una ficha** con los datos del terreno en tres capas: territorio, sociedad y ciudad;
- **una explicación en simple**, con citas legales verificadas, de lo que eso significa para él.

### ¿Qué problema viene a solucionar?
Para saber qué rige sobre un terreno hay que juntar fuentes que no se conectan entre sí:

| Fuente | Dónde está | Formato |
|---|---|---|
| Ley General de Urbanismo y Construcciones (LGUC) | Ley Chile (BCN) | Texto, con decenas de modificaciones y transitorios |
| Ordenanza General (OGUC) y circulares DDU | MINVU | Texto y PDFs |
| Plan Regulador Metropolitano o Intercomunal (PRM/PRI) | Seremi MINVU / GORE | Ordenanza en PDF y planos; algunas capas en GeoIDE |
| Plan Regulador Comunal (PRC) | Cada municipio | PDFs y planos, sin un repositorio central |
| Dictámenes y fallos | Contraloría, tribunales | Texto |
| Rol, avalúo y destino del predio | SII | Consulta por rol |
| Población, hogares y edades | INE (Censo 2024) | Bases descargables |
| Permisos de edificación | INE (con lo que declaran las DOM) | Bases semestrales georreferenciadas |

El único documento que reúne esto para un terreno es el **Certificado de Informaciones Previas (CIP)**, del art. 116 de la LGUC. Hay que pedírselo a la Dirección de Obras Municipales (DOM).

El **Portal IPT** del MINVU (Circular DDU 526, de agosto de 2025) **solo enlaza** a los procesos de cada municipio. No centraliza las normas.

**Resultado:**
- **El vecino** no sabe qué pueden construir al lado ni cómo opinar a tiempo.
- **El municipio chico** no tiene equipo para explicarlo.
- **El profesional** pierde días antes de pedir el CIP.
- **Una IA genérica** inventa artículos.

### ¿Mediante qué lo soluciona?
Mediante **agentes de IA con herramientas (MCP)** que hacen el trabajo de reunir y cruzar la información:
- **Buscan:** deciden qué fuentes consultar según la pregunta.
- **Cruzan:** unen la zona del plan regulador con los artículos de la ley que la rigen.
- **Verifican:** un control hecho con código, no con el modelo, descarta toda cita que no esté literal en el texto oficial vigente.
- **Explican:** responden en simple, según el perfil del usuario.
- **Accionan:** redactan la solicitud que corresponda (CIP, transparencia u observación a un plan). La persona la revisa y decide si la envía.

### ¿Cómo se le muestra al usuario final? ¿Un mapa, una imagen, un texto?
Combina las tres cosas en una sola pantalla: **mapa interactivo + tarjetas con datos + texto explicativo**.

```
┌────────────────────────────┬──────────────────────────┐
│  🔍 Buscar dirección o rol │  FICHA                   │
│                            │  ▸ Territorio            │
│        MAPA                │    Zona PRMS · uso       │
│   • tu terreno marcado     │    Predio SII · m² · rol │
│   • zona del plan coloreada│  ▸ Sociedad              │
│   • permisos cercanos      │    Población · hogares   │
│   • paraderos              │  ▸ Ciudad                │
│                            │    Permisos · transporte │
├────────────────────────────┴──────────────────────────┤
│ 💬 ¿Qué significa esto para mí?                        │
│  Explicación en simple con citas [LGUC art. X ✔]       │
│  [¿A quién le pregunto?] → borrador de solicitud       │
└───────────────────────────────────────────────────────┘
```

| Elemento | Qué muestra |
|---|---|
| **Mapa** (la entrada) | El terreno marcado, la zona del plan regulador pintada por colores, los permisos de edificación cercanos y los paraderos |
| **Ficha** | Tarjetas cortas por capa. Cada dato lleva su **fuente, su fecha y el organismo responsable** |
| **Texto** | El agente responde en lenguaje simple. Cada cita lleva un ✔ que, al hacer clic, abre el artículo oficial |
| **Acción** | El botón **«¿A quién le pregunto?»** redacta la solicitud que corresponda (CIP, transparencia u observación) para que el usuario la revise y la envíe |

Frase para la presentación: **«Ves tu terreno en el mapa, entiendes qué rige en la ficha y le preguntas lo que quieras al agente.»**

### ¿Para quién es?

| Rol | Quién | Qué necesita | Qué le da la ficha |
|---|---|---|---|
| **Usuario principal** | Vecino/a y junta de vecinos | Saber qué pueden construir al lado de su casa, qué debe aportar un proyecto al barrio y cuándo opinar sobre un cambio al plan | La ficha en simple, con citas, y a quién preguntarle |
| **Cliente institucional** | Municipio, en especial uno chico sin equipo de mapas (DOM, Asesor Urbanista, SECPLAN) | Atender consultas antes del CIP y ver su comuna en datos | Una herramienta de atención al público y un diagnóstico del territorio |
| **Usuario profesional** | Arquitectos, pequeñas inmobiliarias y socios CChC | Una prefactibilidad rápida: zona, predio y entorno | La primera mirada del terreno en minutos, antes del CIP |
| **Secundarios** | Concejales, consejeros regionales, prensa, academia | Fundamentar decisiones y reportajes | Datos con fuente oficial y fecha |

### ¿Qué facilita?
En una frase: **convierte en una consulta de minutos lo que hoy toma días de PDFs, trámites y abogados, y deja claro quién responde por cada dato.**

| Para | Antes | Con Ficha Territorial |
|---|---|---|
| **Vecino / junta de vecinos** | Leer PDFs, pedir el CIP o recurrir a un abogado | Entender en minutos qué rige en su barrio, participar a tiempo en las consultas del plan y saber a quién reclamar |
| **Municipio (DOM, SECPLAN)** | Atender consultas repetidas una por una, sin equipo para analizar mapas | Atención al público en autoservicio, menos consultas básicas en la DOM y apoyo para los informes de monitoreo de la Ley 21.807 |
| **Arquitecto / inmobiliaria pyme** | Días de recopilación antes de evaluar un terreno | Una prefactibilidad inicial en minutos, con citas para fundamentar |
| **Concejo / GORE / prensa** | Datos sueltos sin fuente | Decisiones y reportajes con fuente oficial y fecha |
| **Agentes de IA** | Inventan artículos | Consultan normativa y territorio verificados vía MCP |

### ¿Quiénes son los actores responsables?
Cada dato en pantalla muestra **qué organismo responde por él**. Ningún dato queda sin un responsable con nombre.

| Capa | Información | Responsable | Rol |
|---|---|---|---|
| Normativa | LGUC y leyes | **Congreso**; las publica la **BCN** (Ley Chile) | Dicta y publica la ley |
| Normativa | OGUC y circulares DDU | **MINVU** (División de Desarrollo Urbano) | Reglamenta e interpreta |
| Normativa | Dictámenes | **Contraloría** | Interpreta la ley y revisa la legalidad de los actos |
| Territorio | PRM/PRI (por ejemplo, el PRMS) | La **Seremi MINVU** lo elabora y consulta a los municipios; la consulta pública requiere acuerdo previo del **consejo regional**; el **Gobierno Regional** continúa su aprobación según su ley orgánica (LGUC art. 36) ✔ | Planificación intercomunal |
| Territorio | PRC y Plan Seccional | El **municipio** lo elabora; el **Gobierno Regional** opina; la **Seremi MINVU** emite un informe técnico; hay participación ciudadana; el **Concejo Municipal** lo aprueba (LGUC art. 43) ✔ | Planificación comunal |
| Territorio | CIP, permisos y recepciones | **DOM** del municipio | Aplica la norma a cada terreno |
| Territorio | Portal IPT, GeoIDE | **MINVU** | Publica el estado de los planes y sus capas |
| Territorio | Rol, avalúo y destino | **SII** | Catastro fiscal |
| Territorio | Riesgo | **SENAPRED**, **SHOA**; estudios de riesgo de cada PRC | Amenazas y zonas de riesgo |
| Sociedad | Censo 2024 | **INE** | Población y hogares |
| Ciudad | Permisos de edificación | **INE**, con datos que declaran las DOM | Dinámica de construcción |
| Ciudad | SIEDU/SIET | **CNDU** con el **INE** | Indicadores urbanos |
| Ciudad | Transporte | **DTPM / Red Movilidad** | Paraderos y recorridos |
| Producto | Ficha y explicación | **Nosotros** | Ordenar, verificar y explicar, sin reemplazar el CIP ni dar asesoría legal |

✔ Verificado con chile-law el 5-dic-2026 en los arts. 36 y 43 de la LGUC, ambos modificados por la Ley 21.807 (D.O. 16-02-2026).

**Cómo se aprueba un PRC (art. 43 LGUC):**
1. El municipio elabora el anteproyecto con su informe ambiental.
2. El Gobierno Regional opina (30 días).
3. La Seremi MINVU revisa y emite un informe técnico (20 días hábiles).
4. El concejo acuerda iniciar la participación ciudadana:
   - información a los vecinos, con un resumen ejecutivo en lenguaje claro en el sitio municipal;
   - audiencias públicas en los barrios más afectados;
   - consulta al consejo comunal de organizaciones de la sociedad civil;
   - exposición de al menos 30 días;
   - observaciones escritas hasta 30 días después de la última audiencia.
5. El concejo se pronuncia en un máximo de 60 días y resuelve cada materia impugnada. **Si no se pronuncia, el plan se entiende aprobado.**

Es una oportunidad de producto: la ficha puede mostrar **en qué etapa está el plan de esa comuna y hasta cuándo se pueden presentar observaciones**. El agente ayuda a redactar una observación fundada con citas.

### ¿Cómo se cruza con las regulaciones y normas legales?

| Norma | Qué hace el software con ella |
|---|---|
| **LGUC** (DFL 458) y **OGUC** | Son la base del análisis. Cita sus artículos con la versión vigente y los transitorios de las leyes que la modifican (20.958, 21.718, 21.442) |
| **Art. 116 LGUC (CIP)** | **No lo reemplaza.** La ficha es orientativa. Para un trámite, el agente prepara la solicitud del CIP |
| **Planes reguladores (PRM/PRI/PRC)** | Muestra la zona y explica su norma, con un enlace al instrumento oficial |
| **Ley 21.807 (2026)**, que moderniza la planificación territorial | Exige informes de monitoreo de los planes cada dos años. La vista agregada de una comuna (permisos, población, cambios) sirve de insumo |
| **Ley 21.078** (transparencia del mercado del suelo) | Va en la misma dirección: hace legible y pública la información del suelo |
| **Ley 20.285** (acceso a la información pública) | Cuando un dato no existe, el agente redacta la solicitud de transparencia |
| **Participación ciudadana en los planes** | Avisa cuándo un plan está en consulta y ayuda a fundamentar las observaciones con citas |
| **Datos personales** (Ley 19.628, modificada por la **Ley 21.719**, **vigente desde el 1-dic-2026** ✔) | Usa datos agregados (Censo por manzana) y del predio, nunca del propietario. No perfila personas |
| **Límite de responsabilidad** | Explica y cita, **sin dar asesoría legal**. Cada respuesta lo indica |

---

## Cómo funciona el software (detalle)

### Flujo de una consulta
Ejemplo: *«Vivo en [dirección]. ¿Pueden construir un edificio de 10 pisos al lado?»*

1. **Interfaz web.** El usuario escribe la dirección o el rol, elige su perfil (vecino, municipio o profesional) y hace su pregunta.
2. **Agente orquestador.** Interpreta la pregunta y **decide qué herramientas llamar**. No sigue un guion fijo:
   - una pregunta sobre altura lleva a la zona del plan y a la OGUC;
   - una sobre aportes lleva a los arts. 175 a 179 de la LGUC y al transitorio de la Ley 20.958.
3. **Herramientas MCP.** El agente las llama para traer los datos (tabla abajo).
4. **Cruce.** Une los datos con la norma. Por ejemplo, de «la zona X del PRMS permite el uso Y» pasa a qué artículos de la LGUC y la OGUC rigen y si Contraloría los ha interpretado (`chile_law_in_practice`).
5. **Verificador** (código, no el modelo):
   - una cita que no está literal en el texto oficial vigente **no se muestra**;
   - un dato sin fuente ni fecha **no entra a la ficha**.
6. **Ficha y explicación.** Arma las tres capas y el texto «¿Qué significa esto para mí?», adaptado al perfil.
7. **Acción («¿A quién le pregunto?»).** Identifica al organismo responsable y **redacta** la solicitud: el CIP a la DOM, una solicitud de transparencia o una observación al plan. **El agente nunca envía nada solo.**

### Componentes

| Componente | Qué hace | Estado |
|---|---|---|
| **chile-law** (`hif/servidor_mcp.py`) | 8 herramientas MCP sobre la LGUC, las leyes que la modifican, los dictámenes y los fallos, con `verify_citation` | ✅ Existe |
| **La Ley Clara** (`laleyclara/`) | App Streamlit que explica con citas verificadas («Explícame», «Verifica esto», «Pregúntale al Estado») | ✅ Existe |
| **Vigilancia de leyes** | Workflow diario: detecta versiones nuevas y borra las respuestas cacheadas de esa ley | ✅ Existe |
| `zona_plan` | Zona del PRMS en una coordenada (GeoIDE MINVU, `IPT/PRMS/MapServer`) | 🔨 Por construir |
| `predio` | Rol, avalúo, destino y superficies (SII Mapas vía Croma, 10 créditos por consulta) | 🔨 Por construir |
| `manzana` | Población, hogares y edades (Censo 2024, prefiltrado a la comuna piloto) | 🔨 Por construir |
| `entorno` | Permisos de edificación del INE en un radio de 500 m y paraderos (Red Movilidad vía Croma) | 🔨 Por construir |
| **Página «Ficha Territorial»** | Mapa (folium/pydeck), tarjetas por capa y chat con el agente | 🔨 Por construir |
| **«¿A quién le pregunto?»** | Borrador de solicitud según el organismo responsable; reutiliza «Pregúntale al Estado» | 🔨 Adaptar |

### Abierto a otros agentes
Las herramientas nuevas se publican en el mismo servidor MCP que chile-law. Cualquier agente (Claude, entre otros) consulta normativa **y** territorio con las mismas garantías. En la mesa, el jurado lo conecta desde su propio Claude con el QR.

---

## Fuentes de datos

| Capa | Fuente | Qué da | Acceso |
|---|---|---|---|
| Territorio | GeoIDE MINVU, `IPT/PRMS/MapServer` | Zona del PRMS en un punto: uso preferente, permitidos y prohibidos, y artículos de la ordenanza del PRMS que aplican; también límite urbano y riesgo | ✔ REST ArcGIS sin clave; consulta por punto probada; JSON, GeoJSON y PBF (detalle abajo) |
| Territorio | Croma · SII Mapas | Predio por rol: avalúo, destino, superficies, punto en el mapa | API, 10 créditos. **Cachear** |
| Territorio | Estudios de riesgo de PRC, cartas de tsunami del SHOA, visor de SENAPRED | Riesgo de inundación y tsunami | Disperso, sin una descarga nacional encontrada |
| Normativa | chile-law (Ley Chile, Contraloría y PJUD vía Croma) | Ley, dictámenes y fallos con citas verificadas | ✅ Ya integrado |
| Sociedad | Censo 2024 (INE) | Población y hogares por manzana | Descarga (Parquet) |
| Ciudad | SIEDU / SIET (CNDU–INE) | Indicadores urbanos por comuna | Web y descarga |
| Ciudad | INE · permisos de edificación georreferenciados | Construcción reciente, semestral desde 2011 | Geodatos Abiertos INE |
| Ciudad | Croma · Red Movilidad | Paraderos cerca de un punto | API |

### GeoIDE PRMS: lo que probamos (5-dic-2026)
- **Servicio:** `https://geoide.minvu.cl/server/rest/services/IPT/PRMS/MapServer`
  - capacidades `Map, Query, Data`;
  - formatos JSON, GeoJSON y PBF;
  - hasta 2.000 registros por consulta;
  - no pide clave.
- **Capas:**

  | id | Capa |
  |---|---|
  | 0 | Resguardo (línea) |
  | 1 | Resguardo (polígono) |
  | 2 | Riesgo de quebradas |
  | 3 | Riesgo |
  | 4 | Rural |
  | 5 | **Uso de suelo** |
  | 6 | **Límite urbano** |

- **Consulta por punto** (capa 5):

  ```
  GET .../MapServer/5/query?geometry=<lon>,<lat>&geometryType=esriGeometryPoint&inSR=4326
      &spatialRel=esriSpatialRelIntersects&outFields=*&returnGeometry=false&f=json
  ```

  Campos útiles:
  - `NOMBRE`: nombre de la zona;
  - `UPREF`: uso preferente;
  - `UPERM`: usos permitidos;
  - `UPROH`: usos prohibidos;
  - `NORMA`: artículos de la ordenanza del PRMS que aplican;
  - `PRMS`: indica si la norma de detalle la fija el PRC;
  - `URL`: enlace al decreto.
- **Ejemplos reales:**
  - Plaza de Armas: «Zona Habitacional Mixto», con `PRMS = "1994/ PRC comunales"`.
  - Un punto en Maipú: «Zona Urbanizable Condicionada ZUC».
- ⚠️ **Límite:** en el área urbana consolidada el PRMS solo da la zona general. La norma fina del terreno (altura, densidad, constructibilidad) está en el **PRC** de cada comuna. Por eso la demo usa una comuna piloto. La ficha debe decirlo: «la norma de detalle la fija el PRC de [comuna]; pide el CIP para certeza».

---

## Alcance para la demo (hasta el domingo 13:00)

**Alcance honesto:** Región Metropolitana (el PRMS está en GeoIDE) y **una comuna piloto**. Los PRC de todo el país quedan como «qué sigue».

### Imprescindible (MVP)
- **R1.** Buscar por dirección o rol, obtener la coordenada y la comuna, y mostrar el mapa.
- **R2.** Territorio: zona del PRMS (GeoIDE) y predio (SII vía Croma).
- **R3.** Sociedad: indicadores de la manzana a partir del Censo 2024, prefiltrado a la comuna piloto.
- **R4.** Ciudad: permisos de edificación del INE en un radio de 500 m y paraderos (Croma).
- **R5.** Explicación con chile-law y La Ley Clara, a partir de la zona y el destino, con citas verificadas.
- **R6.** Cada dato con fuente, fecha, enlace y organismo responsable.
- **R7.** Caché y plan B: de 3 a 5 direcciones de la demo precargadas, con respuestas en caché.

### Deseable
- Comparar dos direcciones.
- Elegir el perfil (vecino, municipio o profesional).
- Exportar la ficha.
- El botón «¿A quién le pregunto?» con borrador de solicitud.

### Fuera de alcance
- Emitir un CIP oficial.
- Calcular la cabida.
- PRC nacionales.
- Asesoría legal.

### Stack sugerido
Agregar una página **«Ficha Territorial»** a la app Streamlit de `laleyclara/`, con folium o pydeck para el mapa. Reutiliza todo lo que existe; un frontend nuevo en 24 horas es un riesgo.

---

## Cómo encaja con la rúbrica

| Criterio | Peso | Por qué suma |
|---|---|---|
| **Impacto** | 35% | Lo que hoy cuesta un CIP o días de PDFs se vuelve una consulta de minutos para vecinos y municipios. Apoya la participación ciudadana y el monitoreo de la Ley 21.807 |
| **Creatividad** | 25% | Junta norma, predio y personas en una sola ficha, con un responsable por dato y agentes que actúan (redactan solicitudes) |
| **Funcionalidad** | 25% | Demo en vivo con direcciones reales; plan B con caché |
| **Complejidad técnica** | 15% | Agentes con herramientas MCP, datos geoespaciales y verificación de citas con código |

## Riesgos y mitigación

| Riesgo | Mitigación |
|---|---|
| GeoIDE o Croma no responden en la demo | Precargar las direcciones de la demo y responder desde caché |
| Créditos de Croma (SII cuesta 10 por consulta) | Cachear por rol; limitar la demo a la comuna piloto |
| Geocodificación de direcciones | Permitir también la búsqueda por rol; tener coordenadas precargadas |
| Que parezca asesoría legal o un CIP | Aviso visible en cada respuesta; enlace a la solicitud del CIP |
| Datos personales | Solo datos agregados y del predio; nunca del propietario |

## Verificaciones (5-dic-2026)

| Pendiente | Resultado | Cómo se verificó |
|---|---|---|
| Quién aprueba los planes | **PRC:** lo elabora el municipio y lo aprueba el Concejo Municipal, con informe técnico de la Seremi MINVU (art. 43). **PRI/PRM:** lo elabora la Seremi MINVU y lo remite al Gobierno Regional para su aprobación según su ley orgánica (art. 36) | chile-law, `chile_law_read` LGUC arts. 36 y 43 (modificados por la Ley 21.807) |
| Vigencia de la Ley 21.719 | **Vigente desde el 1-dic-2026.** El art. 1° transitorio dice «entrarán en vigencia el día primero del mes vigésimo cuarto posterior a la publicación» (publicada el 13-dic-2024) | chile-law, `chile_law_search_articles` y `verify_citation` (cita literal ✔) |
| GeoIDE PRMS | Consulta por punto sin clave; JSON, GeoJSON y PBF. Da la zona general; el detalle está en el PRC | Consulta directa al servicio (chile-law no cubre mapas) |

## Referencias
- Circular DDU 526 (Portal IPT): https://www.minvu.gob.cl/wp-content/uploads/2019/06/DDU-526-.pdf
- Portal IPT MINVU: https://www.minvu.gob.cl/elementos-tecnicos/planes-reguladores-2023/portal-de-instrumentos-de-planificacion-territorial/
- Ley 21.807 (BCN): https://www.bcn.cl/leychile/navegar?idNorma=1221500
- LGUC (BCN): https://www.bcn.cl/leychile/navegar?idNorma=13560
- Ley 21.719 (BCN): https://www.bcn.cl/leychile/navegar?idNorma=1209272
- GeoIDE MINVU, PRMS: https://geoide.minvu.cl/server/rest/services/IPT/PRMS/MapServer
- INE Geodatos Abiertos: https://www.ine.gob.cl/herramientas/portal-de-mapas/geodatos-abiertos
- INE, permisos de edificación: https://www.ine.cl/estadisticas/economia/edificacion-y-construccion/permisos-de-edificacion
- Croma, catálogo de Chile: [croma/chile.md](../croma/chile.md)
