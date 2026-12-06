# Globo 3D de Diego dentro del chat «Lo que viene» (traspaso)

Rama `feat/globo-en-chat`, worktree `../HackInfraFuturo-globo`. Commits **locales**: se suben cuando el equipo diga.

## Objetivo

Que la página de la demo (el chat, `python -m chatbot.servidor`) muestre el globo 3D de Diego: la pluma de afectación del aire en Mejillones, PR #84, `dashboard/src/globo/`. Se hace de dos formas, a pedido de Rodrigo:

1. **`/globo` dentro del servidor del chat.** El dashboard se compila con base `/globo/` y lo sirve el mismo servidor. Su API (`hif/zona/api.py`, Starlette) se monta en `/globo/api/...`, así que no choca con el `/api/...` del chat.
2. **Botón en el chat.** Cuando la respuesta es de Mejillones, aparece «Ver la afectación del aire en 3D». Abre `/globo/?lugar=Mejillones&lente=industria&pregunta=…` si el dashboard está compilado; si no, abre el dashboard en modo desarrollo (`http://localhost:5173/?…`, con `pnpm dev`).

## Pasos

- [ ] Dashboard con base configurable: `api.ts` y `main.tsx` usan `import.meta.env.BASE_URL` (en desarrollo sigue siendo `/`). Script `build:globo` = `vite build --base /globo/ --outDir dist-globo`.
- [ ] `chatbot/servidor.py`: `Mount("/globo", …)` con las rutas de `hif.zona.api.app` + `StaticFiles(dashboard/dist-globo, html=True)`. Sin compilar, `/globo/` explica cómo compilar.
- [ ] Botón: el servidor agrega `enlaces[]` a la respuesta de Mejillones, y `app.js` los dibuja (función `piezaEnlaces`).
- [ ] Compilar (`cd dashboard && npx pnpm install && npx pnpm build:globo`) y probar `/globo` y la API de afectación.
- [ ] Prueba `tests/test_globo.py`.

## Cuidado: otros frentes en los mismos archivos

- **Vafcen (#72)** y el **PR #86** (modo sin red) tocan `chatbot/static/index.html`, `calle.html`, `app.js` y `mapa.js`. Aquí solo se agrega una función nueva en `app.js` y una línea donde se arma la respuesta: el merge debería ser trivial.
- `dashboard/` es de Diego: los cambios son mínimos (prefijo de rutas) y en desarrollo no cambia nada.

## Comandos útiles

```bash
cd dashboard && npx pnpm install && npx pnpm build:globo   # compila en dashboard/dist-globo (no va al repo)
python -m chatbot.servidor --demo                           # http://localhost:8080 y http://localhost:8080/globo/
pytest tests/test_globo.py tests/test_chatbot.py
```
