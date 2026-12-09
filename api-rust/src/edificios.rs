//! Edificios de OpenStreetMap alrededor de un punto, para verlos en 3D (hif/zona/edificios.py).
//!
//!   GET /api/cuadra/edificios?lat=…&lon=…&radio=300 → la planta de cada edificio y, si se sabe, sus pisos y su altura
//!
//! Overpass sin llave, probando varios servidores públicos; la respuesta queda guardada 30 días.

use std::sync::LazyLock;
use std::time::Duration;

use regex::Regex;
use serde_json::{json, Map, Value};

use crate::cuadra::miles;
use crate::geo::{self, Plano};
use crate::{externo, py};

const SERVIDORES: [&str; 5] = [
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
];
pub const RADIO_MAXIMO: i64 = 600;
const MAXIMO: i64 = 4000;
const VIGENCIA: Duration = Duration::from_secs(30 * 24 * 3600);
const VUELTAS: usize = 2;
pub const ALTURA_PISO_M: f64 = 2.7;
const TRAMOS: [(i64, &str); 5] = [(2, "1 a 2 pisos"), (5, "3 a 5"), (10, "6 a 10"), (20, "11 a 20"), (1_000_000, "más de 20")];

/// Ningún servidor de Overpass respondió.
pub struct SinServicio(pub String);

async fn pedir(lat: f64, lon: f64, radio_m: i64) -> Result<Vec<Value>, SinServicio> {
    let consulta = format!("[out:json][timeout:30];way[\"building\"](around:{radio_m},{lat:.5},{lon:.5});out tags geom {MAXIMO};");
    let mut errores = Vec::new();
    for vuelta in 0..VUELTAS {
        if vuelta > 0 {
            tokio::time::sleep(Duration::from_millis(1500)).await;
        }
        for url in SERVIDORES {
            let servidor = url.split('/').nth(2).unwrap_or(url);
            let r = externo::CLIENTE
                .post(url)
                .form(&[("data", consulta.as_str())])
                .timeout(Duration::from_secs(30))
                .send()
                .await
                .and_then(|r| r.error_for_status());
            match r {
                Ok(r) => match r.json::<Value>().await {
                    Ok(datos) => match datos.get("elements").and_then(Value::as_array) {
                        Some(e) => return Ok(e.clone()),
                        None => errores.push(format!("{servidor}: respuesta sin elementos")),
                    },
                    Err(e) => errores.push(format!("{servidor}: {}", externo::corto(&e.to_string(), 80))),
                },
                Err(e) => errores.push(format!("{servidor}: {}", externo::corto(&e.to_string(), 80))),
            }
        }
    }
    Err(SinServicio(errores.join("; ")))
}

static METROS: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)^\s*(\d+(?:[.,]\d+)?)\s*(m|metros)?\s*$").expect("regex"));

/// «12», «12,5 m» o «30 metros» ▶ 12.0, 12.5, 30.0
fn metros(v: Option<&Value>) -> Option<f64> {
    let t = if py::verdadero(v) { py::texto_de(v?) } else { String::new() };
    METROS.captures(&t).and_then(|c| c[1].replace(',', ".").parse().ok())
}

fn edificio(e: &Value) -> Option<Value> {
    let g = e.get("geometry").and_then(Value::as_array).cloned().unwrap_or_default();
    let anillo: Vec<(f64, f64)> = g
        .iter()
        .filter(|p| p.get("lon").is_some())
        .map(|p| (py::redondear(p["lon"].as_f64().unwrap_or(f64::NAN), 6), py::redondear(p["lat"].as_f64().unwrap_or(f64::NAN), 6)))
        .collect();
    if anillo.len() < 4 || anillo.first() != anillo.last() {
        return None;
    }
    let t = e.get("tags").and_then(Value::as_object).cloned().unwrap_or_default();
    let mut altura = metros(t.get("height"));
    let mut pisos = metros(t.get("building:levels"));
    let verdad = |x: Option<f64>| x.is_some_and(|x| x != 0.0);
    let mut origen = if verdad(altura) { "altura" } else if verdad(pisos) { "pisos" } else { "" };
    if !verdad(altura) && verdad(pisos) {
        altura = pisos.map(|p| p * ALTURA_PISO_M);
    }
    if let Some(a) = altura {
        if !(1.0..=400.0).contains(&a) {
            (altura, pisos, origen) = (None, None, "");
        }
    }
    let uso = match t.get("building") {
        Some(b) if !b.is_null() && b.as_str() != Some("yes") => b.clone(),
        _ => ["amenity", "shop"].iter().find_map(|k| t.get(*k).filter(|v| py::verdadero(Some(v))).cloned()).unwrap_or_else(|| "".into()),
    };
    let uso = if py::verdadero(Some(&uso)) { uso } else { "".into() };
    let pisos_valor = if verdad(pisos) {
        Value::from(pisos.unwrap_or(0.0).trunc() as i64)
    } else if verdad(altura) {
        Value::from(py::redondear_entero(altura.unwrap_or(0.0) / ALTURA_PISO_M))
    } else {
        Value::Null
    };
    let altura_valor = if verdad(altura) { py::decimal(py::redondear(altura.unwrap_or(0.0), 1)) } else { Value::Null };
    let nombre = t.get("name").filter(|v| py::verdadero(Some(v))).cloned().unwrap_or_else(|| "".into());
    let id = e.get("id").map(py::texto_de).unwrap_or_else(|| "None".into());
    Some(json!({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [anillo.iter().map(|&(x, y)| json!([x, y])).collect::<Vec<_>>()]},
                "properties": {"id": format!("osm:way/{id}"), "nombre": nombre, "pisos": pisos_valor, "altura_m": altura_valor,
                               "origen_altura": origen, "uso": uso}}))
}

