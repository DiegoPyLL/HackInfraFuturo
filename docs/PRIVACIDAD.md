# Aviso de privacidad · «Lo que viene»

«Lo que viene» es un prototipo hecho en Hack Infra Futuro 2026. No es un sitio del Gobierno de Chile.

Este aviso explica qué datos personales usa la app, para qué, a qué servicios externos los envía, en qué país y por cuánto tiempo los guarda. Lo escribimos pensando en la **Ley 21.719** de protección de datos personales, que rige desde diciembre de 2026.

**Este aviso no es asesoría legal y no reemplaza una revisión legal.** Describe lo que hace el prototipo. No afirma que el prototipo cumpla la ley. Antes de usarlo con personas reales, un abogado especialista debe revisarlo (ver «Pendiente», al final).

## Qué datos usamos y para qué

| Dato | Para qué | ¿Lo guardamos? |
|---|---|---|
| **La pregunta del chat** | Responder con fuentes oficiales, y saber qué pregunta la gente y qué no sabemos responder | **Sí**, en la bitácora de consultas (`hif/consultas.py`, [CONSULTAS.md](CONSULTAS.md)), **sin RUT, correos, teléfonos ni nombres de personas**, junto a lo que respondió la app y las fuentes que usó. También viaja a un modelo de inteligencia artificial (IA) cuando el chat responde en vivo (ver «A quién se envían los datos») |
| **Dirección o comuna** que escribes en el buscador o en `/calle` | Ubicar el punto en el mapa | Si es parte de una consulta, **sí**: queda en la bitácora como la escribiste (sin RUT, correos ni teléfonos) y las coordenadas, redondeadas a unos 10 m. Lo de `/calle` se usa para obtener las coordenadas y se descarta |
| **Audio de un reporte de vecino** (`/calle`) | Pasarlo a texto | **No.** La app lo transcribe y lo descarta. El servicio de transcripción lo trata según sus propias reglas (ver la tabla de servicios) |
| **Texto del reporte** | Mostrar lo que cuentan los vecinos, marcado como **no verificado** | Sí, **sin RUT, correos, teléfonos ni nombres de personas** (`hif/privacidad.py`). Ver «Límites» |
| **Ubicación del reporte** | Ubicarlo en el mapa | Sí, **aproximada**: unos 100 m en ciudad y unos 500 m en zonas de industria o mar, donde hay menos casas y 100 m puede bastar para identificar una |
| **Quién consulta** | Saber si dos consultas vienen de la misma persona (para contar personas y no consultas repetidas) | **Un seudónimo, nunca la IP.** La IP se transforma con una clave secreta del servidor (HMAC-SHA256) y se guarda solo el resultado, del que no se puede volver a la IP. También el tipo de navegador («chrome · móvil»), no su identificación completa |
| **Sesión del navegador** | Agrupar las preguntas de una misma conversación | Un número al azar que crea tu navegador (`localStorage`), sin relación con tu identidad. Se borra al borrar los datos del sitio |
| **«¿Te sirvió?»** | Mejorar las respuestas | Sí, el sí o el no y, si lo escribes, qué te faltó (sin RUT, correos, teléfonos ni nombres). En el sitio público se guarda solo el sí o el no |

La app no pide nombre, RUT, correo ni teléfono. Un reporte no queda ligado a una cuenta ni a un dispositivo.

## Por cuánto tiempo

