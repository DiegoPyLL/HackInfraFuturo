//! La API de Barrioscopio en Rust (api-rust/README.md).
//!
//! Va delante de la API de Python: atiende las rutas que ya se pasaron a Rust y le reenvía todo lo demás, tal cual,
//! con streaming (NDJSON de /api/investigar, MCP). Así la migración avanza ruta por ruta sin cortar el sitio.

mod bitacora;
mod capacidad;
mod comunas;
mod cuadra;
mod edificios;
mod externo;
mod geo;
mod mapa;
mod norma;
mod precios;
mod proxy;
mod publico;
mod py;
mod rutas_cuadra;
mod salud_datos;
mod simular;
mod sol;

use std::net::SocketAddr;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use axum::body::Body;
use axum::http::{header, HeaderValue, StatusCode};
use axum::response::{IntoResponse, Response};
use axum::routing::{any, get, post};
use axum::{middleware, Json, Router};
use serde_json::{json, Value};
use tokio::sync::OnceCell;

#[derive(Clone)]
pub struct Estado {
    /// Cliente HTTP hacia la API de Python.
    pub cliente: reqwest::Client,
    /// Dónde está la API de Python, sin la barra final: http://barrioscopio-python:10000
    pub origen: String,
    /// La carpeta data/ del repo (en la imagen, /app/data).
    pub datos: PathBuf,
    /// Llave compartida con Python para avisarle las solicitudes (INTERNO_LLAVE). Sin ella no se anotan.
    pub interno_llave: Option<String>,
    /// El commit que corre, para la bitácora.
    pub version: String,
    pub cache: Arc<salud_datos::Cache>,
    /// data/comunas/, leído la primera vez que se pide (no cambia mientras corre la API)
    pub comunas: Arc<OnceCell<comunas::Comunas>>,
}

impl Estado {
    pub async fn comunas(&self) -> &comunas::Comunas {
        self.comunas
            .get_or_init(|| async {
                let datos = self.datos.clone();
                tokio::task::spawn_blocking(move || comunas::Comunas::cargar(&datos)).await.unwrap_or_default()
            })
            .await
    }
}

/// Un JSON como lo manda Python (Starlette): compacto, sin escapar los acentos, `application/json`.
pub fn respuesta_json(v: &Value) -> Response {
    match serde_json::to_vec(v) {
        Ok(b) => {
            let mut r = Response::new(Body::from(b));
            r.headers_mut().insert(header::CONTENT_TYPE, HeaderValue::from_static("application/json"));
            r
        }
        Err(_) => (StatusCode::INTERNAL_SERVER_ERROR, Json(json!({"error": "No se pudo armar la respuesta."}))).into_response(),
    }
}

pub fn variable(nombre: &str) -> Option<String> {
    std::env::var(nombre).ok().map(|v| v.trim().to_string()).filter(|v| !v.is_empty())
}

pub fn app(estado: Estado) -> Router {
    // Las rutas que ya responde Rust. Cada una queda en la bitácora (bitacora.rs), igual que las de Python.
    let migradas = Router::new()
        .route("/api/salud-datos", get(salud_datos::estado))
        .route("/api/salud-datos/limites", get(salud_datos::limites))
        .route("/api/salud-datos/historial", get(salud_datos::historial))
        .route("/api/comunas", get(comunas::mapa))
        .route("/api/indice/metodo", get(comunas::metodo))
        .route("/api/mapa/config", get(mapa::config))
        .route("/api/cielo/{lugar}/{archivo}", get(mapa::cielo))
        .route("/api/cuadra", get(rutas_cuadra::resumen))
        .route("/api/cuadra/edificios", get(rutas_cuadra::edificios))
        .route("/api/cuadra/alturas", get(rutas_cuadra::alturas))
        .route("/api/cuadra/norma", get(rutas_cuadra::norma))
        .route("/api/cuadra/simular", post(rutas_cuadra::simular))
        .route("/api/cuadra/interpretar", post(rutas_cuadra::interpretar))
        .route_layer(middleware::from_fn_with_state(estado.clone(), bitacora::anotar));

    migradas
        // /interno es solo entre las dos APIs: desde afuera no existe
        .route("/interno", any(no_existe))
        .route("/interno/{*resto}", any(no_existe))
        // para Docker: responde aunque Python esté caído
        .route("/rust/salud", get(salud_propia))
        .fallback(proxy::reenviar)
        .with_state(estado)
}

