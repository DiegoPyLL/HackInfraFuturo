# Referencia detallada: Chile y Global

Cada endpoint de Chile y de las herramientas globales, con **todos** sus parámetros de entrada y un ejemplo de request. Generado desde `https://api.croma.run/catalog` el 2026-12-05. Qué devuelve cada fuente está en [chile.md](chile.md) y en la guía enlazada.

## Chile

### CMF

Guía: https://docs.usecroma.com/guides/chile/cmf

#### `POST /cl/cmf/regulations-search/v1`

**CMF Regulations Search** · Dataset · 1 crédito · tool MCP `cmf_regulations_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search Chile's financial regulation: the CMF's Normas de Carácter General, Circulares and Oficios Circulares since 1979 for every market, and the SBIF's banking circulars from 1956 to 2019. Free text in Spanish matches the title, the SBIF's label and the issuing resolution. Filter by `collection`, `type`, `number`, `year`, `market`, the issue date (`from_date`/`to_date`) and `related_to` (every norm that amends or repeals a given one, or that it amends or repeals). Each result carries its original documents. Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words in Spanish, matched against the title, the description and the resolution of each record, e.g. `deuda consolidada` or `liquidez`. Every word must appear; accents and plurals are folded. (largo máx 300) |
| `collection` | string (, cmf, sbif) | Optional collection: `cmf` for the general regulation the CMF (and before it the SVS) issues for every market, `sbif` for the banking regulation the former Superintendencia de Bancos e Instituciones Financieras issued up to 2019. |
| `type` | string | Optional kind of norm as `type` names it: `NCG` (Norma de Carácter General), `CIR` (Circular) or `OFC` (Oficio Circular) for the CMF; `Circular` or `Carta Circular` for the SBIF. Case and accents are ignored. (largo máx 40) |
| `number` | string | Optional number of the norm, e.g. `577` or `3644`. Numbers repeat across years and kinds, so combine it with `type` and `year`. (largo máx 20) |
| `year` | integer | Optional year the record was issued. 0 searches every year. (default `0`, mín 0, máx 2100) |
| `market` | string (, banking, securities, insurance, other) | Optional market the norm applies to: `banking`, `securities`, `insurance` or `other`. A norm can apply to several. |
| `related_to` | string | Optional `id` of a norm, e.g. `ncg-30-1989`: returns every norm that amends or repeals it, or that it amends or repeals. (largo máx 40) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "deuda consolidada",
  "type": "NCG"
}
```

#### `POST /cl/cmf/regulation/v1`

**CMF Regulation** · Dataset · 1 crédito · tool MCP `cmf_regulation` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one Chilean financial norm by its `id` from a search result (e.g. `ncg-577-2026`, `sbif-17825`): its title, kind, number and date, the markets it applies to, its resolution, the norms it amends or repeals and those that amend or repeal it, its attachments and its original document.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `regulation_id` **(requerido)** | string | The norm's `id` from a search result: `<type>-<number>-<year>` for the CMF, e.g. `ncg-577-2026`, or `sbif-<number>` for the SBIF archive, e.g. `sbif-17825`. `NCG 577 2026` works too. (largo mín 1, largo máx 60) |

```json
{
  "regulation_id": "ncg-556-2025"
}
```

#### `POST /cl/cmf/opinions-search/v1`

**CMF Rulings Search** · Dataset · 1 crédito · tool MCP `cmf_opinions_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the rulings (dictámenes) Chile's Comisión para el Mercado Financiero has issued since 2011 in answer to consultations. Free text in Spanish matches the CMF's summary of the question and the answer. Filter by `effects` (`particulares` or `generales`), `letter_number`, `year` and the issue date (`from_date`/`to_date`). Each result carries the letter itself. Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words in Spanish, matched against the title, the description and the resolution of each record, e.g. `deuda consolidada` or `liquidez`. Every word must appear; accents and plurals are folded. (largo máx 300) |
| `effects` | string (, particulares, generales) | Optional effects as the CMF classifies the ruling: `particulares` (it answers one party's consultation) or `generales` (it binds everyone). |
| `letter_number` | string | Optional number of the official letter (oficio ordinario) that carries the ruling, e.g. `248490`. (largo máx 20) |
| `year` | integer | Optional year the record was issued. 0 searches every year. (default `0`, mín 0, máx 2100) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "fintec",
  "year": 2025
}
```

#### `POST /cl/cmf/opinion/v1`

**CMF Ruling** · Dataset · 1 crédito · tool MCP `cmf_opinion` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one ruling (dictamen) of Chile's Comisión para el Mercado Financiero by its `id` (its document number, e.g. `2025120910460`): the letter's number and dates, its effects, the CMF's summary and the letter itself.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `opinion_id` **(requerido)** | string | The ruling's `id` from a search result: its 13-digit document number, e.g. `2025120910460`. |

```json
{
  "opinion_id": "2025120910460"
}
```

#### `POST /cl/cmf/sanctions-search/v1`

**CMF Sanctions Search** · Dataset · 1 crédito · tool MCP `cmf_sanctions_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the sanction resolutions Chile's Comisión para el Mercado Financiero (and the Superintendencia de Valores y Seguros before it) has published since 2002. Free text in Spanish matches what the resolution does and the party it names, so a company's or a person's name finds its sanctions. Filter by `kind` (`sanction`, `appeal`, `other`), `resolution_number`, `year` and the issue date (`from_date`/`to_date`). Each result carries the resolution itself. Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words in Spanish, matched against the title, the description and the resolution of each record, e.g. `deuda consolidada` or `liquidez`. Every word must appear; accents and plurals are folded. (largo máx 300) |
| `kind` | string (, sanction, appeal, other) | Optional kind of resolution: `sanction` (it imposes a sanction), `appeal` (it decides an appeal against one) or `other`. |
| `resolution_number` | string | Optional number of the resolution, e.g. `11220`. Numbering restarts every year, so combine it with `year`. (largo máx 20) |
| `year` | integer | Optional year the record was issued. 0 searches every year. (default `0`, mín 0, máx 2100) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "corredores de bolsa",
  "kind": "sanction"
}
```

#### `POST /cl/cmf/sanction/v1`

**CMF Sanction** · Dataset · 1 crédito · tool MCP `cmf_sanction` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one sanction resolution of Chile's Comisión para el Mercado Financiero by its `id` (its document number, e.g. `2026090593551`): its number and date, what it does and the party it names, and the resolution itself.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `sanction_id` **(requerido)** | string | The resolution's `id` from a search result: its 13-digit document number, e.g. `2026090593551`. |

```json
{
  "sanction_id": "2026090593551"
}
```

### Contraloría General de la República (Chile)

Guía: https://docs.usecroma.com/guides/chile/contraloria

#### `POST /cl/contraloria-cl/dictamenes-search/v1`

**Contraloría Chile Dictámenes Search** · Dataset · 1 crédito · tool MCP `contraloria_cl_dictamenes_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the dictámenes of Chile's Contraloría General de la República: about 158,000 administrative-law opinions since 1949. Free text matches the number, subject, descriptors, legal sources and full text. Filter by `number`, `year`, the issue date (`from_date`/`to_date`), `criterion` (sets or applies jurisprudence), `status` (e.g. `reconsidered`) and `references` (the dictámenes that act on a given one). Each result carries its status flags, the earlier dictámenes it acts on and links to its page and PDF at the Contraloría. Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words matched against the dictamen's number, subject, descriptors, legal sources and full text, e.g. `pensión de retiro` or `ley 18.834 feriado`. Every word must appear; plural and singular match each other. (largo máx 300) |
| `number` | string | Optional dictamen number, with its letter prefix when it has one, e.g. `428`, `E152884`, `OF197180`. Leading zeros, spaces and dots are ignored. Numbers restart every year: add `year` to name one dictamen. (largo máx 20) |
| `year` | integer | Optional year of the dictamen. 0 searches every year. (default `0`, mín 0, máx 2100) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `criterion` | string (, generates, applies) | Optional criterion: `generates` for dictámenes that set new jurisprudence (Genera Jurisprudencia), `applies` for those that apply existing jurisprudence (Aplica Jurisprudencia). |
| `status` | string (, new, applied, reconsidered, partially_reconsidered, clarified, altered, confirmed, complemented, reactivated) | Optional status flag the dictamen carries today: `new`, `applied`, `reconsidered`, `partially_reconsidered`, `clarified`, `altered`, `confirmed`, `complemented` or `reactivated`. `reconsidered` finds dictámenes whose criterion a later one set aside. |
| `references` | string | Optional dictamen `id`, e.g. `022127N09`: only the dictámenes that act on it (apply, reconsider, clarify, complement...). (largo máx 300) |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "pensión de retiro",
  "criterion": "generates"
}
```

