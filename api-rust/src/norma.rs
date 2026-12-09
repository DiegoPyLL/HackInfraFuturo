//! La altura que permite el plan regulador en un punto, donde está publicada (hif/zona/norma.py).
//!
//!   GET /api/cuadra/norma?lat=…&lon=…&radio=300 → zona del plan, altura máxima si el MINVU la publica, y el decreto
//!
//! GeoIDE (MINVU) en vivo y el decreto buscado en Ley Chile; caché de 30 días. Donde no hay altura publicada no se
//! inventa: se dice dónde confirmarla.

use std::path::Path;
use std::sync::{LazyLock, OnceLock};
use std::time::Duration;

use chrono::NaiveDate;
use regex::Regex;
use serde_json::{json, Map, Value};

use crate::cuadra::{self, dato, miles, objeto, SinServicio};
use crate::geo::{self, Plano};
use crate::{externo, py};

const GEOIDE: &str = "https://geoide.minvu.cl/server/rest/services/IPT";
const VISOR: &str = "https://geoide.minvu.cl";
const BCN_BUSCAR: &str = "https://www.leychile.cl/Consulta/obtxml";
const VIGENCIA: Duration = Duration::from_secs(30 * 24 * 3600);
const AVISO: &str = "La norma de una zona puede tener excepciones y condiciones. Antes de decidir algo, confírmala con el Certificado de Informaciones Previas de la Dirección de Obras.";

fn iso(cut_reg: &str) -> Option<&'static str> {
    Some(match cut_reg {
        "15" => "CL-AP", "01" => "CL-TA", "02" => "CL-AN", "03" => "CL-AT", "04" => "CL-CO", "05" => "CL-VS",
        "13" => "CL-RM", "06" => "CL-LI", "07" => "CL-ML", "16" => "CL-NB", "08" => "CL-BI", "09" => "CL-AR",
        "14" => "CL-LR", "10" => "CL-LL", "11" => "CL-AI", "12" => "CL-MA",
        _ => return None,
    })
}

/// `territorio.prc(region)`: los servicios de planes reguladores comunales de GeoIDE que cubren la región
/// (hif/zona/fuentes.csv, copiado en la imagen).
fn prc(datos: &Path, region: &str) -> Vec<String> {
    static FUENTES: OnceLock<Vec<(String, String, String)>> = OnceLock::new();
    let fuentes = FUENTES.get_or_init(|| {
        let rutas = [datos.join("zona_fuentes.csv"), datos.join("..").join("hif").join("zona").join("fuentes.csv")];
        let Some(mut lector) = rutas.iter().find_map(|r| csv::Reader::from_path(r).ok()) else { return Vec::new() };
        let cab: Vec<String> = lector.headers().map(|h| h.iter().map(String::from).collect()).unwrap_or_default();
        let col = |n: &str| cab.iter().position(|c| c == n);
        let (t, s, c) = (col("tipo"), col("servicio"), col("cobertura"));
        lector.records().flatten()
            .map(|r| {
                let campo = |i: Option<usize>| i.and_then(|i| r.get(i)).unwrap_or("").to_string();
                (campo(t), campo(s), campo(c))
            })
            .collect()
    });
    fuentes.iter().filter(|(tipo, _, cob)| tipo == "prc" && (cob == "CL" || (!region.is_empty() && cob == region)))
        .map(|(_, servicio, _)| servicio.clone()).collect()
}

/// `norma._attr()`: el primer atributo con valor (ni vacío, ni «null», ni «none»).
fn attr(a: &Map<String, Value>, claves: &[&str]) -> String {
    for k in claves {
        if let Some(v) = a.get(*k).filter(|v| !v.is_null()) {
            let t = py::texto_de(v);
            let t = t.trim();
            if !t.is_empty() && !matches!(t.to_lowercase().as_str(), "null" | "none") {
                return t.to_string();
            }
        }
    }
    String::new()
}

fn metros(t: &str) -> Option<f64> {
    py::decimal_de_texto(&t.replace(',', ".")).filter(|n| *n > 0.0 && *n <= 500.0)
}

