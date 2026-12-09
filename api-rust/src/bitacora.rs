//! Cada solicitud que responde Rust queda en la bitácora (hif/consultas.py), igual que las de Python: lleva su
//! `X-Solicitud-Id` y se le avisa a Python por POST /interno/solicitud, que la anota con el mismo seudónimo y la misma
//! limpieza. Así la bitácora tiene un solo dueño mientras conviven las dos APIs. El aviso va aparte: si Python no
//! responde, la respuesta al usuario no espera ni falla.

use std::net::SocketAddr;
use std::time::Instant;

use axum::extract::{ConnectInfo, Request, State};
use axum::http::{HeaderMap, HeaderValue};
use axum::middleware::Next;
use axum::response::Response;
use axum::body::HttpBody;
use rand::Rng;
use serde_json::json;
use time::OffsetDateTime;

use crate::proxy::Delegada;
use crate::Estado;

/// Igual que `consultas.nuevo_id()`: 20261208-031522.123-a1b2c3 (hora UTC, con milisegundos).
pub fn nuevo_id() -> String {
    let t = OffsetDateTime::now_utc();
    let azar: [u8; 3] = rand::thread_rng().gen();
    format!(
        "{:04}{:02}{:02}-{:02}{:02}{:02}.{:03}-{:02x}{:02x}{:02x}",
        t.year(),
        u8::from(t.month()),
        t.day(),
        t.hour(),
        t.minute(),
        t.second(),
        t.millisecond(),
        azar[0],
        azar[1],
        azar[2]
    )
}

/// Igual que `consultas._ahora()`: 2026-12-09T17:24:12.204+00:00
pub fn ahora() -> String {
    let t = OffsetDateTime::now_utc();
    format!(
        "{:04}-{:02}-{:02}T{:02}:{:02}:{:02}.{:03}+00:00",
        t.year(),
        u8::from(t.month()),
        t.day(),
        t.hour(),
        t.minute(),
        t.second(),
        t.millisecond()
    )
}

fn cabecera(h: &HeaderMap, nombre: &str) -> String {
    h.get(nombre).and_then(|v| v.to_str().ok()).unwrap_or("").to_string()
}

pub async fn anotar(
    State(e): State<Estado>,
    ConnectInfo(par): ConnectInfo<SocketAddr>,
    req: Request,
    next: Next,
) -> Response {
    let id = nuevo_id();
    let cuando = ahora();
    let t0 = Instant::now();
    let metodo = req.method().to_string();
    let ruta = req.uri().path().to_string();
    let parametros = req.uri().query().unwrap_or("").to_string();
    let h = req.headers();
    // la IP real la pone el Worker de Cloudflare; si no viene (local), la de quien se conectó
    let ip = cabecera(h, "x-forwarded-for").split(',').next().unwrap_or("").trim().to_string();
    let ip = if ip.is_empty() { par.ip().to_string() } else { ip };
    let agente = cabecera(h, "user-agent");
    let origen = cabecera(h, "x-origen");
    let sesion = cabecera(h, "x-sesion");

    let mut respuesta = next.run(req).await;
    if respuesta.extensions().get::<Delegada>().is_some() {
        return respuesta; // la respondió Python: ya quedó en su bitácora
    }

    if let Ok(v) = HeaderValue::from_str(&id) {
        respuesta.headers_mut().insert("x-solicitud-id", v);
    }
    respuesta
        .headers_mut()
        .insert("access-control-expose-headers", HeaderValue::from_static("X-Solicitud-Id"));

    let estado = respuesta.status().as_u16();
    let bytes = respuesta.body().size_hint().exact().unwrap_or(0);
    let ms = t0.elapsed().as_millis() as u64;

    if let Some(llave) = e.interno_llave.clone() {
        let fila = json!({
            "id": id, "cuando": cuando, "metodo": metodo, "ruta": ruta, "parametros": parametros,
            "estado": estado, "ms": ms, "bytes": bytes, "ip": ip, "agente": agente, "origen": origen,
            "sesion": sesion, "version": e.version, "error": "",
        });
        let url = format!("{}/interno/solicitud", e.origen);
        let cliente = e.cliente.clone();
        tokio::spawn(async move {
            let envio = cliente
                .post(url)
                .header("x-interno-llave", llave)
                .timeout(std::time::Duration::from_secs(10))
                .json(&fila)
                .send()
                .await;
            match envio {
                Ok(r) if r.status().is_success() => {}
                Ok(r) => tracing::warn!(estado = %r.status(), "Python no anotó la solicitud"),
                Err(error) => tracing::warn!(%error, "no se pudo avisar la solicitud a Python"),
            }
        });
    }
    respuesta
}
