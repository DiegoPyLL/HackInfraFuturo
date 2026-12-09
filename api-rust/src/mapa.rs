//! El mapa del globo, migrado de hif/zona/api.py:
//!
//!   GET /api/mapa/config               → {proveedor: google3d | ion | osm, google_key, cesium_token}
//!   GET /api/cielo/{lugar}/{archivo}   → las miniaturas de la capa Cielo (antes.png y despues.png)

use axum::body::Body;
use axum::extract::{Path, State};
use axum::http::{header, HeaderValue, StatusCode};
use axum::response::{IntoResponse, Response};
use axum::Json;
use serde_json::{json, Value};

use crate::{respuesta_json, variable, Estado};

/// Solo llaves de NAVEGADOR (restringidas por dominio): Google 3D si hay llave, si no Cesium ion, si no OpenStreetMap.
pub async fn config() -> Response {
    let google = variable("GOOGLE_MAPS_BROWSER_KEY");
    let ion = variable("CESIUM_ION_TOKEN");
    let proveedor = if google.is_some() {
        "google3d"
    } else if ion.is_some() {
        "ion"
    } else {
        "osm"
    };
    let cuerpo = json!({"proveedor": proveedor, "google_key": google.map(Value::String).unwrap_or(Value::Null),
                        "cesium_token": ion.map(Value::String).unwrap_or(Value::Null)});
    let mut r = respuesta_json(&cuerpo);
    r.headers_mut().insert(header::CACHE_CONTROL, HeaderValue::from_static("no-store"));
    r
}

/// `lentes.cielo.ruta_imagen()`: solo antes.png o despues.png, y un lugar de letras, números y guiones.
fn valido(lugar: &str, archivo: &str) -> bool {
    let sin_guion: String = lugar.chars().filter(|c| *c != '-').collect();
    matches!(archivo, "antes.png" | "despues.png") && !sin_guion.is_empty() && sin_guion.chars().all(char::is_alphanumeric)
}

pub async fn cielo(State(e): State<Estado>, Path((lugar, archivo)): Path<(String, String)>) -> Response {
    let no_hay = || (StatusCode::NOT_FOUND, Json(json!({"error": "No hay esa imagen."}))).into_response();
    // Starlette decodifica %2F antes de buscar la ruta: «..%2F..» ya no calza con /api/cielo/{lugar}/{archivo}
    if lugar.contains('/') || archivo.contains('/') {
        return (StatusCode::NOT_FOUND, Json(json!({"detail": "Not Found"}))).into_response();
    }
    if !valido(&lugar, &archivo) {
        return no_hay();
    }
    let ruta = e.datos.join("lentes").join(&lugar).join("cielo").join(&archivo);
    match tokio::fs::read(&ruta).await {
        Ok(bytes) => {
            let mut r = Response::new(Body::from(bytes));
            r.headers_mut().insert(header::CONTENT_TYPE, HeaderValue::from_static("image/png"));
            r
        }
        Err(_) => no_hay(),
    }
}

#[cfg(test)]
mod pruebas {
    #[test]
    fn solo_las_miniaturas() {
        assert!(super::valido("estacion-central", "antes.png"));
        assert!(!super::valido("..", "antes.png"));
        assert!(!super::valido("calbuco", "sitio.json"));
        assert!(!super::valido("-", "antes.png"));
    }
}
