# Solicitud a SoSafe · reportes vecinales agregados (#112)

Borrador. **No se ha enviado.** Lo envía una persona del equipo, desde una cuenta del equipo, si decide hacerlo.

## Por qué un correo

SoSafe es una app privada. Su API para desarrolladores ([sosafeapp.com/developers](https://www.sosafeapp.com/developers)) sirve para **crear** reportes desde otra app y recibir notificaciones, no para **leer** los reportes de una zona. Tampoco publica datos abiertos. No hacemos scraping de la app ni de su web, ni usamos cuentas personales para sacar datos: va contra sus términos y contra las reglas del equipo.

Mientras no haya respuesta:

- La celda «Reportes vecinales en SoSafe» del tablero queda en **«Sin dato»** y lleva la solicitud por Ley 20.285 a la municipalidad de la comuna (#119, `hif/zona/herramientas.py`). Varias municipalidades trabajan con SoSafe y reciben sus reportes.
- La capa `reportes_vecinos` de la Capa Calle (#81, #85) muestra los reportes que los vecinos hacen en «Lo que viene»: anónimos, **no verificados** y con la ubicación aproximada. No se inventan datos de SoSafe.

## Para quién

Equipo de alianzas o de datos de SoSafe (el contacto que aparezca en su sitio para municipios u organizaciones).

**Asunto:** Solicitud de datos agregados de reportes para un prototipo cívico (Hack Infra Futuro 2026)

---

Hola, equipo de SoSafe:

Somos un equipo que participa en Hack Infra Futuro 2026. Construimos «Lo que viene», un prototipo que muestra qué proyectos e indicadores de calidad de vida hay alrededor de un lugar: cada dato con su fuente y su fecha, y con «sin dato» cuando no lo tenemos. Lo probamos en cuatro comunas: Estación Central, Mejillones, Calbuco y Colina.

En seguridad ya mostramos los casos policiales del CEAD y los cuarteles de Carabineros y de la PDI. Nos falta lo que viven los vecinos y no siempre llega a una denuncia. Ahí los reportes de SoSafe ayudarían mucho.

Les pedimos, si es posible, un **export agregado** de los reportes de esas cuatro comunas:

1. **Conteo de reportes** por categoría (la que usa SoSafe: robo, actividad sospechosa, incivilidades, emergencias, etc.).
2. **Por semana**, de los últimos 12 meses.
3. **Por cuadrícula de unos 500 m** (o por unidad vecinal, si les acomoda más), sin coordenadas de reportes individuales.
4. **Sin datos personales**: sin nombres, teléfonos, correos, fotos, textos libres ni identificadores de usuario o dispositivo. Las celdas con menos de 5 reportes pueden ir agrupadas o en blanco, para que nadie sea identificable.
5. La **fecha de corte** del export y cómo prefieren que se cite («SoSafe, export agregado, fecha»).

Si les resulta más simple, también nos sirve un acceso de solo lectura a su API para la demo, con las mismas restricciones.

Cómo cuidaríamos los datos:

- Agregados y anonimizados **antes** de entrar a nuestro repositorio. Guardamos solo los conteos, con su fuente y fecha.
- Nunca puntos exactos: en zonas rurales, la cuadrícula de 500 m es el mínimo, porque una casa puede ser identificable con menos.
- Seguimos el aviso de privacidad del prototipo (`docs/PRIVACIDAD.md`), escrito pensando en la Ley 21.719, y el mismo criterio que aplicamos a nuestros reportes de vecinos (`hif/privacidad.py`): sin RUT, correos, teléfonos ni nombres, y ubicación aproximada.
- Se muestran como «reportes vecinales en SoSafe, no verificados», separados de los datos oficiales.
- Podemos firmar el acuerdo de uso que ustedes estimen y borrar los datos cuando lo pidan.

Gracias por leernos. Quedamos atentos a cualquier pregunta.

Saludos,
[Nombre de quien envía] · Equipo «Lo que viene», Hack Infra Futuro 2026
[Correo del equipo]

---

## Si llegan datos

1. Guardar el export en `data/lentes/<slug>/sosafe.json`, ya agregado: categoría, semana, celda de la cuadrícula, conteo, más fuente, fecha de corte y fecha de recepción.
2. Sumar la capa `sosafe` en `hif/zona/temas/sosafe.py`: la cuadrícula coloreada según la cantidad de reportes.
3. Cambiar la celda «Reportes vecinales en SoSafe» de «Sin dato» al conteo, con certeza «≈» (reportes no verificados).
4. Agregar la entrada en `data/lentes/<slug>/fuentes.json` y un test sin red.
