# Idea 2 · «Carga de Barrio»: ¿aguanta tu barrio lo que viene?

> **Integrada en [PropIA · plan maestro](03-propia.md).** Aquí queda la propuesta original.

**Autor:** Rodrigo · **Track:** Sociedad, Ciudades y Territorio

## La historia

En un barrio se aprueba un edificio. Después otro, y otro. Cada uno por separado parece razonable, pero nadie suma lo que pasa cuando llegan los diez. De repente no hay cupo en el colegio, no hay hora en el consultorio y la micro pasa llena.

## Qué hace la app

1. Haces clic en cualquier punto del Gran Santiago.
2. La app delimita la zona a la que se llega en 15 minutos a pie.
3. Junta los edificios aprobados y en trámite de esa zona y calcula cuánta gente nueva va a llegar.
4. Muestra si alcanzan los **colegios, el consultorio, las plazas y el transporte**, comparado con los estándares oficiales chilenos (SIEDU).
5. **El giro:** un gráfico que muestra en qué edificio el barrio "se rebalsa". Ninguno por sí solo lo habría mostrado.
6. **La misma pantalla sirve para tres personas:**
   - al **vecino**, para saber si le va a afectar;
   - al **municipio**, para saber qué pedirle a cada proyecto y dónde invertir;
   - a la **inmobiliaria**, para saber qué mejorar para que su proyecto no genere rechazo.
7. Los vecinos marcan "a mí me pasa" (por ejemplo, "no consigo hora en el consultorio") y eso aparece en el mapa. En la demo, el jurado lo hace con un QR.

## Datos

| Qué | De dónde | Estado |
|---|---|---|
| Paraderos y metro | Croma (Red Movilidad) | ✅ Probado: 40 paraderos y el metro en 600 m de Metro San Alberto Hurtado |
| Colegios | MINEDUC, datos abiertos | Por verificar |
| Consultorios | DEIS + FONASA | Por verificar |
| Plazas y parques | OpenStreetMap | Por verificar |
| Población | Censo 2024 (INE) | Por verificar |
| Estándares | SIEDU (CNDU / INE) | Por verificar; no inventar umbrales |
| Edificios que vienen | SEIA + permisos INE + aportes de usuarios | Por verificar |

## Por qué nos gusta

- Nadie hace esa suma, así que es realmente nueva.
- Ayuda a todos y no ataca a nadie, lo que le cae bien a un jurado con la CChC.
- Toca lo que más le importa a la gente: colegios y salud.

## Lo que nos preocupa

- Se hace desde cero esta noche.
- Hay que conseguir y ordenar datos de varias fuentes; si no llegan, la demo queda coja.
- La lista de edificios queda incompleta (el SEIA solo trae los grandes), así que el total se presenta como "al menos".

## Stack

| Parte | Herramienta |
|---|---|
| Preparar datos (una vez) | Python + GeoPandas + OSMnx ▶ archivos GeoParquet |
| Consultas | DuckDB con extensión `spatial` |
| API | FastAPI (`GET /ficha?lat=&lon=`) |
| Front | Vite + React + TypeScript, pensado para celular |
| Mapa y gráficos | MapLibre GL + Recharts |
| Aportes y señales | SQLite |
| Publicar | Cloudflare Tunnel o ngrok con URL fija |

Recorte si se complica: un círculo de 1 km en vez de la zona a pie.

**Puntaje estimado:** Impacto 32/35 · Creatividad 20/25 · Funcionalidad 20/25 · Técnica 12/15 = **~84/100**

Spec completa: [../.plans/carga-de-barrio-spec.md](../../.plans/carga-de-barrio-spec.md)
