# Chatbot «Chile Claro»

Interfaz de chat inspirada en America.gov: una portada con una sola pregunta y, al enviarla, una conversación con la barra de chat fija abajo. Responde con el agente de normativa (`hif.agente`), que verifica cada cita contra el texto oficial.

```bash
python -m chatbot.servidor --demo     # respuestas de ejemplo: sin llaves ni créditos, para trabajar la interfaz
python -m chatbot.servidor            # agente real (Claude + Croma): gasta créditos
```

Abre http://localhost:8080. Con `--host 0.0.0.0` se abre en la red local, por ejemplo para probar desde un celular. No hay dependencias nuevas: Starlette y uvicorn ya vienen con `mcp`.

**Link directo a una pregunta** (para un QR o la demo): `http://localhost:8080/?q=¿Necesito permiso para ampliar mi casa?&perfil=vecino`

## Archivos

| Archivo | Qué hace |
|---|---|
| `servidor.py` | Sirve `static/` y `POST /api/preguntar`. Adapta la respuesta del agente al formato de la interfaz |
| `demo.py` | Respuestas de ejemplo para `--demo`, marcadas como tales en pantalla |
| `static/index.html` | Portada (saludo, caja de pregunta, ejemplos, confianza) y barra de chat |
| `static/estilo.css` | Estilos. Colores y radios en variables al inicio |
| `static/app.js` | Lógica del chat, sin frameworks ni build: se edita y se recarga |

## Contrato de `POST /api/preguntar`

Entrada: `{"pregunta": str, "perfil": "vecino" | "municipio" | "profesional"}`

Salida (la interfaz dibuja cada pieza solo si viene):

| Campo | Qué se ve |
|---|---|
| `respuesta` | Texto. Admite párrafos y `**negrita**` |
| `citas[]` `{norma, articulo, texto, url, oficial}` | Chips «LGUC · Artículo 116 ✔» que despliegan la cita literal y el enlace oficial |
| `advertencias[]` | Avisos en amarillo |
| `fuentes[]` `{titulo, url, oficial, vigencia}` | Lista desplegable «Fuentes consultadas» |
| `mapa` `{lat, lon, etiqueta}` | Mapa (Leaflet + OpenStreetMap) con el punto y un radio de 500 m |
| `ficha` `{titulo, capas[{titulo, items[{dato, valor, fuente, responsable, fecha}]}]}` | Tarjetas desplegables por capa (Territorio, Sociedad, Ciudad) |
| `accion` `{titulo, destinatario, borrador}` | «¿A quién le pregunto?» con el borrador editable y un botón para copiarlo |
| `cielo` `{estado, lectura, antes{fecha, url}, despues{fecha, url}, indice, advertencias, limites_imagen}` o `null` | Capa Cielo (#39): imagen satelital antes y después, siempre con la etiqueta «Inferencia satelital, indicativa». Ver `docs/CIELO.md` |

Hoy el agente real devuelve `respuesta`, `citas`, `advertencias` y `fuentes`. `mapa`, `ficha` y `accion` se ven en `--demo`. Para que salgan con datos reales, el agente tiene que sumar esas herramientas (GeoIDE, SII, INE, Red Movilidad); la interfaz no necesita cambios.

## Pendientes

- Cada pregunta va sola: el agente todavía no recibe el historial de la conversación.
- El mapa y las teselas vienen de internet (unpkg y OpenStreetMap). Sin red, la tarjeta del mapa avisa y el resto funciona.
- El nombre «Chile Claro» es provisorio: está en `index.html` y en `app.js`.
- No usa colores, escudos ni marcas del Gobierno de Chile, y la barra superior avisa que no es un sitio oficial.
