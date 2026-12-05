# Skills de Claude Code del equipo

Claude Code carga solas las skills de esta carpeta cuando se abre el repo: no hay que instalar nada. Se invocan con `/nombre` (por ejemplo `/interview`). Si no aparecen, reinicia Claude Code desde la raíz del repo.

Vienen de [jmo-skills](https://github.com/23jmo/jmo-skills) (commit `6082bf2`), el flujo de hackatón de Johnathan Mo. Se copiaron sin cambios y se revisaron antes de agregarlas: son instrucciones y recetas, sin comandos ocultos ni envío de datos.

| Skill | Para qué | Cuándo usarla aquí |
|---|---|---|
| `/interview` | Te entrevista a fondo sobre lo que quieres construir y guarda una especificación en `.plans/<tema>-spec.md` | **Antes de una feature grande**: definir el producto final, el MCP público, la demo |
| `/ste` | Reescribe una explicación técnica en lenguaje claro y preciso | Pitch, README, textos para el jurado |
| `/codex` | Delega una revisión o implementación acotada a Codex CLI (segunda opinión) | Revisar un PR antes de mergear. Requiere [Codex CLI](https://developers.openai.com/codex/cli/) instalado y con sesión |
| `/better-ui` | Pulido de superficies, íconos y movimiento con valores exactos | Detalles visuales de La Ley Clara |
| `/animate` | Construye una animación decidiendo primero si debe existir | Solo si hace falta movimiento (la mayoría de las veces, no) |
| `/agentation` | Barra de feedback visual sobre elementos de la página | **No aplica**: es para proyectos Next.js/React y La Ley Clara es Streamlit |

`/codex` solo se invoca a mano (no la elige Claude por su cuenta).

## Licencias

- `interview`, `ste` y `codex`: MIT, Johnathan Mo ([LICENSE-jmo-skills](LICENSE-jmo-skills)).
- `better-ui` (Jakub Krehel) y `animate` (Emil Kowalski): MIT, con su licencia en cada carpeta.
- `agentation` (Benji Taylor): **PolyForm Shield 1.0.0**, no MIT. Ver [agentation/LICENSE](agentation/LICENSE).

Origen exacto de cada una en [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) y [UPSTREAM.json](UPSTREAM.json).

## Lo que no se copió

Los plugins opcionales de jmo-skills para conectar **Supabase, Neon y Stripe** por MCP: el proyecto no usa esos servicios. Si alguien los necesita:

```sh
claude plugin marketplace add 23jmo/jmo-skills
claude plugin install jmo-supabase@jmo-skills   # o jmo-neon, jmo-stripe
```
