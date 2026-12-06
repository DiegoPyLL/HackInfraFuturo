# Bases de Hack Infra Futuro 2026

Investigado el 26 de noviembre de 2026. La web oficial es una SPA, así que el texto se sacó de su bundle JS. Lo marcado **(no oficial)** viene del repo de preparación de otro participante y puede cambiar.

## El evento

| | |
|---|---|
| Fecha | Sábado 5 y domingo 6 de diciembre de 2026, 24 horas, presencial |
| Lugar | Universidad del Desarrollo, Av. Plaza 680, Las Condes, Santiago |
| Equipos | Solo o hasta 4 personas ("No hay equipos de 5"). Unas 500 personas en total |
| Entrada | Solo por postulación. Se corrige en hackinfrafuturo.cl/postulacion. Exige nombre real y RUT por seguridad del recinto |
| Premios | USD 12.000 en efectivo (~11,8 millones de CLP) más créditos de sponsors |
| Organizan | Velum Labs (YC P26), indies.cl y Alianza Emprende, junto a la UDD |
| Contacto | benjamin@velum-labs.com |

**Tema:** "Los agentes se traban cuando no pueden entrar a sistemas reales. Datos públicos que nadie puede consultar, procesos internos que nadie puede correr, y herramientas que nunca llegan a producción."

## Tracks

**Actualizado el 5-dic-2026** con la página de inscripción del evento: los tracks cambiaron respecto de la primera versión
de la web («Agent-ready government», «Agent infrastructure» y Payku ya no aparecen). Hay cinco, con 34 cupos de equipo cada uno:

| Track | Texto oficial |
|---|---|
| Infraestructura y Dev Tools | «Armar un demo hoy toma diez minutos, pero llevar código o agentes a producción duele. Construye herramientas o infra que otro equipo instale el lunes.» |
| **Sociedad, Ciudades y Territorio** (nuestro track) | «La información con que se planifican las ciudades está dispersa y es ilegible. Construye software que la ordene y la haga entendible.» |
| Industrias Olvidadas | «Los sectores que mueven el país todavía operan como en 1998. Construye software o agentes de IA para cambiarle la vida a quien hace el trabajo duro.» |
| Digital Twins para la movilidad urbana | «¿Cómo reducirías la congestión sin mover el taco a otra calle? Pruébalo con un gemelo digital.» |
| Fintech y Dinero | «Pagarle a alguien empieza con "pásame tus datos" y cobrar termina en una planilla. Haz más fácil y seguro mover y entender la plata.» |

El equipo está inscrito en **Sociedad, Ciudades y Territorio**. Qué presentamos y cómo: [.plans/producto-final-demo-spec.md](../.plans/producto-final-demo-spec.md) y [docs/DEMO.md](DEMO.md).

## Sponsors y beneficios

| Sponsor | Qué es | Para todos | Premios |
|---|---|---|---|
| **Payku** (gold) | Pasarela de pagos Chile/Perú/Venezuela | — | Track propio |
| **ElevenLabs** | Voz: agentes, TTS, transcripción | 1 mes Creator (131.000 créditos) | 1° lugar: 3 meses Pro por integrante. **Mejor uso de ElevenLabs**: 3 meses Scale por integrante |
| **Croma** | API de datos de gobierno en 9 países (causas, empresas, sanciones, vehículos, licitaciones, leyes) | 1 mes Hobby (20.000 créditos) | 1°: 3 meses Pro por integrante. 2° y 3°: 2 meses Standard |
| **Firecrawl** | Búsqueda web y extracción a datos estructurados | 5.000 créditos | Ganadores: 1 mes de un plan |
| **Markip** | Registro de marcas | Asesoría y descuento | 1°: registro de una marca (~CLP 327.000). 2° y 3°: honorarios liberados |
| **Wispr Flow** | Dictado por voz para programar | 3 meses Pro | — |
| Wallbit, Buk, CChC, SmartPlus Robotics | Solo logo | — | — |
| CENIA | Da una charla el sábado | — | — |

Las APIs que usa este repo y por qué entra o queda fuera cada sponsor están en el [documentación técnica](TECNICO.md#servicios).

## Horario (tentativo, no oficial)

**Sábado 5**
- 12:00 llegada y almuerzo
- 13:00 apertura: **reglas y cómo evalúa el jurado**
- 13:30–14:30 charlas (una de CENIA)
- 14:30 **empiezan los proyectos**
- 20:00 cena

**Domingo 6**
- 02:00 comida de madrugada
- 08:00 desayuno
- 13:00 **cierre de entregas**: el formulario de la plataforma del evento cierra a las 13:00, y la ventana de la plataforma va de 13:00 a 13:45 (issue #127)
- 13:00–15:30 evaluación en mesas, con el software corriendo
- 15:30–16:00 deliberación
- 16:00–17:00 premiación y demos de finalistas en el escenario

Son unas 20 horas efectivas de construcción. Según ese repo, el jurado evalúa en la mesa y "la demo en vivo pesa más que las slides".

## Lo que aún no se sabe

1. Los **criterios de evaluación** (se explican a las 13:00 del sábado).
2. ~~El desafío del track Payku~~ (ya no hay track Payku).
3. **Si se puede llegar con código o modelos preparados antes del evento.** Es el riesgo principal para este repo y para el [issue #2](https://github.com/DiegoPyLL/HackInfraFuturo/issues/2) (fine-tuning). Hay que preguntarlo a la organización.
4. Si un proyecto puede competir en más de un track.
5. Cuándo se entregan los créditos de los sponsors. Antes del evento conviene usar los planes gratis y vigilar el saldo con `scripts/check.py`.

## Fuentes

- Sitio oficial: https://hackinfrafuturo.cl (y el deck para sponsors en /deck)
- Repo de preparación de un participante (no oficial): https://github.com/domingobarandar-lang/hack-infra-futuro
- Repo de la landing (fechas desactualizadas, 7–8 nov): https://github.com/velum-labs/infrastructure-hackathon
