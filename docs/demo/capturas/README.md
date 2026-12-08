# Capturas del demo «Lo que viene» (HackInfraFuturo)

Estos scripts sacan capturas del chat en modo `--demo` usando el **Chrome que ya está instalado**
(`C:/Program Files/Google/Chrome/Application/chrome.exe`), a través de `playwright-core`. No descargan otro navegador.
Sirven para revisar cómo se ve un cambio antes de abrir un PR.

## Preparar (una vez)

```bash
cd C:/Users/Marbeck-Two/Desktop/Proyectos/herramientas/capturas-demo
npm i
```

## Levantar el demo

Desde un checkout o worktree del repo (por ejemplo, `../../HackInfraFuturo-sancionatorios`). Los puertos 8080 y 8090 suelen estar ocupados por otras sesiones; usa el 8095:

```bash
uv run python -m chatbot.servidor --demo --puerto 8095
```

Para ver un cambio en `chatbot/demo.py`, reinicia el servidor. Los cambios en `static/` y `data/` se ven al recargar la página.

## Capturas

```bash
# Vista tal cual (1440x900), página completa y el bloque «Qué incumplieron» a la vista: <salida>-vista.png, -completa.png, -bloque.png
node vista.js C:/ruta/salida "¿Qué pasa con las salmoneras en Calbuco?"

# Popup del mapa del punto que tiene ese expediente
node popup.js C:/ruta/popup.png "¿Qué pasa con las salmoneras en Calbuco?" calbuco D-103-2018
node popup.js C:/ruta/popup.png "¿Las empresas de Mejillones cumplen lo que prometieron?" mejillones D-127-2020
```

Los dos scripts imprimen los errores de JavaScript y las respuestas HTTP 4xx o 5xx de la página.

## Cómo funciona `popup.js`

- No simula clics. Leaflet ignora los clics mientras el mapa se desplaza para mostrar un popup, así que los clics seguidos fallan.
- En su lugar, guarda cada mapa Leaflet al crearse (`L.Map.addInitHook`), busca en `/api/mapa/lente/<lente>` el punto que tiene el expediente y llama a `openPopup()` en el marcador con esas coordenadas.
- Desde #80 («mapa al centro») hay más de un mapa, así que solo usa los que están en pantalla.
- El mapa de fondo puede salir gris en la primera pasada, porque los mosaicos todavía no cargan. En ese caso, corre de nuevo el script.
