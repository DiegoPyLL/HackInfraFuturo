# Especificación: «Letrero Claro» · lo que el letrero de obra no te dice

Resultado de la entrevista del 5-dic-2026, tarde (skill `/interview`), hecha **después de conocer la rúbrica oficial**.
Track: **Sociedad, Ciudades y Territorio**. Cierre de entregas: **domingo 6-dic, 10:30**. Equipo: 2 a 4 personas + Claude.
Reemplaza la demo de [producto-final-demo-spec.md](producto-final-demo-spec.md) como historia principal; chile-law y La Ley Clara siguen siendo la base técnica.

## 1. La rúbrica y por qué cambiamos

| Criterio | Peso | Proyecto actual (chile-law + La Ley Clara) | Con Letrero Claro |
|---|---|---|---|
| Impacto | **35%** | Débil: "te explico la ley" no cambia una decisión | Una vecina actúa a tiempo, con fundamentos y junto a su barrio |
| Creatividad | 25% | Riesgo de verse como "ChatGPT con documentos" | Cruza 5 fuentes que no se hablan y termina en una acción con plazo |
| Funcionalidad | 25% | Fuerte | Se mantiene: el flujo completo corre de punta a punta en la mesa |
| Complejidad técnica | 15% | Fuerte (MCP + verificación de citas) | Se mantiene y suma lectura de imágenes, cruce de datos y firma colectiva |

## 2. Producto en una frase

La vecina le saca una foto al letrero de obra del edificio que se levanta al lado de su casa. En 30 segundos recibe una **ficha del proyecto**: qué es el terreno, qué dice la norma, qué han dicho Contraloría y la Corte Suprema sobre esa comuna y esa inmobiliaria. Después ve **qué puede hacer, ante quién y hasta cuándo**, y comparte un link para que sus vecinos se sumen.

**Enfoque: transparencia para todos.** La CChC es sponsor y puede haber constructores en el jurado. La misma ficha le sirve a la inmobiliaria y a la Dirección de Obras Municipales (DOM) para revisar un proyecto antes de que termine en Contraloría. Mensaje: *«menos conflictos, porque todos leen la misma norma»*. No se presenta como una herramienta para frenar edificios.

## 3. Persona y caso real

- **Protagonista:** una vecina de Estación Central, dirigente de su junta de vecinos.
- **Caso:** los "guetos verticales" de Estación Central. Datos comprobados el 5-dic contra Croma:
  - **78 dictámenes de Contraloría** con "Estación Central permiso edificación". Clave: **E552568/2024** (permisos con agrupamiento continuo no invalidados, y cómo se pueden modificar), **E357182/2023** (recepción de obras con permiso vigente, art. 144 LGUC), **E92705/2025** (responde a la Comisión de Vivienda del Senado). Aplican los dictámenes 44959/2017 y 27918/2018, base del caso.
  - **48 fallos de la Corte Suprema.** Clave: **Eurocorp Dos S.A. con Municipalidad de Estación Central** (rol 81065-2021, invalidación de permiso por altura máxima), **Inversiones Ingenieros Once SpA** (rol 3730-2024, caducidad del permiso), **Inmobiliaria Federico Scotto SpA** (rol 14895-2025, SEREMI instruye a la DOM).
- **Pendiente:** conseguir un **rol real** de un predio del caso para SII Mapas. Con el rol 100-1 de prueba respondió `found: false`. Hay que sacarlo de un dictamen, de un fallo o del mapa del SII.
- En la demo los datos del caso son reales; la vecina es ficticia y se dice.

## 4. Flujo (de punta a punta)

