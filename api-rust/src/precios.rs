//! Precio de la vivienda por comuna (hif/zona/precios.py): no entra al puntaje del índice, va como eje aparte.
//! Lee solo data/comunas/precios.json y el puntaje de data/comunas/indice.json.

use std::collections::HashMap;

use serde_json::{json, Map, Value};

use crate::py::{self, Num};

/// (id, nombre, unidad, fuente, sentido del percentil, escala)
pub const INDICADORES: [(&str, &str, &str, &str, f64, &str); 5] = [
    ("calidad_precio", "Calidad de vida frente a su precio (puntos de percentil)", "puntos", "aguila", 1.0, "divergente"),
    ("venta_m2", "Precio de venta por m² (UF, avisos de casas y departamentos)", "UF/m²", "aguila", 1.0, "secuencial"),
    ("arriendo_m2", "Arriendo por m² al mes (avisos de casas y departamentos)", "$/m² al mes", "aguila", 1.0, "secuencial"),
    ("exentos", "Predios exentos de contribuciones (% de los no agrícolas)", "%", "sii_bienes_raices", -1.0, "secuencial"),
    ("avaluo", "Avalúo fiscal promedio por predio no agrícola (millones de $)", "millones de $", "sii_bienes_raices", 1.0,
     "secuencial"),
];

fn advertencia(id: &str) -> &'static str {
    match id {
        "calidad_precio" => "Compara la posición de la comuna en el índice con su posición en precio, solo entre las comunas con avisos suficientes. El índice no mide empleo ni ingresos. En balnearios y destinos turísticos el precio lo fija la segunda vivienda, no lo que paga quien vive ahí todo el año.",
        "venta_m2" => "Precio pedido en avisos, no el de compraventas cerradas. Promedio de casas y departamentos, ponderado por la cantidad de avisos.",
        "arriendo_m2" => "Arriendo pedido en avisos. Promedio de casas y departamentos, ponderado por la cantidad de avisos.",
        "exentos" => "Un predio exento tiene un avalúo bajo el mínimo del impuesto territorial: más exentos, viviendas de menor valor. Por eso se pinta al revés: más exentos, color más claro (más barata).",
        "avaluo" => "Incluye comercio e industria: en comunas mineras o portuarias sube por la industria, no por la vivienda. El avalúo fiscal es menor que el precio de mercado.",
        _ => "",
    }
}

#[derive(Default)]
pub struct Precios {
    datos: Map<String, Value>,
    /// por CUT, en el orden de precios.json: {venta_m2, arriendo_m2, exentos, avaluo, calidad_precio}
    pub valores: Vec<(String, Map<String, Value>)>,
    indice_valores: HashMap<String, usize>,
    /// por CUT: {calidad_precio, venta_m2, arriendo_m2, exentos, avaluo}
    pub percentiles: HashMap<String, Map<String, Value>>,
}

/// La mediana por m² de casas y departamentos, ponderada por la cantidad de avisos de cada tipo.
fn ponderado(por_tipo: Option<&Value>) -> Option<f64> {
    let tipos: Vec<&Map<String, Value>> = por_tipo
        .and_then(Value::as_object)
        .map(|m| m.values().filter_map(Value::as_object).collect())
        .unwrap_or_default();
    let verdad = |v: Option<&Value>| v.and_then(Num::de).is_some_and(|n| n.f() != 0.0);
    let tipos: Vec<_> = tipos.into_iter().filter(|t| verdad(t.get("mediana_m2")) && verdad(t.get("avisos"))).collect();
    if tipos.is_empty() {
        return None;
    }
    let num = |t: &Map<String, Value>, k: &str| t.get(k).and_then(Num::de).unwrap_or(Num::Entero(0));
    let arriba = py::sumar(tipos.iter().map(|t| num(t, "mediana_m2").por(num(t, "avisos"))));
    let abajo = py::sumar(tipos.iter().map(|t| num(t, "avisos")));
    Some(arriba.f() / abajo.f())
}

