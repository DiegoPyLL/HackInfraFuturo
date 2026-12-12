//! «Tu cuadra» (hif/zona/cuadra.py): lo que hay alrededor de un punto exacto del mapa.
//!
//!   GET /api/cuadra?lat=-33.452&lon=-70.683&radio=500 → población del Censo 2024 por manzana, proyectos, salud,
//!                                                        Carabineros y plazas dentro del radio, con fuente y certeza
//!
//! La población sale del Censo 2024 por manzana (INE, servicio de Esri Chile, en vivo y con caché en disco). Los
//! proyectos y los servicios, de lo precargado en data/lentes/. Sin dato no hay número.

use std::collections::{HashMap, HashSet};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex, OnceLock};

use chrono::Datelike;
use serde_json::{json, Map, Value};

use crate::externo;
use crate::geo::{self, Plano, Punto};
use crate::py::{self, Num};

pub const INE_MANZANAS: &str =
    "https://services.arcgis.com/r7t1P5pnkoOLRdhr/arcgis/rest/services/Microdatos_Censo_2024/FeatureServer/0";
pub const INE_MANZANAS_2017: &str =
    "https://services.arcgis.com/r7t1P5pnkoOLRdhr/arcgis/rest/services/Microdatos_Censo_2017/FeatureServer/0";

pub fn ine() -> Map<String, Value> {
    objeto(json!({"fuente": "INE · Censo 2024, cartografía por manzana", "url": "https://censo2024.ine.gob.cl/resultados/",
                  "responsable": "Instituto Nacional de Estadísticas (INE)", "fecha": "2024"}))
}
fn ine_2017() -> Map<String, Value> {
    objeto(json!({"fuente": "INE · Censo 2017 y Censo 2024, cartografía por manzana",
                  "url": "https://www.ine.gob.cl/estadisticas/sociales/censos-de-poblacion-y-vivienda/censo-de-poblacion-y-vivienda",
                  "responsable": "Instituto Nacional de Estadísticas (INE)", "fecha": "2017 y 2024"}))
}

pub const RADIO_MINIMO: i64 = 100;
pub const RADIO_MAXIMO: i64 = 1500;
pub const RADIO_POR_DEFECTO: i64 = 500;
const PAGINA: usize = 1000;

pub const SUMAS: [(&str, &str); 15] = [
    ("personas", "n_per"), ("hogares", "n_hog"), ("viviendas", "n_vp"), ("ninos_0_5", "n_edad_0_5"),
    ("escolares_6_13", "n_edad_6_13"), ("escolares_14_17", "n_edad_14_17"), ("mayores_60", "n_edad_60_mas"),
    ("ocupados", "n_ocupado"), ("en_auto", "n_transporte_auto"), ("en_publico", "n_transporte_publico"),
    ("a_pie", "n_transporte_camina"), ("en_bici", "n_transporte_bicicleta"), ("en_moto", "n_transporte_motocicleta"),
    ("deptos", "n_tipo_viv_depto"), ("casas", "n_tipo_viv_casa"),
];
const SUMAS_2017: [(&str, &str); 5] =
    [("personas", "TOTAL_PERS"), ("hogares", "CANTIDAD_H"), ("viviendas", "TOTAL_VIV_"), ("deptos", "VIV_TIPO_D"), ("casas", "VIV_TIPO_C")];
pub const TRASLADOS: [(&str, &str); 5] = [
    ("en_publico", "transporte público"), ("en_auto", "auto"), ("a_pie", "a pie"), ("en_bici", "bicicleta o scooter"),
    ("en_moto", "moto"),
];
const ESTADOS: [(&str, &str); 4] =
    [("aprobado", "aprobados"), ("en_tramite", "en trámite"), ("sancionado", "con sanción"), ("fiscalizado", "fiscalizados")];
const CERCANO_MAX_M: f64 = 100_000.0;

/// El INE no respondió (o respondió con error).
#[derive(Debug)]
pub struct SinServicio(pub String);

pub fn objeto(v: Value) -> Map<String, Value> {
    match v {
        Value::Object(m) => m,
        _ => Map::new(),
    }
}

fn texto(v: Option<&Value>) -> String {
    v.map(py::texto_de).unwrap_or_default()
}

/// `cuadra._miles()`: 1.234.567 o 12,5
pub fn miles(n: f64, decimales: usize) -> String {
    py::numero_cl(n, decimales)
}

/// `cuadra._distancia()`: «350 m» o «1,5 km»
pub fn distancia(m: f64) -> String {
    if m < 1000.0 {
        return format!("{} m", miles((py::redondear_entero(m / 10.0) * 10) as f64, 0));
    }
    let km = py::redondear(m / 1000.0, 1);
    format!("{} km", miles(km, if km.fract() == 0.0 { 0 } else { 1 }))
}

/// `cuadra._dato()`: una fila de «Tu cuadra», con su fuente y su certeza.
pub fn dato(clave: &str, etiqueta: &str, valor: &str, detalle: &str, certeza: &str, fuente: Option<&Map<String, Value>>, nota: &str) -> Value {
    let campo = |k: &str| fuente.and_then(|f| f.get(k)).cloned().unwrap_or_else(|| "".into());
    let mut m = Map::new();
    m.insert("clave".into(), clave.into());
    m.insert("etiqueta".into(), etiqueta.into());
    m.insert("valor".into(), valor.into());
    m.insert("detalle".into(), detalle.into());
    m.insert("certeza".into(), certeza.into());
    m.insert("fuente".into(), campo("fuente"));
    m.insert("url".into(), campo("url"));
    m.insert("fecha".into(), campo("fecha"));
    m.insert("nota".into(), nota.into());
    Value::Object(m)
}

/// (lat, lon, radio) limpios, o el mensaje para la persona. Solo Chile.
pub fn validar(lat: Option<&Value>, lon: Option<&Value>, radio: Option<&Value>) -> Result<(f64, f64, i64), String> {
    let falta = || "Falta lat y lon (el punto del mapa).".to_string();
    let la = lat.and_then(py::decimal_de).ok_or_else(falta)?;
    let lo = lon.and_then(py::decimal_de).ok_or_else(falta)?;
    if !(la.is_finite() && lo.is_finite()) || !((-57.0..=-17.0).contains(&la) && (-110.0..=-66.0).contains(&lo)) {
        return Err("El punto queda fuera de Chile.".into());
    }
    let r = match radio {
        None | Some(Value::Null) => RADIO_POR_DEFECTO,
        Some(Value::String(s)) if s.is_empty() => RADIO_POR_DEFECTO,
        Some(v) => py::decimal_de(v).filter(|x| x.is_finite()).map(|x| x.trunc() as i64).unwrap_or(RADIO_POR_DEFECTO),
    };
    Ok((la, lo, r.clamp(RADIO_MINIMO, RADIO_MAXIMO)))
}

