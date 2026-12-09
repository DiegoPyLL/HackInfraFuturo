//! Geometría plana mínima (hif/zona/geo.py): metros alrededor de un punto, punto dentro de un polígono, área, centro
//! y envolvente convexa. Las cuentas siguen el mismo orden que en Python, para dar los mismos decimales.

pub type Punto = (f64, f64);

const RADIO_TIERRA_M: f64 = 6_371_000.0;

/// Plano tangente en (lat, lon): x al este e y al norte, en metros.
#[derive(Clone, Copy)]
pub struct Plano {
    pub lat: f64,
    pub lon: f64,
    m_lat: f64,
    m_lon: f64,
}

impl Plano {
    pub fn new(lat: f64, lon: f64) -> Plano {
        let m_lat = 1f64.to_radians() * RADIO_TIERRA_M;
        Plano { lat, lon, m_lat, m_lon: m_lat * lat.to_radians().cos() }
    }
    pub fn a_metros(&self, lon: f64, lat: f64) -> Punto {
        ((lon - self.lon) * self.m_lon, (lat - self.lat) * self.m_lat)
    }
    /// (lon, lat), en el orden de GeoJSON.
    pub fn a_grados(&self, x: f64, y: f64) -> Punto {
        (self.lon + x / self.m_lon, self.lat + y / self.m_lat)
    }
    /// (oeste, sur, este, norte) del círculo de `radio_m` alrededor del punto.
    pub fn caja(&self, radio_m: f64) -> (f64, f64, f64, f64) {
        let (dx, dy) = (radio_m / self.m_lon, radio_m / self.m_lat);
        (self.lon - dx, self.lat - dy, self.lon + dx, self.lat + dy)
    }
}

/// Área con signo (positiva si va contra el reloj).
pub fn area_anillo(anillo: &[Punto]) -> f64 {
    let mut s = 0.0;
    let n = anillo.len();
    for i in 0..n {
        let (x1, y1) = anillo[i];
        let (x2, y2) = anillo[(i + 1) % n];
        s += x1 * y2 - x2 * y1;
    }
    s / 2.0
}

/// Centroide del anillo; si es degenerado (sin área), el promedio de sus vértices.
pub fn centro(anillo: &[Punto]) -> Punto {
    let a = area_anillo(anillo);
    if a.abs() < 1e-9 {
        let n = if anillo.is_empty() { 1.0 } else { anillo.len() as f64 };
        return (
            crate::py::sumar_f(anillo.iter().map(|p| p.0)) / n,
            crate::py::sumar_f(anillo.iter().map(|p| p.1)) / n,
        );
    }
    let (mut cx, mut cy) = (0.0, 0.0);
    let n = anillo.len();
    for i in 0..n {
        let (x1, y1) = anillo[i];
        let (x2, y2) = anillo[(i + 1) % n];
        let f = x1 * y2 - x2 * y1;
        cx += (x1 + x2) * f;
        cy += (y1 + y2) * f;
    }
    (cx / (6.0 * a), cy / (6.0 * a))
}

/// Punto dentro del anillo (rayo horizontal; el borde cuenta de un lado).
pub fn en_anillo(x: f64, y: f64, anillo: &[Punto]) -> bool {
    let mut dentro = false;
    if anillo.is_empty() {
        return false;
    }
    let mut j = anillo.len() - 1;
    for i in 0..anillo.len() {
        let (xi, yi) = anillo[i];
        let (xj, yj) = anillo[j];
        if (yi > y) != (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi {
            dentro = !dentro;
        }
        j = i;
    }
    dentro
}

/// Dentro del anillo exterior y fuera de todos los huecos.
pub fn en_poligono(x: f64, y: f64, poligono: &[Vec<Punto>]) -> bool {
    !poligono.is_empty() && en_anillo(x, y, &poligono[0]) && !poligono[1..].iter().any(|h| en_anillo(x, y, h))
}

pub fn caja(puntos: impl IntoIterator<Item = Punto>) -> (f64, f64, f64, f64) {
    let mut c = (f64::INFINITY, f64::INFINITY, f64::NEG_INFINITY, f64::NEG_INFINITY);
    for (x, y) in puntos {
        // min() y max() de Python: se queda con el primero entre iguales
        if x < c.0 { c.0 = x; }
        if y < c.1 { c.1 = y; }
        if x > c.2 { c.2 = x; }
        if y > c.3 { c.3 = y; }
    }
    c
}

fn giro(o: Punto, a: Punto, b: Punto) -> f64 {
    (a.0 - o.0) * (b.1 - o.1) - (a.1 - o.1) * (b.0 - o.0)
}

/// Envolvente convexa (cadena monótona de Andrew), contra el reloj y sin repetir el primer punto.
pub fn envolvente(puntos: impl IntoIterator<Item = Punto>) -> Vec<Punto> {
    let mut p: Vec<Punto> = puntos.into_iter().collect();
    p.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    p.dedup();
    if p.len() <= 2 {
        return p;
    }
    let mut abajo: Vec<Punto> = Vec::new();
    for &q in &p {
        while abajo.len() >= 2 && giro(abajo[abajo.len() - 2], abajo[abajo.len() - 1], q) <= 0.0 {
            abajo.pop();
        }
        abajo.push(q);
    }
    let mut arriba: Vec<Punto> = Vec::new();
    for &q in p.iter().rev() {
        while arriba.len() >= 2 && giro(arriba[arriba.len() - 2], arriba[arriba.len() - 1], q) <= 0.0 {
            arriba.pop();
        }
        arriba.push(q);
    }
    abajo.pop();
    arriba.pop();
    abajo.extend(arriba);
    abajo
}

/// Punto dentro de un polígono convexo dado contra el reloj.
pub fn en_convexo(x: f64, y: f64, convexo: &[Punto]) -> bool {
    if convexo.is_empty() {
        return false;
    }
    let mut j = convexo.len() - 1;
    for i in 0..convexo.len() {
        let (xi, yi) = convexo[i];
        let (xj, yj) = convexo[j];
        if (xi - xj) * (y - yj) - (yi - yj) * (x - xj) < 0.0 {
            return false;
        }
        j = i;
    }
    convexo.len() >= 3
}

/// Rectángulo centrado en el origen, girado `giro_grados` en el sentido del reloj.
pub fn rectangulo(frente_m: f64, fondo_m: f64, giro_grados: f64) -> Vec<Punto> {
    let a = -giro_grados.to_radians();
    let (c, s) = (a.cos(), a.sin());
    let (mx, my) = (frente_m / 2.0, fondo_m / 2.0);
    [(-mx, -my), (mx, -my), (mx, my), (-mx, my)].iter().map(|&(x, y)| (x * c - y * s, x * s + y * c)).collect()
}

/// `recolectar.distancia_m()`: distancia sobre la Tierra (haversine), en metros.
pub fn distancia_m(lat1: f64, lon1: f64, lat2: f64, lon2: f64) -> f64 {
    let r = 6371000.0;
    let (p1, p2) = (lat1.to_radians(), lat2.to_radians());
    let (dp, dl) = (p2 - p1, (lon2 - lon1).to_radians());
    let a = (dp / 2.0).sin().powf(2.0) + p1.cos() * p2.cos() * (dl / 2.0).sin().powf(2.0);
    2.0 * r * a.sqrt().asin()
}
