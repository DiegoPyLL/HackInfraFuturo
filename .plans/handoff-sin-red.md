# Traspaso: demo sin red (#72) · 6-dic-2026, ~00:15

Nota para retomar con otra herramienta (OpenCode u otra sesión) sin el contexto de la conversación.

## Dónde está el trabajo
- **Rama:** `feat/sin-red` · **PR:** #86 (DiegoPyLL/HackInfraFuturo) · **Issue:** #72 (asignado a Vafcen; Rodrigo pidió seguirlo).
- **Worktree local:** `C:/Users/Marbeck-Two/Desktop/Proyectos/HackInfraFuturo-calbuco` (el checkout principal `HackInfraFuturo/` lo usan otras sesiones: no cambiar su rama).
- `main` ya tiene el mapa al centro (#80) y el nombre «Lo que viene» (#83).

## Qué resuelve
Que la demo funcione si falla el wifi del evento. El chat en `--demo` y sus datos ya eran locales (el servidor corre en el mismo computador). Dependían de internet:

| Qué | Cómo quedó |
|---|---|
| Leaflet (venía de unpkg) | `chatbot/static/vendor/leaflet/`: copia de `leaflet@1.9.4` (sha512 verificado contra npm, licencia BSD-2). `index.html` y `calle.html` lo cargan local |
| Fondo del mapa (teselas de tile.openstreetmap.org) | No se copian (su política prohíbe descargarlas en masa). En su lugar, **mapa base vectorial** por lente: `data/lentes/<slug>/base.geojson` (tierra y mar, rutas, localidades), hecho con `scripts/precargar_base_offline.py` (una consulta a Overpass por lente). `mapa.js` lo dibuja en un *pane* bajo las teselas: con red no se nota; sin red es el fondo |
| Google Maps (si hay llaves) | Si no carga, `mapa.js` cae a Leaflet en vez de mostrar «sin conexión» |

## Archivos tocados
- `chatbot/mapa.py`: ruta `GET /api/mapa/base/{slug}` (404 si no hay archivo o el slug es inválido).
- `chatbot/static/mapa.js`: `cargarBase()` junto a `cargarLente()`; `dibujarBase(geo)` al inicio del objeto de `mapaLeaflet()` (pane `base`, z-index 150 < tilePane 200, renderer canvas); en `dibujar()`, el bloque que elige Google o Leaflet cae a Leaflet y dibuja la base.
- `chatbot/static/estilo.css`: `.mapa-base-etiqueta` (después de `.mapa-grupo span`).
- `scripts/precargar_base_offline.py` (+ `tests/test_base_offline.py`).
- `data/lentes/{calbuco,mejillones,estacion-central}/base.geojson` (175 KB, 70 KB y ~1,2 MB).

## Comandos
```bash
# levantar la demo (sin llaves ni créditos)
uv run python -m chatbot.servidor --demo --puerto 8090        # http://localhost:8090/?lente=calbuco

# regenerar el mapa base (Overpass a veces está caído: probar otro servidor)
uv run --with shapely python scripts/precargar_base_offline.py --overpass https://maps.mail.ru/osm/tools/overpass/api/interpreter
#   otros: https://overpass-api.de/api/interpreter · https://overpass.kumi.systems/api/interpreter

# tests (sin red)
uv run --extra dev pytest -q                                   # 265 passed al cerrar esta nota

# probar SIN internet: Edge instalado vía Playwright, tiempo real, bloquea todo salvo el servidor local
uv run --with playwright python scripts/probar_sin_red.py http://localhost:8090 C:/ruta/capturas
#   ojo: las capturas de Edge sin ventana con --virtual-time-budget no repintan el mapa tras una respuesta
```

## Probado
- Sin internet (`scripts/probar_sin_red.py`): la portada, una respuesta de Calbuco y el cambio a Mejillones muestran tierra y mar, rutas, localidades y todos los pines. Solo se bloquean las teselas de OSM, sin errores de JavaScript y con un solo mapa vivo. La regla «la costa deja la tierra a la izquierda» clasificó bien islas y costa.
- Arreglada una carrera: si otra respuesta reemplazaba el panel mientras el mapa esperaba su base, el mapa viejo quedaba vivo. Ahora se destruye.
- Las rutas van recortadas al área del mapa base (fuera de ella el fondo es gris). Mejora posible cuando Overpass responda: subir `MARGEN_GRADOS` para que el área llene la vista inicial.
- En Estación Central se quitaron los lugares `neighbourhood` (condominios que se encimaban): quedan 11 nombres.
- Windows: `hif/zona/afectacion.py` fallaba al importar sin `tzdata` (venía de #84). Arreglado aparte en #89 (respaldo UTC−3).

## Pendiente
- [ ] Marcar #86 como listo y mergear (ver coordinación). Después, marcar en #72 la tarea «funcione sin red».
- [ ] Opcional: *service worker* (`/sw.js`) que guarde las teselas ya vistas durante el ensayo, para que sin red se vea el fondo «bonito» de lo ensayado (usar `crossOrigin` en el `tileLayer`, para que no sean respuestas opacas).
- [ ] #72 sigue con: elegir la pantalla de la mesa (recomendado: este chat con mapa al centro) y ajustar el guion (#65) y `docs/DEMO.md`.

## Coordinación con otras sesiones
- **proyectos-50**, PR #88 (#81, reportes de vecinos en el mapa): también toca `mapa.js`. Acuerdo: ellos agregan funciones entre `cercanos()` y `buscador()`, el contador en `detalleProyecto()`/`popupGrupo()`, la capa después de `encuadrar` y métodos al final de cada adaptador. Este PR solo toca lo listado arriba. El que mergee segundo hace rebase.
- **proyectos-d2**, PR #75: toca `enviar()` en `app.js` (variable `ultimaLente`); este PR no toca `app.js`.
- No cambiar la rama del checkout principal `HackInfraFuturo/`: trabajar en worktrees propios.
