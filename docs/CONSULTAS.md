# Bitácora de consultas

Cada pregunta que se le hace al sistema queda guardada, indexada y con su trazabilidad completa. Así se sabe qué
pregunta la gente, qué no sabemos responder, qué fuente falla y si la respuesta le sirvió a quien preguntó: cada
persona que usa la app alimenta el sistema.

Código: [`hif/consultas.py`](../hif/consultas.py) (guardar y leer), [`hif/zona/api_consultas.py`](../hif/zona/api_consultas.py)
(rutas), [`dashboard/src/consultas/`](../dashboard/src/consultas/) (la página `/consultas`) y
[`scripts/consultas.py`](../scripts/consultas.py) (terminal). Pruebas: [`tests/test_consultas.py`](../tests/test_consultas.py).

## Qué se guarda

| Nivel | Qué | Dónde |
|---|---|---|
| **Cada request** a `/api`, `/v1` y `/mcp` | Método, ruta, parámetros, código, milisegundos, bytes, canal, origen, seudónimo de quien llamó, sesión, tipo de navegador, versión del código | `solicitudes` |
| **Cada consulta al motor**, venga de la pantalla, de AnIA, de `/v1`, del MCP o de un script | Lo que se pidió (pregunta, lugar, perfil, lente) · lo que entendió el motor (tipo, motivo, lugar ubicado, comuna, región, coordenadas, lente, precarga) · lo que respondió (estado, respuesta, puntos con cita, citas descartadas, lo que no sabe, modelo) · cómo lo hizo (datos, proyectos, tokens, búsquedas, llamadas al modelo, segundos) · de dónde vino (canal, origen, seudónimo, sesión, request, versión del código) | `consultas` |
| **Cada fuente de cada consulta** | Estado (ok, sin dato, error), milisegundos y detalle | `consulta_fuentes` |
| **La traza** | Cada evento que vio la pantalla, en orden y comprimido: con ella se reproduce la consulta paso a paso. Un evento de más de 150 mil caracteres (un mapa entero) queda resumido | `trazas` |
| **«¿Te sirvió?»** | Sí o no y, si lo escribe, qué le faltó | `valoraciones` |
| **El índice** | Búsqueda por palabras sin tildes ni mayúsculas en la pregunta, el lugar, la comuna, el tipo y la respuesta (SQLite FTS5) | `indice` |

**Estados** de una consulta: `respondida` (con citas verificadas), `prensa` (sin respuesta redactada, pero respondió con una frase textual de una noticia, con su medio y enlace), `sin_respuesta` (sacó la ficha, sin respuesta
redactada), `aclaracion` (se detuvo a preguntar un dato), `fuera_de_alcance`, `error`, `cortada` (quien preguntó se fue)
y `en_curso`.

**Huella**: la misma pregunta escrita distinto («¿Qué van a construir?», «que van a construir») tiene la misma huella.
Con ella se cuentan las preguntas frecuentes y las que nunca se respondieron.

**Trazabilidad de punta a punta**: la API responde cada request con la cabecera `X-Solicitud-Id`. En una investigación,
ese id es también el de la consulta: la pantalla lo guarda y lo usa para «¿Te sirvió?». Con él se encuentra la consulta
en la bitácora, su request, sus fuentes y su traza.

## Cómo se consulta

Desde el navegador del servidor: **`/consultas`** (por ejemplo `http://localhost:5173/consultas`). Muestra los totales,
lo que más preguntan, lo que no sabemos responder, las fuentes que fallan, lo que opinan, por dónde llegan y por
comuna; la lista con búsqueda y filtros, y el detalle de cada consulta con su traza. Exporta a CSV o JSON Lines.

Por la API (descritas en `/api/docs`, etiqueta «Bitácora»):

