//! Los servicios públicos que se consultan en vivo (INE, MINSAL, GeoIDE, Overpass, Ley Chile), como en
//! hif/zona/recolectar.py: sin llave, con el mismo User-Agent y los mismos tiempos de espera. Y la caché en disco
//! que Python guarda en data/cache/cuadra/ (aquí, en CACHE_DIR).

use std::path::{Path, PathBuf};
use std::sync::LazyLock;
use std::time::{Duration, SystemTime};

use serde_json::Value;

pub const USER_AGENT: &str = "hif-zona-prototipo/0.1";

pub static CLIENTE: LazyLock<reqwest::Client> = LazyLock::new(|| {
    reqwest::Client::builder()
        .user_agent(USER_AGENT)
        .connect_timeout(Duration::from_secs(8))
        .build()
        .expect("cliente HTTP")
});

/// Dónde guarda Rust lo que trae de afuera (CACHE_DIR; en la imagen, /tmp/barrioscopio). Python lo guarda en
/// data/cache/cuadra/ dentro de su contenedor: las rutas debajo son las mismas.
pub fn cache() -> PathBuf {
    PathBuf::from(std::env::var("CACHE_DIR").ok().filter(|v| !v.trim().is_empty()).unwrap_or_else(|| "/tmp/barrioscopio".into()))
        .join("cuadra")
}

/// `recolectar._get()`: GET con parámetros y `Accept: application/json`; error si el código HTTP es de error, si no
/// es JSON o si el JSON trae `error` (los servicios de Esri responden 200 con el error adentro).
pub async fn get_json(servicio: &str, url: &str, params: &[(&str, String)], espera_s: u64) -> Result<Value, String> {
    let r = CLIENTE
        .get(url)
        .query(params)
        .header("accept", "application/json")
        .timeout(Duration::from_secs(espera_s))
        .send()
        .await
        .map_err(|e| e.to_string())?;
    let estado = r.status();
    let texto = r.text().await.map_err(|e| e.to_string())?;
    if estado.is_client_error() || estado.is_server_error() {
        return Err(format!("[{servicio}] HTTP {}: {}", estado.as_u16(), corto(&texto, 300)));
    }
    let datos: Value = serde_json::from_str(&texto)
        .map_err(|_| format!("[{servicio}] respuesta no es JSON: {}", corto(&texto, 200)))?;
    if let Some(error) = datos.get("error").filter(|e| crate::py::verdadero(Some(e))) {
        let mensaje = error.get("message").filter(|m| crate::py::verdadero(Some(m))).unwrap_or(error);
        return Err(format!("[{servicio}] {}", corto(&crate::py::texto_de(mensaje), 200)));
    }
    Ok(datos)
}

pub fn corto(t: &str, n: usize) -> String {
    t.chars().take(n).collect()
}

/// Un JSON guardado; con `vigencia`, solo si es más nuevo que eso.
pub fn leer_cache(ruta: &Path, vigencia: Option<Duration>) -> Option<Value> {
    if let Some(v) = vigencia {
        let edad = std::fs::metadata(ruta).and_then(|m| m.modified()).ok().and_then(|t| SystemTime::now().duration_since(t).ok())?;
        if edad >= v {
            return None;
        }
    }
    let texto = std::fs::read(ruta).ok()?;
    serde_json::from_slice(&texto).ok()
}

/// Guarda un JSON sin dejarlo a medias (archivo temporal y después se renombra). Si no se puede, se sigue sin caché.
pub fn guardar_cache(ruta: &Path, valor: &Value) {
    let guardar = || -> std::io::Result<()> {
        if let Some(p) = ruta.parent() {
            std::fs::create_dir_all(p)?;
        }
        let temporal = ruta.with_extension("tmp");
        std::fs::write(&temporal, serde_json::to_vec(valor).unwrap_or_default())?;
        std::fs::rename(&temporal, ruta)
    };
    if let Err(e) = guardar() {
        tracing::warn!(error = %e, ruta = %ruta.display(), "no se pudo guardar la caché");
    }
}
