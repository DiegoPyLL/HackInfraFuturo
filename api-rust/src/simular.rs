//! Simular un edificio en un punto (hif/zona/simular.py): sombra el 21 de junio, gente que llega, traslados, plazas,
//! consultorio, colegios y la altura que permite el plan. Es una simulación (≈) con lo que la persona escribe y con
//! cifras oficiales del lugar; cada resultado dice de dónde sale y qué supone.

use std::collections::HashMap;
use std::path::Path;

use serde_json::{json, Map, Value};

use crate::cuadra::{self, distancia, miles, n, objeto};
use crate::geo::{self, Plano, Punto};
use crate::{capacidad, norma, py, sol};

pub const ALTURA_PISO_M: f64 = 2.7;
const PERSONAS_POR_HOGAR_PAIS: f64 = 2.8;
const HORAS_MINIMAS: f64 = 1.0;
const CELDAS_MAXIMAS: f64 = 20_000.0;

fn limites(clave: &str) -> (i64, i64) {
    match clave {
        "pisos" => (1, 80),
        "viviendas" => (0, 5000),
        "frente_m" | "fondo_m" => (5, 300),
        _ => (2, 400), // altura_m
    }
}

fn numero(cuerpo: &Map<String, Value>, clave: &str, defecto: Option<f64>) -> Result<Option<f64>, String> {
    let valor = cuerpo.get(clave);
    if valor.is_none_or(|v| v.is_null() || v.as_str() == Some("")) {
        return Ok(defecto);
    }
    let n = py::decimal_de(valor.unwrap_or(&Value::Null)).ok_or_else(|| format!("«{clave}» debe ser un número."))?;
    let (minimo, maximo) = limites(clave);
    if !n.is_finite() || !(minimo as f64 <= n && n <= maximo as f64) {
        return Err(format!("«{clave}» debe estar entre {minimo} y {maximo}."));
    }
    Ok(Some(n))
}

/// La entrada limpia, o el mensaje para la persona.
pub fn normalizar(cuerpo: &Value) -> Result<Map<String, Value>, String> {
    let Some(cuerpo) = cuerpo.as_object() else {
        return Err("Se espera un objeto JSON con lat, lon, pisos y viviendas.".into());
    };
    let (lat, lon, radio) = cuadra::validar(cuerpo.get("lat"), cuerpo.get("lon"), cuerpo.get("radio"))?;
    let pisos = numero(cuerpo, "pisos", Some(20.0))?.filter(|x| *x != 0.0).unwrap_or(20.0).trunc() as i64;
    let altura = numero(cuerpo, "altura_m", None)?;
    let giro = match cuerpo.get("giro").filter(|v| py::verdadero(Some(v))) {
        None => 0.0,
        Some(v) => py::decimal_de(v).map(|g| py::modulo(g, 180.0)).unwrap_or(0.0),
    };
    let viviendas = numero(cuerpo, "viviendas", Some(200.0))?.filter(|x| *x != 0.0).unwrap_or(0.0).trunc() as i64;
    let mut e = Map::new();
    e.insert("lat".into(), json!(lat));
    e.insert("lon".into(), json!(lon));
    e.insert("radio_m".into(), radio.into());
    e.insert("pisos".into(), pisos.into());
    e.insert("altura_m".into(), json!(py::redondear(altura.unwrap_or(pisos as f64 * ALTURA_PISO_M), 1)));
    e.insert("altura_supuesta".into(), altura.is_none().into());
    e.insert("viviendas".into(), viviendas.into());
    e.insert("frente_m".into(), json!(numero(cuerpo, "frente_m", Some(30.0))?));
    e.insert("fondo_m".into(), json!(numero(cuerpo, "fondo_m", Some(30.0))?));
    e.insert("giro".into(), json!(giro));
    Ok(e)
}