async fn no_existe() -> impl IntoResponse {
    (StatusCode::NOT_FOUND, Json(json!({"detail": "Not Found"})))
}

async fn salud_propia(axum::extract::State(e): axum::extract::State<Estado>) -> impl IntoResponse {
    Json(json!({"ok": true, "version": e.version, "python": e.origen}))
}

/// `barrioscopio --sano [ruta]`: ¿responde la API en este contenedor? Para Docker y scripts/publicar.sh (la imagen no
/// trae curl). Sale con 0 si la ruta responde 200. Sin ruta, /rust/salud (solo Rust); con `/api/salud`, la pregunta
/// pasa a Python, así que comprueba también que Rust llega a Python.
fn sano(ruta: &str) -> ! {
    use std::io::{Read, Write};
    let puerto = variable("PORT").unwrap_or_else(|| "10000".into());
    let ok = std::net::TcpStream::connect(format!("127.0.0.1:{puerto}"))
        .and_then(|mut c| {
            c.set_read_timeout(Some(Duration::from_secs(20)))?;
            let pedido = format!("GET {ruta} HTTP/1.0\r\nHost: localhost\r\nUser-Agent: barrioscopio-sano\r\n\r\n");
            c.write_all(pedido.as_bytes())?;
            let mut primera = [0u8; 12];
            c.read_exact(&mut primera)?;
            Ok(primera.ends_with(b" 200"))
        })
        .unwrap_or(false);
    std::process::exit(if ok { 0 } else { 1 })
}

async fn apagado() {
    let ctrl_c = async {
        let _ = tokio::signal::ctrl_c().await;
    };
    #[cfg(unix)]
    let term = async {
        if let Ok(mut s) = tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate()) {
            s.recv().await;
        }
    };
    #[cfg(not(unix))]
    let term = std::future::pending::<()>();
    tokio::select! { _ = ctrl_c => {}, _ = term => {} }
}

#[tokio::main]
async fn main() {
    let argumentos: Vec<String> = std::env::args().collect();
    if let Some(i) = argumentos.iter().position(|a| a == "--sano") {
        sano(argumentos.get(i + 1).map(String::as_str).unwrap_or("/rust/salud"));
    }
    tracing_subscriber::fmt()
        .with_env_filter(tracing_subscriber::EnvFilter::try_from_default_env().unwrap_or_else(|_| "info".into()))
        .init();

    let puerto: u16 = variable("PORT").and_then(|p| p.parse().ok()).unwrap_or(10000);
    let origen = variable("PYTHON_ORIGEN").unwrap_or_else(|| "http://127.0.0.1:8765".into());
    let datos = PathBuf::from(variable("DATOS_DIR").unwrap_or_else(|| "data".into()));
    let version = variable("GIT_SHA").map(|v| format!("rust-{}", &v[..v.len().min(12)])).unwrap_or_else(|| "rust".into());

    let cliente = reqwest::Client::builder()
        .connect_timeout(Duration::from_secs(5))
        .pool_idle_timeout(Duration::from_secs(60))
        .redirect(reqwest::redirect::Policy::none())
        .no_proxy()
        .build()
        .expect("cliente HTTP");

    let estado = Estado {
        cliente,
        origen: origen.trim_end_matches('/').to_string(),
        datos,
        interno_llave: variable("INTERNO_LLAVE"),
        version,
        cache: Arc::new(salud_datos::Cache::default()),
        comunas: Arc::new(OnceCell::new()),
    };
    if estado.interno_llave.is_none() {
        tracing::warn!("Sin INTERNO_LLAVE: las rutas de Rust no quedan en la bitácora de Python");
    }
    tracing::info!(origen = %estado.origen, datos = %estado.datos.display(), "API en Rust escuchando en el puerto {puerto}");

    let escucha = tokio::net::TcpListener::bind(SocketAddr::from(([0, 0, 0, 0], puerto))).await.expect("puerto");
    axum::serve(escucha, app(estado).into_make_service_with_connect_info::<SocketAddr>())
        .with_graceful_shutdown(apagado())
        .await
        .expect("servidor");
}
