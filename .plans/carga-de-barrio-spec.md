# Especificación: «Carga de Barrio» · ¿aguanta tu barrio lo que viene?

Iteración 2, **desde cero** (entrevista `/interview` del 5-dic-2026, noche). No depende de chile-law ni de La Ley Clara.
Entradas: la rúbrica y los findings de [findings-2026-12-05.md](findings-2026-12-05.md).
Track: **Sociedad, Ciudades y Territorio**. Cierre: **domingo 6-dic, 10:30**. Equipo: 2 a 4 personas.

## 1. El problema

En Santiago cada edificio se aprueba solo. Ninguna oficina suma lo que traen **todos** los proyectos de un barrio sobre los mismos colegios, el mismo consultorio, las mismas plazas y los mismos buses. Los datos existen (Censo, MINEDUC, MINSAL, OpenStreetMap, Red), pero están en cinco lugares que no se hablan. Por eso el problema se ve recién cuando ya no hay matrícula ni horas en el CESFAM. Es lo que pasó en Estación Central.

## 2. Producto en una frase

Se marca un punto en el mapa (o un proyecto) y **Carga de Barrio** muestra cuánta gente nueva llega con los proyectos aprobados y en trámite de la zona, y si alcanzan los colegios, la salud, las áreas verdes y el transporte, medidos con los **estándares oficiales chilenos (SIEDU)**. Muestra también **en qué proyecto se cruza la línea**.

**Una ficha, tres lecturas** (enfoque *transparencia para todos*, pensado para un jurado con la CChC):
- **Vecino:** ¿esto me afecta?, ¿qué servicio se satura primero?
- **Municipio (SECPLA / DOM):** ¿qué mitigación exigir y dónde invertir?
- **Inmobiliaria:** ¿qué tendría que mitigar mi proyecto para que no lo frenen?

## 3. Puntaje esperado contra la rúbrica

| Criterio | Peso | Cómo lo ganamos |
|---|---|---|
| Impacto | 35% | Decisiones reales de 3 actores sobre servicios básicos (educación, salud) |
| Creatividad | 25% | **Efecto acumulado**: nadie suma los proyectos; las calculadoras miran de a uno |
| Funcionalidad | 25% | Clic en el mapa ▶ ficha en segundos, para cualquier punto del Gran Santiago |
| Complejidad técnica | 15% | Pipeline geoespacial real: 5 fuentes, isócronas a pie, estándares SIEDU, cálculo acumulado |

## 4. Decisiones de la entrevista

| Tema | Decisión |
|---|---|
| Usuario | Los tres en una sola ficha (vecino, municipio, inmobiliaria) |
| Servicios del MVP | Colegios · Salud (CESFAM) · Áreas verdes · Transporte |
| Giro creativo | **Efecto acumulado** de los proyectos aprobados y en trámite |
| Cobertura | **Gran Santiago** (34 comunas urbanas) |
| Fuente de proyectos | **Tres combinadas**: INE (tendencia comunal), SEIA (proyectos grandes con ubicación) y aportes de usuarios |
| Estándar de saturación | **SIEDU** (Sistema de Indicadores y Estándares de Desarrollo Urbano, CNDU/INE) |
| Stack | El equipo sabe Python + React y JS/TS (ver §7) |
| Participación | **Liviana**: «¿esto te pasa?» en cada servicio; el jurado la usa con un QR |

## 5. Flujo

```
1. ENTRADA     clic en el mapa · dirección (geocodificación) · o elegir un proyecto de la lista
2. ZONA        isócrona de 15 minutos a pie desde el punto (o radio de respaldo de 1 km)
3. PROYECTOS   proyectos dentro de la zona: SEIA + aportes de usuarios (+ permisos INE de la comuna como contexto)
               ▶ viviendas × personas por hogar de la comuna (Censo 2024) = población nueva, en orden de fecha
4. CARGA       para cada servicio: oferta actual vs. demanda actual + nueva, contra el estándar SIEDU
5. FICHA       semáforo por servicio · gráfico acumulado (eje X: proyectos en orden; Y: % de saturación)
               · «la línea se cruza con el proyecto N» · las tres lecturas · fuentes con enlace y fecha
6. SEÑALES     «¿esto te pasa?» por servicio ▶ se guarda con el punto ▶ capa en el mapa y contador en la ficha
```

## 6. Datos (verificar cada uno esta noche, en este orden)

| Servicio / insumo | Fuente | Estado |
|---|---|---|
| **Transporte** | **Croma `red_movilidad_stops_search`**: paraderos, Metro y trenes por punto y radio, con sus recorridos | ✅ **Probado el 5-dic** (40 paradas en 600 m de Metro San Alberto Hurtado). Sponsor |
| Población y personas por hogar | Censo 2024 (INE), por comuna y por manzana/zona si está publicado | Por verificar |
| Colegios | MINEDUC datos abiertos: directorio de establecimientos (con coordenadas) + matrícula | Por verificar |
| Salud | DEIS (establecimientos con coordenadas) + FONASA (inscritos por establecimiento) | Por verificar |
| Áreas verdes | OpenStreetMap (`leisure=park`, `garden`, `playground`) vía extracto de Santiago | Por verificar |
| Estándares | SIEDU: distancias y dotaciones para plazas, educación, salud y transporte | Por verificar; **anotar el estándar exacto con su fuente**, no inventar umbrales |
| Proyectos grandes | SEIA (e-seia): proyectos inmobiliarios con ubicación y viviendas, leídos con Firecrawl | Por verificar |
| Permisos por comuna | INE, estadísticas de edificación mensuales | Por verificar |
| Contexto legal (opcional) | Croma: dictámenes de Contraloría y fallos de la Corte Suprema por comuna (ya probado: 78 y 48 para Estación Central) | ✅ Disponible |
| Isócronas | OSMnx sobre la red peatonal de OSM, precalculada; o radio fijo si no alcanza el tiempo | Por verificar |

