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
| 1:30 | El mismo motor en Mejillones: qué viene y cómo está el aire. | 7 proyectos en calificación. MP10 y SO₂ sin medición pública desde 2009 |
| 2:05 | Debajo hay un sistema: 8 bases de datos de 7 organismos. Sumar una comuna es un comando. | La ficha, con fuente y fecha |
| 2:35 | Chile tiene 346 comunas. Esto es información para participar a tiempo, no para frenar proyectos. | El mapa de Calbuco |

Dónde suma cada criterio: Impacto en la apertura y el cierre; Creatividad en la multa y en el «sin dato»; Funcionalidad porque todo va en vivo; Complejidad en el bloque de 2:05.

Estación Central no se muestra mientras tenga datos de ejemplo. Para tener datos reales: `uv run python scripts/precargar_lente.py estacion-central --comuna "Estación Central" --seia-comuna 1361`.

## Números

Del 5 de diciembre de 2026. Cada uno tiene su fuente en `data/lentes/`.

- **Calbuco:** 45 concesiones de salmón y 4 solicitudes nuevas. Una multa de 8.914 UTA, que son $7.787 millones con la UTA de diciembre ($873.624, SII). El humedal Caicaén tiene 8 concesiones a menos de 2 km.
- **Mejillones:** 7 proyectos en calificación; el mayor es El Abra, de US$ 7.500 millones. Quedan 2 estaciones SINCA activas y solo miden óxidos de nitrógeno, bajo la norma. MP10 no se mide desde 2009 ni SO₂ desde 2008 (en la red pública).
- **El motor:** 8 bases de datos de 7 organismos. En Mejillones, 181 proyectos tienen ubicación exacta y 469 aproximada.

## Si pregunta el jurado

- **¿Por qué no usar el SEIA directamente?** Cada servicio publica lo suyo, y ninguno se busca por dirección. Nosotros los juntamos.
- **¿Sirve para frenar proyectos?** No. También muestra quién cumplió: en Mejillones, 6 casos se cerraron sin multa.
- **¿Por qué no un chat de IA cualquiera?** Inventa números. Aquí los calcula el código desde la fuente.
- **¿Funciona en otra comuna?** Sí, con un comando. Hoy están Calbuco y Mejillones.

## Lo que no decimos

- Que algo «va a empeorar».
- Que algo está bien donde no hay dato.
- Que una empresa es culpable: la sanción es de la SMA.
- Que funciona algo que todavía no está en `main`: Estación Central, satélite y voz.

## Pendiente

- [ ] Mejillones en el chat (rama `feat/demo-mejillones`)
- [x] Dato de SINCA confirmado: MP10 hasta 2009 y SO₂ hasta 2008
- [x] Multa en pesos: 8.914 UTA × $873.624 = $7.787 millones
- [ ] Ensayar 3 veces con cronómetro
- [ ] Grabar el video de respaldo antes de las 10:30

Láminas: hay una presentación de 9 láminas en claude.ai; Rodrigo comparte el link. El pitch anterior, de chile-law, está en [pitch-chile-law.md](pitch-chile-law.md).
