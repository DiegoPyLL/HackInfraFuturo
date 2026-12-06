# Traspaso: fichas SNIFA con Firecrawl en «Lo que viene» (#35, #36)

Escrito el 2026-12-06 para seguir este trabajo desde otra herramienta (opencode u otra sesión), sin el historial de la conversación.

## Qué resuelve

Los CSV de la SMA traen el expediente, el estado y la multa de cada procedimiento sancionatorio, pero no **qué se incumplió**. Eso está en la tabla «Hechos considerados» de cada ficha de SNIFA (`https://snifa.sma.gob.cl/Sancionatorio/Ficha/<id>`): el hecho, el instrumento infringido (RCA, norma de emisión…) y su gravedad (leve, grave o gravísima, según el art. 36 de la LOSMA). Esas fichas se leen con Firecrawl y se parsean con código, sin modelo. Con eso, «promesa vs. historial» pasa a tener contenido: qué prometió cada proyecto en su RCA y qué le fiscalizó la SMA.

## Lo que ya está en `main`

| PR | Qué |
|---|---|
| #62 | `hif/lentes/snifa.py` y `scripts/precargar_snifa.py`. «¿Esas empresas cumplen lo que prometieron?» (`demo.json`) suma «Qué incumplieron» |
| #67 | La fuente de las fichas aparece en «Fuentes consultadas» (formato `Nombre (https://…)`) |
| #69 | `mapa.js`: la vista inicial encuadra solo lo que está a menos de 40 km. La reubicación de coordenadas fuera de la comuna la hace `precarga.unir` (#68, `MAX_KM_UNIDAD`) |
| #71 | El popup del mapa muestra gravedad, RCA incumplida y el hecho más grave (`resumenHechos` en `mapa.js`) |
| #78 | Lente Mar: `demo_mar.py` «¿Alguna ha sido sancionada?» con hechos. `ids_lente` suma las concesiones (`url`) |

**Rama `feat/mar-en-chat`** (la de este archivo; PR por abrir o recién abierto):
- El chat de Calbuco responde las preguntas del mar con `demo_mar.json`: sanciones, fondo marino y cuántas salmoneras, cada una con sus fuentes (SUBPESCA, MMA, fichas SNIFA).
- «Qué incumplieron» muestra 2 casos, con los abiertos primero y el resto en el mapa.
- La respuesta del mar va en párrafos y viñetas.

## Archivos clave

| Archivo | Qué hace |
|---|---|
| `hif/lentes/snifa.py` | `descargar` (Firecrawl con caché y reintento ante 429), `parsear_ficha`, `ids_lente`, `enriquecer` (suma los hechos a `resumen.json` y `proyectos.geojson`), `titular` (a una persona natural no se la nombra) |
| `scripts/precargar_snifa.py` | `uv run python scripts/precargar_snifa.py mejillones calbuco [--sin-red] [--refrescar]` |
| `hif/lentes/demo.py` | `que_incumplieron(pvh)`: el bloque de texto de `demo.json` |
| `scripts/demo_mar.py` | `pregunta_sanciones(conc, fichas)`: la respuesta de la lente Mar (`demo_mar.json`) |
| `chatbot/demo.py` | `_calbuco(q)` y `TEMAS_MAR`: ruteo de las preguntas del mar a `demo_mar.json` |
| `data/lentes/<lente>/sancionatorios_snifa.json` | Fichas ya parseadas (versionado): 12 de Mejillones y 21 de Calbuco |
| `data/cache/snifa/<id>.md` | Markdown crudo de Firecrawl (ignorado por git), en el worktree y en `HackInfraFuturo/` |

## Cómo regenerar (sin gastar créditos)

```bash
uv run python scripts/precargar_snifa.py mejillones calbuco --sin-red   # reprocesa la caché y regenera demo.json
uv run python scripts/demo_mar.py calbuco                                # regenera demo_mar.json
```

`precargar_lente.py` vuelve a aplicar `sancionatorios_snifa.json` cada vez que regenera una lente, sin red.

## Firecrawl

