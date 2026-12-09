//! Lo que Rust todavía no responde va a la API de Python, tal cual: método, ruta, cabeceras y cuerpo, y la respuesta
//! vuelve en streaming (el NDJSON de /api/investigar y el MCP no esperan a terminar). Python sigue anotando esas
//! solicitudes en su bitácora como siempre.

use std::net::SocketAddr;

use axum::body::Body;
use axum::extract::{ConnectInfo, Request, State};
use axum::http::{HeaderMap, HeaderName, HeaderValue, StatusCode};
use axum::response::{IntoResponse, Response};
use axum::Json;
use serde_json::json;

use crate::Estado;

/// Marca las respuestas que vinieron de Python: la bitácora de Rust no las anota (ya las anotó Python).
#[derive(Clone, Copy)]
pub struct Delegada;

/// Cabeceras de un solo salto (RFC 9110 §7.6.1): no se reenvían.
fn de_un_salto(nombre: &HeaderName) -> bool {
    matches!(
        nombre.as_str(),
        "connection" | "keep-alive" | "proxy-authenticate" | "proxy-authorization" | "te" | "trailer"
            | "transfer-encoding" | "upgrade" | "proxy-connection"
    )
}

pub fn copiar(origen: &HeaderMap) -> HeaderMap {
    let mut salida = HeaderMap::with_capacity(origen.len());
    for (k, v) in origen {
        if !de_un_salto(k) {
            salida.append(k.clone(), v.clone());
        }
    }
    salida
}

pub async fn reenviar(
    State(e): State<Estado>,
    ConnectInfo(par): ConnectInfo<SocketAddr>,
    req: Request,
) -> Response {
    let (partes, cuerpo) = req.into_parts();
    let ruta = partes.uri.path_and_query().map(|p| p.as_str()).unwrap_or("/");
    let url = format!("{}{}", e.origen, ruta);

    let mut cabeceras = copiar(&partes.headers);
    // El Worker de Cloudflare ya pone la IP real; si no viene (local), la de quien se conectó.
    if !cabeceras.contains_key("x-forwarded-for") {
        if let Ok(v) = HeaderValue::from_str(&par.ip().to_string()) {
            cabeceras.insert("x-forwarded-for", v);
        }
    }

    let pedido = e
        .cliente
        .request(partes.method, url)
        .headers(cabeceras)
        .body(reqwest::Body::wrap_stream(cuerpo.into_data_stream()));

    let respuesta = match pedido.send().await {
        Ok(r) => r,
        Err(error) => {
            tracing::warn!(%error, ruta, "la API de Python no respondió");
            let mut r = (
                StatusCode::BAD_GATEWAY,
                Json(json!({"error": "El servidor no respondió. Intenta de nuevo en unos segundos."})),
            )
                .into_response();
            r.extensions_mut().insert(Delegada);
            return r;
        }
    };

    let estado = respuesta.status();
    let cabeceras = copiar(respuesta.headers());
    let mut salida = Response::new(Body::from_stream(respuesta.bytes_stream()));
    *salida.status_mut() = estado;
    *salida.headers_mut() = cabeceras;
    salida.extensions_mut().insert(Delegada);
    salida
}
