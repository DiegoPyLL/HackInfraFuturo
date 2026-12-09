//! Lo que hace falta para que Rust calcule exactamente lo mismo que Python mientras conviven: redondeo, suma de
//! decimales, formato de números y la clave de una comuna. Cada función dice a qué de Python equivale.

use serde_json::{Number, Value};
use unicode_normalization::char::canonical_combining_class;
use unicode_normalization::UnicodeNormalization;

/// `round(x, d)` de Python: redondea el valor binario exacto, con empate a par. El formato de Rust hace lo mismo.
pub fn redondear(x: f64, d: usize) -> f64 {
    if !x.is_finite() {
        return x;
    }
    format!("{x:.d$}").parse().unwrap_or(x)
}

/// Un número de Python: entero o decimal (en JSON, `50` o `50.0`).
#[derive(Clone, Copy, Debug)]
pub enum Num {
    Entero(i64),
    Decimal(f64),
}

impl Num {
    pub fn de(v: &Value) -> Option<Num> {
        match v {
            Value::Number(n) => n.as_i64().map(Num::Entero).or_else(|| n.as_f64().map(Num::Decimal)),
            _ => None,
        }
    }
    pub fn f(self) -> f64 {
        match self {
            Num::Entero(i) => i as f64,
            Num::Decimal(x) => x,
        }
    }
    pub fn por(self, otro: Num) -> Num {
        match (self, otro) {
            (Num::Entero(a), Num::Entero(b)) => Num::Entero(a * b),
            _ => Num::Decimal(self.f() * otro.f()),
        }
    }
}

/// Un decimal como JSON (null si no es finito, como haría falta en JSON estricto).
pub fn decimal(x: f64) -> Value {
    Number::from_f64(x).map(Value::Number).unwrap_or(Value::Null)
}

/// `sum(...)` de Python 3.12: los enteros se suman exactos y, desde el primer decimal, con la suma compensada de
/// Neumaier (los enteros que vienen después se suman sin compensar, como en CPython).
pub fn sumar(numeros: impl IntoIterator<Item = Num>) -> Num {
    let mut it = numeros.into_iter();
    let mut entero: i64 = 0;
    let mut total;
    loop {
        match it.next() {
            None => return Num::Entero(entero),
            Some(Num::Entero(i)) => entero += i,
            Some(Num::Decimal(x)) => {
                total = entero as f64 + x;
                break;
            }
        }
    }
    let mut c = 0.0f64;
    for n in it {
        match n {
            Num::Decimal(x) => {
                let t = total + x;
                if total.abs() >= x.abs() {
                    c += (total - t) + x;
                } else {
                    c += (x - t) + total;
                }
                total = t;
            }
            Num::Entero(i) => total += i as f64,
        }
    }
    if c != 0.0 && c.is_finite() {
        total += c;
    }
    Num::Decimal(total)
}

/// `sum()` de una lista de decimales.
pub fn sumar_f(xs: impl IntoIterator<Item = f64>) -> f64 {
    sumar(xs.into_iter().map(Num::Decimal)).f()
}

/// `f"{x:,.{d}f}"` de Python con los separadores de Chile: 1.234,5
pub fn numero_cl(x: f64, d: usize) -> String {
    let texto = format!("{x:.d$}");
    let (signo, texto) = texto.strip_prefix('-').map(|t| ("-", t)).unwrap_or(("", texto.as_str()));
    let (entera, fraccion) = texto.split_once('.').unwrap_or((texto, ""));
    let mut agrupada = String::new();
    for (i, c) in entera.chars().enumerate() {
        if i > 0 && (entera.len() - i) % 3 == 0 {
            agrupada.push('.');
        }
        agrupada.push(c);
    }
    if fraccion.is_empty() {
        format!("{signo}{agrupada}")
    } else {
        format!("{signo}{agrupada},{fraccion}")
    }
}

/// Nombres que OpenStreetMap y el INE escriben distinto (hif/zona/cercanos.py, ALIAS).
const ALIAS: [(&str, &str); 12] = [
    ("aysen", "aisen"),
    ("coihaique", "coyhaique"),
    ("llaillay", "llay-llay"),
    ("marchigue", "marchihue"),
    ("paiguano", "paihuano"),
    ("til-til", "tiltil"),
    ("trehuaco", "treguaco"),
    ("rapa-nui", "isla-de-pascua"),
    ("alto-bio-bio", "alto-biobio"),
    ("cabo-de-hornos-(ex-navarino)", "cabo-de-hornos"),
    ("la-calera", "calera"),
    ("san-pedro-atacama", "san-pedro-de-atacama"),
];

