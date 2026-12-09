//! Comunas comparadas (hif/zona/comunas.py) y cómo se calcula el índice (hif/zona/metodo.py):
//!
//!   GET /api/comunas?comuna=Mejillones  (o ?region=02 | ?region=todas) → las comunas sobre sus límites, para el globo
//!   GET /api/indice/metodo?comuna=Calbuco → cada paso del índice, su validación con el ICVU y el ejemplo (/indice)
//!
//! Leen solo lo precargado y versionado en data/comunas/ (indice.json, icvu.json, precios.json, contornos.json y
//! limites/), una vez: no cambian mientras corre la API. Sin red.

use std::collections::HashMap;
use std::path::Path;

use axum::extract::{Query, State};
use axum::response::Response;
use serde_json::{json, Map, Value};

use crate::precios::Precios;
use crate::py::{self, Num};
use crate::{respuesta_json, Estado};

/// (id, nombre, dimensión, sentido, equivalente en el ICVU) — hif/zona/indice.py
pub const INDICADORES: [(&str, &str, &str, f64, &str); 10] = [
    ("alcantarillado", "Viviendas con alcantarillado (%)", "servicios_basicos", 1.0, "SM 06 · Servicios sanitarios (SISS)"),
    ("agua_red", "Viviendas con agua de la red pública (%)", "servicios_basicos", 1.0, ""),
    ("internet_fija", "Hogares con internet fija (%)", "conectividad", 1.0, ""),
    ("delitos", "Casos policiales por 100 mil habitantes", "seguridad", -1.0, "VE 04 · Seguridad (denuncias DMCS)"),
    ("violentos", "Delitos violentos por 100 mil habitantes", "seguridad", -1.0, "SC 05 · Violencia"),
    ("mp25", "MP2,5 declarado por industrias de la comuna (t/año por 10 mil hab.)", "medio_ambiente", -1.0, "SM 04 · Emisiones (RETC)"),
    ("lena", "Hogares que se calefaccionan con leña (%)", "medio_ambiente", -1.0, ""),
    ("areas_verdes", "Áreas verdes con mantenimiento (m² por habitante)", "medio_ambiente", 1.0, "VE 06 · Acceso a áreas verdes (SINIM)"),
    ("salud_aps", "Centros de atención primaria y urgencia por 10 mil hab.", "servicios", 1.0, "SM 01 · Cobertura de salud primaria (aprox.)"),
    ("colegios", "Matrícula escolar por cada 100 niños y jóvenes de 5 a 17 años", "servicios", 1.0, "SC 01 · Acceso a educación (aprox.)"),
];
pub const DIMENSIONES: [(&str, &str); 5] = [
    ("servicios_basicos", "Servicios básicos"),
    ("seguridad", "Seguridad"),
    ("medio_ambiente", "Medio ambiente"),
    ("servicios", "Salud y educación cercanas"),
    ("conectividad", "Conectividad digital"),
];
const NIVELES_ICVU: [(&str, f64); 4] = [("Bajo", 1.0), ("Medio bajo", 2.0), ("Medio alto", 3.0), ("Alto", 4.0)];

fn unidad(ind: &str) -> &'static str {
    match ind {
        "alcantarillado" | "agua_red" | "internet_fija" | "lena" => "%",
        "delitos" | "violentos" => "por 100 mil hab.",
        "mp25" => "t/año por 10 mil hab.",
        "areas_verdes" => "m²/hab.",
        "salud_aps" => "por 10 mil hab.",
        "colegios" => "por cada 100 de 5 a 17 años",
        _ => "",
    }
}

fn fuente_de(ind: &str) -> &'static str {
    match ind {
        "alcantarillado" | "agua_red" | "internet_fija" | "lena" => "censo2024_comunas",
        "delitos" | "violentos" => "delitos_comunas",
        "mp25" => "emisiones_retc",
        "areas_verdes" => "areas_verdes_comunas",
        "salud_aps" => "salud",
        "colegios" => "escuelas",
        _ => "",
    }
}

const ADVERTENCIA_COLEGIOS: &str = "Cupos ocupados en los colegios de la comuna, no edificios. Puede pasar de 100: incluye párvulos y adultos de esos colegios y alumnos que viven en otra comuna. La población de 5 a 17 años se estima con los grupos de 5 años del Censo 2024.";
const ADVERTENCIA_DELITOS: &str = "Casos policiales: denuncias y detenciones en flagrancia. Lo que no se denuncia no aparece, así que una tasa más baja no prueba que haya menos delitos.";

