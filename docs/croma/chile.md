# Croma en Chile: las 11 fuentes

Chile tiene **48 endpoints**: 46 son *dataset* (1 crédito), 1 es *live* y 1 es *lookup*. Los 48 se pueden monitorear. Las llegadas en vivo de Red Movilidad y SII Mapas corren con calendario diario o semanal; el resto, justo después de cada actualización de Croma.

El patrón se repite en todas las fuentes: **primero una búsqueda (`…-search`), después se lee un registro por su `id`**. Los parámetros completos de cada endpoint están en [referencia-chile-global.md](referencia-chile-global.md).

Reglas comunes de las búsquedas:
- `query` en español. Salvo que se diga otra cosa, **cada palabra tiene que aparecer** (no es búsqueda semántica).
- `page` y `per_page` (de 1 a 50, 20 por defecto). Filtros de fecha con `from_date` y `to_date` en formato `yyyy-mm-dd`. Con `year: 0` busca en todos los años.
- Cada respuesta trae `as_of`.
- Los textos largos se leen por partes: `offset` y `limit`, siguiendo `next_offset` hasta que `has_more` sea `false`.
- Los documentos originales vienen en dos URL: `document_url` es la copia byte a byte de Croma y `source_document_url` el enlace en la fuente.

---

## 1. Ley Chile (Biblioteca del Congreso Nacional) ⭐

**Es la fuente que usa La Ley Clara.** Guía: https://docs.usecroma.com/guides/chile/leychile

Incluye leyes, códigos, DFL, DL, autos acordados, tratados y decretos supremos. Para cada norma: su identidad, fechas, estado, organismos, materias, el resumen de la BCN, **todas las versiones del texto con las normas que las produjeron**, el texto vigente parte por parte, y el PDF y el XML de la BCN de cada versión.

**Actualización:** Croma lee las normas nuevas todos los días, y las normas que modifican hasta que la BCN publica el texto refundido. Además revisa toda la colección una vez al mes. Los monitores corren a las 06:40 (hora de Santiago).

### `POST /cl/leychile/norms-search/v1` · tool `leychile_norms_search`

Busca normas.

| Parámetro | Para qué |
|---|---|
| `query` | Palabras que se buscan en el nombre, número, título, nombres comunes, materias y resumen |
| `type` | `ley`, `codigo`, `dfl`, `dl`, `auto_acordado`, `tratado` o `decreto` |
| `number` | Por ejemplo `21450` (los puntos se ignoran). Junto con `type` identifica una norma |
| `year`, `from_date`, `to_date` | Filtros por fecha de publicación |
| `status` | `in_force` o `repealed` |
| `modified_by` | `norm_id` de una norma modificadora: devuelve **las normas que ella modificó** |

Con `query`, los resultados vienen ordenados por relevancia; sin `query`, de la más reciente a la más antigua. No incluye el texto.

Campos principales: `norm_id`, `name`, `type`, `number`, `title`, `common_names[]`, `issuing_bodies[]`, `publication_date`, `promulgation_date`, **`current_version_date`**, `version_kind` ("Única", "Última Versión"…), `repealed`, `repeal_date`, `subjects[]`, `summary`, `cve` (código del Diario Oficial), `version_count`, `article_count`, `official_url`, `document_url` (PDF), **`xml_url`** (el XML de la BCN).

### `POST /cl/leychile/norm/v1` · tool `leychile_norm`

Trae una norma completa.

- `norm_id` acepta el id (`1176603`), la `official_url` o el tipo y número (`Ley 21450`, `DFL 1`). Si varias normas comparten tipo y número, devuelve la más reciente.
- `offset` y `limit` son de 1 a 500 partes, 100 por defecto. Casi todas las leyes caben en una respuesta; un código necesita varias.

Además de lo que trae la búsqueda:
- **`versions[]`**: todas las versiones, de la más nueva a la más antigua, cada una con `kind`, `from_date`, `to_date`, `url` y `modified_by` (las normas que la cambiaron, con `change`, `publication_date` y `effective_date`).
- `modified_by_ids[]`: las normas que la modificaron.
- `modifies[]`: las normas que esta modifica (hasta 100).
- `document_versions[]`: cada PDF y XML guardado, con `version_date`, `document_url`, `xml_url` y `bytes`.
- `articles[]`: las partes del texto, con los mismos campos que `articles-search`.
- `offset`, `has_more` y `next_offset`.

### `POST /cl/leychile/articles-search/v1` · tool `leychile_articles_search`

Busca **dentro del texto de los artículos**, en todas las normas o en una sola (`norm_id`). Sin `query`, devuelve las partes de la norma en el orden del texto.