/// Los edificios de OpenStreetMap a menos de `radio_m` del punto.
pub async fn edificios(lat: f64, lon: f64, radio_m: i64) -> Result<Value, SinServicio> {
    let radio_m = radio_m.clamp(50, RADIO_MAXIMO);
    let ruta = externo::cache().join("edificios").join(format!("{lat:.4}_{lon:.4}_{radio_m}.json"));
    let guardados = externo::leer_cache(&ruta, None).and_then(|v| v.as_array().cloned());
    let vigentes = guardados.as_ref().and(externo::leer_cache(&ruta, Some(VIGENCIA))).and_then(|v| v.as_array().cloned());
    let elementos = match vigentes {
        Some(e) => e,
        None => match pedir(py::redondear(lat, 4), py::redondear(lon, 4), radio_m).await {
            Ok(e) => {
                externo::guardar_cache(&ruta, &Value::Array(e.clone()));
                e
            }
            // sin servicio, vale la copia vencida: los edificios cambian poco
            Err(error) => match guardados {
                Some(g) => {
                    tracing::warn!("Overpass no respondió: se usa la copia guardada de {}", ruta.display());
                    g
                }
                None => return Err(error),
            },
        },
    };
    let feats: Vec<Value> = elementos.iter().filter_map(edificio).collect();
    let altura = |f: &Value| f["properties"]["altura_m"].as_f64();
    let con_altura = feats.iter().filter(|f| altura(f).is_some_and(|a| a != 0.0)).count();
    let plano = Plano::new(lat, lon);
    let mut mayor: Option<&Value> = None;
    for f in feats.iter().filter(|f| altura(f).is_some_and(|a| a != 0.0)) {
        if mayor.is_none_or(|m| altura(f) > altura(m)) {
            mayor = Some(f);
        }
    }
    let mas_alto = mayor.map(|m| {
        let anillo: Vec<(f64, f64)> = m["geometry"]["coordinates"][0].as_array().into_iter().flatten()
            .map(|c| plano.a_metros(c[0].as_f64().unwrap_or(0.0), c[1].as_f64().unwrap_or(0.0))).collect();
        let c = geo::centro(&anillo);
        json!({"nombre": m["properties"]["nombre"], "pisos": m["properties"]["pisos"], "altura_m": m["properties"]["altura_m"],
               "distancia_m": py::redondear_entero((c.0.powf(2.0) + c.1.powf(2.0)).powf(0.5))})
    });
    let mut salida = Map::new();
    salida.insert("punto".into(), json!({"lat": lat, "lon": lon}));
    salida.insert("radio_m".into(), radio_m.into());
    salida.insert("total".into(), feats.len().into());
    salida.insert("con_altura".into(), con_altura.into());
    salida.insert("mas_alto".into(), mas_alto.unwrap_or(Value::Null));
    salida.insert("altura_piso_m".into(), ALTURA_PISO_M.into());
    salida.insert("tramos".into(), TRAMOS.iter().map(|(h, t)| json!({"hasta": h, "texto": t})).collect::<Vec<_>>().into());
    let nota = format!("{} de {} edificios traen pisos o altura anotados en OpenStreetMap.", miles(con_altura as f64, 0), miles(feats.len() as f64, 0));
    salida.insert("geojson".into(), json!({"type": "FeatureCollection", "features": feats}));
    salida.insert("fuente".into(), "OpenStreetMap · edificios".into());
    salida.insert("url".into(), "https://www.openstreetmap.org/copyright".into());
    salida.insert("licencia".into(), "© colaboradores de OpenStreetMap (ODbL)".into());
    salida.insert("certeza".into(), "aproximado".into());
    salida.insert("nota".into(), nota.into());
    Ok(Value::Object(salida))
}