// ---------- la comuna del punto ----------

struct Comuna {
    caja: (f64, f64, f64, f64),
    props: Map<String, Value>,
    partes: Vec<Vec<Vec<Punto>>>,
}

static COMUNAS: OnceLock<Vec<Comuna>> = OnceLock::new();

fn comunas(datos: &Path) -> &'static [Comuna] {
    COMUNAS.get_or_init(|| {
        let carpeta = datos.join("comunas").join("limites");
        let mut archivos: Vec<PathBuf> = std::fs::read_dir(&carpeta)
            .map(|l| l.flatten().map(|a| a.path()).filter(|p| p.extension().is_some_and(|x| x == "geojson")).collect())
            .unwrap_or_default();
        archivos.sort();
        let mut salida = Vec::new();
        for ruta in archivos {
            let Some(g) = std::fs::read(&ruta).ok().and_then(|b| serde_json::from_slice::<Value>(&b).ok()) else { continue };
            for f in g.get("features").and_then(Value::as_array).into_iter().flatten() {
                let geometria = f.get("geometry");
                let tipo = geometria.and_then(|g| g.get("type")).and_then(Value::as_str);
                let coords = geometria.and_then(|g| g.get("coordinates"));
                let poligonos: Vec<&Value> = if tipo == Some("Polygon") {
                    coords.into_iter().collect()
                } else {
                    coords.and_then(Value::as_array).map(|a| a.iter().collect()).unwrap_or_default()
                };
                let partes: Vec<Vec<Vec<Punto>>> = poligonos
                    .iter()
                    .map(|p| {
                        p.as_array().into_iter().flatten()
                            .map(|anillo| anillo.as_array().into_iter().flatten().filter_map(punto).collect())
                            .collect()
                    })
                    .collect();
                if !partes.is_empty() {
                    let caja = geo::caja(partes.iter().flat_map(|p| p.first().into_iter().flatten().copied()));
                    salida.push(Comuna { caja, props: f.get("properties").cloned().map(objeto).unwrap_or_default(), partes });
                }
            }
        }
        salida
    })
}

fn punto(v: &Value) -> Option<Punto> {
    let a = v.as_array()?;
    Some((a.first()?.as_f64()?, a.get(1)?.as_f64()?))
}

/// {cut, comuna, region} de la comuna que contiene el punto, o None.
pub fn comuna_de(datos: &Path, lat: f64, lon: f64) -> Option<Map<String, Value>> {
    for c in comunas(datos) {
        let (oeste, sur, este, norte) = c.caja;
        if oeste <= lon && lon <= este && sur <= lat && lat <= norte && c.partes.iter().any(|p| geo::en_poligono(lon, lat, p)) {
            let campo = |k: &str| Value::String(if py::verdadero(c.props.get(k)) { texto(c.props.get(k)) } else { String::new() });
            let mut m = Map::new();
            m.insert("cut".into(), campo("cut"));
            m.insert("comuna".into(), campo("comuna"));
            m.insert("region".into(), campo("region"));
            return Some(m);
        }
    }
    None
}

/// Nombres de las comunas que el círculo puede tocar (por caja), la del punto primero.
pub fn comunas_cerca(datos: &Path, lat: f64, lon: f64, radio_m: f64) -> Vec<String> {
    let (oeste, sur, este, norte) = Plano::new(lat, lon).caja(radio_m);
    let mut nombres: Vec<String> = comuna_de(datos, lat, lon).map(|c| vec![texto(c.get("comuna"))]).unwrap_or_default();
    for c in comunas(datos) {
        let nombre = if py::verdadero(c.props.get("comuna")) { texto(c.props.get("comuna")) } else { String::new() };
        let (o, s, e, n) = c.caja;
        if !nombre.is_empty() && !nombres.contains(&nombre) && o <= este && e >= oeste && s <= norte && n >= sur {
            nombres.push(nombre);
        }
    }
    nombres
}

// ---------- manzanas del Censo ----------

fn sumas_de(censo: &str) -> &'static [(&'static str, &'static str)] {
    if censo == "2017" { &SUMAS_2017 } else { &SUMAS }
}

fn ruta_cache(lat: f64, lon: f64, radio_m: i64, censo: &str) -> PathBuf {
    let carpeta = if censo == "2024" { externo::cache().join("manzanas") } else { externo::cache().join("manzanas").join(censo) };
    carpeta.join(format!("{lat:.4}_{lon:.4}_{radio_m}.json"))
}

/// `_numero()`: un entero no negativo, o None
fn numero(v: Option<&Value>) -> Value {
    match v.and_then(Num::de) {
        Some(Num::Entero(i)) if i >= 0 => Value::from(i),
        Some(Num::Decimal(x)) if x >= 0.0 => Value::from(x.trunc() as i64),
        _ => Value::Null,
    }
}