#### `POST /cl/contraloria-cl/dictamen/v1`

**Contraloría Chile Dictamen** · Dataset · 1 crédito · tool MCP `contraloria_cl_dictamen` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one dictamen of Chile's Contraloría General de la República by its `id` from a search result (e.g. `E152884N21`), its `official_url`, or its number and year (`E152884/2021`): its full text, subject, descriptors, legal sources, criterion, status flags, the earlier dictámenes it acts on and the later ones that act on it. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `dictamen_id` **(requerido)** | string | The dictamen's `id` from a search result, e.g. `E152884N21`. Its `official_url`, or its number and year as the Contraloría cites it (`E152884/2021`), work too. (largo mín 1, largo máx 300) |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "dictamen_id": "E152884N21"
}
```

### Dirección del Trabajo (Chile)

Guía: https://docs.usecroma.com/guides/chile/direccion-del-trabajo

#### `POST /cl/dt-cl/pronouncements-search/v1`

**Dirección del Trabajo Chile Pronouncements Search** · Dataset · 1 crédito · tool MCP `dt_cl_pronouncements_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the administrative labour-law doctrine of Chile's Dirección del Trabajo: about 5,000 dictámenes since 1990, 7,900 ordinarios, and its circulares, órdenes de servicio and resoluciones. Free text in Spanish matches the title, the materias, the summary, the descriptors and the full text. Filter by `type`, `number` (e.g. `388/32`, or `388` for every pronouncement with that number), `year` and the issue date (`from_date`/`to_date`). Each result carries its labelled parts (legal sources, concordances), the DT's index of concordances and legal references, and Croma's copy of every published file. Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words in Spanish matched against the title, the materias, the summary, the descriptors and the full text, e.g. `registro de asistencia` or `fatiga somnolencia`. Every word must appear. (largo máx 300) |
| `type` | string (, dictamen, ordinario, circular, orden_de_servicio, resolucion) | Optional kind: `dictamen` (sets doctrine), `ordinario` (answers a consultation), `circular`, `orden_de_servicio` or `resolucion`. |
| `number` | string | Optional number, e.g. `388/32` (a dictamen with its correlative) or `388` (every pronouncement numbered 388). Numbers repeat across years and kinds. (largo máx 30) |
| `year` | integer | Optional year it was issued. 0 searches every year. (default `0`, mín 0, máx 2100) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "registro de asistencia",
  "type": "dictamen"
}
```

#### `POST /cl/dt-cl/pronouncement/v1`

**Dirección del Trabajo Chile Pronouncement** · Dataset · 1 crédito · tool MCP `dt_cl_pronouncement` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one pronouncement of Chile's Dirección del Trabajo (a dictamen, ordinario, circular, orden de servicio or resolución) by its `id` from a search result (e.g. `129643`): its number and date, materias, summary, the labelled parts of its text, the DT's index of concordances and legal references, Croma's copy of every published file, and the full text. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `pronouncement_id` **(requerido)** | string | The pronouncement's `id` from a search result, e.g. `129643`. |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "pronouncement_id": "129643"
}
```

### Ley Chile (Biblioteca del Congreso Nacional)

Guía: https://docs.usecroma.com/guides/chile/leychile

#### `POST /cl/leychile/norms-search/v1`

**Ley Chile Norms Search** · Dataset · 1 crédito · tool MCP `leychile_norms_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search Chile's laws, codes, DFL, DL, autos acordados, treaties and supreme decrees from Ley Chile (Biblioteca del Congreso Nacional). Free text matches the name, number, title, common names, subjects and summary. Filter by `type`, `number`, `year`, the publication date (`from_date`/`to_date`), `status` (in force or repealed) and `modified_by` (the norms a given norm modified). Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words in Spanish matched against the norm's name, number, title, common names, subjects and summary, e.g. `protección de datos personales` or `código del trabajo`. Every word must appear; accents and plurals are folded. To search inside the text of the articles, use the articles search. (largo máx 300) |
| `type` | string (, ley, codigo, dfl, dl, auto_acordado, tratado, decreto) | Optional kind of norm: `ley`, `codigo`, `dfl` (decreto con fuerza de ley), `dl` (decreto ley), `auto_acordado`, `tratado` or `decreto` (decretos supremos). |
| `number` | string | Optional number of the norm as BCN lists it, e.g. `21450` for Ley 21.450. Dots and spaces are ignored. Add `type` to name one norm. (largo máx 30) |
| `year` | integer | Optional year the norm was published (or promulgated, for the few norms without a publication date). 0 searches every year. (default `0`, mín 0, máx 2100) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `status` | string (, in_force, repealed) | Optional status: `in_force` for norms not repealed, `repealed` for repealed (derogadas) ones. |
| `modified_by` | string | Optional `norm_id` of a modifying norm, e.g. `1219906`: only the norms whose version history lists it among the norms that modified them. (largo máx 20) |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "protección de datos personales",
  "type": "ley"
}
```

#### `POST /cl/leychile/norm/v1`

**Ley Chile Norm** · Dataset · 1 crédito · tool MCP `leychile_norm` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one Chilean norm from Ley Chile by its `norm_id` (e.g. `1176603`), its `official_url`, or its kind and number (`Ley 21450`, `DFL 1`): its identity, dates, status, summary, every version of its text with the norms that modified it, the norms it modified, Croma's copies of its PDF and XML, and its current text part by part (`offset`, `limit`; follow `next_offset` until `has_more` is false).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `norm_id` **(requerido)** | string | The norm's `norm_id` from a search result, e.g. `1176603`. Its `official_url`, or its kind and number (`Ley 21450`, `DFL 1`, `Decreto 100`), work too; a kind and number shared by several norms answers the most recent. (largo mín 1, largo máx 300) |
| `offset` | integer | Position of the first part of the text to return (0 is the heading). Pass the previous response's `next_offset` to read on. (default `0`, mín 0, máx 100000) |
| `limit` | integer | How many parts of the text (headings, articles, transitory provisions) to return (1-500). (default `100`, mín 1, máx 500) |

```json
{
  "norm_id": "Ley 21450"
}
```

#### `POST /cl/leychile/articles-search/v1`

**Ley Chile Articles Search** · Dataset · 1 crédito · tool MCP `leychile_articles_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search inside the current text of every Chilean norm Croma keeps from Ley Chile, article by article: free text over each part's text and heading, optionally within one norm (`norm_id`). Each result is one part (an article, a chapter, a transitory provision, an annex) with its norm, position and status.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words in Spanish matched against the text and heading of every article, e.g. `indemnización por años de servicio`. Every word must appear; accents and plurals are folded. (largo máx 300) |
| `norm_id` | string | Optional `norm_id`, e.g. `207436`: only the articles of that norm. (largo máx 20) |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "indemnización por años de servicio"
}
```

### Poder Judicial de Chile

Guía: https://docs.usecroma.com/guides/chile/pjud

#### `POST /cl/pjud/supreme-court-rulings-search/v1`