Campos por parte: `norm_id`, `norm_name`, `part_id` (el `idParte` de la BCN, estable entre versiones), `position`, `level`, `parent_part_id`, `kind` ("Artículo", "Capítulo", "Título", "Disposición Transitoria", "Anexo", "Encabezado", "Promulgación"), `name` ("1"), `heading`, **`text`**, `transitory`, `repealed`, **`version_date`**.

### Comparación con la BCN directa (ver [#10](https://github.com/VolutusDevelopment/Barrioscopio/issues/10) y [#12](https://github.com/VolutusDevelopment/Barrioscopio/issues/12))

| | Croma | BCN directa (`leychile.cl/Consulta/obtxml`) |
|---|---|---|
| Búsqueda dentro de artículos de **todas** las leyes | ✅ `articles-search` | ❌ |
| Historial de versiones y normas modificadoras | ✅ estructurado | Parcial, solo en el XML |
| "¿Qué normas modificó la ley X?" | ✅ filtro `modified_by` | ❌ |
| Texto JSON por artículo | ✅ | XML que hay que parsear |
| Sigue funcionando si la BCN se cae | ✅ (es un dataset) | ❌ |
| Costo | 1 crédito por llamada | Gratis |
| Frescura | `as_of` (actualización diaria y revisión mensual) | La fuente original |

---

## 2. Poder Judicial

Guía: https://docs.usecroma.com/guides/chile/pjud

Unos **4,65 millones de fallos** en 7 colecciones. Cada colección tiene una búsqueda y un endpoint para leer un fallo:

| Colección | Búsqueda / un fallo | Volumen | Publicación |
|---|---|---|---|
| Corte Suprema | `supreme-court-rulings-search` / `supreme-court-ruling` | ~310.000 desde 2005 | Al día siguiente |
| Cortes de Apelaciones (17) | `appeals-court-…` | ~2 millones desde 2000 | Al día siguiente |
| Civiles | `civil-court-…` | ~856.000 | Por lotes, con meses o años de atraso |
| Penales | `criminal-court-…` | ~840.000 | Por lotes |
| Familia | `family-court-…` | ~373.000 (anonimizados) | Por lotes |
| Laborales | `labor-court-…` | ~236.000 | Por lotes |
| Cobranza laboral | `labor-collection-court-…` | ~26.000 | Por lotes |

Filtros: `query` (busca en el rol, la carátula, las materias, los descriptores y el texto completo), `case_number` (rol, por ejemplo `13194-2026` o `C-4513-2026`), `year`, `matter`, fechas y `chamber` (sala).

Cada fallo trae rol, fecha, tribunal, sala, tribunal de origen, carátula, materias, tipo de recurso, resultado, jueces, redactor, descriptores, normas citadas, RUC y texto completo. Cuando el tribunal anonimiza, el texto y el PDF son los anonimizados.

**Para La Ley Clara:** permite mostrar cómo aplican los tribunales un artículo, buscando su número y su ley.

## 3. Contraloría General de la República

Guía: https://docs.usecroma.com/guides/chile/contraloria

Unos **158.000 dictámenes** desde 1949: cómo deben aplicar el derecho administrativo los organismos públicos (remuneraciones, feriados, pensiones, compras, municipios).

- `dictamenes-search`: `query` busca también en el texto completo. Filtros: `number`, `year`, `criterion` (`generates` o `applies`), `status` (`reconsidered`, `applied`, `clarified`…) y `references` (los dictámenes que actúan sobre otro).
- `dictamen`: texto completo y **`referenced_by[]`**, los dictámenes posteriores que lo modifican.
- Trae `legal_sources`, las normas en que se basa (por ejemplo "Ley 18458 art/1"), lo que **lo conecta con Ley Chile**.

## 4. SII (Servicio de Impuestos Internos)

Guía: https://docs.usecroma.com/guides/chile/sii

Cuatro colecciones, cada una con búsqueda y lectura:
- **Oficios** (`oficios-search` / `oficio`): ~7.500 desde 1994. Son la jurisprudencia administrativa, las respuestas a contribuyentes.
- **Circulares** (`circulars-search` / `circular`): ~3.100 desde 1975.
- **Resoluciones** (`resolutions-search` / `resolution`): ~4.200 desde 1975.
- **Fallos tributarios** (`rulings-search` / `ruling`): ~3.600 desde 2008 (Suprema, Cortes, TTA y Tribunal Constitucional).

Cada documento trae número, fecha, resumen del SII, normas aplicadas, texto completo y archivos.

## 5. SII Mapas (*lookup*, 10 créditos)

Guía: https://docs.usecroma.com/guides/chile/sii-mapas

`POST /cl/sii-mapas/property/v1` entrega el **avalúo fiscal de una propiedad por rol**.