/// `territorio.clave()`: «Estación Central» ▶ «estacion-central».
pub fn slug(texto: &str) -> String {
    let plano: String = texto
        .to_lowercase()
        .nfkd()
        .filter(|c| canonical_combining_class(*c) == 0)
        .collect::<String>()
        .replace('\'', "");
    plano.split_whitespace().collect::<Vec<_>>().join("-")
}

/// `cercanos.clave()`: la clave de una comuna, con los alias de OpenStreetMap al INE.
pub fn clave(comuna: &str) -> String {
    let k = slug(comuna);
    ALIAS.iter().find(|(de, _)| *de == k).map(|(_, a)| a.to_string()).unwrap_or(k)
}

/// `indice._percentiles()`: percentil 0–100 (más es mejor) entre las que tienen dato; empates con el rango promedio.
/// Devuelve los pares en el orden en que Python arma el diccionario.
pub fn percentiles(serie: &[(String, f64)], sentido: f64) -> Vec<(String, f64)> {
    let mut orden: Vec<&(String, f64)> = serie.iter().collect();
    orden.sort_by(|a, b| (sentido * a.1).partial_cmp(&(sentido * b.1)).unwrap_or(std::cmp::Ordering::Equal));
    let n = orden.len();
    let mut salida = Vec::with_capacity(n);
    let mut i = 0;
    while i < n {
        let mut j = i;
        while j + 1 < n && orden[j + 1].1 == orden[i].1 {
            j += 1;
        }
        let p = if n > 1 { 100.0 * ((i + j) as f64 / 2.0) / (n - 1) as f64 } else { 50.0 };
        for o in &orden[i..=j] {
            salida.push((o.0.clone(), redondear(p, 1)));
        }
        i = j + 1;
    }
    salida
}

fn rangos(xs: &[f64]) -> Vec<f64> {
    let mut orden: Vec<usize> = (0..xs.len()).collect();
    orden.sort_by(|&a, &b| xs[a].partial_cmp(&xs[b]).unwrap_or(std::cmp::Ordering::Equal));
    let mut r = vec![0.0; xs.len()];
    let mut i = 0;
    while i < orden.len() {
        let mut j = i;
        while j + 1 < orden.len() && xs[orden[j + 1]] == xs[orden[i]] {
            j += 1;
        }
        for k in i..=j {
            r[orden[k]] = (i + j) as f64 / 2.0 + 1.0;
        }
        i = j + 1;
    }
    r
}

/// `indice.spearman()`: correlación de rangos, con tres decimales.
pub fn spearman(xs: &[f64], ys: &[f64]) -> f64 {
    let (rx, ry) = (rangos(xs), rangos(ys));
    let mx = sumar_f(rx.iter().copied()) / rx.len() as f64;
    let my = sumar_f(ry.iter().copied()) / ry.len() as f64;
    let cov = sumar_f(rx.iter().zip(&ry).map(|(a, b)| (a - mx) * (b - my)));
    let var = (sumar_f(rx.iter().map(|a| (a - mx).powf(2.0))) * sumar_f(ry.iter().map(|b| (b - my).powf(2.0)))).powf(0.5);
    if var != 0.0 {
        redondear(cov / var, 3)
    } else {
        0.0
    }
}

#[cfg(test)]
mod pruebas {
    use super::*;

    #[test]
    fn redondea_como_python() {
        assert_eq!(redondear(0.25, 1), 0.2);
        assert_eq!(redondear(2.675, 2), 2.67);
        assert_eq!(redondear(99.95, 1), 100.0);
    }

    #[test]
    fn suma_compensada_como_python_312() {
        // sum([0.1] * 10) == 1.0 en Python 3.12 (antes daba 0.9999999999999999)
        assert_eq!(sumar_f(std::iter::repeat(0.1).take(10)), 1.0);
        assert!(matches!(sumar([Num::Entero(2), Num::Entero(3)]), Num::Entero(5)));
    }

    #[test]
    fn claves_y_numeros() {
        assert_eq!(clave("Estación Central"), "estacion-central");
        assert_eq!(clave("Aysén"), "aisen");
        assert_eq!(clave("Ñuñoa"), "nunoa");
        assert_eq!(numero_cl(1234567.85, 1), "1.234.567,9");
        assert_eq!(numero_cl(12500.0, 0), "12.500");
        assert_eq!(numero_cl(-5.0, 0), "-5");
    }
}