**Poder Judicial Corte Suprema Rulings Search** · Dataset · 1 crédito · tool MCP `pjud_supreme_court_rulings_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the rulings of Chile's Corte Suprema: about 310,000 since 2005. Free text matches the case number, case title, matters, descriptors and full text. Filter by `chamber`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words matched against the ruling's case number, case title, matters, descriptors and full text, e.g. `prescripción adquisitiva` or `despido injustificado`. Every word must appear; plural and singular match each other. (largo máx 300) |
| `case_number` | string | Optional case number (rol) with its year, as the court writes it, e.g. `13194-2026`, or with its letter prefix in a first-instance court, e.g. `C-4513-2026`. Dots and spaces are ignored. (largo máx 30) |
| `year` | integer | Optional year of the case (the year in its rol, which can be earlier than the ruling). 0 searches every year. (default `0`, mín 0, máx 2100) |
| `matter` | string | Optional matter, exactly as it appears in a result's `matters`, e.g. `PATERNIDAD, RECONOCIMIENTO DE` or `HURTO SIMPLE POR UN VALOR DE MEDIA A MENOS DE 4 UTM.`. (largo máx 200) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |
| `chamber` | string | Optional chamber (sala) of the Corte Suprema, as the court names it, e.g. `PRIMERA, CIVIL`, `SEGUNDA, PENAL`, `TERCERA, CONSTITUCIONAL`, `CUARTA, LABORAL`. (largo máx 80) |

```json
{
  "query": "propiedad industrial",
  "from_date": "2026-09-01"
}
```

#### `POST /cl/pjud/supreme-court-ruling/v1`

**Poder Judicial Corte Suprema Ruling** · Dataset · 1 crédito · tool MCP `pjud_supreme_court_ruling` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one ruling of the Corte Suprema by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `ruling_id` **(requerido)** | string | The ruling's `id` from a search result, e.g. `8283326`. |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "ruling_id": "8283326"
}
```

#### `POST /cl/pjud/appeals-court-rulings-search/v1`

**Poder Judicial Cortes de Apelaciones Rulings Search** · Dataset · 1 crédito · tool MCP `pjud_appeals_court_rulings_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the rulings of Chile's 17 Cortes de Apelaciones: about 2 million since 2000, filterable by court. Free text matches the case number, case title, matters, descriptors and full text. Filter by `court`, `chamber`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words matched against the ruling's case number, case title, matters, descriptors and full text, e.g. `prescripción adquisitiva` or `despido injustificado`. Every word must appear; plural and singular match each other. (largo máx 300) |
| `case_number` | string | Optional case number (rol) with its year, as the court writes it, e.g. `13194-2026`, or with its letter prefix in a first-instance court, e.g. `C-4513-2026`. Dots and spaces are ignored. (largo máx 30) |
| `year` | integer | Optional year of the case (the year in its rol, which can be earlier than the ruling). 0 searches every year. (default `0`, mín 0, máx 2100) |
| `matter` | string | Optional matter, exactly as it appears in a result's `matters`, e.g. `PATERNIDAD, RECONOCIMIENTO DE` or `HURTO SIMPLE POR UN VALOR DE MEDIA A MENOS DE 4 UTM.`. (largo máx 200) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |
| `court` | string | Optional Corte de Apelaciones, by its name, e.g. `C.A. de Valdivia` or just `Valdivia`; `Santiago`, `San Miguel`, `Concepción`, `Rancagua` and the other 13 work the same way. (largo máx 80) |
| `chamber` | string | Optional chamber (sala) of the Corte Suprema, as the court names it, e.g. `PRIMERA, CIVIL`, `SEGUNDA, PENAL`, `TERCERA, CONSTITUCIONAL`, `CUARTA, LABORAL`. (largo máx 80) |

```json
{
  "court": "Valdivia",
  "from_date": "2026-09-01"
}
```

#### `POST /cl/pjud/appeals-court-ruling/v1`

**Poder Judicial Cortes de Apelaciones Ruling** · Dataset · 1 crédito · tool MCP `pjud_appeals_court_ruling` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one ruling of the Cortes de Apelaciones by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `ruling_id` **(requerido)** | string | The ruling's `id` from a search result, e.g. `8283326`. |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "ruling_id": "62274427"
}
```

#### `POST /cl/pjud/civil-court-rulings-search/v1`

**Poder Judicial Civil Courts Rulings Search** · Dataset · 1 crédito · tool MCP `pjud_civil_court_rulings_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the rulings of Chile's first-instance civil courts: about 856,000. Free text matches the case number, case title, matters, descriptors and full text. Filter by `court`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words matched against the ruling's case number, case title, matters, descriptors and full text, e.g. `prescripción adquisitiva` or `despido injustificado`. Every word must appear; plural and singular match each other. (largo máx 300) |
| `case_number` | string | Optional case number (rol) with its year, as the court writes it, e.g. `13194-2026`, or with its letter prefix in a first-instance court, e.g. `C-4513-2026`. Dots and spaces are ignored. (largo máx 30) |
| `year` | integer | Optional year of the case (the year in its rol, which can be earlier than the ruling). 0 searches every year. (default `0`, mín 0, máx 2100) |
| `matter` | string | Optional matter, exactly as it appears in a result's `matters`, e.g. `PATERNIDAD, RECONOCIMIENTO DE` or `HURTO SIMPLE POR UN VALOR DE MEDIA A MENOS DE 4 UTM.`. (largo máx 200) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |
| `court` | string | Optional court, by its exact name as it appears in a result's `court`, e.g. `27º Juzgado Civil de Santiago`, `Juzgado de Garantía de Curicó`, `Juzgado de Letras del Trabajo de Rancagua`. (largo máx 120) |

```json
{
  "query": "arrendamiento",
  "year": 2025
}
```

#### `POST /cl/pjud/civil-court-ruling/v1`

**Poder Judicial Civil Courts Ruling** · Dataset · 1 crédito · tool MCP `pjud_civil_court_ruling` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one ruling of Chile's civil courts by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `ruling_id` **(requerido)** | string | The ruling's `id` from a search result, e.g. `8283326`. |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "ruling_id": "201410080"
}
```

#### `POST /cl/pjud/criminal-court-rulings-search/v1`

**Poder Judicial Criminal Courts Rulings Search** · Dataset · 1 crédito · tool MCP `pjud_criminal_court_rulings_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the rulings of Chile's first-instance criminal courts (juzgados de garantía and tribunales de juicio oral en lo penal): about 840,000. Free text matches the case number, case title, matters, descriptors and full text. Filter by `court`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words matched against the ruling's case number, case title, matters, descriptors and full text, e.g. `prescripción adquisitiva` or `despido injustificado`. Every word must appear; plural and singular match each other. (largo máx 300) |
| `case_number` | string | Optional case number (rol) with its year, as the court writes it, e.g. `13194-2026`, or with its letter prefix in a first-instance court, e.g. `C-4513-2026`. Dots and spaces are ignored. (largo máx 30) |
| `year` | integer | Optional year of the case (the year in its rol, which can be earlier than the ruling). 0 searches every year. (default `0`, mín 0, máx 2100) |
| `matter` | string | Optional matter, exactly as it appears in a result's `matters`, e.g. `PATERNIDAD, RECONOCIMIENTO DE` or `HURTO SIMPLE POR UN VALOR DE MEDIA A MENOS DE 4 UTM.`. (largo máx 200) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |
| `court` | string | Optional court, by its exact name as it appears in a result's `court`, e.g. `27º Juzgado Civil de Santiago`, `Juzgado de Garantía de Curicó`, `Juzgado de Letras del Trabajo de Rancagua`. (largo máx 120) |

```json
{
  "query": "receptación",
  "year": 2025
}
```

#### `POST /cl/pjud/criminal-court-ruling/v1`

**Poder Judicial Criminal Courts Ruling** · Dataset · 1 crédito · tool MCP `pjud_criminal_court_ruling` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one ruling of Chile's criminal courts by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `ruling_id` **(requerido)** | string | The ruling's `id` from a search result, e.g. `8283326`. |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "ruling_id": "141941478"
}
```

#### `POST /cl/pjud/family-court-rulings-search/v1`

