# Publicar chile-law y conectarlo en claude.ai

chile-law es el servidor MCP del proyecto ([hif/servidor_mcp.py](../hif/servidor_mcp.py)). Corre en un notebook del equipo y se publica en internet con un túnel de **ngrok** con **dominio fijo**, así la URL no cambia aunque se reinicie (ver la especificación en [docs/DISENO.md](DISENO.md)).

## Lo más simple: el MCP viene con la API

Desde que la API pasó a FastAPI, el servidor MCP también está montado en **`/mcp` de la misma app**
(`python -m hif.zona.api`, o `cd dashboard && npx pnpm dev`). Donde se publique la API (Render, ngrok al puerto 8765,
otro servidor), el MCP queda en `https://<host>/mcp`, con el mismo tope de peticiones por IP:

```sh
claude mcp add --transport http lo-que-viene https://<host>/mcp        # Claude Code
# claude.ai: Settings → Connectors → Add custom connector → https://<host>/mcp
```

Trae todas las herramientas: las de ley chilena, las de zona y las por comuna (`comuna`, `consultar`, `proyecto`,
`comparar_con`, `reclamar`), más la plantilla de recursos `comuna://{comuna}/{recurso}`. Lo que sigue explica el modo
antiguo: el servidor MCP solo, en el puerto 8000, con su propio túnel.

## Una sola vez

1. **Instalar ngrok** (3.20 o más nuevo). En Windows: `winget install Ngrok.Ngrok` y luego `ngrok update`. En Mac: `brew install ngrok`.
2. **Crear la cuenta** en https://dashboard.ngrok.com/signup (gratis).
3. **Guardar el authtoken** (dashboard → *Your Authtoken*) en la configuración de ngrok, **no** en el `.env` ni en el chat:
   ```sh
   ngrok config add-authtoken <tu-token>
   ```
4. **Anotar el dominio fijo de la cuenta.** Las cuentas gratis traen uno asignado automáticamente (`<palabras>.ngrok-free.dev`, en dashboard → *Domains*; también aparece al correr `ngrok http 8000` por primera vez). Agregarlo al `.env`:
   ```sh
   NGROK_DOMINIO=rekindle-backtrack-prancing.ngrok-free.dev   # el del equipo
   ```
5. Tener la llave de Croma en el `.env` (`CROMA_API_KEY`). Para `ask_chile_law` también hace falta `ANTHROPIC_API_KEY`.

## Cada vez que se publica

```powershell
powershell -ExecutionPolicy Bypass -File scripts\publicar_mcp.ps1     # Windows
```
```sh
scripts/publicar_mcp.sh                                              # Mac / Linux
```

El script levanta el servidor en `http://127.0.0.1:8000/mcp`, abre el túnel e imprime la URL pública. `Ctrl+C` cierra los dos.

**Comprobar desde afuera**, en otra terminal:

```sh
uv run python scripts/probar_mcp_publico.py https://rekindle-backtrack-prancing.ngrok-free.dev/mcp
```

Tiene que terminar con `Todo OK`: conexión, 8 herramientas, la cita real del art. 22 aceptada con el transitorio de la Ley 21.561, y «45 horas» rechazada con el pasaje correcto.

## Conectarlo en claude.ai

1. claude.ai → **Settings → Connectors → Add custom connector**. Los conectores personalizados requieren un plan Pro, Max, Team o Enterprise.
2. Nombre: `chile-law`. URL: `https://rekindle-backtrack-prancing.ngrok-free.dev/mcp`. No tiene autenticación: es público con límites.
3. En un chat nuevo, activar el conector (menú de herramientas) y probar:
   - *"¿Cuántas horas es la jornada laboral máxima en Chile hoy? Cita el texto oficial."* La respuesta correcta al 6-dic-2026 es **42 horas**: el art. 22 del Código dice 40, pero el artículo primero transitorio de la Ley 21.561 fija 42 hasta abril de 2028.
   - *"Verifica esta cita: 'la jornada ordinaria no excederá de cuarenta y cinco horas semanales' (Código del Trabajo, art. 22)."* Tiene que rechazarla y mostrar el texto oficial.
   - *"¿Cómo han aplicado la Ley Karin los tribunales y la Dirección del Trabajo?"*

## Límites y costos

- **Presupuesto diario:** 500 créditos de Croma y USD 10 en Claude (`MCP_TOPE_CREDITOS`, `MCP_TOPE_USD`). Pasado el tope, las herramientas responden `budget_exceeded` y el servidor sigue arriba. El estado del día queda en `data/mcp/presupuesto.json`.
- **Tope por IP:** 300 peticiones HTTP por hora (`MCP_TOPE_IP_HORA`), con la IP real tomada de `X-Forwarded-For`.
- **Caché:** las normas quedan 6 horas en la memoria del servidor. La primera lectura de una ley gasta créditos; las siguientes, no.

## Problemas comunes

| Síntoma | Causa y solución |
|---|---|
| `ngrok no tiene authtoken` | Falta el paso 3: `ngrok config add-authtoken <token>` |
| `ERR_NGROK_...` sobre el dominio | El dominio no está reservado en tu cuenta, o lo está usando otro túnel abierto. Cierra el otro túnel. |
| claude.ai no lista las herramientas | Revisa que la URL termine en `/mcp` y corre `probar_mcp_publico.py` contra esa misma URL |
| `421 Misdirected Request` / host inválido | No debería pasar: el modo `--http` desactiva la protección de DNS rebinding porque el host público es el de ngrok |
| Página de advertencia de ngrok en el navegador | Solo aparece en navegadores; los clientes MCP no la ven |
| `budget_exceeded` | Se alcanzó el tope del día; sube `MCP_TOPE_*` en el `.env` y reinicia, o espera a medianoche UTC |
| Respuestas lentas la primera vez | La primera lectura de una ley va a Croma; las siguientes salen de la caché |
