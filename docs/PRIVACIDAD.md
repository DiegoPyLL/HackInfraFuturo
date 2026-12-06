# Aviso de privacidad · «Lo que viene»

«Lo que viene» es un prototipo hecho en Hack Infra Futuro 2026. No es un sitio del Gobierno de Chile.

Este aviso explica qué datos personales usa la app, para qué, a qué servicios externos los envía, en qué país y por cuánto tiempo los guarda. Lo escribimos pensando en la **Ley 21.719** de protección de datos personales, que rige desde diciembre de 2026.

**Este aviso no es asesoría legal y no reemplaza una revisión legal.** Describe lo que hace el prototipo. No afirma que el prototipo cumpla la ley. Antes de usarlo con personas reales, un abogado especialista debe revisarlo (ver «Pendiente», al final).

## Qué datos usamos y para qué

| Dato | Para qué | ¿Lo guardamos? |
|---|---|---|
| **La pregunta del chat** | Responder con fuentes oficiales | Sin cuenta, no queda en un registro de la app. Con una cuenta y la sesión iniciada, queda en tu historial (ver «Cuentas opcionales»). Sí viaja a un modelo de inteligencia artificial (IA) cuando el chat responde en vivo (ver «A quién se envían los datos») |
| **Dirección o comuna** que escribes en el buscador o en `/calle` | Ubicar el punto en el mapa | No. Se usa para obtener las coordenadas y se descarta. La caché de búsquedas vive solo en la memoria del servidor |
| **Audio de un reporte de vecino** (`/calle`) | Pasarlo a texto | **No.** La app lo transcribe y lo descarta. El servicio de transcripción lo trata según sus propias reglas (ver la tabla de servicios) |
| **Texto del reporte** | Mostrar lo que cuentan los vecinos, marcado como **no verificado** | Sí, **sin RUT, correos, teléfonos ni nombres de personas** (`hif/privacidad.py`). Ver «Límites» |
| **Ubicación del reporte** | Ubicarlo en el mapa | Sí, **aproximada**: unos 100 m en ciudad y unos 500 m en zonas de industria o mar, donde hay menos casas y 100 m puede bastar para identificar una |

La app no pide nombre, RUT, correo ni teléfono para usarla. Solo quien crea una cuenta opcional entrega un correo. Un reporte de vecino no queda ligado a una cuenta ni a un dispositivo, aunque la persona tenga la sesión iniciada.

## Cuentas opcionales

La cuenta es **opcional**. El chat, el mapa, el globo y `/calle` funcionan igual sin cuenta. La cuenta sirve para una sola cosa: guardar tus preguntas para que las vuelvas a abrir.

**Qué guardamos.** Con la sesión iniciada, el servidor guarda:

| Dato | Detalle |
|---|---|
| **Tu cuenta** | Correo, nombre (opcional) y fecha de creación. Si usas correo y contraseña, guardamos un hash de la contraseña (`scrypt` con sal propia), nunca la contraseña. Si entras con Google, guardamos el identificador que Google asigna a tu cuenta (`sub`). Si ya tenías una cuenta con contraseña y el mismo correo, la app borra esa contraseña al vincular Google: la app nunca comprobó ese correo y Google sí. Desde ese momento entras solo con Google |
| **Tus consultas** | Por cada pregunta del chat o del globo: la fecha, el lugar o lente, el perfil («vecino», «municipio», «profesional»), el texto de la pregunta, un resumen de hasta 300 caracteres de la respuesta y el origen (chat o globo) |

Tu pregunta puede incluir datos personales si los escribes (por ejemplo, tu dirección). Esos datos quedan en el historial hasta que lo borres.

**Qué no guardamos.** Sin la sesión iniciada, no guardamos nada nuevo. Tampoco guardamos el audio ni la dirección de `/calle`, ni los tokens que entrega Google.

**Dónde.** En un archivo SQLite (`data/cuentas.sqlite`) en el computador que corre el servidor. El archivo no va al repositorio. La app no envía la cuenta ni el historial a ningún servicio externo. La pregunta, como siempre, sí viaja al modelo de IA cuando el chat responde en vivo (ver la tabla de servicios).

**La sesión.** Al entrar, el navegador recibe una cookie firmada que solo contiene el número de tu cuenta y el vencimiento (30 días). La cookie no se puede leer desde JavaScript (`HttpOnly`).

**Por cuánto tiempo.** Hasta que borres las consultas o elimines la cuenta. Guardamos como máximo las **500 consultas más recientes** de cada cuenta; al pasar ese número, la app borra las más antiguas. Cerrar sesión no borra el historial.

**Cómo borrarlo.** En el botón «Mis consultas»:

- «Borrar» borra una consulta.
- «Borrar todo» borra todas tus consultas.
- «Eliminar mi cuenta» borra la cuenta y todas sus consultas. No se puede deshacer.