**Poder Judicial Family Courts Rulings Search** · Dataset · 1 crédito · tool MCP `pjud_family_court_rulings_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the rulings of Chile's family courts: about 373,000, most of them from 2022 to 2025 and most anonymized. Free text matches the case number, case title, matters, descriptors and full text. Filter by `court`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words matched against the ruling's case number, case title, matters, descriptors and full text, e.g. `prescripción adquisitiva` or `despido injustificado`. Every word must appear; plural and singular match each other. (largo máx 300) |
| `case_number` | string | Optional case number (rol) with its year, as the court writes it, e.g. `13194-2026`, or with its letter prefix in a first-instance court, e.g. `C-4513-2026`. Dots and spaces are ignored. (largo máx 30) |
| `year` | integer | Optional year of the case (the year in its rol, which can be earlier than the ruling). 0 searches every year. (default `0`, mín 0, máx 2100) |
| `matter` | string | Optional matter, exactly as it appears in a result's `matters`, e.g. `PATERNIDAD, RECONOCIMIENTO DE` or `HURTO SIMPLE POR UN VALOR DE MEDIA A MENOS DE 4 UTM.`. (largo máx 200) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |
| `court` | string | Optional court, by its exact name as it appears in a result's `court`, e.g. `27º Juzgado Civil de Santiago`, `Juzgado de Garantía de Curicó`, `Juzgado de Letras del Trabajo de Rancagua`. (largo máx 120) |

```json
{
  "query": "divorcio",
  "year": 2024
}
```

#### `POST /cl/pjud/family-court-ruling/v1`

**Poder Judicial Family Courts Ruling** · Dataset · 1 crédito · tool MCP `pjud_family_court_ruling` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one ruling of Chile's family courts by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `ruling_id` **(requerido)** | string | The ruling's `id` from a search result, e.g. `8283326`. |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "ruling_id": "222163881"
}
```

#### `POST /cl/pjud/labor-court-rulings-search/v1`

**Poder Judicial Labor Courts Rulings Search** · Dataset · 1 crédito · tool MCP `pjud_labor_court_rulings_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the rulings of Chile's first-instance labor courts: about 236,000. Free text matches the case number, case title, matters, descriptors and full text. Filter by `court`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words matched against the ruling's case number, case title, matters, descriptors and full text, e.g. `prescripción adquisitiva` or `despido injustificado`. Every word must appear; plural and singular match each other. (largo máx 300) |
| `case_number` | string | Optional case number (rol) with its year, as the court writes it, e.g. `13194-2026`, or with its letter prefix in a first-instance court, e.g. `C-4513-2026`. Dots and spaces are ignored. (largo máx 30) |
| `year` | integer | Optional year of the case (the year in its rol, which can be earlier than the ruling). 0 searches every year. (default `0`, mín 0, máx 2100) |
| `matter` | string | Optional matter, exactly as it appears in a result's `matters`, e.g. `PATERNIDAD, RECONOCIMIENTO DE` or `HURTO SIMPLE POR UN VALOR DE MEDIA A MENOS DE 4 UTM.`. (largo máx 200) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |
| `court` | string | Optional court, by its exact name as it appears in a result's `court`, e.g. `27º Juzgado Civil de Santiago`, `Juzgado de Garantía de Curicó`, `Juzgado de Letras del Trabajo de Rancagua`. (largo máx 120) |

```json
{
  "query": "despido injustificado",
  "year": 2025
}
```

#### `POST /cl/pjud/labor-court-ruling/v1`

**Poder Judicial Labor Courts Ruling** · Dataset · 1 crédito · tool MCP `pjud_labor_court_ruling` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one ruling of Chile's labor courts by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `ruling_id` **(requerido)** | string | The ruling's `id` from a search result, e.g. `8283326`. |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "ruling_id": "21936194"
}
```

#### `POST /cl/pjud/labor-collection-court-rulings-search/v1`

**Poder Judicial Labor Collection Courts Rulings Search** · Dataset · 1 crédito · tool MCP `pjud_labor_collection_court_rulings_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the rulings of Chile's labor and social-security collection courts (juzgados de cobranza laboral y previsional): about 26,000. Free text matches the case number, case title, matters, descriptors and full text. Filter by `court`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words matched against the ruling's case number, case title, matters, descriptors and full text, e.g. `prescripción adquisitiva` or `despido injustificado`. Every word must appear; plural and singular match each other. (largo máx 300) |
| `case_number` | string | Optional case number (rol) with its year, as the court writes it, e.g. `13194-2026`, or with its letter prefix in a first-instance court, e.g. `C-4513-2026`. Dots and spaces are ignored. (largo máx 30) |
| `year` | integer | Optional year of the case (the year in its rol, which can be earlier than the ruling). 0 searches every year. (default `0`, mín 0, máx 2100) |
| `matter` | string | Optional matter, exactly as it appears in a result's `matters`, e.g. `PATERNIDAD, RECONOCIMIENTO DE` or `HURTO SIMPLE POR UN VALOR DE MEDIA A MENOS DE 4 UTM.`. (largo máx 200) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |
| `court` | string | Optional court, by its exact name as it appears in a result's `court`, e.g. `27º Juzgado Civil de Santiago`, `Juzgado de Garantía de Curicó`, `Juzgado de Letras del Trabajo de Rancagua`. (largo máx 120) |

```json
{
  "query": "cotizaciones",
  "year": 2025
}
```

#### `POST /cl/pjud/labor-collection-court-ruling/v1`

**Poder Judicial Labor Collection Courts Ruling** · Dataset · 1 crédito · tool MCP `pjud_labor_collection_court_ruling` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one ruling of Chile's labor collection courts by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `ruling_id` **(requerido)** | string | The ruling's `id` from a search result, e.g. `8283326`. |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "ruling_id": "75417002"
}
```

### Red Movilidad

Guía: https://docs.usecroma.com/guides/chile/red-movilidad

#### `POST /cl/red-movilidad/stops-search/v1`

**Red Movilidad Stops Search** · Dataset · 1 crédito · tool MCP `red_movilidad_stops_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the stops and stations of Santiago's public transport network (Red buses, Metro, EFE trains) by name or by the code on the stop's sign (`PC1`), by the route that serves them (`506`, `L1`), or near a point (latitude, longitude and radius in metres, nearest first). Each stop carries its location, accessibility, its platforms and every route that stops there. Schedule data refreshed with each release.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words in the stop's or station's name, or the code on its sign, e.g. `Manuel Montt`, `Baquedano`, `PC1`. (largo máx 200) |
| `route` | string | Optional route: the code printed on the bus or the line, e.g. `506`, `210e`, `L1`. A code covers both directions. (largo máx 40) |
| `kind` | string (, station, stop) | Optional kind: `station` (a Metro or train station, which holds platforms) or `stop` (a street stop, or a platform inside a station). Empty returns both. |
| `latitude` | number null | Optional latitude in decimal degrees, e.g. `-33.4372`. With `longitude`, returns only what is within `radius_m` of that point, nearest first. (mín -34.5, máx -33) |
| `longitude` | number null | Optional longitude in decimal degrees, e.g. `-70.6344`. With `latitude`, returns only what is within `radius_m` of that point, nearest first. (mín -71.2, máx -70.2) |
| `radius_m` | integer | Radius in metres around `latitude` and `longitude` (50-5000). Default `500`. (default `500`, mín 50, máx 5000) |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-100). (default `20`, mín 1, máx 100) |

```json
{
  "query": "Manuel Montt"
}
```

#### `POST /cl/red-movilidad/stop/v1`

**Red Movilidad Stop** · Dataset · 1 crédito · tool MCP `red_movilidad_stop` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

One stop or station of Santiago's public transport network by its `stop_id` (for a street stop, the code on its sign): name, location, accessibility, platforms and every route that stops there, plus the station a platform belongs to.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `stop_id` **(requerido)** | string | The stop's or station's `stop_id`, as the stop search returns it. For a street stop it is the code on its sign, e.g. `PC1`. A station covers every platform inside it. |

```json
{
  "stop_id": "PC1"
}
```

#### `POST /cl/red-movilidad/stop-departures/v1`

**Red Movilidad Stop Departures** · Dataset · 1 crédito · tool MCP `red_movilidad_stop_departures` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

The scheduled departures from a stop or station of Santiago's public transport network, for today or any date, from now or a given time, across every route or one (`506`, `L1`): time, route, where it is headed and minutes from now. Saturdays, Sundays and public holidays follow their own timetable, and trips past midnight are included. The buses run by frequency, so their times say how often a bus passes, not the exact minute; Metro and trains carry fixed times. For buses already on their way, use stop-arrivals.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `stop_id` **(requerido)** | string | The stop's or station's `stop_id`, as the stop search returns it. For a street stop it is the code on its sign, e.g. `PC1`. A station covers every platform inside it. |
| `date` | string | Optional day, `yyyy-mm-dd`, in Santiago. Empty is today. Saturdays, Sundays and public holidays follow their own timetable. |
| `from_time` | string | Optional time of day, `HH:MM` in 24-hour Santiago time, e.g. `07:30`. Empty is now for today and the start of the day for any other date. |
| `route` | string | Optional route: the code printed on the bus or the line, e.g. `506`, `210e`, `L1`. A code covers both directions. (largo máx 40) |
| `limit` | integer | How many to return (1-200). Default `20`. (default `20`, mín 1, máx 200) |

```json
{
  "stop_id": "PC1"
}
```

#### `POST /cl/red-movilidad/routes-search/v1`

**Red Movilidad Routes Search** · Dataset · 1 crédito · tool MCP `red_movilidad_routes_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the routes of Santiago's public transport network by code (`506`, `210e`, `L1`) or name, by system (`bus`, `metro`, `tren`), or by a stop they serve. Each route carries its colour, number of stops, trips a week, first and last departures, its timetables and how often it runs in each window of the day.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional route code or words in its name, e.g. `506`, `L1`, `Peñalolén`. (largo máx 200) |
| `system` | string (, bus, metro, tren) | Optional part of the network: `bus` (the Red buses), `metro` (Metro de Santiago) or `tren` (EFE trains to Nos and Rancagua). Empty returns every system. |
| `stop_id` | string | Optional `stop_id` of a stop or station, as the stop search returns it. A station covers every platform inside it. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-100). (default `20`, mín 1, máx 100) |