fn frase(clave: &str, texto: &str, certeza: &str, como: &str, fuente: &str, url: &str) -> Value {
    json!({"clave": clave, "texto": texto, "certeza": certeza, "como": como, "fuente": fuente, "url": url})
}

struct Paso {
    hora: String,
    elevacion: f64,
    azimut: f64,
    largo_m: i64,
    metros: Vec<Punto>,
    caja: (f64, f64, f64, f64),
}

/// La sombra del edificio el día con menos sol: un polígono por cada media hora y a cuánta gente le quita sol.
fn sombra(e: &Map<String, Value>, manzanas: &[Value], anio: i32) -> Map<String, Value> {
    let f = |k: &str| e[k].as_f64().unwrap_or(0.0);
    let (lat, lon, altura) = (f("lat"), f("lon"), f("altura_m"));
    let dia = sol::solsticio_invierno(anio);
    let plano = Plano::new(lat, lon);
    let planta = geo::rectangulo(f("frente_m"), f("fondo_m"), f("giro"));
    let pasos: Vec<Paso> = sol::horas(lat, lon, dia)
        .into_iter()
        .map(|h| {
            let poligono = sol::sombra(&planta, altura, h.elevacion, h.azimut);
            let caja = geo::caja(poligono.iter().copied());
            Paso { largo_m: py::redondear_entero(sol::largo_sombra(altura, h.elevacion)), hora: h.hora, elevacion: h.elevacion,
                   azimut: h.azimut, metros: poligono, caja }
        })
        .collect();
    let fecha = dia.format("%Y-%m-%d").to_string();
    if pasos.is_empty() {
        return objeto(json!({"certeza": "sin_dato", "fecha": fecha, "pasos": [], "personas": null, "area_m2": 0, "manzanas": {},
                             "motivo": "Ese día el sol no sube más de 10° en este lugar."}));
    }
    let (oeste, sur, este, norte) = geo::caja(pasos.iter().flat_map(|p| p.metros.iter().copied()));
    let lado = 5.0f64.max(((este - oeste) * (norte - sur) / CELDAS_MAXIMAS).sqrt());
    let hora_paso = sol::PASO_MINUTOS as f64 / 60.0;
    let mut horas: HashMap<(i64, i64), f64> = HashMap::new();
    let (nx, ny) = (((este - oeste) / lado) as i64 + 1, ((norte - sur) / lado) as i64 + 1);
    for i in 0..nx {
        let x = oeste + (i as f64 + 0.5) * lado;
        for j in 0..ny {
            let y = sur + (j as f64 + 0.5) * lado;
            if geo::en_convexo(x, y, &planta) {
                continue; // debajo del edificio
            }
            let cuantos = pasos.iter().filter(|p| p.caja.0 <= x && x <= p.caja.2 && p.caja.1 <= y && y <= p.caja.3 && geo::en_convexo(x, y, &p.metros)).count();
            if cuantos > 0 {
                horas.insert((i, j), cuantos as f64 * hora_paso);
            }
        }
    }
    let area = horas.values().filter(|h| **h >= HORAS_MINIMAS).count() as f64 * lado * lado;
    let mut personas = 0.0;
    let mut por_manzana = Map::new();
    let mut con_gente = 0;
    for m in manzanas {
        let anillos: Vec<Vec<Punto>> = m["anillos"].as_array().into_iter().flatten()
            .map(|a| a.as_array().into_iter().flatten().filter_map(|p| Some(plano.a_metros(p.get(0)?.as_f64()?, p.get(1)?.as_f64()?))).collect())
            .collect();
        let (o, s, es, no) = geo::caja(anillos.iter().flatten().copied());
        let gente = m.get("personas").and_then(Value::as_f64).unwrap_or(0.0);
        if es < oeste || o > este || no < sur || s > norte || gente == 0.0 {
            continue;
        }
        con_gente += 1;
        let (mut total, mut a_la_sombra) = (0i64, 0i64);
        let (i0, i1) = (py::division_entera(o - oeste, lado) as i64, py::division_entera(es - oeste, lado) as i64);
        let (j0, j1) = (py::division_entera(s - sur, lado) as i64, py::division_entera(no - sur, lado) as i64);
        for i in i0..=i1 {
            let x = oeste + (i as f64 + 0.5) * lado;
            for j in j0..=j1 {
                let y = sur + (j as f64 + 0.5) * lado;
                if anillos.iter().filter(|a| geo::en_anillo(x, y, a)).count() % 2 == 0 {
                    continue;
                }
                total += 1;
                if horas.get(&(i, j)).copied().unwrap_or(0.0) >= HORAS_MINIMAS {
                    a_la_sombra += 1;
                }
            }
        }
        if total > 0 && a_la_sombra > 0 {
            let parte = a_la_sombra as f64 / total as f64;
            personas += gente * parte;
            por_manzana.insert(py::texto_de(&m["id"]), json!({"sombra": py::redondear(parte, 2), "pierden_sol": py::redondear_entero(gente * parte)}));
        }
    }
    // max() y min() de Python: el primero entre iguales
    let mut mayor = &pasos[0];
    let mut menor = &pasos[0];
    for p in &pasos[1..] {
        if p.largo_m > mayor.largo_m { mayor = p; }
        if p.largo_m < menor.largo_m { menor = p; }
    }
    let (desde, hasta) = (pasos[0].hora.clone(), pasos[pasos.len() - 1].hora.clone());
    let mut s = Map::new();
    s.insert("certeza".into(), "aproximado".into());
    s.insert("fecha".into(), fecha.into());
    s.insert("desde".into(), desde.clone().into());
    s.insert("hasta".into(), hasta.clone().into());
    s.insert("paso_min".into(), sol::PASO_MINUTOS.into());
    s.insert("elevacion_minima".into(), json!(sol::ELEVACION_MINIMA));
    s.insert("malla_m".into(), json!(py::redondear(lado, 1)));
    s.insert("area_m2".into(), py::redondear_entero(area).into());
    s.insert("personas".into(), if manzanas.is_empty() { Value::Null } else { py::redondear_entero(personas).into() });
    s.insert("manzanas_con_gente".into(), con_gente.into());
    s.insert("manzanas".into(), Value::Object(por_manzana));
    s.insert("largo_mayor_m".into(), mayor.largo_m.into());
    s.insert("hora_mayor".into(), mayor.hora.clone().into());
    s.insert("largo_menor_m".into(), menor.largo_m.into());
    s.insert("hora_menor".into(), menor.hora.clone().into());
    s.insert("planta".into(), json!(planta.iter().map(|&(x, y)| { let (a, b) = plano.a_grados(x, y); json!([a, b]) }).collect::<Vec<_>>()));
    s.insert("pasos".into(), json!(pasos.iter().map(|p| json!({
        "hora": p.hora, "elevacion": p.elevacion, "azimut": p.azimut, "largo_m": p.largo_m,
        "poligono": p.metros.iter().map(|&(x, y)| { let (a, b) = plano.a_grados(x, y); json!([py::redondear(a, 6), py::redondear(b, 6)]) }).collect::<Vec<_>>()
    })).collect::<Vec<_>>()));
    s.insert("supuestos".into(), json!([
        "Suelo plano y edificio de planta rectangular con techo plano.",
        "No descuenta la sombra que ya dan los edificios que existen: es la sombra nueva como máximo.",
        "La gente de cada manzana se reparte parejo dentro de ella.",
        format!("Se cuenta el sol de {desde} a {hasta} (a más de {}° sobre el horizonte), cada {} minutos.", miles(sol::ELEVACION_MINIMA, 0), sol::PASO_MINUTOS)
    ]));
    s.insert("fuente".into(), "Posición del sol: fórmulas de la NOAA".into());
    s.insert("url".into(), sol::URL_NOAA.into());
    s
}

