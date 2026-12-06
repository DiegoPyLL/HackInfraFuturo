# Pitch · Lo que viene

Track **01 · Sociedad, Ciudades y Territorio**: *«La información con que se planifican las ciudades está dispersa y es ilegible. Construye software que la ordene y la haga entendible.»*

El jurado evalúa en la mesa, con el software corriendo. **La demo en vivo es el pitch**; las láminas son apoyo. Rúbrica oficial ([docs/track/rubrica-evaluacion.png](track/rubrica-evaluacion.png)):

| Criterio | Peso | Lo que pregunta el jurado |
|---|---|---|
| **Impacto** | 35% | ¿Cuánto mejoraría la vida de las personas si este proyecto prospera? |
| **Creatividad** | 25% | ¿Es novedosa, significativamente mejor o una copia de herramientas que ya existen? |
| **Funcionalidad** | 25% | ¿El flujo principal funciona de principio a fin, o se queda en promesas? |
| **Complejidad técnica** | 15% | ¿Es una capa superficial sobre algo existente o un sistema real? |

## La frase (10 segundos)

**«¿Qué viene a mi territorio y cómo me cambia la vida? La respuesta existe, pero está repartida en siete organismos del Estado que no se hablan. Lo que viene la junta en un chat con mapa: cada número con su fuente, y lo que no se sabe, dicho.»**

Los siete organismos son SEA (SEIA), SMA, Ministerio del Medio Ambiente, INE, SERNAGEOMIN, DGA y SUBPESCA.

## Guion de 3 minutos

Una persona habla y otra maneja el computador. El bloque de Calbuco es el corazón: **no se corta nunca**.

| Tiempo | Criterio | Qué se dice | Qué se muestra |
|---|---|---|---|
| **0:00–0:20** | Impacto | «Un pescador artesanal de Calbuco quiere saber qué le pasa al mar del que vive. En su comuna hay 45 concesiones de salmón y 4 solicitudes para nuevas. ¿Esas empresas cumplen? Tendría que cruzar el SEIA, la SMA, SUBPESCA y Sernapesca: cuatro portales y cuatro formatos, y ninguno lo busca por dirección. Nadie lo hace. Y para participar en el SEIA hay plazo: quien se entera tarde se queda fuera.» | Portada del chat, con una sola pregunta. |
| **0:20–0:45** | Funcionalidad | «Le pregunta al chat como le preguntaría a un vecino.» *«Vivo en Calbuco. ¿Cuántas salmoneras hay cerca y cuáles quieren crecer?»* | Respuesta y mapa: 223 concesiones, 45 de salmónidos, 27 solicitudes en trámite, 4 de salmón (3 de Cermaq en Isla Puluqui). |
| **0:45–1:05** | Creatividad | *«¿Alguna ha sido sancionada?»* «Aquí cruzamos lo que el proyecto **prometió** en su resolución ambiental con lo que el Estado le **fiscalizó**. Nadie más hace ese cruce para un vecino.» | Centro Punta Redonda, Isla Guar: 2 RCA aprobadas (una amplía la biomasa) y una multa de **8.914 UTA** (expediente D-103-2018), con enlace al SEIA y a la SMA. |
| **1:05–1:30** | Impacto + Creatividad | *«¿Cómo está el fondo marino donde están?»* «Aquí no hay dato público por centro. El chat no dice "todo bien": dice que no sabe, por qué no sabe y a quién preguntarle. **Sin dato no es sin riesgo.**» | Certeza **?**. El humedal urbano Caicaén tiene 8 concesiones de salmón a menos de 2 km. Botón **«¿A quién le pregunto?»**: el borrador de la solicitud a Sernapesca, listo para copiar y enviar. |
| **1:30–2:05** | Impacto (alcance) | «Mismo motor, otro Chile. Mejillones, en la zona industrial.» *«¿Qué proyectos vienen?»* y *«¿Cómo está el aire?»* «Hay cuatro estaciones que miden el aire. Los óxidos de nitrógeno están bajo la norma, pero el material particulado y el dióxido de azufre ya no se miden. El chat no inventa la parte que falta.» | 7 proyectos en calificación, entre ellos El Abra (US$ 7.500 millones) y NorQuim (metanol, US$ 1.200 millones). Aire: NO₂ en 3,8 y 4,8 ppbv, con una norma anual de 53. MP10 y SO₂: **sin dato público actual**. |
| **2:05–2:35** | Complejidad técnica | «Debajo hay un sistema, no un chat sobre un buscador. El SEIA no publica coordenadas: ubicamos cada proyecto cruzándolo con la SMA por su ID, y marcamos si la ubicación es exacta o aproximada. Son ocho conjuntos de datos de siete organismos. Los números los calcula el código, no el modelo. Sumar una comuna es un comando.» | Una tarjeta de la ficha con fuente, fecha, organismo y certeza (✔ ≈ ?). En Mejillones: 181 proyectos ubicados ✔ y 469 ≈. Si hay tiempo, el comando `precargar_lente.py` en la terminal. |
| **2:35–3:00** | Impacto (cierre) | «Chile tiene 346 comunas, y en cada una vienen proyectos. Hoy se entera quien tiene tiempo y abogado. Con Lo que viene se entera la vecina, el pescador, el municipio y también la empresa, que ve lo mismo que el vecino antes de presentar. **Información para decidir y participar a tiempo, no para frenar proyectos.** Un motor, cualquier comuna.» | El mapa de vuelta en Calbuco, con todas las capas prendidas. |