async fn pedir_manzanas(lat: f64, lon: f64, radio_m: i64, censo: &str) -> Result<Vec<Value>, String> {
    let (servicio, campo_comuna) = if censo == "2017" { (INE_MANZANAS_2017, "COMUNA") } else { (INE_MANZANAS, "NOM_COMUNA") };
    let sumas = sumas_de(censo);
    let plano = Plano::new(lat, lon);
    let (oeste, sur, este, norte) = plano.caja(radio_m as f64);
    let campos: Vec<&str> = ["MANZENT", campo_comuna].into_iter().chain(sumas.iter().map(|(_, c)| *c)).collect();
    let mut filas: Vec<Value> = Vec::new();
    for pagina in 0..8 {
        let params = [
            ("geometry", format!("{},{},{},{}", py::repr(oeste), py::repr(sur), py::repr(este), py::repr(norte))),
            ("geometryType", "esriGeometryEnvelope".into()), ("inSR", "4326".into()), ("outSR", "4326".into()),
            ("spatialRel", "esriSpatialRelIntersects".into()), ("returnGeometry", "true".into()),
            ("geometryPrecision", "6".into()), ("outFields", campos.join(",")), ("orderByFields", "MANZENT".into()),
            ("resultOffset", (pagina * PAGINA).to_string()), ("resultRecordCount", PAGINA.to_string()), ("f", "json".into()),
        ];
        let datos = externo::get_json("ine", &format!("{servicio}/query"), &params, 25).await?;
        let tanda = datos.get("features").and_then(Value::as_array).cloned().unwrap_or_default();
        let vacia = tanda.is_empty();
        filas.extend(tanda);
        if !py::verdadero(datos.get("exceededTransferLimit")) || vacia {
            break;
        }
    }
    let mut salida = Vec::new();
    for f in filas {
        let a = f.get("attributes").cloned().map(objeto).unwrap_or_default();
        let anillos: Vec<Vec<Punto>> = f
            .get("geometry").and_then(|g| g.get("rings")).and_then(Value::as_array).into_iter().flatten()
            .filter_map(Value::as_array)
            .filter(|r| r.len() >= 4)
            .map(|r| r.iter().filter_map(punto).collect())
            .collect();
        if anillos.is_empty() {
            continue;
        }
        // el anillo de mayor área (el primero entre iguales, como max() de Python)
        let mut mayor = &anillos[0];
        let mut area_mayor = geo::area_anillo(&mayor.iter().map(|&(x, y)| plano.a_metros(x, y)).collect::<Vec<_>>()).abs();
        for r in &anillos[1..] {
            let a = geo::area_anillo(&r.iter().map(|&(x, y)| plano.a_metros(x, y)).collect::<Vec<_>>()).abs();
            if a > area_mayor {
                mayor = r;
                area_mayor = a;
            }
        }
        let (cx, cy) = geo::centro(&mayor.iter().map(|&(x, y)| plano.a_metros(x, y)).collect::<Vec<_>>());
        let (clon, clat) = plano.a_grados(cx, cy);
        let mut m = Map::new();
        m.insert("id".into(), (if py::verdadero(a.get("MANZENT")) { texto(a.get("MANZENT")) } else { String::new() }).into());
        m.insert("comuna".into(), (if py::verdadero(a.get(campo_comuna)) { texto(a.get(campo_comuna)) } else { String::new() }).into());
        m.insert("centro".into(), json!([py::decimal(py::redondear(clon, 6)), py::decimal(py::redondear(clat, 6))]));
        m.insert("anillos".into(), json!(anillos.iter().map(|r| r.iter().map(|&(x, y)| json!([x, y])).collect::<Vec<_>>()).collect::<Vec<_>>()));
        for (clave, campo) in sumas {
            m.insert((*clave).into(), numero(a.get(*campo)));
        }
        salida.push(Value::Object(m));
    }
    Ok(salida)
}

fn centro_de(m: &Value) -> (f64, f64) {
    let c = m.get("centro");
    let x = |i: usize| c.and_then(|c| c.get(i)).and_then(Value::as_f64).unwrap_or(f64::NAN);
    (x(0), x(1))
}

/// Manzanas del Censo 2024 (o 2017) cuyo centro cae dentro del radio.
pub async fn manzanas(lat: f64, lon: f64, radio_m: i64, censo: &str) -> Result<Vec<Value>, SinServicio> {
    let ruta = ruta_cache(lat, lon, radio_m, censo);
    let todas = match externo::leer_cache(&ruta, None).and_then(|v| v.as_array().cloned()) {
        Some(t) => t,
        None => {
            // centro redondeado como el nombre del archivo, y 20 m de margen: sirve a cualquier punto de esa celda
            let t = pedir_manzanas(py::redondear(lat, 4), py::redondear(lon, 4), radio_m + 20, censo)
                .await
                .map_err(|e| SinServicio(externo::corto(&e, 200)))?;
            externo::guardar_cache(&ruta, &Value::Array(t.clone()));
            t
        }
    };
    Ok(todas
        .into_iter()
        .filter(|m| {
            let (x, y) = centro_de(m);
            geo::distancia_m(lat, lon, y, x) <= radio_m as f64
        })
        .collect())
}

/// Suma de cada variable sobre las manzanas (una sin dato suma cero).
pub fn sumar(lista: &[Value], claves: &[(&str, &str)]) -> Map<String, Value> {
    let mut t = Map::new();
    for (clave, _) in claves {
        let s = py::sumar(lista.iter().map(|m| m.get(*clave).and_then(Num::de).unwrap_or(Num::Entero(0))));
        t.insert((*clave).into(), match s { Num::Entero(i) => Value::from(i), Num::Decimal(x) => py::decimal(x) });
    }
    t
}

pub fn n(t: &Map<String, Value>, k: &str) -> f64 {
    t.get(k).and_then(Value::as_f64).unwrap_or(0.0)
}

fn cambio(antes: f64, ahora: f64) -> String {
    if antes == 0.0 {
        return if ahora != 0.0 { "nuevo".into() } else { "sin cambio".into() };
    }
    let pct = 100.0 * (ahora - antes) / antes;
    let txt = miles(pct, if pct.abs() >= 10.0 { 0 } else { 1 });
    format!("{}{} %", if pct > 0.0 { "+" } else { "" }, txt.strip_suffix(",0").unwrap_or(&txt))
}

/// Cuánto cambió la gente del radio entre el Censo 2017 y el de 2024.
async fn cambio_censos(lat: f64, lon: f64, radio_m: i64, ahora: Option<&Map<String, Value>>) -> Option<Value> {
    let ahora = ahora.filter(|a| !a.is_empty())?;
    let antes = match manzanas(lat, lon, radio_m, "2017").await {
        Ok(l) => sumar(&l, &SUMAS_2017),
        Err(_) => {
            return Some(dato("censos", "Cambio desde el Censo 2017", "Sin dato ahora",
                "El servicio de manzanas del Censo 2017 no respondió. Prueba de nuevo en un rato.", "sin_dato", Some(&ine_2017()), ""));
        }
    };
    let (p0, p1) = (n(&antes, "personas"), n(ahora, "personas"));
    if p0 == 0.0 && p1 == 0.0 {
        return None;
    }
    let (v0, v1) = (n(&antes, "viviendas"), n(ahora, "viviendas"));
    let detalle = if p0 == 0.0 {
        format!("En 2017 no había manzanas con gente a menos de {}; en 2024 viven {} personas en {} viviendas.",
                distancia(radio_m as f64), miles(p1, 0), miles(v1, 0))
    } else {
        let mut d = format!("Personas: {} en 2017 y {} en 2024 ({}). Viviendas: {} y {} ({}).",
                            miles(p0, 0), miles(p1, 0), cambio(p0, p1), miles(v0, 0), miles(v1, 0), cambio(v0, v1));
        let (d0, d1) = (n(&antes, "deptos"), n(ahora, "deptos"));
        if d0 != 0.0 || d1 != 0.0 {
            d += &format!(" Departamentos: {} y {}.", miles(d0, 0), miles(d1, 0));
        }
        d
    };
    let valor = if p0 != 0.0 { format!("{} personas", cambio(p0, p1)) } else { "Barrio nuevo".into() };
    Some(dato("censos", "Cambio desde el Censo 2017", &valor, &detalle, "oficial", Some(&ine_2017()),
        "Cada censo suma sus manzanas urbanas con centro dentro del radio; las manzanas cambian de forma entre un censo y otro, por eso se compara el área y no manzana por manzana."))
}

