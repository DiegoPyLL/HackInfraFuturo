# CLAUDE.md: Hack Infra Futuro 2026, proyecto "¿Y mi obra?"

Contexto para Claude Code. Es una hackathon de 24 horas: prioriza que la demo funcione, que todo dato tenga fuente verificable y que el alcance se mantenga acotado.

## Evento
- **Hack Infra Futuro 2026**, Universidad del Desarrollo, Las Condes. Sábado 5 y domingo 6 de diciembre de 2026.
- **La entrega cierra el domingo a las 13:00.** Los jueces pasan por las mesas de 13:45 a 15:45 y los finalistas presentan de 16:15 a 17:00.
- **Track 01, "Sociedad, Ciudades y Territorio"**, planteado por la CChC: *"La información con que se planifican las ciudades está dispersa y es ilegible. Construye software que la ordene y la haga entendible."*
- Ejes del track: normativa urbana, **datos desconectados**, **impacto en el barrio**, **uso real de la ciudad**, **participación ciudadana** y **entender y decidir**.
- **Nuestro proyecto cubre 5 de los 6.** El único que no toca es normativa urbana, que es donde están casi todos los demás equipos.

## La idea en una frase
**Cada obra pública tiene tres versiones de la verdad: lo que dicen los papeles del Estado, lo que ven los vecinos y lo que muestra el satélite. "¿Y mi obra?" las cruza en una sola ficha que cualquiera entiende: qué se prometió, cuánto atraso lleva de verdad y a quién reclamar.**

Es el merge de tres ideas:
1. **Papel (el Estado):** BIP + Mercado Público + Contraloría. Qué se aprobó, quién la construye, en qué plazo y con qué problemas.
2. **Calle (los vecinos):** reportes por audio, transcritos, ubicados en el mapa y clasificados ("la obra lleva 3 semanas sin trabajadores", "cerraron la vereda", "bajaron mis ventas").
3. **Cielo (el satélite):** imágenes Sentinel-2 de antes y después sobre el terreno de la obra. ¿Hubo avance físico o no?

**El valor está en el cruce.** Por ejemplo: "El municipio informa 86% de avance. El satélite no muestra cambios en 3 meses. 14 vecinos reportan la faena detenida." Así se arma un **semáforo con nivel de confianza** y un **reclamo colectivo fundado**.

## Por qué importa (datos para el pitch, con fuente)
- Hay más de 500 obras públicas sin terminar en la última década y 800 con término de contrato anticipado, incluidos Cesfam con 69 meses de atraso. Viña del Mar está entre los casos (informe AChM con datos de Contraloría, La Tercera, 2026).
- Solo el 52% de los proyectos evaluados se logró construir (seguimiento de inversión pública, Infraestructura Pública).
- En la Plaza Perú de Concepción, después de 8 meses de atraso, un locatario dijo que la obra "los hizo quebrar" (The Clinic, octubre de 2026).
- En el Índice de Municipios Inteligentes de la RM, las comunas promedian 39,8 sobre 100, y las de menos recursos 17,7 (IMI-RM 2026). Hay infraestructura digital, pero la información no llega al vecino.

## Usuarios
- **Principal: Rosa, 52 años, dueña de una panadería frente a una obra atrasada.** Sus ventas bajaron a la mitad. Necesita saber cuándo termina, quién es responsable y cómo reclamar con fundamentos.
- **Secundarios:** vecinos (que reportan por voz), concejales y periodistas (que fiscalizan), y el municipio o el gobierno regional (que recibe reclamos ordenados en vez de quejas sueltas).
- **Para la CChC:** la ficha también muestra las causas del atraso (ampliaciones de plazo, modificaciones, término anticipado), así que no culpa automáticamente a la constructora.

## Alcance (tiempo y costo fijos; el alcance es lo único que se mueve)
**Núcleo (obligatorio):**
- Capa **Papel** para **una región** (Valparaíso o RM): CSV del BIP + licitaciones de Mercado Público, con un semáforo de atraso.
- Capa **Calle**: subir o grabar un audio → transcripción (ElevenLabs) → clasificación (tema y gravedad) → punto en el mapa asociado a la obra más cercana. Para la demo, se graban 20 a 30 audios del equipo con casos realistas.
- **Ficha por obra** con los datos cruzados, más un **borrador de reclamo colectivo** (la persona lo revisa y lo envía ella misma).
- **Herramientas MCP:** `buscar_obra`, `estado_obra`, `reportes_obra`, `reclamo_obra`.

**Extra (solo si el núcleo funciona a las 04:00):**
- Capa **Cielo** para **1 o 2 obras grandes de la demo**: imágenes Sentinel-2 de antes y después preparadas de antemano, con un índice simple de cambio (diferencia de NDVI o de brillo) dentro del polígono de la obra. No es un proceso general.
- Alertas de Contraloría y del Poder Judicial vía Croma.

**No entra (va al roadmap):** todo Chile, WhatsApp real (la demo usa una grabadora web), detección satelital automática, cuentas de usuario.

