# Idea 3 · «PropIA»: ¿qué te pueden construir al frente?

**Autor:** Diego · **Track:** Sociedad, Ciudades y Territorio

## La historia

Comprar una vivienda es la decisión más cara que toma una persona, y la toma pocas veces y con poca información. En Estación Central miles de personas compraron sin saber qué se podía construir al lado. La comuna estuvo más de 40 años sin plan regulador propio, y en ese vacío aparecieron los «guetos verticales» (por ejemplo, Coronel Souper 3202: 42 pisos y 1.131 departamentos).

Hoy la norma cambió. El primer Plan Regulador Comunal se promulgó con el Decreto Alcaldicio N° 709 (15 de julio de 2025), fija un máximo de 12 pisos y la Corte de Apelaciones lo validó en agosto de 2026. Pero ya hay una nueva norma nacional en litigio en el Tribunal Constitucional que, según el municipio, podría volver a permitir edificios hiperdensos. Una persona común no va a seguir eso por su cuenta.

## Qué hace la app

PropIA es una **plataforma web** con un agente que investiga una propiedad por ti antes de que firmes. Se abre desde el celular o el computador, sin instalar nada.

1. **Entrevista al usuario.** Define un perfil con objetivos claros y zona de búsqueda: ¿compras para vivir o para invertir?, ¿con hijos?, ¿dónde trabajas?
2. **Achica primero.** Con el perfil, reduce la búsqueda a las zonas que sirven.
3. **Luego expande según la necesidad.** Para cada dirección investiga:
   - la zona del plan regulador y la altura máxima permitida en la cuadra y alrededor;
   - los proyectos aprobados o en evaluación cerca;
   - las alertas normativas vigentes (por ejemplo, la norma en el Tribunal Constitucional);
   - los riesgos propios de la comuna: densificación, ruido de ejes como la Alameda, seguridad, comercio ilegal, proyectos de transporte.
4. **Informe en simple** que responde: «¿qué me pueden construir al frente y qué riesgo tiene este lugar que nadie me contó?».
5. **Distinción de problemas para distintos usuarios.** El mismo lugar se lee distinto según el perfil; el informe prioriza lo que le importa a cada uno.

**Usuario:** persona natural que compra una vivienda para vivir.
**Alcance de la demo:** una comuna, Estación Central.

## La plataforma web

Un sitio web pensado primero para el celular: la persona lo abre en la visita al departamento, con el corredor al lado. Para la demo no pide cuenta; cada informe queda en un link propio que se puede guardar o compartir.

| Pantalla | Qué ve el usuario |
|---|---|
| **Inicio** | La pregunta «¿Qué te pueden construir al frente?», un campo para la dirección y el botón «Empezar» |
| **Entrevista** | Un chat corto con el agente (3 a 5 preguntas): vivir o invertir, hijos, dónde trabaja, qué le preocupa |
| **Mapa de la comuna** | Estación Central con las zonas del plan regulador pintadas según el perfil: las que le sirven, destacadas; las demás, atenuadas |
| **Ficha de la dirección** | La cuadra en el mapa, la altura máxima permitida alrededor, los proyectos cercanos como puntos y las alertas normativas vigentes. El agente muestra en vivo qué fuente está revisando |
| **Informe** | La respuesta en simple, ordenada según el perfil, con el enlace a cada fuente oficial. Se comparte por link o se descarga en PDF |

**Flujo de la demo (2 minutos):** dirección en Estación Central ▶ entrevista ▶ el mapa se achica a las zonas que sirven ▶ ficha de la dirección ▶ informe. Después se repite con otro perfil (inversionista) y la misma dirección da un informe distinto.

## Ideas sueltas de la lluvia de ideas

- **Denuncias:** foto por contexto (el usuario sube una foto y el agente entiende qué está viendo).
- Contaminación visual desde Google Maps / Street View.
- La versión original incluía riesgos por zona del país (zona centro: planes reguladores y de construcción; zona sur: aluviones, heladas). Se descartan para la demo porque no aplican a Estación Central, pero muestran cómo escala.

## Datos

| Qué | De dónde | Estado |
|---|---|---|
| Plan Regulador Comunal de Estación Central | Decreto Alcaldicio N° 709 (2025), planos de zonificación | Por verificar si existe en formato procesable (shapefile / GeoJSON) o solo PDF |
| Proyectos en evaluación ambiental | SEIA | Por verificar |
| Permisos de edificación | INE / DOM municipal | Por verificar |
| Alertas normativas | Prensa, Tribunal Constitucional, Diario Oficial | Por verificar |
| Paraderos y metro | Croma (Red Movilidad) | Ya probado en otra idea del equipo |

## Por qué nos gusta

- El problema es real, documentado y fácil de contar en 30 segundos.
- La comuna tiene un plan regulador nuevo y una incertidumbre normativa actual: el agente tiene algo concreto que vigilar.
- Se complementa con las otras ideas: «Carga de Barrio» calcula si el barrio aguanta y PropIA lo traduce a la decisión de una persona.

## Lo que nos preocupa

- **Usuario por validar.** En Estación Central buena parte de los departamentos se compra para arrendar. Si la mayoría arrienda, cambian el usuario y las preguntas de la entrevista.
- **Frecuencia.** Una persona compra pocas veces en la vida. Sirve para la hackathon, pero el modelo de negocio no puede depender de que vuelva.
- **CChC auspicia.** Presentarlo como información para decidir, no como herramienta para frenar edificios.
- **Escala.** Acotar a una comuna está bien para la demo, pero el pitch tiene que mostrar cómo se replica: cada comuna tiene su plan regulador y las fuentes son las mismas.
- **Datos.** Si el plan regulador solo está en PDF, hay que digitalizar la zonificación esta noche.
- **Front nuevo.** Una plataforma web desde cero en una noche es un riesgo (la ficha territorial ya lo advierte). Por eso el stack es el mismo de «Carga de Barrio» y hay un recorte definido.

## Stack

Plataforma web: front en el navegador y una API que corre el agente. Reutiliza el stack de «Carga de Barrio» y el agente con citas verificadas de `hif/`.

| Parte | Herramienta |
|---|---|
| Preparar datos (una vez) | Python + GeoPandas: zonificación del PRC de Estación Central ▶ GeoParquet |
| Consultas por punto | DuckDB con extensión `spatial` (zona del PRC, proyectos en un radio); GeoIDE MINVU para la zona del PRMS |
| Agente | Claude con el loop de `hif/agente.py`: entrevista, investigación e informe. La normativa se consulta en el MCP chile-law, así que toda cita se verifica contra el texto oficial |
| API | FastAPI: `POST /perfil`, `GET /ficha?lat=&lon=` e `/informe` con streaming (SSE) para mostrar al agente trabajando |
| Front | Vite + React + TypeScript, pensado para celular |
| Mapa | MapLibre GL |
| Perfiles e informes | SQLite (cada informe con su link) |
| Publicar | ngrok con el dominio fijo del equipo, o Cloudflare Tunnel |

**Recorte si se complica:** sin mapa de la comuna (solo la ficha de la dirección) y el informe sin streaming. Si el front no llega, la misma API se muestra desde una página de la app Streamlit de `laleyclara/`.