pub struct Poblacion {
    pub certeza: &'static str,
    pub totales: Option<Map<String, Value>>,
    pub manzanas: Vec<Value>,
    pub motivo: String,
    pub datos: Vec<Value>,
}

/// La gente que vive dentro del radio: totales, datos para mostrar y las manzanas para pintar.
async fn poblacion(lat: f64, lon: f64, radio_m: i64) -> Poblacion {
    let lista = match manzanas(lat, lon, radio_m, "2024").await {
        Ok(l) => l,
        Err(SinServicio(motivo)) => {
            return Poblacion { certeza: "sin_dato", totales: None, manzanas: vec![], motivo,
                datos: vec![dato("poblacion", "Personas que viven aquí", "Sin dato ahora",
                    "El servicio de manzanas del Censo 2024 no respondió. Prueba de nuevo en un rato.", "sin_dato", Some(&ine()), "")] };
        }
    };
    let t = sumar(&lista, &SUMAS);
    let con_dato = lista.iter().filter(|m| m.get("personas").is_some_and(|v| !v.is_null())).count();
    if con_dato == 0 || n(&t, "personas") == 0.0 {
        let detalle = format!("El Censo 2024 no registra personas en las manzanas a menos de {} de este punto (zona sin viviendas, rural o sin manzanas).", distancia(radio_m as f64));
        return Poblacion { certeza: "oficial", totales: Some(t), manzanas: lista, motivo: String::new(),
            datos: vec![dato("poblacion", "Personas que viven aquí", "0", &detalle, "oficial", Some(&ine()), "")] };
    }
    let por_hogar = if n(&t, "hogares") != 0.0 { py::decimal(n(&t, "personas") / n(&t, "hogares")) } else { Value::Null };
    let escolares = n(&t, "escolares_6_13") + n(&t, "escolares_14_17");
    let mut datos = vec![
        dato("poblacion", "Personas que viven aquí", &miles(n(&t, "personas"), 0),
             &format!("en {} viviendas y {} hogares, sumando las {} manzanas con centro a menos de {}",
                      miles(n(&t, "viviendas"), 0), miles(n(&t, "hogares"), 0), miles(con_dato as f64, 0), distancia(radio_m as f64)),
             "oficial", Some(&ine()), ""),
        dato("edades", "Niños, escolares y personas mayores",
             &format!("{} · {} · {}", miles(n(&t, "ninos_0_5"), 0), miles(escolares, 0), miles(n(&t, "mayores_60"), 0)),
             "de 0 a 5 años · de 6 a 17 años · de 60 años o más", "oficial", Some(&ine()), ""),
    ];
    if n(&t, "viviendas") != 0.0 {
        datos.push(dato("viviendas", "Departamentos entre las viviendas",
            &format!("{} %", miles(100.0 * n(&t, "deptos") / n(&t, "viviendas"), 0)),
            &format!("{} departamentos y {} casas", miles(n(&t, "deptos"), 0), miles(n(&t, "casas"), 0)), "oficial", Some(&ine()), ""));
    }
    let viajan: f64 = TRASLADOS.iter().map(|(k, _)| n(&t, k)).sum();
    if viajan != 0.0 {
        let mut orden = TRASLADOS.to_vec();
        orden.sort_by(|a, b| n(&t, b.0).partial_cmp(&n(&t, a.0)).unwrap_or(std::cmp::Ordering::Equal));
        let valor = orden.iter().filter(|(k, _)| n(&t, k) != 0.0)
            .map(|(k, nombre)| format!("{} % {nombre}", miles(100.0 * n(&t, k) / viajan, 0))).collect::<Vec<_>>().join(" · ");
        datos.push(dato("traslados", "Cómo van a trabajar", &valor,
            &format!("de las {} personas ocupadas que declararon cómo se trasladan", miles(viajan, 0)), "oficial", Some(&ine()), ""));
    }
    let mut totales = t;
    totales.insert("personas_por_hogar".into(), por_hogar);
    Poblacion { certeza: "oficial", totales: Some(totales), manzanas: lista, motivo: String::new(), datos }
}

// ---------- lo precargado alrededor del punto ----------

/// Lo ya leído de data/lentes/, como el `lru_cache(maxsize=512)` de `herramientas._leer()` en Python. Sin esto, cada
/// «Tu cuadra» del Gran Santiago leía y procesaba ~40 archivos (varios MB) de sus 8 comunas cercanas: 67 ms contra 17 ms
/// de Python en el benchmark del 12-dic-2026. El tope va en MB de archivo (LENTES_CACHE_MB, 40 por omisión) porque el
/// contenedor tiene 256 MB; al pasarlo sale el que se usó hace más tiempo.
struct Leidos {
    mapa: HashMap<PathBuf, (Option<Arc<Value>>, usize, u64)>, // valor, bytes del archivo, último uso
    bytes: usize,
    turno: u64,
}
static LEIDOS: OnceLock<Mutex<Leidos>> = OnceLock::new();

fn tope_leidos() -> usize {
    std::env::var("LENTES_CACHE_MB").ok().and_then(|v| v.trim().parse::<usize>().ok()).unwrap_or(40) * 1_000_000
}

/// `herramientas._leer()`: un JSON de data/lentes/<slug>/, o None
pub fn leer_lente(datos: &Path, slug: &str, archivo: &str) -> Option<Arc<Value>> {
    let ruta = datos.join("lentes").join(slug).join(archivo);
    let leidos = LEIDOS.get_or_init(|| Mutex::new(Leidos { mapa: HashMap::new(), bytes: 0, turno: 0 }));
    {
        let mut c = leidos.lock().unwrap_or_else(|e| e.into_inner());
        c.turno += 1;
        let turno = c.turno;
        if let Some(e) = c.mapa.get_mut(&ruta) {
            e.2 = turno;
            return e.0.clone();
        }
    }
    let bytes = std::fs::read(&ruta).ok();
    let largo = bytes.as_ref().map_or(0, Vec::len);
    let valor = bytes.and_then(|b| serde_json::from_slice::<Value>(&b).ok()).map(Arc::new);
    let tope = tope_leidos();
    if largo <= tope {
        let mut c = leidos.lock().unwrap_or_else(|e| e.into_inner());
        while c.bytes + largo > tope {
            let Some(viejo) = c.mapa.iter().filter(|(_, e)| e.1 > 0).min_by_key(|(_, e)| e.2).map(|(k, _)| k.clone()) else { break };
            if let Some(e) = c.mapa.remove(&viejo) {
                c.bytes -= e.1;
            }
        }
        c.bytes += largo;
        let turno = c.turno;
        c.mapa.insert(ruta, (valor.clone(), largo, turno));
    }
    valor
}

