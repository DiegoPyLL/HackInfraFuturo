//! ¿Alcanzan los colegios y el consultorio? (hif/zona/capacidad.py)
//!
//! Colegios: la oferta del Sistema de Admisión Escolar precargada en data/comunas/sae.csv, sin red.
//! Consultorio: los territorios de la atención primaria del MINSAL, en vivo y con caché en disco.

use std::path::Path;
use std::sync::OnceLock;

use serde_json::{json, Map, Value};

use crate::cuadra::{self, dato, distancia, miles, objeto};
use crate::{externo, geo, py};

pub const RADIO_COLEGIOS_M: i64 = 1000;
const TERRITORIOS: &str =
    "https://services3.arcgis.com/CNzkI2T3GmfwkaAR/arcgis/rest/services/TERRITORIOS_OPERACIONALES_APS_2023_vista/FeatureServer/0";

pub fn minsal() -> Map<String, Value> {
    objeto(json!({"fuente": "MINSAL · Territorios operacionales de la atención primaria (SITS)",
                  "url": "https://sits-esri-minsal.hub.arcgis.com", "fecha": "2023", "responsable": "Ministerio de Salud (MINSAL)"}))
}

struct Colegio {
    fila: Map<String, Value>,
    lat: f64,
    lon: f64,
}

const ENTEROS: [&str; 5] = ["cupos", "vacantes", "vac_parvularia", "vac_basica", "vac_media"];

static SAE: OnceLock<(Vec<Colegio>, Map<String, Value>)> = OnceLock::new();

fn sae(datos: &Path) -> &'static (Vec<Colegio>, Map<String, Value>) {
    SAE.get_or_init(|| {
        let carpeta = datos.join("comunas");
        let Ok(mut lector) = csv::Reader::from_path(carpeta.join("sae.csv")) else { return (Vec::new(), Map::new()) };
        let cabecera: Vec<String> = lector.headers().map(|h| h.iter().map(String::from).collect()).unwrap_or_default();
        let mut filas = Vec::new();
        for registro in lector.records().flatten() {
            let mut fila = Map::new();
            for (k, v) in cabecera.iter().zip(registro.iter()) {
                fila.insert(k.clone(), Value::String(v.to_string()));
            }
            let lat = fila.get("lat").and_then(py::decimal_de).unwrap_or(f64::NAN);
            let lon = fila.get("lon").and_then(py::decimal_de).unwrap_or(f64::NAN);
            fila.insert("lat".into(), py::decimal(lat));
            fila.insert("lon".into(), py::decimal(lon));
            for k in ENTEROS {
                let n = fila.get(k).and_then(Value::as_str).filter(|s| !s.is_empty()).and_then(|s| s.trim().parse::<i64>().ok()).unwrap_or(0);
                fila.insert(k.into(), n.into());
            }
            filas.push(Colegio { fila, lat, lon });
        }
        let meta = std::fs::read(carpeta.join("sae.json")).ok().and_then(|b| serde_json::from_slice(&b).ok()).map(objeto).unwrap_or_default();
        (filas, meta)
    })
}

/// Colegios del SAE dentro del radio, del más cercano al más lejano. None si falta la precarga.
pub fn colegios(datos: &Path, lat: f64, lon: f64, radio_m: i64) -> Option<Map<String, Value>> {
    let (filas, meta) = sae(datos);
    if filas.is_empty() {
        return None;
    }
    let margen = radio_m as f64 / 100000.0 + 0.005;
    let mut cerca: Vec<Map<String, Value>> = Vec::new();
    for f in filas {
        if (f.lat - lat).abs() > margen || (f.lon - lon).abs() > margen * 2.0 {
            continue;
        }
        let d = geo::distancia_m(lat, lon, f.lat, f.lon);
        if d <= radio_m as f64 {
            let mut fila = f.fila.clone();
            fila.insert("distancia_m".into(), py::redondear_entero(d).into());
            cerca.push(fila);
        }
    }
    cerca.sort_by_key(|f| f["distancia_m"].as_i64().unwrap_or(0));
    let suma = |k: &str| cerca.iter().map(|f| f[k].as_i64().unwrap_or(0)).sum::<i64>();
    let campo = |k: &str| meta.get(k).cloned().unwrap_or_else(|| "".into());
    let mut m = Map::new();
    m.insert("radio_m".into(), radio_m.into());
    m.insert("total".into(), cerca.len().into());
    for k in ENTEROS {
        m.insert(k.into(), suma(k).into());
    }
    m.insert("lista".into(), Value::Array(cerca.into_iter().take(12).map(Value::Object).collect()));
    m.insert("admision".into(), campo("admision"));
    m.insert("fuente".into(), json!({
        "fuente": meta.get("fuente").filter(|v| py::verdadero(Some(v))).cloned().unwrap_or_else(|| "MINEDUC · Sistema de Admisión Escolar".into()),
        "url": campo("url"), "fecha": campo("leido")}));
    m.insert("nota".into(), campo("nota"));
    Some(m)
}

