# Idea 1 · «Letrero Claro»: lo que el letrero de obra no te dice

> **Integrada en [PropIA · plan maestro](03-propia.md).** Aquí queda la propuesta original.

**Autor:** Rodrigo · **Track:** Sociedad, Ciudades y Territorio

## La historia

Una señora vive en una casa de un piso en Estación Central. Un día aparece un letrero de obra al lado: van a construir una torre de 30 pisos. No sabe qué es, si es legal ni si puede hacer algo.

## Qué hace la app

1. **Foto del letrero.** La IA lee la inmobiliaria, el número de permiso, la dirección y el rol del terreno. Si falla, se escribe la dirección o el nombre de la inmobiliaria a mano.
2. **Ficha del proyecto.** Junta en una pantalla información que hoy está separada:
   - datos del terreno (SII, vía Croma);
   - qué dice la ley de urbanismo, con citas verificadas contra el texto oficial;
   - qué han dicho Contraloría y la Corte Suprema sobre esa comuna o esa inmobiliaria.
3. **Qué puedo hacer.** Cuatro caminos, cada uno con destinatario, plazo y la carta ya escrita:
   - pedir copia del permiso por transparencia;
   - reclamar ante la SEREMI de Vivienda;
   - hacer una presentación a Contraloría;
   - presentar un reclamo de ilegalidad ante la municipalidad.
4. **Firma colectiva.** Un QR para que los vecinos se sumen. Cada uno deja nombre, calle y cómo lo afecta (sol, tráfico, ruido, servicios), y todo se suma a la carta.

**Enfoque:** transparencia para todos. La misma ficha le sirve a la inmobiliaria y a la Dirección de Obras para revisar un proyecto antes de que termine en Contraloría.

## Caso real para la demo

Los guetos verticales de Estación Central. Verificado en Croma el 5-dic: **78 dictámenes de Contraloría** y **48 fallos de la Corte Suprema** sobre permisos de edificación en la comuna. Por ejemplo, E552568/2024 y Eurocorp Dos con la Municipalidad de Estación Central.

## Por qué nos gusta

- Buena parte ya está hecha (chile-law y La Ley Clara del repo), así que es casi seguro que funcione.
- Es una historia fácil de contar, y el jurado puede firmar en vivo desde su celular.

## Lo que nos preocupa

- Puede verse como una herramienta contra las constructoras, y la CChC auspicia el evento.
- Se parece a "una IA que te explica leyes", que el jurado ya ha visto.
- Pendiente: conseguir un rol real del SII y confirmar los plazos legales con el texto vigente.

## Stack

Streamlit (La Ley Clara) con una pestaña nueva, «Mi barrio», y una página de firma para celular. Datos desde Croma y el servidor MCP chile-law. Firmas en SQLite.

**Puntaje estimado:** Impacto 28/35 · Creatividad 18/25 · Funcionalidad 22/25 · Técnica 13/15 = **~81/100**

Spec completa: [../.plans/letrero-claro-spec.md](../../.plans/letrero-claro-spec.md)
