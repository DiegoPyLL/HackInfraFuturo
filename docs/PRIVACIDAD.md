# Aviso de privacidad · «Lo que viene»

Prototipo hecho en Hack Infra Futuro 2026. No es un sitio del Gobierno de Chile. Este aviso explica qué datos personales trata «Lo que viene», para qué, con quién se comparten y por cuánto tiempo, según la **Ley 21.719** de protección de datos personales, vigente desde diciembre de 2026.

Es un aviso de prototipo: antes de usarlo con personas reales, debe revisarlo un abogado especialista (ver «Pendiente» al final).

## Qué datos tratamos y para qué

| Dato | Para qué | ¿Se guarda? |
|---|---|---|
| **La pregunta del chat** | Responder con fuentes oficiales | No queda en un registro de «Lo que viene». Viaja al modelo de IA cuando el chat corre en vivo (ver «Con quién se comparte») |
| **Dirección o comuna** | Ubicar el punto en el mapa | No. Se usa para obtener coordenadas y se descarta |
| **Audio de un reporte de vecino** (`/calle`) | Pasarlo a texto | **No.** Se transcribe y se descarta |
| **Texto del reporte** | Mostrar lo que cuentan los vecinos, marcado como **no verificado** | Sí, **sin RUT, correos, teléfonos ni nombres de personas** (`hif/privacidad.py`) |
| **Ubicación del reporte** | Ubicarlo en el mapa | Sí, **aproximada**: ~100 m en ciudad y ~500 m en zonas industriales o costeras, donde hay menos casas |

Los reportes de vecinos **no se le entregan al modelo de IA** ni se ligan a una cuenta, un nombre o un dispositivo.

## Por cuánto tiempo

Los reportes se borran solos a los **90 días** (`RETENCION_DIAS` en `hif/calle.py`). Los reportes de demostración del equipo no vencen y están marcados como tales.

## Con quién se comparte (transferencias internacionales)

| Servicio | Qué recibe | País | Cuándo |
|---|---|---|---|
| ElevenLabs | Audio del reporte (para transcribir) y texto de la respuesta (para leerla en voz alta) | Estados Unidos | Solo si se usa la voz |
| Mistral | Pregunta del chat | Unión Europea | Solo con el agente en vivo, no en el modo demostración |
| Google Maps | Dirección buscada y vista del mapa | Estados Unidos | Si el mapa usa Google |
| OpenStreetMap (Nominatim) | Dirección buscada | Unión Europea | Si el mapa usa OpenStreetMap |

El modo demostración (`--demo`) no envía la pregunta a ningún modelo de IA.

## Lo que no hacemos

- No enviamos observaciones, denuncias ni solicitudes en nombre de nadie: la app arma un borrador y la persona decide si lo envía.
- No pedimos nombre, RUT, correo ni teléfono para usar la app.
- No usamos los datos para perfilar a las personas ni para publicidad.

## Datos de terceros y de empresas

Los proyectos, fiscalizaciones y sanciones vienen de fuentes públicas oficiales (SEIA, SMA, DGA, SUBPESCA, INE) y llevan su fuente y fecha. Un reporte de vecino es lo que alguien cuenta, no un hecho comprobado, y así se muestra. La imagen satelital es una inferencia indicativa.

## Tus derechos

La Ley 21.719 reconoce los derechos de acceso, rectificación, supresión, oposición, portabilidad y bloqueo. Como los reportes se guardan sin nada que identifique a quien los envió, no podemos asociar un reporte a una persona. Para pedir que se borre uno, escribe al equipo indicando el texto y la fecha aproximada, mediante un issue en el repositorio del proyecto.

## Pendiente (roadmap de cumplimiento)

- Revisión legal por un abogado especialista y designación formal del responsable del tratamiento.
- Contratos de encargo de tratamiento con los proveedores de la tabla anterior.
- Evaluación de impacto en protección de datos para los reportes de vecinos.
- Detección de nombres más robusta: hoy es una heurística que oculta nombres después de un tratamiento («don», «sra.») o de un rol («el capataz»); un nombre suelto puede pasar. Por eso el formulario pide no nombrar a otras personas.
- Un canal formal (correo o formulario) para ejercer los derechos.