- La bitácora de consultas borra cada consulta a los **365 días** (`CONSULTAS_DIAS`) y el registro de cada request a los **90 días** (`SOLICITUDES_DIAS`). Solo la puede leer el equipo, desde el servidor o con su llave (`CONSULTAS_TOKEN`).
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
| **Google Gemini** (respaldo del modelo del globo) | La pregunta y la ficha (datos oficiales del lugar) cuando Mistral no responde, y en el sitio público con `ZONA_PUBLICO_IA=1` (`hif/zona/llm.py`) | **Por confirmar:** la API de Gemini procesa en la infraestructura de Google, sin región fija en el plan usado | **Por confirmar:** en el plan gratis de la API, Google puede usar las entradas para mejorar sus productos; en el plan pagado, no. Revisar qué plan tiene la llave |
| **Google Maps** | Si hay llave de Google: el navegador carga el mapa desde Google (recibe la dirección IP y la zona que miras). El servidor envía a Google la dirección que buscas y, para Street View, las coordenadas | Su política dice que mantiene servidores en todo el mundo y que la información puede procesarse fuera de tu país ([política de privacidad](https://policies.google.com/privacy), «Transferencias de datos»). **Por confirmar:** en qué país procesa las consultas de Maps; no encontramos condiciones de Maps Platform que lo digan | **Por confirmar.** La política general dice que borra o anonimiza algunos registros después de un tiempo, sin dar un plazo para Maps |
| **OpenStreetMap** (Nominatim y teselas del mapa) | Sin llave de Google: el servidor envía a Nominatim la dirección que buscas. El navegador descarga las teselas (las imágenes del mapa) desde `tile.openstreetmap.org` y envía su dirección IP | La Fundación OpenStreetMap guarda los datos personales en el **Reino Unido y los Países Bajos**, salvo los de las teselas, que pasan por una red de distribución con servidores en varios países ([política de privacidad](https://osmfoundation.org/wiki/Privacy_Policy)) | **Por confirmar:** su política no da un plazo para los registros de Nominatim ni de las teselas. Pide no enviarle datos personales ([política de Nominatim](https://operations.osmfoundation.org/policies/nominatim/)) |
| **Croma y Firecrawl** | Las búsquedas que arma el modelo del chat o del globo para encontrar normas y páginas oficiales. Pueden incluir palabras de la pregunta | **Por confirmar** | **Por confirmar** |
| **Agentes conectados al MCP `chile-law`** | La herramienta `reportes_vecinos` entrega los reportes (sin nombres ni datos de contacto, con la ubicación aproximada) a cualquier agente que se conecte a la URL pública. Ese agente puede enviarlos a su propio proveedor de IA | Depende del agente | Depende del agente |
| **Supabase** (copia de la bitácora) | Si hay `SUPABASE_URL` y `SUPABASE_SECRET_KEY`: cada consulta ya sin datos personales (pregunta, lugar redondeado a ~10 m, respuesta, fuentes y traza), las respuestas a «¿Te sirvió?» y los pedidos «aprender a responder». Nunca la IP, el seudónimo del visitante ni la sesión (`hif/services/supabase.py`) | **Por confirmar:** depende de la región elegida al crear el proyecto (se ve en Settings ▶ General) | Mientras exista el proyecto. Las tablas no se borran solas: **por definir** un borrado al año, como la bitácora local |

El modo demostración (`--demo`) no envía la pregunta a ningún modelo de IA y no llama a ElevenLabs.

## Lo que no hacemos

- No enviamos observaciones, denuncias ni solicitudes en nombre de nadie. La app arma un borrador y la persona decide si lo envía.
- No pedimos nombre, RUT, correo ni teléfono para usar la app.
- No usamos los datos para perfilar a las personas ni para publicidad.

## Datos de terceros y de empresas

Los proyectos, fiscalizaciones y sanciones vienen de fuentes públicas oficiales (SEIA, SMA, DGA, SUBPESCA, INE) y llevan su fuente y fecha. Un reporte de vecino es lo que alguien cuenta, no un hecho comprobado, y la app lo muestra así. La imagen satelital es una inferencia indicativa.

## Páginas guardadas de la web

Las páginas públicas que la app lee con Firecrawl (fichas del SNIFA, expedientes del SEIA, sitios municipales), y los cambios que detectan en ellas los monitores de Firecrawl, quedan guardados en un archivo local (`data/almacen.sqlite`, [hif/almacen.py](../hif/almacen.py)) para poder buscarlas y ver qué cambió. Al guardar se quitan RUT, correos y teléfonos. Esas páginas pueden nombrar a personas naturales (un titular, un denunciante), y un nombre no se puede quitar de forma confiable; por eso el archivo no se publica en el repositorio ni en el sitio, la búsqueda no está disponible en el sitio público y se usa para buscar por tema, lugar o proyecto, nunca para ubicar a una persona.

## Límites

- **Nombres:** la app oculta un nombre solo cuando viene después de un tratamiento («don», «sra.», «dr.») o de un rol («el capataz», «la vecina»). Un nombre suelto («Juan Pérez nos gritó») o escrito en minúsculas pasa. Por eso el formulario pide no decir nombres.
- **Ubicación:** la app decide si un punto es de ciudad o de industria y mar por el tipo de territorio del reporte y por el territorio precargado más cercano (a menos de 25 km). Fuera de esos territorios usa solo el tipo que eligió la persona.

## Tus derechos

La Ley 21.719 reconoce los derechos de acceso, rectificación, supresión, oposición, portabilidad y bloqueo. Como guardamos los reportes sin nada que identifique a quien los envió, no podemos asociar un reporte a una persona. Para pedir que borremos uno, abre un issue en el [repositorio del proyecto](https://github.com/VolutusDevelopment/Barrioscopio/issues) con el texto y la fecha aproximada. No pongas tus datos personales en el issue: es público.

## Pendiente

- Revisión legal por un abogado especialista y designación formal del responsable del tratamiento.
- Contratos de encargo de tratamiento con los servicios de la tabla anterior, y confirmar lo marcado «por confirmar».
- Evaluación de impacto en protección de datos para los reportes de vecinos.
- Detección de nombres más robusta.
- Un canal formal y privado (correo o formulario) para ejercer los derechos.
