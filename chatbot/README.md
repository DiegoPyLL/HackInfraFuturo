# Chat «Lo que viene»

Interfaz de chat inspirada en America.gov: una portada con una sola pregunta y, al enviarla, una conversación con la barra de chat fija abajo. Responde con el agente de normativa (`hif.agente`), que verifica cada cita contra el texto oficial.

```bash
python -m chatbot.servidor --demo     # respuestas de ejemplo: sin llaves ni créditos, para trabajar la interfaz
python -m chatbot.servidor            # agente real (Claude + Croma): gasta créditos
```

Abre http://localhost:8080. Con `--host 0.0.0.0` se abre en la red local, por ejemplo para probar desde un celular. No hay dependencias nuevas: Starlette y uvicorn ya vienen con `mcp`.

**Link directo a una pregunta** (para un QR o la demo): `http://localhost:8080/?q=¿Necesito permiso para ampliar mi casa?&perfil=vecino`

## Capa Calle de «Lo que viene»: reportes de vecinos por voz (issue #38)

En `/calle` (enlace «Reportar»), una persona elige su territorio (ciudad, industria o mar, o «no sé»), graba o sube un audio o lo escribe, e indica dónde es: su ubicación, una dirección o el proyecto. El servidor transcribe el audio con ElevenLabs, lo clasifica por tema y gravedad, y lo asocia al proyecto más cercano (a menos de 1 km). La lógica está en [hif/calle.py](../hif/calle.py).

- **Temas por lente:** ciudad (ruido, faena, vereda cerrada, falta de agua; los de obra pública van aquí), industria (polvo, olor, camiones) y mar (mortandad, basura de centros de cultivo, olor, marea roja). La lente es la que eligió la persona; si no eligió, la del proyecto asociado; si no hay proyecto, la que sugieren las palabras.
- **Clasificación por palabras clave, sin IA:** es gratis, instantánea y muestra por qué clasificó así. Gravedad alta (daño a personas o algo masivo), media (dura o se repite) o baja.
- **Proyectos:** salen del motor del #33 (`hif.zona.herramientas.buscar_proyectos`), que lee las precargas de `data/lentes/` (SEIA, SMA y SUBPESCA) de Estación Central, Mejillones y Calbuco. Solo se asocian los proyectos con ubicación precisa (✔) y no se consultan los permisos del INE en vivo (`calle.proyectos_cercanos`). Fuera de esas precargas, el reporte queda en el mapa sin proyecto asociado.
- **En el mapa común:** los reportes son una capa más del motor (`calle.capa_reportes`, `tipo: reporte_vecino`, con «Reporte ciudadano, no verificado» en `detalle`). La suman la investigación de zonas (`proyectos.capas` y `mapa.capas` del contrato), `GET /api/herramientas/reportes` y la herramienta MCP `reportes_vecinos`.
- **Privacidad (Ley 21.719):** el audio se transcribe y se descarta; la dirección se geocodifica (Nominatim, con caché solo en memoria) y se descarta; se guarda solo lat/lon redondeadas (~100 m en ciudad y ~500 m en industria y mar, por la lente o por el territorio precargado más cercano) y el texto sin RUT, correos, teléfonos ni nombres de personas (`hif.privacidad`). No se pide nombre ni contacto. Los reportes se borran a los 90 días (`calle.RETENCION_DIAS`); los de demostración no vencen. Archivo: `data/processed/reportes_vecinos.jsonl`. Aviso completo: [docs/PRIVACIDAD.md](../docs/PRIVACIDAD.md).
- **No verificado:** la herramienta `reportes_vecinos` y la página dicen siempre que son relatos de vecinos, no hechos comprobados.
- **En `--demo`** no se llama a ElevenLabs: un audio sin texto recibe una transcripción de ejemplo, marcada en pantalla.
- **El micrófono y el GPS** solo funcionan en `localhost` o con HTTPS. Desde un celular en la red local, usa el túnel (ngrok) o sube un archivo.

Audios de prueba para la demo (CSV con `archivo, texto, lat, lon, direccion, proyecto, lente`):

```bash
python scripts/cargar_audios.py audios/reportes.csv --probar    # muestra la clasificación sin guardar
python scripts/cargar_audios.py audios/reportes.csv             # transcribe con ElevenLabs y guarda
```

| Ruta | Qué hace |
|---|---|
| `GET /api/proyectos?lat&lon[&lente&radio_m&limite]` | Proyectos ✔ cercanos, del más cercano al más lejano (máximo 300 por respuesta) |
| `GET /api/reportes[?lat&lon&radio_m&lente&proyecto]` | Herramienta `reportes_vecinos`: reportes del más nuevo al más antiguo, con resumen por tema y gravedad y el aviso de que no están verificados |
| `POST /api/reportes` | Formulario multipart: `audio` (archivo) o `texto`; `lat` + `lon`, `direccion` o `proyecto`; `lente` opcional. Responde 201 con el reporte |

## Archivos

| Archivo | Qué hace |
|---|---|
| `servidor.py` | Sirve `static/` y `POST /api/preguntar`. Adapta la respuesta del agente al formato de la interfaz |
| `demo.py` | Respuestas de ejemplo para `--demo`, marcadas como tales en pantalla |
| `static/index.html` | Portada (saludo, caja de pregunta, ejemplos, confianza) y barra de chat |
| `static/estilo.css` | Estilos. Colores y radios en variables al inicio |
| `static/app.js` | Lógica del chat, sin frameworks ni build: se edita y se recarga |
| `static/calle.html`, `static/calle.js` | Página «Reportar» de la capa Calle: lente, grabadora, ubicación y mapa de reportes |

## Contrato de `POST /api/preguntar`

Entrada: `{"pregunta": str, "perfil": "vecino" | "municipio" | "profesional", "lente"?: str}`. `lente` es la de la respuesta anterior (`mapa.lente`): en `--demo`, una pregunta que no nombra la comuna («¿Alguna ha sido sancionada?») sigue en esa lente.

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
| `mapa.cielo` `{lectura, antes{fecha, url}, despues{fecha, url}, limites, atribucion, …}` | Capa Cielo (#39): bloque plegable «Satélite antes y después» bajo el mapa (funciona sin red) y botones para superponer cada imagen en el mapa. Siempre con la etiqueta «Inferencia satelital, indicativa». Ver `docs/CIELO.md` |

Hoy el agente real devuelve `respuesta`, `citas`, `advertencias` y `fuentes`. `mapa`, `ficha` y `accion` se ven en `--demo`. Para que salgan con datos reales, el agente tiene que sumar esas herramientas (GeoIDE, SII, INE, Red Movilidad); la interfaz no necesita cambios.

## Pendientes

- El agente real todavía no recibe el historial de la conversación; en `--demo` solo se recuerda la lente.
- El mapa y las teselas vienen de internet (unpkg y OpenStreetMap). Sin red, la tarjeta del mapa avisa y el resto funciona.
- Antes se llamó «Chile Claro». El nombre está en `index.html`, `calle.html` y `app.js` (#72).
- No usa colores, escudos ni marcas del Gobierno de Chile, y la barra superior avisa que no es un sitio oficial.