fn advertencia(ind: &str) -> &'static str {
    match ind {
        "delitos" | "violentos" => ADVERTENCIA_DELITOS,
        "colegios" => ADVERTENCIA_COLEGIOS,
        _ => "",
    }
}

/// Todo lo de data/comunas/, leído una vez.
#[derive(Default)]
pub struct Comunas {
    indice: Map<String, Value>,
    icvu: Map<String, Value>,
    contornos: Map<String, Value>,
    limites: HashMap<String, Vec<Value>>,
    precios: Precios,
    /// Percentil nacional del puntaje y de cada dimensión, por CUT (para pintar)
    rangos: HashMap<String, Map<String, Value>>,
}

fn leer(ruta: &Path) -> Value {
    std::fs::read(ruta).ok().and_then(|b| serde_json::from_slice(&b).ok()).unwrap_or(Value::Null)
}

fn objeto(v: Value) -> Map<String, Value> {
    match v {
        Value::Object(m) => m,
        _ => Map::new(),
    }
}

fn texto(v: Option<&Value>) -> &str {
    v.and_then(Value::as_str).unwrap_or("")
}

impl Comunas {
    pub fn cargar(datos: &Path) -> Comunas {
        let carpeta = datos.join("comunas");
        let indice = objeto(leer(&carpeta.join("indice.json")));
        let icvu = objeto(leer(&carpeta.join("icvu.json")));
        let contornos = objeto(leer(&carpeta.join("contornos.json")))
            .remove("regiones")
            .map(objeto)
            .unwrap_or_default();
        let mut limites = HashMap::new();
        if let Ok(lista) = std::fs::read_dir(carpeta.join("limites")) {
            for a in lista.flatten() {
                let ruta = a.path();
                if ruta.extension().is_some_and(|x| x == "geojson") {
                    if let (Some(codigo), Value::Object(mut g)) =
                        (ruta.file_stem().and_then(|s| s.to_str()).map(String::from), leer(&ruta))
                    {
                        if let Some(Value::Array(f)) = g.remove("features") {
                            limites.insert(codigo, f);
                        }
                    }
                }
            }
        }
        let comunas = indice.get("comunas").and_then(Value::as_object);
        let puntajes: Vec<(String, f64)> = comunas
            .map(|c| {
                c.iter()
                    .filter_map(|(cut, d)| d.get("puntaje").and_then(Value::as_f64).map(|p| (cut.clone(), p)))
                    .collect()
            })
            .unwrap_or_default();
        let precios = Precios::armar(leer(&carpeta.join("precios.json")), &puntajes);

        // _rangos(): percentil del puntaje total y de cada dimensión
        let mut rangos: HashMap<String, Map<String, Value>> = HashMap::new();
        if let Some(comunas) = comunas {
            for cut in comunas.keys() {
                rangos.insert(cut.clone(), Map::new());
            }
            let claves = DIMENSIONES.iter().map(|(d, _)| *d).chain(["puntaje"]);
            for clave in claves {
                let serie: Vec<(String, f64)> = comunas
                    .iter()
                    .filter_map(|(cut, d)| {
                        let v = if clave == "puntaje" { d.get("puntaje") } else { d.get("dimensiones").and_then(|x| x.get(clave)) };
                        v.and_then(Value::as_f64).map(|v| (cut.clone(), v))
                    })
                    .collect();
                for (cut, p) in py::percentiles(&serie, 1.0) {
                    if let Some(m) = rangos.get_mut(&cut) {
                        m.insert(clave.into(), py::decimal(p));
                    }
                }
            }
        }
        Comunas { indice, icvu, contornos, limites, precios, rangos }
    }

    fn comunas(&self) -> Option<&Map<String, Value>> {
        self.indice.get("comunas").and_then(Value::as_object).filter(|c| !c.is_empty())
    }

    fn indice_campo(&self, k: &str) -> Value {
        self.indice.get(k).cloned().unwrap_or_else(|| Value::String(String::new()))
    }