El borrado ocurre en la base al momento. La app no hace copias de respaldo de esta base. **Por confirmar:** si el computador que corre el servidor tiene copias de respaldo propias del disco.

## Por cuánto tiempo

- La app borra los reportes de vecinos a los **90 días** (`RETENCION_DIAS` en `hif/calle.py`). El borrado ocurre cada vez que alguien guarda o consulta un reporte.
- Los reportes de demostración del equipo no vencen y van marcados como «de demostración». **Ojo:** con el servidor en modo demostración (`--demo`), todo reporte nuevo queda marcado así y tampoco vence. Se borran con `python scripts/cargar_audios.py --borrar-demo`.
- Los servicios externos guardan los datos según sus propias reglas (ver la tabla siguiente).

## A quién se envían los datos (transferencias internacionales)

Cada fila dice qué dato recibe el servicio y qué dice **su propia documentación pública**. Lo que esa documentación no dice queda marcado **«por confirmar»**. Revisamos estas páginas el 6 de diciembre de 2026.

| Servicio | Qué recibe y cuándo | País, según el servicio | Cuánto tiempo lo guarda el servicio |
|---|---|---|---|
| **ElevenLabs** (voz) | El audio de `/calle`, para pasarlo a texto. El texto del reporte corto, cuando se usa «▶ Escuchar». Lo que se dice o escribe al agente de voz AnIA del globo | **Estados Unidos.** Su política dice que los datos personales «will be transferred to the United States for storage» ([política de privacidad](https://elevenlabs.io/privacy-policy), sección 5). Otras regiones son solo para clientes empresa ([residencia de datos](https://elevenlabs.io/docs/overview/administration/data-residency)) | Por defecto guarda el historial de lo generado. El modo sin retención es solo para clientes empresa ([Zero Retention Mode](https://elevenlabs.io/docs/developers/resources/zero-retention-mode)); este prototipo no lo usa. Puede usar los datos para entrenar sus modelos si la cuenta no lo desactiva ([uso de datos](https://elevenlabs.io/docs/help-center/legal/is-my-data-used-to-improve-eleven-labs-ai-models)). **Por confirmar:** si la cuenta del equipo lo desactivó. Para AnIA configuramos no grabar la voz y guardar las conversaciones 30 días (`PRIVACIDAD` en `hif/zona/voz.py`); **por confirmar** en el panel de ElevenLabs |
| **Anthropic** (Claude, el modelo del chat) | La pregunta del chat cuando responde en vivo (no en `--demo`). Además, el modelo puede pedir hasta 15 reportes de vecinos, ya sin nombres ni datos de contacto (herramienta `reportes_vecinos` en `hif/agente.py`) | Puede procesar en EE. UU., Europa, Asia y Australia, pero «data is stored in the US» ([dónde están los servidores](https://privacy.claude.com/en/articles/7996890-where-are-your-servers-located-do-you-host-your-models-on-eu-servers)) | Borra entradas y salidas de la API dentro de 30 días, salvo excepciones (por ejemplo, contenido marcado por infringir su política, hasta 2 años) ([plazos](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data)). Por defecto no entrena con datos de productos comerciales ([entrenamiento](https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training)) |
| **Mistral** (el modelo del globo) | La pregunta del globo cuando investiga en vivo, si hay llave de Mistral (`hif/zona/llm.py`) | **Espacio Económico Europeo** por defecto ([dónde guarda los datos](https://help.mistral.ai/en/articles/347629-where-do-you-store-my-data-or-my-organization-s-data)). Su lista de subencargados incluye empresas en EE. UU.; por ejemplo, Brave para la búsqueda web ([subencargados](https://trust.mistral.ai/subprocessors)). **Por confirmar:** si la búsqueda web del globo pasa por Brave | No da un plazo para la API ([plazos](https://help.mistral.ai/en/articles/347628-how-long-do-you-store-my-data)). Puede usar los datos de la API para entrenar si el cliente no lo desactiva ([anexo de tratamiento de datos, 2.3](https://legal.mistral.ai/terms/data-processing-addendum); [cómo desactivarlo](https://help.mistral.ai/en/articles/455207-can-i-opt-out-of-my-input-or-output-data-being-used-for-training)). **Por confirmar:** si la cuenta del equipo lo desactivó |
| **Google Maps** | Si hay llave de Google: el navegador carga el mapa desde Google (recibe la dirección IP y la zona que miras). El servidor envía a Google la dirección que buscas y, para Street View, las coordenadas | Su política dice que mantiene servidores en todo el mundo y que la información puede procesarse fuera de tu país ([política de privacidad](https://policies.google.com/privacy), «Transferencias de datos»). **Por confirmar:** en qué país procesa las consultas de Maps; no encontramos condiciones de Maps Platform que lo digan | **Por confirmar.** La política general dice que borra o anonimiza algunos registros después de un tiempo, sin dar un plazo para Maps |
| **OpenStreetMap** (Nominatim y teselas del mapa) | Sin llave de Google: el servidor envía a Nominatim la dirección que buscas. El navegador descarga las teselas (las imágenes del mapa) desde `tile.openstreetmap.org` y envía su dirección IP | La Fundación OpenStreetMap guarda los datos personales en el **Reino Unido y los Países Bajos**, salvo los de las teselas, que pasan por una red de distribución con servidores en varios países ([política de privacidad](https://osmfoundation.org/wiki/Privacy_Policy)) | **Por confirmar:** su política no da un plazo para los registros de Nominatim ni de las teselas. Pide no enviarle datos personales ([política de Nominatim](https://operations.osmfoundation.org/policies/nominatim/)) |
| **Google** (acceso con cuenta de Google) | Solo si pulsas «Continuar con Google». Tu navegador va a Google y Google recibe tu dirección IP y el aviso de que entras a esta app. Google entrega a la app tu correo, si está verificado, tu nombre y el identificador de tu cuenta (`sub`). Sin pulsar el botón, Google no recibe nada por las cuentas | La misma política general de Google: puede procesar la información fuera de tu país ([política de privacidad](https://policies.google.com/privacy), «Transferencias de datos»). **Por confirmar:** en qué país procesa el inicio de sesión | Según su política general. **Por confirmar:** un plazo específico para el registro de inicios de sesión |
| **Croma y Firecrawl** | Las búsquedas que arma el modelo del chat o del globo para encontrar normas y páginas oficiales. Pueden incluir palabras de la pregunta | **Por confirmar** | **Por confirmar** |
| **Agentes conectados al MCP `chile-law`** | La herramienta `reportes_vecinos` entrega los reportes (sin nombres ni datos de contacto, con la ubicación aproximada) a cualquier agente que se conecte a la URL pública. Ese agente puede enviarlos a su propio proveedor de IA | Depende del agente | Depende del agente |

El modo demostración (`--demo`) no envía la pregunta a ningún modelo de IA y no llama a ElevenLabs.

## Lo que no hacemos

- No enviamos observaciones, denuncias ni solicitudes en nombre de nadie. La app arma un borrador y la persona decide si lo envía.
- No pedimos nombre, RUT, correo ni teléfono para usar la app. La cuenta es opcional.
- No usamos el historial de una cuenta para nada más que mostrárselo a su dueño.
- No usamos los datos para perfilar a las personas ni para publicidad.

## Datos de terceros y de empresas

Los proyectos, fiscalizaciones y sanciones vienen de fuentes públicas oficiales (SEIA, SMA, DGA, SUBPESCA, INE) y llevan su fuente y fecha. Un reporte de vecino es lo que alguien cuenta, no un hecho comprobado, y la app lo muestra así. La imagen satelital es una inferencia indicativa.

## Límites

- **Nombres:** la app oculta un nombre solo cuando viene después de un tratamiento («don», «sra.», «dr.») o de un rol («el capataz», «la vecina»). Un nombre suelto («Juan Pérez nos gritó») o escrito en minúsculas pasa. Por eso el formulario pide no decir nombres.
- **Ubicación:** la app decide si un punto es de ciudad o de industria y mar por el tipo de territorio del reporte y por el territorio precargado más cercano (a menos de 25 km). Fuera de esos territorios usa solo el tipo que eligió la persona.

## Tus derechos

La Ley 21.719 reconoce los derechos de acceso, rectificación, supresión, oposición, portabilidad y bloqueo. Si tienes una cuenta, ves tu historial en «Mis consultas» y lo borras ahí mismo, junto con la cuenta si quieres (ver «Cuentas opcionales»). Todavía no hay una forma de descargar el historial ni de cambiar el correo.

Como guardamos los reportes sin nada que identifique a quien los envió, no podemos asociar un reporte a una persona. Para pedir que borremos uno, abre un issue en el [repositorio del proyecto](https://github.com/DiegoPyLL/HackInfraFuturo/issues) con el texto y la fecha aproximada. No pongas tus datos personales en el issue: es público.

## Pendiente

- Revisión legal por un abogado especialista y designación formal del responsable del tratamiento.
- Contratos de encargo de tratamiento con los servicios de la tabla anterior, y confirmar lo marcado «por confirmar».
- Evaluación de impacto en protección de datos para los reportes de vecinos.
- Detección de nombres más robusta.
- Un canal formal y privado (correo o formulario) para ejercer los derechos.
- Cuentas: recuperar la contraseña, descargar el historial, limitar los intentos de entrada y poder cerrar las sesiones abiertas en otros dispositivos. Hoy, cerrar sesión borra la cookie solo en ese navegador.
