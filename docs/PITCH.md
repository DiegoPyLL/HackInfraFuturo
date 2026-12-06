# Pitch · Lo que viene

Track 01 · Sociedad, Ciudades y Territorio. El jurado evalúa en la mesa con el software corriendo: **la demo es el pitch**.

Rúbrica: Impacto 35% · Creatividad 25% · Funcionalidad 25% · Complejidad técnica 15% ([imagen](track/rubrica-evaluacion.png)).

## La frase

**«¿Qué viene a mi territorio y cómo me cambia la vida? La respuesta está repartida en siete organismos del Estado. Lo que viene la junta en un chat con mapa, con la fuente de cada número.»**

## Guion (3 minutos)

Una persona habla y otra maneja el computador. Calbuco no se corta.

| Tiempo | Qué se dice | Qué se muestra |
|---|---|---|
| 0:00 | Un pescador de Calbuco quiere saber qué le pasa a su mar. Para saber si las salmoneras cumplen, tendría que revisar cuatro portales. Nadie lo hace. | La portada del chat |
| 0:20 | «¿Cuántas salmoneras hay cerca y cuáles quieren crecer?» | 45 concesiones de salmón y 4 solicitudes nuevas |
| 0:45 | «¿Alguna ha sido sancionada?» Juntamos lo que prometió con lo que el Estado le fiscalizó. | Una multa de 8.914 UTA, unos $7.787 millones |
| 1:05 | «¿Cómo está el fondo marino?» No hay dato, y el chat lo dice. | La solicitud a Sernapesca, lista para enviar |
| 1:30 | El mismo motor en dos ciudades, con la misma pregunta. «¿Cómo está el aire en Estación Central?»: el promedio del último año supera el límite anual. «¿Cómo está el aire en Mejillones?»: el material particulado no se mide desde 2009. | Estación Central: MP10 64,8 con un límite de 50 (estación a 3,5 km). Mejillones: MP10 y SO₂ sin medición pública |
| 2:05 | Debajo hay un sistema: 8 bases de datos de 7 organismos. Sumar una comuna es un comando. | La ficha, con fuente y fecha |
| 2:35 | Chile tiene 346 comunas. Esto es información para participar a tiempo, no para frenar proyectos. | El mapa de Calbuco |

Dónde suma cada criterio: Impacto en la apertura y el cierre; Creatividad en la multa, en el «sin dato» y en el contraste entre dos ciudades; Funcionalidad porque todo va en vivo; Complejidad en el bloque de 2:05.

Cada pregunta del bloque de 1:30 nombra la comuna: así el chat cambia de lente.

## Números

Del 5 de diciembre de 2026. Cada uno tiene su fuente en `data/lentes/`.

- **Calbuco:** 45 concesiones de salmón y 4 solicitudes nuevas. Una multa de 8.914 UTA, que son $7.787 millones con la UTA de diciembre ($873.624, SII). El humedal Caicaén tiene 8 concesiones a menos de 2 km.
- **Estación Central:** 181.049 habitantes. 2 proyectos en calificación en el SEIA: las autopistas Ruta 78 (US$ 915 millones) y Ruta 68 (US$ 570 millones). No hay estación SINCA en la comuna; en Parque O'Higgins, a 3,5 km, el MP10 promedia 64,8 µg/m³N (límite anual: 50) y el MP2,5, 20,7 (límite: 20).
- **Mejillones:** 7 proyectos en calificación; el mayor es El Abra, de US$ 7.500 millones. Quedan 2 estaciones SINCA activas y solo miden óxidos de nitrógeno, bajo la norma. MP10 no se mide desde 2009 ni SO₂ desde 2008 (en la red pública).
- **El motor:** 8 bases de datos de 7 organismos. En Mejillones, 179 proyectos tienen ubicación exacta y 471 aproximada.

## Si pregunta el jurado

- **¿Por qué no usar el SEIA directamente?** Cada servicio publica lo suyo, y ninguno se busca por dirección. Nosotros los juntamos.
- **¿Y los edificios de Estación Central?** No pasan por el SEIA: los permisos los da la Dirección de Obras. El chat lo dice y ofrece pedir el Certificado de Informaciones Previas.
- **¿Sirve para frenar proyectos?** No. También muestra quién cumplió: en Mejillones, 6 casos se cerraron sin multa.
- **¿Por qué no un chat de IA cualquiera?** Inventa números. Aquí los calcula el código desde la fuente.
- **¿Funciona en otra comuna?** Sí, con un comando. Hoy están Calbuco, Estación Central y Mejillones.

## Lo que no decimos

- Que algo «va a empeorar».
- Que algo está bien donde no hay dato.
- Que Estación Central incumple la norma del aire: el promedio de un año es orientativo, y la norma se evalúa con tres años. Se dice «supera el límite anual».
- Que una empresa es culpable: la sanción es de la SMA.
- Que funciona algo que todavía no está en `main`: satélite y voz.

## Pendiente

- [x] Mejillones en el chat (PR #59)
- [x] Estación Central con datos reales en el chat (PR #70)
- [ ] Calbuco responde cada pregunta del pescador (PR #75, falta fusionarlo)
- [x] Dato de SINCA confirmado: MP10 hasta 2009 y SO₂ hasta 2008
- [x] Multa en pesos: 8.914 UTA × $873.624 = $7.787 millones
- [ ] Ensayar 3 veces con cronómetro
- [ ] Grabar el video de respaldo antes de las 10:30

Láminas: [pitch-laminas.pdf](pitch-laminas.pdf) para verlas en GitHub, y [pitch-laminas.html](pitch-laminas.html) para presentar: se abre en el navegador; flechas o clic para avanzar, N muestra las notas del orador y F pone pantalla completa. El pitch anterior, de chile-law, está en [pitch-chile-law.md](pitch-chile-law.md).