```json
{
  "query": "506"
}
```

#### `POST /cl/red-movilidad/route/v1`

**Red Movilidad Route** · Dataset · 1 crédito · tool MCP `red_movilidad_route` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

One route of Santiago's public transport network by its `route_id`: its timetables, how often it runs, first and last departures, and every sequence of stops it runs in order (one per direction), with each stop's location and scheduled minutes from the start. With `include_geometry`, each sequence carries its path as a GeoJSON LineString for a map.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `route_id` **(requerido)** | string | The route's `route_id`, as the route search returns it, e.g. `506` or `L1`. One id covers both directions. |
| `include_geometry` | boolean | When true, each pattern carries its path as a GeoJSON `LineString`, ready to draw on a map. Default `false`. (default `False`) |

```json
{
  "route_id": "506"
}
```

#### `POST /cl/red-movilidad/stop-arrivals/v1`

**Red Movilidad Live Arrivals** · Live · 10 créditos · tool MCP `red_movilidad_stop_arrivals` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

The Red buses on their way to a street stop in Santiago, live: route, where each bus is headed, the wait as Red tells it, minutes away, metres left to the stop and the bus's plate, plus the state of every route at the stop (no buses, not running, stop closed). A Metro or train station answers from the timetable. Pair it with stop-departures for the rest of the day.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `stop_id` **(requerido)** | string | The stop's or station's `stop_id`, as the stop search returns it. For a street stop it is the code on its sign, e.g. `PC1`. A station covers every platform inside it. |
| `route` | string | Optional route: the code printed on the bus or the line, e.g. `506`, `210e`, `L1`. A code covers both directions. (largo máx 40) |
| `limit` | integer | How many to return (1-200). Default `20`. (default `20`, mín 1, máx 200) |

```json
{
  "stop_id": "PC1"
}
```

### SII Mapas

Guía: https://docs.usecroma.com/guides/chile/sii-mapas

#### `POST /cl/sii-mapas/property/v1`

**SII Property by Rol** · Lookup · 10 créditos · tool MCP `sii_mapas_property` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one Chilean property's public record from SII's property map by its rol (`comuna`, `block` = manzana, `lot` = predio): the avalúo fiscal for the current half-year (total, afecto and exento, in pesos), address, destino, land and built surface, latitude and longitude, the valuation period and process, and the homogeneous area the land is valued in. `comuna` is SII's own code (Santiago `13101`, Providencia `15103`, not INE's) or the comuna's name. The first ask of a rol reads SII; later asks within 30 days answer from Croma's stored answer (`served_from`). An unknown rol returns `found: false`.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `comuna` **(requerido)** | string | The comuna, as SII's own comuna code (e.g. `13101` Santiago, `15103` Providencia; not INE's code) or its name (`Providencia`). Case and accents are ignored in a name. (largo mín 2, largo máx 60) |
| `block` **(requerido)** | integer | The rol's first number, the manzana (block), e.g. `18` in rol `18-1`. (mín 1, máx 99999) |
| `lot` **(requerido)** | integer | The rol's second number, the predio (lot), e.g. `1` in rol `18-1`. (mín 1, máx 99999) |

```json
{
  "comuna": "13101",
  "block": 18,
  "lot": 1
}
```

### Servicio de Impuestos Internos (SII)

Guía: https://docs.usecroma.com/guides/chile/sii

#### `POST /cl/sii/oficios-search/v1`

**SII Oficios Search** · Dataset · 1 crédito · tool MCP `sii_oficios_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the oficios (administrative rulings, jurisprudencia administrativa) of Chile's Servicio de Impuestos Internos from 1994 on: the answers SII gives to taxpayers' questions on income tax (`renta`), VAT (`iva`) and every other norm (`otras`). Free text matches the norms cited, SII's summary and the full text. Filter by `subject`, `number`, `year` and the oficio's date (`from_date`/`to_date`). Each result carries Croma's copy of the oficio's documents and the links to them on SII's own site. Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional search terms matched against the summary, the cited norms and the full text. (largo máx 300) |
| `subject` | string (any, renta, iva, otras) | The tax the oficio answers about: `renta` (income tax), `iva` (VAT, ventas y servicios), `otras` (every other norm), or `any`. (default `any`) |
| `number` | string | Optional document number, e.g. `2815`. Dots and leading zeros are ignored. Numbers restart every year, so combine it with `year`. (largo máx 20) |
| `year` | integer | Optional year the document belongs to. 0 searches every year. (default `0`, mín 0, máx 2100) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "incobrables",
  "subject": "renta",
  "year": 2026
}
```

#### `POST /cl/sii/oficio/v1`

**SII Oficio** · Dataset · 1 crédito · tool MCP `sii_oficio` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one oficio of Chile's Servicio de Impuestos Internos by its `id` from a search result (e.g. `3109`): its full text, number, date, tax, the norms it interprets, SII's summary, Croma's copy of its documents and the links to them on SII's own site. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `oficio_id` **(requerido)** | string | The oficio's `id` from a search result, e.g. `3109` or `renta-2015-ja3298`. (largo mín 1, largo máx 120) |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "oficio_id": "3109"
}
```

#### `POST /cl/sii/circulars-search/v1`

**SII Circulars Search** · Dataset · 1 crédito · tool MCP `sii_circulars_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the circulares of Chile's Servicio de Impuestos Internos from 1975 on: its instructions on how the tax laws apply, from the monthly tables of readjustments and the Unidad de Fomento to the rules implementing each tax reform. Free text matches the title, SII's summary and the full text. Filter by `number`, `year` and the circular's date (`from_date`/`to_date`). Each result carries Croma's copy of the circular's documents. Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional search terms matched against the summary, the cited norms and the full text. (largo máx 300) |
| `number` | string | Optional document number, e.g. `2815`. Dots and leading zeros are ignored. Numbers restart every year, so combine it with `year`. (largo máx 20) |
| `year` | integer | Optional year the document belongs to. 0 searches every year. (default `0`, mín 0, máx 2100) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "unidad de fomento",
  "year": 2026
}
```

#### `POST /cl/sii/circular/v1`

**SII Circular** · Dataset · 1 crédito · tool MCP `sii_circular` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one circular of Chile's Servicio de Impuestos Internos by its `id` (its year and number, e.g. `2026-41`): its full text, title, date, SII's summary, the issuing office, Croma's copy of its documents and the links to them on SII's own site. The text comes back a character range at a time (`offset`, `limit`).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `circular_id` **(requerido)** | string | The circular's `id` from a search result: its year and number, e.g. `2026-41`. (largo mín 1, largo máx 40) |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "circular_id": "2026-41"
}
```

#### `POST /cl/sii/resolutions-search/v1`