static FECHA: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^\s*(\d{1,2})[/-](\d{1,2}|[A-Za-z]{3})[/-](\d{4})").expect("regex"));

/// «24/10/2019», «13-12-2019» o «24-OCT-2019» ▶ fecha
fn fecha(t: &str) -> Option<NaiveDate> {
    let m = FECHA.captures(t)?;
    let mes = if m[2].chars().all(|c| c.is_alphabetic()) {
        ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]
            .iter().position(|x| *x == m[2].to_uppercase()).map(|i| i as u32 + 1).unwrap_or(0)
    } else {
        m[2].parse().ok()?
    };
    NaiveDate::from_ymd_opt(m[3].parse().ok()?, mes, m[1].parse().ok()?)
}

fn numero_doc(t: &str) -> String {
    t.chars().filter(|c| c.is_ascii_digit()).collect::<String>().trim_start_matches('0').to_string()
}

/// El enlace en Ley Chile del decreto que aprobó el plan. "" si no aparece; None si la BCN no respondió.
async fn decreto_en_ley_chile(comuna: &str, numero: &str, publicado: &str) -> Option<String> {
    let (num, cuando) = (numero_doc(numero), fecha(publicado));
    if comuna.is_empty() || num.is_empty() || cuando.is_none() {
        return Some(String::new());
    }
    let r = externo::CLIENTE
        .get(BCN_BUSCAR)
        .query(&[("opt", "61".to_string()), ("cadena", format!("plan regulador comunal {comuna}")), ("cantidad", "100".into())])
        .timeout(Duration::from_secs(20))
        .send()
        .await
        .and_then(|r| r.error_for_status());
    let texto = match r {
        Ok(r) => r.text().await.ok()?,
        Err(error) => {
            tracing::info!(%error, "La búsqueda de Ley Chile no respondió para {comuna}");
            return None;
        }
    };
    let doc = match roxmltree::Document::parse(&texto) {
        Ok(d) => d,
        Err(error) => {
            tracing::info!(%error, "Ley Chile respondió algo que no es XML para {comuna}");
            return None;
        }
    };
    for n in doc.descendants().filter(|n| n.has_tag_name("Norma")) {
        let numeros: Vec<String> = n.descendants().filter(|x| x.has_tag_name("Numero")).map(|x| numero_doc(x.text().unwrap_or(""))).collect();
        let hijo = |nombre: &str| n.children().find(|c| c.has_tag_name(nombre)).map(|c| c.text().unwrap_or("").to_string());
        let id = hijo("IdNorma").filter(|s| !s.is_empty());
        if numeros.contains(&num) && fecha(&hijo("FechaPublicacion").unwrap_or_default()) == cuando {
            if let Some(id) = id {
                return Some(format!("https://www.bcn.cl/leychile/navegar?idNorma={}", id.trim()));
            }
        }
    }
    Some(String::new())
}

