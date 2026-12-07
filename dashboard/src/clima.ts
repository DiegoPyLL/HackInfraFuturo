import { miles } from "./componentes/comun";
import { ESCALA, ESCALA_PRECIO } from "./comunas";
import type { ClimaComuna, ClimaMapa, EstiloComuna, FeatureComuna, VariableClima } from "./tipos";

/**
 * Colores del clima, en 5 clases por los cortes de cada variable (hif/zona/clima.py).
 * - Lluvia y nieve: un solo tono azul, de poco (claro) a mucho (oscuro); en modo oscuro la rampa se invierte para que
 *   lo que más llueve sea lo que más resalta. Pasos 250 a 700 y 600 a 100 de la rampa azul documentada de la skill
 *   dataviz, validados con validate_palette.js --ordinal (borde 2,06:1 sobre #ffffff y 2,51:1 sobre #191919).
 * - Temperatura: la escala divergente de las comunas al revés (frío azul, templado gris, calor rojo).
 * - Viento y UV: la rampa naranja del precio de la vivienda (ya validada), de menos a más.
 */
export const AZUL = { claro: ["#84b9f3", "#519ced", "#2370cd", "#1757ac", "#0e3d7e"],
               oscuro: ["#1757ac", "#2370cd", "#519ced", "#84b9f3", "#cce3fd"] } as const;

export function escalaClima(v: VariableClima, oscuro: boolean): readonly string[] {
  if (v.escala === "lluvia" || v.escala === "nieve") return oscuro ? AZUL.oscuro : AZUL.claro;
  if (v.escala === "temperatura") return [...(oscuro ? ESCALA.oscuro : ESCALA.claro)].reverse();
  return oscuro ? ESCALA_PRECIO.oscuro : ESCALA_PRECIO.claro;
}

/** Textos de la leyenda: «< 10», «10–30», …, «≥ 70». */
export function rangosClima(v: VariableClima): string[] {
  const c = v.cortes.map((x) => miles(x, x < 1 ? 1 : 0));
  return [`< ${c[0]}`, ...c.slice(1).map((x, i) => `${c[i]}–${x}`), `≥ ${c[c.length - 1]}`];
}

export function claseClima(valor: number, v: VariableClima): number {
  const i = v.cortes.findIndex((c) => valor < c);
  return i === -1 ? v.cortes.length : i;
}

/** Día elegido: 0 = hoy … 6; SEMANA = los 7 días juntos (suma de lluvia y nieve, máximo o mínimo de lo demás). */
export const SEMANA = -1;

export function valorClima(c: ClimaComuna, v: VariableClima, dia: number): number | null {
  const serie = (c[v.id] as (number | null)[] | undefined) ?? [];
  if (dia !== SEMANA) return serie[dia] ?? null;
  const hay = serie.filter((x): x is number => x !== null && x !== undefined);
  if (!hay.length) return null;
  if (v.id === "lluvia_mm" || v.id === "nieve") return Math.round(hay.reduce((a, b) => a + b, 0) * 10) / 10;
  return v.id === "temp_min" ? Math.min(...hay) : Math.max(...hay);
}

export function textoClima(valor: number | null, v: VariableClima): string {
  if (valor === null) return "Sin dato";
  if (v.id === "uv") return `UV ${miles(valor, 0)}`;
  const decimales = v.unidad === "°C" || v.unidad === "mm" || v.unidad === "cm" ? 1 : 0;
  return `${miles(valor, decimales)}${v.unidad === "%" ? " %" : ` ${v.unidad}`}`;
}

const DIAS_SEMANA = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];

/** «Hoy», «Mañana», «mié 9»… a partir de la fecha ISO del pronóstico (día local de Chile). */
export function nombreDia(fechas: string[], dia: number): string {
  if (dia === SEMANA) return "Próximos 7 días";
  if (dia === 0) return "Hoy";
  if (dia === 1) return "Mañana";
  const f = fechas[dia];
  if (!f) return `Día ${dia + 1}`;
  const d = new Date(`${f}T12:00:00`);
  return `${DIAS_SEMANA[d.getDay()]} ${d.getDate()}`;
}

/** Qué palabra usar en el ranking: «Dónde más llueve», «Dónde hará más calor»… */
export function tituloRanking(v: VariableClima): string {
  return ({ lluvia_prob: "Más probabilidad de lluvia", lluvia_mm: "Dónde más lloverá", temp_max: "Dónde hará más calor",
            temp_min: "Las noches más frías", rafagas: "Viento más fuerte", nieve: "Dónde más nevará",
            uv: "UV más alto" } as Record<string, string>)[v.id] ?? v.nombre;
}

export type FiltroClima = "todas" | "desde" | "hasta";

export interface ResultadoClima {
  estilo: Record<string, EstiloComuna>;
  orden: { cut: string; comuna: string; valor: number }[]; // las del filtro con dato, de más a menos (temp_min: de menos a más)
  dentro: number;
}

/** Color de cada comuna y si queda dentro del filtro (todas, desde un umbral, hasta un umbral). */
export function estilosClima(features: FeatureComuna[], mapa: ClimaMapa, v: VariableClima, dia: number,
                             filtro: FiltroClima, umbral: number, oscuro: boolean): ResultadoClima {
  const escala = escalaClima(v, oscuro);
  const estilo: Record<string, EstiloComuna> = {};
  const orden: ResultadoClima["orden"] = [];
  for (const f of features) {
    const { cut, comuna } = f.properties;
    const c = mapa.comunas[cut];
    const valor = c ? valorClima(c, v, dia) : null;
    const dentro = filtro === "todas" ? true
      : valor !== null && (filtro === "desde" ? valor >= umbral : valor <= umbral);
    if (dentro && valor !== null) orden.push({ cut, comuna, valor });
    estilo[cut] = { color: valor === null ? null : escala[claseClima(valor, v)], dentro, percentil: null,
                    valor: textoClima(valor, v), etiqueta: dentro && filtro !== "todas", puesto: null, de: features.length };
  }
  const menorPrimero = v.id === "temp_min";
  orden.sort((a, b) => (menorPrimero ? a.valor - b.valor : b.valor - a.valor) || a.comuna.localeCompare(b.comuna, "es"));
  // con muchas comunas dentro del filtro los nombres se amontonan: solo se rotulan si son pocas
  if (orden.length > 25) for (const e of Object.values(estilo)) e.etiqueta = false;
  return { estilo, orden, dentro: orden.length };
}

/** Umbral por omisión al elegir «desde» o «hasta»: el corte del medio de la escala (p. ej. 50 % de lluvia). */
export function umbralInicial(v: VariableClima): number {
  return v.cortes[Math.floor(v.cortes.length / 2)];
}

/** Hasta dónde llega el deslizador del umbral, con un tope razonable por variable. */
export function topeUmbral(v: VariableClima): { min: number; max: number; paso: number } {
  return ({ lluvia_prob: { min: 0, max: 100, paso: 5 }, lluvia_mm: { min: 0, max: 80, paso: 1 },
            temp_max: { min: -10, max: 40, paso: 1 }, temp_min: { min: -20, max: 25, paso: 1 },
            rafagas: { min: 0, max: 140, paso: 5 }, nieve: { min: 0, max: 60, paso: 1 },
            uv: { min: 0, max: 16, paso: 1 } } as Record<string, { min: number; max: number; paso: number }>)[v.id]
    ?? { min: 0, max: 100, paso: 1 };
}
