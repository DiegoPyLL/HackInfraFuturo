//! Dónde está el sol y qué sombra da un edificio (hif/zona/sol.py): fórmulas de la NOAA, sin red.

use chrono::{Datelike, Duration, NaiveDate, TimeZone, Timelike, Utc};
use chrono_tz::America::Santiago;

use crate::geo::{self, Punto};
use crate::py;

pub const ELEVACION_MINIMA: f64 = 10.0;
pub const PASO_MINUTOS: i64 = 30;
pub const URL_NOAA: &str = "https://gml.noaa.gov/grad/solcalc/solareqns.PDF";

/// (elevación sobre el horizonte, azimut desde el norte en el sentido del reloj), en grados. `t` en UTC.
pub fn posicion(lat: f64, lon: f64, t: chrono::DateTime<Utc>) -> (f64, f64) {
    let (hora, minuto, segundo) = (t.hour() as f64, t.minute() as f64, t.second() as f64);
    let ordinal = t.date_naive().num_days_from_ce() as f64;
    let dia_juliano = ordinal + 1721424.5 + (hora + minuto / 60.0 + segundo / 3600.0) / 24.0;
    let siglo = (dia_juliano - 2451545.0) / 36525.0;
    let longitud_media = py::modulo(280.46646 + siglo * (36000.76983 + siglo * 0.0003032), 360.0);
    let anomalia = (357.52911 + siglo * (35999.05029 - 0.0001537 * siglo)).to_radians();
    let excentricidad = 0.016708634 - siglo * (0.000042037 + 0.0000001267 * siglo);
    let centro = anomalia.sin() * (1.914602 - siglo * (0.004817 + 0.000014 * siglo))
        + (2.0 * anomalia).sin() * (0.019993 - 0.000101 * siglo)
        + (3.0 * anomalia).sin() * 0.000289;
    let nodo = (125.04 - 1934.136 * siglo).to_radians();
    let longitud = (longitud_media + centro - 0.00569 - 0.00478 * nodo.sin()).to_radians();
    let oblicuidad = (23.0
        + (26.0 + (21.448 - siglo * (46.815 + siglo * (0.00059 - siglo * 0.001813))) / 60.0) / 60.0
        + 0.00256 * nodo.cos())
    .to_radians();
    let declinacion = (oblicuidad.sin() * longitud.sin()).asin();
    let y = (oblicuidad / 2.0).tan().powf(2.0);
    let l0 = longitud_media.to_radians();
    let ecuacion_tiempo = 4.0
        * (y * (2.0 * l0).sin() - 2.0 * excentricidad * anomalia.sin()
            + 4.0 * excentricidad * y * anomalia.sin() * (2.0 * l0).cos()
            - 0.5 * y * y * (4.0 * l0).sin()
            - 1.25 * excentricidad.powf(2.0) * (2.0 * anomalia).sin())
        .to_degrees();
    let minutos = hora * 60.0 + minuto + segundo / 60.0;
    let angulo_horario = (py::modulo(minutos + ecuacion_tiempo + 4.0 * lon, 1440.0) / 4.0 - 180.0).to_radians();
    let fi = lat.to_radians();
    let coseno = fi.sin() * declinacion.sin() + fi.cos() * declinacion.cos() * angulo_horario.cos();
    let elevacion = 90.0 - coseno.clamp(-1.0, 1.0).acos().to_degrees();
    let azimut = py::modulo(
        angulo_horario.sin().atan2(angulo_horario.cos() * fi.sin() - declinacion.tan() * fi.cos()).to_degrees() + 180.0,
        360.0,
    );
    (elevacion, azimut)
}

/// El día con menos sol del año en el hemisferio sur.
pub fn solsticio_invierno(anio: i32) -> NaiveDate {
    NaiveDate::from_ymd_opt(anio, 6, 21).expect("21 de junio")
}

pub struct Hora {
    pub hora: String,
    pub elevacion: f64,
    pub azimut: f64,
}

/// El sol de ese día cada media hora (hora de Chile), solo mientras está a más de 10°.
pub fn horas(lat: f64, lon: f64, dia: NaiveDate) -> Vec<Hora> {
    let mut salida = Vec::new();
    let inicio = dia.and_hms_opt(0, 0, 0).expect("medianoche");
    for k in 0..(24 * 60 / PASO_MINUTOS) {
        // como en Python: la hora de reloj avanza de a media hora y cada una se pasa a UTC con la zona de Chile
        let local = inicio + Duration::minutes(k * PASO_MINUTOS);
        let Some(con_zona) = Santiago.from_local_datetime(&local).earliest() else { continue };
        let (elevacion, azimut) = posicion(lat, lon, con_zona.with_timezone(&Utc));
        if elevacion >= ELEVACION_MINIMA {
            salida.push(Hora {
                hora: format!("{:02}:{:02}", local.hour(), local.minute()),
                elevacion: py::redondear(elevacion, 1),
                azimut: py::redondear(azimut, 1),
            });
        }
    }
    salida
}

/// Sombra en el suelo (metros, contra el reloj) de un prisma de esa planta y altura, con el sol en esa posición.
pub fn sombra(planta: &[Punto], altura_m: f64, elevacion: f64, azimut: f64) -> Vec<Punto> {
    let largo = altura_m / elevacion.to_radians().tan();
    let hacia = (azimut + 180.0).to_radians();
    let (dx, dy) = (largo * hacia.sin(), largo * hacia.cos());
    geo::envolvente(planta.iter().copied().chain(planta.iter().map(|&(x, y)| (x + dx, y + dy))))
}

pub fn largo_sombra(altura_m: f64, elevacion: f64) -> f64 {
    altura_m / elevacion.to_radians().tan()
}

pub fn anio_actual() -> i32 {
    Utc::now().year()
}
