# Lo que viene

**¿Qué proyectos vienen cerca de mi casa y cómo cambia mi calidad de vida?**

Un chat con mapa que responde esa pregunta con fuentes oficiales chilenas. Junta lo que hoy está repartido en el SEIA, la Superintendencia del Medio Ambiente, el Censo, la DGA, SUBPESCA y Ley Chile. Contrasta lo que prometió cada proyecto con lo que el Estado le ha fiscalizado, y termina en un borrador para participar o reclamar a tiempo.

Proyecto del track **Sociedad, Ciudades y Territorio** de [Hack Infra Futuro 2026](https://hackinfrafuturo.cl): *«La información con que se planifican las ciudades está dispersa y es ilegible. Construye software que la ordene y la haga entendible.»*

## El problema

Para saber qué se va a construir cerca de tu casa hay que revisar el SEIA proyecto por proyecto, cruzarlo a mano con las fiscalizaciones de la SMA, buscar el Censo y la ley que aplica. Cada sistema habla su propio idioma y ninguno suma el efecto de todos los proyectos juntos. La información existe, pero una persona no la puede leer, y se entera cuando el plazo para opinar ya pasó.

## Un motor, tres territorios

No son tres productos. Es un mismo motor con tres **lentes**: cambian las fuentes, las capas del mapa y los indicadores; el flujo y las garantías son los mismos.

| | 🏙️ Ciudad | ⛏️ Industria y minería | 🐟 Mar y acuicultura |
|---|---|---|---|
| **Lugar de la demo** | Estación Central | Mejillones | Calbuco |
| **Quién pregunta** | Una vecina | Un vecino | Un pescador artesanal |
| **Su pregunta** | ¿Cuánta gente nueva llega y alcanzan los servicios? | Con todos estos proyectos, ¿mi calidad de vida mejora o empeora? | ¿Qué le hacen las salmoneras al mar del que vivo? |
| **Población (Censo 2024)** | 181.049 | 14.084 | 36.474 |
| **Proyectos en el SEIA** | 310 | 650 | 427 |
| **Unidades fiscalizadas por la SMA** | 119 (22 sancionatorios) | 96 (12 sancionatorios) | 242 (19 sancionatorios) |

Datos precargados el 5-dic-2026 en [data/lentes/](data/lentes/). Cada cifra lleva su fuente y su fecha.

## Qué hace

1. **Pregunta** en texto o eligiendo un lugar en el mapa.
2. **Contexto:** detecta la lente y el lugar. Si falta algo, lo pregunta.
3. **Proyectos:** lo que viene en la zona, con su estado: aprobado, en trámite, sancionado o fiscalizado.
4. **Promesa vs. historial:** lo que comprometió cada proyecto en su resolución ambiental (RCA, en el SEIA) frente a lo que la SMA le fiscalizó y sancionó.
5. **Calle:** reportes de vecinos por voz o texto, ubicados en el mapa y siempre marcados como no verificados. La capa **Cielo** (imágenes satelitales de antes y después) está en desarrollo.
6. **Respuesta en simple:** texto, mapa con capas, ficha, citas verificadas y **lo que no sabemos**.
7. **Acción:** «¿A quién le pregunto?» redacta una observación en el SEIA, una denuncia a la SMA o una solicitud de transparencia. Es solo un borrador: la persona lo revisa y lo envía ella.

## Fuentes y nivel de certeza

Cada dato muestra su **fuente, fecha, organismo responsable y nivel de certeza**:

- **✔ oficial:** dato oficial del punto y vigente.
- **≈ aproximado:** zona general, capa más antigua que el último plan conocido o valor leído de un PDF.
- **? sin dato:** no hay dato público. Nunca se muestra como «no hay riesgo»: se ofrece la solicitud de transparencia.

Fuentes que usa hoy: SEIA y SMA (SNIFA), Censo 2024 (INE), DGA (derechos de agua), SINCA (calidad del aire), Sernageomin (relaves), SUBPESCA (concesiones de acuicultura), áreas protegidas (MMA), GeoIDE del MINVU (planes reguladores y áreas de riesgo), Red Movilidad, y Ley Chile, Contraloría y la Corte Suprema vía [Croma](https://croma.run).

**Ninguna cita llega a la persona sin pasar por código** ([hif/verify.py](hif/verify.py)): si el texto citado no está literal en la fuente oficial, no se muestra. Las cifras no toleran ni una diferencia: «807 viviendas» pasa, «870» no.

## Probar la demo

Requiere Python 3.11 o superior.

```bash
uv sync                                  # o: python -m venv .venv && pip install -e ".[dev]"
uv run python -m chatbot.servidor --demo # http://localhost:8080
```

`--demo` responde con los datos precargados de las tres lentes, sin llaves ni créditos. Preguntas para empezar:

- «Vivo en Mejillones, ¿qué proyectos vienen y cómo cambia mi calidad de vida?»
- «¿Qué le hacen las salmoneras al mar de Calbuco?»
- «¿Cuánta gente nueva llega a Estación Central y alcanzan los servicios?»

Sin `--demo` responde el agente real (Claude con herramientas). Necesita las llaves en `.env`: `python scripts/set_keys.py` las pide sin mostrarlas y `python scripts/check.py` las valida.

Un link abre el chat con una pregunta ya hecha, útil para un QR: `http://localhost:8080/?q=¿Qué le hacen las salmoneras al mar de Calbuco?`

## Privacidad

No guardamos audio ni direcciones. Los reportes de vecinos se guardan sin RUT, correos, teléfonos ni nombres, con una ubicación aproximada, por 90 días. El aviso [docs/PRIVACIDAD.md](docs/PRIVACIDAD.md) explica qué datos van a cada servicio externo y a qué país, según la Ley 21.719. No reemplaza una revisión legal.

## Para otros agentes

Las herramientas del motor también se publican por MCP en el servidor `chile-law`, para que cualquier agente (por ejemplo, el Claude del jurado) las use con las mismas garantías:

- `buscar_proyectos`
- `indicadores`
- `fiscalizacion`
- `investigar_zona`
- `reportes_vecinos` (capa Calle: reportes de vecinos anonimizados y marcados como no verificados)
- las de ley chilena con citas verificadas

```bash
python -m hif.servidor_mcp                    # local (stdio)
python -m hif.servidor_mcp --http --port 8000 # HTTP en /mcp
```

Guía para publicarlo: [docs/PUBLICAR_MCP.md](docs/PUBLICAR_MCP.md).

## Límites y cuidados

- **Explica, no asesora:** no da asesoría legal ni reemplaza el Certificado de Informaciones Previas.
- **No es un sitio del Gobierno de Chile:** no usa sus colores ni sus marcas.
- **Datos personales (Ley 21.719):** los reportes de vecinos no piden nombre ni contacto. El audio se descarta después de transcribirlo, y del lugar se guarda solo la ubicación redondeada (unos 100 m en ciudad y 500 m en industria y mar). Ver [docs/PRIVACIDAD.md](docs/PRIVACIDAD.md).
- **Distingue el dato oficial del reporte de vecinos,** que siempre va marcado como no verificado.
- **No es una herramienta para frenar proyectos:** es información para decidir y participar a tiempo, para vecinos, municipios e inmobiliarias.

## Equipo

[Marbeck-one](https://github.com/Marbeck-one) (Rodrigo) · [DiegoPyLL](https://github.com/DiegoPyLL) (Diego) · [JorgeSaurio](https://github.com/JorgeSaurio) (Jorge) · [Vafcen](https://github.com/Vafcen) (Vincent)

## Más documentación

| | |
|---|---|
| [docs/TECNICO.md](docs/TECNICO.md) | Instalación completa, agente de zonas, agente de normativa, chile-law, La Ley Clara y servicios |
| [ideas/04-lo-que-viene.md](ideas/04-lo-que-viene.md) | El diseño del producto y qué tomó de cada idea del equipo |
| [chatbot/README.md](chatbot/README.md) | El chat: contrato de la API y capa Calle |
| [docs/BASES.md](docs/BASES.md) | Bases del evento |

```
chatbot/        el chat «Lo que viene» (servidor + interfaz, sin build)
hif/zona/       motor: lentes, herramientas, contrato del chat, API
hif/lentes/     precarga de datos por lente (SEIA, SMA, Censo, DGA, SINCA…)
hif/            agente, verificación de citas, servidor MCP, clientes de servicios
data/lentes/    datos precargados de Estación Central, Mejillones y Calbuco
dashboard/      dashboard del agente de zonas (Vite + React)
laleyclara/     La Ley Clara: la app de la idea anterior, base de las citas verificadas
tests/          pruebas (pytest)
```