```
1. ENTRADA (tres capas)
   a. Foto del letrero ──▶ Claude con imagen lee: inmobiliaria, n° de permiso, dirección, rol, arquitecto
   b. Dirección ─────────▶ geocodificación abierta (Nominatim) ▶ punto en el mapa
   c. Nombre de inmobiliaria / rol a mano (respaldo si a o b fallan)
          │
2. FICHA DEL PROYECTO (las fuentes que no se hablan, en una pantalla)
   ├─ SII Mapas (Croma): avalúo, destino, superficie del terreno y construida, coordenadas
   ├─ Norma (chile-law): artículos de la LGUC que aplican (permisos, altura, aportes art. 175-179), citas verificadas
   ├─ Contraloría (Croma): dictámenes sobre la comuna y la inmobiliaria
   ├─ Corte Suprema (Croma): fallos donde aparece la inmobiliaria o la DOM de la comuna
   └─ Resumen en lenguaje claro, frase por frase con su cita (la verificación de La Ley Clara)
          │
3. QUÉ PUEDO HACER (4 acciones, cada una con destinatario, plazo y borrador)
   ├─ Pedir copia del permiso y sus antecedentes (transparencia, Ley 20.285) ─ reutiliza modulos/transparencia.py
   ├─ Reclamo ante la SEREMI de Vivienda (art. 12 LGUC)
   ├─ Presentación a Contraloría, citando los dictámenes de la ficha
   └─ Reclamo de ilegalidad municipal (art. 151 de la Ley Orgánica de Municipalidades) ─ con contador de plazo
          │
4. FIRMA COLECTIVA
   La vecina genera un link y un QR ▶ cada vecino entra desde el celular y deja nombre, calle y su impacto
   (sombra, tráfico, ruido, servicios, áreas verdes, otro), en texto o con voz ▶ la app agrupa por tipo
   ▶ las adhesiones y el resumen de impactos se suman al borrador elegido
```

**Regla de plazos:** ningún plazo se muestra sin su cita verificada por chile-law (`verify_citation`). Los plazos de los arts. 12 LGUC y 151 de la LOC de Municipalidades se confirman con el texto vigente **antes** de escribirlos en la interfaz. Esta spec no los da por sabidos.

## 5. Stack (decisión: todo en Streamlit)

- **Se queda en La Ley Clara (Streamlit).** Una pestaña nueva, **«Mi barrio»**, junto a las actuales.
- **Firma colectiva:** página extra de la misma app (`laleyclara/pages/firmar.py?caso=<id>`), diseñada para celular. No hay un segundo servidor; el QR apunta al túnel ngrok que ya existe.
- **Mapa:** `st.map` o pydeck con el punto del proyecto y las firmas agrupadas por calle.
- **Datos:** Croma (SII Mapas, Contraloría, Corte Suprema) y chile-law (LGUC, verificación) por las mismas rutas de `hif/` que ya existen. Se suma una función por fuente, sin duplicar clientes.
- **Persistencia de casos y firmas:** SQLite (como el presupuesto de `hif/normativa/presupuesto.py`). Tablas `casos` (id, ficha en JSON, creado) y `firmas` (caso_id, nombre, calle, impacto, texto, creado). Al firmante **no se le pide el RUT**; se le pide solo a quien presenta el reclamo, dentro del borrador.
- **Foto del letrero:** Claude con imagen (ya hay pruebas en `laleyclara/scripts/probar_imagen.py`). Salida en JSON estructurado; cada campo se puede editar a mano antes de seguir.
- **Voz (opcional):** el dictado actual (`static/dictado.js` / ElevenLabs) para que un vecino mayor cuente su impacto. Suma al premio "Mejor uso de ElevenLabs".

## 6. Módulos nuevos y reparto del equipo

Reparto pensado para que nadie edite los mismos archivos (cada persona en su rama, merge por PR):

| Persona | Módulo | Archivos | Entrega |
|---|---|---|---|
| **A · Datos** | Ficha | `hif/territorio.py` (SII Mapas, dictámenes y fallos por comuna o inmobiliaria, con caché), `tests/test_territorio.py` | `armar_ficha(rol?, comuna, inmobiliaria?) -> Ficha` con fuentes y URLs oficiales |
| **B · Entrada + UI** | Pestaña «Mi barrio» | `laleyclara/modulos/mi_barrio.py`, `laleyclara/core/letrero.py` (foto ▶ JSON), geocodificación | Foto, dirección o nombre ▶ ficha en pantalla con mapa |
| **C · Acciones + firma** | Acciones y firma colectiva | `laleyclara/modulos/acciones.py`, `laleyclara/pages/firmar.py`, `laleyclara/core/firmas.py` (SQLite) | 4 borradores con cita y plazo verificados; link/QR; firmas agrupadas dentro del borrador |
| **D · Pitch** (o A cuando termine) | Historia | `docs/DEMO.md`, `docs/PITCH.md`, número del pitch, video | Guion de 3 min, ensayo, video antes de las 10:30 |

