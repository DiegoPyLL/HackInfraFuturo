# Índice comparativo de comunas y validación contra el ICVU

Este documento explica tres cosas:

1. el índice que compara comunas con las mismas bases oficiales que usa la búsqueda;
2. cómo se valida cada texto que produce la búsqueda contra su base real;
3. qué se comprobó de las cifras del ICVU del pitch (PR #103) y qué no se pudo comprobar.

El código está en `hif/zona/indice.py` y `hif/zona/validar.py`. Para correr todas las validaciones:

```
python scripts/precargar_nacional.py todo   # baja las bases a data/nacional/
python scripts/validar_textos.py            # textos, índice vs. ICVU y lo que falta
```

## 1. El índice comparativo

La página **`/indice`** de la app explica este cálculo paso a paso con los datos reales de la comuna que se elija, muestra el parecido de cada indicador con el ICVU y deja cambiar el peso de cada dimensión en el navegador. Se abre desde el panel «Comunas» y desde la ficha de cada comuna en el globo. Los datos salen de `GET /api/indice/metodo` (`hif/zona/metodo.py`), que lee `data/comunas/indice.json`, `icvu.json` y `precios.json`.

Cada comuna recibe un percentil de 0 a 100 en cada indicador, frente a las 346 comunas del país. Más alto es mejor. El percentil de una dimensión es el promedio de sus indicadores, y el puntaje de la comuna es el promedio de sus dimensiones.

| Indicador | Dimensión | Fuente | Equivalente en el ICVU |
|---|---|---|---|
| Viviendas con alcantarillado (%) | Servicios básicos | Censo 2024 (INE) | SM 06 · Servicios sanitarios (SISS) |
| Viviendas con agua de la red pública (%) | Servicios básicos | Censo 2024 (INE) | — |
| Casos policiales por 100 mil hab. | Seguridad | CEAD 2025 | VE 04 · Seguridad |
| Delitos violentos por 100 mil hab. | Seguridad | CEAD 2025 | SC 05 · Violencia |
| MP2,5 declarado por industrias (t/año por 10 mil hab.) | Medio ambiente | RETC 2025 (MMA) | SM 04 · Emisiones (RETC) |
| Hogares que se calefaccionan con leña (%) | Medio ambiente | Censo 2024 (INE) | — |
| Áreas verdes con mantenimiento (m²/hab.) | Medio ambiente | SINIM (SUBDERE) y Censo 2024 | VE 06 · Acceso a áreas verdes |
| Centros de atención primaria y urgencia por 10 mil hab. | Salud y educación | MINSAL (feb. 2026) | SM 01 (aproximado) |
| Matrícula escolar por cada 100 niños y jóvenes de 5 a 17 años | Salud y educación | MINEDUC 2026 y Censo 2024 (INE) | SC 01 · Acceso a educación (aproximado) |
| Hogares con internet fija (%) | Conectividad digital | Censo 2024 (INE) | — |

**Colegios: se cuentan cupos, no edificios.** Hasta el 6 de diciembre de 2026 el indicador era «establecimientos por 10 mil habitantes», y además no tenía datos: el RAR del MINEDUC no se pudo abrir al generar el índice. Con los datos recuperados, ese indicador medía sobre todo lo rural que es una comuna (correlación de −0,73 con la población), porque en el campo hay muchas escuelas chicas. Ahora es la matrícula de los colegios de la comuna por cada 100 personas de 5 a 17 años. La población de 5 a 17 años se estima con los grupos de 5 años del Censo 2024: 5–9, más 10–14, más 3/5 de 15–19. Puede pasar de 100: incluye párvulos y adultos de esos colegios, y alumnos que viven en otra comuna (Providencia llega a 197). Para recalcular solo este indicador: `python scripts/precargar_nacional.py escuelas edad_escolar` y `python scripts/precargar_comunas.py --colegios`.

**Cuando falta un dato, se dice.** Un indicador sin dato no se rellena con un promedio. La comuna lo lleva en «faltan» y su texto dice «Sin dato en: …». Si el municipio declaró al SINIM una superficie de áreas verdes que cambió 5 veces o más de un año a otro, el dato se marca como dudoso y no se usa. Le pasa a 24 comunas; Buin, por ejemplo, declaró 27,8 millones de m² en 2024 y 438 mil en 2025.

## 2. Validación contra el ICVU 2025

El ICVU (CChC e Instituto de Estudios Urbanos UC) es un índice independiente que cubre 99 comunas. Si nuestras bases están bien leídas, las comunas que el ICVU pone en nivel alto deberían quedar más arriba en nuestro índice.

| Nivel ICVU 2025 | Comunas | Puntaje promedio en nuestro índice |
|---|---|---|
| Bajo | 39 | 60,3 |
| Medio bajo | 33 | 66,7 |
| Medio alto | 14 | 69,1 |
| Alto | 13 | 74,7 |

- **El orden coincide:** el puntaje promedio sube con cada nivel del ICVU.
- **La correlación de rangos de Spearman es 0,572:** moderada y positiva. Era 0,466 antes de recuperar la matrícula escolar.
- **Hay 5 discrepancias fuertes:** Conchalí, El Bosque, La Granja, Padre Hurtado y Pedro Aguirre Cerda.
  - Son comunas del Gran Santiago con muy buenos servicios básicos y conectividad, pero bajas en lo que el ICVU mide y este índice no: empleo, ingresos, negocios y vivienda.
  - Los centros de salud se siguen contando por habitante: en una comuna central la gente los usa aunque viva en otra.

## 3. Validación de cada texto

`hif/zona/validar.py` vuelve a revisar cada frase de la ficha que sale de un archivo nacional (Censo 2024, CEAD, SINIM, ICVU, norma lumínica e índice). No usa el código que escribió la frase: toma la fila de la base, calcula de nuevo las cifras y comprueba que cada número de la frase esté entre ellas, o que sea una constante declarada (un año, un decreto, un estándar como «10 m² por habitante»).

- **Resultado:** 3.103 frases de las 346 comunas, **0 fallas**.
- **Prueba de que detecta errores:** si en el texto de Calbuco «33,0 %» se cambia por «38,0 %», la validación falla (`tests/test_peritaje.py`).
- **Las frases de servicios en vivo** (tsunami, volcanes, DGA, SISS, SMA) las sigue verificando `hif.verify` cuando el modelo las cita.

## 4. Las cifras del ICVU en el pitch (PR #103)

| Cifra del PITCH.md | Resultado | Cómo se comprobó |
|---|---|---|
| 39 comunas en nivel bajo en el ICVU 2025 | ✔ | Conteo de las 99 comunas del informe 2015–2025: 13 alto, 14 medio alto, 33 medio bajo, 39 bajo. |
| 3.998.196 habitantes en esas 39 comunas | ✔ | Suma de la población del Censo 2024 de esas 39 comunas: da exactamente 3.998.196. |
| Las 99 comunas son cerca del 80 % de la población | ✔ | 14.654.114 de 18.480.432 habitantes (79,3 %). |
| Mejillones (14 mil) y Calbuco (36 mil) no están en el ICVU | ✔ | Censo 2024: 14.084 y 36.474 habitantes; no aparecen entre las 99. |
| Ciudades intermedias en nivel bajo: de 12 a 18 de 29 entre 2015 y 2025 | ✔ | Documento ICVU 2025, Tablas 1 y 2 (41,4 % y 62,1 % de 29) y Conclusiones. |
| El ICVU solo mide comunas de más de 50 mil habitantes | ✘ **Corregido** | El documento 2025 no fija ese umbral. Cruzando las 99 con el Censo 2024: están todas las de 50 mil o más y 9 más chicas, la menor Chillán Viejo (32.688). |
| ICVU 2024: salud y medioambiente es la dimensión peor evaluada (64 % en medio bajo o bajo) | **Retirado del pitch** | El PDF 2024 no se puede leer como texto y el informe 2025 no lo dice. |

## 5. Lo que no tenemos

**Del ICVU:**
- **Puntajes por dimensión de cada comuna.** Los PDF publicados traen el nivel general y flechas de cambio por dimensión, pero las flechas son imágenes. Solo se usa el nivel general 2015 y 2025.
- **Las 247 comunas fuera del ICVU** (todas de menos de 50 mil habitantes): el índice no las cubre. La búsqueda lo dice y propone pedir los indicadores SIEDU al INE.

**Del índice comparativo:**
- **Dimensiones que no mide:** empleo e ingresos (CASEN), negocios (SII) y vivienda (hacinamiento y calidad de la construcción). Son las que más pesan en las discrepancias con el ICVU.

**De las bases nacionales:**
- **Categoría de desempeño de los colegios:** la base descargable de la Agencia de Calidad llega a 2019. Se remite al buscador oficial con el RBD de cada colegio.
- **Calidad del agua potable por dirección:** la SISS publica el cumplimiento de la NCh 409 por servicio, no por punto. La búsqueda deja el borrador de la solicitud.
- **Red hidrográfica oficial:** no hay una capa consultable de quebradas. Se usa OpenStreetMap, marcado como aproximado.
- **Brillo nocturno medido:** no hay una medición oficial. Solo se informa si la comuna es Área Astronómica (norma lumínica).
- **Suelos contaminados:** el catastro del MMA no tiene un servicio consultable.

## 6. Precio de la vivienda: un eje aparte

El precio **no entra al puntaje**. «Más caro» no es «mejor» y, si entrara, el índice terminaría midiendo ingresos. Va en el globo como el grupo «Precio de la vivienda (no entra al índice)» del botón «Comunas», con su propia escala naranja: más claro, más barata; más oscuro, más cara. El código está en `hif/zona/precios.py` y los datos en `data/comunas/precios.json`, que se versiona para que la demo funcione sin red:

```
uv run python scripts/precargar_precios.py
```

| Indicador | Fuente | Cobertura |
|---|---|---|
| Calidad de vida frente a su precio | Índice comparativo frente al precio de venta de Aguila | Comunas con avisos suficientes (107) |
| Precio de venta por m² (UF) | Índice de precios Aguila, CC BY 4.0: mediana de avisos de casas y departamentos, ponderada por la cantidad de avisos | 107 comunas (30 avisos o más por tipo) |
| Arriendo por m² al mes ($) | Índice de precios Aguila, CC BY 4.0 | Comunas con 30 avisos de arriendo o más |
| Predios exentos de contribuciones (%) | SII, Estadísticas de Bienes Raíces por comuna, predios no agrícolas | 345 comunas (falta Antártica) |
| Avalúo fiscal promedio por predio (millones de $) | SII, ídem | 345 comunas |

**Calidad frente a precio** es el percentil del puntaje del índice menos el percentil del precio de venta, calculado solo entre las comunas que tienen los dos. Si una comuna da +50, está 50 puntos de percentil más arriba en calidad de vida que en precio: rinde más de lo que cuesta. En la Región Metropolitana encabezan Conchalí, El Bosque y Cerro Navia; abajo quedan Providencia y Santiago. A nivel país, las más negativas son balnearios (Puchuncaví, Zapallar, Pucón), donde el precio lo fija la segunda vivienda.

**Por qué el % de exentos y no el avalúo.** De las cifras del SII, el % de predios exentos es la que mejor sigue al precio de mercado: correlación de rangos de Spearman de −0,83 con la mediana de Aguila en las 107 comunas que tienen las dos. El avalúo promedio llega a 0,60, porque lo inflan la industria y el comercio (Mejillones queda sobre Vitacura). El avalúo mediano no sirve: cada estacionamiento y cada bodega es un predio aparte, y por eso Vitacura queda bajo La Pintana.

**Lo que no se usa:**
- **Portal Inmobiliario.** Es de Mercado Libre, que cerró la búsqueda de su API (responde 403) y no permite raspar el sitio.
- **SoSafe.** No tiene datos abiertos y su app no se raspa (ver `docs/solicitudes/sosafe.md`). Además, cubriría solo las comunas donde se usa la app y mediría cuánto se usa más que la inseguridad.