    /// Las regiones con límites precargados, de norte a sur por código: [(cut_reg, region)]
    fn regiones(&self) -> Vec<(String, String)> {
        let mut vistas: Vec<(String, String)> = Vec::new();
        for c in self.comunas().into_iter().flat_map(|c| c.values()) {
            let cut_reg = texto(c.get("cut_reg"));
            if !cut_reg.is_empty() && !vistas.iter().any(|(k, _)| k == cut_reg) {
                vistas.push((cut_reg.to_string(), texto(c.get("region")).to_string()));
            }
        }
        vistas.sort_by(|a, b| a.0.cmp(&b.0));
        vistas
    }

    fn region_de(&self, comuna: &str) -> String {
        let k = py::clave(comuna);
        self.comunas()
            .into_iter()
            .flat_map(|c| c.values())
            .find(|c| !texto(c.get("cut_reg")).is_empty() && py::clave(texto(c.get("comuna"))) == k)
            .map(|c| texto(c.get("cut_reg")).to_string())
            .unwrap_or_default()
    }

    fn fuente_indice(&self, ind: &str) -> Map<String, Value> {
        let f = self.indice.get("fuentes").and_then(|f| f.get(fuente_de(ind))).and_then(Value::as_object);
        let campo = |k: &str| f.and_then(|f| f.get(k)).cloned().unwrap_or_else(|| Value::String(String::new()));
        let mut m = Map::new();
        m.insert("fuente".into(), campo("fuente"));
        m.insert("url".into(), campo("url"));
        m.insert("fecha".into(), campo("fecha"));
        m
    }

    /// Lo que se puede pintar: el puntaje total, cada dimensión y cada indicador, con su fuente y fecha.
    fn indicadores(&self) -> Vec<Value> {
        let generado = self.indice_campo("generado");
        let mut salida = vec![json!({"id": "puntaje", "tipo": "total", "nombre": "Índice comparativo (todas las dimensiones)",
            "unidad": "puntaje de 0 a 100", "fuente": "Índice comparativo de comunas (#119)", "url": "", "fecha": generado})];
        for (dim, nombre) in DIMENSIONES {
            salida.push(json!({"id": format!("dim:{dim}"), "tipo": "dimension", "nombre": nombre,
                "unidad": "puntaje de 0 a 100", "fuente": "Índice comparativo de comunas (#119)", "url": "",
                "fecha": generado, "advertencia": if dim == "seguridad" { ADVERTENCIA_DELITOS } else { "" }}));
        }
        for (ind, nombre, dim, sentido, _) in INDICADORES {
            let f = self.fuente_indice(ind);
            if !f.get("fuente").is_some_and(|v| v.as_str().is_some_and(|s| !s.is_empty())) {
                continue;
            }
            let mut m = Map::new();
            m.insert("id".into(), ind.into());
            m.insert("tipo".into(), "indicador".into());
            m.insert("nombre".into(), nombre.into());
            m.insert("dimension".into(), dim.into());
            m.insert("sentido".into(), (sentido as i64).into());
            m.insert("unidad".into(), unidad(ind).into());
            m.extend(f);
            m.insert("advertencia".into(), advertencia(ind).into());
            salida.push(Value::Object(m));
        }
        salida.extend(self.precios.indicadores());
        salida
    }

