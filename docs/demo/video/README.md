# Video de la demo

Los scripts y el guion con que se grabaron los videos de la demo (Estación Central y el flujo de la interfaz).

Los videos y la voz pesan ~300 MB, así que no están en el repo. Están en el release
[demo-videos-2026-12](https://github.com/VolutusDevelopment/Barrioscopio/releases/tag/demo-videos-2026-12):

| Archivo | Qué es |
|---|---|
| `demo-estacion-central-con-voz.mp4` | Demo de Estación Central con la voz de AnIA |
| `demo-estacion-central-sin-voz.mp4` | La misma demo, sin voz |
| `demo-estacion-central-anterior.mp4` | Versión anterior (guion en `anterior/guion.txt`) |
| `flujo-interfaz-2026-12-07.mp4` | Recorrido por la interfaz |
| `voz-ania.wav` | La voz de AnIA, sola |

## Qué hay aquí

- `demo-estacion-central.mjs` y `flujo-interfaz.mjs`: graban la pantalla con Playwright.
- `post.py`: une la grabación con la voz y recorta (`uv run --with pillow python post.py`).
  La ruta de ffmpeg está fija para el PC donde se grabó: cámbiala antes de usarlo.
- `guion.txt`: lo que dice la voz.

Las capturas de la demo se hacen con [`../capturas/`](../capturas/).
