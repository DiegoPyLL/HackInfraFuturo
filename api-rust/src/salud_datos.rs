//! «Salud de los datos» (/salud-datos en el globo), migrado de hif/zona/salud_datos.py:
//!
//!   GET /api/salud-datos            → la última medición guardada (data/salud/estado.json), releída si cambió
//!   GET /api/salud-datos/limites    → los polígonos de las comunas, solo con su código (data/comunas/limites/)
//!   GET /api/salud-datos/historial  → una línea por medición (data/salud/historial.jsonl)
//!
//! Medir sigue siendo de Python (scripts/medir_salud_datos.py): si no hay medición guardada, la ruta se la pasa a
//! Python, que la calcula. En el sitio público Python cambia los campos `titular` de personas naturales; estos
//! archivos no tienen ninguno, así que no hay nada que cambiar aquí.

use std::net::SocketAddr;
use std::path::Path;
use std::sync::Mutex;
use std::time::SystemTime;

use axum::body::Body;
use axum::extract::{ConnectInfo, Request, State};
use axum::http::{header, HeaderValue, StatusCode};
use axum::response::{IntoResponse, Response};
use bytes::Bytes;
use serde_json::{json, Map, Value};
use tokio::sync::OnceCell;

use crate::{proxy, Estado};

#[derive(Default)]
pub struct Cache {
    estado: Mutex<Option<(SystemTime, Bytes)>>,
    limites: OnceCell<Bytes>,
}

fn json_bytes(cuerpo: Bytes) -> Response {
    let mut r = Response::new(Body::from(cuerpo));
    r.headers_mut().insert(header::CONTENT_TYPE, HeaderValue::from_static("application/json"));
    r
}

fn error(mensaje: &str) -> Response {
    (StatusCode::INTERNAL_SERVER_ERROR, axum::Json(json!({"error": mensaje}))).into_response()
}

/// Lee un JSON del disco; None si no está o no se puede leer (como `_leer` en Python).
async fn leer(ruta: &Path) -> Option<Value> {
    let texto = tokio::fs::read(ruta).await.ok()?;
    serde_json::from_slice(&texto).ok()
}

pub async fn estado(State(e): State<Estado>, par: ConnectInfo<SocketAddr>, req: Request) -> Response {
    let ruta = e.datos.join("salud").join("estado.json");
    let mtime = tokio::fs::metadata(&ruta).await.and_then(|m| m.modified()).ok();
    let Some(mtime) = mtime else {
        return proxy::reenviar(State(e), par, req).await; // sin medición guardada: la calcula Python
    };
    if let Some((visto, cuerpo)) = e.cache.estado.lock().unwrap().as_ref() {
        if *visto == mtime {
            return json_bytes(cuerpo.clone());
        }
    }
    match leer(&ruta).await {
        Some(v @ Value::Object(_)) => match serde_json::to_vec(&v) {
            Ok(b) => {
                let b = Bytes::from(b);
                *e.cache.estado.lock().unwrap() = Some((mtime, b.clone()));
                json_bytes(b)
            }
            Err(_) => error("No se pudo preparar la medición."),
        },
        // dañado o a medio escribir: que lo resuelva Python, como antes
        _ => proxy::reenviar(State(e), par, req).await,
    }
}

async fn armar_limites(datos: &Path) -> Result<Bytes, String> {
    let carpeta = datos.join("comunas").join("limites");
    let mut archivos = Vec::new();
    if let Ok(mut lista) = tokio::fs::read_dir(&carpeta).await {
        while let Ok(Some(a)) = lista.next_entry().await {
            let ruta = a.path();
            if ruta.extension().is_some_and(|x| x == "geojson") {
                archivos.push(ruta);
            }
        }
    }
    archivos.sort();
    let mut features = Vec::new();
    for ruta in archivos {
        let Some(Value::Object(dato)) = leer(&ruta).await else { continue };
        let Some(Value::Array(lista)) = dato.get("features") else { continue };
        for f in lista {
            let p = f.get("properties").and_then(Value::as_object);
            let campo = |k: &str| p.and_then(|p| p.get(k)).cloned().unwrap_or(Value::Null);
            let mut propiedades = Map::new();
            propiedades.insert("cut".into(), campo("cut"));
            propiedades.insert("comuna".into(), campo("comuna"));
            propiedades.insert("cut_reg".into(), campo("cut_reg"));
            features.push(json!({
                "type": "Feature",
                "geometry": f.get("geometry").cloned().unwrap_or(Value::Null),
                "properties": Value::Object(propiedades),
            }));
        }
    }
    serde_json::to_vec(&json!({"type": "FeatureCollection", "features": features}))
        .map(Bytes::from)
        .map_err(|e| e.to_string())
}

pub async fn limites(State(e): State<Estado>) -> Response {
    // no cambian mientras corre la API (en Python, lru_cache): se arman una vez
    match e.cache.limites.get_or_try_init(|| armar_limites(&e.datos)).await {
        Ok(b) => json_bytes(b.clone()),
        Err(error_) => {
            tracing::error!(error = %error_, "no se pudieron armar los límites de las comunas");
            error("No se pudieron leer los límites de las comunas.")
        }
    }
}

pub async fn historial(State(e): State<Estado>) -> Response {
    let ruta = e.datos.join("salud").join("historial.jsonl");
    let mediciones: Vec<Value> = match tokio::fs::read_to_string(&ruta).await {
        Ok(texto) => texto.lines().filter_map(|l| serde_json::from_str(l).ok()).collect(),
        Err(_) => Vec::new(),
    };
    match serde_json::to_vec(&json!({"mediciones": mediciones})) {
        Ok(b) => json_bytes(Bytes::from(b)),
        Err(_) => error("No se pudo leer el historial."),
    }
}