fn features(v: Option<&Value>) -> &[Value] {
    v.and_then(|v| v.get("features")).and_then(Value::as_array).map(Vec::as_slice).unwrap_or(&[])
}

/// `cuadra._precargas()`: las comunas con datos precargados (las que tienen carpeta en data/lentes/)
pub fn precargas(datos: &Path, nombres: &[String]) -> Vec<String> {
    let mut vistos = HashSet::new();
    nombres
        .iter()
        .map(|n| py::slug(n))
        .filter(|s| vistos.insert(s.clone()))
        .filter(|s| datos.join("lentes").join(s).is_dir())
        .collect()
}

/// «15/06/1993» o «18-06-2019» ▶ «1993-06-15»; lo demás, sus primeros 10 caracteres.
fn iso(t: &Value) -> String {
    let t = if py::verdadero(Some(t)) { py::texto_de(t) } else { String::new() };
    let t = t.trim();
    let partes: Vec<&str> = t.split(['/', '-']).collect();
    if partes.len() == 3
        && (1..=2).contains(&partes[0].len()) && (1..=2).contains(&partes[1].len()) && partes[2].len() == 4
        && partes.iter().all(|p| p.chars().all(|c| c.is_ascii_digit()))
    {
        let (d, m): (i64, i64) = (partes[0].parse().unwrap_or(0), partes[1].parse().unwrap_or(0));
        return format!("{}-{m:02}-{d:02}", partes[2]);
    }
    t.chars().take(10).collect()
}

fn sancionado(sancionatorios: Option<&Value>) -> bool {
    sancionatorios.and_then(Value::as_array).into_iter().flatten().any(|s| {
        let estado = s.get("estado").filter(|v| py::verdadero(Some(v))).map(py::texto_de).unwrap_or_default();
        estado.to_lowercase().contains("sanci") || s.get("multa_uta").and_then(Value::as_f64).unwrap_or(0.0) > 0.0
    })
}

/// `herramientas._proyecto()`, solo con lo que usa «Tu cuadra».
fn proyecto(f: &Value, slug: &str, fecha: &str) -> Option<Map<String, Value>> {
    let _ = (slug, fecha);
    let p = f.get("properties").cloned().map(objeto).unwrap_or_default();
    let tipo = p.get("tipo").cloned().unwrap_or(Value::Null);
    let seia = tipo.as_str() == Some("proyecto_seia");
    let estado = if sancionado(p.get("sancionatorios")) {
        "sancionado".to_string()
    } else if seia {
        let e = if py::verdadero(p.get("estado")) { texto(p.get("estado")).to_lowercase() } else { String::new() };
        match e.as_str() {
            "aprobado" => "aprobado".into(),
            "en calificacion" | "en calificación" => "en_tramite".into(),
            _ => return None,
        }
    } else {
        "fiscalizado".into()
    };
    let (fuente, url_base) = if seia {
        ("SEIA · buscador de proyectos", "https://seia.sea.gob.cl/busqueda/buscarProyecto.php")
    } else {
        ("SMA · SNIFA datos abiertos", "https://snifa.sma.gob.cl/DatosAbiertos")
    };
    let o = |k: &str, defecto: Value| p.get(k).filter(|v| py::verdadero(Some(v))).cloned().unwrap_or(defecto);
    let mut m = Map::new();
    m.insert("id".into(), format!("{}:{}", if seia { "seia" } else { "sma" }, texto(p.get("id").or(Some(&Value::Null)))).into());
    m.insert("tipo".into(), tipo);
    m.insert("nombre".into(), p.get("nombre").cloned().unwrap_or(Value::Null));
    m.insert("titular".into(), o("titular", "".into()));
    m.insert("estado".into(), estado.into());
    m.insert("fecha".into(), iso(p.get("fecha_presentacion").unwrap_or(&Value::Null)).into());
    m.insert("url".into(), o("link", url_base.into()));
    m.insert("lat".into(), p.get("lat").cloned().unwrap_or(Value::Null));
    m.insert("lon".into(), p.get("lon").cloned().unwrap_or(Value::Null));
    m.insert("certeza".into(), o("certeza_ubicacion", o("certeza", "≈".into())));
    m.insert("tipologia".into(), o("tipologia_descripcion", o("subcategoria", "".into())));
    m.insert("procedimientos".into(), p.get("sancionatorios").and_then(Value::as_array).map(Vec::len).unwrap_or(0).into());
    m.insert("multa_uta".into(), o("multa_total_uta", 0.into()));
    m.insert("fuente".into(), fuente.into());
    Some(m)
}

/// Proyectos del SEIA e instalaciones de la SMA con coordenadas propias (✔) dentro del radio.
fn proyectos(datos: &Path, lat: f64, lon: f64, radio_m: i64, slugs: &[String]) -> Map<String, Value> {
    let mut vistos: Vec<Map<String, Value>> = Vec::new();
    let mut ids: HashSet<String> = HashSet::new();
    let mut fecha = String::new();
    for slug in slugs {
        let precarga = leer_lente(datos, slug, "resumen.json").filter(|v| py::verdadero(Some(v.as_ref()))).map(|v| (*v).clone()).unwrap_or_else(|| json!({}));
        let generado = precarga.get("generado").filter(|v| py::verdadero(Some(v))).map(py::texto_de).unwrap_or_default();
        if fecha.is_empty() {
            fecha = generado.clone();
        }
        let lista = leer_lente(datos, slug, "proyectos.geojson");
        for f in features(lista.as_deref()) {
            let Some(p) = proyecto(&f, slug, &generado) else { continue };
            let id = texto(p.get("id"));
            if p.get("certeza").and_then(Value::as_str) != Some("✔") || p.get("lat").is_none_or(Value::is_null) || ids.contains(&id) {
                continue;
            }
            let (plat, plon) = (p.get("lat").and_then(Value::as_f64).unwrap_or(f64::NAN), p.get("lon").and_then(Value::as_f64).unwrap_or(f64::NAN));
            let d = geo::distancia_m(lat, lon, plat, plon);
            if d <= radio_m as f64 {
                let mut fila = Map::new();
                for k in ["id", "nombre", "titular", "estado", "fecha", "url", "lat", "lon", "fuente", "tipologia", "procedimientos", "tipo", "multa_uta"] {
                    fila.insert(k.into(), p.get(k).cloned().unwrap_or(Value::Null));
                }
                fila.insert("distancia_m".into(), py::redondear_entero(d).into());
                ids.insert(id);
                vistos.push(fila);
            }
        }
    }
    vistos.sort_by_key(|p| p.get("distancia_m").and_then(Value::as_i64).unwrap_or(0));
    let mut por_estado = Map::new();
    for (e, _) in ESTADOS {
        por_estado.insert(e.into(), vistos.iter().filter(|p| p.get("estado").and_then(Value::as_str) == Some(e)).count().into());
    }
    let anios: Vec<String> = vistos.iter().map(|p| {
        let f = p.get("fecha").filter(|v| py::verdadero(Some(v))).map(py::texto_de).unwrap_or_default();
        f.chars().take(4).collect()
    }).collect();
    let es_anio = |a: &str| !a.is_empty() && a.chars().all(|c| c.is_ascii_digit());
    let mut unicos: Vec<&String> = anios.iter().collect::<HashSet<_>>().into_iter().collect();
    unicos.sort();
    let mut por_anio = Map::new();
    for a in unicos.into_iter().filter(|a| es_anio(a)) {
        por_anio.insert(a.clone(), anios.iter().filter(|x| *x == a).count().into());
    }
    let sin_fecha = anios.iter().filter(|a| a.is_empty()).count() + anios.iter().filter(|a| !a.is_empty() && !es_anio(a)).count();
    let mut m = Map::new();
    m.insert("total".into(), vistos.len().into());
    m.insert("por_estado".into(), Value::Object(por_estado));
    m.insert("por_anio".into(), Value::Object(por_anio));
    m.insert("sin_fecha".into(), sin_fecha.into());
    m.insert("lista".into(), Value::Array(vistos.into_iter().take(12).map(Value::Object).collect()));
    m.insert("fecha".into(), fecha.into());
    m
}

