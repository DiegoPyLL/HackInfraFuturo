//! Las rutas de «Tu cuadra» (hif/zona/api.py): un punto exacto del mapa, con datos abiertos y sin gasto.
//!
//!   GET  /api/cuadra              → población del Censo 2024 por manzana, proyectos y servicios (cuadra.rs)
//!   GET  /api/cuadra/edificios    → edificios de OpenStreetMap con sus pisos (edificios.rs)
//!   GET  /api/cuadra/alturas      → altura estimada desde satélite (en este servidor no hay lector de imágenes)
//!   GET  /api/cuadra/norma        → la altura que permite el plan regulador (norma.rs)
//!   POST /api/cuadra/simular      → sombra, gente que llega, traslados y plazas (simular.rs)
//!
//! Cada IP tiene en el sitio público un tope aparte para estas rutas: cuatro veces el de las preguntas. Rust lleva esa
//! cuenta también para POST /api/cuadra/interpretar, que todavía responde Python (usa la IA).

use std::collections::HashMap;
use std::net::SocketAddr;

use axum::body::Bytes;
use axum::extract::{ConnectInfo, Query, Request, State};
use axum::http::{HeaderMap, StatusCode};
use axum::response::{IntoResponse, Response};
use axum::Json;
use serde_json::{json, Value};

use crate::{cuadra, edificios, norma, proxy, publico, simular, Estado};

const VECES_CUADRA: usize = 4;

fn error(estado: StatusCode, mensaje: &str) -> Response {
    (estado, Json(json!({"error": mensaje}))).into_response()
}

fn punto(q: &HashMap<String, String>, radio_por_defecto: Option<i64>) -> Result<(f64, f64, i64), Response> {
    let v = |k: &str| q.get(k).map(|s| Value::String(s.clone()));
    let radio = v("radio").filter(|r| r.as_str() != Some("")).or(radio_por_defecto.map(Value::from));
    cuadra::validar(v("lat").as_ref(), v("lon").as_ref(), radio.as_ref()).map_err(|m| error(StatusCode::BAD_REQUEST, &m))
}

pub async fn resumen(State(e): State<Estado>, ConnectInfo(par): ConnectInfo<SocketAddr>, h: HeaderMap, Query(q): Query<HashMap<String, String>>) -> Response {
    if publico::limitado(&h, par, "cuadra", VECES_CUADRA) {
        return publico::demasiadas();
    }
    let (lat, lon, radio) = match punto(&q, None) { Ok(p) => p, Err(r) => return r };
    publico::respuesta(cuadra::resumen(&e.datos, lat, lon, radio).await)
}

pub async fn edificios(ConnectInfo(par): ConnectInfo<SocketAddr>, h: HeaderMap, Query(q): Query<HashMap<String, String>>) -> Response {
    if publico::limitado(&h, par, "cuadra", VECES_CUADRA) {
        return publico::demasiadas();
    }
    let (lat, lon, radio) = match punto(&q, Some(300)) { Ok(p) => p, Err(r) => return r };
    match edificios::edificios(lat, lon, radio).await {
        Ok(v) => publico::respuesta(v),
        Err(edificios::SinServicio(motivo)) => {
            tracing::warn!(%motivo, "Overpass no respondió para {lat},{lon}");
            error(StatusCode::BAD_GATEWAY, "OpenStreetMap no respondió ahora. Prueba de nuevo en un momento.")
        }
    }
}

/// En el servidor no está el lector de imágenes satelitales (rasterio en Python): se dice, y el globo sigue con las
/// alturas de OpenStreetMap. Es lo mismo que responde hoy la imagen de Python, que no lo instala.
pub async fn alturas(ConnectInfo(par): ConnectInfo<SocketAddr>, h: HeaderMap, Query(q): Query<HashMap<String, String>>) -> Response {
    if publico::limitado(&h, par, "cuadra", VECES_CUADRA) {
        return publico::demasiadas();
    }
    if let Err(r) = punto(&q, Some(300)) {
        return r;
    }
    publico::respuesta(json!({"disponible": false, "estimadas": {}, "fuente": "Google Research · Open Buildings 2.5D Temporal",
        "licencia": "CC BY 4.0", "url": "https://sites.research.google/gr/open-buildings/temporal/",
        "nota": "Este servidor no tiene instalado el lector de imágenes (rasterio): se muestran solo las alturas anotadas en OpenStreetMap."}))
}

pub async fn norma(State(e): State<Estado>, ConnectInfo(par): ConnectInfo<SocketAddr>, h: HeaderMap, Query(q): Query<HashMap<String, String>>) -> Response {
    if publico::limitado(&h, par, "cuadra", VECES_CUADRA) {
        return publico::demasiadas();
    }
    let (lat, lon, radio) = match punto(&q, Some(300)) { Ok(p) => p, Err(r) => return r };
    match norma::norma(&e.datos, lat, lon, radio.min(edificios::RADIO_MAXIMO)).await {
        Ok(v) => publico::respuesta(v),
        Err(_) => {
            tracing::warn!("GeoIDE no respondió para {lat},{lon}");
            error(StatusCode::BAD_GATEWAY, "GeoIDE (MINVU) no respondió ahora. Prueba de nuevo en un momento.")
        }
    }
}

pub async fn simular(State(e): State<Estado>, ConnectInfo(par): ConnectInfo<SocketAddr>, h: HeaderMap, cuerpo: Bytes) -> Response {
    if publico::limitado(&h, par, "cuadra", VECES_CUADRA) {
        return publico::demasiadas();
    }
    let Ok(cuerpo) = serde_json::from_slice::<Value>(&cuerpo) else {
        return error(StatusCode::BAD_REQUEST, "JSON inválido");
    };
    let entrada = match simular::normalizar(&cuerpo) {
        Ok(e) => e,
        Err(m) => return error(StatusCode::BAD_REQUEST, &m),
    };
    publico::respuesta(simular::simular(&e.datos, entrada).await)
}

/// «Interpretar» lo responde Python (usa la IA), pero cuenta en el mismo tope que el resto de «Tu cuadra».
pub async fn interpretar(State(e): State<Estado>, par: ConnectInfo<SocketAddr>, req: Request) -> Response {
    if publico::limitado(req.headers(), par.0, "cuadra", VECES_CUADRA) {
        return publico::demasiadas(); // la bitácora de Rust lo anota, como Python anotaba su 429
    }
    proxy::reenviar(State(e), par, req).await
}