/// La zona del plan regulador comunal en el punto, con lo que GeoIDE publique de ella.
async fn zona_del_punto(datos: &Path, lat: f64, lon: f64, comuna: &Map<String, Value>) -> Result<Option<Map<String, Value>>, String> {
    let cut = py::texto_de(&comuna["cut"]);
    let region = iso(&cut.chars().take(2).collect::<String>()).unwrap_or("");
    let nombre = py::sin_tildes(&py::texto_de(&comuna["comuna"])).to_lowercase();
    let extension = format!("{},{},{},{}", py::repr(lon - 0.05), py::repr(lat - 0.05), py::repr(lon + 0.05), py::repr(lat + 0.05));
    for servicio in prc(datos, region) {
        let params = [
            ("geometry", format!("{},{}", py::repr(lon), py::repr(lat))), ("geometryType", "esriGeometryPoint".into()),
            ("sr", "4326".into()), ("layers", "all".into()), ("tolerance", "1".into()), ("mapExtent", extension.clone()),
            ("imageDisplay", "800,600,96".into()), ("returnGeometry", "false".into()), ("f", "json".into()),
        ];
        let datos_r = externo::get_json("geoide", &format!("{GEOIDE}/{servicio}/MapServer/identify"), &params, 25).await?;
        for r in datos_r.get("results").and_then(Value::as_array).into_iter().flatten() {
            let a = r.get("attributes").cloned().map(objeto).unwrap_or_default();
            let capa = r.get("layerName").filter(|v| py::verdadero(Some(v))).map(py::texto_de).unwrap_or_default();
            if py::sin_tildes(&capa).to_lowercase().contains("limite") {
                continue;
            }
            let de_comuna = { let c = attr(&a, &["Comuna", "COMUNA", "COM"]); if c.is_empty() { capa.clone() } else { c } };
            if !py::sin_tildes(&de_comuna).to_lowercase().contains(&nombre) {
                continue;
            }
            let codigo = attr(&a, &["Zona", "ZONA"]);
            if codigo.is_empty() {
                continue;
            }
            let mut z = Map::new();
            z.insert("servicio".into(), servicio.clone().into());
            z.insert("capa".into(), r.get("layerId").cloned().unwrap_or(Value::Null));
            z.insert("codigo".into(), codigo.into());
            z.insert("nombre".into(), attr(&a, &["Nombre de zona", "Nombre de Zona", "NOM", "NOMBRE"]).into());
            z.insert("altura_max_m".into(), metros(&attr(&a, &["Altura máxima de edificación (m)", "AMAXED"])).map(py::decimal).unwrap_or(Value::Null));
            z.insert("altura_obs".into(), attr(&a, &["Altura máxima observación", "OBS_AMAXED"]).into());
            z.insert("constructibilidad".into(), attr(&a, &["Coeficiente de Constructibilidad", "CC"]).into());
            z.insert("ocupacion".into(), attr(&a, &["Coeficiente de ocuapción de suelo", "Coeficiente de ocupación de suelo", "COS"]).into());
            z.insert("densidad".into(), attr(&a, &["Densidad (hab/ha)", "DEN"]).into());
            z.insert("documento".into(), json!({
                "tipo": attr(&a, &["Tipo de documento", "Tipo documento", "T_DO"]),
                "numero": attr(&a, &["Número de documento", "N° documento", "N° Documento", "N_DOC", "N_DO"]),
                "publicado": attr(&a, &["Fecha publicación en DO", "Publicación en DO", "Públicación DO", "P_DO"])}));
            return Ok(Some(z));
        }
    }
    Ok(None)
}

/// Los polígonos de las zonas alrededor del punto, cada uno con su altura máxima.
async fn zonas_con_altura(zona: &Map<String, Value>, lat: f64, lon: f64, radio_m: i64) -> Result<Value, String> {
    let (oeste, sur, este, norte) = Plano::new(lat, lon).caja((radio_m + 50) as f64);
    let url = format!("{GEOIDE}/{}/MapServer/{}/query", py::texto_de(&zona["servicio"]), py::texto_de(&zona["capa"]));
    let params = [
        ("geometry", format!("{},{},{},{}", py::repr(oeste), py::repr(sur), py::repr(este), py::repr(norte))),
        ("geometryType", "esriGeometryEnvelope".into()), ("inSR", "4326".into()), ("outSR", "4326".into()),
        ("spatialRel", "esriSpatialRelIntersects".into()), ("outFields", "ZONA,NOM,AMAXED".into()),
        ("returnGeometry", "true".into()), ("geometryPrecision", "6".into()), ("f", "json".into()),
    ];
    let datos = externo::get_json("geoide", &url, &params, 25).await?;
    let mut feats = Vec::new();
    for f in datos.get("features").and_then(Value::as_array).into_iter().flatten() {
        let a = f.get("attributes").cloned().map(objeto).unwrap_or_default();
        let altura = metros(&attr(&a, &["AMAXED"]));
        let anillos: Vec<Vec<(f64, f64)>> = f.get("geometry").and_then(|g| g.get("rings")).and_then(Value::as_array).into_iter().flatten()
            .filter_map(Value::as_array).filter(|r| r.len() >= 4)
            .map(|r| r.iter().filter_map(|p| Some((p.get(0)?.as_f64()?, p.get(1)?.as_f64()?))).collect())
            .collect();
        let Some(altura) = altura.filter(|_| !anillos.is_empty()) else { continue };
        let mut partes: Vec<Vec<Value>> = Vec::new();
        for r in &anillos {
            let como_json = json!(r.iter().map(|&(x, y)| json!([x, y])).collect::<Vec<_>>());
            if geo::area_anillo(r) <= 0.0 || partes.is_empty() {
                partes.push(vec![como_json]);
            } else if let Some(u) = partes.last_mut() {
                u.push(como_json);
            }
        }
        feats.push(json!({"type": "Feature", "geometry": {"type": "MultiPolygon", "coordinates": partes},
                          "properties": {"zona": attr(&a, &["ZONA"]), "nombre": attr(&a, &["NOM"]), "altura_max_m": altura}}));
    }
    Ok(if feats.is_empty() { Value::Null } else { json!({"type": "FeatureCollection", "features": feats}) })
}

