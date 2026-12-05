# Links útiles · Hack Infra Futuro

## Evento

- Sitio oficial: https://hackinfrafuturo.cl/
- Bases y horario (resumen): [docs/BASES.md](BASES.md)

## Repo

- Repo del equipo: https://github.com/DiegoPyLL/HackInfraFuturo
- Setup: `uv sync` → `python scripts/set_keys.py` → `python scripts/check.py` → `python scripts/fetch.py`
- Docs de las APIs en el repo (sirven sin internet): [docs/vendor/](vendor/)
- Croma resumido para el equipo: [croma/](../croma/README.md)

## APIs

| Servicio | Docs | Notas |
|---|---|---|
| Claude | https://platform.claude.com/docs | |
| Croma | [docs/vendor/croma](vendor/croma/) · [resumen](../croma/README.md) · fuentes por país: https://usecroma.com/en?country=global#sources | Dataset = 1 crédito, live = 10. No tiene las leyes chilenas antiguas (ver PR #17) |
| Payku | [docs/vendor/payku](vendor/payku/) | Usar sandbox. **Responde HTTP 200 aunque falle**: revisar el cuerpo |
| Firecrawl | https://docs.firecrawl.dev | |
| ElevenLabs | https://elevenlabs.io/docs | |
| BCN / Ley Chile | https://www.bcn.cl/leychile/consulta/legislacion_abierta_web_service | El servicio antiguo pide API-KEY desde el 5-dic (ver #10) |

## Herramientas

- **jmo-skills**: skills de Claude Code para hackatones. Ya están en el repo, en [.claude/skills/](../.claude/skills/README.md) (`/interview`, `/ste`, `/codex`, `/better-ui`, `/animate`). Original: https://github.com/23jmo/jmo-skills
- **Paradev**: varios agentes en paralelo, cada uno en su worktree. https://paradev.com/
- **Wispr Flow**: dictado para programar (3 meses Pro por el evento). https://wisprflow.ai