- **Llave:** variable de entorno de usuario de Windows `FIRECRAWL_API_KEY`. En el `.env` del repo está vacía y `hif/config.py` cae a `os.environ`. No escribir la llave en archivos.
- **Costo:** 1 crédito por ficha (proxy básico). Una página de PDF cuesta 1 crédito más, y el formato JSON 4 más por página: parsear el markdown con código sale más barato y es verificable.
- **Límites del plan gratis:** ~10 lecturas por minuto (`descargar` ya espera 6,5 s entre lecturas y reintenta ante un 429) y 3 llamadas por minuto a la API de monitores.
- **Saldo:** 5.949 créditos el 2026-12-06 (revisarlo con `firecrawl.credit_usage()`). Ojo: además de los monitores, el «agente de zonas» (`hif/zona/`, otro PR) usa Firecrawl con la misma llave cuando corre en este PC.
- **Monitores** (dashboard de Firecrawl, `firecrawl_monitor_*` en el MCP):
  - `01a24907-25b1-705f-a7a5-67abc61522f9`: buscador del SEIA de Calbuco (1146) y Mejillones (1158). Diario a las 8:00 (America/Santiago), con `waitFor: 4000` porque la tabla carga por AJAX. ~120 créditos al mes.
  - `01a24908-3cdf-710c-858c-d57385ce30cd`: 7 fichas SNIFA de casos abiertos graves (3038, 1671, 1805, 3102, 2310, 2615, 1909). Domingos a las 00:00. ~70 créditos al mes.
  - **Sin aviso por correo:** falta que Rodrigo decida si quiere avisos y a qué dirección. No dar su correo a Firecrawl sin su aprobación.

## Verificar

```bash
uv run --with tzdata pytest -q      # 260 tests. Sin tzdata, en Windows fallan al cargar tests/test_zona*.py
uv run python -m chatbot.servidor --demo --puerto 8095
```

- **`tzdata`:** problema que ya estaba en `main` y que solo pasa en Windows. Los tests de `test_zona*.py` usan `ZoneInfo("America/Santiago")`, y `tzdata` no está en `pyproject.toml`. En el CI (Linux) pasan. Arreglo sugerido, todavía no hecho: `tzdata; sys_platform == 'win32'` en las dependencias.
- **Capturas con el Chrome instalado:** `C:/Users/Marbeck-Two/Desktop/Proyectos/herramientas/capturas-demo/` (README ahí). `vista.js` captura la vista y el bloque; `popup.js` abre el popup del expediente pedido.

## Reglas que se respetan

- Ningún dato sin fuente y fecha: `snifa_leido` y la fuente `snifa_fichas` en `fuentes.json`.
- A una persona natural no se la nombra (Ley 19.628 y 21.719): `snifa.titular()` devuelve «titular persona natural».
- Nunca decir que algo «va a empeorar»: solo valores, norma y fuente.
- Los textos usan el markdown mínimo del chat: párrafos (`\n\n`), saltos de línea (`\n`) y `**negrita**`. No hay listas markdown; las viñetas son «•».

## Cómo se trabaja en este repo

- **Worktree propio:** hay varias sesiones trabajando en paralelo sobre `HackInfraFuturo/`, que suele estar en la rama de otra sesión. No hacer `git switch` ahí; usar un worktree propio (este: `../HackInfraFuturo-sancionatorios`).
- **Flujo:** rama desde `origin/main`, PR, esperar el CI (`plantilla`, `laleyclara`) y mergear solo cuando Rodrigo lo pide.
- **Si `main` avanzó:** rebase. Si chocan archivos de `data/lentes/`, tomar la versión de `main` y regenerar con `--sin-red`, en vez de resolver el JSON a mano.
- **`chatbot/static/`** (`mapa.js`, `app.js`, `estilo.css`, `index.html`): coordinar con la sesión de «mapa al centro» (#72/#80) antes de tocarlo.

## Pendiente

1. Mergear la rama `feat/mar-en-chat`.
2. Avisos por correo de los monitores (decisión de Rodrigo).
3. `tzdata` en `pyproject.toml` para Windows (opcional).
4. Ideas sin hacer: leer la RCA del proyecto estrella de cada lente (PDF, con un tope de páginas, ~40 créditos) para mostrar el compromiso completo, y un monitor de Firecrawl sobre las leyes más consultadas para invalidar la caché de La Ley Clara (#13).