/// Cuántos proyectos del radio ingresaron cada año.
fn dato_por_anio(obras: &Map<String, Value>, radio_m: i64) -> Option<Value> {
    let por_anio = obras.get("por_anio").and_then(Value::as_object).filter(|m| !m.is_empty())?;
    let hoy = chrono::Utc::now().year() as i64;
    let anio = |a: &str| a.parse::<i64>().unwrap_or(0);
    let cuenta = |v: &Value| v.as_f64().unwrap_or(0.0);
    let minimo = por_anio.keys().min().map(|a| anio(a)).unwrap_or(hoy);
    let desde = minimo.max(hoy - 9);
    let antes: f64 = por_anio.iter().filter(|(a, _)| anio(a) < desde).map(|(_, n)| cuenta(n)).sum();
    let mut partes: Vec<String> = por_anio.iter().filter(|(a, _)| anio(a) >= desde).map(|(a, n)| format!("{a}: {}", miles(cuenta(n), 0))).collect();
    if antes != 0.0 {
        partes.insert(0, format!("antes de {desde}: {}", miles(antes, 0)));
    }
    let recientes: f64 = por_anio.iter().filter(|(a, _)| anio(a) >= hoy - 4).map(|(_, n)| cuenta(n)).sum();
    let sin_fecha = obras.get("sin_fecha").and_then(Value::as_f64).unwrap_or(0.0);
    let fuente = objeto(json!({"fuente": "SEIA y SMA (precarga)", "url": "https://seia.sea.gob.cl/busqueda/buscarProyecto.php",
                               "fecha": obras.get("fecha").filter(|v| py::verdadero(Some(v))).cloned().unwrap_or_else(|| "".into())}));
    let valor = if recientes != 0.0 { format!("{} en los últimos 5 años", miles(recientes, 0)) } else { "Ninguno en los últimos 5 años".into() };
    let detalle = partes.join(" · ") + &(if sin_fecha != 0.0 { format!(" · {} sin fecha", miles(sin_fecha, 0)) } else { String::new() });
    Some(dato("proyectos_por_anio", "Proyectos por año en que ingresaron", &valor, &detalle, "oficial", Some(&fuente),
        &format!("Los mismos proyectos de arriba, a menos de {}: cuándo se presentaron, no cuándo se construyeron.", distancia(radio_m as f64))))
}

/// `cuadra._cercano()`: el punto más cercano (a menos de `maximo`), con su lat y lon.
/// Recorre sin copiar: solo el ganador se copia al final (antes se copiaban las propiedades de cada establecimiento de
/// las 8 comunas cercanas, una vez por cada tipo que se busca).
fn cercano(feats: &[&Value], lat: f64, lon: f64, filtro: &dyn Fn(&Map<String, Value>) -> bool, maximo: f64) -> Option<(f64, Map<String, Value>)> {
    let vacio = Map::new();
    let mut mejor: Option<(f64, &Map<String, Value>, Value, Value)> = None;
    for f in feats {
        let g = f.get("geometry");
        let p = f.get("properties").and_then(Value::as_object).unwrap_or(&vacio);
        if g.and_then(|g| g.get("type")).and_then(Value::as_str) != Some("Point") || !filtro(p) {
            continue;
        }
        let c = g.and_then(|g| g.get("coordinates"));
        let (x, y) = (c.and_then(|c| c.get(0)).cloned().unwrap_or(Value::Null), c.and_then(|c| c.get(1)).cloned().unwrap_or(Value::Null));
        let d = geo::distancia_m(lat, lon, y.as_f64().unwrap_or(f64::NAN), x.as_f64().unwrap_or(f64::NAN));
        if d <= maximo && mejor.as_ref().is_none_or(|m| d < m.0) {
            mejor = Some((d, p, y, x));
        }
    }
    mejor.map(|(d, p, y, x)| {
        let mut con = p.clone();
        con.insert("lat".into(), y);
        con.insert("lon".into(), x);
        (d, con)
    })
}

fn o_texto(p: &Map<String, Value>, k: &str) -> String {
    if py::verdadero(p.get(k)) { texto(p.get(k)) } else { String::new() }
}

pub struct Entorno {
    pub datos: Vec<Value>,
    pub puntos: Vec<Value>,
    pub verde_m2: Option<Num>,
}