**SII Resolutions Search** · Dataset · 1 crédito · tool MCP `sii_resolutions_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the resoluciones of Chile's Servicio de Impuestos Internos from 1975 on, mostly resoluciones exentas that set procedures, forms, deadlines and electronic-invoicing rules. Free text matches the title, SII's summary and the full text. Filter by `number`, `year` and the resolution's date (`from_date`/`to_date`). Each result carries Croma's copy of the resolution's documents. Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional search terms matched against the summary, the cited norms and the full text. (largo máx 300) |
| `number` | string | Optional document number, e.g. `2815`. Dots and leading zeros are ignored. Numbers restart every year, so combine it with `year`. (largo máx 20) |
| `year` | integer | Optional year the document belongs to. 0 searches every year. (default `0`, mín 0, máx 2100) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "factura electrónica",
  "year": 2026
}
```

#### `POST /cl/sii/resolution/v1`

**SII Resolution** · Dataset · 1 crédito · tool MCP `sii_resolution` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one resolución of Chile's Servicio de Impuestos Internos by its `id` (its year and number, e.g. `2026-148`): its full text, title, date, SII's summary, the issuing office, Croma's copy of its documents and the links to them on SII's own site. The text comes back a character range at a time (`offset`, `limit`).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `resolution_id` **(requerido)** | string | The resolution's `id` from a search result: its year and number, e.g. `2026-148`. (largo mín 1, largo máx 40) |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "resolution_id": "2026-148"
}
```

#### `POST /cl/sii/rulings-search/v1`

**SII Court Rulings Search** · Dataset · 1 crédito · tool MCP `sii_rulings_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search SII's compilation of court rulings on tax matters, about 3,600 since 2008: the Corte Suprema, the Cortes de Apelaciones, the Tribunales Tributarios y Aduaneros, the Tribunal Constitucional and others. Free text matches the case number, the parties, SII's headnote and extract and the ruling's text. Filter by `court`, `registration_number` (rol or RIT), `year` and the ruling's date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional search terms matched against the summary, the cited norms and the full text. (largo máx 300) |
| `court` | string | Optional court as `court` names it, e.g. `Corte Suprema`, `Corte de Apelaciones de Santiago`, `Primer Tribunal Tributario y Aduanero`, matched from the start. Case and accents are ignored. (largo máx 160) |
| `registration_number` | string | Optional case number (ROL or RIT) as the court gives it, e.g. `5501-12` or `GR-15-00002-2017`. Spaces and punctuation are ignored. (largo máx 60) |
| `year` | integer | Optional year the document belongs to. 0 searches every year. (default `0`, mín 0, máx 2100) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "prescripción",
  "court": "Corte Suprema"
}
```

#### `POST /cl/sii/ruling/v1`

**SII Court Ruling** · Dataset · 1 crédito · tool MCP `sii_ruling` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one court ruling from SII's compilation by its `id` from a search result (e.g. `3638`): the ruling's text as SII publishes it, the court, case number, date, parties, SII's headnote and extract, the norms and articles it applies, and Croma's copy of the text. The text comes back a character range at a time (`offset`, `limit`).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `ruling_id` **(requerido)** | string | The ruling's `id` from a search result, e.g. `3638`. |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "ruling_id": "3638"
}
```

### Superintendencia de Seguridad Social (Chile)

Guía: https://docs.usecroma.com/guides/chile/suseso

#### `POST /cl/suseso/dictamenes-search/v1`

**SUSESO Dictámenes Search** · Dataset · 1 crédito · tool MCP `suseso_dictamenes_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the dictámenes of Chile's Superintendencia de Seguridad Social (SUSESO): about 16,100 social security rulings since 1971 on medical leave, work accidents (Ley 16.744), family allowance, compensation funds and welfare services. Free text matches the number, recipient, summary, topics, descriptors, legal sources and full text. Filter by `number`, `year`, the issue date (`from_date`/`to_date`), `topic` and `related_to` (the dictámenes SUSESO relates to a given one). Each result carries its topics, related dictámenes and circulars, attached files and links to its page at SUSESO and Croma's copy of it. Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words matched against the dictamen's number, recipient, summary, topics, descriptors, legal sources and full text, e.g. `licencia médica rechazo` or `crédito social`. Every word must appear; plural and singular match each other. (largo máx 300) |
| `number` | string | Optional dictamen number as SUSESO publishes it, with its year, e.g. `150250-2026` or `O-01-S-04558-2026`. Case and spaces are ignored. (largo máx 40) |
| `year` | integer | Optional year of the dictamen. 0 searches every year. (default `0`, mín 0, máx 2100) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `topic` | string | Optional topic, exactly as it appears in a result's `topics`, e.g. `Licencias médicas`, `Seguro laboral (Ley 16.744)`, `Asignación familiar`, `Créditos sociales`. (largo máx 200) |
| `related_to` | string | Optional dictamen `id`, e.g. `758965`: only the dictámenes SUSESO lists as related to it. (largo máx 20) |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "licencia médica",
  "topic": "Licencias médicas"
}
```

#### `POST /cl/suseso/dictamen/v1`

**SUSESO Dictamen** · Dataset · 1 crédito · tool MCP `suseso_dictamen` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one dictamen of Chile's Superintendencia de Seguridad Social (SUSESO) by its `id` from a search result (e.g. `758965`), its `official_url`, or its number (`O-01-S-00582-2025`): its full text, recipient, summary, topics, descriptors, legal sources, related dictámenes and circulars, attached files and Croma's copy of its page. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `dictamen_id` **(requerido)** | string | The dictamen's `id` from a search result, e.g. `758965`. Its `official_url`, or its number as SUSESO publishes it (`O-01-S-00582-2025`, `150250-2026`), work too. (largo mín 1, largo máx 300) |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "dictamen_id": "758965"
}
```

### Tribunal Constitucional (Chile)

Guía: https://docs.usecroma.com/guides/chile/tribunal-constitucional

#### `POST /cl/tc-cl/rulings-search/v1`

**Tribunal Constitucional Chile Rulings Search** · Dataset · 1 crédito · tool MCP `tc_cl_rulings_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the sentencias of Chile's Tribunal Constitucional: about 13,000 cases since 1981, one result per case (rol). Free text matches the rol, caption, requesters, pending proceeding, challenged laws, constitutional articles, keywords, justices, doctrine and the sentence's text. Filter by `rol`, `procedure` (e.g. `INA`, `CPR`), `outcome` (e.g. `Acoge`, `Rechaza`) and the sentence date (`from_date`/`to_date`). Each result carries the challenged provisions, the votes and their authors, every ficha with all its fields, and every document with Croma's copy of its PDF. Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words matched against the rol, the case caption, the requesters, the pending proceeding, the challenged laws, the constitutional articles, the keywords, the justices, the doctrine and the sentence's text, e.g. `debido proceso` or `Código del Trabajo 472`. Every word must appear. (largo máx 300) |
| `rol` | string | Optional rol of the case, e.g. `16770`, `16.770-25` or `16770-2025-INA`: only its number counts. (largo máx 30) |
| `procedure` | string | Optional procedure code, e.g. `INA` (inaplicabilidad, art. 93 N° 6), `INC` (inconstitucionalidad), `CPR` (control preventivo), `CAA` (auto acordado), `CPT`, `CDS`. Case-insensitive. (largo máx 10) |
| `outcome` | string | Optional outcome as the Tribunal records it, e.g. `Acoge`, `Rechaza`, `Acoge parcialmente`, `Empate`, `Inadmisible`. Accents and case are ignored. (largo máx 60) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "debido proceso",
  "procedure": "INA"
}
```

#### `POST /cl/tc-cl/ruling/v1`

**Tribunal Constitucional Chile Ruling** · Dataset · 1 crédito · tool MCP `tc_cl_ruling` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one case of Chile's Tribunal Constitucional by its `rol` (e.g. `16770`, or `16.770-25-INA`): its procedure, sentence date, outcome, requesters, challenged provisions, constitutional articles, the justices of each vote with their authors, doctrine, every ficha with all its fields, every document with Croma's copy of its PDF, and the sentence's text. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `rol` **(requerido)** | string | The case's `rol` from a search result, e.g. `16770`. `16.770-25` or `16770-2025-INA` work too: only the number counts. (largo mín 1, largo máx 30) |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "rol": "16770"
}
```

### Tribunales Tributarios y Aduaneros (Chile)

Guía: https://docs.usecroma.com/guides/chile/tta

#### `POST /cl/tta/rulings-search/v1`

