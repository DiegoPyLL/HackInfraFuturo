# Flujo de agentes del issue #9: validación y cómo quedó

El issue #9 ("Flujo Ideal, pre bases") pide un cuadro de búsqueda con voz, un agente secretario que narra, un agente de contexto dentro de una caja, un agente investigador que arma un grafo con lo que encuentra y una entrega con resultado, fuentes y seguimiento, todo idealmente por MCP. Esto es lo que se implementó, lo que se cambió y por qué.

## Lo que se cambió del pedido original

| Pedido | Problema | Decisión |
|---|---|---|
| Voz a texto con WhisperFlow | Wispr Flow no tiene API pública: es una app de dictado del sistema operativo (ver README). No se puede integrar al producto. | En el notebook de la demo funciona sola sobre el cuadro, sin integrar nada. En el producto dictan ElevenLabs Scribe (sponsor, por MCP) y el reconocimiento del navegador, que ya estaban en La Ley Clara. |
| Voz natural como la de ChatGPT | El modo de voz de ChatGPT es una conversación en tiempo real que se puede interrumpir. El flujo pide un narrador, que es otra cosa. | El secretario escribe para el oído (Claude Haiku 5.5, frases cortas y cálidas) y habla con ElevenLabs usando el modelo más expresivo (`eleven_v3`, con caída automática al del servidor). Las frases suenan en cola, nunca dos a la vez, y siempre quedan en texto. La conversación en tiempo real (agentes conversacionales de ElevenLabs) queda pendiente. |
| El investigador usa solo Firecrawl | Deja fuera a Croma, que trae el texto vigente de las leyes chilenas artículo por artículo y es sponsor con premio. | Firecrawl para la web (buscar y leer) y Croma para normas chilenas, ambos por MCP. Croma se apaga con `Flujo(usar_croma=False)`. |
| El investigador "no debe generar contenido" | Choca con la entrega: alguien tiene que escribir el resultado. | Se separaron los roles. El investigador solo archiva citas literales que el código verifica contra la página leída. El agente de entrega escribe solo con esas citas, y el código revisa que cada cifra esté en lo que cita. |
| El contexto "dentro de una caja" | Un system prompt no es una caja: se puede convencer. | Las paredes están en el código (`hif/caja.py`): el agente de contexto no tiene herramientas y responde con un JSON de forma fija; los intentos típicos de prompt injection se rechazan sin llamar a la IA; lo de la persona y de internet va en etiquetas que no puede cerrar; RUT, correos y teléfonos se ocultan antes de la IA y del disco. |
| "Mantener su ventana de contexto fresca" | Borrar resultados viejos en el cliente rompe a Claude Opus 5.5: su razonamiento queda atado a la conversación y editar el historial lo invalida. | La API limpia las lecturas viejas (context editing, `clear_tool_uses`). Lo importante queda en la bóveda y el investigador lo repasa con `leer_hallazgos`. |
| Documentos interconectados que formen un grafo | Faltaba definir el formato. | Markdown con frontmatter y `[[enlaces]]`, como pide el issue #5: Obsidian abre `data/boveda/` tal cual y su vista de grafo sale gratis. La app dibuja su propio mapa. La bóveda tiene su servidor MCP. |
| "¿Con lo que tengo, respondo la duda original?" | Si se lo pregunta el mismo agente, con todo su historial, tiende a decir que sí. | Un revisor con contexto limpio (solo el caso y los hallazgos) decide. Si falta algo, el investigador busca eso en concreto. Hay un tope de revisiones para que no busque para siempre. |
| "Seguimiento de la problemática" | Ambiguo. | Próximos pasos que describen las fuentes (cada uno con su cita), preguntas abiertas y la investigación guardada, que se puede seguir con otra pregunta. |

## Cómo funciona