## Fuentes de datos
| Capa | Fuente | Acceso |
|---|---|---|
| Papel | **BIP, iniciativas de inversión 2019-2027** (CSV por año, actualizado a mayo de 2026) | https://bid-ckan.ministeriodesarrollosocial.gob.cl/dataset/registro-de-proyectos-de-inversion |
| Papel | **API de Mercado Público** (licitaciones, órdenes de compra, proveedores) | https://www.chilecompra.cl/api/. **El ticket se pide con Clave Única: pedirlo YA** |
| Papel | **Croma: Contraloría y Poder Judicial** (Croma también tiene SII Mapas, Ley Chile y Red Movilidad) | MCP `https://api.croma.run/mcp` (detalles abajo) |
| Calle | **ElevenLabs**, voz a texto | API key del equipo (plan Creator gratis para participantes) |
| Calle | Geocodificación de direcciones | OpenStreetMap Nominatim (guardar en caché y respetar el límite de uso) |
| Cielo | **Sentinel-2**, 10 m de resolución, gratis | Copernicus Browser (https://browser.dataspace.copernicus.eu) para exportar imágenes de antes y después |

**Conectar Croma en Claude Code:**
```bash
claude mcp add --transport http croma https://api.croma.run/mcp            # OAuth: luego /mcp → croma → autenticar
# o con API key:
claude mcp add --transport http croma https://api.croma.run/mcp --header "Authorization: Bearer $CROMA_API_KEY"
```

**El cruce entre BIP y Mercado Público (lo más difícil):** buscar el código BIP dentro del nombre o la descripción de la licitación. Si no aparece, cruzar de forma aproximada por nombre, institución y comuna. **Plan B:** emparejar a mano 3 obras para la demo y mostrar el cruce automático en el resto con un puntaje de confianza.

Carpetas: `data/raw/`, `data/processed/` y `cache/` para todas las respuestas de APIs.

## Arquitectura (simple)
- **Backend:** Python con FastAPI, pandas/GeoPandas, rapidfuzz (cruce por nombre) y rasterio (solo para la capa Cielo).
- **Modelo de datos:** `obras` (id_bip, nombre, comuna, institución, costo, etapa, lat/lon), `contratos` (id_licitacion, id_bip, empresa, monto, fecha_inicio, plazo_original, ampliaciones), `reportes` (audio, texto, tema, gravedad, lat/lon, id_obra), `alertas` (fuente, texto, url).
- **Semáforo:** días de atraso = hoy − (inicio + plazo original). Verde: a tiempo. Amarillo: hasta 90 días de atraso. Rojo: más de 90 días o término anticipado. **Confianza:** sube si los reportes de vecinos o el satélite coinciden con el atraso.
- **Frontend:** una página con un mapa (Leaflet o MapLibre), un buscador, la ficha "Papel / Calle / Cielo" y un botón para grabar un audio. Letra grande y lenguaje simple.

## Plan de tiempo
- **Hasta las 21:30:** datos. Ticket de Mercado Público, CSV del BIP filtrado, 3 obras atrasadas reales elegidas, Croma conectado.
- **Revisión a las 21:30:** si hay al menos una obra cruzada con su licitación, seguimos. Si no, el plan B de emparejado manual.
- **21:30 a 04:00:** construir el núcleo (Papel + Calle + ficha + MCP) y grabar los audios de prueba.
- **04:00 a 08:00:** capa Cielo para la obra principal de la demo (solo si el núcleo funciona). Dormir por turnos.
- **09:00: se congelan las funcionalidades.** De 09:00 a 13:00: grabar video de respaldo de la demo, armar el pitch y ensayar 3 veces. **Entregar antes de las 13:00.**

## Roles
1. **Papel:** ticket y cliente de Mercado Público, cruce con el BIP, semáforo.
2. **Calle:** grabadora web, ElevenLabs, clasificación y asociación a obras, borrador de reclamo.
3. **Cielo + Croma:** imágenes Sentinel-2 de la obra de la demo, alertas de Contraloría y Poder Judicial, herramientas MCP.
4. **Producto:** frontend y ficha, búsqueda de casos reales, validación con un comerciante, pitch.

## Demo (3 minutos)
1. **Gancho:** "Más de 500 obras públicas sin terminar. Rosa vive frente a una."
2. Buscamos una obra real atrasada.
3. **Papel:** costo, empresa, plazo original, ampliaciones, 312 días de atraso. Semáforo rojo.
4. **Calle:** reproducimos el audio de una vecina, que aparece en el mapa clasificado como "faena detenida", junto con otros 14 reportes.
5. **Cielo:** imagen de antes y después, sin cambios en el terreno en 3 meses. **El semáforo queda en rojo con confianza alta.**
6. **Acción:** se genera el reclamo colectivo fundado.
7. **Infraestructura:** otro agente pregunta "¿cómo va la obra X?" a través de nuestras herramientas MCP.
8. **Cierre:** "El Estado ya tiene la información sobre sus obras, pero está en sistemas que no se conectan, y el que paga el atraso es el vecino que no puede leer ninguno. Nosotros los conectamos y le sumamos la voz del barrio y la vista del satélite."

## Reglas para Claude Code
- Cada dato debe mostrar su fuente (BIP, licitación, Contraloría, reporte vecinal o satélite) con enlace o identificador. Nunca inventes montos, fechas ni avances.
- Distingue siempre **dato oficial**, **reporte ciudadano** (no verificado) e **inferencia satelital** (indicativa).
- Nunca envíes reclamos, solicitudes ni formularios en nombre del usuario: solo genera borradores.
- Datos personales (Ley 21.719, vigente desde diciembre de 2026): los audios y reportes se anonimizan. No guardes nombres, teléfonos ni voces más allá de la demo.
- Prefiere lo simple que funciona en la demo antes que generalizar. Ante la duda, recorta alcance.

## Pendientes
- [ ] Ticket de la API de Mercado Público (Clave Única).
- [ ] Región definitiva (Valparaíso o RM) y 3 obras reales atrasadas para la demo.
- [ ] ¿El CSV del BIP trae coordenadas o solo comuna? (si trae solo comuna, geocodificar el nombre de la obra)
- [ ] Probar el cruce BIP–Mercado Público con 10 casos.
- [ ] Integrar los puntos de convergencia de las ideas de los colegas (completar aquí).
- [ ] Criterios oficiales de evaluación del track.
