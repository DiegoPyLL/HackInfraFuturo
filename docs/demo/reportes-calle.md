# Reportes de vecinos para la demo (Capa Calle, #82)

`reportes-calle.csv` es un guion de **24 reportes**, 8 por lente, con temas y gravedades variados y anclados a proyectos que se ven en el mapa. Así la capa de reportes (#81) y el contador «🗣 N vecinos reportan…» tienen qué mostrar.

| Lente | Lugar | Temas |
|---|---|---|
| ciudad | Estación Central | ruido, vereda cerrada, falta de agua, faena |
| industria | Mejillones | polvo, olor, camiones |
| mar | Calbuco (canal Caicaén) | mortandad, basura de centros de cultivo, olor, marea roja |

La columna `esperado` dice cómo debe clasificarse cada uno (tema · gravedad). Hoy coinciden los 24.

## Cargar sin grabar (solo texto)

```bash
uv run python scripts/cargar_audios.py docs/demo/reportes-calle.csv --sin-voz --probar   # revisa, no guarda
uv run python scripts/cargar_audios.py docs/demo/reportes-calle.csv --sin-voz            # guarda
```

No gasta créditos. Todos quedan marcados **de demostración**, y el mapa y el agente lo dicen.

## Cargar con las voces del equipo

1. Graben cada texto del guion (webm, mp3 o m4a) y guarden los archivos en `audios/` en la raíz del repo. Esa carpeta **no se versiona**.
2. Copien el CSV a `audios/reportes.csv` y llenen la columna `archivo` con el nombre de cada grabación.
3. `uv run python scripts/cargar_audios.py audios/reportes.csv --probar` y después sin `--probar`. Transcribe con ElevenLabs, así que gasta créditos.

## Después de la demo (Ley 21.719)

```bash
uv run python scripts/cargar_audios.py --borrar-demo   # quita los reportes de demostración, deja el resto
```

Luego borren la carpeta `audios/`. El script nunca guarda el audio ni la dirección, y el texto queda sin RUT, correos ni teléfonos en `data/processed/reportes_vecinos.jsonl`, que tampoco se versiona.