fn verdadero(v: Option<&Value>) -> bool {
    match v {
        None | Some(Value::Null) => false,
        Some(Value::Bool(b)) => *b,
        Some(Value::Number(n)) => n.as_f64().is_some_and(|x| x != 0.0),
        Some(Value::String(s)) => !s.is_empty(),
        Some(Value::Array(a)) => !a.is_empty(),
        Some(Value::Object(o)) => !o.is_empty(),
    }
}

impl Precios {
    /// `datos` es precios.json; `puntajes`, el puntaje de cada comuna en indice.json.
    pub fn armar(datos: Value, puntajes: &[(String, f64)]) -> Precios {
        let datos = match datos {
            Value::Object(m) => m,
            _ => Map::new(),
        };
        let mut valores: Vec<(String, Map<String, Value>)> = Vec::new();
        if let Some(comunas) = datos.get("comunas").and_then(Value::as_object) {
            for (cut, c) in comunas {
                let vacio = Value::Object(Map::new());
                let s = c.get("sii").filter(|v| verdadero(Some(v))).unwrap_or(&vacio);
                let a = c.get("aguila").filter(|v| verdadero(Some(v))).unwrap_or(&vacio);
                let mut fila = Map::new();
                fila.insert("venta_m2".into(), ponderado(a.get("venta")).map(py::decimal).unwrap_or(Value::Null));
                fila.insert("arriendo_m2".into(), ponderado(a.get("arriendo")).map(py::decimal).unwrap_or(Value::Null));
                fila.insert("exentos".into(), s.get("pct_exentos").cloned().unwrap_or(Value::Null));
                let avaluo = if verdadero(s.get("avaluo_promedio_miles")) {
                    s.get("avaluo_promedio_miles").and_then(Num::de).map(|n| py::decimal(n.f() / 1000.0))
                } else {
                    None
                };
                fila.insert("avaluo".into(), avaluo.unwrap_or(Value::Null));
                valores.push((cut.clone(), fila));
            }
        }
        // Calidad frente a precio: percentil del puntaje menos percentil del precio, entre las que tienen los dos.
        let puntaje: HashMap<&str, f64> = puntajes.iter().map(|(c, p)| (c.as_str(), *p)).collect();
        let ambos: Vec<usize> = valores
            .iter()
            .enumerate()
            .filter(|(_, (cut, v))| !v["venta_m2"].is_null() && puntaje.contains_key(cut.as_str()))
            .map(|(i, _)| i)
            .collect();
        if ambos.len() >= 10 {
            let calidad: HashMap<String, f64> = py::percentiles(
                &ambos.iter().map(|&i| (valores[i].0.clone(), puntaje[valores[i].0.as_str()])).collect::<Vec<_>>(),
                1.0,
            )
            .into_iter()
            .collect();
            let precio: HashMap<String, f64> = py::percentiles(
                &ambos
                    .iter()
                    .map(|&i| (valores[i].0.clone(), valores[i].1["venta_m2"].as_f64().unwrap_or(0.0)))
                    .collect::<Vec<_>>(),
                1.0,
            )
            .into_iter()
            .collect();
            for &i in &ambos {
                let cut = valores[i].0.clone();
                valores[i].1.insert("calidad_precio".into(), py::decimal(py::redondear(calidad[&cut] - precio[&cut], 1)));
            }
        }
        for (_, v) in valores.iter_mut() {
            v.entry("calidad_precio").or_insert(Value::Null);
        }
        let indice_valores = valores.iter().enumerate().map(|(i, (c, _))| (c.clone(), i)).collect();

        // Percentil nacional de cada indicador entre las comunas con dato.
        let mut por_ind: HashMap<&str, HashMap<String, f64>> = HashMap::new();
        for (ind, _, _, _, sentido, _) in INDICADORES {
            let serie: Vec<(String, f64)> = valores
                .iter()
                .filter_map(|(c, x)| x.get(ind).and_then(Value::as_f64).map(|v| (c.clone(), v)))
                .collect();
            por_ind.insert(ind, py::percentiles(&serie, sentido).into_iter().collect());
        }
        let percentiles = valores
            .iter()
            .map(|(cut, _)| {
                let mut m = Map::new();
                for (ind, ..) in INDICADORES {
                    m.insert(ind.into(), por_ind[ind].get(cut).map(|p| py::decimal(*p)).unwrap_or(Value::Null));
                }
                (cut.clone(), m)
            })
            .collect();
        Precios { datos, valores, indice_valores, percentiles }
    }

