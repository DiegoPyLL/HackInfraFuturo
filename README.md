# Hack Infra Futuro 2026: prototipo de agente

Base para el agente que vamos a presentar en [Hack Infra Futuro](https://hackinfrafuturo.cl) (5 y 6 de diciembre de 2026, UDD). Hoy el repo resuelve tres cosas:

1. **Las bases** del evento, resumidas en [docs/BASES.md](docs/BASES.md).
2. **Un solo lugar para las llaves API** de todos los servicios ([hif/config.py](hif/config.py) + `.env`).
3. **Clientes y scripts** que validan cada llave y bajan lo que el agente necesita de cada servicio.

4. **La app: [La Ley Clara](laleyclara/)** (antes Fuente Clara), montada sobre esta plantilla. Explica cualquier ley chilena en lenguaje claro con citas verificadas por código, compara cadenas y posts con el texto oficial y prepara solicitudes de transparencia.

El agente (loop de herramientas y demo) es lo siguiente. El fine-tuning de un modelo propio está en el [issue #2](https://github.com/DiegoPyLL/HackInfraFuturo/issues/2).

## Setup

Requiere Python 3.11 o superior.

```bash
# con uv
uv sync

# o con venv + pip
python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"
```

Luego (con `uv`, antepón `uv run` a cada comando):

```bash
python scripts/set_keys.py   # pide cada llave sin mostrarla y escribe .env (permisos 600)
python scripts/check.py      # valida cada llave y muestra los créditos restantes
python scripts/fetch.py      # baja docs públicas a docs/vendor/ y datos de cada cuenta a data/
pytest                       # tests (incluye el vector oficial de la firma Payku)
```

`set_keys.py croma payku` carga solo esos servicios. `fetch.py --docs-only` funciona sin ninguna llave.

## La Ley Clara (laleyclara/)

La app lee las llaves del mismo `.env` de la raíz y usa a los sponsors **solo por MCP**, con el cliente de [hif/mcp.py](hif/mcp.py): nunca llama sus APIs directamente.

| Servidor MCP | Cómo corre | Requisito |
|---|---|---|
| Firecrawl | Local, `npx -y firecrawl-mcp` (stdio) | Node 18+ |
| ElevenLabs | Local, `uvx --from elevenlabs-mcp elevenlabs-mcp` (stdio) | [uv](https://docs.astral.sh/uv/) |
| Croma | Alojado, `https://api.croma.run/mcp` (streamable HTTP, `Authorization: Bearer`) | Internet |

Croma no publica un servidor MCP local. Los locales igual llaman a la nube de su sponsor con tu llave: MCP cambia el protocolo, no quita la red. Cada servidor se levanta una vez y queda vivo mientras corre la app. Recibe solo su propia llave y las variables de proxy y certificados, nunca las llaves de los demás.

```bash
python scripts/check_mcp.py   # levanta los 3 servidores y lista sus herramientas, sin gastar créditos
```

| Sponsor | Qué hace en la app | Dónde | Sin llave |
|---|---|---|---|
| **Claude** | Explica, compara y redacta; filtro de alcance y jueza opcional | `core/llm.py` (cadena `LLM_CADENA`) | No funciona |
| **Croma** (MCP) | «Buscar otra ley»: cualquier norma de Ley Chile, texto vigente artículo por artículo | `core/ley_chile.py`, `modulos/buscar_ley.py` | Solo las leyes precargadas |
| **Firecrawl** (MCP local) | Respaldo de Croma: lee la norma desde bcn.cl. Solo dominios oficiales (defensa contra prompt injection) | `core/ley_chile.py` | Sin respaldo |
| **ElevenLabs** (MCP local) | «Escuchar con voz natural» (TTS) y «Dictar con voz natural» (Scribe) | `core/voz_natural.py`, `modulos/voz.py` | Voz del navegador |
| Payku | Todavía nada: el desafío del track se anuncia el sábado a las 13:00 | | |

Las citas se verifican igual para leyes de Croma que para los PDF: el texto citado tiene que estar literal en un artículo, o no se muestra. Las normas de Ley Chile no tienen páginas, así que la cita indica solo el artículo.

```bash
pip install -e .                          # la plantilla (hif)
cd laleyclara
pip install -r requirements-dev.txt
streamlit run app.py                      # desde laleyclara/: ahí está .streamlit/config.toml
python -m pytest -q                       # sin red: los sponsors se simulan
```

Créditos: cada búsqueda y cada norma nueva gastan 1 crédito de Croma (la app las guarda en caché 6 horas); cada lectura con voz natural, hasta 2.500 caracteres de ElevenLabs (también en caché).

## Servicios

El stack es lo que aparece en la página oficial del evento, más Claude como LLM. Ningún sponsor ofrece un LLM general.

| Servicio | Módulo | Para qué | Auth | Validación en `check.py` |
|---|---|---|---|---|
| **Claude** (Anthropic) | [claude.py](hif/services/claude.py) | Cerebro del agente (`claude-opus-5-5`) | `ANTHROPIC_API_KEY` o `ant auth login` | `models.retrieve`, gratis |
| **Payku** | [payku.py](hif/services/payku.py) | Cobros, webhooks y pagos (track de sponsor) | Bearer token público + firma HMAC con el privado | Consulta de una transacción inexistente, gratis |
| **Croma** | [croma.py](hif/services/croma.py) | Leyes, fallos, sanciones CMF, SII, Contraloría; búsqueda y extracción web | Bearer | 1 búsqueda dataset = **1 crédito** |
| **Firecrawl** | [firecrawl.py](hif/services/firecrawl.py) | Scraping y búsqueda web | Bearer | Saldo de créditos, gratis |
| **ElevenLabs** | [elevenlabs.py](hif/services/elevenlabs.py) | Texto a voz y transcripción | `xi-api-key` | Suscripción, gratis |
| Wallbit *(opcional)* | [wallbit.py](hif/services/wallbit.py) | Datos de mercado y saldos, **solo lectura** | `X-API-Key` | Saldo (no muestra montos) |
| Buk *(opcional)* | [buk.py](hif/services/buk.py) | RR.HH.: roles, áreas, colaboradores | `auth_token` + tenant | 1 rol |

Cada módulo expone `check()`, `fetch()` y sus funciones de dominio. Ejemplos: `payku.create_transaction(...)`, `croma.laws_search("protección de datos")`, `croma.pjud_search("supreme-court", "despido")`, `firecrawl.scrape(url)`, `elevenlabs.tts(texto, voice_id)` y `claude.ask(prompt)`.

**Fuera del código**
- Wispr Flow: su API es de acceso exclusivo; el beneficio del evento es la app de dictado. Úsenla para programar.
- CENIA / Latam-GPT: solo existe en 70B y no cabe en nuestro hardware (ver el [issue #2](https://github.com/DiegoPyLL/HackInfraFuturo/issues/2)).
- Markip, CChC, UDD y SmartPlus Robotics: no tienen API.
- Flyra y las APIs gratis de gobierno (datos.gob.cl, Mercado Público, CMF, mindicador) no están en la página. Se pueden sumar con el mismo patrón: una entrada en `config.SPECS` y un módulo en `hif/services/`.

## Seguridad y créditos

- `.env` y `data/` están en `.gitignore`. Nunca commitees llaves; `.env.example` es solo la plantilla.
- Payku usa **sandbox** salvo que `PAYKU_ENV=production`. Las tarjetas de prueba están en `docs/vendor/payku/payku-docs-es.md` ("Tarjetas de prueba").
- Payku responde HTTP 200 incluso cuando falla. El cliente revisa `status` y `message_error` y lanza `ServiceError`.
- **Wallbit mueve dinero real y no tiene sandbox.** El cliente solo hace GET. Nunca llamen a `DELETE /api-key`: revoca la llave.
- Es probable que los créditos de los sponsors se entreguen en el evento. Antes, usen los planes gratis y revisen el saldo con `check.py`. En Croma, los endpoints *live* cuestan 10 créditos y los *dataset* 1.

## Estructura

```
hif/config.py         almacén de llaves: SPECS, get(), missing(), status()
hif/http.py           cliente httpx compartido + ServiceError
hif/mcp.py            cliente MCP de los sponsors (lo usa laleyclara/)
hif/services/         un módulo por servicio + REGISTRY
scripts/              set_keys.py · check.py · fetch.py
docs/BASES.md         bases del evento
docs/vendor/          docs públicas de cada API (OpenAPI, catálogos, markdown para IA)
data/                 datos de cada cuenta (no se commitea)
tests/                firma Payku y configuración
laleyclara/           la app (Streamlit): core/, modulos/, data/documentos, tests/
```
