# Para el equipo: todo lo necesario para levantar, presentar y terminar

Hack Infra Futuro 2026 · track **Sociedad, Ciudades y Territorio** · cierre de entregas **domingo 6-dic, 13:00** (formulario hasta las 13:00; ventana 13:00–13:45).

> *«La información con que se planifican las ciudades está dispersa y es ilegible. Construye software que la ordene y la haga entendible.»*

## Qué presentamos, en dos líneas

- **chile-law**: servidor MCP público que ordena la normativa chilena por artículo, con su versión vigente, las leyes posteriores que la gradúan, los fallos y dictámenes que la aplican, y verificación de citas sin IA. Cualquier agente lo conecta con una URL.
- **La Ley Clara**: la app para personas. Explica la Ley General de Urbanismo y Construcciones (LGUC) en simple, y cada frase lleva una cita verificada contra el texto oficial.

**Pregunta estrella:** *«¿Qué tiene que aportar al espacio público un proyecto inmobiliario?»*. Se responde con los arts. 175 y 179 de la LGUC y el transitorio de la Ley 20.958, que cambia cómo se aplica.

## Links

| Qué | Dónde |
|---|---|
| Repo | https://github.com/DiegoPyLL/HackInfraFuturo |
| **Guion de la demo** (checklist, 3 minutos, plan B, preguntas del jurado) | [docs/DEMO.md](DEMO.md) |
| **Pitch** (frase, historia, láminas, números) | [docs/PITCH.md](PITCH.md) |
| URL del MCP para claude.ai | `https://rekindle-backtrack-prancing.ngrok-free.dev/mcp` (arriba solo si el notebook que publica está encendido) |
| QR de esa URL | [docs/demo/qr-conector-chile-law.png](demo/qr-conector-chile-law.png) |
| Publicar el MCP (ngrok) | [docs/PUBLICAR_MCP.md](PUBLICAR_MCP.md) |
| Bases y tracks | [docs/BASES.md](BASES.md) |
| Croma resumido | [croma/README.md](../croma/README.md) |
| Especificación del producto | [.plans/producto-final-demo-spec.md](../.plans/producto-final-demo-spec.md) |

## Levantarlo en tu computador (15 minutos)

Requiere Python 3.11 o más nuevo. Son los mismos pasos que corre el CI:

```sh
git clone https://github.com/DiegoPyLL/HackInfraFuturo.git
cd HackInfraFuturo
python -m venv .venv
.venv\Scripts\activate                  # Mac/Linux: source .venv/bin/activate
pip install -e ".[dev]"                   # la plantilla y el MCP (hif/)
pip install -r laleyclara/requirements-dev.txt
copy .env.example .env                    # Mac/Linux: cp .env.example .env
```

Abre `.env` y completa las llaves (siguiente sección). Después, con el entorno activado:

```sh
python scripts/check.py                   # muestra qué servicios quedaron OK
cd laleyclara
streamlit run app.py                      # La Ley Clara en http://localhost:8501, abre la LGUC
```

La Ley Clara funciona **sin red** para la LGUC y el Código del Trabajo, porque vienen precargados en `hif/normas/`. Para que las respuestas salgan por el MCP (como en la demo), levanta el servidor en otra terminal (con el entorno activado): `python -m hif.servidor_mcp --http`.

## Llaves: cuáles, para qué y cómo conseguirlas

**Las llaves nunca van al repo, a un commit ni a un chat grupal.** Van solo en tu `.env`, que git ignora. Si alguien necesita una compartida, pásala por mensaje privado.

| Variable en `.env` | Para qué | ¿Quién la necesita? | Cómo conseguirla |
|---|---|---|---|
| `GOOGLE_API_KEY` | El modelo que redacta las respuestas de La Ley Clara (Gemini, **gratis**) | Todos los que corran la app | **Cada uno saca la suya** en https://aistudio.google.com/apikey (2 minutos, sin tarjeta). El plan gratis permite 15 peticiones por minuto: con una llave por persona no se pisan |
| `LLM_CADENA` | Orden de los modelos. No es secreto: copia esta línea tal cual | Todos | `LLM_CADENA=google:gemini-2.5-flash,groq:openai/gpt-oss-120b` |
| `GROQ_API_KEY` | Respaldo gratis si Gemini se satura | Opcional (recomendado para quien presenta) | https://console.groq.com/keys (gratis) |
| `CROMA_API_KEY` | Leyes recientes, fallos, dictámenes de Contraloría, historial de versiones (sponsor, 20.000 créditos) | Quien levante el MCP o use «Buscar otra ley», historial y contexto | Pedirla por privado a quien la tiene, o pedir que te inviten a la organización en https://platform.usecroma.com |
| `NGROK_DOMINIO` + authtoken | Publicar el MCP en internet | **Solo quien presenta** (un notebook) | Ver [docs/PUBLICAR_MCP.md](PUBLICAR_MCP.md). El authtoken va con `ngrok config add-authtoken`, no en el `.env` |
| `ANTHROPIC_API_KEY` | Claude (de pago). **No la usamos todavía**: solo hace falta para `scripts/evaluar_citas.py` | Nadie por ahora | — |