| Ruta | Para qué |
|---|---|
| `GET /api/consultas?q=sol&comuna=Las Condes&estado=respondida` | Buscar. Filtros: `estado`, `canal`, `origen`, `tipo`, `comuna`, `lente`, `sesion`, `visitante`, `huella`, `desde`, `hasta`, `valorada`. Pagina con `antes` |
| `GET /api/consultas/resumen?dias=30` | Totales, por día, estado, tipo, canal, origen y comuna; frecuentes; sin respuesta; fuentes con su tasa de error; valoraciones; latencia por ruta |
| `GET /api/consultas/{id}?traza=1` | Una consulta, con sus fuentes, valoraciones, request y traza |
| `GET /api/consultas/exportar?formato=csv` | Todas las que calzan, en CSV o JSON Lines |
| `POST /api/consultas/{id}/valoracion` | `{"util": false, "comentario": "…"}` |
| `GET /api/solicitudes?ruta=/api/investigar` | Los requests |

Desde la terminal:

```bash
uv run python scripts/consultas.py resumen --dias 7
uv run python scripts/consultas.py buscar "sol" --comuna "Las Condes"
uv run python scripts/consultas.py ver 20261208-031522.123-a1b2c3 --traza
uv run python scripts/consultas.py exportar --formato csv > consultas.csv
uv run python scripts/consultas.py respaldar      # copia de hoy en data/respaldos/
```

## Quién puede leerla

Las preguntas pueden decir dónde vive alguien. Por eso **leer** la bitácora pide una de dos cosas:

- estar en el computador del servidor (la petición llega desde `127.0.0.1` y sin pasar por un proxy ni un túnel), o
- la llave del equipo: `CONSULTAS_TOKEN` en el entorno del servidor y `Authorization: Bearer <llave>` en la petición.
  La página `/consultas` la pide si hace falta.

Por el túnel de ngrok o en el sitio público (`ZONA_PUBLICO=1`), sin llave, responde 403. **Valorar** no pide llave:
basta el id de la consulta, que solo tiene quien la hizo. En el sitio público se guarda solo el sí o el no, sin texto.

## Privacidad

Ver [PRIVACIDAD.md](PRIVACIDAD.md). En corto:

- **La IP nunca se guarda.** Queda un seudónimo: HMAC-SHA256 de la IP con una sal secreta (`CONSULTAS_SAL`, o
  `data/consultas.sal`, que se crea sola y no va a git). Permite saber que dos consultas son de la misma persona, no
  quién es. La sesión es un número al azar del navegador.
- A la pregunta, al lugar, a los comentarios y a la traza se les quitan **RUT, correos, teléfonos y nombres de
  personas** (`hif/privacidad.py`). Los nombres se detectan con una heurística: uno suelto puede pasar.
- Las coordenadas se redondean a 4 decimales (unos 10 m). La dirección queda como se escribió.
- **Retención**: las consultas se borran a los `CONSULTAS_DIAS` días (365) y los requests a los `SOLICITUDES_DIAS`
  (90). La limpieza corre sola una vez al día.

## Configuración

| Variable | Por defecto | Qué hace |
|---|---|---|
| `CONSULTAS` | `1` | `0` apaga la bitácora |
| `CONSULTAS_DB` | `data/consultas.sqlite` | Dónde se guarda |
| `CONSULTAS_TOKEN` | — | Llave para leerla desde afuera del servidor |
| `CONSULTAS_SAL` | `data/consultas.sal` | La clave de los seudónimos. Cambiarla corta la relación con los seudónimos anteriores |
| `CONSULTAS_DIAS` | `365` | Días que se guarda cada consulta |
| `SOLICITUDES_DIAS` | `90` | Días que se guarda cada request |

## Cómo funciona por dentro

- El motor (`hif.zona.investigar.investigar`) lleva el decorador `@consultas.registrada`: cada llamada, venga de donde
  venga, se observa evento por evento sin cambiar lo que se responde. Al empezar se anota la consulta `en_curso`; al
  terminar (o si se corta o falla) se completa, con sus fuentes, su traza y su entrada en el índice.
- El middleware `consultas.Bitacora` anota cada request y lo deja en una variable de contexto: así la consulta sabe de
  qué request vino, su canal, su origen (`X-Origen`: pantalla, agente, enlace) y su sesión (`X-Sesion`).
- Todo se escribe en un **hilo aparte**, en tandas: guardar nunca demora ni interrumpe una consulta, y si falla queda
  en el log. Antes de leer se espera lo pendiente.
- Es SQLite en modo WAL: un archivo, sin servidor, con lecturas concurrentes. Las pruebas usan cada una su propia
  bitácora (`tests/conftest.py`).
