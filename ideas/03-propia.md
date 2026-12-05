# Idea 3 · «PropIA»: ¿qué te pueden construir al frente?

**Autor:** Diego · **Track:** Sociedad, Ciudades y Territorio

## La historia

Comprar una vivienda es la decisión más cara que toma una persona, y la toma pocas veces y con poca información. En Estación Central miles de personas compraron sin saber qué se podía construir al lado. La comuna estuvo más de 40 años sin plan regulador propio, y en ese vacío aparecieron los «guetos verticales» (por ejemplo, Coronel Souper 3202: 42 pisos y 1.131 departamentos).

Hoy la norma cambió. El primer Plan Regulador Comunal se promulgó con el Decreto Alcaldicio N° 709 (15 de julio de 2025), fija un máximo de 12 pisos y la Corte de Apelaciones lo validó en agosto de 2026. Pero ya hay una nueva norma nacional en litigio en el Tribunal Constitucional que, según el municipio, podría volver a permitir edificios hiperdensos. Una persona común no va a seguir eso por su cuenta.

## Qué hace la app

PropIA es un agente que investiga una propiedad por ti antes de que firmes.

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

## Stack

_Por definir. Puede reutilizar el de «Carga de Barrio» (GeoParquet + DuckDB spatial + FastAPI + React + MapLibre) más un agente LLM para la entrevista y el informe._