**TTA Rulings Search** · Dataset · 1 crédito · tool MCP `tta_rulings_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the sentencias of Chile's Tribunales Tributarios y Aduaneros: about 15,000 first-instance final judgments since 2010 in tax (SII) and customs (SNA) cases. Free text matches the caption, the case's RUC and RIT, the court, the procedure, the subject, the court's extract and the sentencia's text. Filter by `case_ruc`, `registration_number` (the RIT), `court_id`, `agency` (`sii` or `sna`), `jurisprudence_only` and the sentence date (`from_date`/`to_date`). Each result carries Croma's copy of the signed PDF. Served by Croma (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words matched against the caption, the case's RUC and RIT, the court, the procedure, the subject, the court's extract and the sentencia's text, e.g. `crédito fiscal IVA` or `avalúo`. Every word must appear. (largo máx 300) |
| `case_ruc` | string | Optional RUC of the case (rol único de causa), e.g. `13-9-0000546-0`. Case and spaces are ignored. (largo máx 30) |
| `registration_number` | string | Optional RIT of the case (rol interno del tribunal), e.g. `GR-14-00071-2013`. Case and spaces are ignored. (largo máx 30) |
| `court_id` | integer | Optional court, by its number: 1 Arica y Parinacota, 2 Tarapacá, 3 Antofagasta, 4 Atacama, 6 Coquimbo, 14 Valparaíso, 15 to 18 the first to fourth of the Región Metropolitana, 19 O'Higgins, 7 Maule, 10 Ñuble y Biobío, 8 Araucanía, 11 Los Ríos, 12 Los Lagos, 13 Aysén, 9 Magallanes. 0 searches every court. (default `0`, mín 0, máx 99) |
| `agency` | string (, sii, sna) | Optional office whose act is challenged: `sii` (Servicio de Impuestos Internos, tax cases) or `sna` (Servicio Nacional de Aduanas, customs cases). |
| `jurisprudence_only` | boolean | When true, only the sentencias the TTA publishes in its jurisprudence collection (about three in four). (default `False`) |
| `from_date` | string | Optional date filter in yyyy-mm-dd format. |
| `to_date` | string | Optional date filter in yyyy-mm-dd format. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "crédito fiscal",
  "agency": "sii"
}
```

#### `POST /cl/tta/ruling/v1`

**TTA Ruling** · Dataset · 1 crédito · tool MCP `tta_ruling` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Retrieve one sentencia of Chile's Tribunales Tributarios y Aduaneros by its `id` from a search result: the case's RUC and RIT, caption, court, office, procedure, subject, dates, the court's extract, whether it is published as jurisprudence, Croma's copy of the signed PDF, and the sentencia's text. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `id` **(requerido)** | string | The sentencia's `id` from a search result, 32 hexadecimal characters, e.g. `ff8080813ecc6f1d013ed1f2633c13b7`. |
| `offset` | integer | First character of the range to return. Pass the previous response's `next_offset` to continue reading. (default `0`, mín 0, máx 10000000) |
| `limit` | integer | Maximum characters to return (1000-1000000). (default `200000`, mín 1000, máx 1000000) |

```json
{
  "id": "ff8080813ecc6f1d013ed1f2633c13b7"
}
```

## Global

### Croma

Guía: https://docs.usecroma.com/guides/global/web-search

#### `POST /global/web-search/v1`

**Web Search** · Live · 10 créditos · tool MCP `web_search` · límite plan gratis: 100 requests / 1h, within 100 requests / 24h

AI-powered web search. Returns structured results with URLs, titles, authors, dates, highlights, and relevance scores.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` **(requerido)** | string | Natural-language search query. (largo mín 3, largo máx 300) |
| `limit` | integer | Number of results to return. (default `10`, mín 1, máx 25) |

```json
{
  "query": "croma api colombia"
}
```

#### `POST /global/extract/markdown/v1`

**Extract Markdown** · Live · 10 créditos · tool MCP `extract_markdown` · límite plan gratis: 60 requests / 1h, within 100 requests / 24h

Turn any public web page into clean Markdown. `scope` keeps either the article body or the whole page, and `include_metadata` adds the page's title, author, published date and image. Handles pages that render themselves in the browser at `effort: max`.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `url` **(requerido)** | string | Public http or https URL of the page to read. Loopback and private addresses are not accepted. (largo máx 2000) |
| `scope` | string (main, full) | `main` keeps the article body and drops navigation and boilerplate; `full` keeps the whole page. (default `main`) |
| `effort` | string (min, standard, max) | Effort to spend on the page: `min` is fastest and may serve a recent copy, `standard` is the balanced default, `max` always reads the page live and handles pages that render themselves in the browser. (default `standard`) |
| `include_metadata` | boolean | Include the page's title, author, published date and image in the response. (default `False`) |

```json
{
  "url": "https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=304"
}
```

#### `POST /global/extract/json/v1`

**Extract JSON** · Live · 10 créditos · tool MCP `extract_json` · límite plan gratis: 60 requests / 1h, within 100 requests / 24h

Pull structured data off any public web page. You supply a JSON Schema describing the object you want and the fields are located on the page and returned under `result`, already typed.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `url` **(requerido)** | string | Public http or https URL of the page to read. Loopback and private addresses are not accepted. (largo máx 2000) |
| `json_schema` **(requerido)** | object | JSON Schema for the object to return. Field names and nesting are yours; describe each field so it can be located on the page. |
| `effort` | string (min, standard, max) | Effort to spend on the page: `min` is fastest and may serve a recent copy, `standard` is the balanced default, `max` always reads the page live and handles pages that render themselves in the browser. (default `standard`) |

```json
{
  "url": "https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=304",
  "json_schema": {
    "type": "object",
    "required": [
      "title"
    ],
    "properties": {
      "title": {
        "type": "string",
        "description": "Nombre de la norma."
      },
      "issued_on": {
        "type": "string",
        "description": "Fecha de expedición."
      }
    }
  }
}
```

#### `POST /global/generate/json/v1`

**Generate JSON** · Live · 10 créditos · tool MCP `generate_json` · límite plan gratis: 60 requests / 1h, within 100 requests / 24h

Read a public web page and return a new object built from it, following your `instructions` and your JSON Schema. Unlike `extract-json`, the fields need not appear on the page: summarize, classify, translate or reshape what is there.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `url` **(requerido)** | string | Public http or https URL of the page to read. Loopback and private addresses are not accepted. (largo máx 2000) |
| `instructions` **(requerido)** | string | What to do with the page: summarize, classify, translate, reformat. Write it as you would brief an analyst. (largo mín 3, largo máx 20000) |
| `json_schema` **(requerido)** | object | JSON Schema for the object to return. Field names and nesting are yours; describe each field so it can be located on the page. |
| `effort` | string (min, standard, max) | Effort to spend on the page: `min` is fastest and may serve a recent copy, `standard` is the balanced default, `max` always reads the page live and handles pages that render themselves in the browser. (default `standard`) |

```json
{
  "url": "https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=304",
  "instructions": "Resume la norma en dos frases y clasifica su materia principal.",
  "json_schema": {
    "type": "object",
    "required": [
      "summary",
      "subject"
    ],
    "properties": {
      "summary": {
        "type": "string"
      },
      "subject": {
        "type": "string"
      }
    }
  }
}
```

#### `POST /global/research/v1`

**Research** · Live · 10 créditos · tool MCP `research` · límite plan gratis: 10 requests / 1h, within 100 requests / 24h

Answer an open question from live sources. Returns a written report in Markdown with numbered citations plus the list of sources behind it. Typically takes a few seconds; it is a research pass, not a lookup, so verify anything you act on against the primary source.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` **(requerido)** | string | The question to research, in plain language. (largo mín 10, largo máx 2000) |

```json
{
  "query": "¿Qué cambios trajo la Ley 2195 de 2022 en materia de responsabilidad de personas jurídicas en Colombia?"
}
```

### GLEIF (LEI)

Guía: https://docs.usecroma.com/guides/global/gleif

#### `POST /global/gleif/entities-search/v1`

