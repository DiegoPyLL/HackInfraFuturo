/**
 * Pluma de partículas (modelo lagrangiano simple, ≈ ilustrativo). Sin Cesium: posiciones en metros en el marco local
 * de cada fuente (x este, y norte, z altura sobre el suelo de la fuente).
 *
 * Cada partícula sale de una chimenea, sube por su empuje (ascenso), viaja con el viento (que crece con la altura) y
 * se dispersa con turbulencia (velocidades de Ornstein-Uhlenbeck). Rebota en el suelo y bajo la capa de inversión
 * costera (~900 m), y se recicla al llegar a su edad máxima o a 15 km. La «concentración» relativa baja con la edad,
 * como baja en una pluma gaussiana al abrirse (σy·σz crece con la distancia).
 */

export interface FuentePluma {
  altura: number; // m sobre el suelo
  ascenso: number; // m de empuje térmico
  intensidad: number; // 0 = apagada en este escenario
  radio: number; // m: chimenea (pequeño) o área (faena, puerto)
}

export interface VientoPluma {
  vel: number; // m/s a 10 m
  dir: number; // grados, desde dónde sopla (225 = del suroeste)
}

const TECHO = 900; // capa de inversión de la costa norte
const DISTANCIA_MAX = 15000;
const EDAD_MAX = 2400; // s
const TL_H = 120; // escala de tiempo lagrangiana horizontal (s)
const TL_V = 40;
const TAU_ASCENSO = 80;
const T0 = 90; // s: edad en que la concentración cae a la mitad (aprox.)

/** Gaussiana estándar (Box-Muller). */
function normal(): number {
  return Math.sqrt(-2 * Math.log(1 - Math.random())) * Math.cos(2 * Math.PI * Math.random());
}

export class Pluma {
  readonly n: number;
  readonly x: Float32Array; readonly y: Float32Array; readonly z: Float32Array;
  readonly u: Float32Array; readonly v: Float32Array; readonly w: Float32Array;
  readonly edad: Float32Array;
  /** Índice de la fuente de cada partícula; -1 = sin usar en este escenario. */
  readonly fuente: Int16Array;
  private fuentes: FuentePluma[] = [];
  private maxIntensidad = 1;

  constructor(n: number) {
    this.n = n;
    this.x = new Float32Array(n); this.y = new Float32Array(n); this.z = new Float32Array(n);
    this.u = new Float32Array(n); this.v = new Float32Array(n); this.w = new Float32Array(n);
    this.edad = new Float32Array(n);
    this.fuente = new Int16Array(n).fill(-1);
  }

  /** Asigna partículas a las fuentes encendidas en escala ABSOLUTA: `referencia` es la intensidad total del escenario
   * más cargado, así sumar fuentes agrega humo y nunca adelgaza las plumas que ya estaban. Precalienta la pluma para
   * que aparezca ya formada. */
  configurar(fuentes: FuentePluma[], viento: VientoPluma, referencia?: number, precalentar = true): void {
    this.fuentes = fuentes;
    const encendidas = fuentes.map((f, i) => [i, f.intensidad] as const).filter(([, I]) => I > 0);
    const total = encendidas.reduce((s, [, I]) => s + I, 0);
    const ref = Math.max(referencia ?? total, total, 1e-6);
    this.maxIntensidad = Math.max(1e-6, ...fuentes.map((f) => f.intensidad));
    this.fuente.fill(-1);
    if (!total) return;
    const minimo = Math.min(80, Math.floor((this.n * 0.2) / encendidas.length));
    let k = 0;
    for (const [i, I] of encendidas) {
      const cuota = minimo + Math.floor((this.n * 0.75 * I) / ref);
      for (let j = 0; j < cuota && k < this.n; j++, k++) {
        this.fuente[k] = i;
        this.edad[k] = -Math.random() * EDAD_MAX; // nacimientos escalonados
        this.nacer(k);
      }
    }
    if (precalentar) for (let t = 0; t < EDAD_MAX; t += 40) this.paso(40, viento);
  }

  private nacer(k: number): void {
    const f = this.fuentes[this.fuente[k]];
    const a = Math.random() * 2 * Math.PI, r = f.radio * Math.sqrt(Math.random());
    this.x[k] = r * Math.cos(a); this.y[k] = r * Math.sin(a); this.z[k] = f.altura;
    this.u[k] = 0; this.v[k] = 0; this.w[k] = 0;
  }

  /** Avanza `dt` segundos de simulación. */
  paso(dt: number, viento: VientoPluma): void {
    const rad = (viento.dir * Math.PI) / 180;
    const ex = -Math.sin(rad), ey = -Math.cos(rad); // hacia dónde va el viento
    const sigH = 0.18 * viento.vel + 0.25, sigV = 0.08 * viento.vel + 0.15;
    const aH = Math.exp(-dt / TL_H), bH = sigH * Math.sqrt(1 - aH * aH);
    const aV = Math.exp(-dt / TL_V), bV = sigV * Math.sqrt(1 - aV * aV);
    for (let k = 0; k < this.n; k++) {
      const i = this.fuente[k];
      if (i < 0) continue;
      const e0 = this.edad[k];
      const e = (this.edad[k] = e0 + dt);
      if (e < 0) continue; // aún no nace
      if (e0 < 0) this.nacer(k);
      const f = this.fuentes[i];
      // perfil de viento: crece con la altura (ley potencia, atmósfera neutra)
      const V = viento.vel * Math.pow(Math.max(this.z[k], 2) / 10, 0.2);
      this.u[k] = aH * this.u[k] + bH * normal();
      this.v[k] = aH * this.v[k] + bH * normal();
      this.w[k] = aV * this.w[k] + bV * normal();
      const empuje = (f.ascenso / TAU_ASCENSO) * Math.exp(-e / TAU_ASCENSO);
      this.x[k] += (V * ex + this.u[k]) * dt;
      this.y[k] += (V * ey + this.v[k]) * dt;
      let z = this.z[k] + (this.w[k] + empuje) * dt;
      if (z < 0) { z = -z; this.w[k] = -this.w[k]; }
      if (z > TECHO) { z = 2 * TECHO - z; this.w[k] = -this.w[k]; }
      this.z[k] = z;
      if (e > EDAD_MAX || this.x[k] * this.x[k] + this.y[k] * this.y[k] > DISTANCIA_MAX * DISTANCIA_MAX) {
        this.edad[k] = 0;
        this.nacer(k);
      }
    }
  }

  /** Concentración relativa 0..1 de la partícula k (0 si no está activa). */
  concentracion(k: number): number {
    const i = this.fuente[k];
    if (i < 0 || this.edad[k] < 0) return 0;
    const I = this.fuentes[i].intensidad / this.maxIntensidad;
    return I * Math.pow(T0 / (T0 + this.edad[k]), 1.2);
  }

  activa(k: number): boolean {
    return this.fuente[k] >= 0 && this.edad[k] >= 0;
  }
}

/** Rampa secuencial de un tono (naranja): de poco a mucho. Sobre imagen satelital oscura se invierte el ancla. */
export const RAMPA_CLARA = ["#fde0c5", "#f9b27f", "#f47230", "#c9501a", "#8f3208"];
export const RAMPA_OSCURA = [...RAMPA_CLARA].reverse();