/// La fila de «Tu cuadra» con las vacantes de los colegios cercanos, y el detalle para la simulación.
pub fn dato_colegios(datos: &Path, lat: f64, lon: f64, radio_m: i64) -> (Option<Value>, Option<Map<String, Value>>) {
    let Some(c) = colegios(datos, lat, lon, radio_m) else { return (None, None) };
    let fuente = c["fuente"].as_object().cloned().unwrap_or_default();
    let nota = py::texto_de(&c["nota"]);
    let n = |k: &str| c[k].as_f64().unwrap_or(0.0);
    if n("total") == 0.0 {
        let fila = dato("colegios", "Vacantes en colegios cercanos", "0",
            &format!("No hay colegios con aporte del Estado a menos de {}.", distancia(radio_m as f64)), "oficial", Some(&fuente), &nota);
        return (Some(fila), Some(c));
    }
    let ciclos: Vec<String> = [("vac_parvularia", "prekínder y kínder"), ("vac_basica", "básica"), ("vac_media", "media")]
        .iter().filter(|(k, _)| n(k) != 0.0).map(|(k, nombre)| format!("{} en {nombre}", miles(n(k), 0))).collect();
    let detalle = format!("ofrecidas para la admisión {} por {} colegios con aporte del Estado a menos de {}",
        py::texto_de(&c["admision"]), miles(n("total"), 0), distancia(radio_m as f64))
        + &(if ciclos.is_empty() { String::new() } else { format!(": {}", ciclos.join(", ")) });
    let fila = dato("colegios", "Vacantes en colegios cercanos", &miles(n("vacantes"), 0), &detalle, "oficial", Some(&fuente), &nota);
    (Some(fila), Some(c))
}

/// El consultorio cuyo territorio contiene el punto. Ok(None) si no cae en ninguno; Err si el MINSAL no responde.
pub async fn consultorio(lat: f64, lon: f64) -> Result<Option<Map<String, Value>>, cuadra::SinServicio> {
    let ruta = externo::cache().join("consultorio").join(format!("{lat:.4}_{lon:.4}.json"));
    if ruta.is_file() {
        if let Some(v) = externo::leer_cache(&ruta, None) {
            return Ok(Some(objeto(v)).filter(|m| !m.is_empty()));
        }
    }
    let params = [
        ("geometry", format!("{},{}", py::repr(lon), py::repr(lat))), ("geometryType", "esriGeometryPoint".into()),
        ("inSR", "4326".into()), ("spatialRel", "esriSpatialRelIntersects".into()), ("returnGeometry", "false".into()),
        ("f", "json".into()), ("outFields", "Código_Vi,Nombre_Ofi,Tipo_Estab,Nombre_Com,Nombre_Dep,Hombres,Mujeres,Inscritos".into()),
    ];
    let datos = externo::get_json("minsal", &format!("{TERRITORIOS}/query"), &params, 25)
        .await
        .map_err(|e| cuadra::SinServicio(externo::corto(&e, 200)))?;
    let mut salida = Map::new();
    for f in datos.get("features").and_then(Value::as_array).into_iter().flatten() {
        let a = f.get("attributes").cloned().map(objeto).unwrap_or_default();
        let inscritos = a.get("Inscritos").and_then(Value::as_f64).filter(|_| a.get("Inscritos").is_some_and(Value::is_number));
        if let Some(i) = inscritos.filter(|i| *i > 0.0) {
            let t = |k: &str| if py::verdadero(a.get(k)) { py::texto_de(&a[k]) } else { String::new() };
            salida.insert("codigo".into(), t("Código_Vi").into());
            salida.insert("nombre".into(), t("Nombre_Ofi").trim().into());
            salida.insert("tipo".into(), t("Tipo_Estab").trim().into());
            salida.insert("comuna".into(), t("Nombre_Com").trim().into());
            salida.insert("servicio".into(), t("Nombre_Dep").trim().into());
            salida.insert("inscritos".into(), (i.trunc() as i64).into());
            break;
        }
    }
    externo::guardar_cache(&ruta, &Value::Object(salida.clone()));
    Ok(Some(salida).filter(|m| !m.is_empty()))
}

/// La fila de «Tu cuadra» con las personas inscritas en el consultorio del punto. (None, None) si no se sabe.
pub async fn dato_consultorio(lat: f64, lon: f64) -> (Option<Value>, Option<Map<String, Value>>) {
    let Ok(Some(c)) = consultorio(lat, lon).await else { return (None, None) };
    let fila = dato("consultorio", "Personas inscritas en tu consultorio", &miles(c["inscritos"].as_f64().unwrap_or(0.0), 0),
        &format!("{}: este punto está dentro de su territorio", py::texto_de(&c["nombre"])), "oficial", Some(&minsal()),
        "Son las personas inscritas, no las que caben: la capacidad de un consultorio no es un dato abierto.");
    (Some(fila), Some(c))
}