**GLEIF Entities Search** · Dataset · 1 crédito · tool MCP `gleif_entities_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search every Legal Entity Identifier record in the world, about 3.4 million, by name (legal, trading, previous and transliterated names). Filter by legal-address country, legal jurisdiction (e.g. `US-DE`), business register and the number the entity is registered under there (a Delaware file number, a Sunbiz document number, a NIT), category and entity or registration status. By legal name, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date three times a day.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Palabras a buscar en los nombres (opcional). (largo máx 200) |
| `country` | string | País de dos letras de la dirección legal, p. ej. `US`, `CO`, `KY` (opcional). |
| `jurisdiction` | string | Jurisdicción legal: un país (`GB`) o una subdivisión (`US-DE`) (opcional). |
| `registration_authority` | string | Registro mercantil por su código GLEIF, p. ej. `RA000602` (Delaware) o `RA000603` (Florida) (opcional). |
| `registered_as` | string | Número de la entidad en su registro: un file number de Delaware, un document number de Sunbiz, un NIT (opcional). (largo máx 100) |
| `category` | string (, GENERAL, FUND, BRANCH, SOLE_PROPRIETOR, RESIDENT_GOVERNMENT_ENTITY, INTERNATIONAL_ORGANIZATION) | Categoría de la entidad (opcional). |
| `entity_status` | string (, ACTIVE, INACTIVE) | Estado de la entidad: `ACTIVE` o `INACTIVE` (opcional). |
| `registration_status` | string (, ISSUED, LAPSED, RETIRED, DUPLICATE, ANNULLED, MERGED, PENDING_TRANSFER, PENDING_ARCHIVAL) | Estado del registro LEI, p. ej. `ISSUED` o `LAPSED` (opcional). |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Resultados por página (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "query": "bancolombia"
}
```

#### `POST /global/gleif/entity/v1`

**GLEIF Entity** · Dataset · 1 crédito · tool MCP `gleif_entity` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Resolve one Legal Entity Identifier and return the whole record with its ownership: the direct and ultimate parents that consolidate it, its fund manager, umbrella fund or head office, why it reports no parent when it does not, and up to 100 entities that report it as their parent. `found: false` when no record carries that LEI. Served by Croma (`as_of` says how current the data is), brought up to date three times a day.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `lei` **(requerido)** | string | LEI de 20 caracteres, p. ej. `5493001KJTIIGC8Y1R12`. |

```json
{
  "lei": "HWUPKR0MPOU8FGXBT394"
}
```

#### `POST /global/gleif/relationships-search/v1`

**GLEIF Relationships Search** · Dataset · 1 crédito · tool MCP `gleif_relationships_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Page through the parent relationships reported to GLEIF by child, by parent or by type: every subsidiary, fund or branch that reports an entity as its parent, or every parent an entity reports. Current relationships only unless asked. By child LEI, pages of up to 50. Served by Croma, brought up to date three times a day.

| Parámetro | Tipo | Descripción |
| - | - | - |
| `child_lei` | string | LEI de 20 caracteres (opcional). |
| `parent_lei` | string | LEI de 20 caracteres (opcional). |
| `relationship_type` | string (, IS_DIRECTLY_CONSOLIDATED_BY, IS_ULTIMATELY_CONSOLIDATED_BY, IS_INTERNATIONAL_BRANCH_OF, IS_FUND-MANAGED_BY, IS_SUBFUND_OF, IS_FEEDER_TO) | Tipo de relación, p. ej. `IS_DIRECTLY_CONSOLIDATED_BY` (opcional). |
| `include_inactive` | boolean | `true` para incluir también las relaciones que GLEIF retiró (opcional). (default `False`) |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Resultados por página (1-50). (default `20`, mín 1, máx 50) |

```json
{
  "parent_lei": "HWUPKR0MPOU8FGXBT394"
}
```

### World Bank

Guía: https://docs.usecroma.com/guides/global/world-bank

#### `POST /global/world-bank/indicators-search/v1`

**World Bank Indicators Search** · Dataset · 1 crédito · tool MCP `world_bank_indicators_search` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Search the World Bank's World Development Indicators catalog, about 1,500 indicators, by words in the name or definition and by `topic` (`poverty`, `education`, `health`, `social_protection_labor`, `financial_sector`, `economy`...). Each result carries the indicator code to pass to `world-bank-indicator-values`, its name, unit, topics, definition and the organization that produces the data. Served by Croma from its copy (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `query` | string | Optional words to find in the indicator's name or definition, e.g. `gini`, `unemployment youth`. Every word must appear. (largo máx 200) |
| `topic` | string (, agriculture, aid_effectiveness, climate_change, economy, education, energy_mining, environment, external_debt, financial_sector, gender, health, infrastructure, millennium_development_goals, poverty, private_sector, public_sector, science_technology, social_development, social_protection_labor, trade, urban_development) | Optional topic the World Bank files the indicator under, e.g. `poverty`, `education`, `social_protection_labor`. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-200). (default `50`, mín 1, máx 200) |

```json
{
  "query": "gini",
  "topic": "poverty"
}
```

#### `POST /global/world-bank/indicator-values/v1`

**World Bank Indicator Values** · Dataset · 1 crédito · tool MCP `world_bank_indicator_values` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Read World Development Indicators values for the 42 economies of Latin America and the Caribbean, 1960 to the latest year, by `indicator_code` (e.g. `SI.POV.GINI`, `SL.UEM.TOTL.ZS`, `NY.GDP.PCAP.CD`; find codes with `world-bank-indicators-search`), `country_code` (ISO3, e.g. `COL`) and `year` or `year_from`/`year_to`. One row per country, indicator and year with a value, with its unit. Served by Croma from its copy (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `indicator_code` | string | Optional indicator code, as the indicators search returns it, e.g. `SI.POV.GINI` (Gini index), `SL.UEM.TOTL.ZS` (unemployment). |
| `country_code` | string | Optional three-letter ISO 3166-1 country code, e.g. `COL`, `BRA`, `MEX`. |
| `year` | integer | Optional single year, e.g. `2024`. 0 means every year. (default `0`, mín 0, máx 2100) |
| `year_from` | integer | Optional first year of a range, e.g. `2015`. 0 means no lower bound. (default `0`, mín 0, máx 2100) |
| `year_to` | integer | Optional last year of a range, e.g. `2024`. 0 means no upper bound. (default `0`, mín 0, máx 2100) |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-200). (default `50`, mín 1, máx 200) |

```json
{
  "indicator_code": "SI.POV.GINI",
  "country_code": "COL",
  "year_from": 2015
}
```

#### `POST /global/world-bank/poverty/v1`

**World Bank Poverty and Inequality** · Dataset · 1 crédito · tool MCP `world_bank_poverty` · 🔔 monitoreable · límite plan gratis: 100 requests / 24h

Poverty and inequality estimates from the World Bank's Poverty and Inequality Platform, country by year: the share of people below $3.00, $4.20 and $8.30 a day (2021 PPP), the poverty gap at each line, the Gini index, mean and median welfare, deciles, and the household survey behind each estimate. Filter by `country_code` (ISO3), `year` or `year_from`/`year_to`, `reporting_level` (`national`, `urban`, `rural`) and `welfare_type` (`income`, `consumption`). Served by Croma from its copy (`as_of` says how current the data is).

| Parámetro | Tipo | Descripción |
| - | - | - |
| `country_code` | string | Optional three-letter ISO 3166-1 country code, e.g. `COL`, `BRA`, `MEX`. |
| `year` | integer | Optional single year, e.g. `2024`. 0 means every year. (default `0`, mín 0, máx 2100) |
| `year_from` | integer | Optional first year of a range, e.g. `2015`. 0 means no lower bound. (default `0`, mín 0, máx 2100) |
| `year_to` | integer | Optional last year of a range, e.g. `2024`. 0 means no upper bound. (default `0`, mín 0, máx 2100) |
| `reporting_level` | string (, national, urban, rural) | Optional coverage of the estimate: `national`, `urban` or `rural`. Some countries are covered by urban surveys only (Argentina), so leaving it empty returns every level. |
| `welfare_type` | string (, income, consumption) | Optional welfare measure the survey records: `income` (most of Latin America) or `consumption`. |
| `page` | integer | 1-based page number for paginated results. (default `1`, mín 1, máx 1000) |
| `per_page` | integer | Results per page (1-200). (default `50`, mín 1, máx 200) |

```json
{
  "country_code": "COL",
  "year_from": 2015
}
```