```
cuadro de búsqueda (texto o dictado)
   │
   ▼
agente de contexto ── faltan datos ──► preguntas a la persona (máx. 3 por ronda, 2 rondas, se pueden saltar)
   │ caso definido: contexto, problemática, objetivo y preguntas de investigación P1..P4
   ▼
agente investigador ──► buscar_web / leer_pagina (Firecrawl, MCP) · buscar_norma / leer_norma (Croma, MCP)
   │                    guardar_hallazgo: solo texto literal verificado ──► bóveda (MCP)
   │                    revisar_suficiencia ──► revisor con contexto limpio
   ▼
agente de entrega ──► respuesta corta, puntos y próximos pasos con sus citas, fuentes, preguntas abiertas

secretario: escucha todo y lo cuenta en voz alta (ElevenLabs por MCP) y en texto, sin frenar a nadie
```

| Pieza | Archivo |
|---|---|
| Caja (filtros sin IA, etiquetas, datos personales, cifras) | `hif/caja.py` |
| Bóveda en Markdown y su servidor MCP | `hif/boveda.py`, `hif/servidor_boveda.py` |
| Agentes y orquestador | `hif/flujo/` (`contexto.py`, `investigador.py`, `entrega.py`, `secretario.py`, `orquestador.py`) |
| Instrucciones de cada agente | `prompts/flujo/` (`caja.md` va siempre primero) |
| Pantalla «Investiga tu caso» | `laleyclara/modulos/investigar.py`, `laleyclara/static/secretario.js` |
| Para otros agentes (MCP) | `investigar_caso` y `seguir_investigacion` en `hif/servidor_mcp.py` |

Modelos por defecto: Claude Opus 5.5 en contexto, investigador, revisor y entrega (esfuerzo bajo, medio, bajo y medio), con fallback del lado del servidor; Claude Haiku 5.5 en el secretario. Cada uno se cambia con `HIF_MODELO_<AGENTE>` y `HIF_ESFUERZO_<AGENTE>`.

## Cómo probarlo

```bash
python -m pytest -q                                   # raíz: caja, bóveda, flujo completo con todo simulado
cd laleyclara && python -m pytest -q                  # la pantalla con AppTest
python scripts/ensayar_investigar.py                  # desde laleyclara/: la pantalla con el flujo simulado, sin gastar nada
```

Con llaves reales (gasta Claude, Firecrawl, Croma y ElevenLabs):

```bash
python scripts/check_mcp.py                           # los servidores MCP levantan
python scripts/investigar.py --demo --voz "Me despidieron mientras estaba con licencia médica"
```

## Riesgos que el código no resuelve

1. **Nada de esto se probó contra las APIs reales.** Las pruebas simulan Claude, Firecrawl, Croma y ElevenLabs. Antes de mostrarlo, hay que correr `scripts/investigar.py` con llaves y revisar una investigación completa. Lo más probable que falle: el formato que devuelve `firecrawl_search` en la versión fijada y si la cuenta acepta `eleven_v3` (hay caída automática, pero suma un segundo la primera vez).
2. **Las bases.** Sigue sin saberse si se puede llegar con código hecho antes del evento (ver `docs/BASES.md`). Hay que preguntarlo en la apertura, antes de construir encima de esto.
3. **Latencia.** Una investigación completa con Opus toma de uno a tres minutos. El secretario llena la espera, pero en una mesa de evaluación es mucho. Para la demo: `HIF_LIMITES=demo`, probar `HIF_MODELO_INVESTIGADOR=claude-sonnet-5-5` y tener una corrida grabada de respaldo.
4. **Costo.** Cada corrida registra su costo estimado (tokens por agente). Revísenlo en las primeras pruebas reales antes de abrirlo al público.
5. **Privacidad en un servidor compartido.** La bóveda es una sola carpeta: el servidor MCP de solo lectura lista todas las investigaciones. Para la demo en un notebook está bien; para usuarios reales falta aislar por persona (lo pide el issue #5).
6. **Foco.** El repo ya tiene La Ley Clara con tres módulos, el agente de normativa con su MCP y ahora este flujo. El jurado evalúa una demo en vivo: elijan un recorrido y ensáyenlo, en vez de mostrar todo a medias.