/// Salud, Carabineros y plazas alrededor del punto, de lo precargado en la comuna y sus vecinas.
pub fn servicios(datos_dir: &Path, lat: f64, lon: f64, radio_m: i64, slugs: &[String], personas: Option<f64>) -> Entorno {
    let mut datos = Vec::new();
    let mut puntos = Vec::new();
    // Lo leído queda en la caché (Arc): aquí solo se toman referencias, sin copiar cada establecimiento y cada plaza.
    let (mut lotes_salud, mut lotes_comisarias, mut lotes_verdes) = (Vec::new(), Vec::new(), Vec::new());
    let (mut fuente_salud, mut fuente_verdes): (Option<Map<String, Value>>, Option<Map<String, Value>>) = (None, None);
    for slug in slugs {
        let s = leer_lente(datos_dir, slug, "salud.geojson").filter(|v| py::verdadero(Some(v.as_ref()))).unwrap_or_else(|| Arc::new(json!({})));
        if fuente_salud.as_ref().is_none_or(|f| f.is_empty()) {
            fuente_salud = s.get("fuente").and_then(Value::as_object).cloned();
        }
        lotes_salud.push(s);
        if let Some(c) = leer_lente(datos_dir, slug, "comisarias.geojson") {
            lotes_comisarias.push(c);
        }
        let v = leer_lente(datos_dir, slug, "areas_verdes.geojson").filter(|v| py::verdadero(Some(v.as_ref()))).unwrap_or_else(|| Arc::new(json!({})));
        if fuente_verdes.as_ref().is_none_or(|f| f.is_empty()) {
            fuente_verdes = v.get("metadata").and_then(Value::as_object).cloned();
        }
        lotes_verdes.push(v);
    }
    let salud: Vec<&Value> = lotes_salud.iter().flat_map(|a| features(Some(a.as_ref()))).collect();
    let comisarias: Vec<&Value> = lotes_comisarias.iter().flat_map(|a| features(Some(a.as_ref()))).collect();
    let sin_propiedades = Map::new();
    let mut verdes: Vec<&Map<String, Value>> = Vec::new();
    let mut indice_verdes: HashMap<String, usize> = HashMap::new();
    {
        for f in lotes_verdes.iter().flat_map(|a| features(Some(a.as_ref()))) {
            let p = f.get("properties").and_then(Value::as_object).unwrap_or(&sin_propiedades);
            if p.get("lat").is_some_and(|x| !x.is_null()) {
                let clave = if py::verdadero(p.get("osm_id")) {
                    texto(p.get("osm_id"))
                } else {
                    format!("{},{}", texto(p.get("lat")), texto(p.get("lon").or(Some(&Value::Null))))
                };
                match indice_verdes.get(&clave) {
                    Some(&i) => verdes[i] = p,
                    None => {
                        indice_verdes.insert(clave, verdes.len());
                        verdes.push(p);
                    }
                }
            }
        }
    }
    let fs = fuente_salud.unwrap_or_default();
    let base_salud = objeto(json!({
        "fuente": fs.get("fuente").filter(|v| py::verdadero(Some(v))).cloned().unwrap_or_else(|| "MINSAL · Establecimientos de salud".into()),
        "url": fs.get("url").cloned().unwrap_or_else(|| "".into()), "fecha": fs.get("fecha").cloned().unwrap_or_else(|| "".into())}));
    let categoria = |p: &Map<String, Value>, c: &str| p.get("categoria").and_then(Value::as_str) == Some(c);
    let filtros: [(&str, &str, Box<dyn Fn(&Map<String, Value>) -> bool>); 3] = [
        ("aps", "Consultorio más cercano", Box::new(move |p| categoria(p, "aps"))),
        ("urgencia", "Urgencia más cercana", Box::new(move |p| categoria(p, "urgencia") || p.get("urgencia") == Some(&Value::Bool(true)))),
        ("hospital", "Hospital más cercano", Box::new(move |p| categoria(p, "hospital"))),
    ];
    for (clave, etiqueta, filtro) in filtros.iter() {
        if let Some((d, p)) = cercano(&salud, lat, lon, filtro.as_ref(), CERCANO_MAX_M) {
            let detalle = format!("{} · {}", texto(p.get("nombre").or(Some(&Value::Null))),
                                  if py::verdadero(p.get("prestador")) { o_texto(&p, "prestador") } else { o_texto(&p, "tipo") });
            datos.push(dato(&format!("salud.{clave}"), etiqueta, &format!("a {}", distancia(d)), detalle.trim_matches([' ', '·']),
                            "oficial", Some(&base_salud), "Distancia en línea recta, no por calle."));
            let nombre = p.get("nombre").filter(|v| py::verdadero(Some(v))).cloned().unwrap_or_else(|| (*etiqueta).into());
            puntos.push(json!({"lat": p["lat"], "lon": p["lon"], "tipo": "salud", "nombre": nombre}));
        } else if !salud.is_empty() {
            let otro = cercano(&salud, lat, lon, &|_| true, CERCANO_MAX_M);
            let detalle = format!("El registro del MINSAL no tiene uno a menos de {}.", distancia(CERCANO_MAX_M))
                + &otro.map(|(d, p)| format!(" El establecimiento de salud más cercano es {}, a {}.", texto(p.get("nombre").or(Some(&Value::Null))), distancia(d))).unwrap_or_default();
            datos.push(dato(&format!("salud.{clave}"), etiqueta, "Ninguno cerca", &detalle, "sin_dato", Some(&base_salud), ""));
        }
    }
    let carabineros = |p: &Map<String, Value>| p.get("institucion").and_then(Value::as_str).is_some_and(|s| s.starts_with("Carabineros"));
    if let Some((d, p)) = cercano(&comisarias, lat, lon, &carabineros, CERCANO_MAX_M) {
        let fuente = objeto(json!({"fuente": p.get("fuente").filter(|v| py::verdadero(Some(v))).cloned().unwrap_or_else(|| "Carabineros de Chile · Cuarteles".into()),
                                   "url": "", "fecha": ""}));
        let unidad = if py::verdadero(p.get("tipo_unidad")) { o_texto(&p, "tipo_unidad") } else { "cuartel".into() };
        datos.push(dato("carabineros", "Cuartel de Carabineros más cercano", &format!("a {}", distancia(d)),
                        &format!("{} ({unidad})", texto(p.get("nombre").or(Some(&Value::Null)))), "aproximado", Some(&fuente),
                        "Distancia en línea recta. Emergencias: 133."));
        let nombre = p.get("nombre").filter(|v| py::verdadero(Some(v))).cloned().unwrap_or_else(|| "Carabineros".into());
        puntos.push(json!({"lat": p["lat"], "lon": p["lon"], "tipo": "comisaria", "nombre": nombre}));
    }
    let f = |p: &Map<String, Value>, k: &str| p.get(k).and_then(py::decimal_de).unwrap_or(f64::NAN);
    let adentro: Vec<&Map<String, Value>> = verdes.iter().copied().filter(|p| geo::distancia_m(lat, lon, f(p, "lat"), f(p, "lon")) <= radio_m as f64).collect();
    let m2 = py::sumar(adentro.iter().map(|p| Num::Decimal(if py::verdadero(p.get("superficie_m2")) { f(p, "superficie_m2") } else { 0.0 })));
    let fv = fuente_verdes.unwrap_or_default();
    let base_verdes = objeto(json!({
        "fuente": fv.get("fuente").filter(|v| py::verdadero(Some(v))).cloned().unwrap_or_else(|| "OpenStreetMap · plazas y parques".into()),
        "url": fv.get("url").cloned().unwrap_or_else(|| "".into()), "fecha": fv.get("fecha").cloned().unwrap_or_else(|| "".into())}));
    if !verdes.is_empty() {
        let por_persona = personas.filter(|p| *p != 0.0).map(|p| m2.f() / p);
        let detalle = format!("en {} plazas o parques con centro a menos de {}", miles(adentro.len() as f64, 0), distancia(radio_m as f64))
            + &por_persona.map(|x| format!(": {} m² por persona que vive aquí", miles(x, 1))).unwrap_or_default();
        datos.push(dato("areas_verdes", "Plazas y parques", &format!("{} m²", miles(m2.f(), 0)), &detalle, "aproximado", Some(&base_verdes),
                        "Lo que está dibujado en OpenStreetMap; puede faltar o sobrar una plaza."));
    }
    Entorno { datos, puntos, verde_m2: if verdes.is_empty() { None } else { Some(m2) } }
}