    /// `comunas.mapa()`: las comunas de una región, de la región de `comuna`, o de todo Chile (`region=todas`).
    pub fn mapa(&self, region: &str, comuna: &str) -> Value {
        let Some(datos) = self.comunas() else {
            return json!({"disponible": false, "motivo": "Falta data/comunas/ (scripts/precargar_comunas.py).",
                          "geojson": {"type": "FeatureCollection", "features": []}});
        };
        let regiones = self.regiones();
        let codigos: Vec<&str> = regiones.iter().map(|(c, _)| c.as_str()).collect();
        let todas = region == "todas";
        let elegidas: Vec<String> = if todas {
            codigos.iter().map(|c| c.to_string()).collect()
        } else {
            let r = if region.is_empty() { self.region_de(comuna) } else { region.to_string() };
            if codigos.contains(&r.as_str()) { vec![r] } else { vec![] }
        };
        let mut features = Vec::new();
        for cut_reg in &elegidas {
            for f in self.limites.get(cut_reg).into_iter().flatten() {
                let cut = texto(f.get("properties").and_then(|p| p.get("cut")));
                let Some(d) = datos.get(cut).filter(|d| d.as_object().is_some_and(|o| !o.is_empty())) else { continue };
                let mut valores = d.get("valores").and_then(Value::as_object).cloned().unwrap_or_default();
                if let Some(pv) = self.precios.valores_de(cut) {
                    valores.extend(pv.clone());
                }
                let mut percentiles = d.get("percentiles").and_then(Value::as_object).cloned().unwrap_or_default();
                if let Some(pp) = self.precios.percentiles.get(cut) {
                    percentiles.extend(pp.clone());
                }
                let campo = |k: &str| d.get(k).cloned().unwrap_or(Value::Null);
                let mut p = Map::new();
                p.insert("cut".into(), cut.into());
                p.insert("comuna".into(), campo("comuna"));
                p.insert("cut_reg".into(), cut_reg.as_str().into());
                p.insert("region".into(), campo("region"));
                p.insert("poblacion".into(), campo("poblacion"));
                p.insert("valores".into(), Value::Object(valores));
                p.insert("percentiles".into(), Value::Object(percentiles));
                p.insert("dimensiones".into(), campo("dimensiones"));
                p.insert("puntaje".into(), campo("puntaje"));
                p.insert("lugar".into(), campo("lugar"));
                p.insert("de".into(), campo("de"));
                p.insert("rangos".into(), Value::Object(self.rangos.get(cut).cloned().unwrap_or_default()));
                p.insert("areas_verdes_dudoso".into(), d.get("areas_verdes_dudoso").cloned().unwrap_or(Value::Bool(false)));
                features.push(json!({"type": "Feature", "geometry": f.get("geometry").cloned().unwrap_or(Value::Null),
                                     "properties": Value::Object(p)}));
            }
        }
        let una = if elegidas.len() == 1 { elegidas[0].as_str() } else { "" };
        let nombre = regiones
            .iter()
            .find(|(c, _)| c == una)
            .map(|(_, r)| r.clone())
            .unwrap_or_else(|| if todas { "Todo Chile".into() } else { String::new() });
        let mut salida = Map::new();
        salida.insert("disponible".into(), (!features.is_empty()).into());
        salida.insert(
            "region".into(),
            (if todas { "todas".to_string() } else { elegidas.first().cloned().unwrap_or_default() }).into(),
        );
        salida.insert("region_nombre".into(), nombre.into());
        salida.insert(
            "regiones".into(),
            regiones.iter().map(|(c, r)| json!({"cut_reg": c, "region": r})).collect::<Vec<_>>().into(),
        );
        salida.insert("indicadores".into(), self.indicadores().into());
        salida.insert("generado".into(), self.indice_campo("generado"));
        salida.insert("nota".into(), self.indice_campo("nota"));
        salida.insert("limites".into(), self.indice.get("limites").cloned().unwrap_or_else(|| json!({})));
        salida.insert(
            "contornos".into(),
            if elegidas.len() == 1 { self.contornos.get(una).cloned().unwrap_or_else(|| json!([])) } else { json!([]) },
        );
        salida.insert("geojson".into(), json!({"type": "FeatureCollection", "features": features}));
        Value::Object(salida)
    }

    /// Spearman entre el nivel del ICVU (1 a 4) y un valor; null si hay muy pocas comunas para decir algo.
    fn rho(pares: &[(f64, f64)]) -> Value {
        if pares.len() < 10 {
            return json!({"rho": null, "n": pares.len()});
        }
        let xs: Vec<f64> = pares.iter().map(|p| p.0).collect();
        let ys: Vec<f64> = pares.iter().map(|p| p.1).collect();
        json!({"rho": py::decimal(py::spearman(&xs, &ys)), "n": pares.len()})
    }