- Recibe `comuna` (código del SII, por ejemplo `13101` Santiago o `15103` Providencia, que no son los códigos del INE; también acepta el nombre), `block` (manzana) y `lot` (predio).
- Devuelve el avalúo total, la parte afecta y la exenta, dirección, destino, superficie del terreno y construida, el punto en el mapa y el área homogénea con su valor unitario.
- La respuesta se guarda 30 días.

## 6. CMF (Comisión para el Mercado Financiero)

Guía: https://docs.usecroma.com/guides/chile/cmf

- **Normativa** (`regulations-search` / `regulation`): ~4.500 normas desde 1979 (NCG, CIR, OFC) más ~1.100 circulares de la ex SBIF (1956–2019). Trae qué modifica o deroga, qué la modifica o deroga, el texto refundido y la vigencia. Filtros: `collection`, `type`, `number`, `market` (`banking`, `securities` o `insurance`) y `related_to`.
- **Dictámenes** (`opinions-search` / `opinion`): ~2.200 desde 2011, con resumen. Filtro `effects` (`particulares` o `generales`).
- **Sanciones** (`sanctions-search` / `sanction`): ~1.450 desde 2002, con la entidad sancionada. Filtro `kind` (`sanction`, `appeal` u `other`).

## 7. Dirección del Trabajo

Guía: https://docs.usecroma.com/guides/chile/direccion-del-trabajo

Unos **13.000 pronunciamientos**: ~5.000 dictámenes (fijan doctrina), ~7.900 ordinarios (responden consultas), circulares, órdenes de servicio y resoluciones.

- `pronouncements-search`: filtros `type` y `number` (por ejemplo `388/32`).
- `pronouncement`: texto completo, más la actuación ("Fija doctrina"), antecedentes, fuentes legales, concordancias y referencias legales ("código del trabajo, articulo 184").

## 8. SUSESO (Superintendencia de Seguridad Social)

Guía: https://docs.usecroma.com/guides/chile/suseso

Unos **16.100 dictámenes** desde 1971 sobre licencias médicas y COMPIN, accidentes del trabajo (Ley 16.744), mutualidades, asignación familiar, cajas de compensación y crédito social.

- `dictamenes-search` y `dictamen`, con temas, descriptores, fuentes legales, dictámenes relacionados y texto completo.

## 9. Tribunal Constitucional

Guía: https://docs.usecroma.com/guides/chile/tribunal-constitucional

Unos **13.000 roles** desde 1981: inaplicabilidad (la mayoría), inconstitucionalidad, control preventivo y otros.

- `rulings-search` y `ruling`. Cada caso trae procedimiento, resultado, normas impugnadas, artículos de la Constitución en juego, doctrina, mayoría, **disidencias y prevenciones** con sus autores, la ficha y los documentos.
- Las sentencias llegan al día siguiente de firmadas; la ficha, unos 3 meses después.

**Para La Ley Clara:** permite saber si un artículo fue impugnado ante el TC.

## 10. Tribunales Tributarios y Aduaneros

Guía: https://docs.usecroma.com/guides/chile/tta

Unas **15.000 sentencias definitivas de primera instancia** desde 2010, de los 18 tribunales.

- `rulings-search` y `ruling`, con RUC, RIT, tribunal, oficina cuyo acto se reclama, procedimiento, materia, extracto, PDF firmado y texto.

## 11. Red Movilidad (transporte de Santiago)

Guía: https://docs.usecroma.com/guides/chile/red-movilidad

Buses Red, Metro y trenes EFE: ~12.600 paraderos, 425 recorridos y 8,9 millones de salidas programadas a la semana.

- *Dataset:* `stops-search` (por nombre, código del letrero o cercanía a un punto), `stop`, `stop-departures`, `routes-search` y `route`.
- *Live* (10 créditos): `stop-arrivals`, los buses que vienen en camino ahora.

---

## Ideas para el track Agent-ready government

1. **Una ley con su contexto.** Al abrir una ley en La Ley Clara se pueden sumar, con 1 crédito cada uno: los dictámenes de Contraloría, DT o SUSESO que la citan (`legal_sources`), los fallos que la aplican (`pjud_*_search` con el número de la ley) y si fue impugnada ante el TC.
2. **Alertas de cambio de una ley.** Un monitor sobre `leychile_norm` avisa cuando sale una versión nueva, y eso invalida el caché del [#13](https://github.com/VolutusDevelopment/Barrioscopio/issues/13).
3. **"¿Qué cambió?"** Con `versions[].modified_by` y el filtro `modified_by` se responde qué ley modificó un artículo y cuándo.
4. **Pregunta sin saber qué ley es.** `leychile_articles_search` encuentra el artículo exacto en todas las leyes. La BCN directa no lo permite.
5. **Lo mismo para el SII, la DT y la SUSESO.** Son dictámenes que la gente sí consulta (licencias médicas, horas extra, impuestos), con el mismo flujo de citas verificadas.