pub fn num_json(n: Num) -> Value {
    match n {
        Num::Entero(i) => Value::from(i),
        Num::Decimal(x) => py::decimal(x),
    }
}

/// Las manzanas como GeoJSON para el globo: personas, viviendas y lo que se quiera sumar por manzana (`extra`).
pub fn capa_manzanas(lista: &[Value], extra: Option<&Map<String, Value>>) -> Value {
    let mut feats = Vec::new();
    for m in lista {
        let anillos: Vec<Vec<Value>> = m.get("anillos").and_then(Value::as_array).into_iter().flatten()
            .map(|a| a.as_array().cloned().unwrap_or_default()).collect();
        let mut partes: Vec<Vec<Vec<Value>>> = Vec::new();
        for a in anillos {
            let puntos: Vec<Punto> = a.iter().filter_map(punto).collect();
            if geo::area_anillo(&puntos) <= 0.0 || partes.is_empty() {
                partes.push(vec![a]);
            } else if let Some(ultima) = partes.last_mut() {
                ultima.push(a);
            }
        }
        let id = m.get("id").cloned().unwrap_or(Value::Null);
        let mut props = Map::new();
        props.insert("id".into(), id.clone());
        props.insert("personas".into(), m.get("personas").cloned().unwrap_or(Value::Null));
        props.insert("viviendas".into(), m.get("viviendas").cloned().unwrap_or(Value::Null));
        if let Some(e) = extra.and_then(|e| e.get(id.as_str().unwrap_or(""))).and_then(Value::as_object) {
            for (k, v) in e {
                props.insert(k.clone(), v.clone());
            }
        }
        feats.push(json!({"type": "Feature", "geometry": {"type": "MultiPolygon", "coordinates": partes}, "properties": props}));
    }
    json!({"type": "FeatureCollection", "features": feats})
}

/// Todo lo de «Tu cuadra» para un punto y un radio.
pub async fn resumen(datos_dir: &Path, lat: f64, lon: f64, radio_m: i64) -> Value {
    let comuna = comuna_de(datos_dir, lat, lon);
    let slugs = precargas(datos_dir, &comunas_cerca(datos_dir, lat, lon, (radio_m + 2000) as f64));
    // lo que sale a la red, a la vez: el Censo 2024, el de 2017 y el consultorio del punto
    let (gente, consultorio) = tokio::join!(poblacion(lat, lon, radio_m), crate::capacidad::dato_consultorio(lat, lon));
    let personas = gente.totales.as_ref().and_then(|t| t.get("personas")).and_then(Value::as_f64);
    let obras = proyectos(datos_dir, lat, lon, radio_m, &slugs);
    let entorno = servicios(datos_dir, lat, lon, radio_m, &slugs, personas);
    let mut datos = gente.datos.clone();
    if let Some(fila) = cambio_censos(lat, lon, radio_m, gente.totales.as_ref()).await {
        datos.insert(1.min(datos.len()), fila); // justo después de las personas
    }
    let (fila_colegios, _) = crate::capacidad::dato_colegios(datos_dir, lat, lon, crate::capacidad::RADIO_COLEGIOS_M);
    let (fila_consultorio, _) = consultorio;
    if !slugs.is_empty() {
        let partes: Vec<String> = ESTADOS.iter()
            .filter_map(|(e, nombre)| obras["por_estado"].get(*e).and_then(Value::as_f64).filter(|n| *n != 0.0).map(|n| format!("{} {nombre}", miles(n, 0))))
            .collect();
        let fuente = objeto(json!({"fuente": "SEIA y SMA (precarga)", "url": "https://seia.sea.gob.cl/busqueda/buscarProyecto.php", "fecha": obras["fecha"]}));
        let detalle = if partes.is_empty() { format!("ninguno a menos de {}", distancia(radio_m as f64)) } else { partes.join(", ") };
        datos.push(dato("proyectos", "Proyectos con evaluación ambiental", &miles(obras["total"].as_f64().unwrap_or(0.0), 0), &detalle, "oficial", Some(&fuente),
            "Solo los que tienen coordenadas propias. Los que el SEIA ubica en el centro de la comuna no se pueden contar por cuadra."));
        if let Some(f) = dato_por_anio(&obras, radio_m) {
            datos.push(f);
        }
        datos.extend(entorno.datos.iter().cloned());
        // el consultorio del territorio va junto al más cercano; los colegios, al final de los servicios
        if let Some(f) = fila_consultorio {
            let lugar = datos.iter().position(|d| d["clave"] == "salud.aps").unwrap_or(datos.len().saturating_sub(1));
            datos.insert(lugar + 1, f);
        }
        if let Some(f) = fila_colegios {
            datos.push(f);
        }
    } else {
        datos.push(dato("proyectos", "Proyectos y servicios", "Sin dato", "Este punto queda fuera de las comunas que tenemos cargadas.", "sin_dato", None, ""));
        datos.extend([fila_consultorio, fila_colegios].into_iter().flatten());
    }
    let mut salida = Map::new();
    salida.insert("punto".into(), json!({"lat": lat, "lon": lon}));
    salida.insert("radio_m".into(), radio_m.into());
    salida.insert("comuna".into(), comuna.map(Value::Object).unwrap_or(Value::Null));
    salida.insert("precargas".into(), json!(slugs));
    salida.insert("poblacion".into(), json!({"certeza": gente.certeza, "totales": gente.totales, "motivo": gente.motivo}));
    salida.insert("datos".into(), Value::Array(datos));
    salida.insert("proyectos".into(), Value::Object(obras));
    salida.insert("puntos".into(), Value::Array(entorno.puntos));
    salida.insert("verde_m2".into(), entorno.verde_m2.map(num_json).unwrap_or(Value::Null));
    salida.insert("manzanas".into(), capa_manzanas(&gente.manzanas, None));
    salida.insert("aviso".into(), "Cifras de las manzanas con centro dentro del radio. El INE las publica agregadas y con resguardo del secreto estadístico: en manzanas con muy poca gente algunos valores vienen ocultos.".into());
    Value::Object(salida)
}