    fn validacion(&self, comunas: &Map<String, Value>, niveles: &Map<String, Value>) -> Map<String, Value> {
        let nivel: HashMap<&str, f64> = niveles
            .iter()
            .filter_map(|(cut, c)| {
                let n = texto(c.get("nivel_2025"));
                NIVELES_ICVU.iter().find(|(k, _)| *k == n).map(|(_, v)| (cut.as_str(), *v))
            })
            .collect();
        let pares = |valor: &dyn Fn(&str, &Value) -> Option<f64>| -> Vec<(f64, f64)> {
            comunas
                .iter()
                .filter_map(|(cut, c)| nivel.get(cut.as_str()).and_then(|n| valor(cut, c).map(|v| (*n, v))))
                .collect()
        };
        let mut por_nivel = Map::new();
        for (nombre, n) in NIVELES_ICVU {
            let ps: Vec<Num> = comunas
                .iter()
                .filter(|(cut, _)| nivel.get(cut.as_str()) == Some(&n))
                .filter_map(|(_, c)| c.get("puntaje").and_then(Num::de))
                .collect();
            let promedio = if ps.is_empty() {
                Value::Null
            } else {
                py::decimal(py::redondear(py::sumar(ps.iter().copied()).f() / ps.len() as f64, 1))
            };
            por_nivel.insert(nombre.into(), json!({"comunas": ps.len(), "puntaje_promedio": promedio}));
        }
        let sub = |c: &Value, grupo: &str, k: &str| c.get(grupo).and_then(|g| g.get(k)).and_then(Value::as_f64);
        let mut indicadores = Map::new();
        for (ind, ..) in INDICADORES {
            indicadores.insert(ind.into(), Self::rho(&pares(&|_, c| sub(c, "percentiles", ind))));
        }
        let mut dimensiones = Map::new();
        for (dim, _) in DIMENSIONES {
            dimensiones.insert(dim.into(), Self::rho(&pares(&|_, c| sub(c, "dimensiones", dim))));
        }
        let mut puntaje = objeto(Self::rho(&pares(&|_, c| c.get("puntaje").and_then(Value::as_f64))));
        puntaje.insert("por_nivel".into(), Value::Object(por_nivel));
        let precio = Self::rho(&pares(&|cut, _| {
            self.precios.valores_de(cut).and_then(|v| v.get("venta_m2")).and_then(Value::as_f64)
        }));
        let mut m = Map::new();
        m.insert("indicadores".into(), Value::Object(indicadores));
        m.insert("dimensiones".into(), Value::Object(dimensiones));
        m.insert("puntaje".into(), Value::Object(puntaje));
        m.insert("precio_venta".into(), precio);
        m
    }

    fn ejemplo(&self, comunas: &Map<String, Value>, nombre: &str) -> Option<Value> {
        let k = py::clave(nombre);
        let (cut, d) = comunas.iter().find(|(_, d)| py::clave(texto(d.get("comuna"))) == k)?;
        let o = |k: &str| d.get(k).filter(|v| v.as_object().is_some_and(|m| !m.is_empty())).cloned().unwrap_or_else(|| json!({}));
        let campo = |k: &str| d.get(k).cloned().unwrap_or(Value::Null);
        let mut m = Map::new();
        m.insert("cut".into(), cut.as_str().into());
        m.insert("comuna".into(), campo("comuna"));
        m.insert("region".into(), d.get("region").cloned().unwrap_or_else(|| "".into()));
        m.insert("poblacion".into(), campo("poblacion"));
        m.insert("valores".into(), o("valores"));
        m.insert("percentiles".into(), o("percentiles"));
        m.insert("dimensiones".into(), o("dimensiones"));
        m.insert("puntaje".into(), campo("puntaje"));
        m.insert("lugar".into(), campo("lugar"));
        m.insert("de".into(), campo("de"));
        m.insert(
            "precio".into(),
            self.precios.texto_comuna(texto(d.get("comuna"))).map(Value::String).unwrap_or(Value::Null),
        );
        Some(Value::Object(m))
    }