fn quitar_coma_cero(t: String) -> String {
    t.strip_suffix(",0").map(String::from).unwrap_or(t)
}

fn alto_txt(x: f64) -> String {
    miles(x, if x.fract() == 0.0 { 0 } else { 1 })
}

/// La simulación completa. `e` es la entrada ya normalizada.
pub async fn simular(datos: &Path, e: Map<String, Value>) -> Value {
    let f = |k: &str| e[k].as_f64().unwrap_or(0.0);
    let (lat, lon, radio) = (f("lat"), f("lon"), e["radio_m"].as_i64().unwrap_or(cuadra::RADIO_POR_DEFECTO));
    let alcance = sol::largo_sombra(f("altura_m"), sol::ELEVACION_MINIMA) + f("frente_m").hypot(f("fondo_m"));
    let radio_manzanas = ((cuadra::RADIO_MAXIMO + 500) as f64).min((radio as f64).max(alcance + 150.0)).trunc() as i64;
    let (todas, motivo) = match cuadra::manzanas(lat, lon, radio_manzanas, "2024").await {
        Ok(t) => (t, String::new()),
        Err(cuadra::SinServicio(m)) => (Vec::new(), m),
    };
    let cerca: Vec<Value> = todas.iter().filter(|m| {
        let c = &m["centro"];
        geo::distancia_m(lat, lon, c[1].as_f64().unwrap_or(f64::NAN), c[0].as_f64().unwrap_or(f64::NAN)) <= radio as f64
    }).cloned().collect();
    let t = cuadra::sumar(&cerca, &cuadra::SUMAS);
    let hay_censo = !todas.is_empty() && n(&t, "personas") > 0.0;
    let anio = sol::anio_actual();
    let (e2, todas2) = (e.clone(), todas.clone());
    let s = tokio::task::spawn_blocking(move || sombra(&e2, &todas2, anio)).await.unwrap_or_default();
    let mut frases: Vec<Value> = Vec::new();
    let censo = cuadra::ine();
    let (cf, cu) = (py::texto_de(&censo["fuente"]), py::texto_de(&censo["url"]));

    // --- sombra ---
    if s.get("pasos").and_then(Value::as_array).is_some_and(|p| !p.is_empty()) {
        let st = |k: &str| py::texto_de(&s[k]);
        let base = format!("El 21 de junio, el día con menos sol, un edificio de {} m da una sombra de {} m a las {} y de {} m a las {}.",
            alto_txt(f("altura_m")), miles(s["largo_menor_m"].as_f64().unwrap_or(0.0), 0), st("hora_menor"),
            miles(s["largo_mayor_m"].as_f64().unwrap_or(0.0), 0), st("hora_mayor"));
        frases.push(frase("sombra.largo", &base, "aproximado", "altura ÷ tangente de la elevación del sol", &st("fuente"), &st("url")));
        if s["personas"].is_null() {
            frases.push(frase("sombra.personas", "No pudimos contar a cuánta gente le quita sol: el servicio de manzanas del Censo 2024 no respondió.",
                "sin_dato", "", &cf, &cu));
        } else {
            let p = s["personas"].as_f64().unwrap_or(0.0);
            let area = miles(s["area_m2"].as_f64().unwrap_or(0.0), 0);
            let texto = if p != 0.0 {
                format!("Unas {} personas viven donde esa sombra dura una hora o más ese día ({area} m² de suelo).", miles(p, 0))
            } else {
                format!("Esa sombra dura una hora o más sobre {area} m² de suelo, donde el Censo 2024 no registra viviendas.")
            };
            frases.push(frase("sombra.personas", &texto, "aproximado",
                "personas de cada manzana × la parte de la manzana que queda a la sombra 1 hora o más", &format!("{cf} · {}", st("fuente")), &cu));
        }
    }

    // --- gente que llega ---
    let por_hogar = if hay_censo && n(&t, "hogares") != 0.0 { Some(n(&t, "personas") / n(&t, "hogares")) } else { None };
    let mut nuevas: Option<i64> = None;
    let viviendas = e["viviendas"].as_i64().unwrap_or(0);
    if viviendas != 0 {
        let tasa = por_hogar.filter(|x| *x != 0.0).unwrap_or(PERSONAS_POR_HOGAR_PAIS);
        let nv = py::redondear_entero(viviendas as f64 * tasa);
        nuevas = Some(nv);
        let origen = if por_hogar.is_some_and(|x| x != 0.0) {
            format!("{} personas por hogar, el promedio de las manzanas a menos de {}", miles(tasa, 1), distancia(radio as f64))
        } else {
            format!("{} personas por hogar, el promedio del país (aquí no hay manzanas con dato)", miles(tasa, 1))
        };
        let mut texto = format!("{} viviendas traerían unas {} personas.", miles(viviendas as f64, 0), miles(nv as f64, 0));
        if hay_censo {
            texto += &format!(" Hoy viven {} a menos de {}: serían {} % más.", miles(n(&t, "personas"), 0), distancia(radio as f64),
                              miles(100.0 * nv as f64 / n(&t, "personas"), 0));
        }
        frases.push(frase("gente", &texto, "aproximado", &format!("viviendas × {origen}; supone que todas se ocupan"), &cf, &cu));
        if hay_censo {
            let personas = n(&t, "personas");
            let escolares = n(&t, "escolares_6_13") + n(&t, "escolares_14_17");
            let partes = [
                (py::redondear_entero((nv as f64 * n(&t, "ninos_0_5")) / personas), "niños de 0 a 5 años"),
                (py::redondear_entero((nv as f64 * escolares) / personas), "en edad escolar (6 a 17)"),
                (py::redondear_entero((nv as f64 * n(&t, "mayores_60")) / personas), "personas de 60 años o más"),
            ];
            let lista = partes.iter().map(|(n, que)| format!("{} {que}", miles(*n as f64, 0))).collect::<Vec<_>>().join(", ");
            frases.push(frase("edades", &format!("Si se parecen a quienes ya viven aquí, entre ellas habría unos {lista}."), "aproximado",
                "personas nuevas × la proporción de cada edad en las manzanas del radio", &cf, &cu));
            let viajan: f64 = cuadra::TRASLADOS.iter().map(|(k, _)| n(&t, k)).sum();
            if viajan != 0.0 && n(&t, "ocupados") != 0.0 {
                let trabajan = nv as f64 * n(&t, "ocupados") / personas;
                let mut modos: Vec<(i64, &str)> = cuadra::TRASLADOS.iter().filter(|(k, _)| n(&t, k) != 0.0)
                    .map(|(k, nombre)| (py::redondear_entero(trabajan * n(&t, k) / viajan), *nombre)).collect();
                modos.sort_by_key(|m| -m.0);
                let lista = modos.iter().filter(|(n, _)| *n != 0)
                    .map(|(n, nombre)| if *nombre != "a pie" { format!("{} en {nombre}", miles(*n as f64, 0)) } else { format!("{} {nombre}", miles(*n as f64, 0)) })
                    .collect::<Vec<_>>().join(", ");
                frases.push(frase("traslados", &format!("Unas {} trabajarían. Si se mueven como sus vecinos: {lista}.", miles(trabajan, 0)), "aproximado",
                    "personas nuevas × proporción de ocupados × cómo van a trabajar los ocupados del radio", &cf, &cu));
            }
        }
    }

    // --- plazas ---
    let slugs = cuadra::precargas(datos, &cuadra::comunas_cerca(datos, lat, lon, (radio + 2000) as f64));
    let entorno = cuadra::servicios(datos, lat, lon, radio, &slugs, if hay_censo { Some(n(&t, "personas")) } else { None });
    if let (Some(verde), true, Some(nv)) = (entorno.verde_m2, hay_censo, nuevas.filter(|x| *x != 0)) {
        let (antes, despues) = (verde.f() / n(&t, "personas"), verde.f() / (n(&t, "personas") + nv as f64));
        frases.push(frase("plazas", &format!("Las plazas y parques a menos de {} pasarían de {} a {} m² por persona.", distancia(radio as f64), miles(antes, 1), miles(despues, 1)),
            "aproximado", "m² de plazas y parques ÷ personas que viven en el radio, antes y después", &format!("OpenStreetMap · {cf}"), ""));
    }
    let mut no_sabemos: Vec<String> = Vec::new();
    let nv = nuevas.filter(|x| *x != 0);

    // --- consultorio ---
    let (_, territorio) = capacidad::dato_consultorio(lat, lon).await;
    let aps = entorno.datos.iter().find(|d| d["clave"] == "salud.aps" && d["certeza"] != "sin_dato");
    let minsal = capacidad::minsal();
    if let (Some(ts), Some(nv)) = (territorio.as_ref(), nv) {
        let inscritos = ts["inscritos"].as_f64().unwrap_or(1.0);
        frases.push(frase("salud", &format!("Este punto es territorio del {}, que tiene {} personas inscritas. Si las {} nuevas se inscribieran ahí, serían {} % más.",
            py::texto_de(&ts["nombre"]), miles(inscritos, 0), miles(nv as f64, 0), quitar_coma_cero(miles(100.0 * nv as f64 / inscritos, 1))),
            "aproximado", "personas nuevas ÷ personas inscritas en el consultorio; supone que todas se inscriben ahí",
            &py::texto_de(&minsal["fuente"]), &py::texto_de(&minsal["url"])));
    } else if let (Some(aps), Some(_)) = (aps, nv) {
        let detalle = py::texto_de(&aps["detalle"]);
        frases.push(frase("salud", &format!("El consultorio más cercano ({}) queda {}.", detalle.split(" · ").next().unwrap_or(""), py::texto_de(&aps["valor"])),
            "oficial", "distancia en línea recta", &py::texto_de(&aps["fuente"]), &py::texto_de(&aps["url"])));
    }
    if nv.is_some() {
        no_sabemos.push("Cuántas personas más puede atender el consultorio: se publica cuántas tiene inscritas, no su capacidad.".into());
    }

    // --- colegios ---
    let (_, oferta) = capacidad::dato_colegios(datos, lat, lon, capacidad::RADIO_COLEGIOS_M);
    if let (Some(of), Some(nv), true) = (oferta.as_ref(), nv, hay_censo) {
        let llegan = py::redondear_entero(nv as f64 * (n(&t, "escolares_6_13") + n(&t, "escolares_14_17")) / n(&t, "personas"));
        let fuente = of["fuente"].as_object().cloned().unwrap_or_default();
        let (ff, fu) = (py::texto_de(&fuente["fuente"]), py::texto_de(&fuente["url"]));
        let radio_txt = distancia(of["radio_m"].as_f64().unwrap_or(0.0));
        if of["total"].as_f64().unwrap_or(0.0) != 0.0 {
            frases.push(frase("colegios", &format!("Llegarían unos {} en edad escolar. Los {} colegios con aporte del Estado a menos de {radio_txt} ofrecieron {} vacantes de básica y media para la admisión {}.",
                miles(llegan as f64, 0), miles(of["total"].as_f64().unwrap_or(0.0), 0),
                miles(of["vac_basica"].as_f64().unwrap_or(0.0) + of["vac_media"].as_f64().unwrap_or(0.0), 0), py::texto_de(&of["admision"])),
                "aproximado", "vacantes de 1° básico a 4° medio de la etapa regular, sumadas por colegio; no son los cupos que quedan hoy", &ff, &fu));
        } else {
            frases.push(frase("colegios", &format!("Llegarían unos {} en edad escolar y no hay colegios con aporte del Estado a menos de {radio_txt}.", miles(llegan as f64, 0)),
                "aproximado", "colegios del Sistema de Admisión Escolar en el radio", &ff, &fu));
        }
    }

    // --- la altura que permite el plan ---
    let regla = match norma::norma(datos, lat, lon, 0).await {
        Ok(r) => Some(r),
        Err(_) => {
            no_sabemos.push("La altura que permite el plan regulador: GeoIDE (MINVU) no respondió ahora.".into());
            None
        }
    };
    if let Some(r) = regla.as_ref().filter(|r| py::verdadero(Some(r))) {
        let zona = r.get("zona").filter(|z| py::verdadero(Some(z))).cloned().unwrap_or_else(|| json!({}));
        let dato0 = &r["datos"][0];
        match zona.get("altura_max_m").and_then(Value::as_f64).filter(|x| *x != 0.0) {
            Some(tope) => {
                let diferencia = f("altura_m") - tope;
                let fin = if diferencia > 0.0 {
                    format!("la supera por {} m.", quitar_coma_cero(miles(diferencia, 1)))
                } else {
                    "queda dentro de esa altura.".into()
                };
                frases.push(frase("norma", &format!("El plan regulador permite hasta {} m en esta zona ({}). El edificio simulado mide {} m: {fin}",
                    alto_txt(tope), py::texto_de(zona.get("codigo").unwrap_or(&Value::Null)), alto_txt(f("altura_m"))),
                    "aproximado", "altura del edificio simulado − altura máxima de la zona; la zona puede tener excepciones",
                    &py::texto_de(&dato0["fuente"]), &py::texto_de(&dato0["url"])));
            }
            None => no_sabemos.push(py::texto_de(&dato0["detalle"]) + " Se confirma con el Certificado de Informaciones Previas."),
        }
    }

    let extra = s.get("manzanas").and_then(Value::as_object).cloned().unwrap_or_default();
    let con_extra: Vec<Value> = todas.iter().filter(|m| extra.contains_key(&py::texto_de(&m["id"]))).cloned().collect();
    let zona = regla.as_ref().and_then(|r| r.get("zona")).filter(|z| py::verdadero(Some(z))).cloned().unwrap_or_else(|| json!({}));
    let mut sombra_sin = s.clone();
    sombra_sin.shift_remove("manzanas"); // sin cambiar el orden de lo demás, como el dict de Python
    let mut no = no_sabemos;
    no.push("La sombra que ya dan los edificios vecinos: la simulación no la descuenta.".into());
    if !motivo.is_empty() {
        no.push(format!("La población del lugar: el servicio de manzanas del Censo 2024 no respondió ({motivo})."));
    }
    let mut salida = Map::new();
    salida.insert("entrada".into(), Value::Object(e.clone()));
    salida.insert("certeza".into(), "aproximado".into());
    salida.insert("frases".into(), Value::Array(frases));
    salida.insert("sombra".into(), Value::Object(sombra_sin));
    salida.insert("gente".into(), json!({"hoy": if hay_censo { t["personas"].clone() } else { Value::Null },
        "nuevas": nuevas, "personas_por_hogar": por_hogar, "radio_m": radio}));
    salida.insert("manzanas".into(), cuadra::capa_manzanas(&con_extra, Some(&extra)));
    salida.insert("norma".into(), json!({"altura_max_m": zona.get("altura_max_m").cloned().unwrap_or(Value::Null),
                                          "zona": zona.get("codigo").cloned().unwrap_or_else(|| "".into())}));
    salida.insert("no_sabemos".into(), json!(no));
    salida.insert("aviso".into(), "Simulación con lo que escribiste y con cifras del Censo 2024. No es un dato del proyecto ni reemplaza su estudio de sombras o de impacto vial.".into());
    Value::Object(salida)
}
