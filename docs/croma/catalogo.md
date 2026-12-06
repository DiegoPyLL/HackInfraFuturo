# Catálogo completo de Croma

Generado desde `https://api.croma.run/catalog` (versión 1.0.0, estado `operational`) el 2026-12-05.
**470 endpoints** en **158 fuentes** de 12 países o ámbitos. Las descripciones están en inglés, tal como las publica Croma.

- **Herramienta MCP**: nombre de la tool en `https://api.croma.run/mcp` (el id del endpoint con `_`).
- **Modo**: `Dataset` responde desde la copia de Croma (1 crédito, milisegundos, trae `as_of`); `Live` consulta la fuente en el momento (10 créditos); `Lookup` lee un registro por clave y guarda la respuesta (10 créditos).
- 🔔 = se puede monitorear (`monitorable: true`). ⚠️ = deprecado.
- Para regenerarlo: `curl -s https://api.croma.run/catalog` (público, sin llave).

## Resumen por país

| País | Endpoints | Fuentes | Dataset | Live | Lookup |
| - | - | - | - | - | - |
| [Chile](#chile) | 48 | 11 | 46 | 1 | 1 |
| [Global](#global) | 11 | 3 | 6 | 5 | 0 |
| [Colombia](#colombia) | 253 | 77 | 155 | 84 | 14 |
| [Perú](#perú) | 19 | 11 | 6 | 13 | 0 |
| [México](#méxico) | 31 | 18 | 6 | 25 | 0 |
| [Brasil](#brasil) | 15 | 9 | 11 | 4 | 0 |
| [Estados Unidos](#estados-unidos) | 61 | 17 | 59 | 2 | 0 |
| [El Salvador](#el-salvador) | 18 | 6 | 16 | 1 | 1 |
| [Bolivia](#bolivia) | 4 | 2 | 4 | 0 | 0 |
| [Japón](#japón) | 4 | 2 | 4 | 0 | 0 |
| [Guatemala](#guatemala) | 5 | 1 | 5 | 0 | 0 |
| [Venezuela](#venezuela) | 1 | 1 | 0 | 1 | 0 |

## Chile

### CMF

Guía: https://docs.usecroma.com/guides/chile/cmf

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/cl/cmf/regulations-search/v1` 🔔 | `cmf_regulations_search` | Dataset · 1 crédito | — | Search Chile's financial regulation: the CMF's Normas de Carácter General, Circulares and Oficios Circulares since 1979 for every market, and the SBIF's banking circulars from 1956 to 2019. Free text in Spanish matches the title, the SBIF's label and the issuing resolution. Filter by `collection`, `type`, `number`, `year`, `market`, the issue date (`from_date`/`to_date`) and `related_to` (every norm that amends or repeals a given one, or that it amends or repeals). Each result carries its original documents. Served by Croma (`as_of` says how current the data is). |
| `/cl/cmf/regulation/v1` 🔔 | `cmf_regulation` | Dataset · 1 crédito | `regulation_id` | Retrieve one Chilean financial norm by its `id` from a search result (e.g. `ncg-577-2026`, `sbif-17825`): its title, kind, number and date, the markets it applies to, its resolution, the norms it amends or repeals and those that amend or repeal it, its attachments and its original document. |
| `/cl/cmf/opinions-search/v1` 🔔 | `cmf_opinions_search` | Dataset · 1 crédito | — | Search the rulings (dictámenes) Chile's Comisión para el Mercado Financiero has issued since 2011 in answer to consultations. Free text in Spanish matches the CMF's summary of the question and the answer. Filter by `effects` (`particulares` or `generales`), `letter_number`, `year` and the issue date (`from_date`/`to_date`). Each result carries the letter itself. Served by Croma (`as_of` says how current the data is). |
| `/cl/cmf/opinion/v1` 🔔 | `cmf_opinion` | Dataset · 1 crédito | `opinion_id` | Retrieve one ruling (dictamen) of Chile's Comisión para el Mercado Financiero by its `id` (its document number, e.g. `2025120910460`): the letter's number and dates, its effects, the CMF's summary and the letter itself. |
| `/cl/cmf/sanctions-search/v1` 🔔 | `cmf_sanctions_search` | Dataset · 1 crédito | — | Search the sanction resolutions Chile's Comisión para el Mercado Financiero (and the Superintendencia de Valores y Seguros before it) has published since 2002. Free text in Spanish matches what the resolution does and the party it names, so a company's or a person's name finds its sanctions. Filter by `kind` (`sanction`, `appeal`, `other`), `resolution_number`, `year` and the issue date (`from_date`/`to_date`). Each result carries the resolution itself. Served by Croma (`as_of` says how current the data is). |
| `/cl/cmf/sanction/v1` 🔔 | `cmf_sanction` | Dataset · 1 crédito | `sanction_id` | Retrieve one sanction resolution of Chile's Comisión para el Mercado Financiero by its `id` (its document number, e.g. `2026090593551`): its number and date, what it does and the party it names, and the resolution itself. |

### Contraloría General de la República (Chile)

Guía: https://docs.usecroma.com/guides/chile/contraloria

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/cl/contraloria-cl/dictamenes-search/v1` 🔔 | `contraloria_cl_dictamenes_search` | Dataset · 1 crédito | — | Search the dictámenes of Chile's Contraloría General de la República: about 158,000 administrative-law opinions since 1949. Free text matches the number, subject, descriptors, legal sources and full text. Filter by `number`, `year`, the issue date (`from_date`/`to_date`), `criterion` (sets or applies jurisprudence), `status` (e.g. `reconsidered`) and `references` (the dictámenes that act on a given one). Each result carries its status flags, the earlier dictámenes it acts on and links to its page and PDF at the Contraloría. Served by Croma (`as_of` says how current the data is). |
| `/cl/contraloria-cl/dictamen/v1` 🔔 | `contraloria_cl_dictamen` | Dataset · 1 crédito | `dictamen_id` | Retrieve one dictamen of Chile's Contraloría General de la República by its `id` from a search result (e.g. `E152884N21`), its `official_url`, or its number and year (`E152884/2021`): its full text, subject, descriptors, legal sources, criterion, status flags, the earlier dictámenes it acts on and the later ones that act on it. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### Dirección del Trabajo (Chile)

Guía: https://docs.usecroma.com/guides/chile/direccion-del-trabajo

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/cl/dt-cl/pronouncements-search/v1` 🔔 | `dt_cl_pronouncements_search` | Dataset · 1 crédito | — | Search the administrative labour-law doctrine of Chile's Dirección del Trabajo: about 5,000 dictámenes since 1990, 7,900 ordinarios, and its circulares, órdenes de servicio and resoluciones. Free text in Spanish matches the title, the materias, the summary, the descriptors and the full text. Filter by `type`, `number` (e.g. `388/32`, or `388` for every pronouncement with that number), `year` and the issue date (`from_date`/`to_date`). Each result carries its labelled parts (legal sources, concordances), the DT's index of concordances and legal references, and Croma's copy of every published file. Served by Croma (`as_of` says how current the data is). |
| `/cl/dt-cl/pronouncement/v1` 🔔 | `dt_cl_pronouncement` | Dataset · 1 crédito | `pronouncement_id` | Retrieve one pronouncement of Chile's Dirección del Trabajo (a dictamen, ordinario, circular, orden de servicio or resolución) by its `id` from a search result (e.g. `129643`): its number and date, materias, summary, the labelled parts of its text, the DT's index of concordances and legal references, Croma's copy of every published file, and the full text. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### Ley Chile (Biblioteca del Congreso Nacional)

Guía: https://docs.usecroma.com/guides/chile/leychile

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/cl/leychile/norms-search/v1` 🔔 | `leychile_norms_search` | Dataset · 1 crédito | — | Search Chile's laws, codes, DFL, DL, autos acordados, treaties and supreme decrees from Ley Chile (Biblioteca del Congreso Nacional). Free text matches the name, number, title, common names, subjects and summary. Filter by `type`, `number`, `year`, the publication date (`from_date`/`to_date`), `status` (in force or repealed) and `modified_by` (the norms a given norm modified). Served by Croma (`as_of` says how current the data is). |
| `/cl/leychile/norm/v1` 🔔 | `leychile_norm` | Dataset · 1 crédito | `norm_id` | Retrieve one Chilean norm from Ley Chile by its `norm_id` (e.g. `1176603`), its `official_url`, or its kind and number (`Ley 21450`, `DFL 1`): its identity, dates, status, summary, every version of its text with the norms that modified it, the norms it modified, Croma's copies of its PDF and XML, and its current text part by part (`offset`, `limit`; follow `next_offset` until `has_more` is false). |
| `/cl/leychile/articles-search/v1` 🔔 | `leychile_articles_search` | Dataset · 1 crédito | — | Search inside the current text of every Chilean norm Croma keeps from Ley Chile, article by article: free text over each part's text and heading, optionally within one norm (`norm_id`). Each result is one part (an article, a chapter, a transitory provision, an annex) with its norm, position and status. |

### Poder Judicial de Chile

Guía: https://docs.usecroma.com/guides/chile/pjud

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/cl/pjud/supreme-court-rulings-search/v1` 🔔 | `pjud_supreme_court_rulings_search` | Dataset · 1 crédito | — | Search the rulings of Chile's Corte Suprema: about 310,000 since 2005. Free text matches the case number, case title, matters, descriptors and full text. Filter by `chamber`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is). |
| `/cl/pjud/supreme-court-ruling/v1` 🔔 | `pjud_supreme_court_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one ruling of the Corte Suprema by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |
| `/cl/pjud/appeals-court-rulings-search/v1` 🔔 | `pjud_appeals_court_rulings_search` | Dataset · 1 crédito | — | Search the rulings of Chile's 17 Cortes de Apelaciones: about 2 million since 2000, filterable by court. Free text matches the case number, case title, matters, descriptors and full text. Filter by `court`, `chamber`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is). |
| `/cl/pjud/appeals-court-ruling/v1` 🔔 | `pjud_appeals_court_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one ruling of the Cortes de Apelaciones by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |
| `/cl/pjud/civil-court-rulings-search/v1` 🔔 | `pjud_civil_court_rulings_search` | Dataset · 1 crédito | — | Search the rulings of Chile's first-instance civil courts: about 856,000. Free text matches the case number, case title, matters, descriptors and full text. Filter by `court`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is). |
| `/cl/pjud/civil-court-ruling/v1` 🔔 | `pjud_civil_court_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one ruling of Chile's civil courts by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |
| `/cl/pjud/criminal-court-rulings-search/v1` 🔔 | `pjud_criminal_court_rulings_search` | Dataset · 1 crédito | — | Search the rulings of Chile's first-instance criminal courts (juzgados de garantía and tribunales de juicio oral en lo penal): about 840,000. Free text matches the case number, case title, matters, descriptors and full text. Filter by `court`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is). |
| `/cl/pjud/criminal-court-ruling/v1` 🔔 | `pjud_criminal_court_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one ruling of Chile's criminal courts by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |
| `/cl/pjud/family-court-rulings-search/v1` 🔔 | `pjud_family_court_rulings_search` | Dataset · 1 crédito | — | Search the rulings of Chile's family courts: about 373,000, most of them from 2022 to 2025 and most anonymized. Free text matches the case number, case title, matters, descriptors and full text. Filter by `court`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is). |
| `/cl/pjud/family-court-ruling/v1` 🔔 | `pjud_family_court_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one ruling of Chile's family courts by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |
| `/cl/pjud/labor-court-rulings-search/v1` 🔔 | `pjud_labor_court_rulings_search` | Dataset · 1 crédito | — | Search the rulings of Chile's first-instance labor courts: about 236,000. Free text matches the case number, case title, matters, descriptors and full text. Filter by `court`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is). |
| `/cl/pjud/labor-court-ruling/v1` 🔔 | `pjud_labor_court_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one ruling of Chile's labor courts by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |
| `/cl/pjud/labor-collection-court-rulings-search/v1` 🔔 | `pjud_labor_collection_court_rulings_search` | Dataset · 1 crédito | — | Search the rulings of Chile's labor and social-security collection courts (juzgados de cobranza laboral y previsional): about 26,000. Free text matches the case number, case title, matters, descriptors and full text. Filter by `court`, `case_number` (rol), `year`, `matter` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is). |
| `/cl/pjud/labor-collection-court-ruling/v1` 🔔 | `pjud_labor_collection_court_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one ruling of Chile's labor collection courts by its `id` from a search result: its full text (anonymized where the court anonymizes it), case number, court, parties line, matters, judges, outcome, descriptors and cited provisions, and Croma's copy of its anonymized PDF where there is one. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### Red Movilidad

Guía: https://docs.usecroma.com/guides/chile/red-movilidad

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/cl/red-movilidad/stops-search/v1` 🔔 | `red_movilidad_stops_search` | Dataset · 1 crédito | — | Search the stops and stations of Santiago's public transport network (Red buses, Metro, EFE trains) by name or by the code on the stop's sign (`PC1`), by the route that serves them (`506`, `L1`), or near a point (latitude, longitude and radius in metres, nearest first). Each stop carries its location, accessibility, its platforms and every route that stops there. Schedule data refreshed with each release. |
| `/cl/red-movilidad/stop/v1` 🔔 | `red_movilidad_stop` | Dataset · 1 crédito | `stop_id` | One stop or station of Santiago's public transport network by its `stop_id` (for a street stop, the code on its sign): name, location, accessibility, platforms and every route that stops there, plus the station a platform belongs to. |
| `/cl/red-movilidad/stop-departures/v1` 🔔 | `red_movilidad_stop_departures` | Dataset · 1 crédito | `stop_id` | The scheduled departures from a stop or station of Santiago's public transport network, for today or any date, from now or a given time, across every route or one (`506`, `L1`): time, route, where it is headed and minutes from now. Saturdays, Sundays and public holidays follow their own timetable, and trips past midnight are included. The buses run by frequency, so their times say how often a bus passes, not the exact minute; Metro and trains carry fixed times. For buses already on their way, use stop-arrivals. |
| `/cl/red-movilidad/routes-search/v1` 🔔 | `red_movilidad_routes_search` | Dataset · 1 crédito | — | Search the routes of Santiago's public transport network by code (`506`, `210e`, `L1`) or name, by system (`bus`, `metro`, `tren`), or by a stop they serve. Each route carries its colour, number of stops, trips a week, first and last departures, its timetables and how often it runs in each window of the day. |
| `/cl/red-movilidad/route/v1` 🔔 | `red_movilidad_route` | Dataset · 1 crédito | `route_id` | One route of Santiago's public transport network by its `route_id`: its timetables, how often it runs, first and last departures, and every sequence of stops it runs in order (one per direction), with each stop's location and scheduled minutes from the start. With `include_geometry`, each sequence carries its path as a GeoJSON LineString for a map. |
| `/cl/red-movilidad/stop-arrivals/v1` 🔔 | `red_movilidad_stop_arrivals` | Live · 10 créditos | `stop_id` | The Red buses on their way to a street stop in Santiago, live: route, where each bus is headed, the wait as Red tells it, minutes away, metres left to the stop and the bus's plate, plus the state of every route at the stop (no buses, not running, stop closed). A Metro or train station answers from the timetable. Pair it with stop-departures for the rest of the day. |

### SII Mapas

Guía: https://docs.usecroma.com/guides/chile/sii-mapas

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/cl/sii-mapas/property/v1` 🔔 | `sii_mapas_property` | Lookup · 10 créditos | `comuna`, `block`, `lot` | Retrieve one Chilean property's public record from SII's property map by its rol (`comuna`, `block` = manzana, `lot` = predio): the avalúo fiscal for the current half-year (total, afecto and exento, in pesos), address, destino, land and built surface, latitude and longitude, the valuation period and process, and the homogeneous area the land is valued in. `comuna` is SII's own code (Santiago `13101`, Providencia `15103`, not INE's) or the comuna's name. The first ask of a rol reads SII; later asks within 30 days answer from Croma's stored answer (`served_from`). An unknown rol returns `found: false`. |

### Servicio de Impuestos Internos (SII)

Guía: https://docs.usecroma.com/guides/chile/sii

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/cl/sii/oficios-search/v1` 🔔 | `sii_oficios_search` | Dataset · 1 crédito | — | Search the oficios (administrative rulings, jurisprudencia administrativa) of Chile's Servicio de Impuestos Internos from 1994 on: the answers SII gives to taxpayers' questions on income tax (`renta`), VAT (`iva`) and every other norm (`otras`). Free text matches the norms cited, SII's summary and the full text. Filter by `subject`, `number`, `year` and the oficio's date (`from_date`/`to_date`). Each result carries Croma's copy of the oficio's documents and the links to them on SII's own site. Served by Croma (`as_of` says how current the data is). |
| `/cl/sii/oficio/v1` 🔔 | `sii_oficio` | Dataset · 1 crédito | `oficio_id` | Retrieve one oficio of Chile's Servicio de Impuestos Internos by its `id` from a search result (e.g. `3109`): its full text, number, date, tax, the norms it interprets, SII's summary, Croma's copy of its documents and the links to them on SII's own site. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |
| `/cl/sii/circulars-search/v1` 🔔 | `sii_circulars_search` | Dataset · 1 crédito | — | Search the circulares of Chile's Servicio de Impuestos Internos from 1975 on: its instructions on how the tax laws apply, from the monthly tables of readjustments and the Unidad de Fomento to the rules implementing each tax reform. Free text matches the title, SII's summary and the full text. Filter by `number`, `year` and the circular's date (`from_date`/`to_date`). Each result carries Croma's copy of the circular's documents. Served by Croma (`as_of` says how current the data is). |
| `/cl/sii/circular/v1` 🔔 | `sii_circular` | Dataset · 1 crédito | `circular_id` | Retrieve one circular of Chile's Servicio de Impuestos Internos by its `id` (its year and number, e.g. `2026-41`): its full text, title, date, SII's summary, the issuing office, Croma's copy of its documents and the links to them on SII's own site. The text comes back a character range at a time (`offset`, `limit`). |
| `/cl/sii/resolutions-search/v1` 🔔 | `sii_resolutions_search` | Dataset · 1 crédito | — | Search the resoluciones of Chile's Servicio de Impuestos Internos from 1975 on, mostly resoluciones exentas that set procedures, forms, deadlines and electronic-invoicing rules. Free text matches the title, SII's summary and the full text. Filter by `number`, `year` and the resolution's date (`from_date`/`to_date`). Each result carries Croma's copy of the resolution's documents. Served by Croma (`as_of` says how current the data is). |
| `/cl/sii/resolution/v1` 🔔 | `sii_resolution` | Dataset · 1 crédito | `resolution_id` | Retrieve one resolución of Chile's Servicio de Impuestos Internos by its `id` (its year and number, e.g. `2026-148`): its full text, title, date, SII's summary, the issuing office, Croma's copy of its documents and the links to them on SII's own site. The text comes back a character range at a time (`offset`, `limit`). |
| `/cl/sii/rulings-search/v1` 🔔 | `sii_rulings_search` | Dataset · 1 crédito | — | Search SII's compilation of court rulings on tax matters, about 3,600 since 2008: the Corte Suprema, the Cortes de Apelaciones, the Tribunales Tributarios y Aduaneros, the Tribunal Constitucional and others. Free text matches the case number, the parties, SII's headnote and extract and the ruling's text. Filter by `court`, `registration_number` (rol or RIT), `year` and the ruling's date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is). |
| `/cl/sii/ruling/v1` 🔔 | `sii_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one court ruling from SII's compilation by its `id` from a search result (e.g. `3638`): the ruling's text as SII publishes it, the court, case number, date, parties, SII's headnote and extract, the norms and articles it applies, and Croma's copy of the text. The text comes back a character range at a time (`offset`, `limit`). |

### Superintendencia de Seguridad Social (Chile)

Guía: https://docs.usecroma.com/guides/chile/suseso

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/cl/suseso/dictamenes-search/v1` 🔔 | `suseso_dictamenes_search` | Dataset · 1 crédito | — | Search the dictámenes of Chile's Superintendencia de Seguridad Social (SUSESO): about 16,100 social security rulings since 1971 on medical leave, work accidents (Ley 16.744), family allowance, compensation funds and welfare services. Free text matches the number, recipient, summary, topics, descriptors, legal sources and full text. Filter by `number`, `year`, the issue date (`from_date`/`to_date`), `topic` and `related_to` (the dictámenes SUSESO relates to a given one). Each result carries its topics, related dictámenes and circulars, attached files and links to its page at SUSESO and Croma's copy of it. Served by Croma (`as_of` says how current the data is). |
| `/cl/suseso/dictamen/v1` 🔔 | `suseso_dictamen` | Dataset · 1 crédito | `dictamen_id` | Retrieve one dictamen of Chile's Superintendencia de Seguridad Social (SUSESO) by its `id` from a search result (e.g. `758965`), its `official_url`, or its number (`O-01-S-00582-2025`): its full text, recipient, summary, topics, descriptors, legal sources, related dictámenes and circulars, attached files and Croma's copy of its page. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### Tribunal Constitucional (Chile)

Guía: https://docs.usecroma.com/guides/chile/tribunal-constitucional

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/cl/tc-cl/rulings-search/v1` 🔔 | `tc_cl_rulings_search` | Dataset · 1 crédito | — | Search the sentencias of Chile's Tribunal Constitucional: about 13,000 cases since 1981, one result per case (rol). Free text matches the rol, caption, requesters, pending proceeding, challenged laws, constitutional articles, keywords, justices, doctrine and the sentence's text. Filter by `rol`, `procedure` (e.g. `INA`, `CPR`), `outcome` (e.g. `Acoge`, `Rechaza`) and the sentence date (`from_date`/`to_date`). Each result carries the challenged provisions, the votes and their authors, every ficha with all its fields, and every document with Croma's copy of its PDF. Served by Croma (`as_of` says how current the data is). |
| `/cl/tc-cl/ruling/v1` 🔔 | `tc_cl_ruling` | Dataset · 1 crédito | `rol` | Retrieve one case of Chile's Tribunal Constitucional by its `rol` (e.g. `16770`, or `16.770-25-INA`): its procedure, sentence date, outcome, requesters, challenged provisions, constitutional articles, the justices of each vote with their authors, doctrine, every ficha with all its fields, every document with Croma's copy of its PDF, and the sentence's text. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### Tribunales Tributarios y Aduaneros (Chile)

Guía: https://docs.usecroma.com/guides/chile/tta

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/cl/tta/rulings-search/v1` 🔔 | `tta_rulings_search` | Dataset · 1 crédito | — | Search the sentencias of Chile's Tribunales Tributarios y Aduaneros: about 15,000 first-instance final judgments since 2010 in tax (SII) and customs (SNA) cases. Free text matches the caption, the case's RUC and RIT, the court, the procedure, the subject, the court's extract and the sentencia's text. Filter by `case_ruc`, `registration_number` (the RIT), `court_id`, `agency` (`sii` or `sna`), `jurisprudence_only` and the sentence date (`from_date`/`to_date`). Each result carries Croma's copy of the signed PDF. Served by Croma (`as_of` says how current the data is). |
| `/cl/tta/ruling/v1` 🔔 | `tta_ruling` | Dataset · 1 crédito | `id` | Retrieve one sentencia of Chile's Tribunales Tributarios y Aduaneros by its `id` from a search result: the case's RUC and RIT, caption, court, office, procedure, subject, dates, the court's extract, whether it is published as jurisprudence, Croma's copy of the signed PDF, and the sentencia's text. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

## Global

### Croma

Guía: https://docs.usecroma.com/guides/global/web-search

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/global/web-search/v1`  | `web_search` | Live · 10 créditos | `query` | AI-powered web search. Returns structured results with URLs, titles, authors, dates, highlights, and relevance scores. |
| `/global/extract/markdown/v1`  | `extract_markdown` | Live · 10 créditos | `url` | Turn any public web page into clean Markdown. `scope` keeps either the article body or the whole page, and `include_metadata` adds the page's title, author, published date and image. Handles pages that render themselves in the browser at `effort: max`. |
| `/global/extract/json/v1`  | `extract_json` | Live · 10 créditos | `url`, `json_schema` | Pull structured data off any public web page. You supply a JSON Schema describing the object you want and the fields are located on the page and returned under `result`, already typed. |
| `/global/generate/json/v1`  | `generate_json` | Live · 10 créditos | `url`, `instructions`, `json_schema` | Read a public web page and return a new object built from it, following your `instructions` and your JSON Schema. Unlike `extract-json`, the fields need not appear on the page: summarize, classify, translate or reshape what is there. |
| `/global/research/v1`  | `research` | Live · 10 créditos | `query` | Answer an open question from live sources. Returns a written report in Markdown with numbered citations plus the list of sources behind it. Typically takes a few seconds; it is a research pass, not a lookup, so verify anything you act on against the primary source. |

### GLEIF (LEI)

Guía: https://docs.usecroma.com/guides/global/gleif

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/global/gleif/entities-search/v1` 🔔 | `gleif_entities_search` | Dataset · 1 crédito | — | Search every Legal Entity Identifier record in the world, about 3.4 million, by name (legal, trading, previous and transliterated names). Filter by legal-address country, legal jurisdiction (e.g. `US-DE`), business register and the number the entity is registered under there (a Delaware file number, a Sunbiz document number, a NIT), category and entity or registration status. By legal name, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date three times a day. |
| `/global/gleif/entity/v1` 🔔 | `gleif_entity` | Dataset · 1 crédito | `lei` | Resolve one Legal Entity Identifier and return the whole record with its ownership: the direct and ultimate parents that consolidate it, its fund manager, umbrella fund or head office, why it reports no parent when it does not, and up to 100 entities that report it as their parent. `found: false` when no record carries that LEI. Served by Croma (`as_of` says how current the data is), brought up to date three times a day. |
| `/global/gleif/relationships-search/v1` 🔔 | `gleif_relationships_search` | Dataset · 1 crédito | — | Page through the parent relationships reported to GLEIF by child, by parent or by type: every subsidiary, fund or branch that reports an entity as its parent, or every parent an entity reports. Current relationships only unless asked. By child LEI, pages of up to 50. Served by Croma, brought up to date three times a day. |

### World Bank

Guía: https://docs.usecroma.com/guides/global/world-bank

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/global/world-bank/indicators-search/v1` 🔔 | `world_bank_indicators_search` | Dataset · 1 crédito | — | Search the World Bank's World Development Indicators catalog, about 1,500 indicators, by words in the name or definition and by `topic` (`poverty`, `education`, `health`, `social_protection_labor`, `financial_sector`, `economy`...). Each result carries the indicator code to pass to `world-bank-indicator-values`, its name, unit, topics, definition and the organization that produces the data. Served by Croma from its copy (`as_of` says how current the data is). |
| `/global/world-bank/indicator-values/v1` 🔔 | `world_bank_indicator_values` | Dataset · 1 crédito | — | Read World Development Indicators values for the 42 economies of Latin America and the Caribbean, 1960 to the latest year, by `indicator_code` (e.g. `SI.POV.GINI`, `SL.UEM.TOTL.ZS`, `NY.GDP.PCAP.CD`; find codes with `world-bank-indicators-search`), `country_code` (ISO3, e.g. `COL`) and `year` or `year_from`/`year_to`. One row per country, indicator and year with a value, with its unit. Served by Croma from its copy (`as_of` says how current the data is). |
| `/global/world-bank/poverty/v1` 🔔 | `world_bank_poverty` | Dataset · 1 crédito | — | Poverty and inequality estimates from the World Bank's Poverty and Inequality Platform, country by year: the share of people below $3.00, $4.20 and $8.30 a day (2021 PPP), the poverty gap at each line, the Gini index, mean and median welfare, deciles, and the household survey behind each estimate. Filter by `country_code` (ISO3), `year` or `year_from`/`year_to`, `reporting_level` (`national`, `urban`, `rural`) and `welfare_type` (`income`, `consumption`). Served by Croma from its copy (`as_of` says how current the data is). |

## Colombia

### ADRES

Guía: https://docs.usecroma.com/guides/colombia/adres

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/adres/affiliation-status/v1` 🔔 | `adres_affiliation_status` | Live · 10 créditos | `document_number` | Look up a person's affiliation to the Colombian health system (BDUA): the entities (EPS) they are or were affiliated to, the régimen (contributivo/subsidiado), affiliation dates, and affiliate type. `document_type` defaults to `CC`. Returns `found: false` when the document is not registered in BDUA. |
| `/co/adres/uninsured-accident-debts/v1` 🔔 | `adres_uninsured_accident_debts` | Live · 10 créditos | `document_number` | What a person or company owes ADRES for the victims of an accident their vehicle had without SOAT, by cédula or NIT (`document_number`, 5-12 digits, no leading zero). Returns `total_owed` in COP and every claim: plate, accident and payment dates, amounts and collection status. `found: false` means no debt. For health-system affiliation use `adres_affiliation_status` instead. |

### Agencia Nacional de Minería (ANM)

Guía: https://docs.usecroma.com/guides/colombia/anm

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/anm/notices-search/v1` 🔔 | `anm_notices_search` | Dataset · 1 crédito | — | Search every notice the Agencia Nacional de Minería (Colombia) has published since May 2020 to notify decisions on mining titles and applications: estados, avisos, edictos and notices of general character. Filter by `title_number` (the placa, exact match), `office` (regional office), `type`, `year` and the publication date (`from_date`/`to_date`); free text matches the whole text of every notice, the best match first, and a result need not contain every word; each result carries the passages that answer the search, verbatim, in `matches`. The ANM issues many near-identical decisions, so combine the words with every filter the request gives: when it names a city or regional office, a year or a period, a kind of notice or a placa, pass it as `office`, `year`, `from_date`/`to_date`, `type` or `title_number` along with `query`; that is what puts the right notice first. To list every notice of a placa, filter by `title_number` and leave `query` empty (newest first). Each result lists every placa the notice covers and carries `document_url` (Croma's copy of the notice's document: the link to give a reader) and `text_url` (its whole text as one file). Answer and cite from `matches`; to read on, call `anm_notice` with the result's `id` and the match's `start` as `offset`: the text comes in the response, so nothing has to be downloaded. Each result and each match also carries `viewer_url`: it opens the notice in Croma Viewer, in the reader's browser, on the cited passage, highlighted. When you quote a match, link its `viewer_url`; to cite several passages of the same notice in one link, take one `viewer_url` and add `&cite=<start>-<end>` for each further passage (up to 12). Served by Croma (`as_of` says how current the data is). |
| `/co/anm/notice/v1` 🔔 | `anm_notice` | Dataset · 1 crédito | `notice_id` | Retrieve one notice of the Agencia Nacional de Minería (Colombia) by its `id` from a search result (e.g. `GGDN-2026-P-0378.pdf`) or its `document_url`: everything the search returns plus the notice's whole text in the response, so nothing has to be downloaded. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. `document_url` is Croma's copy of the notice's document, the link to give a reader; `text_url` is the whole text as one file. `viewer_url` opens the notice in Croma Viewer, in the reader's browser; add `&cite=<start>-<end>` once per passage (the `start` and `end` of a match) to open it with those passages highlighted. Find a `notice_id` with `anm_notices_search`. Served by Croma (`as_of` says how current the data is). |

### Banco de la República

Guía: https://docs.usecroma.com/guides/colombia/banrep

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/banrep/series-search/v1` 🔔 | `banrep_series_search` | Dataset · 1 crédito | — | Search the catalog of statistical series the Banco de la República, Colombia's central bank, publishes: about 850 series covering the TRM exchange rate, the monetary policy rate, IBR, DTF and deposit rates, lending rates by credit type, credit and monetary aggregates, consumer prices, unemployment, GDP, the balance of payments, remittances and regional activity. Free text matches the name, description, keywords and categories; filter by `frequency`. Each result carries the series code, unit, producer, first and latest observation, and the last and next update dates. Read a series' observations with `banrep_series`. Served by Croma (`as_of` says how current the data is). |
| `/co/banrep/series/v1` 🔔 | `banrep_series` | Dataset · 1 crédito | `series_code` | Read the observations of one statistical series of the Banco de la República (Colombia) by its code, the `id` of a search result, e.g. `1` (TRM), `59` (monetary policy rate), `15126` (consumer lending rate) or `15000` (consumer price index), optionally over a date range (`from_date`, `to_date`). Returns the series' metadata (name, unit, frequency, producer, last and next update) and every observation in the range as `date` and `value`, oldest first. Find a code with `banrep_series_search`. Served by Croma (`as_of` says how current the data is). |

### Banco de la República: research and reports

Guía: https://docs.usecroma.com/guides/colombia/banrep-research

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/banrep-research/publications-search/v1` 🔔 | `banrep_research_publications_search` | Dataset · 1 crédito | — | Search every publication of the Banco de la República, Colombia's central bank: the Borradores de Economía working papers, the regional and urban economics working papers, Ensayos sobre Política Económica, the monetary policy and financial stability reports, the board's reports to Congress, the regional economic bulletins and ICER reports, the labour market, credit and financial markets reports, and books, about 5,700 in all. Free text matches the title, abstracts, keywords, subjects, authors and the full text; filter by `series`, `author` surname, `jel_code` (or its prefix, e.g. `E5`), `region` (a Colombian department) and date. Each result carries the authors, date, series, abstracts, JEL codes, departments covered, DOI and links to a copy of every file. Read one publication's text with `banrep_research_publication`. Served by Croma (`as_of` says how current the data is). |
| `/co/banrep-research/publication/v1` 🔔 | `banrep_research_publication` | Dataset · 1 crédito | `handle` | Retrieve one publication of the Banco de la República (Colombia) by its handle, the `id` of a search result (e.g. `11430`), or its handle link: everything the search returns plus the text of its main document, a character range at a time (`offset`, `limit`; follow `next_offset` until `has_more` is false), and links to a copy of every file published with it. Find a handle with `banrep_research_publications_search`. Served by Croma (`as_of` says how current the data is). |

### Bancolombia

Guía: https://docs.usecroma.com/guides/colombia/bancolombia

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/bancolombia/accounts/v1` 🔔 | `bancolombia_accounts` | Live · 10 créditos | — | Read the accounts the connected Bancolombia customer holds, with their type, currency and available balance. Runs as your organization's own Bancolombia connection. |
| `/co/bancolombia/transactions/v1` 🔔 | `bancolombia_transactions` | Live · 10 créditos | `account_number`, `date_from`, `date_to` | Read the movements of one of the connected customer's Bancolombia accounts over a date window: date, description, amount, the movement type and a reference. Runs as your organization's own Bancolombia connection. |

### CONALPE

Guía: https://docs.usecroma.com/guides/colombia/conalpe

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/conalpe/professional/v1` 🔔 | `conalpe_professional` | Lookup · 10 créditos | — | Read a person in the register of Colombia's Consejo Nacional Profesional de Economía (CONALPE) by cédula (`document_number`) or by matrícula number (`registration_number`), exactly one: whether they are a registered economist, full name, matrícula number, status (`Matriculado`, `Suspendido` or an application state), whether it is in force, issue date, granting resolution, professional title, university and graduation date when recorded. found: false when the register holds no record; that answer is kept too. Kept and served from Croma's copy for 30 days (`checked_at`, `served_from`). |

### COPNIA

Guía: https://docs.usecroma.com/guides/colombia/copnia

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/copnia/professional/v1` 🔔 | `copnia_professional` | Lookup · 10 créditos | `document_number` | Read an engineer's or related professional's registration in Colombia's Registro Profesional Nacional (COPNIA) by identity document (`document_type`, default `CC`, and `document_number`): full name and every registration (matrícula profesional or certificate of registration) with its profession, status (e.g. `VIGENTE`) and granting resolution, plus the certificate of good standing and disciplinary record COPNIA issued for each one: its number, issue date, whether it records disciplinary sanctions, and Croma's copy of the signed PDF. Kept and served from Croma's copy for 7 days (`checked_at`, `served_from`). found: false when the register knows no registration under the document. Async job; most calls finish inline. |
| `/co/copnia/certificate/v1` 🔔 | `copnia_certificate` | Lookup · 10 créditos | `certificate_number` | Verify a COPNIA certificate of good standing and disciplinary record by the number printed in its corner (`certificate_number`, e.g. `CVAD-2026-1234567`): whether COPNIA issued it, and the professional's document, name, registration and profession it was issued for. found: false when COPNIA knows no certificate under the number. Kept and served from Croma's copy for 30 days. |

### CPAE

Guía: https://docs.usecroma.com/guides/colombia/cpae

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/cpae/professional/v1` 🔔 | `cpae_professional` | Lookup · 10 créditos | `document_number` | Read a person in the register of Colombia's Consejo Profesional de Administración de Empresas (CPAE) by identity document (`document_type` `CC` or `CE`, default `CC`, and `document_number`): whether they hold a matrícula profesional as a business administrator, full name, the register's own answer verbatim, and each matrícula with its number, grant certificate number, granting resolution and date, validity dates, professional title, university and graduation date. found: false when the register states the document holds no matrícula; that answer is kept too. Kept and served from Croma's copy for 30 days (`checked_at`, `served_from`). |

### CPNAA

Guía: https://docs.usecroma.com/guides/colombia/cpnaa

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/cpnaa/professional/v1` 🔔 | `cpnaa_professional` | Lookup · 10 créditos | `document_number` | Read a person in the register of Colombia's Consejo Profesional Nacional de Arquitectura y sus Profesiones Auxiliares (CPNAA) by identity document (`document_type` `CC`, `CE`, `PA` or `PPT`, default `CC`, and `document_number`): whether they hold a matrícula profesional or certificado de inscripción profesional as an architect or in an auxiliary profession, full name, and each registration with its number, profession, granting resolution and date, status (`VIGENTE`, suspended, cancelled) and any sanction, verbatim. found: false when the register states the person is not registered; that answer is kept too. Kept and served from Croma's copy for 30 days (`checked_at`, `served_from`). Async job; most calls finish inline. |
| `/co/cpnaa/card/v1` 🔔 | `cpnaa_card` | Live · 10 créditos | `card_number` | Check a registration number in the register of Colombia's Consejo Profesional Nacional de Arquitectura y sus Profesiones Auxiliares (CPNAA) (`card_number`, the matrícula profesional or certificado de inscripción profesional as printed): the holder's full name and their registrations with number, profession, granting resolution and date, status and any sanction. found: false when the register knows no one under the number. Async job; most calls finish inline. |

### CREG

Guía: https://docs.usecroma.com/guides/colombia/creg

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/creg/acts-search/v1` 🔔 | `creg_acts_search` | Dataset · 1 crédito | — | Search every regulatory act of Colombia's energy and gas regulator, the Comisión de Regulación de Energía y Gas (CREG): resoluciones de carácter general and particular, circulares, conceptos jurídicos, proyectos de resolución and autos de inicio since 1994. Free text matches the title, the number and the full text. Filter by `kind`, `number`, `year` and the date of issue (`issued_from`/`issued_to`). Each result carries the CREG's notes on later amendments, Croma's copy of the act's files and links to the act on the CREG's own site. Served by Croma (`as_of` says how current the data is). |
| `/co/creg/act/v1` 🔔 | `creg_act` | Dataset · 1 crédito | `act_id` | Retrieve one regulatory act of Colombia's Comisión de Regulación de Energía y Gas (CREG) by its `id` from a search result (e.g. `resolucion_101-128_2026`) or its `official_url`: its full text, number, kind, dates, Diario Oficial reference, the CREG's notes on later amendments, Croma's copy of its files and the links to the act on the CREG's own site. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### Consejo de Estado

Guía: https://docs.usecroma.com/guides/colombia/consejo-estado

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/consejo-estado/search/v1` 🔔 | `consejo_estado_search` | Live · 10 créditos | — | Search the Relatoría del Consejo de Estado's traditional jurisprudence corpus (broadly providencias before December 2021) by section, type, date window, radicado, ponente, party or challenged rule. Each row carries the providencia's metadata plus a `url` permalink to feed to `consejo-estado-providencia`. For December 2021 onward use the SAMAI endpoints. |
| `/co/consejo-estado/providencia/v1` 🔔 | `consejo_estado_providencia` | Live · 10 créditos | `url` | Retrieve the full text of one providencia from the Relatoría del Consejo de Estado, by the `url` permalink a search row exposes. `found: false` when the permalink resolves to no document. |

### Contaduría

Guía: https://docs.usecroma.com/guides/colombia/contaduria

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/contaduria/state-delinquent-debtors/v1` 🔔 | `contaduria_state_delinquent_debtors` | Live · 10 créditos | `document_number` | Check whether a person or entity is a delinquent debtor to the Colombian State, from the Contaduría General de la Nación's register (Boletín de Deudores Morosos del Estado). Returns two verdicts: delinquent debt owed to the State (Ley 901 de 2004) and default on a payment agreement (Ley 1066 de 2006). `document_type` defaults to `CC`. |

### Contaduría General de la Nación (CHIP)

Guía: https://docs.usecroma.com/guides/colombia/contaduria-chip

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/contaduria-chip/entities-search/v1` 🔔 | `contaduria_chip_entities_search` | Dataset · 1 crédito | — | Search the public entities that report their accounting and budget to Colombia's Contaduría General de la Nación through CHIP: by name, CHIP code, NIT, department, municipality or status. Returns each entity's CHIP code (the id the report endpoints take), name, NIT, address, phone, department, municipality, sector and nature. Served by Croma (`as_of` says how current the data is). |
| `/co/contaduria-chip/report-index/v1` 🔔 | `contaduria_chip_report_index` | Live · 10 créditos | `entity_code` | What one Colombian public entity has reported to the Contaduría General de la Nación through CHIP. With `entity_code` alone: the categories it reports in (accounting, CUIPO budget, treasury, debt, royalties and others). With `category_code`: the periods it reported in that category. With `category_code` and `period`: the forms of that period. Use the values it returns to ask for a report. `found: false` when no reporting entity has that code. |
| `/co/contaduria-chip/report/v1` 🔔 | `contaduria_chip_report` | Live · 10 créditos | `entity_code`, `category_code`, `period`, `form_code` | One form a Colombian public entity reported to the Contaduría General de la Nación through CHIP, as data: the account tree with its amounts (for accounting, each account's opening balance, debits, credits and closing balance; for the budget, commitments, obligations and payments by line), the submission it shows and when it was received. Takes `entity_code`, `category_code`, `period` (`YYYY-MM/YYYY-MM`) and `form_code`, all listed by the report index. `level` limits the depth of the tree and `page` / `per_page` page the rows: a budget form can hold thousands, so start with `level: 1` or `2`. Read `columns[].unit` before using an amount. `found: false` when the entity has not reported that form for that period. |
| `/co/contaduria-chip/statements-search/v1` 🔔 | `contaduria_chip_statements_search` | Dataset · 1 crédito | — | Search the financial statements Colombian public entities file each year with the Contaduría General de la Nación through CHIP: the statements and their notes, one document per entity and fiscal year, from 2025. `query` searches the full text of every document (accounting policies, debt, litigation and provisions, pensions, property, investments in controlled companies) and returns, with each statement, the passages that answer it and the page each one is on. Filter by `entity_code`, `year`, `department` or `municipality`; without `query` it lists the statements the filters match. Read a statement's text with the statement endpoint. Served by Croma (`as_of` says how current the data is). |
| `/co/contaduria-chip/statement/v1` 🔔 | `contaduria_chip_statement` | Dataset · 1 crédito | `entity_code`, `year` | The financial statements one Colombian public entity filed with the Contaduría General de la Nación for a fiscal year, with their notes: the document and its text. Takes `entity_code` and `year` (2025 on). Read the text here instead of fetching the PDF: `page_number` returns one page whole (the page a search match names), or `offset` and `limit` return a range and `next_offset` continues it. A document runs from a few pages to several hundred, so read by page or in ranges. `found: false` when no statements of that entity are held for that year. |

### Contraloría

Guía: https://docs.usecroma.com/guides/colombia/contraloria

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/contraloria/fiscal-records/v1` 🔔 | `contraloria_fiscal_records` | Live · 10 créditos | `document_number` | Check whether a person is reported as a responsable fiscal in the Contraloría's SIBOR boletín (certificado de antecedentes de responsabilidad fiscal). `document_type` defaults to `CC`. Returns the verdict, the processes it is reported in and a verification code. |

### Corte Constitucional

Guía: https://docs.usecroma.com/guides/colombia/corte-constitucional

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/corte-constitucional/rulings-search/v1` 🔔 | `corte_constitucional_rulings_search` | Dataset · 1 crédito | — | Search every ruling the Corte Constitucional de Colombia has published since 1992: tutela (T), constitutionality (C) and unification (SU) judgments and autos (A). Free text matches the ruling's number, case file number, topics, synopsis, decision and full text. Filter by `type`, `year`, `registration_number` (the expediente), `reporting_judge` (the magistrado ponente) and the ruling date (`from_date`/`to_date`). Each result links to the ruling on the court's own site. Served by Croma (`as_of` says how current the data is). |
| `/co/corte-constitucional/ruling/v1` 🔔 | `corte_constitucional_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one ruling of the Corte Constitucional de Colombia by its number (`T-013/25`, `SU.502/25`, `A. 006/25`) or its `relatoria_id`: its full text, what the court decided, the rights at stake, the magistrado ponente, the case file number and the link to the ruling on the court's own site. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### Corte Suprema de Justicia

Guía: https://docs.usecroma.com/guides/colombia/corte-suprema

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/corte-suprema/rulings-search/v1` 🔔 | `corte_suprema_rulings_search` | Dataset · 1 crédito | — | Search every ruling the Corte Suprema de Justicia de Colombia has published since 1886, from every chamber, tutelas included. Free text matches the ruling's number, case file number, ponente, summary, topics and full text. Filter by `chamber` (civil, laboral, penal, plena and the historic chambers), `type` (SENTENCIA, AUTO...), `is_tutela`, `year`, `registration_number` (the radicado), `reporting_judge` (the magistrado ponente) and the ruling date (`from_date`/`to_date`). Each result links to the ruling's document at the court. Served by Croma (`as_of` says how current the data is). |
| `/co/corte-suprema/ruling/v1` 🔔 | `corte_suprema_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one ruling of the Corte Suprema de Justicia de Colombia by its `id` (`978662`) or its number (`AC6049-2026`): its chamber, kind, case file number, magistrado ponente, the relatoría's summary and topics, its full text, and the link to the ruling's document at the court. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. Served by Croma (`as_of` says how current the data is). |

### Cámara de Comercio de Bogotá: arbitral awards

Guía: https://docs.usecroma.com/guides/colombia/ccb-arbitration

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/ccb-arbitration/awards-search/v1` 🔔 | `ccb_arbitration_awards_search` | Dataset · 1 crédito | — | Search the arbitral awards of the Cámara de Comercio de Bogotá's Arbitration and Conciliation Center (Colombia), about 2,150 since 1985, national and social arbitration. Free text matches the whole text of every award, its title (the parties), its case number, contract type and subjects, the best match first, and a result need not contain every word; each result carries the passages that answer the search, verbatim, in `matches`, each with the part of the award it stands in (`section`: `ANTECEDENTES`, `CONSIDERACIONES`, `COSTAS`, `PARTE RESOLUTIVA`, which is what the tribunal decided). Filter by `arbitrator` surname, `contract_type` by its words (`Arrendamiento` finds every kind of lease, `Obra pública`, `Concesión`), `case_number` (the Center's radicado), `collection` and date; to list every award of a contract type, filter by it and leave `query` empty. Each result carries the parties, arbitrators, secretary, date, contract type, subjects, `document_url` (Croma's copy of the award's PDF: the link to give a reader) and `text_url` (its whole text as one file). Answer and cite from `matches`; to read on, or to get an award's decision whole, call `ccb_arbitration_award` with the result's `id` (and `section` as `decision`): the text comes in the response, so nothing has to be downloaded. Each result and each match also carries `viewer_url`: it opens the award in Croma Viewer, in the reader's browser, on the cited passage, highlighted. When you quote a match, link its `viewer_url`; to cite several passages of the same award in one link, take one `viewer_url` and add `&cite=<start>-<end>` for each further passage (up to 12). Served by Croma (`as_of` says how current the data is). |
| `/co/ccb-arbitration/award/v1` 🔔 | `ccb_arbitration_award` | Dataset · 1 crédito | `handle` | Retrieve one arbitral award of the Cámara de Comercio de Bogotá's Arbitration and Conciliation Center (Colombia) by its handle, the `id` of a search result (e.g. `29654`), or its handle link: everything the search returns plus the award's whole text in the response, so nothing has to be downloaded. Send `section` as `decision` to get what the tribunal decided (the `RESUELVE`) in one call, or `consideraciones` for its reasoning; without `section`, `content` is the text a character range at a time (`offset`, `limit`; follow `next_offset` until `has_more` is false). `sections` lists the award's parts with where each starts. `document_url` is Croma's copy of the award's PDF, the link to give a reader; `text_url` is the whole text as one file. Find a handle with `ccb_arbitration_awards_search`. `viewer_url` opens the award in Croma Viewer, in the reader's browser; add `&cite=<start>-<end>` once per passage (the `start` and `end` of a match, or of an entry of `sections`) to open it with those passages highlighted. Served by Croma (`as_of` says how current the data is). |

### DANE

Guía: https://docs.usecroma.com/guides/colombia/dane

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/dane/labour-market/v1` 🔔 | `dane_labour_market` | Dataset · 1 crédito | — | Colombia's labour-market series from DANE's household survey (GEIH): unemployment (TD), employment (TO), participation (TGP) and underemployment (TS) rates and the populations behind them, monthly for the nation (total and cabeceras) since 2001 and for the 13 main cities, as rolling quarters for 23 cities and metropolitan areas since 2007, and as rolling years for 32 cities since 2021. Filter by DIVIPOLA code, territory level, indicator, period type, domain and date range. Newest first. Served by Croma (`as_of` says how current the data is). |
| `/co/dane/poverty/v1` 🔔 | `dane_poverty` | Dataset · 1 crédito | — | Colombia's poverty and inequality from DANE: monetary and extreme poverty (incidence and people), Gini coefficient, income per capita and poverty lines for the nation, 23 departments and Bogotá since 2021; and multidimensional poverty (IPM) for the nation and its regions since 2010 and for all 33 departments since 2018, by total, cabeceras and rural. Filter by DIVIPOLA code, territory level, indicator, domain and years. Served by Croma (`as_of` says how current the data is). |
| `/co/dane/municipal-ipm/v1` 🔔 | `dane_municipal_ipm` | Dataset · 1 crédito | — | Multidimensional poverty (IPM) of each of Colombia's 1,122 municipalities from the 2018 census (DANE), by total, cabecera and rural, with the fifteen deprivations behind it (illiteracy, informal work, health insurance, water, overcrowding...). Filter by DIVIPOLA code (a municipality, or every municipality of a department) or by name. Served by Croma (`as_of` says how current the data is). |
| `/co/dane/census-municipalities/v1` 🔔 | `dane_census_municipalities` | Dataset · 1 crédito | — | The 2018 national population and housing census (CNPV, DANE) for each of Colombia's 1,122 municipalities: people by sex and age, education, households, dwellings by type and occupancy, public services and internet, dwellings by estrato as billed for electricity, and land use. Filter by DIVIPOLA code (a municipality, or every municipality of a department) or by name. Served by Croma (`as_of` says how current the data is). |

### DANE Microdata (GEIH, EMICRON, ENUT, ENTIC Hogares, Pobreza Monetaria, ECV)

Guía: https://docs.usecroma.com/guides/colombia/dane-microdata

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/dane-microdata/geih/v1` 🔔 | `dane_microdata_geih` | Dataset · 1 crédito | `period` | Records of DANE's Gran Encuesta Integrada de Hogares (GEIH), Colombia's monthly household and labour survey, for one month (`period`, `yyyy-mm`): one row per person or household per module (`general_characteristics`, `household`, `labour_force`, `employed`, `not_employed`, `other_work`, `other_income`, `migration`), with its department, zone and expansion factor (`weight`). Filter by `module`, `department_code` or one household's `unit_id`. Each row carries `values`: every answer keyed by DANE's variable name, exactly as published (codes stay codes); the variables endpoint says what each name and code means. Served by Croma (`as_of` says how current the data is). |
| `/co/dane-microdata/emicron/v1` 🔔 | `dane_microdata_emicron` | Dataset · 1 crédito | `year` | Records of DANE's Encuesta de Micronegocios (EMICRON), the yearly survey of businesses with up to nine workers, for one `year`: one row per business per module (`identification`, `site_location`, `business_characteristics`, `staff`, `owner_staff`, `sales_income`, `costs_expenses_assets`, `ict`, `financial_inclusion`, `entrepreneurship`, `social_capital`, `department_weights`), with its department, zone and expansion factor. Filter by `module`, `department_code` or one business's `unit_id`. Each row carries `values`: every answer keyed by DANE's variable name, exactly as published (codes stay codes); the variables endpoint says what each name and code means. Served by Croma (`as_of` says how current the data is). |
| `/co/dane-microdata/enut/v1` 🔔 | `dane_microdata_enut` | Dataset · 1 crédito | `year` | Records of DANE's Encuesta Nacional de Uso del Tiempo (ENUT), the survey of how people aged 10 and over spend their day on paid work, unpaid domestic and care work and personal activities, for one edition, asked by its first `year` (`2024` is 2024-2025): one row per dwelling, household or person per module (`dwelling`, `household`, `household_members`, `health`, `child_care`, `education`, `labour_force`, `employment`, `time_use`, `migration`), with the dwelling's department, region, zone, whether it belongs to the sample comparable with earlier editions, and the expansion factor (`weight`). Filter by `module`, `department_code` or one household's `unit_id`. Each row carries `values`: every answer keyed by DANE's variable name, exactly as published (codes stay codes); the variables endpoint says what each name and code means. Served by Croma (`as_of` says how current the data is). |
| `/co/dane-microdata/entic/v1` 🔔 | `dane_microdata_entic` | Dataset · 1 crédito | `year` | Records of DANE's Encuesta de Tecnologías de la Información y las Comunicaciones en Hogares (ENTIC Hogares), the yearly survey of ICT ownership and use, for one `year`: one row per household or person per module (`household`: the dwelling and the household's ICT goods and services; `members`: who lives there; `ict_use`: ICT use by everyone aged 5 or more; `online_security`: online security of those who used the internet), with its department, zone and expansion factor. Filter by `module`, `department_code` or one household's `unit_id`. Each row carries `values`: every answer keyed by DANE's variable name, exactly as published (codes stay codes); the variables endpoint says what each name and code means. Served by Croma (`as_of` says how current the data is). |
| `/co/dane-microdata/pobreza/v1` 🔔 | `dane_microdata_pobreza` | Dataset · 1 crédito | `year` | Records of DANE's monetary poverty measurement (Medición de Pobreza Monetaria y Desigualdad), built from the GEIH, for one `year`: one row per household (`households`: income per person `INGPCUG`, the poverty and extreme poverty lines `LP` and `LI`, the flags `POBRE` and `INDIGENTE`) or person (`persons`: who they are and each income source), with its department, zone, interview month and the national (`weight`) and departmental (`department_weight`) expansion factors. Households and people carry GEIH's own ids (`unit_id`, `person_number`). Filter by `module`, `department_code` or one household's `unit_id`. Each row carries `values`: every answer keyed by DANE's variable name, exactly as published (codes stay codes); the variables endpoint says what each name and code means. Served by Croma (`as_of` says how current the data is). |
| `/co/dane-microdata/ecv/v1` 🔔 | `dane_microdata_ecv` | Dataset · 1 crédito | `year` | Records of DANE's Encuesta Nacional de Calidad de Vida (ECV), the yearly survey of dwellings, households and people, for one `year`: one row per dwelling (`dwelling`), household (`household_services`, `housing_tenure`, `living_conditions`, `purchases`, `multidimensional_poverty`: DANE's multidimensional poverty index, its fifteen deprivations and `POBRE`), item bought (`purchase_items`), subsidy (`subsidy_programs`) or person (`household_members`, `health`, `education`, `labour_force`, `ict`, `child_labour`, `early_childhood`, `deed_holders`, `sample_design`), plus `pdet_weights`, the expansion factor of dwellings in PDET municipalities. Each row carries its household (`unit_id`), dwelling (`dwelling_id`), member inside the household, department, zone and expansion factor (`weight`). Filter by `module`, `department_code`, one household's `unit_id` (`8369550-1`) or a dwelling number alone. Each row carries `values`: every answer keyed by DANE's variable name, exactly as published (codes stay codes); the variables endpoint says what each name and code means. Served by Croma (`as_of` says how current the data is). |
| `/co/dane-microdata/variables/v1` 🔔 | `dane_microdata_variables` | Dataset · 1 crédito | `survey` | The dictionary of DANE's GEIH, EMICRON, ENUT, ENTIC Hogares, monetary poverty and ECV microdata: each variable's label, the question as asked and what each code means, per survey edition and module. Look a variable up by `name` (`P6040`) or by words of its label or question as DANE wrote them in Spanish (age is asked as `años cumplidos`, so search that, not `edad`); try a synonym when a word finds nothing. Served by Croma (`as_of` says how current the data is). |
| `/co/dane-microdata/query/v1` 🔔 | `dane_microdata_query` | Dataset · 1 crédito | `survey` | Answers a question about DANE's GEIH (people and households, one month: `period`, or a range of months up to `period_to` in the same year, answered as the average month), EMICRON (micro-businesses, one `year`) ENUT (time use of people, households and dwellings, one edition by its first `year`: `2024` is 2024-2025), ENTIC Hogares (ICT ownership and use by households and people, one `year`) monetary poverty (`pobreza`: people and households, one `year`) or ECV (quality of life: dwellings, households and people, one `year`) microdata in one call, without reading rows. It measures how many people, households or businesses (`count`, the default) or the total or average of an amount (`sum`, `mean` of `measure_variable`, e.g. `INGLABO`, labour income), weighted to the population with DANE's expansion factors. Narrow it with `department_code`, `filters` (variable -> codes, e.g. `{ "P3271": ["2"] }` for women; also `zone` and `department_code`) and `ranges` (variable -> min and max of a quantity, e.g. `{ "P6040": { "min": 18, "max": 28 } }` for ages 18 to 28). Break it down with `group_by`: up to two of a variable name, `department_code` or `zone`; a quantity is grouped into the `bands` you name (`{ "P6040": [15, 29, 45, 60] }`). Variables published in different modules can be mixed in one question (average income by sex, credit by the owner's sex): the answer reads each person's or business's rows across modules and `notes` says how. Each group carries its codes, their labels, the survey rows behind it (`cases`), the weighted `value` and, for counts, its `share`; `total` is everything matching. Groups backed by fewer than 30 survey rows are not answered (`suppressed`). A rate is a share: filter to the population and group by the flag, e.g. GEIH's unemployment rate is `filters` `{ "FT": ["1"] }` with `group_by` `["DSI"]`, the `share` of DSI `1`, which then carries its margin. Core GEIH variables: `P3271` sex (1 man, 2 woman), `P6040` age in years, `INGLABO` monthly labour income of every job, `INGRESO_PRIMERA` monthly money income of the first job (pay before deductions or net earnings), `P6430` position in the job (1-3 and 7 wage earners, 4, 5 and 8 independents, 6 unpaid), and the flags `PET` working age, `FT` labour force, `OCI` employed, `DSI` unemployed, `FFT` outside the labour force (each `1` when true). Employed people by income range in minimum wages (rangos de ingreso, salarios mínimos), as DANE counts them: `filters` `{ "P6430": ["1","2","3","4","5","7","8"] }`, `group_by` `["INGRESO_PRIMERA"]`, `bands` `[S, S+1, 2S+1, 3S+1]` (less than 1, exactly 1, more than 1 to 2, more than 2 to 3, and more than 3 SMMLV; the null group did not report the amount), with S = 1160000 (2023), 1300000 (2024), 1423500 (2025), 1750905 (2026). That 1 SMMLV group is exactly S, DANE's definition; reported incomes heap at round amounts just below S (1750000 in 2026), so for everyone around one minimum wage start the band at 0.99·S: `[0.99·S, S+1, 2S+1, 3S+1]`. Core EMICRON variables: `P35` owner's sex, `P1765` asked for credit. Core ENUT variables: `P6020` sex (1 man, 2 woman), `P6040` age in years; time use (module `time_use`, asked of people aged 10 and over) is one flag per activity (`1` when done the day before) with its hours (`...A1`) and minutes (`...A2`), and each group of activities ends in a "none of the above" flag, e.g. `P1143S5` for food provision, so a group's participation is the share without it. ENUT also filters and groups by `region_code` and `comparable`; DANE's national headline figures use `{ "comparable": ["true"] }`. Core ENTIC variables: `III4R1C1` sex (1 man, 2 woman), `III7R1C1` age in years, `II10R1C1` household has internet (1 yes), `II11R1C1` how the household rates its connection, `IV5R1C1` how often the person uses the internet (1-4 uses it, 5 does not), `IV10R30C1` used artificial intelligence tools through the internet (1 yes); household questions count households, person questions people. Core poverty variables (module `households`): `POBRE` poor and `INDIGENTE` extremely poor (`1` when true), `INGPCUG` income per person, `LP` and `LI` the lines, `NPOBRES` poor people in the household; the poverty rate counts people, so filter persons to the members DANE counts (`{ "P6050": ["1","2","3","4","5","6","7","8","9","13"] }`) and group by `POBRE`; `sum` of `NPOBRES` is the number of poor people. Core ECV variables: `P6020` sex (1 man, 2 woman), `P6040` age, `P6051` relationship to the head (1 head), `P5095` housing tenure (3 renting), `REGION` region, `CANT_PERSONAS_HOGAR` people in the household; a count of ECV people needs no variable, a count of households names a household variable (e.g. `ranges` `{ "CANT_PERSONAS_HOGAR": { "min": 1 } }`) and of dwellings a dwelling one (`{ "CANT_HOGARES_VIVIENDA": { "min": 1 } }`); `REGION` is a dwelling variable, so grouped alone it counts dwellings: add a person variable (e.g. `ranges` `{ "P6040": { "min": 0 } }`) to count people by region; items bought and subsidies combine only with household variables. ECV multidimensional poverty (module `multidimensional_poverty`: `POBRE` 1 poor, `IPM` the index, fifteen deprivation flags such as `HACINAMIENTO`, 1 deprived): DANE's incidence is `filters` `{ "NATIONAL_DOMAIN": ["1"] }`, `ranges` `{ "P6040": { "min": 0 } }`, `group_by` `["POBRE"]` (add `zone` or e.g. `P5095`); regions and departments without `NATIONAL_DOMAIN`. Every share and mean carries its 95% margin (`share_margin`, `value_margin`), a minimum. Always read `notes` and report only what the answer shows: every figure is an estimate (give it with its margin), a group left out has no figure (never rank it or call it low), figures whose ranges overlap are not a difference, and the data holds no reasons. Find every other variable and its codes with the variables endpoint, and the months and years held with the files endpoint. Served by Croma (`as_of` says how current the data is). |
| `/co/dane-microdata/files/v1` 🔔 | `dane_microdata_files` | Dataset · 1 crédito | `survey` | The GEIH months and the EMICRON, ENUT, ENTIC Hogares, monetary poverty and ECV editions Croma holds: each file's month or year, modules, record count, size and the page of its survey edition at DANE (`source_document_url`). Served by Croma (`as_of` says how current the data is). |

### DASCD: Bogotá post candidates

Guía: https://docs.usecroma.com/guides/colombia/dascd

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/dascd/candidates-search/v1` 🔔 | `dascd_candidates_search` | Dataset · 1 crédito | — | Search the candidates for discretionary posts (libre nombramiento y remoción) in Bogotá's district entities (Colombia) that the Departamento Administrativo del Servicio Civil Distrital publishes for citizen comment, from February 2024. Free text matches the whole text of each candidate's hoja de vida (education, experience), their name, the post and the entity, the best match first, and a result need not contain every word; each result carries the passages of the hoja de vida that answer the search, verbatim, in `matches`. Filter by `document_number` (cédula), `name`, `entity` by its words (`Hacienda`, `Subred Sur`), `level` (`Directivo`, `Asesor`, `Profesional`) and publication date; without `query`, the newest first. Each result carries the cédula, name, post (title, code, grade, office), level, entity, publication time, every document published with the candidate (hoja de vida, background certificates from the Personería, Contraloría, Policía and Procuraduría, manual de funciones) with Croma's copy of each in `document_url`, and `text_url` (the hoja de vida's whole text as one file). Answer and cite from `matches`; to read the whole hoja de vida call `dascd_candidate` with the result's `id`: the text comes in the response, so nothing has to be downloaded. Each result, each document and each match also carries `viewer_url`: it opens the document in Croma Viewer, in the reader's browser, on the cited passage, highlighted. When you quote a match, link its `viewer_url`; to cite several passages of the same hoja de vida in one link, add `&cite=<start>-<end>` for each further passage (up to 12). Served by Croma (`as_of` says how current the data is). |
| `/co/dascd/candidate/v1` 🔔 | `dascd_candidate` | Dataset · 1 crédito | `candidate_id` | Retrieve one candidate for a discretionary post in a Bogotá district entity (Colombia), as the Departamento Administrativo del Servicio Civil Distrital published them, by the publication's id, the `id` of a search result (e.g. `2661`): everything the search returns plus the hoja de vida's whole text in the response, so nothing has to be downloaded. `content` is the text a character range at a time (`offset`, `limit`; follow `next_offset` until `has_more` is false). `documents` lists every document published with the candidate (hoja de vida, background certificates, manual de funciones), each with Croma's copy in `document_url` and its `viewer_url`. Find an id with `dascd_candidates_search`. `viewer_url` opens the hoja de vida in Croma Viewer, in the reader's browser; add `&cite=<start>-<end>` once per passage to open it with those passages highlighted. Served by Croma (`as_of` says how current the data is). |

### DIAN

Guía: https://docs.usecroma.com/guides/colombia/dian

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/dian/doctrina-search/v1` 🔔 | `dian_doctrina_search` | Live · 10 créditos | `query` | Full-text search over DIAN's published tax doctrine and related legal compilation: oficios, conceptos, decretos, resoluciones, leyes and high-court rulings. Each hit carries the `document_id` used by `dian-doctrina-document`, plus the title, issuing body, epigraph and a matching excerpt. Optional filters: `document_type` (e.g. `Oficios`, `Conceptos`) and `year`. Paginated with `page` and `per_page`; `capped: true` means the source returned more matches than are retrievable, so narrow the query. |
| `/co/dian/doctrina/v1` 🔔 | `dian_doctrina_document` | Live · 10 créditos | `document_id` | Retrieve the text of one DIAN doctrine document by the `document_id` returned by `dian-doctrina-search`: the official title and the body of the oficio, concepto or norm. Compiled norms run to millions of characters, so the body is returned in character ranges: `content.total_length` is the full size, and when `content.has_more` is true request the next range with `offset: content.next_offset`. `found: false` when no document carries that id. |
| `/co/dian/electronic-document/v1` 🔔 | `dian_electronic_document` | Live · 10 créditos | `cufe`, `document_number` | Validate a Colombian electronic document (factura electrónica, nota crédito/débito) by its CUFE/UUID and the emisor or receptor NIT. Returns the issuer, recipient, totals and taxes (whole pesos, as the registry publishes them), current legitimate holder, validations, and events, each with its `code` (030, 032, 033...), name, date and parties. Set `include_pdf: true` to also receive `pdf_url`, the URL of the official PDF representation. The issuer may protect that PDF with a password; when handing it over, tell the user which passwords to try, in this order: (1) the issuer's NIT without check digit (`issuer.nit`, e.g. 900108281), the most common; (2) the recipient's document number without check digit (`recipient.nit`); (3) the recipient's NIT with its check digit appended. If none works, point the user to DIAN's public catalog (https://catalogo-vpfe.dian.gov.co/User/SearchDocument), where pasting the CUFE downloads DIAN's own graphical representation. Do not try to open or extract a protected PDF with other tools; give the user the link and the password hints instead. A result is reused for 24 hours; pass `cache: false` to read the registry again, for instance after filing an event. `found: false` means the document is not registered under that CUFE, or the NIT matches neither the emisor nor the receptor. |
| `/co/dian-muisca/electronic-invoices/v1` 🔔 | `dian_muisca_electronic_invoices` | Live · 10 créditos | `year` | Read the electronic invoices issued to the connected DIAN account holder in one tax year (2023 onward): issuer, dates, invoiced and net amounts, deductible amount, payment method, invoice number and CUFE, with totals. Persons only: runs as your organization's own DIAN connection signed in on its own behalf. |
| `/co/dian-muisca/third-party-reports/v1` 🔔 | `dian_muisca_third_party_reports` | Live · 10 créditos | `year` | Read what third parties reported to DIAN about the connected account holder (the person, or the company the connection signs in for) in one tax year (información exógena, 2018 onward): the reporter, the concept and amount, and from 2023 the suggested use in the tax return, additional detail and the filing-threshold summary. Runs as your organization's own DIAN connection. |
| `/co/dian-facturacion/access-requests/v1` 🔔 | `dian_facturacion_access_requests` | Live · 10 créditos | `document_number` | Ask DIAN to email an access link for its electronic-invoicing system to the address in the person's RUT (for a company, its legal representative's). Register the link as a dian-facturacion connection within 60 minutes. Runs without a connection. |
| `/co/dian-facturacion/issued-documents/v1` 🔔 | `dian_facturacion_issued_documents` | Live · 10 créditos | `from_date`, `to_date` | List the electronic documents the connected account issued in a date range (up to a year): invoices, credit and debit notes, support documents, payroll and events, each with its CUFE, number, dates, recipient, currency, payment form and method, every tax and withholding, total, DIAN status and RADIAN status, with counts and totals per type. Runs as your organization's own dian-facturacion connection. |
| `/co/dian-facturacion/received-documents/v1` 🔔 | `dian_facturacion_received_documents` | Live · 10 créditos | `from_date`, `to_date` | List the electronic documents the connected account received in a date range (up to a year): invoices from its suppliers, credit and debit notes and events, each with its CUFE, number, dates, issuer, currency, payment form and method, every tax and withholding, total, DIAN status and RADIAN status, with counts and totals per type. Runs as your organization's own dian-facturacion connection. |
| `/co/dian-facturacion/document/v1` 🔔 | `dian_facturacion_document` | Live · 10 créditos | `cufe`, `issued_on` | Read one electronic document of the connected account in full: header, lines with quantities, prices and taxes, monetary totals, payment terms, notes, the legitimate holder, DIAN's validations, its RADIAN events, and the original XML (UBL 2.1) and PDF. Takes the CUFE and issue date from the issued or received documents. Runs as your organization's own dian-facturacion connection. |
| `/co/dian-facturacion/monthly-reports/v1` 🔔 | `dian_facturacion_monthly_reports` | Live · 10 créditos | `year`, `month` | Read DIAN's monthly electronic-invoicing report for the connected account: documents registered in the month and in the year so far, per document type, issued and received, with amounts, and DIAN's indicators for the last three months. Runs as your organization's own dian-facturacion connection. |
| `/co/dian-facturacion/profile/v1` 🔔 | `dian_facturacion_profile` | Live · 10 créditos | — | Read the connected account's profile in DIAN's electronic-invoicing system: NIT, name, status, the email where it receives invoices, its legal representatives, operation modes and software, and the numbering ranges (prefix, resolution, range, dates). Runs as your organization's own dian-facturacion connection. |

### DIAN Importers and Exporters

Guía: https://docs.usecroma.com/guides/colombia/dian-trade

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/dian-trade/directory-search/v1` 🔔 | `dian_trade_directory_search` | Dataset · 1 crédito | — | Search DIAN's directories of importers and exporters of goods, every year since 2017 and both directories at once: by company name (`query`), `flow` (`import` or `export`), `year`, and `tariff_code` (a 4-digit heading, 6-digit HS subheading or 10-digit subpartida among each company's five main ones). Each result is one company's row in one year's directory: NIT, name, rank, CIF (imports) or FOB (exports) value in US dollars, net weight, declarations or declaration items, and its main subpartidas arancelarias. Newest year first, then by value. Served by Croma (`as_of` says how current the data is), brought up to date weekly. |
| `/co/dian-trade/profile/v1` 🔔 | `dian_trade_profile` | Dataset · 1 crédito | `document_number` | A Colombian company's foreign trade history by NIT, from DIAN's yearly directories of importers and exporters since 2017: its row in each year's importers directory (rank, CIF value in US dollars, net weight, declarations, main subpartidas arancelarias) and in each year's exporters directory (rank, FOB value, net weight, declaration items, main subpartidas), newest first. `found: false` when the NIT appears in no directory. Served by Croma (`as_of` says how current the data is), brought up to date weekly. |

### DIAN Tariff

Guía: https://docs.usecroma.com/guides/colombia/dian-arancel

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/dian-arancel/tariff/v1` 🔔 | `dian_arancel_tariff` | Lookup · 10 créditos | `tariff_code` | Retrieve the tariff of one 10-digit Colombian subpartida arancelaria from DIAN: its official text (texto oficial) level by level, the physical unit quantities are declared in, the general import duty (gravamen arancelario), the VAT on imports (with exempt or excluded treatment and per-product splits), the preferential import duty under every trade agreement for each country of origin with its preference index, and the trade regime for imports. Every rate carries its validity (valid_from, valid_to) and the norm DIAN cites for it. Pass `date` (yyyy-mm-dd, from 2007-01-01) for the rates in force on that day instead of today's, e.g. to check what applied when a declaration was filed; each date is kept as its own answer. Also returns the heading and 6-digit HS code, for joining with trade data. The first ask of a subpartida reads DIAN; later asks within 7 days answer from Croma's stored answer (`served_from`). An unknown subpartida, or one not yet in force on the date asked, returns `found: false`. |

### DNP TerriData

Guía: https://docs.usecroma.com/guides/colombia/terridata

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/terridata/indicators-search/v1` 🔔 | `terridata_indicators_search` | Dataset · 1 crédito | — | Search the catalog of Colombia's territorial statistics (DNP TerriData) by words in the indicator's name (Spanish) and by dimension (`14` poverty, `04` education, `05` health, `16` labour market, `07` public finance, ...). Returns each indicator's nine-digit code, unit, producing agency, how many territories report it and the years it spans. Use the code with the series and ranking endpoints. Served by Croma (`as_of` says how current the data is). |
| `/co/terridata/series/v1` 🔔 | `terridata_series` | Dataset · 1 crédito | `territory_code` | Colombia's territorial statistics (DNP TerriData) for one territory, by its five-digit DANE code (`05001` Medellín, `05000` Antioquia, `01001` Colombia): every indicator's yearly values with unit and producing agency, optionally narrowed to one indicator code, one dimension or words in the indicator's name. `found: false` when the panel holds nothing for that territory. Served by Croma (`as_of` says how current the data is). |
| `/co/terridata/ranking/v1` 🔔 | `terridata_ranking` | Dataset · 1 crédito | `indicator_code` | Rank Colombia's municipalities (or departments) on one indicator of the DNP's territorial statistics (TerriData) for a year, or on each territory's latest value: highest or lowest first, optionally within one department. Returns rank, territory, year and value, plus the indicator's unit and producing agency. Served by Croma (`as_of` says how current the data is). |

### Datos Abiertos Bogotá

Guía: https://docs.usecroma.com/guides/colombia/bogota-datos

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/bogota-datos/stratum/v1` 🔔 | `bogota_datos_stratum` | Dataset · 1 crédito | `chip` | The socioeconomic stratum (estrato) of one property unit in Bogotá by its CHIP, the cadastral identifier (`AAA0087JAUZ`): `1` (lowest) to `6` (highest), or `0` when the unit carries none (property without housing), with its lot, manzana and cadastral sector codes. From the Secretaría Distrital de Planeación. `found: false` when no unit has that CHIP. Served by Croma (`as_of` says how current the data is, `release.published_at` when the city published it). |
| `/co/bogota-datos/strata-search/v1` 🔔 | `bogota_datos_strata_search` | Dataset · 1 crédito | — | Property units of Bogotá with their socioeconomic stratum (estrato), filtered by lot (12-digit cadastral lot code), manzana (9 digits), cadastral sector (6 digits) and stratum (`1` to `6`, `0` for none). Every unit of a building, a block or a sector, or every unit of one stratum, each with its CHIP. From the Secretaría Distrital de Planeación, about three million units. Served by Croma (`as_of` says how current the data is, `release.published_at` when the city published it). |

### Departamento Nacional de Planeación (DNP)

Guía: https://docs.usecroma.com/guides/colombia/dnp

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/dnp/social-classification/v1` 🔔 | `dnp_social_classification` | Live · 10 créditos | `document_number` | Look up a person's socioeconomic classification in Colombia by document, live from the DNP: the Sisbén IV group (`A1` to `D21`, with its category and label) and the RUI income classification with the registered name, sex, age and municipality. `document_type` defaults to `CC`. Returns `found: false` when the person has neither. |
| `/co/dnp/sisben-offices/v1` 🔔 | `dnp_sisben_offices` | Live · 10 créditos | — | The directory of Sisbén offices, from the DNP: every department's coordinator, or with `department_code` (two-digit DIVIPOLA) that department's coordinator and the administrator of each of its municipalities, with address, phone and email. |

### Fiscalía General de la Nación

Guía: https://docs.usecroma.com/guides/colombia/fiscalia

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/fiscalia/case/v1` 🔔 | `fiscalia_case` | Live · 10 créditos | `registration_number` | Look up a Colombian criminal case by its 21-digit noticia criminal number, live from the Fiscalía General de la Nación (SPOA): status and closing reason, procedural stage, applicable law, date and place of the facts, the assigned prosecutor's office with its contact details, the offences with their grade, and the non-reserved actions, newest first. Returns `found: false` when the Fiscalía has no case with that number. |

### Función Pública

Guía: https://docs.usecroma.com/guides/colombia/funcion-publica

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/funcion-publica/norms-search/v1` 🔔 | `funcion_publica_norms_search` | Dataset · 1 crédito | — | Search the Gestor Normativo, the Colombian state's register of the norms that govern public administration: laws, decrees, conceptos, rulings, circulares and acuerdos from 1620 to today, across every kind and year at once. Free text matches the norm's citation, the register's own one-line description and the full text of the norm itself. Filter by `document_type`, `year`, exact `number` (with or without leading zeros), issuing `entity`, the `subject` the register files it under, and the date it was issued (`issued_from`/`issued_to`). Served by Croma (`as_of` says how current the data is). |
| `/co/funcion-publica/norm/v1` 🔔 | `funcion_publica_norm` | Dataset · 1 crédito | `norm_id` | Retrieve one norm of the Gestor Normativo by its `norm_id` from the search results: its consolidated text, the dates it was issued and entered into force, where it was officially published, the subjects the register files it under, and the later norms it records as having added to, modified or repealed it. The text comes back a character range at a time (`offset`, `limit`), because the longest norms run past a million characters; follow `next_offset` until `has_more` is false. |

### Hacienda municipal

Guía: https://docs.usecroma.com/guides/colombia/hacienda-municipal

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/hacienda-municipal/regulations-search/v1` 🔔 | `hacienda_municipal_regulations_search` | Dataset · 1 crédito | — | Search the tax regulations the tax authorities of Colombia's cities publish on their own sites, Barranquilla, Medellín, Cali and Bucaramanga: the acuerdos of each Concejo, the decretos of each Alcalde and the resoluciones and circulares of each Secretaría de Hacienda that set, change and apply the city's taxes (predial, industria y comercio, retenciones, calendarios tributarios). Free text matches the full text of each document (every article), its label and the city's description, the best match first, and a result need not contain every word; each result carries the articles that answer the search, verbatim, in `matches`. Filter by `city` (`barranquilla`, `medellin`, `cali`, `bucaramanga`), `kind` (`acuerdo`, `decreto`, `resolucion`, `circular`, `otro`), `number`, `year` and the date of the act. Answer and cite from `matches`; to read an article whole, or the rest of a document, call `hacienda_municipal_regulation` with the result's `id` (and `article`): the text comes in the response, so nothing has to be downloaded. Each result carries `document_url`, Croma's copy of the original document, the link to give a reader. Each result and each match also carries `viewer_url`: it opens the document in Croma Viewer, in the reader's browser, on the cited passage, highlighted. When you quote a match, link its `viewer_url`; to cite several passages of the same document in one link, take one `viewer_url` and add `&cite=<start>-<end>` for each further passage (up to 12). Served by Croma (`as_of` says how current the data is). |
| `/co/hacienda-municipal/regulation/v1` 🔔 | `hacienda_municipal_regulation` | Dataset · 1 crédito | `regulation_id` | Retrieve one tax regulation of a Colombian city by its `id` from a search result or by its `source_document_url`, with its text: the city, the kind, number, year and date of the act, the city's description, and the document's text itself, so nothing has to be downloaded. Send `article` (e.g. `1`, `118`, `primero`) to get that one article whole and verbatim; without it `content` is the text a range at a time (`offset`, `limit`; follow `next_offset` until `has_more` is false). `articles` lists the document's articles with where each starts. `document_url` is Croma's copy of the original document, the link to give a reader; `text_url` is the whole text as one file. `viewer_url` opens the document in Croma Viewer, in the reader's browser; add `&cite=<start>-<end>` once per passage (the `start` and `end` of a match, or of an entry of `articles`) to open it with those passages highlighted. |

### ICFES

Guía: https://docs.usecroma.com/guides/colombia/icfes

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/icfes/saber11-schools-search/v1` 🔔 | `icfes_saber11_schools_search` | Dataset · 1 crédito | — | Saber 11 results of every Colombian school per exam period, 2010 to 2022 (Colombia's end-of-secondary exam, run by ICFES): students who sat it (each counted once) and their mean global score (0 to 500) and mean score in mathematics, critical reading, natural sciences, social studies and English, with the school's DANE code, name, sector, calendar, area and municipality. Free text matches the school and municipality names. Filter by `school_code` (12-digit DANE), `territory_code` (5-digit DIVIPOLA municipality or 2-digit department), `year`, `period` (`yyyy-1` or `yyyy-2`) and `school_sector` (`oficial`, `no_oficial`). Newest period first, highest mean global score first within it. 2018-2 and 2021-2 are not published. Served by Croma (`as_of` says how current the data is). |
| `/co/icfes/saber11-strata-search/v1` 🔔 | `icfes_saber11_strata_search` | Dataset · 1 crédito | — | Saber 11 results of every Colombian municipality by the socioeconomic stratum of the students' homes, per exam period, 2010 to 2022 (Colombia's end-of-secondary exam, run by ICFES): students who sat it (each counted once) and their mean global and per-area scores. Stratum is `1` to `6`, `sin_estrato` or `no_reportado`, as each student reported it. Filter by `territory_code` (5-digit DIVIPOLA municipality of the school or 2-digit department), `year`, `period` (`yyyy-1` or `yyyy-2`) and `stratum`. Served by Croma (`as_of` says how current the data is). |

### IGAC

Guía: https://docs.usecroma.com/guides/colombia/igac

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/igac/properties-search/v1` 🔔 | `igac_properties_search` | Dataset · 1 crédito | — | Search the properties (predios) of Colombia's national cadastre administered by IGAC, about 6.8 million in 831 municipalities: by `municipality_code` (DANE), `block_code` (the manzana or vereda, the first 17 digits of a cadastral number), words of the `address`, `economic_destination` (`A` housing, `C` commerce, `D` agricultural and others), `zone` (`urban`/`rural`) or `previous_cadastral_number`. At least a municipality, a block or a previous number is required. Each result carries the 30-digit cadastral number, address, destination, land and built areas, the land zones and every building unit with its use and score. Not for Bogotá, Medellín, Cali, Barranquilla or Antioquia, which keep their own cadastre. Read the appraisal of one with `igac_property`. Served by Croma (`as_of` says how current the data is). |
| `/co/igac/property/v1` 🔔 | `igac_property` | Lookup · 10 créditos | `cadastral_number` | Retrieve one property of Colombia's national cadastre by its 30-digit número predial nacional, as IGAC's cadastre answers it today: the current avalúo catastral in pesos with its vigencia (whether the municipality's cadastre for that zone is in formación, actualización or conservación, and the year of its last update, since an avalúo carried forward for years is not comparable with a freshly updated one), address, land and built areas, economic destination, every building with its use, score and floors, and the parcel polygon. The first ask of a number reads IGAC; later asks within 30 days answer from Croma's stored answer (`served_from`), which is re-read regularly. Only for the 842 municipalities IGAC administers: a number from Bogotá, Medellín, Cali, Barranquilla or Antioquia returns `found: false`. Find numbers with `igac_properties_search` or a point with `igac_property_by_point`. |
| `/co/igac/property-by-point/v1` 🔔 | `igac_property_by_point` | Lookup · 10 créditos | `latitude`, `longitude` | Find the property of Colombia's national cadastre at a point (`latitude`, `longitude`, WGS84) and answer as `igac_property` does: the parcel IGAC draws under the point, then its current avalúo catastral, address, areas, destination, buildings and polygon, served from Croma's stored answer when it holds a recent one. `found: false` when no IGAC parcel contains the point, which includes the cities that keep their own cadastre. |
| `/co/igac/parcel/v1` 🔔 | `igac_parcel` | Dataset · 1 crédito | `cadastral_number` | Retrieve the polygon of one parcel (terreno) of Colombia's national cadastre by its 30-digit cadastral number: the geometry as GeoJSON in WGS84, its centre, the block or vereda it sits in, the zone and the previous number. From IGAC's monthly publication, about 5.1 million parcels. Served by Croma. |
| `/co/igac/parcels-search/v1` 🔔 | `igac_parcels_search` | Dataset · 1 crédito | `municipality_code` | List the parcels (terrenos) of Colombia's national cadastre in a municipality, optionally within one block or vereda (`block_code`) or one `zone`, each with its GeoJSON polygon in WGS84, centre and previous number. About 5.1 million parcels from IGAC's monthly publication. Served by Croma. |
| `/co/igac/buildings-by-property/v1` 🔔 | `igac_buildings_by_property` | Dataset · 1 crédito | `cadastral_number` | List the buildings (construcciones) IGAC's cadastre draws on one property, by its 30-digit cadastral number: each with its letter, type (`CONVENCIONAL` or `NO CONVENCIONAL`), ownership regime, floors, basements, mezzanines and footprint as GeoJSON in WGS84. About 3.8 million buildings. Served by Croma. |
| `/co/igac/blocks-search/v1` 🔔 | `igac_blocks_search` | Dataset · 1 crédito | `municipality_code` | List the urban blocks (manzanas) of a municipality in Colombia's national cadastre, each with its 17-digit code, neighbourhood and GeoJSON polygon in WGS84. About 172,000 blocks. Served by Croma. |
| `/co/igac/rural-districts-search/v1` 🔔 | `igac_rural_districts_search` | Dataset · 1 crédito | `municipality_code` | List the rural districts (veredas) of a municipality in Colombia's national cadastre, by name words when given, each with its 17-digit code, name, sector and GeoJSON polygon in WGS84. About 17,000 veredas. Served by Croma. |
| `/co/igac/sectors-search/v1` 🔔 | `igac_sectors_search` | Dataset · 1 crédito | `municipality_code` | List the cadastral sectors of a municipality in Colombia's national cadastre, urban and rural, each with its polygon, and the municipality's urban perimeters (the line dividing urban from rural land) with the centre's name and appraisal regime. Served by Croma. |
| `/co/igac/economic-zones-search/v1` 🔔 | `igac_economic_zones_search` | Dataset · 1 crédito | `municipality_code` | List the homogeneous geoeconomic zones (zonas homogéneas geoeconómicas) IGAC has adopted in a municipality, urban and rural, each with the land value per m² (urban, `value_per_m2`) or per hectare (rural, `value_per_hectare`) in pesos, the date the value is from, the physical zones it covers and its GeoJSON polygon. A property's `land_zones[].economic_zone_code` points at these; the land half of its appraisal is this value times the area. About 130,000 zones. Served by Croma. |
| `/co/igac/physical-zones-search/v1` 🔔 | `igac_physical_zones_search` | Dataset · 1 crédito | `municipality_code` | List the homogeneous physical zones (zonas homogéneas físicas) IGAC has adopted in a municipality, urban and rural: topography, road influence, public services, land use and its norm and construction typology for urban zones; land class and water availability for rural ones; each with the date it is from and its GeoJSON polygon. About 190,000 zones. Served by Croma. |
| `/co/igac/municipal-statistics/v1` 🔔 | `igac_municipal_statistics` | Dataset · 1 crédito | `municipality_code` | IGAC's cadastral statistics for one municipality of Colombia, whoever administers its cadastre, per zone and reporting year since 2017: the sum of every property's avalúo catastral (`appraisal_total`, pesos), the number of properties, built and land areas, the years of the last urban and rural updates and the cadastre's status. Optionally one `year` or one `zone`. Served by Croma. |
| `/co/igac/cadastral-managers/v1` 🔔 | `igac_cadastral_managers` | Dataset · 1 crédito | — | Who administers each of Colombia's 1,122 municipal cadastres, as IGAC maps it: IGAC itself for 842, a departmental, metropolitan or municipal gestor catastral for the rest. Filter by `municipality_code` or by words of the manager's or municipality's name. `is_igac` says whether the municipality's properties are in this source. Served by Croma. |
| `/co/igac/address-plates-by-property/v1` 🔔 | `igac_address_plates_by_property` | Dataset · 1 crédito | `cadastral_number` | The address plates (nomenclatura domiciliaria) IGAC draws for one parcel of Colombia's national cadastre, by its 30-digit cadastral number: the text of each plate and where it sits, as GeoJSON in WGS84. About 3 million plates. Served by Croma. |
| `/co/igac/street-names-search/v1` 🔔 | `igac_street_names_search` | Dataset · 1 crédito | `municipality_code` | The street names (nomenclatura vial) IGAC draws on the cadastral map of a municipality in Colombia, by words of the name when given, each with where it sits as GeoJSON in WGS84. About 150,000 names. Served by Croma. |

### IGAC Property Transactions

Guía: https://docs.usecroma.com/guides/colombia/igac-transactions

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/igac-transactions/search/v1` 🔔 | `igac_transactions_search` | Dataset · 1 crédito | — | Search the acts registered on Colombian property folios filed 2015-2023 (about 31 million annotations from the registry, published by IGAC): sales (act `125` compraventa), mortgages, embargoes, cancellations and others, each with the matrícula, municipality, zone, filing date, instrument and the value it declares. Requires `municipality_code` (DANE) or `registration_number` (matrícula, `<office>-<folio>`); narrow by `act_code`, `zone`, `year_from`/`year_to`, `min_value`/`max_value` (pesos) or `with_value`. Newest first. For a sale the value is the price in the deed, which can sit below the price agreed. Use `igac_transactions_price_statistics` for medians. Served by Croma (`as_of` says how current the data is). |
| `/co/igac-transactions/folio-history/v1` 🔔 | `igac_transactions_folio_history` | Dataset · 1 crédito | `registration_number` | Retrieve every act registered on one Colombian property folio filed 2015-2023, by its matrícula inmobiliaria (`<registry office>-<folio>`, e.g. `002-8032`), in the folio's order: sales with their declared price, mortgages, embargoes, cancellations, subdivisions. `found: false` when the folio had no act in those years or does not exist. No names of parties. Served by Croma (`as_of` says how current the data is). |
| `/co/igac-transactions/price-statistics/v1` 🔔 | `igac_transactions_price_statistics` | Dataset · 1 crédito | `municipality_code` | Declared values of the property acts registered in one Colombian municipality (`municipality_code`, DANE), per filing year (2015-2023), zone (`urban`/`rural`) and act: how many acts declared a value above zero, and their median, mean, lowest, highest and sum in pesos. Act `125` (compraventa) gives the median sale price written in deeds. Optionally one `act_code`, one `zone` and a `year_from`/`year_to` range. Prefer the median: a few acts declare whole-portfolio amounts. Served by Croma. |

### INVIMA

Guía: https://docs.usecroma.com/guides/colombia/invima

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/invima/registrations-search/v1` 🔔 | `invima_registrations_search` | Dataset · 1 crédito | — | Search every sanitary registration (registro sanitario) and mandatory notification (NSO) INVIMA, Colombia's food and drug authority, has issued or let expire: about 385,000 across medicines, food and drinks, cosmetics, medical devices, diagnostic reagents, supplements, biologicals and more. Free text matches the product names, the holder and the companies and people in every role. Filter by `registration_number` (any spelling), `holder` (matched from the start), `product_group` (e.g. `MEDICAMENTOS`, `COSMETICOS`), `status` (`vigente` or `vencido`) and the expiry date (`expires_from`/`expires_to`). Each result carries the number, dates, holder, every product name and every party. Read one registration with `invima_registration`. Served by Croma (`as_of` says how current the data is). |
| `/co/invima/registration/v1` 🔔 | `invima_registration` | Dataset · 1 crédito | `file_number` | Retrieve one sanitary registration of INVIMA (Colombia) by its file number (expediente), the `id` of a search result, e.g. `20190868`: the registration number, status, issue and expiry dates, holder, product group, modality, every product name it covers and every company or person in a role on it (manufacturer, importer, packager, attorney, legal representative, pharmacist). Find a file number with `invima_registrations_search`. |
| `/co/invima/medicines-search/v1` 🔔 | `invima_medicines_search` | Dataset · 1 crédito | — | Search every commercial presentation of every medicine registered with INVIMA (Colombia), about 163,000 with their CUM code (Código Único de Medicamento): the registration and its status, holder, ATC code, pharmaceutical form, active ingredients with concentration, routes, pack, whether the presentation is active, and the manufacturers and importers. Free text matches the name, the active ingredients, the holder and the ATC description. Filter by `active_ingredient` (exact, e.g. `ACETAMINOFEN`), `atc_code` (a code or a prefix such as `N02`), `registration_number`, `file_number`, `holder`, `status` (`vigente`, `vencido` and others), `cum_status` (`activo`/`inactivo`) and the expiry date. Read one presentation with `invima_medicine`. Served by Croma (`as_of` says how current the data is). |
| `/co/invima/medicine/v1` 🔔 | `invima_medicine` | Dataset · 1 crédito | `cum` | Retrieve one presentation of a medicine registered with INVIMA (Colombia) by its CUM code (Código Único de Medicamento), the `id` of a search result, e.g. `20042480-41`: the registration and its status, holder, ATC code, pharmaceutical form, every active ingredient with its concentration, routes of administration, pack, whether the presentation is active and since when, and the manufacturers and importers. Find a CUM with `invima_medicines_search`. |

### Imprenta Nacional

Guía: https://docs.usecroma.com/guides/colombia/imprenta

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/imprenta/gaceta-documents-search/v1` 🔔 | `imprenta_gaceta_documents_search` | Dataset · 1 crédito | — | Search everything the Colombian Congress has published in the Gaceta del Congreso since 2000, document by document: proyectos de ley as filed, informes de ponencia, actas de comisión y plenaria, textos aprobados y definitivos, informes de conciliación, objeciones presidenciales and conceptos. Search the full text, or filter by `chamber`, `kind`, and by the bill a document is about (`bill_number`, `bill_year`) to follow one proyecto de ley through every stage of its passage. Served by Croma (`as_of` says how current the data is). |
| `/co/imprenta/gaceta-document/v1` 🔔 | `imprenta_gaceta_document` | Dataset · 1 crédito | `document_id` | Retrieve one document published in the Gaceta del Congreso by its `document_id` from the search results (e.g. `87176`), with its full text as the Gaceta published it, the issue it appeared in, and the proyecto de ley it belongs to. |
| `/co/imprenta/gacetas-search/v1` 🔔 | `imprenta_gacetas_search` | Dataset · 1 crédito | — | Browse the issues of the Gaceta del Congreso themselves: every issue either chamber has published since 2000, by number, chamber and publication date. Use this to find an issue by its citation; use the Documents endpoint to search what is inside them. |
| `/co/imprenta/diarios-search/v1` 🔔 | `imprenta_diarios_search` | Dataset · 1 crédito | — | Browse the Diario Oficial, the gazette where Colombian law takes effect: every issue the Imprenta Nacional lists, from number 23,962 of 2 January 1939 to this week's, by number, edition and publication date. |

### JCC

Guía: https://docs.usecroma.com/guides/colombia/jcc

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/jcc/accountant/v1` 🔔 | `jcc_accountant` | Dataset · 1 crédito | `document_number` | Every disciplinary sanction Colombia's Junta Central de Contadores has recorded against a public accountant, by document number (`document_number`): kind (suspension, reprimand, fine, cancellation), case, resolution, start and end dates, whether each is in force today, and `sanctioned_now`. found: false when the register records no sanction under the document (not proof the person is a registered accountant). |
| `/co/jcc/sanctions-search/v1` 🔔 | `jcc_sanctions_search` | Dataset · 1 crédito | — | Search the disciplinary sanctions Colombia's Junta Central de Contadores has imposed on public accountants since 1992, by name words (`query`), `document_number`, `sanction_type` (suspension, reprimand, fine, cancellation) and resolution date range. Each result carries the case, resolution, start and end dates and whether it is in force today. Most recent first. |

### Metro de Bogotá

Guía: https://docs.usecroma.com/guides/colombia/metro-bogota

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/metro-bogota/stations-search/v1` 🔔 | `metro_bogota_stations_search` | Dataset · 1 crédito | — | Search the stations of the Bogotá metro (16 on Line 1, under construction; 11 on Line 2, in design) by name, by line, or around a point: with `latitude` and `longitude` they come back nearest first, each with its straight-line `distance_m`, optionally within `radius_m`. Each station carries its number, name, working name, stage, centre and footprint polygon (GeoJSON, WGS84). Use it to measure how far an address is from a future metro station. Look one up with `metro_bogota_station`; place a point against the whole metro with `metro_bogota_proximity`. Served by Croma (`as_of` says how current the data is). |
| `/co/metro-bogota/station/v1` 🔔 | `metro_bogota_station` | Dataset · 1 crédito | `station_id` | One station of the Bogotá metro by its `id` (line and number, e.g. `l1-13`): number, name, working name, stage, centre and footprint polygon, plus the access buildings published for it (Line 1). `found: false` for an id Metro de Bogotá does not publish. Get ids from `metro_bogota_stations_search`. |
| `/co/metro-bogota/proximity/v1` 🔔 | `metro_bogota_proximity` | Dataset · 1 crédito | `latitude`, `longitude` | Place a point in Bogotá (`latitude`, `longitude`, WGS84) against the metro: the nearest station of any line and of each line with the straight-line distance in metres, how many stations lie within 1 km, the distance to the axis of Line 1 and of Line 2, whether the point is inside the intervention limit of Line 1 (the area of design, construction and operation works) or how far from it, and whether it falls on a parcel required for Line 1 (`parcel`, from Metro de Bogotá's parcel consultation). Use it to score how close a property, a branch or an address is to the metro. Distances are straight lines, not walking routes. Served by Croma (`as_of` says how current the data is). |
| `/co/metro-bogota/parcels-search/v1` 🔔 | `metro_bogota_parcels_search` | Dataset · 1 crédito | — | Search the parcels of Empresa Metro de Bogotá's public Line 1 parcel consultation: about 1,400 properties required for the first metro line. Look one up by `chip` (Bogotá's cadastral identifier, exact), by words of its address (`query`), or around a point (`latitude`, `longitude`, `radius_m`, nearest first; `distance_m` is `0` when the point is on the parcel). Each parcel carries its CHIP, address, centre, area and polygon (GeoJSON, WGS84). No owner or occupant data; the list does not say what stage an acquisition is in. Use it to check whether a property, or a loan's collateral, is among those required for the metro. Served by Croma (`as_of` says how current the data is). |
| `/co/metro-bogota/progress/v1` 🔔 | `metro_bogota_progress` | Dataset · 1 crédito | — | How far along Line 1 of the Bogotá metro is, as Empresa Metro de Bogotá reports it: the monthly series since 2020 of physical progress planned and achieved (cumulative percent and the month alone) and of budget executed (pesos and percent), plus the latest month, the project's value and dates, its stages, the activities under way with their state and the milestones of the latest reported period. Narrow the series with `from_month` and `to_month` (`yyyy-mm`). Served by Croma (`as_of` says how current the data is). |
| `/co/metro-bogota/network-relocation-search/v1` 🔔 | `metro_bogota_network_relocation_search` | Dataset · 1 crédito | — | The utility network relocations of Line 1 of the Bogotá metro (traslado anticipado de redes): about 158 interferences across the water, power, gas and telecom networks, each with the utility (ESP), the interference code and segment, its state, planned and achieved progress, dates, deadline and compliance. Filter by `utility`, `status`, or words of the interference or utility (`query`). Served by Croma (`as_of` says how current the data is). |
| `/co/metro-bogota/trees-search/v1` 🔔 | `metro_bogota_trees_search` | Dataset · 1 crédito | — | Search the tree inventory of Line 1 of the Bogotá metro: about 5,500 trees along the works, each with its species, size, the treatment its environmental permit authorizes (`tala` felling, `traslado` relocation, `tratamiento_integral`, `conservacion`, `poda` pruning), whether and when it was carried out, the permit, the work front, the localidad and where it stood. Filter by `treatment`, `status`, `locality`, words of the species or location (`query`), or around a point (`latitude`, `longitude`, `radius_m`). Most recently treated first. Served by Croma (`as_of` says how current the data is). |
| `/co/metro-bogota/infrastructure-search/v1` 🔔 | `metro_bogota_infrastructure_search` | Dataset · 1 crédito | — | The works of the Bogotá metro as shapes: the alignment (axis) of Lines 1 and 2, and for Line 1 the viaduct, the intervention limit (the whole area of design, construction and operation) and the access buildings of its stations. Also the Patio Taller (depot). Filter by `kind` (`alignment`, `viaduct`, `intervention_limit`, `access_building`, `depot`) and `line`. Each result carries its length or area and its GeoJSON geometry in WGS84 (the most detailed shapes simplified to about a metre, with full detail at `geometry_url`). Served by Croma (`as_of` says how current the data is). |
| `/co/metro-bogota/layers/v1` 🔔 | `metro_bogota_layers` | Dataset · 1 crédito | — | The layers of Empresa Metro de Bogotá's geographic repository, one row each: stations and alignment of Lines 1 and 2, and the viaduct, intervention limit, access buildings and Patio Taller of Line 1. Each carries its title and description as published, its feature count, and the official zipped shapefile (`document_url`, with every earlier version in `document_versions`). Use it to take the original files into a GIS. |

### MinEducación

Guía: https://docs.usecroma.com/guides/colombia/mineducacion

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/mineducacion/indicators-search/v1` 🔔 | `mineducacion_indicators_search` | Dataset · 1 crédito | — | Education indicators of Colombia's Ministry of Education for every municipality and school year since 2011 (about 15,700 municipality-years): population aged 5 to 16, enrollment rate, net and gross coverage, dropout, approval, failure and repetition, overall and by level (transición, primaria, secundaria, media), in percent. Filter by `territory_code` (5-digit DIVIPOLA municipality or 2-digit department), `year`, or match municipality and department names with `query`. Newest year first. Served by Croma (`as_of` says how current the data is). |

### Policía Nacional

Guía: https://docs.usecroma.com/guides/colombia/policia

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/policia/criminal-records/v1` 🔔 | `policia_criminal_records` | Live · 10 créditos | `document_number` | Check a person's Colombian criminal record (antecedentes). `document_type` defaults to `CC`. |

### Policía Nacional RNMC

Guía: https://docs.usecroma.com/guides/colombia/policia-rnmc

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/policia-rnmc/corrective-measures/v1` 🔔 | `policia_rnmc_corrective_measures` | Live · 10 créditos | `document_number` | Check whether a person or company has corrective measures pending in the Policía Nacional's Registro Nacional de Medidas Correctivas (RNMC, Ley 1801 de 2016). `document_type` defaults to `CC`; a cédula also needs its `issue_date`. Returns the verdict, the cases on record, the name on record for a cédula and the register's validation number. For what happened in a case and the measures imposed, pass its `Expediente` to the case endpoint. |
| `/co/policia-rnmc/case/v1` 🔔 | `policia_rnmc_case` | Live · 10 créditos | `case_number` | Read one case of the Policía Nacional's Registro Nacional de Medidas Correctivas (RNMC, Ley 1801 de 2016) by its case number (`case_number`, the `Expediente` the corrective-measures check lists): the article, numeral and literal of the code the behaviour falls under, the officer's account of the facts, the person's answer, whether it was appealed, where and when it happened, who it is against, and each corrective measure imposed with its authority, office and state. `found` is false when the register holds no case under that number. |

### Procuraduría

Guía: https://docs.usecroma.com/guides/colombia/procuraduria

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/procuraduria/disciplinary-records/v1` 🔔 | `procuraduria_disciplinary_records` | Live · 10 créditos | `document_number` | Check a person or entity's antecedentes with the Procuraduría General de la Nación (disciplinary, penal, contractual, fiscal, and pérdida de investidura records from SIRI). `document_type` defaults to `CC`. Returns the verdict, the registered name, and the antecedente sections reproduced from the certificate. |

### Páginas de trámites

Guía: https://docs.usecroma.com/guides/colombia/gov-pages

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/gov-pages/search/v1` 🔔 | `gov_pages_search` | Dataset · 1 crédito | — | Search the procedure pages Colombian entities publish on their own sites: requirements, fees and how to pay, where to apply, delivery times and FAQs. Covers the Cancillería (passports, visas, apostilles) and the Unidad para las Víctimas (Registro Único de Víctimas, humanitarian aid, compensation). Free text matches each page's title and full content; filter by `site`. Served by Croma (`as_of` says how current the data is). |
| `/co/gov-pages/page/v1` 🔔 | `gov_pages_page` | Dataset · 1 crédito | `page_id` | Read one procedure page of a Colombian entity's own site in full, as markdown with its links, by its `id` from a search result or by its address: requirements, fees and how to pay, where to apply, delivery times or FAQs, as the entity publishes them. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### REDAM

Guía: https://docs.usecroma.com/guides/colombia/redam

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/redam/certificate/v1` 🔔 | `redam_certificate` | Live · 10 créditos | `verification_code` | Validate a certificate from Colombia's Registro de Deudores Alimentarios Morosos (REDAM, Ley 2097 de 2021) by the 10-character verification code printed on it. Returns whether the certificate exists, the document type and number it certifies, whether the person is inscribed in the register (in arrears on child support or alimony), the verdict sentence, the issue time and validity, and a copy of the certificate PDF. Async job; most calls finish inline. |

### RUAF

Guía: https://docs.usecroma.com/guides/colombia/ruaf

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/ruaf/affiliations/v1` 🔔 | `ruaf_affiliations` | Live · 10 créditos | `document_number`, `issue_date` | Look up a person's social-security affiliations in Colombia by document number. Requires the date the document was issued. `document_type` defaults to `CC`. |

### RUES

Guía: https://docs.usecroma.com/guides/colombia/rues

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/rues/entities-by-name/v1` 🔔 | `rues_entities_by_name` | Live · 10 créditos | `name` | Search Colombian businesses in RUES by name, paginated, each result enriched with its full registry record. |
| `/co/rues/entity-by-nit/v1` 🔔 | `rues_entity_by_nit` | Live · 10 créditos | `document_number` | Resolve a Colombian business by NIT and return its full RUES record: registry detail, financial statements, renewal history, related parties (with each one's document type when the chamber states it) and registry notices. |

### RUNT

Guía: https://docs.usecroma.com/guides/colombia/runt

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/runt/vehicle-by-plate/v1` 🔔 | `runt_vehicle_by_plate` | Live · 10 créditos | `plate`, `document_number` | Resolve a Colombian vehicle in RUNT (Registro Único Nacional de Tránsito) by plate and the registered owner's document. Returns the vehicle record (brand, line, model year, class, body, color, engine displacement, fuel, weights, VIN, engine/chassis/serial numbers, traffic authority, registration dates, lien/pledge flags) plus SOAT insurance history, técnico-mecánica (RTM) inspection history, extended technical data, registered guarantees/liens (with the creditor, e.g. a financing bank), movable-guarantee registry (RNGM) entries, ownership limitations, armoring (blindaje) status, civil-liability policies, DIJIN and scrapping certificates, normalization records, scrapping status, procedure requests (solicitudes), and the operation card of a public-service vehicle. `document_type` defaults to `CC`. `found: false` when the plate and owner document have no active match: either the document is not an active owner of the plate, or RUNT has no vehicle under it. `runt_vehicle_history_by_plate` tells which. |
| `/co/runt/vehicle-by-vin/v1` 🔔 | `runt_vehicle_by_vin` | Live · 10 créditos | `vin` | Resolve a Colombian vehicle in RUNT (Registro Único Nacional de Tránsito) by its VIN (número único de identificación) alone, with no plate and no owner document. Returns the same record and detail sections as `runt_vehicle_by_plate` (SOAT, inspections, specifications, liens, movable guarantees, ownership limitations, armoring, civil liability, certificates, procedure requests, operation card), with `plate` carrying the registered plate. `found: false` when nothing is registered under the VIN. |
| `/co/runt/vehicle-history-by-plate/v1` 🔔 | `runt_vehicle_history_by_plate` | Live · 10 créditos | `plate` | Look up a Colombian vehicle's history in RUNT (Registro Único Nacional de Tránsito) by plate alone, without the owner's document. Returns the registered owner(s) (name and identification number), the vehicle characteristics (brand, line, model year, class, body, color, VIN, engine/chassis/serial numbers), the traffic-license and import records, SOAT and técnico-mecánica (RTM) history, any accident on record, recent and pending procedures (trámites), and guarantee/lien and ownership-limitation summaries. `found: false` when the plate has no record. |
| `/co/runt/citizen-by-document/v1` 🔔 | `runt_citizen_by_document` | Live · 10 créditos | `document_number` | Look up a person in RUNT (Registro Único Nacional de Tránsito) by identification document: the driver record (name, registration id and date, person and driver status), every driving licence with its categories, issue and expiry dates, restrictions, retention, suspension and cancellation, traffic-fine standing (paz y salvo), procedure requests (solicitudes), driving-aptitude and medical certificates with their detail, CUPL registrations, SICOV validations, ANSV payments and identity-validation history. `document_type` defaults to `CC`. `first_surname` is optional: when omitted, the surname on record is used. `found: false` when the registry has no record for the document. |
| `/co/runt/citizen-by-plate/v1` 🔔 | `runt_citizen_by_plate` | Live · 10 créditos | `plate` | Look up the current registered owner of a Colombian vehicle in RUNT (Registro Único Nacional de Tránsito) by plate alone, and return that person's citizen record: the driver record, driving licences with categories, traffic-fine standing, procedure requests, driving-aptitude and medical certificates, CUPL registrations, SICOV validations, ANSV payments and identity validation. The owner (document type, number and name) is echoed in `owner`. `found: false` when the plate has no current natural-person owner or the owner has no record. |

### Rama Judicial

Guía: https://docs.usecroma.com/guides/colombia/rama-judicial

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/rama-judicial/cases-by-entity/v1` 🔔 | `rama_judicial_cases_by_entity` | Live · 10 créditos | `name` | Search Colombian judicial cases by entity name. Optional filters narrow by entity type, court code, recent activity, and page. |
| `/co/rama-judicial/cases-by-document/v1` 🔔 | `rama_judicial_cases_by_document` | Live · 10 créditos | `document_number` | List the Colombian court cases a document number (cédula, NIT and others) is a party to. Matches the document itself, so it finds cases registered under a short or misspelled name that a search by name misses. Returns each case's radicado, class, court and whether it is private; pass a radicado to rama_judicial_cases_by_radicado for parties and actions. `document_type` defaults to `CC`. |
| `/co/rama-judicial/cases-by-radicado/v1` 🔔 | `rama_judicial_cases_by_radicado` | Live · 10 créditos | `registration_number` | Resolve a Colombian judicial case by radicado. Returns every public case registered under it with its detail (ponente, tipo, clase and subclase de proceso, recurso, ubicación del expediente, contenido de radicación) and its parties, plus the first 40 actuaciones (actions). |
| `/co/rama-judicial/cases-by-radicado/v1/batch`  | `rama_judicial_cases_by_radicado_batch` | Live · 10 créditos | `items` | Resolve up to 50 Colombian judicial cases by radicado in one request. Returns one result per radicado in input order, each with its own status, so a single bad radicado never fails the batch. Each item counts as one request against your quota. |
| `/co/rama-judicial/emails-search/v1` 🔔 | `rama_judicial_emails_search` | Dataset · 1 crédito | — | Search the Rama Judicial's official email directory: the mailbox of every Colombian despacho judicial and administrative area, with its corporation, specialty, department, city and seccional. Filter by place, kind of office or specialty (case and accents ignored), or resolve a court directly from a case: the first 12 digits of any radicado are the `court_code` of the despacho that holds it, and a full radicado is accepted as-is. Free text reaches the office name, the address itself, and the office's classification and place. Served by Croma (`as_of` says how current the data is). |
| `/co/rama-judicial/emails-by-court/v1` 🔔 | `rama_judicial_emails_by_court` | Dataset · 1 crédito | `court_code` | Resolve the official mailbox of a Colombian court from its 12-digit court code (código de despacho), or directly from a full radicado: its first 12 digits identify the court where the case is filed, so a case number answers "whom do I email about this case" in one call. Returns every account the directory holds for that code, the despacho's own mailbox first, then its service and filing areas. Served by Croma (`as_of` says how current the data is). |

### ReTHUS

Guía: https://docs.usecroma.com/guides/colombia/rethus

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/rethus/health-professional/v1` 🔔 | `rethus_health_professional` | Live · 10 créditos | `document_number` | Check whether a person is registered in Colombia's national register of health professionals (ReTHUS) by document number: their titles and professions, the administrative act authorizing each, the reporting entity, and any social service or sanctions on record. `document_type` defaults to `CC`. Returns `found: false` when the document is not in the register. |

### Registraduría

Guía: https://docs.usecroma.com/guides/colombia/registraduria

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/registraduria/vital-status/v1` 🔔 | `registraduria_vital_status` | Live · 10 créditos | `document_number` | Check a Colombian cédula's vital status. Returns `found: false` if the cédula isn't in the registry; otherwise `status` is `ALIVE` or `DECEASED`. |

### Registraduría Nacional del Estado Civil

Guía: https://docs.usecroma.com/guides/colombia/registro-civil

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/registro-civil/birth-record/v1` 🔔 | `registro_civil_birth_record` | Live · 10 créditos | `first_surname`, `first_name`, `sex`, `birth_date` | Find a Colombian birth civil registry (office, serial, inscription date) by first surname, first name, sex and date of birth. Returns `found: false` when there is no match. |

### Relatoría de la ANCP-CCE

Guía: https://docs.usecroma.com/guides/colombia/ancp-cce

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/ancp-cce/conceptos-search/v1` 🔔 | `ancp_cce_conceptos_search` | Live · 10 créditos | — | Search conceptos (public-procurement legal opinions) from the Relatoría de la ANCP-CCE (Colombia Compra Eficiente) by free text, tema (descriptor), and modification date. Paginated, newest-modified first. Drill into one with `ancp-cce-concepto` for the full text. |
| `/co/ancp-cce/concepto/v1` 🔔 | `ancp_cce_concepto` | Live · 10 créditos | `identifier` | Retrieve one ANCP-CCE concepto by id or slug (e.g. `c-1094-de-2026`): full doctrinal text, dates, subjects and subtopics. `found: false` when nothing matches. |

### Relatoría de la CNDJ

Guía: https://docs.usecroma.com/guides/colombia/cndj

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/cndj/rulings-search/v1` 🔔 | `cndj_rulings_search` | Live · 10 créditos | — | Search disciplinary rulings from the Relatoría de la Comisión Nacional de Disciplina Judicial (CNDJ) by free text or the advanced filters (reporting magistrate, topic, respondent, matter, subtopic, filing year). Returns the matching summaries with their `numero_unico` + `numero_ficha` key; read one in full with `cndj-ruling`. |
| `/co/cndj/ruling/v1` 🔔 | `cndj_ruling` | Live · 10 créditos | `registration_number`, `ficha_number` | Retrieve one CNDJ disciplinary ruling by its `registration_number` + `ficha_number` key: the editorial fields (titulación, descriptores, fuentes normativas, salvamentos) plus the ruling document and its extracted full text when it carries a text layer. `found: false` when no document is stored for that key. |

### SAMAI / Consejo de Estado

Guía: https://docs.usecroma.com/guides/colombia/samai

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/samai/processes/v1` 🔔 | `samai_processes` | Live · 10 créditos | `query` | Search live cases in Colombia's administrative courts (Consejo de Estado, Tribunales Administrativos, Juzgados Administrativos) by case number (`radicado`), party name (`parte`) or case class (`clase`). Returns one page of matches with the reporting magistrate, class, filing date, parties and the official detail link. Every search runs inside one court, named by `corporacion`. For a `radicado` search send the full 23 digits and leave `corporacion` empty: the court is read from the number, the court where the case was filed when it ends in 00 and the court one level up when it ends in 01 or higher (a case on appeal). For `parte` or `clase`, `corporacion` is required: 1100103 is the Consejo de Estado, and SAMAI Corporaciones lists every other code. No results means the case is not in that court, not that it does not exist; pass another `corporacion` to look elsewhere. For what has happened in a case (its actuaciones), use SAMAI Case Actions with the case number. Civil, criminal, labor and family cases are not in SAMAI: use Rama Judicial Cases by Radicado for those. |
| `/co/samai/actions/v1` 🔔 | `samai_actions` | Live · 10 créditos | `registration_number` | Everything about one case in Colombia's administrative courts (Consejo de Estado, Tribunales Administrativos, Juzgados Administrativos), by its 23-digit case number (`registration_number`): its actions (actuaciones), parties and case file. `actions` come newest first, each with its number in the file, date, name, the court's full annotation, state and how many documents it carries; `total` is the whole history and `last_action_date` its latest date, so page with `page` and `per_page` only when you need older actions. `details` is the case file's header: current office and judge, stage, appeal type, court of origin, key dates (filing, appeal, sent for ruling, ruling) and `documents_url`, the official link to the digital file. `parties` lists everyone in the case with their role, lawyers included (`Apo.Demandante`, `Apo.Demandado`). `other_instances` lists the same case in other courts (first instance, earlier appeals) with the `registration_number` and `corporacion` to read each one with this same endpoint. Leave `corporacion` empty: the court is read from the number, the court where the case was filed when it ends in 00 and the court one level up when it ends in 01 or higher (a case on appeal). `found: false` means that court does not hold the case, not that it does not exist; pass another `corporacion` (SAMAI Corporaciones lists the codes) to look elsewhere. A reserved case answers with no actions. Use SAMAI Processes to find a case by party or class first. Civil, criminal, labor and family cases are not in SAMAI: use Rama Judicial for those. |
| `/co/samai/corporaciones/v1` 🔔 | `samai_corporaciones` | Live · 10 créditos | — | Every corporación (despacho) SAMAI exposes, with its code and name. A code scopes a process search. |
| `/co/samai/secciones/v1` 🔔 | `samai_secciones` | Live · 10 créditos | `corporacion` | The secciones (salas) inside one corporación, with their codes and names. |
| `/co/samai-rulings/search/v1` 🔔 | `samai_rulings_search` | Dataset · 1 crédito | — | Search every ruling of the Consejo de Estado dated since December 2021 that its relatoría has titled: sentencias, autos, aclaraciones and salvamentos de voto and conceptos, each with the relatoría's headnotes (descriptors, legal problem and answer, thesis, formal sources, notes), its full text, its document (PDF, or Word for some of the oldest) and the case's page on the court's own site. Free text matches the headnotes, the case number, the parties and the full text. Filter by `chamber`, `type`, `year`, `registration_number` (the radicado), `reporting_judge` (the consejero ponente), `plaintiff`, `defendant` and the ruling date (`from_date`/`to_date`). Served by Croma (`as_of` says how current the data is). |
| `/co/samai-rulings/ruling/v1` 🔔 | `samai_rulings_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one ruling of the Consejo de Estado by its `id` (from a search result): the relatoría's headnotes, the case data, the parties, the ruling's document (PDF, or Word for some of the oldest) and the case's page on the court's own site, with the full text read a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. Served by Croma (`as_of` says how current the data is). |

### SECOP

Guía: https://docs.usecroma.com/guides/colombia/secop

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/secop/process/v1` 🔔 | `secop_process` | Live · 10 créditos | `notice_uid` | Resolve a Colombian public-procurement process (SECOP II) by its OpportunityDetail noticeUID and return the process header, the per-provider award list, and every awarded contract: providers, documents, values, dates, and execution amounts. Sourced from Colombia Compra Eficiente's open data. `found: false` when no process matches the noticeUID. |
| `/co/secop/contract/v1` 🔔 | `secop_contract` | Live · 10 créditos | `contract_id` | Resolve one electronic contract (SECOP II) by its contract id and return the full contract record plus its satellite history: registered additions/modifications, insurance policies (garantías) with insurer and validity, and the delivery plan with planned vs actual progress. `found: false` when no contract matches the id. |
| `/co/secop/processes-search/v1` 🔔 | `secop_processes_search` | Dataset · 1 crédito | — | Search every Colombian public procurement process from SECOP II (2015 onward) and SECOP I (2004 onward) in one place. Full-text over what is being bought, plus filters on the buying entity's NIT, department, modality, contract type, status, UNSPSC category, year, publication-date range, estimated value and whether the process was awarded. Answers in milliseconds and covers both systems at once; use `secop-process` when you have a noticeUID and want one process with its awards and contracts. The `query` also finds a process by the entity's reference (número del proceso). To see who bid on a process, pass its reference or `id` to `secop-bidders-search`; for who won, to `secop-awards-search`; for its published files, to `secop-documents`. |
| `/co/secop/contracts-search/v1` 🔔 | `secop_contracts_search` | Dataset · 1 crédito | — | Search every contract the Colombian state has signed, across SECOP II (2015 onward) and SECOP I (2004 onward), in one shape. Full-text over the contract object and the parties, plus filters on the contractor's document (NIT or cédula, in any of the spellings SECOP prints), the cédula of the contractor's legal representative, the entity NIT, department, sector, contract type, modality, status, UNSPSC category, year, signature-date range and amount. This is the endpoint for "everything this company or person has contracted with the Colombian state". |
| `/co/secop/modifications-search/v1` 🔔 | `secop_modifications_search` | Dataset · 1 crédito | — | Search the changes made to Colombian public contracts after signature: additions, extensions and other modifications, with how much money and how many days each one added. Filter by contract id, platform, year, registration-date range and a minimum added amount, and sort by amount to find the contracts that grew the most after they were awarded. |
| `/co/secop/suppliers-search/v1` 🔔 | `secop_suppliers_search` | Dataset · 1 crédito | — | Search the suppliers registered on SECOP II: who they are, the document they registered under, what category they sell in, where they are, and whether the account is still active. Use it to resolve a company name to its NIT before searching contracts, or to check that a contractor is a registered supplier at all. |
| `/co/secop/bidders-search/v1` 🔔 | `secop_bidders_search` | Dataset · 1 crédito | — | Search who bid on Colombian procurement processes, including the bidders that lost. Filter by process (its id from a process search, the entity's reference such as `CCENEG-101-01-2026`, or its noticeUID) or by a bidder's document to see either everyone who competed for one contract, or every process a company has bid on. This is the only published view of how contested a tender actually was. |
| `/co/secop/sanctions-search/v1` 🔔 | `secop_sanctions_search` | Dataset · 1 crédito | — | Search the fines and sanctions Colombian public entities have imposed on their contractors: who was sanctioned, under which contract, for how much, and when the sanction became final. Filter by the contractor's document, the entity's NIT, the year or a publication-date range. |
| `/co/secop/plans-search/v1` 🔔 | `secop_plans_search` | Dataset · 1 crédito | — | Search the Plan Anual de Adquisiciones each Colombian public entity publishes: the budget it expects to spend that year and the thresholds it will buy under, published before it buys any of it. Filter by entity NIT, department, year or platform to see what an entity intends to procure rather than what it already has. |
| `/co/secop/profile/v1` 🔔 | `secop_profile` | Dataset · 1 crédito | `document` | Everything Colombian public procurement knows about one NIT or cédula, in a single call: the SECOP II supplier account if there is one, how many contracts it has signed and the largest of them, how many awards it has won, how many processes it has bid on, every sanction against it, and, when the document belongs to a public entity, what it has bought. Start here for any question about a company or a person; the searches are for paging past what this returns. |
| `/co/secop/awards-search/v1` 🔔 | `secop_awards_search` | Dataset · 1 crédito | — | Search every award made on a Colombian procurement process on SECOP II: which provider won, how much of the award was theirs, and when. The processes dataset keeps one row per process, so a framework agreement that awarded thousands of providers shows only one there; this is where all of them are. Filter by the provider's document to see everything a company has been awarded, as opposed to what it went on to sign. |
| `/co/secop/documents/v1` 🔔 | `secop_documents` | Live · 10 créditos | `process_id` | List the files an entity published on a SECOP II procurement process: notices, tender terms, prior studies, addenda, resolutions, forms and annexes, each with its name, kind, size, upload date and a `document_id`. Takes the entity's reference (e.g. `CCENEG-101-01-2026`), a noticeUID, a portfolio id or a process id, and covers every phase of the tender. Pass a `document_id` to `secop-document` to read the file. Files an entity attached to a public message of the process are not listed here. |
| `/co/secop/document/v1` 🔔 | `secop_document` | Live · 10 créditos | `document_id` | Read one file published on SECOP II by its `document_id` (from `secop-documents`): returns the text of the file, page count, and a link to Croma's kept copy of the original. Long texts are read in ranges with `offset` and `limit`. Send `query` with a few words to get the passages that hold them in `matches[]`, each with a `viewer_url` that opens the original on that passage, highlighted: link it when you quote the file. A scanned PDF or a file that is not a document (a spreadsheet, an archive) answers with the links and no text; `text_status` says which. Costs 20 credits. |
| `/co/secop/process-record/v1` 🔔 | `secop_process_record` | Dataset · 1 crédito | `record_id` | Read one procurement process by the platform-prefixed `id` a SECOP search returned (e.g. `secop_ii:CO1.REQ.1234567`). Works for SECOP I and SECOP II alike and answers in milliseconds; for the live view of a SECOP II process with its per-provider awards and awarded contracts attached, use `secop-process` with the noticeUID instead. |
| `/co/secop/contract-record/v1` 🔔 | `secop_contract_record` | Dataset · 1 crédito | `record_id` | Read one contract by the platform-prefixed `id` a SECOP search returned (e.g. `secop_ii:CO1.PCCNTR.4168447`). Works for SECOP I and SECOP II alike and answers in milliseconds; for the live view of a SECOP II contract with its additions, guarantees and delivery plan attached, use `secop-contract` with the contract id instead. |

### SIATA

Guía: https://docs.usecroma.com/guides/colombia/siata

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/siata/v1` ⚠️ | `siata_conditions` | Live · 10 créditos | — | Live environmental conditions for the Aburrá Valley (Medellín metropolitan area) from SIATA: per-station weather (temperature, humidity, wind, pressure), rainfall (accumulated + intensity), and air quality (24h PM2.5 + ICA index). All inputs optional: an empty body returns every station; pass `latitude` + `longitude` (with optional `radius_km`, default 10) to get only nearby stations, nearest first with `distance_km` populated. Coverage is the Medellín metro area only. |
| `/co/siata-geoportal/weather/v1` 🔔 | `siata_geoportal_weather` | Live · 10 créditos | — | Current weather at every SIATA station in the Aburrá Valley (Medellín metropolitan area): temperature, humidity, wind, pressure, an hourly 12-hour series per station, and the valley's UV index with today's hourly series. All inputs optional: an empty body returns every station; pass `latitude` + `longitude` (with optional `radius_km`, default 10) for nearby stations nearest first, or `municipality` / `station_code` to narrow. Coverage is the Medellín metro area only. |
| `/co/siata-geoportal/weather-series/v1` 🔔 | `siata_geoportal_weather_series` | Live · 10 créditos | `station_code` | Minute-by-minute weather at one SIATA station in the Aburrá Valley (Medellín metropolitan area): temperature, humidity, wind speed and pressure over the last hour at one-minute resolution (`window: "1h"`, the default) or the last six hours at five-minute resolution (`window: "6h"`), with the source's means and temperature percentiles. `station_code` is required; codes come from the weather endpoint. Returns `found: false` for an unknown station. |
| `/co/siata-geoportal/river-levels/v1` 🔔 | `siata_geoportal_river_levels` | Live · 10 créditos | — | Current river, stream and storm-sewer water levels for the Aburrá Valley (Medellín metropolitan area) from SIATA: per-station level in metres against the station's flood thresholds (with a derived status), the highest and mean level over the last three hours, the source's alert colour and level, six trailing windows, basin morphology and land cover. `include_series` adds a per-minute 3-hour series. All inputs optional: an empty body returns every station; pass `latitude` + `longitude` (with optional `radius_km`, default 10) for nearby stations nearest first, or `municipality` / `station_code` to narrow. Coverage is the Medellín metro area only. |
| `/co/siata-geoportal/rainfall/v1` 🔔 | `siata_geoportal_rainfall` | Live · 10 créditos | — | Rain at every SIATA gauge in the Aburrá Valley (Medellín metropolitan area): whether it is raining now and the source's extreme-rain flag, rain accumulated over seven trailing windows (5 minutes to 30 days), and monthly totals for the current year with each month's data availability. All inputs optional: an empty body returns every gauge; pass `latitude` + `longitude` (with optional `radius_km`, default 10) for nearby gauges nearest first, or `municipality` / `station_code` to narrow. Coverage is the Medellín metro area only. |
| `/co/siata-geoportal/air-quality/v1` 🔔 | `siata_geoportal_air_quality` | Live · 10 créditos | — | Current air quality at SIATA's reference stations in the Aburrá Valley (Medellín metropolitan area): 24-hour PM2.5 and PM10, 8-hour ozone and CO, 1-hour NO2 and SO2, each as a concentration with Colombia's numeric air-quality index (ICA) and its category, plus the pollutant driving each station's index. All inputs optional: an empty body returns every station; pass `latitude` + `longitude` (with optional `radius_km`, default 10) for nearby stations nearest first, or `municipality` / `station_code` to narrow. Coverage is the Medellín metro area only. |
| `/co/siata-geoportal/citizen-sensors/v1` 🔔 | `siata_geoportal_citizen_sensors` | Live · 10 créditos | — | The citizen-science PM2.5 sensor network of the Aburrá Valley (Medellín metropolitan area), about 230 low-cost sensors: PM2.5 over the last hour, the daily air-quality index (ICA) with its category, whether each sensor is reporting, and its data recovery over 24 hours and 15 days. All inputs optional: an empty body returns every sensor; pass `latitude` + `longitude` (with optional `radius_km`, default 10) for nearby sensors nearest first, or `municipality` / `station_code` to narrow. Indicative data; use the air-quality endpoint for the reference network. |
| `/co/siata-geoportal/forecast/v1` 🔔 | `siata_geoportal_forecast` | Live · 10 créditos | — | SIATA's two-day weather forecast for the Aburrá Valley (Medellín metropolitan area), per municipality and, for Medellín, per zone: daily maximum and minimum temperature and the likelihood of rain for each part of the day (early morning, morning, afternoon, night). Pass `municipality` to get one municipality; an empty body returns every zone. Issued once a day. |
| `/co/siata-geoportal/alerts/v1` 🔔 | `siata_geoportal_alerts` | Live · 10 créditos | — | Official notices from SIATA, the early-warning system of the Aburrá Valley (Medellín metropolitan area): title, plain-text description, validity dates and audience. Returns the active notices; pass `include_past: true` for every notice on record, most recent first. |
| `/co/siata-geoportal/seismic-events/v1` 🔔 | `siata_geoportal_seismic_events` | Live · 10 créditos | — | The last earthquakes recorded by SIATA's accelerograph and seismograph network in the Aburrá Valley (Medellín metropolitan area): per station, the most recent events with magnitude, epicentre, depth and what the station measured (peak ground acceleration and Mercalli intensity on accelerographs, peak ground velocity on seismographs). All inputs optional: an empty body returns every station; pass `latitude` + `longitude` (with optional `radius_km`, default 10) for nearby stations nearest first, or `municipality` / `station_code` to narrow. |
| `/co/siata-geoportal/cameras/v1` 🔔 | `siata_geoportal_cameras` | Live · 10 créditos | — | SIATA's camera network in the Aburrá Valley (Medellín metropolitan area), about 90 cameras pointed at river gauges, the sky, underpasses and the boundary layer, each with the URL of its latest snapshot. All inputs optional: pass `latitude` + `longitude` (with optional `radius_km`, default 10) for nearby cameras nearest first, or `type` (`nivel`, `cielo`, `deprimido`, `capa_limite`) to keep one kind. |

### SIC

Guía: https://docs.usecroma.com/guides/colombia/sic-normativa

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/sic-normativa/regulations-search/v1` 🔔 | `sic_normativa_regulations_search` | Dataset · 1 crédito | — | Search the normative register of Colombia's Superintendencia de Industria y Comercio (SIC): the laws and decrees it applies, its resoluciones, circulares, the títulos of the Circular Única, its doctrina, draft resolutions and appointments, about 7,600 acts. Free text matches the title and the Superintendencia's summary. Filter by `kind` (as the register files it: `Resoluciones`, `Circulares`, `Títulos Circular única`, `Leyes`, `Decretos`, `Doctrina`, ...), `topic` (its area, e.g. `Protección al Consumidor`), the date of issue and the date of publication. Each result carries Croma's copy of every attached file. Served by Croma (`as_of` says how current the data is). |
| `/co/sic-normativa/regulation/v1` 🔔 | `sic_normativa_regulation` | Dataset · 1 crédito | `regulation_id` | Retrieve one act from the normative register of Colombia's Superintendencia de Industria y Comercio (SIC) by its `id` from a search result or its `official_url`: its kinds, area, dates, the Superintendencia's summary, Croma's copy of every attached file and the link to the act in the register. |
| `/co/sic-normativa/bulletins-search/v1` 🔔 | `sic_normativa_bulletins_search` | Dataset · 1 crédito | — | Search the Boletín Jurídico of Colombia's Superintendencia de Industria y Comercio (SIC): the decisions and concepts its Oficina Asesora Jurídica highlights since 2019, by area (consumer protection, personal data, industrial property, competition, jurisdictional matters, technical regulations), plus the conceptos it publishes alongside. Free text matches the title, the summary and the tags. Filter by `section` (`bulletin` or `opinion`), `topic` and the date of publication. Each result carries the Superintendencia's summary and Croma's copy of the underlying document. Served by Croma (`as_of` says how current the data is). |
| `/co/sic-normativa/bulletin/v1` 🔔 | `sic_normativa_bulletin` | Dataset · 1 crédito | `bulletin_id` | Retrieve one item of the Boletín Jurídico of Colombia's Superintendencia de Industria y Comercio (SIC), or one of its conceptos, by its `id` from a search result or its `official_url`: its section, area, tags, date, the Superintendencia's summary, Croma's copy of the underlying document and the link to the item on its site. |

### SIC Acts

Guía: https://docs.usecroma.com/guides/colombia/sic-actos

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/sic-actos/acts-search/v1` 🔔 | `sic_actos_acts_search` | Dataset · 1 crédito | — | Search every administrative act and judgment in the register of Colombia's Superintendencia de Industria y Comercio (SIC) since 2014: about 144,000 resoluciones of its investigations and 136,000 sentencias of its jurisdictional delegation. Free text matches the full text, the parties' names, the decisions and the office. Filter by `party_document_number` (a NIT or cédula of any party or representative), `case_number` (the radicado), `office`, `type` (`resolution`, `judgment`) and the date of the act (`issued_from`/`issued_to`). Each result carries the parties with their identification and Croma's copy of the act's document. Served by Croma (`as_of` says how current the data is). |
| `/co/sic-actos/act/v1` 🔔 | `sic_actos_act` | Dataset · 1 crédito | `act_id` | Retrieve one administrative act or judgment from the register of Colombia's Superintendencia de Industria y Comercio (SIC) by its `id` from a search result: its full text, number, date, office, case, decisions, parties with their identification and Croma's copy of its document. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### SIC Industrial Property Gazette

Guía: https://docs.usecroma.com/guides/colombia/sic-gazette

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/sic-gazette/entries-search/v1` 🔔 | `sic_gazette_entries_search` | Dataset · 1 crédito | — | Search every entry of the Gaceta de la Propiedad Industrial of Colombia's Superintendencia de Industria y Comercio (SIC) since July 2016: trademark applications, collective marks, territorial extensions, slogans, registrations, cancellation decisions and rulings; invention patents, utility models, PCT national phases and layout designs; industrial designs. Free text matches the sign or title, the applicant, the owner, the agent and the file number. Filter by `file_number` (matched from the start), `domain`, `section`, `issue_number`, `status`, `nice_class` and the publication date (`from_date`/`to_date`). Each result carries the issue and section, the file number, the filing date, the sign or title, the Nice classes, the priorities, the status, the parties and the classification, with Croma's copy of the issue's workbook. Served by Croma from its copy of the gazette (`as_of` says how current the data is). |
| `/co/sic-gazette/issues-search/v1` 🔔 | `sic_gazette_issues_search` | Dataset · 1 crédito | — | List the issues of the Gaceta de la Propiedad Industrial of Colombia's Superintendencia de Industria y Comercio (SIC) since July 2016, one row per issue and part (`trademarks`, `patents`, `designs`), newest first, filtered by part and publication date (`from_date`/`to_date`). Each carries its number, publication date, sections, entry count and Croma's copy of the workbook the Superintendencia published. Served by Croma from its copy of the gazette (`as_of` says how current the data is). |
| `/co/sic-gazette/issue/v1` 🔔 | `sic_gazette_issue` | Dataset · 1 crédito | `number`, `domain` | Retrieve one issue of the Gaceta de la Propiedad Industrial of Colombia's Superintendencia de Industria y Comercio (SIC) by its `number` and part (`domain`: `trademarks`, `patents` or `designs`): its publication date, sections, entry count, when the workbook was generated and Croma's copy of the workbook the Superintendencia published. Served by Croma from its copy of the gazette (`as_of` says how current the data is). |

### SIC Sanctions

Guía: https://docs.usecroma.com/guides/colombia/sic-sanctions

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/sic-sanctions/sanctions-search/v1` 🔔 | `sic_sanctions_sanctions_search` | Dataset · 1 crédito | — | Search every final (en firme) fine Colombia's Superintendencia de Industria y Comercio (SIC) has imposed through its consumer-protection investigations directorate since 2013: about 4,000 fines with the case, the resolution, the date, the party fined, the amount in pesos, the conduct and the sector. Free text matches the party, the conduct and the sector. Filter by `party` (the name, matched from the start), `sector`, `case_number`, `resolution_number` and the date of the resolution (`issued_from`/`issued_to`). Served by Croma (`as_of` says how current the data is). |

### SIC Trámites

Guía: https://docs.usecroma.com/guides/colombia/sic-tramites

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/sic-tramites/case/v1` 🔔 | `sic_tramites_case` | Live · 10 créditos | `year`, `case_number`, `document_number` | Read one filing (radicado) at Colombia's Superintendencia de Industria y Comercio (SIC), the way one of its parties reads it: give the `year` and `case_number` of the radicado (plus `case_control` when it has one) and the `document_type` and `document_number` of one of its parties. Returns every action (consecutivo) with its procedure (trámite), event, action, direction, date and sender or addressee, plus the administrative acts (autos, sentencias, resoluciones) issued in the filing. With `include_documents` (the default) every document of every action and every act is listed with `source_document_url`, the Superintendencia's own link to the file (documents are not copied; open the link to read one); a long filing can take a few minutes, so set `include_documents: false` when only the actions are needed. `document_type` defaults to `NIT`. `found: false` when the filing does not exist or the document is not one of its parties': the Superintendencia does not tell the two apart. A number that was joined to another filing answers `found: true` with no actions and `parent_case`, the filing it now belongs to: look that filing up with the same document to read its actions. |

### SIC, Registro de la Propiedad Industrial

Guía: https://docs.usecroma.com/guides/colombia/sic-ip

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/sic-ip/trademarks-search/v1` 🔔 | `sic_ip_trademarks_search` | Dataset · 1 crédito | — | Search Colombia's trademark register (SIC), about 0.9 million cases filed since 1930, by words of the sign or the owner's name, narrowed by `status` (as the register words it, e.g. `Registrada`), `nice_class` (1-45), `certificate_number` and the filing date (`from_date`/`to_date`). Each result carries the file number, certificate, sign, status, vigencia, owners, Nice classes, gazette and the label. Read one case in full with `sic_ip_trademark`. Served by Croma from its copy (`as_of` says how current it is). |
| `/co/sic-ip/patents-search/v1` 🔔 | `sic_ip_patents_search` | Dataset · 1 crédito | — | Search Colombia's patent register (SIC): inventions, utility models, PCT national phases and layout designs, by words of the title or the owner's name, narrowed by `status` and the filing date (`from_date`/`to_date`). Each result carries the file number, grant number, title, filing date, status, owners and the characteristic figure. Read one case in full with `sic_ip_patent`. Served by Croma from its copy (`as_of`). |
| `/co/sic-ip/designs-search/v1` 🔔 | `sic_ip_designs_search` | Dataset · 1 crédito | — | Search Colombia's industrial design register (SIC) by words of the title or the owner's name, narrowed by `status` and the filing date (`from_date`/`to_date`). Each result carries the file number, registration number, title, filing date, status, owners and the characteristic figure. Read one case in full with `sic_ip_design`. Served by Croma from its copy (`as_of`). |
| `/co/sic-ip/resolutions-search/v1` 🔔 | `sic_ip_resolutions_search` | Dataset · 1 crédito | — | Search every resolution and oficio Colombia's industrial-property office (SIC) has sent out since 2016 in trademark, patent and design cases (grants, refusals, oppositions, cancellations, transfers, licences, security interests, requirements) by words of the document type or the parties notified, narrowed by `file_number` (the case or the main case it belongs to), `kind` (`resolucion` or `oficio`) and the date it was sent (`from_date`/`to_date`). Each result carries the number, type, act date, the case numbers, the parties with their notification and ejecutoria dates and the PDF. Served by Croma from its copy (`as_of`). |
| `/co/sic-ip/trademark/v1` 🔔 | `sic_ip_trademark` | Lookup · 10 créditos | `file_number` | Read one Colombian trademark case in full by its file number (expediente, e.g. `SD2026/0066943`): status and dates, certificate and vigencia, the sign and its label, each Nice class with its goods and services, every party (owner, applicant, agent, contact) with identification number and address, the full procedural history, linked oppositions, transfers and other requests, and every document of the file with Croma's copy. Answers from Croma's copy within a day of the last read (`served_from`, `checked_at`); `found: false` when the register has no trademark under the number. Find numbers with `sic_ip_trademarks_search`. |
| `/co/sic-ip/patent/v1` 🔔 | `sic_ip_patent` | Lookup · 10 créditos | `file_number` | Read one Colombian patent case in full by its file number (e.g. `NC2026/0006185`): status and dates, grant, title, abstract, technology sector, every party (applicant, inventor, agent, contact) with identification number and address, the public specification, the procedural history, linked requests and every document of the file with Croma's copy. Answers from Croma's copy within a day of the last read; `found: false` when the register has no patent under the number. Find numbers with `sic_ip_patents_search`. |
| `/co/sic-ip/design/v1` 🔔 | `sic_ip_design` | Lookup · 10 créditos | `file_number` | Read one Colombian industrial design case in full by its file number (e.g. `NC2026/0004592`): status and dates, registration, title, Locarno classes, every party (applicant, designer, agent, contact) with identification number and address, the figures, the procedural history and every document of the file with Croma's copy. Answers from Croma's copy within a day of the last read; `found: false` when the register has no design under the number. Find numbers with `sic_ip_designs_search`. |
| `/co/sic-ip/trademarks-by-owner/v1` 🔔 | `sic_ip_trademarks_by_owner` | Live · 10 créditos | `document_number` | List every Colombian trademark case of one owner or applicant, by NIT or cédula as the register records it (with or without the NIT's check digit): the file number, certificate, sign, status, vigencia, owners, Nice classes, gazette and the filing date, read from the register now. A portfolio of hundreds of marks takes up to a minute. `found: false` when the register knows no party under the number. Read any case in full with `sic_ip_trademark`. |

### SICAAC

Guía: https://docs.usecroma.com/guides/colombia/sicaac

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/sicaac/insolvency-cases/v1` 🔔 | `sicaac_insolvency_cases` | Live · 10 créditos | `document_number` | Look up Colombian natural-person insolvency cases by document number. `document_type` defaults to `CC` (Cédula de Ciudadanía). |

### SIDN Rama Judicial

Guía: https://docs.usecroma.com/guides/colombia/sidn

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/sidn/norms-search/v1` 🔔 | `sidn_norms_search` | Dataset · 1 crédito | — | Search the norms catalogued by the library system of Colombia's judiciary (SIDN): laws, decrees, resolutions, acuerdos, legislative acts, bills, circulars and directives from 1866 on. Search by the words of the text (`query`), or filter by `type`, `number`, `year` or the date issued. Each result carries the norm's designation, epigraph, issuing body, official publication, topics, the documents the catalogue ties to it (legislative history, amendments, repeals, rulings) and a copy of the published document. With `query`, each result also carries `matches`: the passages of the document that answer, verbatim, with the article they stand in. Answer and cite from `matches`; to read further send the result's `id` to the norm endpoint. Nothing has to be downloaded, and `document_url` is the link to give a reader. |
| `/co/sidn/norm/v1` 🔔 | `sidn_norm` | Dataset · 1 crédito | `norm_id` | Retrieve one norm of the catalogue of Colombia's judiciary (SIDN) by its `id` from a search result, with its text: the designation, epigraph, issuing body, official publication, topics, the documents the catalogue ties to it (legislative history, amendments, repeals, rulings), and the document's text itself, so nothing has to be downloaded. `content` holds the text from `offset` (read on with `next_offset`), or one article whole when `article` is sent; `articles` lists the articles the document has. `document_url` is the link to give a reader. |

### SIGEP II

Guía: https://docs.usecroma.com/guides/colombia/sigep

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/sigep/servants-search/v1` 🔔 | `sigep_servants_search` | Dataset · 1 crédito | — | Search Colombia's SIGEP II directory of public servants and contractors by names, entity or city, and narrow by `department`, `municipality`, `entity_code` (an entity's SIGEP code) or `employment_type` (`servidor_publico` or `contratista`). Each result has the person's hoja de vida `id`, name, employment type, entity, contact phone and the place of the post. Served by Croma from its daily copy of the whole directory (`as_of` says how current it is). |
| `/co/sigep/servant/v1` 🔔 | `sigep_servant` | Lookup · 10 créditos | `servant_id` | Read one person's hoja de vida in Colombia's SIGEP II directory by the `servant_id` from SIGEP II People Search: current post, entity and office, contact details, place of birth, education, work history, contracts in force with their object and value, and the entity's salary scale. Asked hojas de vida are kept and served from Croma's copy for 7 days (`checked_at`, `served_from`). Returns `found: false` when the id is not in the directory. |
| `/co/sigep/entities-search/v1` 🔔 | `sigep_entities_search` | Dataset · 1 crédito | — | Search the SIGEP II directory of Colombian state entities by name, and narrow by `department`, `municipality` or `order` (`nacional` or `territorial`). Each entity carries its `entity_id`, SIGEP code, NIT, legal nature, order, sector, administrative level, location and coordinates, and contact details. An empty `query` lists every entity. Served by Croma from its daily copy (`as_of`). |
| `/co/sigep/entity/v1` 🔔 | `sigep_entity` | Dataset · 1 crédito | `entity_id` | Read one Colombian state entity's record in SIGEP II by the `entity_id` from SIGEP II Entities Search: everything the search returns plus the career systems its posts belong to, its salary regimes and kinds of employment. Returns `found: false` when the id is not in the directory. |

### SIMEV

Guía: https://docs.usecroma.com/guides/colombia/simev

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/simev/shareholders/v1` 🔔 | `simev_shareholders` | Dataset · 1 crédito | `document_number` | Principal shareholders a Colombian securities issuer reported to the Superintendencia Financiera, by NIT: each holder's identity document, name, nationality, shares and share per class (ordinary, privileged, preferred) at a June or December cut-off, plus the issuer's share register summary. Latest cut-off by default, or a given one; every cut-off on record is listed. Covers the roughly 110 registered issuers with a published list, most of the country's banks among them. Served by Croma (`as_of` says how current the data is), brought up to date weekly. |

### SIMIT

Guía: https://docs.usecroma.com/guides/colombia/simit

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/simit/account-status/v1` 🔔 | `simit_account_status` | Live · 10 créditos | `document_number` | Look up a SIMIT (Sistema Integrado de Información sobre Multas y Sanciones por Infracciones de Tránsito) account status by vehicle plate or by a person's identification number. Returns outstanding comparendos and multas (each with the offending party, infraction codes and descriptions, traffic authority, department, amounts, the infraction's date and time, the notification date, and the discount/payment projections), the account totals, any payment agreements (acuerdos de pago), and driving courses (cursos viales). A number registered under more than one document type (a company's NIT that was also entered as a cédula) returns every holder in `holders` and the fines of all of them, each attributed in `offender`; pass `document_type` (e.g. `NIT`) to get one holder only. `is_plate` reports whether the value was matched as a plate. `clear: true` means nothing outstanding (no comparendos, multas or payment agreements). |

### SIRNA

Guía: https://docs.usecroma.com/guides/colombia/sirna

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/sirna/lawyer/v1` 🔔 | `sirna_lawyer` | Lookup · 10 créditos | `document_number` | Read a person in Colombia's Registro Nacional de Abogados (Consejo Superior de la Judicatura) by identity document (`document_type` `CC`, `CE` or `PPT`, default `CC`, and `document_number`): whether they are registered as a lawyer, full name, the registration (date entered, status such as `VIGENTE`, observations where sanctions are recorded) and each professional card or temporary license with its number, issue date, status and observations, plus the certificate of good standing the register issued (number, verification code and Croma's copy of the signed PDF). found: false when the certificate states the person is not registered as a lawyer; that certificate is returned too. Kept and served from Croma's copy for 30 days (`checked_at`, `served_from`). Async job; most calls finish inline. |
| `/co/sirna/card/v1` 🔔 | `sirna_card` | Live · 10 créditos | `card_number` | Check a Colombian lawyer's professional card (tarjeta profesional) by its number (`card_number`): the holder's first and last names, the card's status (e.g. `Vigente`) and whether the plastic card was reported lost. found: false when the register knows no card under the number. |

### SNIES

Guía: https://docs.usecroma.com/guides/colombia/snies

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/snies/programs-search/v1` 🔔 | `snies_programs_search` | Dataset · 1 crédito | — | Search every higher-education program registered with Colombia's Ministerio de Educación (SNIES), active and closed: by words in the program's name, its degree or the institution's name (`query`), `institution_code`, `status`, `level` (e.g. `maestria`, `doctorado`) and the date it entered the register (`from_date`, `to_date`). Each result has the SNIES code, institution, level, modality, the latest registro calificado or accreditation (resolution, dates, term), the registration date and the places it is offered. Use it to check whether a claimed degree program existed. Most recently registered first. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/co/snies/program/v1` 🔔 | `snies_program` | Dataset · 1 crédito | `program_code` | One higher-education program registered with Colombia's Ministerio de Educación (SNIES), by its SNIES code: name, degree awarded, status (Activo or Inactivo, with the reason it closed), institution, level, modality, the latest registro calificado or accreditation (resolution, dates, term), the date it entered the register and every place it is offered. `found: false` when no program has the code. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/co/snies/graduates-search/v1` 🔔 | `snies_graduates_search` | Dataset · 1 crédito | — | Degrees awarded by each higher-education program in Colombia, per year since 2001, as reported to the Ministerio de Educación (SNIES): by `program_code`, `institution_code`, `year` or a range (`from_year`, `to_year`). Each result is one program, institution and year with the number of degrees, the split by semester and by sex, and the places the program is offered. Use it with `snies-programs-search` to check whether a program had graduates in the year someone claims. An empty result means none were reported, not that none were awarded. Most recent year first. Served by Croma (`as_of` says how current the data is), brought up to date weekly. |
| `/co/snies/institutions-search/v1` 🔔 | `snies_institutions_search` | Dataset · 1 crédito | — | Search every higher-education institution registered with Colombia's Ministerio de Educación (SNIES), active and inactive: by name (`query`), `status` and `sector` (`oficial` or `privado`). Each result has the SNIES code, NIT, main institution or branch, legal nature, carácter académico, domicile, the act that created it, its high-quality accreditation and the number of programs in force. By name. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/co/snies/institution/v1` 🔔 | `snies_institution` | Dataset · 1 crédito | `institution_code` | One higher-education institution registered with Colombia's Ministerio de Educación (SNIES), by its SNIES code: name, status, NIT, main institution or branch, legal nature, sector, carácter académico, domicile, the act that created it, its high-quality accreditation and where it operates. `found: false` when no institution has the code. Served by Croma (`as_of` says how current the data is), brought up to date daily. |

### Superfinanciera

Guía: https://docs.usecroma.com/guides/colombia/superfinanciera

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/superfinanciera/regulations-search/v1` 🔔 | `superfinanciera_regulations_search` | Dataset · 1 crédito | — | Search every Circular Externa, Carta Circular and Resolución the Superintendencia Financiera de Colombia has issued since 2005, across all kinds and years at once. Filter by free text over the official description, by `kind`, `year`, exact `number` (with or without leading zeros), the `bulletin` it was published in, and the date it was issued (`issued_from`/`issued_to`). Results come back newest first with the Superintendencia's own description of what each act does and a link to the act itself. Served by Croma (`as_of` says how current the data is). |
| `/co/superfinanciera/regulation/v1` 🔔 | `superfinanciera_regulation` | Dataset · 1 crédito | `regulation_id` | Retrieve one act of the Superintendencia Financiera de Colombia by its `regulation_id` from the search results (e.g. `ce:2026:7` for Circular Externa 007 de 2026, `cc:2026:56`, `res:2026:1195`), with its official description, the date it was issued, the bulletin it was published in and a link to the act. |
| `/co/superfinanciera/complaints/v1` 🔔 | `superfinanciera_complaints` | Live · 10 créditos | `document_number`, `filing_number` | Return the action history of a specific jurisdictional complaint filed against a person or entity at Colombia's Superfinanciera. |

### Superfinanciera Doctrina

Guía: https://docs.usecroma.com/guides/colombia/superfinanciera-doctrine

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/superfinanciera-doctrine/search/v1` 🔔 | `superfinanciera_doctrine_search` | Dataset · 1 crédito | — | Search the Superintendencia Financiera de Colombia's doctrine and case-law catalog: every concepto it has issued since 1994 (the Superintendencia Bancaria's before 2005), every ruling of its Delegatura para Funciones Jurisdiccionales, and the high-court rulings it catalogues as jurisprudencia financiera. Free text matches the number, case file number, title, summary, subject descriptors and full text. Filter by `collection`, `year`, `number`, `registration_number` (expediente or radicado), `issuer`, `topic`, the date (`from_date`/`to_date`) and `text_status`. Each result links to its entry in the Superintendencia's catalog and to the document. Served by Croma (`as_of` says how current the data is). |
| `/co/superfinanciera-doctrine/entry/v1` 🔔 | `superfinanciera_doctrine_entry` | Dataset · 1 crédito | `entry_id` | Retrieve one document of the Superintendencia Financiera de Colombia's doctrine and case-law catalog by the `id` from the search results: its full text where the document carries text, the SFC's summary and subject descriptors, the number, the date, the issuer, the case file number, and links to its entry in the catalog and to the document itself. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### Superintendencia del Subsidio Familiar

Guía: https://docs.usecroma.com/guides/colombia/ssf

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/ssf/affiliation-history/v1` 🔔 | `ssf_affiliation_history` | Live · 10 créditos | `document_number`, `first_surname`, `birth_date` | A person's affiliation history to Colombia's Cajas de Compensación Familiar (CCF) over the last four years, from the Superintendencia del Subsidio Familiar, by document number, first surname and date of birth. One call covers every caja. Returns the person's name, document type and affiliate type, one row per month with the caja and the employer, and a copy of the report PDF. found: false when the three do not match a person together. Async job; most calls finish inline. |

### Supersociedades

Guía: https://docs.usecroma.com/guides/colombia/supersociedades

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/supersociedades/shareholders/v1` 🔔 | `supersociedades_shareholders` | Live · 10 créditos | `document_number` | Shareholders or partners a Colombian company declared in the notes of its annual financial statements filed with the Superintendencia de Sociedades, by NIT: each holder's name, identity document, shares and percentage, plus the foreign investors, subsidiaries, associates and officers (legal representatives, accountant, revisor fiscal) declared in the same filing. Latest fiscal year by default, or a given year. Only companies that file with the Superintendencia (about 30,000 a year) are covered. |
| `/co/supersociedades/financial-statements/v1` 🔔 | `supersociedades_financial_statements` | Live · 10 créditos | `document_number` | Annual financial statements a Colombian company has filed with the Superintendencia de Sociedades, by NIT: income statement, balance sheet and cash flow per fiscal year, plus the company identity from the filing cover. One filing per year (the preferred entry point, latest re-submission), newest first, up to 10 years. Figures come as filed, in the unit the filing declares. |
| `/co/supersociedades/companies-search/v1` 🔔 | `supersociedades_companies_search` | Dataset · 1 crédito | — | Every company that files annual financial statements with Colombia's Superintendencia de Sociedades (about 30,000 a year since fiscal 2015), searchable by name, fiscal year, macrosector (`construccion`, `comercio`, `manufactura`, ...), CIIU section, division or code, department, region, supervision status and minimum revenue. Each result is one filing: NIT, name, activity, location, supervision status, employees, and the headline figures (revenue, profit, assets, liabilities, equity, cash flows, ratios, ranking) in thousands of COP. Largest revenue first. One filing per company and year unless `include_all_filings` is true. Served by Croma (`as_of` says how current the data is); the latest year is searched when `fiscal_year` is 0. |
| `/co/supersociedades/company/v1` 🔔 | `supersociedades_company` | Dataset · 1 crédito | `document_number` | A company's whole history of filings with the Superintendencia de Sociedades by NIT: every fiscal year since 2015, newest first, each with its activity, location, supervision status and headline figures (revenue, profit, assets, liabilities, equity, cash flows, ratios, ranking) in thousands of COP. The preferred filing of each year comes first. Served by Croma (`as_of` says how current the data is). |
| `/co/supersociedades/filing-statements/v1` 🔔 | `supersociedades_filing_statements` | Dataset · 1 crédito | `document_number` | The full financial statements of one filing with the Superintendencia de Sociedades, by NIT and fiscal year (the latest by default): the filing cover (objeto social, corporate form, status, revisor fiscal and opinion, reporting unit), every line of the statement of financial position, the income statement, other comprehensive income and the cash flow statement with the previous year's restatement, the statement of changes in equity by component, the cash breakdown and the Superintendencia's financial indicators. Figures in thousands of COP. Served by Croma (`as_of` says how current the data is). |
| `/co/supersociedades/ownership-search/v1` 🔔 | `supersociedades_ownership_search` | Dataset · 1 crédito | — | Find the filings with the Superintendencia de Sociedades that declare a given person or company: by the identity document or NIT of a shareholder, an officer (legal representative, accountant, revisor fiscal) or a related company (subsidiary, associate, joint venture), optionally by role, company name and fiscal year. Each result is one filing's declared parties: shareholders with shares and percentage, foreign investors, subsidiaries, associates, joint ventures, officers and investor classes. Newest filing first. Served by Croma (`as_of` says how current the data is). |
| `/co/supersociedades/filing-ownership/v1` 🔔 | `supersociedades_filing_ownership` | Dataset · 1 crédito | `document_number` | The parties one filing with the Superintendencia de Sociedades declares, by NIT and fiscal year (the latest by default): shareholders or partners with identity document, shares and percentage, foreign investors, subsidiaries, associates and joint ventures with their NIT, the legal representatives, accountant and revisor fiscal, and the classes of investor. Served by Croma (`as_of` says how current the data is). |
| `/co/supersociedades/filing-disclosures/v1` 🔔 | `supersociedades_filing_disclosures` | Dataset · 1 crédito | `document_number` | The disclosure notes of one filing with the Superintendencia de Sociedades, by NIT and fiscal year (the latest by default), whole: property, plant and equipment, intangibles, leases, payables and receivables by age, revenue by activity, expenses, provisions, impairment, biological assets, investment property, the anti-money-laundering questionnaire of the Circular Básica Jurídica (five yes/no answers, also lifted as fields), and a parent's consolidated summary. Each note keeps every concept and member as filed. Served by Croma (`as_of` says how current the data is). |
| `/co/supersociedades/insolvency-processes-search/v1` 🔔 | `supersociedades_insolvency_processes_search` | Dataset · 1 crédito | — | Every insolvency process a company reports in its annual filings with the Superintendencia de Sociedades (reorganización, liquidación judicial, acuerdos de reestructuración, concordatos, liquidación obligatoria, validación judicial), searchable by NIT, company name, process type, whether still open and admission date range. Each result is one process as the latest filing reports it: type, stage, origin, admission and closing dates. Most recently admitted first. Served by Croma (`as_of` says how current the data is). |
| `/co/supersociedades/largest-companies-search/v1` 🔔 | `supersociedades_largest_companies_search` | Dataset · 1 crédito | — | The 10,000 largest companies in Colombia each fiscal year since 2021, as the Superintendencia de Sociedades publishes them, whichever superintendencia supervises them (Supersociedades, Superfinanciera, Supersalud, Superservicios, Supertransporte, Supervigilancia): searchable by name, year, macrosector, supervisor, CIIU and department. Each result is one company in one year: NIT, name, supervisor, region, department, city, CIIU, macrosector, rank, and revenue, profit, assets, liabilities and equity in billions of COP. By rank. Served by Croma (`as_of` says how current the data is); the latest year is searched when `fiscal_year` is 0. |
| `/co/supersociedades/supervised-entities-search/v1` 🔔 | `supersociedades_supervised_entities_search` | Dataset · 1 crédito | — | The roster of entities under the supervision of Colombia's Superintendencia de Sociedades at each year-end since 2021 (about 32,000 a year), searchable by name, NIT, standing (inspección, vigilancia, control, nueva) and department. Each result is one entity at one corte: NIT and check digit, name, standing, and the judicial notification address, department, city and email. Served by Croma (`as_of` says how current the data is); the latest corte is searched when `fiscal_year` is 0. |

### Supersociedades Baranda Virtual

Guía: https://docs.usecroma.com/guides/colombia/supersociedades-baranda

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/supersociedades-baranda/publications-search/v1` 🔔 | `supersociedades_baranda_publications_search` | Dataset · 1 crédito | — | Everything the Superintendencia de Sociedades has published on its Baranda Virtual since 2024 (estados, traslados, avisos, sentencias, autos, edictos and publicidad of every delegatura and intendencia regional), searchable by the NIT or cédula of the company or person it is about, by words of its name, subject or trámite, by list, dependencia, radicado, expediente and date. Each result carries the trámite, the dates, the company, the source's viewer link and our copy of the radicado's files. An estado row is the list itself; to search what the notified autos say, use `supersociedades_baranda_decisions_search`. Served by Croma from its copy (`as_of` says how current it is). |
| `/co/supersociedades-baranda/publication/v1` 🔔 | `supersociedades_baranda_publication` | Dataset · 1 crédito | `filing_id` | One radicado as the Superintendencia de Sociedades published it on its Baranda Virtual: every list it appeared under (estado, traslado, aviso, ...), with the trámite, the dates, the company or person it is about, the source's viewer link and our copy of its files. Served by Croma from its copy of the publications since 2024. |
| `/co/supersociedades-baranda/decisions-search/v1` 🔔 | `supersociedades_baranda_decisions_search` | Dataset · 1 crédito | — | Search the full text of the autos (court orders) the Superintendencia de Sociedades notifies in its daily estados since 2024: procedimientos mercantiles (corporate and commercial disputes, where it acts as a court), reorganización, liquidación judicial, intervención and its six intendencias regionales. Use it to find how the Superintendencia has recently ruled on a legal issue (write `query` in Spanish legal wording, e.g. `levantamiento de medidas cautelares poseedor`, `nulidad por indebida notificación`, `desestimación de la personalidad jurídica`), to follow every decision in a company's insolvency by NIT, or to read a day's estados without opening PDFs (`from_date` = `to_date`). Each result is one auto, newest notified first: the company or parties, the process, the asunto, the expediente and case number, the court officer, the dates, the estado line that notified it, the opening of what it orders, and our copy of the PDF. Results carry no full text: call `supersociedades_baranda_decision` with a result's `filing_id` to read the reasoning. Served by Croma from its copy (`as_of` says how current it is). |
| `/co/supersociedades-baranda/decision/v1` 🔔 | `supersociedades_baranda_decision` | Dataset · 1 crédito | `filing_id` | One auto (court order) of the Superintendencia de Sociedades by its radicado, with its full text: the antecedentes, the Superintendencia's reasoning with the norms and precedents it cites, and what it orders, plus the company or parties, the process, the expediente, the court officer, the dates, the estado that notified it and our copy of the PDF. Use it after `supersociedades_baranda_decisions_search` to read a decision worth citing, or with a radicado taken from an estado. Served by Croma from its copy of the autos notified since 2024. |
| `/co/supersociedades-baranda/company-file/v1` 🔔 | `supersociedades_baranda_company_file` | Live · 10 créditos | `document_number` | A company's or person's file at the Superintendencia de Sociedades, read live from its Baranda Virtual by NIT or cédula: its standing (inspección, vigilancia, control), situation (activa, reorganización, liquidación, ...), stage, cause, activity and domicile; its legal representatives, auditors and accountants; and, ten per page, the decisions (providencias) the Superintendencia issued in its processes and what was filed into them (entradas), newest first (the viewer link of a radicado comes with the filing read by its number). Asynchronous: the source needs a verification per request. |
| `/co/supersociedades-baranda/company-search/v1` 🔔 | `supersociedades_baranda_company_search` | Live · 10 créditos | `query` | Companies and persons the Superintendencia de Sociedades holds a file on, by words of their name or sigla, read live from its Baranda Virtual: NIT, name, type, supervision standing, situation, stage, activity and domicile of each match. Asynchronous: the source needs a verification per request. |
| `/co/supersociedades-baranda/filing/v1` 🔔 | `supersociedades_baranda_filing` | Live · 10 créditos | `filing_id` | One radicado of the Superintendencia de Sociedades read live from its Baranda Virtual: the trámite, the process, the dates, the company or person it is about, the source's viewer link, and the other radicados of the same expediente. Asynchronous: the source needs a verification per request. |

### Supersociedades Relatoría

Guía: https://docs.usecroma.com/guides/colombia/supersociedades-relatoria

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/supersociedades-relatoria/documents-search/v1` 🔔 | `supersociedades_relatoria_documents_search` | Dataset · 1 crédito | — | The Superintendencia de Sociedades' conceptos jurídicos (since 1993) and the sentencias of its Delegatura de Procedimientos Mercantiles, searchable by words over the title, subject and full text, by kind, thesaurus descriptor, subject, party NIT or cédula, radicado, case number, year and date. Each result carries the descriptors, the parties and the dates; the `document` endpoint returns the full text, the legal sources, the problemas jurídicos and the sentencia's parts. Served by Croma from its copy (`as_of` says how current it is). |
| `/co/supersociedades-relatoria/document/v1` 🔔 | `supersociedades_relatoria_document` | Dataset · 1 crédito | `id` | One concepto jurídico or sentencia of the Superintendencia de Sociedades by its identifier, whole: the full text as the relatoría transcribed it, the legal sources and citations, the parties, the problemas jurídicos with the doctrinal positions on them, and the sentencia split in its parts (facts, claims, considerations, resolution). Served by Croma from its copy. |
| `/co/supersociedades-relatoria/historical-rulings-search/v1` 🔔 | `supersociedades_relatoria_historical_rulings_search` | Dataset · 1 crédito | — | The ruling files the Superintendencia de Sociedades keeps on its portal, one PDF each: about 18,000 autos and sentencias of the insolvency delegatura (2012-2021) and about 330 of the mercantile delegatura (2012-2019), searchable by words over the title, description, case and subject, by collection, category, year and date, each with the Superintendencia's metadata and our copy of the file. Served by Croma from its copy. |
| `/co/supersociedades-relatoria/opinion-files-search/v1` 🔔 | `supersociedades_relatoria_opinion_files_search` | Dataset · 1 crédito | — | The conceptos of the Superintendencia de Sociedades as its portal publishes them, one PDF each: about 13,000 conceptos jurídicos of its legal office and about 900 conceptos contables since 2013, searchable by words over the title and epígrafe, by collection, consecutivo, year, whether the Superintendencia marks them as vigente, and date, each with our copy of the file. The consecutivo joins a concepto jurídico to its full text in `documents-search`. Served by Croma from its copy. |
| `/co/supersociedades-relatoria/bulletins-search/v1` 🔔 | `supersociedades_relatoria_bulletins_search` | Dataset · 1 crédito | — | The bulletins of the Superintendencia de Sociedades: the monthly Boletín de Conceptos Jurídicos since 2010 and the Boletín de Conceptos Contables by semester of its legal office, plus the mercantile delegatura's compilations (the six volumes of its Boletín de Jurisprudencia and the four Libros de Jurisprudencia Societaria), searchable by words over the title and summary, by series and date, each with our copy of the PDF where the Superintendencia hosts it. Served by Croma from its copy. |
| `/co/supersociedades-relatoria/notices-search/v1` 🔔 | `supersociedades_relatoria_notices_search` | Dataset · 1 crédito | — | The notices the Superintendencia de Sociedades publishes on its portal since 2006: avisos of agentes interventores, reorganizations, judicial and mandatory liquidations, liquidations by adjudication, special proceedings and general insolvency matters, each with its text and our copy of its files; and the autos of civil courts on insolvency processes, which the Superintendencia lists for about a week and this copy keeps. Searchable by words over the title and text, by kind and date. Served by Croma from its copy. |
| `/co/supersociedades-relatoria/notice/v1` 🔔 | `supersociedades_relatoria_notice` | Dataset · 1 crédito | `id` | One notice of the Superintendencia de Sociedades' portal by its identifier, with its text and our copy of its files. Served by Croma from its copy. |

### TransMilenio

Guía: https://docs.usecroma.com/guides/colombia/transmilenio

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/transmilenio/stops-search/v1` 🔔 | `transmilenio_stops_search` | Dataset · 1 crédito | — | Search the stops and stations of Bogotá's public transport network (TransMilenio, feeders, SITP zonal buses, TransMiCable) by name or code, by the route that serves them (`B10`, `C25`), or near a point (latitude, longitude and radius in metres, nearest first). Each stop carries its location, accessibility, its platforms and every route that stops there. Schedule data refreshed daily. |
| `/co/transmilenio/stop/v1` 🔔 | `transmilenio_stop` | Dataset · 1 crédito | `stop_id` | One stop or station of Bogotá's public transport network by its `stop_id`: name, code, location, accessibility, platforms and every route that stops there, plus the station a platform belongs to. |
| `/co/transmilenio/stop-departures/v1` 🔔 | `transmilenio_stop_departures` | Dataset · 1 crédito | `stop_id` | The scheduled departures from a stop or station of Bogotá's public transport network, for today or any date, from now or a given time, across every route or one (`B10`): time, route, destination and minutes from now. Weekends and public holidays follow their own timetable, and trips past midnight are included. For buses already on their way, use stop-arrivals. |
| `/co/transmilenio/routes-search/v1` 🔔 | `transmilenio_routes_search` | Dataset · 1 crédito | — | Search the routes of Bogotá's public transport network by code (`B10`, `G43`) or destination, by system (`troncal`, `alimentador`, `dual`, `zonal_urbano`, `zonal_complementario`, `zonal_especial`, `transmicable`), or by a stop they serve. Each route carries its colour, number of stops, trips a week, first and last departures and its timetables. |
| `/co/transmilenio/route/v1` 🔔 | `transmilenio_route` | Dataset · 1 crédito | `route_id` | One route of Bogotá's public transport network by its `route_id`: its timetables, first and last departures, and every sequence of stops it runs in order, with each stop's location and scheduled minutes from the start. With `include_geometry`, each sequence carries its path as a GeoJSON LineString for a map. |
| `/co/transmilenio/vehicles/v1` 🔔 | `transmilenio_vehicles` | Live · 10 créditos | — | Where the buses and cable cars of Bogotá's public transport network are right now: position, speed, route, trip and the stop each one is at or heading to, updated about every 20 seconds. Filter by route (`B10`) or around a point (latitude, longitude, radius in metres, nearest first). |
| `/co/transmilenio/stop-arrivals/v1` 🔔 | `transmilenio_stop_arrivals` | Live · 10 créditos | `stop_id` | The vehicles of Bogotá's public transport network about to reach a stop or station, live: route, destination, predicted arrival time, minutes away and delay against the timetable, updated about every 20 seconds. Pair it with stop-departures for the rest of the day's timetable. |
| `/co/transmilenio/alerts/v1` 🔔 | `transmilenio_alerts` | Live · 10 créditos | — | The service alerts of Bogotá's public transport network in force now: detours, closed stops, reduced service and delays, with their cause, effect, text, active period and the routes and stops affected. Filter by route (`B10`) or stop. |

### Trámites SUIT

Guía: https://docs.usecroma.com/guides/colombia/suit

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/suit/procedures-search/v1` 🔔 | `suit_procedures_search` | Dataset · 1 crédito | — | Search every procedure (trámite) Colombia's public entities offer in the national register of procedures (SUIT), national and territorial. Free text matches the name, the entity, the purpose and the full information, requirements and fees included. Filter by `order` (`national` or `territorial`), `entity_code`, and the DANE `department_code` and `municipality_code`. Each result links to the procedure on gov.co. Served by Croma (`as_of` says how current the data is). |
| `/co/suit/procedure/v1` 🔔 | `suit_procedure` | Dataset · 1 crédito | `procedure_id` | Retrieve one procedure (trámite) of Colombia's national register of procedures (SUIT) by its número único, e.g. `44` or `T44`, or by its gov.co link: its entity, whether it can be done online, and its full information as markdown, with every step, document, condition, channel, form and fee, the time to obtain, exceptions, legal basis and points of service. `modified_at` says when the entity last updated it. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### UPRA Rural Land Prices

Guía: https://docs.usecroma.com/guides/colombia/upra

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/upra/land-prices-search/v1` 🔔 | `upra_land_prices_search` | Dataset · 1 crédito | — | Search UPRA's map of commercial prices of rural agricultural land in Colombia: about 179,000 zones in 18 departments, each with its price range in pesos per hectare (`min_price_cop_per_ha`, `max_price_cop_per_ha`), the year of the study (2015-2023), its market category, area and polygon. Requires `municipality_code` (DANE, 5 digits) or `department_code` (2 digits); narrow by `min_price_per_hectare` (ranges starting at or above) and `max_price_per_hectare` (ranges ending at or below). Most expensive first. Not an appraisal of any one property. Find the zone under a coordinate with `upra_land_price_by_point`. Served by Croma (`as_of` says how current the data is). |
| `/co/upra/land-price-by-point/v1` 🔔 | `upra_land_price_by_point` | Live · 10 créditos | `latitude`, `longitude` | Find the commercial price range of rural agricultural land at a point in Colombia (`latitude`, `longitude`, WGS84) from UPRA's land-market map: the zone that covers the point, with its price range in pesos per hectare, the year of the study, its market category, area and polygon. Land outside the market (urban zones, indigenous reserves, parks, páramos) comes back as a zone with `price_status: excluded` and the reason; `found: false` outside the 18 departments UPRA has studied and where no zone covers the point. Not an appraisal of any one property. |

### VUCE

Guía: https://docs.usecroma.com/guides/colombia/vuce

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/co/vuce/tariff/v1` 🔔 | `vuce_tariff` | Lookup · 10 créditos | `tariff_code` | Retrieve what importing goods into Colombia under one 10-digit subpartida arancelaria requires, from VUCE: the subpartida's description, import regime and whether it needs a prior import license, status, tariff decree and license validity in months, every entity that must approve the import (visto bueno) with its full name, prior requirement, norms and notes, and the minimum description the import declaration must carry, split into sections and fields. Also returns the heading and 6-digit HS code, for joining with trade data. The first ask of a subpartida reads VUCE; later asks within 7 days answer from Croma's stored answer (`served_from`). An unknown subpartida returns `found: false`. |

## Perú

### APESEG

Guía: https://docs.usecroma.com/guides/peru/apeseg-soat

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/pe/apeseg/soat/v1` 🔔 | `apeseg_soat` | Live · 10 créditos | `plate` | Look up a vehicle plate's SOAT (mandatory traffic-accident insurance) certificate history from APESEG (Asociación Peruana de Empresas de Seguros). `has_active_soat: true` means a currently valid (VIGENTE) certificate exists, returned as `active`; `certificates` lists the full history. `found: false` when the plate has no SOAT record. |

### Municipalidad Provincial del Callao

Guía: https://docs.usecroma.com/guides/peru/callao-papeletas

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/pe/callao/papeletas/v1` 🔔 | `callao_papeletas` | Live · 10 créditos | `plate` | List the outstanding traffic tickets (papeletas) registered against a vehicle plate in the province of Callao, issued by the Municipalidad Provincial del Callao. `has_papeletas: false` means the plate has no outstanding tickets on record. When tickets exist, `papeletas` lists each one (code, ticket number, infraction date, amount, installment) and `total` is the sum of the outstanding amounts in PEN. |

### OECE Contrataciones Abiertas

Guía: https://docs.usecroma.com/guides/peru/oece

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/pe/oece/processes-search/v1` 🔔 | `oece_processes_search` | Dataset · 1 crédito | — | Search Peru's public-procurement procedures (SEACE, published by OECE) by free text over title and description, buyer RUC, awarded supplier RUC, department, category (goods/services/works), procedure type, publication-date window and last-modified date. Newest first, pages of up to 50. Served by Croma (`as_of` says how current the data is), covering procedures published from 2020. |
| `/pe/oece/process/v1` 🔔 | `oece_process` | Dataset · 1 crédito | `ocid` | Resolve one Peruvian public-procurement procedure (SEACE, published by OECE) by its OCDS id and return the full record: buyer, estimated value, items with their stage, bidding documents, awards with suppliers, and contracts. `found: false` when there is no procedure with that id. Served by Croma (`as_of` says how current the data is), covering procedures published from 2020. |

### RREE

Guía: https://docs.usecroma.com/guides/peru/rree

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/pe/rree/foreigner-cards/v1` 🔔 | `rree_foreigner_cards` | Live · 10 créditos | `document_number` | Verify a Peruvian foreigner identity card (carné de extranjería) by its 8-digit card number: names, nationality, immigration status, and expiration. `found: false` when no card matches. |

### SAT Lima

Guía: https://docs.usecroma.com/guides/peru/sat-lima

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/pe/sat-lima/account-status/v1` 🔔 | `sat_lima_account_status` | Live · 10 créditos | `document_number` | Look up outstanding debt owed to the SAT de Lima (Servicio de Administración Tributaria de Lima) for a person, company, or vehicle. Pass `document_type` (`dni`, `ruc`, `placa`, `papeleta`, `cod_administrado`, or `compromiso`; defaults to `dni`) plus `document_number`. Returns each outstanding item (taxes such as impuesto vehicular / predial / arbitrios, traffic tickets, administrative fines, and payment commitments) with its group, reference, amount, status, and relevant dates, plus the account total. `clear: true` means nothing is outstanding. |
| `/pe/sat-lima/capturas/v1` 🔔 | `sat_lima_capturas` | Live · 10 créditos | `plate` | Check whether a vehicle plate has an outstanding capture order (orden de captura) in the province of Lima, issued by the SAT de Lima (Servicio de Administración Tributaria de Lima) for unpaid tax debt or traffic tickets. `has_capture_order: false` means the plate has no capture order on record. When an order exists, `orders` lists each one with the fields the source reports. |

### SBS

Guía: https://docs.usecroma.com/guides/peru/sbs-soat

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/pe/sbs/soat/v1` 🔔 | `sbs_soat` | Live · 10 créditos | `plate` | Look up a Peruvian vehicle plate's SOAT, CAT and vehicle insurance reports from SBS (Superintendencia de Banca, Seguros y AFP), Peru's banking and insurance regulator, in one call. The top level is SOAT (mandatory traffic-accident insurance): `accident_count` (accidents covered in the last 5 years), `policies` (issuing company, vehicle class/use, accidents per policy, policy/certificate number, coverage window, status VIGENTE/VENCIDA/ANULADA, annulment date and reason, rectification date), `has_active_soat` with the current policy as `active`, and `coverages`. `vehicle_insurance` is the private Seguro Vehicular report with the same policy shape and `has_active_policy`. `cat` is the CAT report (certificates AFOCATs issue to public transport vehicles), with `certificates`, `has_active_cat` and `coverages`. `found: false` at any level means that report has nothing on record for the plate. |

### SUNARP

Guía: https://docs.usecroma.com/guides/peru/sunarp

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/pe/sunarp/registry-search/v1` 🔔 | `sunarp_registry_search` | Live · 10 créditos | `office`, `registry_area`, `number` | Search one SUNARP registry office (e.g. `LIMA`) and registry (`vehicles`, `real_estate`, `legal_entities`, ...) by partida, plate or ficha number. Returns the matching partidas with their zone, office and status; for vehicles also the plate and vehicle status. Pass a `partida_number` to `sunarp-registry-entry` for its inscriptions and pages. `found: false` when nothing matches. |
| `/pe/sunarp/registry-entry/v1` 🔔 | `sunarp_registry_entry` | Live · 10 créditos | `office`, `registry_area`, `partida_number` | Read one SUNARP partida: its inscriptions (asientos), newest first, with act, date, title and section, the older cards and book folios it continues from, and every page as a PDF we keep (`document_url`). Take `office`, `registry_area` and `partida_number` from a `sunarp-registry-search` result. `found: false` when the office has no such partida; `has_images: false` when SUNARP shows no pages for it (vehicle partidas: for a vehicle's characteristics and owners use `sunarp-vehicular-vehicle-by-plate`). |
| `/pe/sunarp-vehicular/vehicle-by-plate/v1` 🔔 | `sunarp_vehicular_vehicle_by_plate` | Live · 10 créditos | `plate` | Look up a vehicle in SUNARP's vehicle registry by plate: make, model, model year, color, engine number, serial number and VIN, plate in force and previous plate, status, annotations summary, theft alert, current owners (names) and the registry office and partida number. Includes a stored copy of the record SUNARP returned. `found: false` when no vehicle has that plate. |

### SUNAT

Guía: https://docs.usecroma.com/guides/peru/sunat

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/pe/sunat/ruc/v1` 🔔 | `sunat_ruc` | Live · 10 créditos | `ruc` | Look up a Peruvian taxpayer's full record by RUC (11 digits). `found: false` when the RUC is not registered. |
| `/pe/sunat/document/v1` 🔔 | `sunat_document` | Live · 10 créditos | `document_number` | Look up a Peruvian taxpayer's full record by identity document (DNI, carné de extranjería, passport, or diplomatic card). `found: false` when no taxpayer matches. |
| `/pe/sunat/name/v1` 🔔 | `sunat_name` | Live · 10 créditos | `name` | Search Peruvian taxpayers by name or razón social. Returns up to 30 matches (SUNAT's cap). |

### SUTRAN

Guía: https://docs.usecroma.com/guides/peru/sutran-infracciones

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/pe/sutran/infracciones/v1` 🔔 | `sutran_infracciones` | Live · 10 créditos | `plate` | Look up the infraction documents (papeletas and other actos) on record for a vehicle plate from SUTRAN (Superintendencia de Transporte Terrestre de Personas, Carga y Mercancías), Peru's national road-transport authority. `has_infractions: false` means the plate has no infractions on record. When infractions exist, `infractions` lists each one (document number, type, date, infraction code, classification). |

### Tribunal Constitucional

Guía: https://docs.usecroma.com/guides/peru/tribunal-constitucional

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/pe/tribunal-constitucional/rulings-search/v1` 🔔 | `tribunal_constitucional_rulings_search` | Dataset · 1 crédito | — | Search every resolution the Tribunal Constitucional del Perú has published since 1996: sentencias, autos and sentencias interlocutorias. Free text matches the case file number, the resolution number and the full text. Filter by `type`, `proceeding_type` (`AA` amparo, `HC` hábeas corpus, `HD` hábeas data, `AC` cumplimiento, `AI`/`PI` inconstitucionalidad, `CC` competencial, `Q` queja), `chamber`, `registration_number` (the expediente), `year` and the publication date (`from_date`/`to_date`). Each result links to the document on the court's own site. Served by Croma (`as_of` says how current the data is). |
| `/pe/tribunal-constitucional/ruling/v1` 🔔 | `tribunal_constitucional_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one resolution of the Tribunal Constitucional del Perú by its `id` from a search result (e.g. `2026/05005-2025-HC.pdf`) or its `official_url`: its full text, the case file number, the kind of resolution and of proceeding, the chamber and the link to the document on the court's own site. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### Tribunal del Servicio Civil

Guía: https://docs.usecroma.com/guides/peru/servir-tsc

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/pe/servir-tsc/resolutions-search/v1` 🔔 | `servir_tsc_resolutions_search` | Dataset · 1 crédito | — | Search every resolution Peru's Tribunal del Servicio Civil (SERVIR) has issued since 2010, across both chambers. Free text matches the resolution number, the entity, the tribunal's summary and the full text. Filter by `chamber` (`primera_sala` or `segunda_sala`), `resolution_number`, `year` and the session date (`from_date`/`to_date`). Each result links to the document as published. Served by Croma (`as_of` says how current the data is). |
| `/pe/servir-tsc/resolution/v1` 🔔 | `servir_tsc_resolution` | Dataset · 1 crédito | `resolution_id` | Retrieve one resolution of Peru's Tribunal del Servicio Civil by its `id` from a search result (e.g. `7586381`) or its `page_url`: its full text, the number, the chamber, the session date, the entity, the case file, the employment regime, the subject and the tribunal's summary. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

## México

### Banco de México

Guía: https://docs.usecroma.com/guides/mexico/banxico

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/banxico/circulars/v1` 🔔 | `banxico_circulars` | Live · 10 créditos | — | The chronological index of every circular and disposición issued by Banco de México (1,200+ entries back to 1969), each with subject, abrogation status, and which base circular it modifies. One row per index entry: a circular amending several bases appears once per base. Optional `year` filters one year. Paged, 100 per page; drill into one with `banxico-circular`. |
| `/mx/banxico/circular/v1` 🔔 | `banxico_circular` | Live · 10 créditos | `number` | One Banco de México circular in full, by its `number`: subject, obligated entities, the consolidated (compiled) text PDF, the original text PDF with its DOF date, and every modification with dates and PDFs. Amendment circulars have no page of their own: looking one up returns the amended base circular (its `number` says which), whose modifications list carries the requested número. |

### CJF Sentencias

Guía: https://docs.usecroma.com/guides/mexico/cjf-sentencias

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/cjf-sentencias/search/v1` 🔔 | `cjf_sentencias_search` | Live · 10 créditos | `query` | Full-text search over the public-version rulings of Mexico's federal courts. Choose a match mode (exact phrase, at least one word, except a word, or a range of words apart) and optionally bound by ruling date. Returns rulings with their court, subject matter, topic and summary; read one ruling's document and text with `cjf-sentencias-ruling` (pass its `ruling_id`), or the case record with `cjf-sentencia`. |
| `/mx/cjf-sentencias/sentencia/v1` 🔔 | `cjf_sentencias_sentencia` | Live · 10 créditos | `neun` | Retrieve one federal ruling's record by its NEUN: issuing court, expediente and internal control numbers, tipo de asunto, and the record section by section, and the rulings the case holds, each with the `ruling_id` to read its document. Returns `found: false` when the NEUN is unknown, and `restricted: true` when the source withholds the case's record for legal reasons. |
| `/mx/cjf-sentencias/ruling/v1` 🔔 | `cjf_sentencias_ruling` | Live · 10 créditos | `ruling_id` | Retrieve one federal ruling's public-version document and its text by `ruling_id` (from the search or the case record). Returns Croma's copy of the document, the text (a range with `offset` and `limit`), and, when `query` is set, the passages where those words appear, each with a `viewer_url` that opens the document on that passage. Returns `found: false` when the source has no document for the ruling. |

### CNBV

Guía: https://docs.usecroma.com/guides/mexico/cnbv

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/cnbv/regulations/v1` 🔔 | `cnbv_regulations` | Live · 10 créditos | — | The CNBV's current regulatory catalog (~113 normas: leyes, disposiciones de carácter general including the Circular Única de Bancos, circulares, acuerdos, reglas), each with type, DOF publication date, applicable sectors, and the official PDF. Optional `query` filters by name. Paged, 50 per page. Norms with a `regulation_id` have modification history via `cnbv-regulation-history`. |
| `/mx/cnbv/regulation-history/v1` 🔔 | `cnbv_regulation_history` | Live · 10 créditos | `regulation_id` | Every modifying resolución and annex for one CNBV norma (by `regulation_id` from `cnbv-regulations`), each with its DOF date and official PDF. The Circular Única de Bancos alone carries 180+ modifications. |

### CNSF

Guía: https://docs.usecroma.com/guides/mexico/cnsf

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/cnsf/provisions-search/v1` 🔔 | `cnsf_provisions_search` | Dataset · 1 crédito | — | Search Mexico's insurance and surety rulebook in full: every artículo of the Ley de Instituciones de Seguros y de Fianzas (LISF), and every disposición, anexo, anexo transitorio and transitional provision of the Circular Única de Seguros y de Fianzas (CUSF), plus the documentation the circular points to. Filter by free text, `instrument`, `kind`, exact `number`, `chapter_number`, `source_circular` (which Circular Modificatoria introduced a transitional provision), and when the containing chapter was last amended (`amended_from`/`amended_to`). Results come back in reading order with the complete text. Served by Croma (`as_of` says how current the data is). |
| `/mx/cnsf/provision/v1` 🔔 | `cnsf_provision` | Dataset · 1 crédito | `provision_id` | Retrieve one provision of Mexico's insurance and surety rulebook by its `provision_id` from the search results (e.g. `cusf:disp:3.1.2`, `lisf:art:41`, `cusf:anexo:14.2.1-a`), with its full text and the chapter it sits in. |
| `/mx/cnsf/amendments/v1` 🔔 | `cnsf_amendments` | Dataset · 1 crédito | — | Track how Mexico's Circular Única de Seguros y de Fianzas has changed: every Circular Modificatoria the commission has published since 2014, most recent first, with what it changed, the chapters and annexes it touched, and the Diario Oficial publication behind it. Filter by free text, by `chapter_number`, and by publication window. |

### Cámara de Diputados

Guía: https://docs.usecroma.com/guides/mexico/diputados

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/diputados/federal-laws/v1` 🔔 | `diputados_federal_laws` | Live · 10 créditos | — | The Cámara de Diputados catalog of federal laws and codes (315+), each with its official name, abbreviation, original DOF publication date, most recent reform date, consolidated PDF/DOC text, and whether it is still in force. Optional `query` filters by name or abbreviation. Paged, 100 per page; drill into one with `diputados-federal-law`. |
| `/mx/diputados/federal-law/v1` 🔔 | `diputados_federal_law` | Live · 10 créditos | `law_id` | One Mexican federal law in full by its `law_id`: current consolidated text (PDF/DOC), original DOF publication with its scan, and every reform decree that amended it, newest first, each with its DOF date, headline, documents, and any fe de erratas. |
| `/mx/diputados/federal-regulations/v1` 🔔 | `diputados_federal_regulations` | Live · 10 créditos | — | The Cámara de Diputados catalog of federal reglamentos (135+), each with its DOF publication date, consolidated text, whether it is still in force, and an inline history of reforms, annual amount updates, erratas and vigencia notices. Optional `query` filters by name. Paged, 50 per page. |
| `/mx/diputados/law-reforms/v1` 🔔 | `diputados_law_reforms` | Live · 10 créditos | — | Every reform decree published in the DOF in one year, from the Cámara de Diputados reform log: the decree prose, the canonical actions it takes (reforman, adicionan, derogan, abrogan, expiden...), and every law it touches. One entry per publication day; a single day can bundle several instruments. Defaults to the current year. Paged, 50 decrees per page. |

### DOF

Guía: https://docs.usecroma.com/guides/mexico/dof

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/dof/publications-by-date/v1` 🔔 | `dof_publications_by_date` | Live · 10 créditos | `date` | Everything published in Mexico's official federal gazette (Diario Oficial de la Federación) on a given date: decrees, law reforms, and regulator disposiciones across the morning, evening, and extraordinary editions, each with its issuing branch and agency. The gazette is organised by day, so a date is the only way in; it publishes the decree that created or amended a law, never the consolidated current text of one. For that, use `diputados-federal-law`. The index reaches back to 1917, while machine-readable text starts with the 1973 volume: `has_text: true` marks publications retrievable with `dof-publication`, and every entry carries `scan_url` for the official scanned page. |
| `/mx/dof/publication/v1` 🔔 | `dof_publication` | Live · 10 créditos | `publication_id` | Retrieve one publication from Mexico's official federal gazette (DOF) by id, including its plain text when the publication is machine-readable. Publications range from a few hundred characters to entire decrees, so the text is returned in character ranges: `content.total_length` is the full size, and when `content.has_more` is true request the next range with `offset: content.next_offset`. Anything published before the 1973 volume is held only as a scan and returns `is_image_only: true` with `content: null`, its metadata, and `scan_url` for the official scanned page. This returns one gazette publication, not the consolidated text of a law; for that use `diputados-federal-law`. |

### Fiscalía General de Justicia de la Ciudad de México

Guía: https://docs.usecroma.com/guides/mexico/fiscalias

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/fiscalias/cdmx/bulletins/v1` 🔔 | `fiscalia_cdmx_bulletins` | Live · 10 créditos | — | Browse the public press bulletins (comunicados) of the Mexico City prosecutor, most recent first, paged with `page` (10 per page). Each bulletin carries its comunicado `code`, date, headline, and summary. These are public press releases, not a criminal-record database: a name in a bulletin is an indicio, never proof, and procedural stage must not be read as a conviction. |

### Fiscalía General de Justicia del Estado de México

Guía: https://docs.usecroma.com/guides/mexico/fiscalias

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/fiscalias/edomex/bulletins/v1` 🔔 | `fiscalia_edomex_bulletins` | Live · 10 créditos | — | Browse the public press bulletins (comunicados) of the Estado de México prosecutor, most recent first; page forward with `page` until `has_more` is false. Each bulletin carries its comunicado `code`, date, headline, and a link to the full document. These are public press releases, not a criminal-record database: a name in a bulletin is an indicio, never proof, and procedural stage must not be read as a conviction. |

### Fiscalía General de Justicia del Estado de Nuevo León

Guía: https://docs.usecroma.com/guides/mexico/fiscalias

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/fiscalias/nuevoleon/bulletins/v1` 🔔 | `fiscalia_nuevoleon_bulletins` | Live · 10 créditos | — | Search the public press bulletins (comunicados) of the Nuevo León prosecutor. Free-text `query` searches the corpus; omit it for the most recent. Each bulletin carries its date, headline, and summary. These are public press releases, not a criminal-record database: a name in a bulletin is an indicio, never proof, and procedural stage must not be read as a conviction. |

### Fiscalía General de Justicia del Estado de Zacatecas

Guía: https://docs.usecroma.com/guides/mexico/fiscalias

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/fiscalias/zacatecas/bulletins/v1` 🔔 | `fiscalia_zacatecas_bulletins` | Live · 10 créditos | — | Browse the public press bulletins (comunicados) of the Zacatecas state prosecutor, most recent first; page forward with `page` until `has_more` is false. Each bulletin announces one procedural event (arrest, imputation, conviction, sentence) and carries the full text. These are public press releases, not a criminal-record database: a name in a bulletin is an indicio, never proof, and procedural stage must not be read as a conviction. |

### Fiscalía General de la República

Guía: https://docs.usecroma.com/guides/mexico/fiscalias

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/fiscalias/fgr/bulletins/v1` 🔔 | `fiscalia_fgr_bulletins` | Live · 10 créditos | — | Browse the public press bulletins (comunicados) of the federal prosecutor (FGR), most recent first; page forward with `page` until `has_more` is false. Each item carries its bulletin `code`, `scope` (national or state), date, and headline, and links to the full comunicado. These are public press releases, not a criminal-record database: a name in a bulletin is an indicio, never proof, and procedural stage must not be read as a conviction. |

### Fiscalía General del Estado de Chiapas

Guía: https://docs.usecroma.com/guides/mexico/fiscalias

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/fiscalias/chiapas/bulletins/v1` 🔔 | `fiscalia_chiapas_bulletins` | Live · 10 créditos | — | Browse the public press bulletins (comunicados) of the Chiapas state prosecutor, most recent first; page forward with `page` until `has_more` is false. Each bulletin carries its comunicado number, classification, date, headline, and summary. These are public press releases, not a criminal-record database: a name in a bulletin is an indicio, never proof, and procedural stage must not be read as a conviction. |

### Fiscalía General del Estado de Chihuahua

Guía: https://docs.usecroma.com/guides/mexico/fiscalias

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/fiscalias/chihuahua/bulletins/v1` 🔔 | `fiscalia_chihuahua_bulletins` | Live · 10 créditos | — | Search the public press bulletins (comunicados) of the Chihuahua state prosecutor. Free-text `query` searches the corpus; omit it for the most recent. Optional `from_date`/`to_date` bound the range. Each bulletin announces one procedural event (arrest, imputation, conviction, sentence); the `categories` name the acting unit. These are public press releases, not a criminal-record database: a name in a bulletin is an indicio, never proof, and procedural stage must not be read as a conviction. |

### Fiscalía General del Estado de Puebla

Guía: https://docs.usecroma.com/guides/mexico/fiscalias

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/fiscalias/puebla/bulletins/v1` 🔔 | `fiscalia_puebla_bulletins` | Live · 10 créditos | — | Search the public press bulletins (comunicados) of the Puebla state prosecutor. Free-text `query` searches the corpus; omit it for the most recent. Each bulletin carries its numbered boletín, date, and headline. These are public press releases, not a criminal-record database: a name in a bulletin is an indicio, never proof, and procedural stage must not be read as a conviction. |

### Fiscalía General del Estado de Veracruz

Guía: https://docs.usecroma.com/guides/mexico/fiscalias

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/fiscalias/veracruz/bulletins/v1` 🔔 | `fiscalia_veracruz_bulletins` | Live · 10 créditos | — | Search the public press bulletins (comunicados) of the Veracruz state prosecutor. Free-text `query` searches the corpus; omit it for the most recent. Optional `from_date`/`to_date` bound the range. Each bulletin announces one procedural event (arrest, imputation, conviction, sentence). These are public press releases, not a criminal-record database: a name in a bulletin is an indicio, never proof, and procedural stage must not be read as a conviction. |

### Fiscalía del Estado de Jalisco

Guía: https://docs.usecroma.com/guides/mexico/fiscalias

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/fiscalias/jalisco/bulletins/v1` 🔔 | `fiscalia_jalisco_bulletins` | Live · 10 créditos | — | Search the public press bulletins (comunicados) of the Jalisco state prosecutor. Free-text `query` searches the corpus; omit it for the most recent. Each bulletin announces one procedural event (arrest, imputation, conviction, sentence) and carries the issuing author and tags. These are public press releases, not a criminal-record database: a name in a bulletin is an indicio, never proof, and procedural stage must not be read as a conviction. |

### SCJN

Guía: https://docs.usecroma.com/guides/mexico/scjn

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/scjn/tesis-search/v1` 🔔 | `scjn_tesis_search` | Dataset · 1 crédito | — | Search the Mexican Supreme Court's case law: every tesis and jurisprudencia the Semanario Judicial de la Federación has published since 1911 (300k+), each in full. Match words in the title and text (`query`, optional; every word must appear) and filter by binding force (`tesis_type`: jurisprudencia vs aislada), subject (materia), época number, year, deciding level (`instance`), court or chamber, how the criterion was formed (`formation`), publication window (`published_from`/`published_to`) and the court's own modification date (`updated_after`). Newest first, pages of up to 50 full records; `as_of` says how current the data is. Read one by its registro digital with `scjn-tesis`. |
| `/mx/scjn/tesis/v1` 🔔 | `scjn_tesis` | Dataset · 1 crédito | `registration_number` | Retrieve one tesis by its registro digital (`registration_number`), including the full text, citation (clave, época, localización), subjects, precedent notes, and linked ruling ids. |
| `/mx/scjn/tesis-browse/v1` ⚠️ | `scjn_tesis_browse` | Dataset · 1 crédito | — | Same request and response as `scjn-tesis-search`, which replaces it: the Mexican Supreme Court's case law in full, filtered by words in the title and text, binding force, subject, época, year, instance, court, formation, publication window and the court's modification date. Newest first, pages of up to 20 full records, with `as_of`. |

### SIEM

Guía: https://docs.usecroma.com/guides/mexico/siem

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/mx/siem/establishments/v1` 🔔 | `siem_establishments` | Live · 10 créditos | `name` | Search Mexican business establishments in the SIEM directory by commercial name or razón social. Optional filters narrow by state (INEGI code) and SCIAN activity. SIEM is a self-declared directory: registration is voluntary and each establishment chooses which fields stay public, so absence is not evidence of anything. Drill into a result with `siem-establishment`. |
| `/mx/siem/establishment/v1` 🔔 | `siem_establishment` | Live · 10 créditos | `establishment_id` | Retrieve one SIEM establishment's declared profile: RFC, legal or personal name, commercial name, activity, address and contact, headcount, import/export flags, the products and services it offers, the inputs it buys, and registration status. Returns `found: false` when the id is unknown. |

## Brasil

### Caixa Econômica Federal (FGTS)

Guía: https://docs.usecroma.com/guides/brazil/caixa

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/br/caixa/fgts-certificate/v1` 🔔 | `caixa_fgts_certificate` | Live · 10 créditos | `document_number` | Check whether a Brazilian employer is up to date with the FGTS, by CNPJ, from Caixa Econômica Federal: `regular` with the current Certificado de Regularidade do FGTS (number, validity, establishment address), or `irregular` with which body reports the impediment (PGFN or Caixa). Optionally the certificates issued in the last 24 months. `found: false` when the CNPJ is not registered as an employer. |

### Controladoria-Geral da União (CGU)

Guía: https://docs.usecroma.com/guides/brazil/cgu

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/br/cgu/sanctions-search/v1` 🔔 | `cgu_sanctions_search` | Dataset · 1 crédito | — | Search Brazil's federal integrity registers kept by the Controladoria-Geral da União (CEIS, CNEP, CEAF, CEPIM and the leniency agreements) by free text over every name the register gives the party, by CNPJ or CPF (exact; CPFs come back masked), register, party type and the sanctioning body's state. One row per sanction, by name, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/br/cgu/sanction/v1` 🔔 | `cgu_sanction` | Dataset · 1 crédito | `id` | Resolve one sanction on Brazil's federal integrity registers (CGU) by its id and return the full record: the party, its names and document (CPFs masked), the sanction, the sanctioning body, the dates, the legal basis, the process, and the fine, the expelled servant's post or the leniency agreement's terms where they apply. `found: false` when no register carries that id. Served by Croma (`as_of` says how current the data is), brought up to date daily. |

### Diário de Justiça Eletrônico Nacional (CNJ)

Guía: https://docs.usecroma.com/guides/brazil/djen

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/br/djen/publications-search/v1` 🔔 | `djen_publications_search` | Live · 10 créditos | — | Search Brazil's national court publications (Diário de Justiça Eletrônico Nacional, CNJ) by party name, lawyer name, OAB number, CNJ case number, court, free text and availability date: intimações, citações, editais and listas de distribuição from every state, federal, labour, electoral and military court and the superior courts, newest first, with the full text and the parties and lawyers each publication is addressed to. At least one of party, lawyer, OAB number, case number, court or text is required; `total` is exact for a single day and stops at 10,000 for a range. |

### IBAMA (environmental embargoes)

Guía: https://docs.usecroma.com/guides/brazil/ibama

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/br/ibama/embargoes-search/v1` 🔔 | `ibama_embargoes_search` | Dataset · 1 crédito | — | Search every environmental embargo Brazil's federal environmental agency (IBAMA) has imposed since 1987, by CPF or CNPJ (or its 8-character root), name or property, state, municipality, term number or date. Each embargo carries its status (`active`, `lifted`, `cancelled`), the area in hectares, the place, the infraction and the process; the response counts how many matches are active. CPFs are matched exactly and returned masked. Updated daily. |
| `/br/ibama/embargo/v1` 🔔 | `ibama_embargo` | Dataset · 1 crédito | `id` | One environmental embargo from IBAMA by the `id` the search returns: the party, the place and area, the infraction and whether it is active, lifted or cancelled. |

### IBGE

Guía: https://docs.usecroma.com/guides/brazil/ibge

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/br/ibge/tables-search/v1` 🔔 | `ibge_tables_search` | Dataset · 1 crédito | — | Search the catalog of Brazil's official statistics from IBGE: 9,000+ aggregate tables from PNAD Contínua, IPCA, PIB dos Municípios, Censo Demográfico and some 70 other surveys. Filter by words in the title, survey or variables, subject, periodicity or territorial level. Each table returns its periodicity, the periods it covers, the levels it has data for (country, region, state, municipality...), its variables with units and its classifications with their categories: everything `ibge-table-values` needs. Refreshed weekly. |
| `/br/ibge/table-values/v1` 🔔 | `ibge_table_values` | Live · 10 créditos | `table_id` | Read the values of one of IBGE's statistical tables for Brazil: unemployment (table 4099), IPCA inflation (7060), municipal GDP (5938), Censo 2022 population (4709) and 9,000+ more. Choose the variables, the period (`latest`, one period or a range), the territorial level (country, region, state, municipality) with optional IBGE territory codes, and classification categories. Each value comes with its territory, period, unit and categories. Up to 15,000 values per call. |

### Ministério do Trabalho e Emprego (MTE)

Guía: https://docs.usecroma.com/guides/brazil/mte

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/br/mte/slave-labour-search/v1` 🔔 | `mte_slave_labour_search` | Dataset · 1 crédito | — | Search Brazil's register of employers caught keeping workers in conditions analogous to slavery (Cadastro de Empregadores, the "Lista Suja"), and the register of employers under a conduct-adjustment agreement, by CNPJ (or its 8-character root), CPF, name, state or inspection year. Each listing carries the establishment, workers found, activity, the final decision date and every period on the register. CPFs are matched exactly and returned masked. Updated daily. |
| `/br/mte/employer/v1` 🔔 | `mte_employer` | Dataset · 1 crédito | `id` | One listing from Brazil's slave labour employer registers, by the `id` the search returns. `found: false` once the employer has left the register. |

### Presidência da República (Planalto)

Guía: https://docs.usecroma.com/guides/brazil/planalto

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/br/planalto/laws-search/v1` 🔔 | `planalto_laws_search` | Dataset · 1 crédito | — | Search Brazil's federal legislation as the Presidência da República publishes it: the Constitution of 1988 and its amendments, and every lei complementar, lei ordinária, lei delegada, decreto-lei, decreto and medida provisória. Filter by `type`, a medida provisória's `measure_status`, exact `number` (with or without the thousands dot), signature `year` or a signature date range (`from_date`, `to_date`), and match free text against the act's name, its ementa and its full text. Results come most recently signed first, without the text; read one act with the Planalto Law endpoint. Served by Croma (`as_of` says how current the data is). |
| `/br/planalto/law/v1` 🔔 | `planalto_law` | Dataset · 1 crédito | `law_id` | Retrieve one Brazilian federal act by the `law_id` the search returns (`lei-13105-2015`, `cf-1988`): its current consolidated text, whole or one `article`, its ementa, signature and publication dates, whether it was revoked and by what, a medida provisória's standing and the law it became, the later acts that amended it article by article, and the earlier acts it amended in turn. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### Procuradoria-Geral da Fazenda Nacional (PGFN)

Guía: https://docs.usecroma.com/guides/brazil/pgfn

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/br/pgfn/debts-search/v1` 🔔 | `pgfn_debts_search` | Dataset · 1 crédito | — | Search the active debts Brazilian companies owe the Union in the dívida ativa (Procuradoria-Geral da Fazenda Nacional): federal taxes, social security contributions and the FGTS, by company name, CNPJ or its 8-character root, regime, state, status, the company's role in the debt, whether it is in court, and an amount range. Largest amount first, pages of up to 50. Companies only. Served by Croma (`as_of` says how current the data is), refreshed with each quarterly release. |
| `/br/pgfn/debtor/v1` 🔔 | `pgfn_debtor` | Dataset · 1 crédito | `document_number` | Total what one Brazilian company owes the Union in the dívida ativa (Procuradoria-Geral da Fazenda Nacional), by CNPJ or by its 8-character root for every establishment: the number of debts, the amount owed as principal debtor, the part in court, a breakdown by regime (federal taxes, social security, FGTS), and the 50 largest debts. `found: false` when PGFN has inscribed nothing. Served by Croma (`as_of` says how current the data is), refreshed with each quarterly release. |

### Tribunal Superior do Trabalho (TST)

Guía: https://docs.usecroma.com/guides/brazil/tst

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/br/tst/labour-certificate/v1` 🔔 | `tst_labour_certificate` | Live · 10 créditos | `document_number` | Issue Brazil's labour-debt certificate (Certidão Negativa de Débitos Trabalhistas) for a company by CNPJ, live from the Tribunal Superior do Trabalho: `clear`, `debts`, or `debts_secured` (every debt secured or suspended, with the legal effect of a clearance), the certificate number, issue time and validity, and each labour case with its court and whether the debt is secured. Optionally the official PDF. Async job; most calls finish inline. |

## Estados Unidos

### Colorado Secretary of State

Guía: https://docs.usecroma.com/guides/united-states/colorado-sos

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/colorado-sos/entities-search/v1` 🔔 | `colorado_sos_entities_search` | Dataset · 1 crédito | — | Search every business entity on file with the Colorado Secretary of State since 1864, in any status, by name. Filter by status, entity type, jurisdiction of formation and formation date. By name, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/colorado-sos/entity/v1` 🔔 | `colorado_sos_entity` | Dataset · 1 crédito | `entity_id` | Resolve one business entity on file with the Colorado Secretary of State by its id and return the record: status, type, formation, addresses and registered agent. `found: false` when the register does not carry that id. Served by Croma, brought up to date daily. |

### Colorado Secretary of State (UCC)

Guía: https://docs.usecroma.com/guides/united-states/colorado-ucc

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/colorado-ucc/debtors-search/v1` 🔔 | `colorado_ucc_debtors_search` | Dataset · 1 crédito | — | Search the debtors every UCC and lien filing with the Colorado Secretary of State lists since 1966, companies and people, by name or by the organization's Colorado entity id, each with the filing that lists it and its lien's lapse date and whether it is still in force. By name, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/colorado-ucc/secured-parties-search/v1` 🔔 | `colorado_ucc_secured_parties_search` | Dataset · 1 crédito | — | Search the secured parties (lenders, lessors, lienholders) every UCC and lien filing with the Colorado Secretary of State lists since 1966 by name, each with the filing that lists it and its lien's lapse date and whether it is still in force. By name, pages of up to 50. Served by Croma, brought up to date daily. |
| `/us/colorado-ucc/lien/v1` 🔔 | `colorado_ucc_lien` | Dataset · 1 crédito | `filing_number` | Read one UCC or lien filing with the Colorado Secretary of State by its number, or by the number of any of its amendments, and return the whole lien: every filing, every debtor and secured party, the collateral, the lapse date and whether it is still in force. `found: false` when no filing carries that number. Served by Croma, brought up to date daily. |

### Connecticut Secretary of the State

Guía: https://docs.usecroma.com/guides/united-states/ct-sos

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/ct-sos/businesses-search/v1` 🔔 | `ct_sos_businesses_search` | Dataset · 1 crédito | — | Search every business on the Connecticut Secretary of the State's register, in any status, by name. Filter by status, business type, account number and registration date. By name, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date weekly. |
| `/us/ct-sos/business/v1` 🔔 | `ct_sos_business` | Dataset · 1 crédito | `id` | Resolve one business on the Connecticut register by its id and return the whole record with its principals (up to 200) and registered agents. `found: false` when the register does not carry that id. Served by Croma, brought up to date weekly. |
| `/us/ct-sos/principals-search/v1` 🔔 | `ct_sos_principals_search` | Dataset · 1 crédito | — | Search the principals (officers, directors, members, managers) every Connecticut business reports by the person's name, to find every business a person is part of, with each business's name and status. By name, pages of up to 50. Served by Croma, brought up to date weekly. |

### Connecticut Secretary of the State (UCC)

Guía: https://docs.usecroma.com/guides/united-states/ct-ucc

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/ct-ucc/liens-search/v1` 🔔 | `ct_ucc_liens_search` | Dataset · 1 crédito | — | Search the UCC and lien filings with the Connecticut Secretary of the State by the names of their debtors and secured parties, companies and people. Filter by status, lien type and filing date. Each lien comes with every filing, its parties, its lapse date and whether it is still in force. Newest first, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/ct-ucc/lien/v1` 🔔 | `ct_ucc_lien` | Dataset · 1 crédito | `filing_number` | Read one UCC or lien filing with the Connecticut Secretary of the State by its lien number or the number of any later filing, and return the whole lien: status, type, lapse date, every filing with the debtors and secured parties it lists, and whether it is still in force. `found: false` when the register does not carry that number. Served by Croma, brought up to date daily. |

### Consolidated Screening List

Guía: https://docs.usecroma.com/guides/united-states/csl

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/csl/parties-search/v1` 🔔 | `csl_parties_search` | Dataset · 1 crédito | — | Screen a name against every US export and sanctions screening list at once: OFAC's, the Entity List, the Denied Persons List and the other Commerce and State Department lists. Filter by name or alias, list, agency, program, country, identifying number or listing date. An identifying number (tax, registration, passport, SWIFT, digital currency address) matches ignoring spaces and punctuation. By name, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/csl/party/v1` 🔔 | `csl_party` | Dataset · 1 crédito | `id` | Resolve one party on the US export and sanctions screening lists by its id and return the full record: names and aliases, addresses, programs, identifying numbers, the Federal Register notice, the dates and license terms of the listing. `found: false` when no list carries that id. Served by Croma (`as_of` says how current the data is), brought up to date daily. |

### DOL H-1B and PERM

Guía: https://docs.usecroma.com/guides/united-states/dol-oflc

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/dol-oflc/lca-search/v1` 🔔 | `dol_oflc_lca_search` | Dataset · 1 crédito | — | Search every Labor Condition Application DOL decided since fiscal year 2008 (the filing an employer makes to hire on an H-1B, H-1B1 or E-3 visa) by employer, trade name or job title, employer FEIN, case number, fiscal year, visa class, case status, SOC code, worksite state, minimum offered wage and decision dates. Each determination carries the employer, the job, the offered and prevailing wage, the primary worksite, the employer's contact, the attorney and Appendix A. Newest decision first, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date as DOL publishes each quarter. |
| `/us/dol-oflc/lca-case/v1` 🔔 | `dol_oflc_lca_case` | Dataset · 1 crédito | `case_number` | Resolve one Labor Condition Application by its DOL case number: every determination of it (a certification later withdrawn is decided again in a later fiscal year), newest first, with every worksite of the newest. `found: false` when DOL has published no determination under that number since fiscal year 2008. Served by Croma (`as_of` says how current the data is), brought up to date as DOL publishes each quarter. |
| `/us/dol-oflc/lca-worksites-search/v1` 🔔 | `dol_oflc_lca_worksites_search` | Dataset · 1 crédito | — | Search every worksite of every Labor Condition Application since fiscal year 2008 by city, state, ZIP code, employer FEIN, case number and fiscal year: where H-1B workers are placed, by whom, and at what wage. Newest fiscal year first, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date as DOL publishes each quarter. |
| `/us/dol-oflc/perm-search/v1` 🔔 | `dol_oflc_perm_search` | Dataset · 1 crédito | — | Search every PERM labor certification DOL decided since fiscal year 2008 (the filing an employer makes to sponsor a foreign worker for a green card), on both the form used until 2023 and the revised one, by employer, trade name, job title or law firm, employer FEIN, case number, fiscal year, case status, SOC code, worksite state, the worker's country of citizenship, minimum offered wage and decision dates. Each determination carries the employer, the job, the offered and prevailing wage, the worksite, the attorney, the worker (on the form used until 2023) and every other answer on the form. Newest decision first, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date as DOL publishes each quarter. |
| `/us/dol-oflc/perm-case/v1` 🔔 | `dol_oflc_perm_case` | Dataset · 1 crédito | `case_number` | Resolve one PERM labor certification by its DOL case number, on either form: every determination of it, newest fiscal year first. `found: false` when DOL has published no determination under that number since fiscal year 2008. Served by Croma (`as_of` says how current the data is), brought up to date as DOL publishes each quarter. |

### Delaware Division of Corporations

Guía: https://docs.usecroma.com/guides/united-states/delaware

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/delaware/entities-search/v1` 🔔 | `delaware_entities_search` | Live · 10 créditos | `query` | Search the Delaware Division of Corporations registry of business entities by name: corporations, LLCs, limited partnerships, statutory trusts and partnerships, domestic and foreign, active and inactive. Returns up to 50 matches with their file numbers (`truncated` says whether more exist); `exact: true` matches the full name exactly. Pass a file number to `delaware_entity` for the record. |
| `/us/delaware/entity/v1` 🔔 | `delaware_entity` | Live · 10 créditos | `file_number` | Look up one Delaware business entity by its file number and return the Division of Corporations' free record: name, incorporation or formation date, entity kind and type, residency, state of formation and the registered agent. `found: false` when the Division has no entity under that number. Live from the Division; not a statement of good standing. |

### FinCEN MSB Registrations

Guía: https://docs.usecroma.com/guides/united-states/fincen

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/fincen/msb-registrations-search/v1` 🔔 | `fincen_msb_registrations_search` | Dataset · 1 crédito | — | Search every money services business registered with FinCEN (money transmitters, check cashers, currency exchangers, prepaid access providers, in the US and abroad) by legal name or DBA, registered service, state, the states where it operates, country, whether it operates abroad and the date the filing was received, or its 14-digit MSB registration number; follow one business's filings by `registrant_key`. By legal name, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date weekly. |
| `/us/fincen/msb-registration/v1` 🔔 | `fincen_msb_registration` | Dataset · 1 crédito | `id` | Resolve one money services business registration by its id and return the full record: names, address, registered services, the states where it operates, whether it operates abroad, branches and filing dates. `found: false` when the list does not carry that id. Served by Croma (`as_of` says how current the data is), brought up to date weekly. |

### New York Department of State

Guía: https://docs.usecroma.com/guides/united-states/ny-dos

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/ny-dos/corporations-search/v1` 🔔 | `ny_dos_corporations_search` | Dataset · 1 crédito | — | Search every active entity on file with the New York Department of State (corporations, LLCs, partnerships, domestic and foreign) by name. Filter by entity type, county, jurisdiction of formation and first filing date. By name, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date weekly. |
| `/us/ny-dos/corporation/v1` 🔔 | `ny_dos_corporation` | Dataset · 1 crédito | `dos_id` | Resolve one active entity on file with the New York Department of State by its DOS ID and return the record with its parties: service of process, chief executive, registered agent and principal office. `found: false` when the list does not carry that DOS ID, which is also the answer for an entity that is no longer active. Served by Croma, brought up to date weekly. |

### OFAC Sanctions

Guía: https://docs.usecroma.com/guides/united-states/ofac

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/ofac/sanctions-search/v1` 🔔 | `ofac_sanctions_search` | Dataset · 1 crédito | — | Search every party on the US Treasury's OFAC sanctions lists by free text over the primary name and every alias, by list, party type, sanctions program and country of an address. By name, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/ofac/sanctions-screen/v1` 🔔 | `ofac_sanctions_screen` | Dataset · 1 crédito | `name` | Screen one person or company against the US Treasury's OFAC sanctions lists. Send a name, and optionally a date of birth, a country and an identity number; get back the parties that may be the same one, each with a 0 to 100 score and what decided it. Names match through typos, reordering, accents and transliterations, across primary names and aliases. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/ofac/sanctioned-party/v1` 🔔 | `ofac_sanctioned_party` | Dataset · 1 crédito | `id` | Resolve one sanctioned party by its id and return the full record: names and aliases, addresses, sanctions programs, vessel details and the identifiers OFAC records in its note. `found: false` when no list carries that id. Served by Croma (`as_of` says how current the data is), brought up to date daily. |

### SAM.gov

Guía: https://docs.usecroma.com/guides/united-states/sam

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/sam/exclusions-search/v1` 🔔 | `sam_exclusions_search` | Dataset · 1 crédito | — | Search every party excluded from US federal contracts, grants and programs: people, firms, clinics, pharmacies and vessels excluded by HHS, OPM, DOJ, EPA and some fifty other agencies. Filter by name, classification, excluding agency, kind of exclusion, state, Unique Entity ID, CAGE code, NPI and the date the exclusion took effect. By name, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/sam/exclusion/v1` 🔔 | `sam_exclusion` | Dataset · 1 crédito | `id` | Resolve one exclusion from US federal awards and programs by its SAM number and return the full record: the party, its identifiers, the excluding agency, the kind of exclusion, its dates and the agency's note. `found: false` when the list does not carry that id. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/sam/opportunities-search/v1` 🔔 | `sam_opportunities_search` | Dataset · 1 crédito | — | Search every contract opportunity US federal agencies list as active on SAM.gov: solicitations, combined synopsis/solicitations, presolicitations, sources sought, special notices, justifications and award notices, about 75,000. Filter by words in the title, text, awardee or solicitation number, kind of notice, solicitation number, department, agency, NAICS code, product service code, set-aside, state of the place of performance or of the contracting office, posting date and response deadline; order by posting date, deadline or award amount. Pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/sam/opportunity/v1` 🔔 | `sam_opportunity` | Dataset · 1 crédito | `id` | Resolve one contract opportunity on SAM.gov by its notice id and return the full record: the notice's text, the solicitation number, the department, agency and office that posted it, the NAICS and product service codes, the set-aside, the response deadline, the place of performance, the contacts and, for an award, the contractor, the amount and the date. `found: false` when the active list does not carry that id. Served by Croma (`as_of` says how current the data is), brought up to date daily. |

### SEC Crowdfunding and Reg A

Guía: https://docs.usecroma.com/guides/united-states/sec-offerings

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/sec-offerings/crowdfunding-search/v1` 🔔 | `sec_offerings_crowdfunding_search` | Dataset · 1 crédito | — | Search every Regulation Crowdfunding filing since 2016 (Form C offerings, amendments, progress updates, annual reports, terminations and withdrawals) by free text over the issuer, its co-issuers, its funding portal and its signers, by issuer CIK, offering file number, form type, state, funding portal, most recent revenue, target amount and filing dates. Each filing carries the offering's terms and two years of the issuer's financials. Newest first, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date as the SEC publishes each quarter. |
| `/us/sec-offerings/crowdfunding-filing/v1` 🔔 | `sec_offerings_crowdfunding_filing` | Dataset · 1 crédito | `accession_number` | Resolve one Regulation Crowdfunding filing by its EDGAR accession number and return it in full: issuer, co-issuers, funding portal, offering terms, two years of financials, jurisdictions and signers. `found: false` when there is none under that number. Served by Croma (`as_of` says how current the data is), brought up to date as the SEC publishes each quarter. |
| `/us/sec-offerings/crowdfunding-offering/v1` 🔔 | `sec_offerings_crowdfunding_offering` | Dataset · 1 crédito | `file_number` | Every filing of one Regulation Crowdfunding offering, by its SEC file number (`020-`), oldest first: the Form C, its amendments and progress updates, the issuer's annual reports and its termination. Follow one raise from launch to close. `found: false` when no filing carries the number. Served by Croma (`as_of` says how current the data is), brought up to date as the SEC publishes each quarter. |
| `/us/sec-offerings/reg-a-search/v1` 🔔 | `sec_offerings_reg_a_search` | Dataset · 1 crédito | — | Search every structured Regulation A filing since 2015 (offering statements 1-A, 1-A/A and 1-A POS, annual reports 1-K and exit reports 1-Z) by issuer name, issuer CIK, file number, form type, state, tier, minimum offering size and filing dates. Each offering statement carries the issuer's balance sheet and income statement and the offering's size, price and fees; each report, what its offerings sold and raised. Newest first, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date as the SEC publishes each quarter. |
| `/us/sec-offerings/reg-a-filing/v1` 🔔 | `sec_offerings_reg_a_filing` | Dataset · 1 crédito | `accession_number` | Resolve one Regulation A filing by its EDGAR accession number and return it in full: issuers, balance sheet and income statement, offering terms and fees, securities, jurisdictions, and for a report what each offering sold. `found: false` when there is none under that number. Served by Croma (`as_of` says how current the data is), brought up to date as the SEC publishes each quarter. |
| `/us/sec-offerings/reg-a-offering/v1` 🔔 | `sec_offerings_reg_a_offering` | Dataset · 1 crédito | `file_number` | Every filing of one Regulation A offering, by its SEC file number (`024-`), oldest first: the offering statement, its amendments and post-qualification amendments, and every annual (1-K) or exit (1-Z) report that names it and says what it sold (every exit report names its offerings; about one annual report in five does). `found: false` when no filing carries the number. Served by Croma (`as_of` says how current the data is), brought up to date as the SEC publishes each quarter. |

### SEC EDGAR

Guía: https://docs.usecroma.com/guides/united-states/sec

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/sec/companies-search/v1` 🔔 | `sec_companies_search` | Dataset · 1 crédito | — | Search every filer EDGAR knows, about a million companies, funds, trusts and people, by current or former name, EIN, ticker, exchange, SIC code, state or country of incorporation, state of the business address and entity type. Returns each filer's CIK, EIN, SIC, state of incorporation, addresses, phone, tickers and former names. Most recently active first, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/sec/company/v1` 🔔 | `sec_company` | Dataset · 1 crédito | `cik` | Resolve one EDGAR filer by its CIK and return its record (name and former names, EIN, SIC code, state of incorporation, addresses, phone, tickers and exchanges, filing counts) with its latest event filings since 2020: 8-K current reports, mergers, delistings, registrations, late-filing notices and 13D stakes. `found: false` when EDGAR has no filer under that CIK. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/sec/filing-events-search/v1` 🔔 | `sec_filing_events_search` | Dataset · 1 crédito | — | Search every event filing on EDGAR since 2020: 8-K current reports with their items (bankruptcy, acquisition completed, delisting notice, officer change, ...), mergers and tender offers (S-4, F-4, 425, merger proxies), delistings and deregistrations (25-NSE, 15-12B), registrations and listings (S-1, F-1, 8-A), late-filing notices and Schedule 13D stakes. Filter by filer name, CIK, event type, form, 8-K item and filing dates; each event comes with the filer's EIN, state of incorporation and tickers. Newest first, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/sec/filing-event/v1` 🔔 | `sec_filing_event` | Dataset · 1 crédito | `accession_number` | Resolve one event filing by its EDGAR accession number and return it once per filer on it (a 13D's filer and the company it covers, a merger's two sides), each with the filer's EIN, state of incorporation and tickers. `found: false` when the accession number is not an event filing since 2020. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/sec/form-d-search/v1` 🔔 | `sec_form_d_search` | Dataset · 1 crédito | — | Search every Form D filed with the SEC since 2008 (the notice a US company or fund files when it raises money privately) by free text over the issuer and its executives, directors and promoters, by issuer CIK, state, jurisdiction of incorporation, industry group, fund type, funds in or out, form type (new or amendment), filing-date window and minimum amount sold. Newest first, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/sec/form-d-filing/v1` 🔔 | `sec_form_d_filing` | Dataset · 1 crédito | `accession_number` | Resolve one Form D filing by its EDGAR accession number and return the full record: issuer, executives and directors, industry, exemptions, securities, amounts offered and sold, investors, sales compensation and signature. `found: false` when EDGAR has no Form D under that number. Served by Croma (`as_of` says how current the data is), brought up to date daily. |

### SEC Form 13F

Guía: https://docs.usecroma.com/guides/united-states/sec-13f

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/sec-13f/filings-search/v1` 🔔 | `sec_13f_filings_search` | Dataset · 1 crédito | — | Search every Form 13F filed with the SEC since 2013 (the quarterly report of what an institutional manager holds in US public equities) by free text over the manager's name, by manager CIK or CRD, state, the quarter reported and the minimum total value of the positions. Newest quarter first, pages of up to 50. Served by Croma (`as_of` says how current the data is). |
| `/us/sec-13f/filing/v1` 🔔 | `sec_13f_filing` | Dataset · 1 crédito | `accession_number` | Resolve one Form 13F by its EDGAR accession number and return the filing with its positions, largest first: the manager, the quarter, the totals, and each position's issuer, CUSIP, value, shares, options and voting authority. `found: false` when no Form 13F carries that number. Served by Croma (`as_of` says how current the data is). |
| `/us/sec-13f/holdings-search/v1` 🔔 | `sec_13f_holdings_search` | Dataset · 1 crédito | — | Search the positions institutional managers reported on Form 13F by free text over the issuer and the manager, by CUSIP, manager CIK or CRD, options only, the quarter reported and a minimum position value. Largest first, pages of up to 50. Answers both who holds one security and what one manager holds. Served by Croma (`as_of` says how current the data is). |

### SEC Form ADV

Guía: https://docs.usecroma.com/guides/united-states/iapd

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/iapd/advisers-search/v1` 🔔 | `iapd_advisers_search` | Dataset · 1 crédito | — | Search every investment adviser registered with the SEC or reporting to it as an exempt reporting adviser (most venture capital firms) by free text over its names, by firm type, state or country of the principal office, whether it manages private funds and minimum assets under management. By legal name, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/iapd/adviser/v1` 🔔 | `iapd_adviser` | Dataset · 1 crédito | `crd` | Resolve one investment adviser by its CRD number and return the full roster record plus the private funds it currently reports: total, gross asset value, a breakdown by fund type and the funds themselves, largest first. `found: false` when the SEC's roster has no adviser under that CRD. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/iapd/private-funds-search/v1` 🔔 | `iapd_private_funds_search` | Dataset · 1 crédito | — | Search every private fund reported to the SEC on Form ADV since 2011 (venture capital, private equity, hedge, real estate and other funds) by free text over the fund, its adviser and general partners, by adviser CRD, fund type, state or country of domicile, minimum gross asset value and filing-date window, current funds only or former ones too. Largest first, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date monthly. |
| `/us/iapd/private-fund/v1` 🔔 | `iapd_private_fund` | Dataset · 1 crédito | `fund_id` | Resolve one private fund by its Form ADV fund id (`805-` and ten digits) and return the full record from the latest filing that reports it: adviser, type, domicile, gross asset value, minimum investment, investors, ownership, master/feeder links, auditor, general partners, Form D file numbers and whether the adviser still reports it. `found: false` when no filing carries that id. Served by Croma (`as_of` says how current the data is), brought up to date monthly. |

### Sunbiz (Florida Division of Corporations)

Guía: https://docs.usecroma.com/guides/united-states/sunbiz

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/sunbiz/entities-search/v1` 🔔 | `sunbiz_entities_search` | Dataset · 1 crédito | — | Search Florida's registry of business entities (Sunbiz, the Division of Corporations) by free text over the entity name, its officers and its registered agent, by name prefix, status (active/inactive), filing type (LLC, corporation, partnership, trust...), city and state of the principal address, FEI number, formation-date window and last-published date. Pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/sunbiz/entity/v1` 🔔 | `sunbiz_entity` | Dataset · 1 crédito | `document_number` | Resolve one Florida business entity (Sunbiz, the Division of Corporations) by its document number and return the full record: status, filing type, addresses, formation date, FEI, annual reports, registered agent and officers. `found: false` when the registry has no entity with that number. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/sunbiz/fictitious-names-search/v1` 🔔 | `sunbiz_fictitious_names_search` | Dataset · 1 crédito | — | Search every fictitious name (DBA) registered with the Florida Division of Corporations since 2008, in force or not, by the trade name and its owners' names, by status, county, the owning entity's document number, a company owner's FEI and filing dates. Answers who is behind a trade name. Newest first, pages of up to 50. Served by Croma (`as_of` says how current the data is), brought up to date daily. |
| `/us/sunbiz/fictitious-name/v1` 🔔 | `sunbiz_fictitious_name` | Dataset · 1 crédito | `document_number` | Read one Florida fictitious name (DBA) by its registration number, with its owners and every event filed against it since 1991: renewals, changes of address or owner, owners added or removed, cancellation. `found: false` when the Division has no such registration. Served by Croma, brought up to date daily. |
| `/us/sunbiz/federal-liens-search/v1` 🔔 | `sunbiz_federal_liens_search` | Dataset · 1 crédito | — | Search the federal tax lien notices registered with the Florida Division of Corporations since 2009, and the releases since 1993, by the debtor's or the secured party's name, status (active, released, inactive) and filing dates. Each lien with its debtors, secured parties and events. Newest first, pages of up to 50. Served by Croma, brought up to date daily. |
| `/us/sunbiz/federal-lien/v1` 🔔 | `sunbiz_federal_lien` | Dataset · 1 crédito | `document_number` | Read one federal tax lien registered with the Florida Division of Corporations by its document number: the notice, its debtors, its secured parties and every event, release included. `found: false` when the Division has no such lien. Served by Croma, brought up to date daily. |
| `/us/sunbiz/marks-search/v1` 🔔 | `sunbiz_marks_search` | Dataset · 1 crédito | — | Search every trademark and service mark registered with the Florida Division of Corporations, in force or not, by the mark and its owners' names, status, class, the owning entity's document number and filing dates. Newest first, pages of up to 50. Served by Croma, brought up to date daily. |
| `/us/sunbiz/mark/v1` 🔔 | `sunbiz_mark` | Dataset · 1 crédito | `number` | Read one trademark or service mark registered with the Florida Division of Corporations by its number: the mark, its classes, what it is used for, its dates and its owners. `found: false` when the Division has no such mark. Served by Croma, brought up to date daily. |
| `/us/sunbiz/general-partnerships-search/v1` 🔔 | `sunbiz_general_partnerships_search` | Dataset · 1 crédito | — | Search every general and limited liability partnership registered with the Florida Division of Corporations by its name and its partners' names, status, a partner entity's document number and filing dates. Newest first, pages of up to 50. Served by Croma, brought up to date daily. |
| `/us/sunbiz/general-partnership/v1` 🔔 | `sunbiz_general_partnership` | Dataset · 1 crédito | `document_number` | Read one general or limited liability partnership registered with the Florida Division of Corporations by its document number, with its partners and every event filed against it. `found: false` when the Division has no such partnership. Served by Croma, brought up to date daily. |

### United States Patent and Trademark Office

Guía: https://docs.usecroma.com/guides/united-states/uspto

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/us/uspto/trademarks-search/v1` 🔔 | `uspto_trademarks_search` | Dataset · 1 crédito | — | Search US federal trademark applications and registrations at the USPTO (every live mark and every mark filed since 2016) by any words of the mark, the owner's name or the goods and services, narrowed by `owner` (the full name), `status` (`live`, `dead`, `registered`, `pending`), `international_class` (Nice class 1-45), `owner_country`, `registration_number` and the filing date (`from_date`/`to_date`). Each result carries the mark, its status and dates, classes, goods and services, filing basis, owners, attorney and whether an assignment was recorded. Served by Croma from its copy of the register (`as_of` says how current the data is). |
| `/us/uspto/trademark/v1` 🔔 | `uspto_trademark` | Dataset · 1 crédito | `serial_number` | Retrieve one US federal trademark application or registration by its eight-digit serial number, e.g. `79392077`: the mark, its status and dates, classes, goods and services, filing basis, owners, attorney and whether an assignment was recorded. Served by Croma from its copy of the register (`as_of` says how current the data is). |

## El Salvador

### Asamblea Legislativa de El Salvador

Guía: https://docs.usecroma.com/guides/el-salvador/asamblea

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/sv/asamblea-sv/decrees-search/v1` 🔔 | `asamblea_sv_decrees_search` | Dataset · 1 crédito | — | Search every decree of El Salvador's Asamblea Legislativa. Its register holds the laws, codes and regulations and every other legislative decree, from loan authorizations and tax exemptions to elections of officials and honorary distinctions. Free text matches the title, the Asamblea's summary and the full text. Filter by `type` (`Decreto`, `Ley`, `Código`, `Reglamento`), `subject`, `subtopic`, `area_of_law`, `number`, `year` and the date the decree was issued (`from_date`/`to_date`). Each result carries Croma's copy of the decree's document and links to the record and the document on the Asamblea's own site. Served by Croma (`as_of` says how current the data is). |
| `/sv/asamblea-sv/decree/v1` 🔔 | `asamblea_sv_decree` | Dataset · 1 crédito | `decree_id` | Retrieve one decree from the register of El Salvador's Asamblea Legislativa by its `id` from a search result (e.g. `7000`) or its `official_url`: its full text, number, kind, dates of issue and publication, Diario Oficial issue, subject, subtopic, area of law, the Asamblea's summary, Croma's copy of its document and the links to the record and the document on the Asamblea's own site. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### COMPRASAL (DINAC)

Guía: https://docs.usecroma.com/guides/el-salvador/compras-publicas

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/sv/comprasal-sv/suppliers-search/v1` 🔔 | `comprasal_sv_suppliers_search` | Dataset · 1 crédito | — | Search COMPRASAL's supplier register, the suppliers registered to sell to El Salvador's public sector, by name or trade name. Matched by spelling: typos, accents and the legal form do not get in the way, best match first, each with a `score`. Filter to suppliers flagged as sanctioned with `sanctioned_only`. Use a result's `id` with the supplier profile, the awards search and the tender match. Served by Croma (`as_of` says how current the data is). |
| `/sv/comprasal-sv/supplier/v1` 🔔 | `comprasal_sv_supplier` | Dataset · 1 crédito | `supplier_id` | One supplier's profile in El Salvador's public procurement, by its `id` from the suppliers search: its register entry, every sanctions list entry whose name matches its name or trade name (with whether it is in force today), and its contract history across every contracting entity: how many awards, the total amount, the first and last award dates, the entities it sold to and its latest awards. Served by Croma (`as_of` says how current the data is). |
| `/sv/comprasal-sv/awards-search/v1` 🔔 | `comprasal_sv_awards_search` | Dataset · 1 crédito | — | Search every contract award published on COMPRASAL, El Salvador's public procurement system, since December 2024. Free text matches what was bought, the process code, the supplier and the contracting entity. Filter by `supplier_id` (every award to one supplier, across every entity), `entity_id`, `process_code` and award date range. Newest first, best match first with `query`. Served by Croma (`as_of` says how current the data is). |
| `/sv/comprasal-sv/award/v1` 🔔 | `comprasal_sv_award` | Lookup · 10 créditos | `award_id` | One award's report on COMPRASAL by its `id` from an awards search: the contract name, contracting method, term in days, planned and certified amounts, when the process was published, opened and closed, its stage, when the contract was signed, the budget codes that fund it, every bidder, and how many contract modifications and payments it records. Read from COMPRASAL on the first ask and kept: later asks within three days are answered from Croma's copy (`served_from`, `checked_at`). |
| `/sv/comprasal-sv/tenders-search/v1` 🔔 | `comprasal_sv_tenders_search` | Dataset · 1 crédito | — | Search the procurement processes open on COMPRASAL, El Salvador's public procurement system: what each entity is buying, how, its calendar of stages, when offers close and the economic activities it is open to. By default only processes whose offers are still due, soonest deadline first. Filter by `activity_code` and free text over the name, the code and the entity. Refreshed every three hours (`as_of`). |
| `/sv/comprasal-sv/tenders-for-supplier/v1` 🔔 | `comprasal_sv_tenders_for_supplier` | Dataset · 1 crédito | `supplier_id` | The open COMPRASAL processes a supplier could bid on, by its `id` from the suppliers search: open tenders whose offers are still due, ranked by how much they share with what the supplier has been awarded before (rare words count more than common ones), each with its `score`, the `matched_terms` and the past awards that read most like it. Served by Croma from its copy of the open tenders and the supplier's awards (`as_of`). |

### Centro Nacional de Registros (CNR)

Guía: https://docs.usecroma.com/guides/el-salvador/cnr

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/sv/cnr-sv/filings-search/v1` 🔔 | `cnr_sv_filings_search` | Dataset · 1 crédito | — | Search the company filings El Salvador's Registro de Comercio (Centro Nacional de Registros) publishes in its bimonthly bulletin: commercial registrations (matrículas), transfers and cancellations, deposited balance sheets, incorporations, amendments, liquidations, dissolutions, transformations and mergers, from January 2024 on. `query` matches the legal name, abbreviation and trade name by spelling. Filter by `filing_type`, `department` and the inscription date (`from_date`/`to_date`). Each filing carries what its extract says (entries, address, activities, assets, capital, the balance's amount) and Croma's copy of the extract. Companies only. Served by Croma (`as_of` says how current the data is). |
| `/sv/cnr-sv/company/v1` 🔔 | `cnr_sv_company` | Dataset · 1 crédito | `file_number` | Retrieve every filing of one company at El Salvador's Registro de Comercio by its file number (N° de expediente, e.g. `2026136080`, as `file_number` in a search result): its commercial registration and any transfer or cancellation, plus the balance sheets and corporate acts the bulletin publishes under its legal name, newest first, with `cancelled` saying whether the registration was cancelled. |

### Corte Suprema de Justicia de El Salvador

Guía: https://docs.usecroma.com/guides/el-salvador/csj

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/sv/csj-sv/rulings-search/v1` 🔔 | `csj_sv_rulings_search` | Dataset · 1 crédito | — | Search the jurisprudencia the Corte Suprema de Justicia de El Salvador publishes: every resolution since 1951 from the Corte Plena and its Salas to the Cámaras, Tribunales de Sentencia and Juzgados. Free text matches the reference number, the court, the decision, the facts, the headnotes and the full text. Filter by `court_type`, `court`, `subject` (the area of law), `proceeding_type`, `type` (the kind of resolution), `crime`, `registration_number` (the reference number), `year` and the ruling date (`from_date`/`to_date`). Each result carries the original document, kept by Croma, and links to the record and the document on the court's own site. Served by Croma (`as_of` says how current the data is). |
| `/sv/csj-sv/ruling/v1` 🔔 | `csj_sv_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one resolution from the jurisprudencia of El Salvador's Corte Suprema de Justicia by its `id` from a search result (e.g. `1138697`) or its `official_url`: its full text, the reference number, the court, the area of law, the kind of proceeding and of resolution, the decision, the headnotes, the original document as the court published it, and the links to the record and the document on the court's own site. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |
| `/sv/csj-sv/laws-search/v1` 🔔 | `csj_sv_laws_search` | Dataset · 1 crédito | — | Search El Salvador's legislation as the Corte Suprema de Justicia's documentation center keeps it: more than 10,000 legal texts published in the Diario Oficial since 1821, from the codes and laws to executive decrees, regulations, agreements and municipal ordinances. Free text matches the name, the documentation center's summary and the consolidated text. Filter by `type`, `status` (`vigente`, `caducada`, `derogada`), `subject`, `number`, `municipality`, `department`, `year` and the publication date (`from_date`/`to_date`). Each result carries Croma's copy of the original document and links to the record and the document on the court's own site. Served by Croma (`as_of` says how current the data is). |
| `/sv/csj-sv/law/v1` 🔔 | `csj_sv_law` | Dataset · 1 crédito | `law_id` | Retrieve one legal text of El Salvador by its `id` from a search result (e.g. `558819`, the Código Penal) or its `official_url`: its consolidated text, status, every amendment with its act and Croma's copy of its own text, the rulings related to it, and every version of its document Croma has kept. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### Ministerio de Hacienda de El Salvador

Guía: https://docs.usecroma.com/guides/el-salvador/facturacion-electronica

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/sv/hacienda-sv/dte/v1` 🔔 | `hacienda_sv_dte` | Live · 10 créditos | `generation_code` | Verify an electronic tax document (DTE) issued in El Salvador against the Ministerio de Hacienda by its código de generación, or the link printed in its QR code: whether Hacienda holds it, its status (`received`, `received_with_notes`, `adjusted`, `rejected`, `invalidated`), the sello de recepción, the número de control, its type, issue date and time, when Hacienda processed it, the totals and taxes, and every line. Read live from Hacienda on each call. The receptor's identity is never returned. |

### Ministerio de Turismo de El Salvador

Guía: https://docs.usecroma.com/guides/el-salvador/turismo

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/sv/mitur-sv/places-search/v1` 🔔 | `mitur_sv_places_search` | Dataset · 1 crédito | — | Search El Salvador's official tourism directory, kept by the Ministerio de Turismo: destinations, public and private tourist sites, restaurants, lodging, transport, recreation, tourist information, surf schools and certified tour guides. Free text matches the name, description, address, town and region. Filter by `kind`, `theme` (`surf_city`, `bitcoin`, `nature_adventure`, `archaeology`, `towns`, `wellness`, `regional`), `department`, `municipality`, the `language` a guide works in, and `registered_only` for businesses in the national tourism registry. Businesses carry the contact details the directory publishes; guides carry their languages and area, not personal contacts. Served by Croma (`as_of` says how current the data is). |
| `/sv/mitur-sv/place/v1` 🔔 | `mitur_sv_place` | Dataset · 1 crédito | `place_id` | Retrieve one place from El Salvador's official tourism directory by its `id` from a search result (e.g. `2905`), its `slug` or its `official_url`: everything the search returns plus a destination's description and its photos, each with Croma's copy of the photo and the link to it on the official site. |
| `/sv/mitur-sv/events-search/v1` 🔔 | `mitur_sv_events_search` | Dataset · 1 crédito | — | Search the official agenda of El Salvador's Ministerio de Turismo: festivals, fairs, concerts, sports and cultural events across the country, each with its dates, venue, department and links for more information. Without `from_date` it returns events that have not ended yet. Filter by date range (`from_date`/`to_date`, matched against the days the event runs), `department` and free text over the name and venue. Served by Croma (`as_of` says how current the data is). |

## Bolivia

### Tribunal Constitucional Plurinacional de Bolivia

Guía: https://docs.usecroma.com/guides/bolivia/tcp

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/bo/tcp-bo/rulings-search/v1` 🔔 | `tcp_bo_rulings_search` | Dataset · 1 crédito | — | Search the jurisprudencia of Bolivia's Tribunal Constitucional Plurinacional and its predecessor: every sentencia, auto, declaración and vote since 1999. Free text matches the resolution number, the case numbers, the chamber, the action and the full text. Filter by `type`, `chamber`, `proceeding_type` (the constitutional action), `reporting_judge`, `department`, `registration_number` (the resolution number), `case_number`, `year` and the ruling date (`from_date`/`to_date`). Each result carries the original document, kept by Croma, and a link to the resolution's page at the court. Served by Croma (`as_of` says how current the data is). |
| `/bo/tcp-bo/ruling/v1` 🔔 | `tcp_bo_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one resolution of Bolivia's Tribunal Constitucional Plurinacional by its `id` from a search result (e.g. `202697`) or its `official_url`: its full text, the resolution number, the chamber, the reporting justice, the constitutional action, the department, the case files, the original document as the court published it, and the link to its page at the court. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### Tribunal Supremo de Justicia de Bolivia

Guía: https://docs.usecroma.com/guides/bolivia/tsj

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/bo/tsj-bo/rulings-search/v1` 🔔 | `tsj_bo_rulings_search` | Dataset · 1 crédito | — | Search the jurisprudencia of Bolivia's Tribunal Supremo de Justicia: every auto supremo, sentencia and resolución its chambers have published since 2001. Free text matches the resolution and case numbers, the chamber, the area of law, the outcome, the court's jurisprudence notes and the full text. Filter by `chamber`, `type`, `subject`, `outcome`, `registration_number`, `case_number`, `reporting_judge`, `department`, `year` and the ruling date (`from_date`/`to_date`). Each result carries the document, kept by Croma, and a link to the resolution on the court's own site. Served by Croma (`as_of` says how current the data is). |
| `/bo/tsj-bo/ruling/v1` 🔔 | `tsj_bo_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one resolution of Bolivia's Tribunal Supremo de Justicia by its `id` from a search result (e.g. `11378`) or its `official_url`: its full text, the resolution and case numbers, the chamber, the kind of resolution and how it was resolved, the area of law, the reporting justice, the court's jurisprudence notes, the document as the court published it, and a link to the resolution on the court's own site. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

## Japón

### Courts of Japan

Guía: https://docs.usecroma.com/guides/japan/courts

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/jp/courts-jp/rulings-search/v1` 🔔 | `courts_jp_rulings_search` | Dataset · 1 crédito | — | Search the case law the courts of Japan publish: about 68,000 rulings of the Supreme Court, the high courts and the lower courts since 1947, across the administrative, labour and intellectual property collections too. Free text in Japanese matches the case name, the court's summary, the statutes cited and the full text. Filter by `collection`, `court` (matched from the start of its name), `case_number`, `year` and the ruling date (`from_date`/`to_date`). Each result carries the court's document, kept by Croma, and a link to the ruling's page at the courts. Served by Croma (`as_of` says how current the data is). |
| `/jp/courts-jp/ruling/v1` 🔔 | `courts_jp_ruling` | Dataset · 1 crédito | `ruling_id` | Retrieve one ruling of the courts of Japan by its `id` from a search result (e.g. `93117`) or its `official_url`: its full text, the case number and name, the court, the date, the outcome, the court's summary and the statutes cited, the court's document as published, and the link to its page at the courts. The text comes back a character range at a time (`offset`, `limit`); follow `next_offset` until `has_more` is false. |

### National Tax Agency of Japan

Guía: https://docs.usecroma.com/guides/japan/nta

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/jp/nta/companies-search/v1` 🔔 | `nta_companies_search` | Dataset · 1 crédito | — | Search Japan's corporate number register (法人番号), about six million companies and other legal entities, by any part of the name in kanji, kana or English, narrowed by `prefecture` (name or JIS code), `city`, `entity_type` (the legal form), `status` (`active` or `closed`), `change_type` (the last change the register recorded) and the date of that change (`from_date`/`to_date`). Each result carries the corporate number, the names, the legal form, the head office, the registration status with any closure, and the last change. Served by Croma from its copy of the register (`as_of` says how current the data is). |
| `/jp/nta/company/v1` 🔔 | `nta_company` | Dataset · 1 crédito | `corporate_number` | Retrieve one Japanese company or other legal entity by its 13-digit corporate number (法人番号), e.g. `1180301018771`: the registered name with its reading and English form, the legal form, the head office, the registration status with any closure and successor, and the last change the register recorded. Served by Croma from its copy of the register (`as_of` says how current the data is). |

## Guatemala

### Mintrabajo

Guía: https://docs.usecroma.com/guides/guatemala/mintrabajo

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/gt/mintrabajo-gt/labour-indicators/v1` 🔔 | `mintrabajo_gt_labour_indicators` | Dataset · 1 crédito | — | Guatemala's labour market indicators from the INE household surveys as the Ministry of Labour publishes them (ENEI 2012-2022, ENCOVI 2023, quarterly ENEIC since 2024): working-age population, labour force, employed, unemployed, informal and underemployed with their rates and the average labour income, for the whole country and by sex, area, age group, ethnic group, economic activity and occupational category. Filter by survey, breakdown and years. Newest round first. Served by Croma (`as_of` says how current the data is). |
| `/gt/mintrabajo-gt/igss-contributors/v1` 🔔 | `mintrabajo_gt_igss_contributors` | Dataset · 1 crédito | — | Contributing members of Guatemala's social security institute (IGSS) by month since January 2017, for each of the 22 departments and four activities (agricultural, export and maquila, the rest of the private sector, the public sector), as the Ministry of Labour publishes them. Filter by department, activity and dates. Newest month first. Served by Croma (`as_of` says how current the data is). |
| `/gt/mintrabajo-gt/minimum-wage/v1` 🔔 | `mintrabajo_gt_minimum_wage` | Dataset · 1 crédito | — | Guatemala's monthly minimum wage since 1995 for the agricultural, non-agricultural and export-and-maquila activities in each economic circumscription (CE1, the department of Guatemala; CE2, the rest of the country): the nominal wage in force each year and its real value by month, deflated by the consumer price index, as the Ministry of Labour publishes them. Filter by measure, activity, circumscription and years. Newest first. Served by Croma (`as_of` says how current the data is). |
| `/gt/mintrabajo-gt/child-labour-risk/v1` 🔔 | `mintrabajo_gt_child_labour_risk` | Dataset · 1 crédito | — | The Ministry of Labour's child labour risk model (MIRTI) for each of Guatemala's 340 municipalities: the estimated share of children in child labour with its confidence interval and precision, the children behind it, and the risk level against the country (1 to 5) and against the municipality's own region. Filter by department, region or risk level, or search a municipality by name. Highest prevalence first. Served by Croma (`as_of` says how current the data is). |
| `/gt/mintrabajo-gt/publications-search/v1` 🔔 | `mintrabajo_gt_publications_search` | Dataset · 1 crédito | — | Every report, bulletin, cartilla and data file the Ministry of Labour publishes on its labour market statistics page: the employer reports since 2021, studies on women, children, indigenous peoples and migration, trade union bulletins, labour demand surveys, the ENCOVI 2023 child labour report with its data and scripts, and the MIRTI national and regional sheets, each with a byte-identical copy kept by Croma. Search by words in the title or section, filter by format. Newest first. Served by Croma (`as_of` says how current the data is). |

## Venezuela

### SENIAT

Guía: https://docs.usecroma.com/guides/venezuela/seniat

| Endpoint | Herramienta MCP | Modo | Requeridos | Qué hace |
| - | - | - | - | - |
| `/ve/seniat/rif/v1` 🔔 | `seniat_rif` | Live · 10 créditos | `rif` | Look up a Venezuelan taxpayer by RIF in SENIAT's Registro de Información Fiscal. Returns the registered name and trade name, the economic activity, the VAT condition (ordinary or special taxpayer, withholding agent) and the VAT withholding rate (75% or 100%). `found: false` when no taxpayer has that RIF. |