    /// `metodo.metodo()`: todo lo que muestra la página /indice. `comuna` elige el ejemplo (por omisión, Estación Central).
    pub fn metodo(&self, comuna: &str) -> Value {
        let Some(comunas) = self.comunas() else {
            return json!({"disponible": false, "motivo": "Falta data/comunas/indice.json (scripts/precargar_comunas.py)."});
        };
        let niveles = self.icvu.get("comunas").and_then(Value::as_object).filter(|n| !n.is_empty());
        let val = niveles.map(|n| self.validacion(comunas, n));
        let fuentes = self.indice.get("fuentes").and_then(Value::as_object);
        let mut indicadores = Vec::new();
        for (ind, nombre, dim, sentido, equivalente) in INDICADORES {
            let f = fuentes.and_then(|f| f.get(fuente_de(ind))).and_then(Value::as_object);
            let campo = |k: &str| f.and_then(|f| f.get(k)).cloned().unwrap_or_else(|| "".into());
            let con_dato = comunas
                .values()
                .filter(|c| c.get("percentiles").and_then(|p| p.get(ind)).is_some_and(|v| !v.is_null()))
                .count();
            let validacion =
                val.as_ref().and_then(|v| v.get("indicadores")).and_then(|i| i.get(ind)).cloned().unwrap_or(Value::Null);
            let mut m = Map::new();
            m.insert("id".into(), ind.into());
            m.insert("nombre".into(), nombre.into());
            m.insert("dimension".into(), dim.into());
            m.insert("sentido".into(), (sentido as i64).into());
            m.insert("unidad".into(), unidad(ind).into());
            m.insert("icvu_equivalente".into(), equivalente.into());
            m.insert("fuente".into(), campo("fuente"));
            m.insert("url".into(), campo("url"));
            m.insert("fecha".into(), campo("fecha"));
            m.insert("responsable".into(), campo("responsable"));
            m.insert("con_dato".into(), con_dato.into());
            m.insert("advertencia".into(), advertencia(ind).into());
            m.insert("validacion".into(), validacion);
            indicadores.push(Value::Object(m));
        }
        let dimensiones: Vec<Value> = DIMENSIONES
            .iter()
            .map(|(dim, nombre)| {
                let validacion =
                    val.as_ref().and_then(|v| v.get("dimensiones")).and_then(|d| d.get(*dim)).cloned().unwrap_or(Value::Null);
                json!({"id": dim, "nombre": nombre,
                       "indicadores": INDICADORES.iter().filter(|i| i.2 == *dim).map(|i| i.0).collect::<Vec<_>>(),
                       "validacion": validacion})
            })
            .collect();
        let mut cuts: Vec<&String> = comunas.keys().collect();
        cuts.sort();
        let lista: Vec<Value> = cuts
            .into_iter()
            .map(|cut| {
                let c = &comunas[cut];
                let icvu = niveles.and_then(|n| n.get(cut)).and_then(|n| n.get("nivel_2025")).cloned().unwrap_or(Value::Null);
                let dims = c.get("dimensiones").filter(|v| v.as_object().is_some_and(|m| !m.is_empty())).cloned();
                json!({"cut": cut, "comuna": c.get("comuna").cloned().unwrap_or(Value::Null),
                       "region": c.get("region").cloned().unwrap_or_else(|| "".into()),
                       "cut_reg": c.get("cut_reg").cloned().unwrap_or_else(|| "".into()),
                       "dimensiones": dims.unwrap_or_else(|| json!({})),
                       "puntaje": c.get("puntaje").cloned().unwrap_or(Value::Null), "icvu": icvu})
            })
            .collect();
        let ejemplo = self.ejemplo(comunas, comuna).or_else(|| self.ejemplo(comunas, "Estación Central"));
        let validacion = val.as_ref().map(|v| {
            let fuente = self.icvu.get("fuente").filter(|f| f.as_object().is_some_and(|m| !m.is_empty())).cloned();
            json!({"puntaje": v["puntaje"], "precio_venta": v["precio_venta"], "fuente": fuente.unwrap_or_else(|| json!({}))})
        });
        let mut m = Map::new();
        m.insert("disponible".into(), true.into());
        m.insert("generado".into(), self.indice_campo("generado"));
        m.insert("total".into(), comunas.len().into());
        m.insert("indicadores".into(), indicadores.into());
        m.insert("dimensiones".into(), dimensiones.into());
        m.insert("validacion".into(), validacion.unwrap_or(Value::Null));
        m.insert("comunas".into(), lista.into());
        m.insert("ejemplo".into(), ejemplo.unwrap_or(Value::Null));
        Value::Object(m)
    }
}

pub async fn mapa(State(e): State<Estado>, Query(q): Query<HashMap<String, String>>) -> Response {
    let c = e.comunas().await;
    let vacio = String::new();
    respuesta_json(&c.mapa(q.get("region").unwrap_or(&vacio), q.get("comuna").unwrap_or(&vacio)))
}

pub async fn metodo(State(e): State<Estado>, Query(q): Query<HashMap<String, String>>) -> Response {
    let c = e.comunas().await;
    respuesta_json(&c.metodo(q.get("comuna").map(String::as_str).unwrap_or("")))
}