fn sin_dato(zona: Value, decreto: Value, fila: Value) -> Value {
    let certeza = "sin_dato";
    json!({"certeza": certeza, "zona": zona, "decreto": decreto, "zonas": null, "aviso": AVISO, "datos": [fila]})
}

static ZONA_AL_INICIO: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)^zona\s+").expect("regex"));

async fn calcular(datos: &Path, lat: f64, lon: f64, radio_m: i64) -> Result<Value, String> {
    let comuna = cuadra::comuna_de(datos, lat, lon);
    let base = objeto(json!({"fuente": "GeoIDE MINVU · planes reguladores comunales", "url": VISOR, "fecha": ""}));
    let etiqueta = "Altura máxima que permite el plan regulador";
    let Some(comuna) = comuna.filter(|c| iso(&py::texto_de(&c["cut"]).chars().take(2).collect::<String>()).is_some()) else {
        return Ok(sin_dato(Value::Null, Value::Null, dato("norma.altura", etiqueta, "Sin dato",
            "Este punto queda fuera de las comunas con plan regulador en GeoIDE.", "sin_dato", Some(&base), "")));
    };
    let nombre_comuna = py::texto_de(&comuna["comuna"]);
    let Some(zona) = zona_del_punto(datos, lat, lon, &comuna).await? else {
        return Ok(sin_dato(Value::Null, Value::Null, dato("norma.altura", etiqueta, "Sin dato",
            &format!("GeoIDE no tiene una zona del plan regulador comunal de {nombre_comuna} en este punto (puede ser área rural, o un plan que el MINVU aún no publica). Pregunta en la Dirección de Obras."),
            "sin_dato", Some(&base), "")));
    };
    let doc = zona["documento"].as_object().cloned().unwrap_or_default();
    let d = |k: &str| py::texto_de(&doc[k]);
    let enlace = decreto_en_ley_chile(&nombre_comuna, &d("numero"), &d("publicado")).await;
    let mut decreto = doc.clone();
    decreto.insert("url".into(), enlace.clone().unwrap_or_default().into());
    decreto.insert("buscado".into(), enlace.is_some().into());
    let origen = [d("tipo"), d("numero")].into_iter().filter(|x| !x.is_empty()).collect::<Vec<_>>().join(" ");
    let origen = if !origen.is_empty() && !d("publicado").is_empty() {
        format!("{origen}, Diario Oficial del {}", d("publicado"))
    } else if origen.is_empty() {
        "sin fecha".to_string()
    } else {
        origen
    };
    let (codigo, nombre) = (py::texto_de(&zona["codigo"]), py::texto_de(&zona["nombre"]));
    let nombre_zona = if nombre.contains(&codigo) {
        nombre.clone()
    } else {
        [codigo.clone(), nombre.clone()].into_iter().filter(|x| !x.is_empty()).collect::<Vec<_>>().join(" · ")
    };
    let nombre_zona = ZONA_AL_INICIO.replace(&nombre_zona, "").to_string();
    let servicio = py::texto_de(&zona["servicio"]);
    let mut fuente = base.clone();
    fuente.insert("fuente".into(), format!("GeoIDE MINVU · {}", servicio.replace('_', " ")).into());
    fuente.insert("url".into(), format!("{GEOIDE}/{servicio}/MapServer/{}", py::texto_de(&zona["capa"])).into());
    let url_decreto = py::texto_de(&decreto["url"]);
    let Some(altura) = zona["altura_max_m"].as_f64() else {
        let mut f = fuente.clone();
        f.insert("url".into(), (if url_decreto.is_empty() { py::texto_de(&fuente["url"]) } else { url_decreto.clone() }).into());
        let detalle = format!("Este punto está en la zona {nombre_zona} del plan regulador de {nombre_comuna} ({origen}). El MINVU publica la altura por zona solo en las comunas que han actualizado su plan hace poco. La de esta zona está en la ordenanza del plan{}",
            if url_decreto.is_empty() { "." } else { ": el enlace lleva al decreto en Ley Chile." });
        return Ok(sin_dato(Value::Object(zona.clone()), Value::Object(decreto), dato("norma.altura", etiqueta, "No está publicada aquí",
            &detalle, "sin_dato", Some(&f), "Pídela en la Dirección de Obras con el Certificado de Informaciones Previas.")));
    };
    let mut partes = vec![format!("Zona {nombre_zona}, según el plan regulador de {nombre_comuna} ({origen})")];
    let z = |k: &str| py::texto_de(&zona[k]);
    if !z("constructibilidad").is_empty() {
        partes.push(format!("constructibilidad {}", z("constructibilidad").replace('.', ",")));
    }
    if metros(&z("densidad")).is_some() {
        partes.push(format!("densidad máxima {} hab/ha", miles(py::decimal_de_texto(&z("densidad")).unwrap_or(0.0), 0)));
    }
    if !z("altura_obs").is_empty() {
        partes.push(format!("observación del plan: {}", z("altura_obs")));
    }
    let zonas = match zonas_con_altura(&zona, lat, lon, radio_m).await {
        Ok(z) => z,
        Err(_) => {
            tracing::info!("GeoIDE no entregó los polígonos de las zonas de {nombre_comuna}");
            Value::Null
        }
    };
    let mut f = fuente.clone();
    f.insert("fecha".into(), fecha(&d("publicado")).map(|x| x.format("%Y-%m-%d").to_string()).unwrap_or_default().into());
    let valor = format!("{} m", miles(altura, if altura.fract() == 0.0 { 0 } else { 1 }));
    let fila = dato("norma.altura", etiqueta, &valor, &(partes.join(" · ") + "."), "oficial", Some(&f), AVISO);
    Ok(json!({"certeza": "oficial", "zona": zona, "decreto": decreto, "zonas": zonas, "aviso": AVISO, "datos": [fila]}))
}

/// La norma del punto, con caché de 30 días. Err si GeoIDE no responde.
pub async fn norma(datos: &Path, lat: f64, lon: f64, radio_m: i64) -> Result<Value, SinServicio> {
    let ruta = externo::cache().join("norma").join(format!("{lat:.4}_{lon:.4}_{radio_m}.json"));
    if let Some(v) = externo::leer_cache(&ruta, Some(VIGENCIA)) {
        return Ok(v);
    }
    let salida = calcular(datos, lat, lon, radio_m).await.map_err(|e| SinServicio(externo::corto(&e, 200)))?;
    if salida.get("decreto").and_then(|d| d.get("buscado")) == Some(&Value::Bool(false)) {
        return Ok(salida); // Ley Chile no respondió: no se guarda, para volver a buscar el enlace la próxima vez
    }
    externo::guardar_cache(&ruta, &salida);
    Ok(salida)
}