    pub fn disponible(&self) -> bool {
        self.datos.get("comunas").is_some_and(|c| verdadero(Some(c)))
    }

    pub fn valores_de(&self, cut: &str) -> Option<&Map<String, Value>> {
        self.indice_valores.get(cut).map(|&i| &self.valores[i].1)
    }

    fn fuente(&self, clave: &str) -> [String; 3] {
        let f = self.datos.get("fuentes").and_then(|f| f.get(clave)).and_then(Value::as_object);
        let campo = |k: &str| {
            f.and_then(|f| f.get(k))
                .map(|v| match v {
                    Value::String(s) => s.clone(),
                    Value::Null => String::new(),
                    otro if !verdadero(Some(otro)) => String::new(),
                    otro => otro.to_string(),
                })
                .unwrap_or_default()
        };
        [campo("fuente"), campo("url"), campo("fecha")]
    }

    /// Lo que el globo puede pintar en el grupo «Precio de la vivienda».
    pub fn indicadores(&self) -> Vec<Value> {
        if !self.disponible() {
            return Vec::new();
        }
        INDICADORES
            .iter()
            .map(|(ind, nombre, unidad, clave, sentido, escala)| {
                let [mut fuente, url, fecha] = self.fuente(clave);
                if *ind == "calidad_precio" {
                    fuente = format!("Índice comparativo de comunas (#119) frente al {fuente}");
                }
                json!({"id": ind, "tipo": "indicador", "grupo": "precio", "nombre": nombre, "unidad": unidad,
                       "sentido": *sentido as i64, "escala": escala, "fuente": fuente, "url": url, "fecha": fecha,
                       "advertencia": advertencia(ind)})
            })
            .collect()
    }

    /// La frase citable del precio de una comuna (`precios.texto_comuna`).
    pub fn texto_comuna(&self, nombre: &str) -> Option<String> {
        let k = py::clave(nombre);
        let comunas = self.datos.get("comunas")?.as_object()?;
        let (cut, _) = comunas
            .iter()
            .find(|(_, d)| py::clave(d.get("comuna").and_then(Value::as_str).unwrap_or("")) == k)?;
        let v = self.valores_de(cut)?;
        let p = self.percentiles.get(cut)?;
        let f = |m: &Map<String, Value>, k: &str| m.get(k).and_then(Value::as_f64);
        let mut partes = Vec::new();
        if let Some(venta) = f(v, "venta_m2") {
            let arriendo = f(v, "arriendo_m2")
                .map(|a| format!(" y a ${} al mes en arriendo", py::numero_cl(a, 0)))
                .unwrap_or_default();
            partes.push(format!(
                "En avisos, el m² se pide a {} UF en venta{arriendo} (más cara que el {:.0} % de las comunas con avisos suficientes).",
                py::numero_cl(venta, 1),
                f(p, "venta_m2").unwrap_or(0.0)
            ));
        }
        if let Some(exentos) = f(v, "exentos") {
            partes.push(format!(
                "Según el SII, el {exentos:.0} % de sus predios no agrícolas está exento de contribuciones."
            ));
        }
        if let Some(d) = f(v, "calidad_precio") {
            if d.abs() < 10.0 {
                partes.push("En el índice comparativo queda en una posición parecida a la de su precio: calidad y precio van parejos.".into());
            } else {
                partes.push(format!(
                    "En el índice comparativo queda {} puntos de percentil {} que en precio: rinde {} de lo que cuesta.",
                    py::numero_cl(d.abs(), 0),
                    if d > 0.0 { "más arriba" } else { "más abajo" },
                    if d > 0.0 { "más" } else { "menos" }
                ));
            }
        }
        if partes.is_empty() {
            None
        } else {
            Some(partes.join(" "))
        }
    }
}