Si son 2 personas: A+C y B+D.

## 7. Guion de la demo (3 minutos)

| Tiempo | Qué se dice | Qué se muestra |
|---|---|---|
| 0:00–0:20 | «En Estación Central se levantaron torres de 30 pisos al lado de casas de un piso. Contraloría y la Corte Suprema dijeron después que había permisos mal dados. Los vecinos se enteraron tarde, porque la información estaba en cinco lugares que no se hablan.» | Foto real de los edificios (con fuente) |
| 0:20–1:00 | «Esta es la vecina. Le saca una foto al letrero de obra.» | Foto ▶ campos leídos ▶ **ficha**: SII, LGUC, dictámenes y fallos, cada uno con enlace oficial |
| 1:00–1:40 | «¿Qué puede hacer? Cuatro caminos, con plazo y destinatario.» | Acciones; abrir el reclamo con el contador de plazo y la presentación a Contraloría citando E552568/2024 |
| 1:40–2:20 | «Y no lo hace sola.» | El jurado **escanea el QR y firma desde su celular**; la firma aparece en vivo en el borrador y en el mapa |
| 2:20–2:45 | «La misma ficha la puede usar la inmobiliaria o la DOM antes de aprobar: menos conflictos, porque todos leen la misma norma. Y cualquier agente la usa por MCP.» | Conector chile-law (como en la demo actual) |
| 2:45–3:00 | Número de cierre | «5 fuentes oficiales en una ficha de 30 segundos. 0% de citas sin verificar.» |

## 8. El número del pitch (combinación)

- **Titular: fuentes unidas.** «5 fuentes oficiales que no se hablan (SII, Ley Chile, Contraloría, Corte Suprema y la municipalidad vía transparencia), en una ficha de ~30 segundos.» Se mide el tiempo real con caché fría y tibia (`scripts/metricas.py`).
- **Respaldo técnico:** la evaluación existente de citas (Claude solo frente a Claude + chile-law), en `docs/EVALUACION.md`.

## 9. Criterios de aceptación

1. La foto de un letrero de prueba produce los campos (inmobiliaria, permiso, dirección, rol) en JSON y se pueden corregir a mano.
2. Con el caso de Estación Central, la ficha muestra al menos un dato del SII, artículos de la LGUC con cita verificada, 3 dictámenes y 3 fallos, todos con su URL oficial.
3. Las 4 acciones generan su borrador; cada plazo y cada artículo pasan por `verify_citation`.
4. Un celular que no es del equipo abre el QR, firma, y la firma aparece en el borrador y en el mapa sin recargar a mano (o con un clic).
5. Todo funciona con la red caída usando el caso precargado (caché y SQLite locales).
6. `pytest` pasa, y `scripts/ensayo_demo.py` cubre el flujo nuevo.

## 10. Plan B

- **Caso precargado:** la ficha de Estación Central guardada en caché antes de la mesa, como las 7 respuestas actuales.
- **Si la foto falla:** se escribe la inmobiliaria a mano (capa c).
- **Si falla el QR o el túnel:** firmas cargadas de antemano y una firma en vivo desde el notebook.
- **Video** de la demo completa antes de las 10:30.

## 11. Riesgos y pendientes

- **Rol real del SII** para el caso (ver §3). Si no se consigue a tiempo, la ficha muestra el SII de otro predio de la comuna y lo dice.
- **Plazos legales:** confirmar con el texto vigente de los arts. 12 LGUC y 151 de la LOC de Municipalidades antes de mostrarlos (§4).
- **Búsqueda por inmobiliaria en Croma:** es texto libre; puede traer ruido. Se filtra por comuna y por que el nombre aparezca en la carátula.
- **Neutralidad:** revisar que los textos de la interfaz no suenen anti-construcción (§2).
- **Datos de firmantes:** nombre y calle se guardan solo en el SQLite local del evento y se borran después.
- **Tiempo:** si a las 04:00 la firma colectiva no funciona, se corta y queda como "siguiente paso" en el pitch. Lo imprescindible es: entrada ▶ ficha ▶ al menos 2 acciones con cita verificada.
