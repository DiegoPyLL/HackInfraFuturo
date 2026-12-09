//! El sitio público (hif/zona/publico.py): el tope de consultas por IP y los titulares que son personas naturales.

use std::collections::{HashMap, VecDeque};
use std::sync::{LazyLock, Mutex};
use std::time::Instant;

use axum::http::{HeaderMap, HeaderValue, StatusCode};
use axum::response::{IntoResponse, Response};
use axum::Json;
use fancy_regex::Regex;
use serde_json::{json, Map, Value};

pub const VENTANA_S: u64 = 600;
pub const DEMASIADAS: &str = "Hiciste muchas consultas seguidas. Espera unos minutos y vuelve a intentarlo.";

fn encendida(nombre: &str) -> bool {
    matches!(
        std::env::var(nombre).unwrap_or_default().trim().to_lowercase().as_str(),
        "1" | "true" | "si" | "sí"
    )
}

/// ¿Es el sitio público? (ZONA_PUBLICO=1)
pub fn activo() -> bool {
    encendida("ZONA_PUBLICO")
}

/// Consultas por IP cada 10 minutos (ZONA_TOPE_IP, 20 por defecto).
fn tope_por_ip() -> usize {
    std::env::var("ZONA_TOPE_IP").ok().and_then(|v| v.trim().parse::<i64>().ok()).map(|n| n.max(1) as usize).unwrap_or(20)
}

/// La IP de quien consulta: la primera de X-Forwarded-For (la pone el Worker de Cloudflare) o la de la conexión.
pub fn ip(cabeceras: &HeaderMap, par: std::net::SocketAddr) -> String {
    let reenviada = cabeceras.get("x-forwarded-for").and_then(|v| v.to_str().ok()).unwrap_or("");
    let primera = reenviada.split(',').next().unwrap_or("").trim();
    if primera.is_empty() { par.ip().to_string() } else { primera.to_string() }
}

static CONSULTAS: LazyLock<Mutex<HashMap<String, VecDeque<Instant>>>> = LazyLock::new(|| Mutex::new(HashMap::new()));

/// `publico.permitir()`: ¿le queda cupo a esta clave? Si le queda, cuenta la consulta.
fn permitir(clave: String, veces: usize) -> bool {
    let ahora = Instant::now();
    let mut tabla = CONSULTAS.lock().unwrap();
    let cola = tabla.entry(clave).or_default();
    while cola.front().is_some_and(|t| ahora.duration_since(*t).as_secs_f64() > VENTANA_S as f64) {
        cola.pop_front();
    }
    if cola.len() >= tope_por_ip() * veces.max(1) {
        return false;
    }
    cola.push_back(ahora);
    if tabla.len() > 10_000 {
        tabla.retain(|_, c| c.back().is_some_and(|t| ahora.duration_since(*t).as_secs() <= VENTANA_S));
    }
    true
}

/// `publico.limitado(request, grupo, veces)`: true si hay que rechazar (solo en el sitio público).
pub fn limitado(cabeceras: &HeaderMap, par: std::net::SocketAddr, grupo: &str, veces: usize) -> bool {
    let ip = ip(cabeceras, par);
    activo() && !permitir(if grupo.is_empty() { ip } else { format!("{grupo}:{ip}") }, veces)
}

pub fn demasiadas() -> Response {
    let mut r = (StatusCode::TOO_MANY_REQUESTS, Json(json!({"error": DEMASIADAS}))).into_response();
    r.headers_mut().insert("retry-after", HeaderValue::from_static("600"));
    r
}

// ---------- titulares (hif/lentes/snifa.py) ----------

const PERSONA: &str = "titular persona natural";
/// Lo mismo que `snifa.EMPRESA`: si el nombre tiene una de estas palabras, es empresa u organismo y se muestra.
static EMPRESA: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(
        r"(?i)\b(S\.?\s?A\.?|SPA|LTDA\.?|LIMITADA|E\.?I\.?R\.?L\.?|SOCIEDAD|CIA\.?|COMPA[ÑN][IÍ]A|COOPERATIVA|ASOCIACI[OÓ]N|SINDICATO|CORPORACI[OÓ]N|FUNDACI[OÓ]N|UNIVERSIDAD|INSTITUTO|COMUNIDAD|INC\.?|MUNICIPALIDAD|MINISTERIO|SERVICIO|GOBIERNO|DIRECCI[OÓ]N|EMPRESA|ENERG[IÍ]A|EL[EÉ]CTRICA|TERMOEL[EÉ]CTRICA|CENTRAL|PUERTO|PORTUARIA|PLANTA|PESQUERA|TRANSMISORA|INVERSIONES|CONSTRUCCIONES|COMERCIAL|COMERCIALIZADORA|EXPORTADORA|SALMONES|MINERA|INMOBILIARIA|INDUSTRIAS?|CONGELADOS|CONSERVAS|EXTRACTOS|CHILE)(?=\W|$)",
    )
    .expect("regex de empresas")
});

fn es_empresa(nombre: &str) -> bool {
    EMPRESA.is_match(nombre).unwrap_or(false)
}

/// `snifa.titular()`: el nombre si es empresa u organismo; si es una persona natural, «titular persona natural».
pub fn titular(nombre: &str) -> String {
    let nombre = crate::py::espacios(nombre);
    if es_empresa(&nombre) {
        nombre
    } else if nombre.is_empty() {
        String::new()
    } else {
        PERSONA.to_string()
    }
}

/// `publico.anonimizar()`: cada campo `titular` (o `TITULAR`) de texto pasa por `titular()`, a cualquier profundidad.
pub fn anonimizar(v: Value) -> Value {
    match v {
        Value::Object(m) => Value::Object(
            m.into_iter()
                .map(|(k, v)| match v {
                    Value::String(s) if k == "titular" || k == "TITULAR" => (k, Value::String(titular(&s))),
                    otro => (k, anonimizar(otro)),
                })
                .collect::<Map<String, Value>>(),
        ),
        Value::Array(a) => Value::Array(a.into_iter().map(anonimizar).collect()),
        otro => otro,
    }
}

/// La respuesta como la arma `api.JSONResponse`: en el sitio público, sin nombres de personas naturales.
pub fn respuesta(v: Value) -> Response {
    crate::respuesta_json(&if activo() { anonimizar(v) } else { v })
}

#[cfg(test)]
mod pruebas {
    use super::titular;

    #[test]
    fn titulares() {
        assert_eq!(titular("Inmobiliaria Los Andes S.A."), "Inmobiliaria Los Andes S.A.");
        assert_eq!(titular("Juan  Pérez"), "titular persona natural");
        assert_eq!(titular("Constructora XYZ SpA"), "Constructora XYZ SpA");
        assert_eq!(titular("SAN ANTONIO"), "titular persona natural");
        assert_eq!(titular("Aguas Andinas S.A"), "Aguas Andinas S.A");
        assert_eq!(titular(""), "");
        assert_eq!(titular("CHILENA"), "titular persona natural");
        assert_eq!(titular("Minera Escondida"), "Minera Escondida");
    }
}