## Antes de cada mesa del jurado (en el notebook que presenta)

```sh
powershell -ExecutionPolicy Bypass -File scripts\publicar_mcp.ps1     # deja esta terminal abierta (Mac: scripts/publicar_mcp.sh)
cd laleyclara
python scripts/ensayo_demo.py                                         # tiene que decir «Todo listo para la mesa»
streamlit run app.py
```

El ensayo prueba el MCP desde internet y que la pregunta estrella traiga los artículos correctos. Además **guarda en caché las 7 respuestas de la demo**, para que respondan al instante aunque se caiga la red o el modelo. **La caché es local**: el 5-dic quedó lista en el notebook que publica el MCP, y en otro computador hay que correr el ensayo de nuevo, con su propia `GOOGLE_API_KEY`.

## Estado (5-dic, noche)

**Listo y en `main`:**
- chile-law con 8 herramientas, publicado con ngrok y probado desde internet. Tiene tope diario de créditos y por IP.
- La Ley Clara sobre chile-law, con la LGUC por defecto. También tiene el Código del Trabajo de segundo ejemplo.
- Transitorios relacionados precalculados (LGUC: Leyes 20.958, 21.718 y 21.442).
- Caché por versión de ley, métricas por fuente y vigilancia diaria de cambios (workflow «Vigilar leyes»).
- Guion, pitch, QR y ensayo automático: **7 de 7 respuestas de la demo en caché** (con Gemini gratis).

**Falta (propuesta de quién):**
- [ ] **Grabar el video** de la demo, de 2,5 a 3 minutos, siguiendo [docs/DEMO.md](DEMO.md). En Windows: Win + G. *(quien presenta)*
- [ ] **Probar el conector en un claude.ai propio** con las preguntas sugeridas en DEMO.md. Requiere plan Pro o superior. *(cualquiera con Pro)*
- [ ] **Láminas**, si las piden, a partir de [docs/PITCH.md](PITCH.md). *(cualquiera)*
- [ ] **Número de la evaluación** («Claude solo inventa X% de citas»): `python scripts/evaluar_citas.py --si`. Usa Claude y cuesta entre USD 4 y 10. **Pendiente de decidir** si pagamos o la adaptamos a Gemini. Mientras tanto, **no se dice ningún número** en el pitch.
- [ ] **Ordenanza General (OGUC)**: bcn.cl carga su texto por partes y la precarga actual solo trae la introducción. Queda como «qué sigue».
- [ ] Opcional: sumar la llave de **NVIDIA** (build.nvidia.com, gratis) como tercer modelo de respaldo. Es una línea en `laleyclara/core/llm.py`.

## Cómo trabajar sin pisarnos

- **Una rama por tarea, y PR a `main`.** Nadie trabaja directo en `main`.
- **Si dos personas o agentes usan el mismo computador, que cada uno use su propio worktree** (`git worktree add ../otra-carpeta -b mi-rama origin/main`). El 5-dic dos sesiones compartían carpeta, una cambió de rama a la otra, y un commit quedó en la rama equivocada.
- Correr las pruebas antes del PR: `pytest -q` en la raíz y en `laleyclara/`. El CI las corre igual.

**Con Paradev**, cada workspace nuevo se prepara solo con `.paradev/config.toml`: copia el `.env` de la carpeta principal del proyecto (si no hay, copia `.env.example`, que sirve para el modo demo) y corre `uv sync`. Si falta el `.env` o `uv`, avisa y sigue. El botón Run levanta la app con `pnpm dev` (`.paradev/dashboard.sh`): la API en el primer puerto libre desde el 8765 y la web desde el 5173, así dos workspaces no chocan; la URL sale en la terminal.

## Después del evento

Regenerar las llaves que quedaron pegadas en chats: la de **Croma** (platform.usecroma.com), el **authtoken de ngrok** (dashboard.ngrok.com) y la de **Gemini** (aistudio.google.com).