**Precálculo:** todo lo estático (colegios, CESFAM, plazas, red peatonal, población) se baja y se limpia **una vez** a GeoParquet. En la mesa solo se consulta. Lo único en vivo es Croma (transporte) y los aportes.

**Regla:** ningún número sale sin su fuente y su fecha en la ficha. Si un dato es estimado (por ejemplo, viviendas de un proyecto sin dato oficial), se marca como estimado.

## 7. Stack

El equipo maneja Python + React y JS/TS. El cálculo geoespacial es mucho más fácil en Python, así que:

- **Datos y cálculo:** Python, GeoPandas, OSMnx, DuckDB con la extensión `spatial` sobre GeoParquet. Script `etl/` que deja `data/*.parquet`.
- **API:** FastAPI. `GET /ficha?lat=&lon=` · `GET /proyectos?bbox=` · `POST /proyectos` (aporte) · `POST /senales`.
- **Front:** Vite + React + TypeScript + MapLibre GL (teselas libres) + Recharts para el gráfico acumulado. Diseño mobile-first para el QR del jurado.
- **Persistencia de aportes y señales:** SQLite (o una tabla de DuckDB). La señal guarda punto, servicio, texto opcional y fecha; **sin nombre ni RUT**.
- **Publicación:** API y front en un notebook detrás de ngrok o Cloudflare Tunnel, con un dominio fijo para el QR.

Repo nuevo: `carga-de-barrio/`, con `etl/`, `api/`, `web/` y `data/`.

## 8. Reparto (4 personas; con 2: A+B y C+D)

| Persona | Responsable de | Entrega para las 02:00 |
|---|---|---|
| **A · Datos** | ETL de colegios, salud, áreas verdes y población; estándares SIEDU documentados | `data/*.parquet` limpios + `docs/FUENTES.md` con URL, fecha y estándar |
| **B · Cálculo + API** | Isócronas, carga por servicio, acumulado, Croma transporte, FastAPI | `/ficha` responde en < 3 s para cualquier punto del Gran Santiago |
| **C · Front** | Mapa, ficha, semáforos, gráfico acumulado, tres lecturas, señales, vista de celular | Clic ▶ ficha completa conectada a la API |
| **D · Proyectos + pitch** | SEIA + INE + carga manual de 10 a 20 proyectos reales de la zona de la demo; guion; video | Lista de proyectos con fuente; guion ensayado; video antes de las 10:30 |

**Punto de control a las 02:00:** si las isócronas no están, se usa radio de 1 km. Si el SEIA no se deja leer, se usan proyectos cargados a mano con su fuente.

## 9. Guion de la demo (3 minutos)

| Tiempo | Qué se dice | Qué se muestra |
|---|---|---|
| 0:00–0:20 | «Cada edificio se aprueba solo. Nadie suma lo que traen todos juntos al mismo consultorio.» | Mapa de Santiago con los proyectos como puntos |
| 0:20–1:10 | «Un punto en Estación Central.» | Clic ▶ isócrona ▶ ficha: 4 semáforos, población nueva, fuentes |
| 1:10–1:50 | «Este es el giro: el efecto acumulado.» | Gráfico: la salud cruza el estándar SIEDU en el proyecto N. «Ninguno por sí solo lo habría mostrado.» |
| 1:50–2:20 | «La misma ficha, tres lecturas.» | Cambiar entre vecino, municipio e inmobiliaria: qué mitigar y dónde invertir |
| 2:20–2:45 | «¿Les pasa?» | QR: el jurado marca una señal desde su celular y aparece en el mapa |
| 2:45–3:00 | Cierre | «5 fuentes oficiales, 34 comunas, una ficha en segundos. Estándares chilenos, no opiniones.» |

## 10. Criterios de aceptación

1. Para cualquier punto del Gran Santiago, `/ficha` devuelve los 4 servicios con oferta, demanda, estándar SIEDU, fuente y fecha, en menos de 3 s (con datos precalculados).
2. El acumulado ordena los proyectos de la zona por fecha y marca el primero que hace cruzar el estándar en algún servicio.
3. El transporte sale en vivo de Croma, con caché para la mesa.
4. Un celular que no es del equipo abre el QR, marca una señal y esta aparece en el mapa.
5. La demo funciona sin red con la zona de la demo precargada.
6. `docs/FUENTES.md` lista cada fuente, su URL, su fecha y el estándar usado.

## 11. Riesgos

- **Capacidad de colegios y CESFAM:** puede no haber datos de capacidad. Mitigación: el estándar SIEDU de distancia/dotación por habitante, no la capacidad declarada. Decirlo en la ficha.
- **Datos de proyectos incompletos:** el SEIA solo trae los grandes. El acumulado se presenta como «al menos», nunca como total.
- **Umbrales discutibles:** el jurado va a preguntar «¿quién dice que está saturado?». Respuesta: SIEDU, con la cita exacta en `docs/FUENTES.md`.
- **Tiempo:** el Gran Santiago es ambicioso. Si a las 04:00 algo falla fuera de la zona de la demo, la ficha avisa «datos parciales en esta comuna» en vez de mostrar números malos.
- **Neutralidad:** los textos no deben sonar anti-construcción; el mensaje es «planificar con datos», también para la inmobiliaria.
