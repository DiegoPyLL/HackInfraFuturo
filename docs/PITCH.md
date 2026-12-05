# Pitch · La normativa de la ciudad, ordenada y entendible

Track **Sociedad, Ciudades y Territorio**: *«La información con que se planifican las ciudades está dispersa y es ilegible. Construye software que la ordene y la haga entendible.»*

## La frase

**Las reglas con que se construye una ciudad están escritas, pero nadie las puede leer juntas. Nosotros las ordenamos por artículo, con su versión vigente y sus fuentes, y las explicamos en simple, para vecinos, municipios y para cualquier agente de IA. Sin una cita inventada.**

## La historia (90 segundos)

1. **El problema.** Para saber qué debe aportar un edificio nuevo al barrio hay que juntar:
   - la Ley General de Urbanismo y Construcciones, de 1975 y con decenas de modificaciones;
   - la Ley 20.958, que cambió esas reglas por etapas en sus artículos transitorios;
   - los dictámenes de Contraloría que la interpretan;
   - el avalúo fiscal del terreno, en el SII.

   Son cuatro fuentes, en cuatro formatos, y ninguna conectada con las demás. Un vecino no puede, un municipio chico tampoco, y un modelo de IA las inventa.
2. **Lo que hicimos.** **chile-law** ordena esa información:
   - el texto oficial de Ley Chile, artículo por artículo;
   - cada artículo junto a las leyes posteriores que lo gradúan (aparecen solas, sin buscarlas);
   - los fallos y dictámenes que lo aplican;
   - su historial de cambios y una vigilancia diaria de nuevas versiones.

   **La Ley Clara** lo hace entendible: cada frase de la respuesta lleva su cita, y una cita que no está literal en la ley no se muestra.
3. **Para personas y para agentes.** chile-law es un servidor MCP público: cualquier agente lo conecta con una URL y consulta la normativa urbana con las mismas garantías. En la mesa, el jurado lo agrega a su propio Claude.

## Láminas (si piden presentación)

1. **Título.** «La normativa de la ciudad, ordenada y entendible.» Equipo y track.
2. **Dispersa e ilegible.** Las cuatro fuentes para una sola pregunta (LGUC, Ley 20.958 y sus transitorios, Contraloría, SII), con flechas que no se tocan.
3. **Cómo la ordenamos.** Artículo + leyes que lo gradúan + dictámenes y fallos + historial, todo con enlace oficial.
4. **Cómo la hacemos entendible.** Captura de La Ley Clara: la respuesta a la vecina, con sus citas resaltadas.
5. **Sin citas inventadas.** El número de la evaluación (ver abajo) y el ejemplo de la cita falsa del art. 175 rechazada con el texto real.
6. **Para cualquier agente.** El QR del conector y la lista de las 8 herramientas.
7. **Qué sigue.** La Ordenanza General (OGUC), los planes reguladores comunales y los dictámenes de las Direcciones de Obras.

## Números que podemos decir (comprobados el 5-dic-2026)

- La LGUC tiene **239 artículos** y **10 transitorios** propios. **7 artículos** están graduados por leyes posteriores (20.958 aportes, 21.718 permisos, 21.442 copropiedad), y chile-law los muestra juntos.
- Contraloría tiene **45 dictámenes** que citan la Ley 20.958.
- Responder con caché toma milisegundos; leer una ley nueva cuesta 1 crédito de Croma.
- **Número de la evaluación: pendiente.** Hay que correr `python scripts/evaluar_citas.py --si` (15 preguntas urbanas, Claude solo vs. Claude + chile-law). La frase sale en `docs/EVALUACION.md`.

## Lo que NO decimos

- Que damos asesoría legal: explicamos el texto oficial y citamos; no recomendamos.
- Que cubrimos toda la normativa urbana: tenemos la LGUC completa y las leyes que la modifican; la OGUC y los planes reguladores comunales son el paso siguiente.
- Un número de la evaluación antes de correrla.