### Variante con Estación Central

Si el caso Ciudad (#34) llega con datos reales, reemplaza al bloque de Mejillones (1:30–2:05) en las mesas donde esté la CChC, y Mejillones pasa a las preguntas. **Mientras `chatbot/demo.py` muestre la ficha de Estación Central con valores «(ejemplo)», no se muestra.** Para tener datos reales basta un comando (310 proyectos en el SEIA, 118 unidades fiscalizables en la SMA):

```sh
uv run python scripts/precargar_lente.py estacion-central --comuna "Estación Central" --seia-comuna 1361
```

## Versión de 30 segundos (escenario o pasillo)

«¿Qué viene a mi barrio y cómo me cambia la vida? Hoy la respuesta está repartida en siete organismos del Estado que no se hablan. Lo que viene la junta en un chat con mapa. Un pescador de Calbuco pregunta qué salmoneras quieren crecer, cuáles fueron sancionadas y cómo está el fondo marino. Recibe datos oficiales con su fuente, el cruce entre lo que cada proyecto prometió y lo que el Estado le fiscalizó y, donde no hay dato, la solicitud lista para pedirlo. Funciona igual en Mejillones, y sumar una comuna es un comando. Información para participar a tiempo, no para frenar proyectos.»

## Cómo responde a cada criterio

| Criterio | Respuesta en una frase | Qué lo prueba en la demo |
|---|---|---|
| **Impacto 35%** | Una persona sin tiempo ni abogado se entera de lo que viene **a tiempo para participar**, con datos y no con rumores, y si falta un dato tiene la solicitud lista. | Las tres preguntas de Calbuco, la solicitud a Sernapesca y el mismo flujo en Mejillones. |
| **Creatividad 25%** | El SEIA y la SMA publican cada uno lo suyo. Nosotros cruzamos **promesa (RCA) con historial (SMA)** por lugar y decimos el **nivel de certeza** de cada dato. | La multa de Punta Redonda junto a sus dos RCA. El **?** del fondo marino con su acción. |
| **Funcionalidad 25%** | Pregunta → mapa → proyectos → cumplimiento → lo que no sabemos → acción, de punta a punta y en dos territorios reales. | La demo completa en vivo, sin láminas de por medio. |
| **Complejidad técnica 15%** | Un ETL sobre 8 conjuntos de datos oficiales, una geolocalización que el SEIA no trae, certeza por dato y un mapa que maneja el chat. Los números salen del código, no del modelo. | La ficha con fuente y fecha, el conteo ✔/≈ y el comando que suma una comuna. |

## Cómo cubre el track

| Tarjeta del track | Qué hace Lo que viene | Estado |
|---|---|---|
| **Datos desconectados** | Cruza SEIA, SMA, SINCA, Censo, DGA, SERNAGEOMIN, SUBPESCA y áreas protegidas del MMA por comuna y por lugar | ✔ Mejillones y Calbuco |
| **Impacto en el barrio** | Lo que viene, el aire, el agua y los riesgos del lugar | ✔ |
| **Participación ciudadana** | No se queda en un sí o un no: un borrador de solicitud o de observación que la persona revisa y envía | ✔ Sernapesca en Calbuco |
| **Entender y decidir** | Respuesta en simple para una persona real, con fuente y certeza | ✔ |
| **Uso real de la ciudad** | Los sensores que el Estado ya tiene (SINCA), y aviso cuando dejaron de medir | ✔ aire · Sentinel-2 (#39) pendiente |
| **Normativa urbana** | Si la pregunta es de normas, chile-law responde con citas verificadas contra Ley Chile | ✔ chile-law · no aparece en el guion |

## Números que podemos decir

Leídos el 5-dic-2026. Cada uno sale de un archivo en `data/lentes/<comuna>/`, con su fuente en `fuentes.json`.

**Calbuco** (36.474 habitantes, Censo 2024)
- 223 concesiones de acuicultura otorgadas, 45 de salmónidos; 27 solicitudes en trámite, 4 de salmónidos (SUBPESCA).
- La SMA fiscaliza 242 instalaciones: 582 fiscalizaciones y 19 procedimientos sancionatorios. Multas registradas: 8.937,2 UTA.
- Mayor multa: centro 102833 (Sur Punta Redonda, Isla Guar), expediente D-103-2018, 8.914 UTA, terminado con sanción.
- Humedal urbano Caicaén: 8 concesiones de salmón a menos de 2 km (distancia aproximada, ≈).
- 405 derechos de agua concedidos, 5.155 l/s; piscicultura usa 1.186 l/s (DGA).
- Aire: no hay estación SINCA en la comuna. La más cercana (Mirasol, a 37 km) marca MP2,5 19,3 µg/m³N; la norma anual es 20.

**Mejillones** (14.084 habitantes, Censo 2024)
- 650 proyectos en el SEIA desde 1993: 388 aprobados y **7 en calificación hoy**. Los mayores: El Abra (US$ 7.500 millones) y NorQuim (US$ 1.200 millones).
- La SMA fiscaliza 96 instalaciones: 490 fiscalizaciones y 12 procedimientos sancionatorios. 6 terminaron con un programa de cumplimiento cumplido, sin multa, y 2 con absolución.
- 4 estaciones SINCA: NO₂ en 3,8 y 4,8 ppbv (norma anual 53). CO, MP10, O₃ y SO₂ ya no se miden.
- Agua: 3 derechos DGA (9,6 l/s); el agua de mar no requiere derechos, y hay 9 proyectos de desalación en el SEIA (7 aprobados).

**El motor**
- 7 organismos y 8 conjuntos de datos.
- En Mejillones, 181 proyectos con ubicación exacta (✔) y 469 aproximada (≈).
- Una comuna nueva se precarga con un comando; los CSV de la SMA se bajan una vez (unos 38 MB).

## Preguntas probables del jurado

- **¿En qué se diferencia de entrar al SEIA o a SNIFA?** Cada uno publica lo suyo, con su formato y su buscador. El SEIA no trae coordenadas y ninguno se busca por dirección. Nosotros los cruzamos por lugar y juntamos lo que el proyecto prometió con lo que el Estado le fiscalizó.
- **¿No es una herramienta para frenar proyectos?** No. Muestra la inversión, el estado y también a quien cumple: en Mejillones, 6 procedimientos terminaron con el programa de cumplimiento cumplido y sin multa, y 2 con absolución. Una empresa o un municipio ve lo mismo que el vecino, antes de presentar.
- **¿Por qué no preguntarle directo a un modelo de IA?** Inventa números. Aquí los textos se calculan desde los datos con código, y el modelo no puede poner un número que no esté en la fuente. Lo que no está se dice como «sin dato».
- **¿Qué tan actualizados están los datos?** Se leyeron el 5-dic-2026, con la fecha en cada fuente. El mismo comando los vuelve a leer.
- **¿Escala?** Sí: el SEIA y la SMA cubren todo Chile, y una comuna nueva es un comando. Hoy están precargadas Mejillones y Calbuco.
- **¿Y si pregunto por otra comuna?** Hoy responde las comunas precargadas. Agregar otra toma un comando; si hay tiempo, se hace frente al jurado.

## Lo que NO decimos

- **«Va a empeorar.»** Mostramos escenarios con fuente, no predicciones.
- **Que el aire o el mar están bien o mal** donde no hay dato. Se dice «sin dato» y se ofrece la solicitud.
- **Que una empresa es culpable.** La sanción es de la SMA y se cita con su expediente.
- **Estación Central, Sentinel-2 o los reportes por voz** como si funcionaran, mientras no estén en `main`.
- **Montos en UTA sin traducir.** El jurado no sabe cuánto es una UTA (ver la lista de abajo).

## Antes de la mesa

- [ ] **Mejillones en el chat**: la rama `feat/demo-mejillones` (en curso) tiene que llegar a `main`. Sin eso, el bloque 1:30–2:05 se hace en Calbuco con la pregunta del agua.
- [ ] **Verificar en sinca.mma.gob.cl** que las 4 estaciones de Mejillones ya no miden MP10 ni SO₂. Es la frase más fuerte del bloque: si no se confirma, se saca.
- [ ] **Pasar 8.914 UTA a pesos** con la UTA de diciembre de 2026 (sii.cl) y decirlo en pesos.
- [ ] **Plazo de participación del SEIA**: si se quiere decir el número de días, verificarlo antes con chile-law (Ley 19.300). Si no, se dice «hay plazo», sin número.
- [ ] **Decidir Estación Central**: correr `precargar_lente.py` y revisar la ficha, o dejarla fuera.
- [ ] **Modo sin red**: `python -m chatbot.servidor --demo` responde las preguntas del guion sin internet.
- [ ] **Ensayar 3 veces con cronómetro.** Si se pasa de 3 minutos, primero se acorta el bloque técnico (queda para las preguntas).
- [ ] **Grabar el video de respaldo** antes del cierre de entregas (domingo 10:30).

## Láminas (solo si las piden)

1. **La pregunta.** «¿Qué viene a mi territorio y cómo me cambia la vida?» Equipo y track.
2. **Siete organismos que no se hablan.** Los logos o nombres de SEA, SMA, MMA, INE, SERNAGEOMIN, DGA y SUBPESCA, sin flechas entre ellos.
3. **Demo en vivo.** Una lámina en blanco con el nombre: aquí se cambia al chat.
4. **Lo que hay debajo.** El cruce SEIA × SMA por ID, la certeza ✔ ≈ ? y el comando por comuna.
5. **346 comunas.** La frase de cierre.

El pitch anterior, sobre chile-law y la LGUC, quedó en [pitch-chile-law.md](pitch-chile-law.md).
