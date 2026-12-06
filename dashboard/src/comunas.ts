import { miles } from "./componentes/comun";
import type { EstiloComuna, FeatureComuna, IndicadorComunas, PropsComuna } from "./tipos";

/**
 * Escala divergente de las comunas (#128): percentil nacional en 5 clases, de peor (rojo) a mejor (azul), con gris al
 * medio («cerca de la mediana»). Azul: rampa secuencial documentada de la skill dataviz (pasos 250 y 550). Rojo: los
 * mismos L y C en OKLCH, en el tono del rojo documentado. Validado con dataviz/scripts/validate_palette.js: cada brazo
 * pasa --ordinal; los 5 pasos con --pairs all pasan CVD (ΔE 13,5 claro / 9,9 oscuro) y el piso de visión normal
 * (18,5 / 18,3). El contraste bajo 3:1 de los tonos suaves se compensa con nombres en el globo y la lista de comunas.
 */
export const ESCALA = {
  claro: ["#af3535", "#ee9b94", "#efefef", "#84b9f3", "#1b64be"],
  oscuro: ["#ee9b97", "#af353a", "#383838", "#1b64be", "#84b9f3"],
} as const;
export const RANGOS = ["0–20", "20–40", "40–60", "60–80", "80–100"] as const;

/**
 * Escala secuencial del precio de la vivienda: un solo tono (naranjo, el segundo de la paleta categórica, porque el
 * azul ya lo usa la escala divergente), de más barata (claro) a más cara (oscuro). L en OKLCH en pasos iguales, tono
 * de #f47230. Validado con dataviz/scripts/validate_palette.js --ordinal en claro (borde 2,1:1 sobre #ffffff) y en
 * oscuro (2,4:1 sobre #191919), donde la rampa se invierte para que lo caro sea lo que más resalta. Entre pasos
 * vecinos el ΔE es de unos 11: los nombres en el globo y la lista de comunas acompañan al color.
 */
export const ESCALA_PRECIO = {
  claro: ["#ef9d79", "#e1713b", "#c74800", "#a02d00", "#7f0000"],
  oscuro: ["#a02d00", "#c94a00", "#e5743e", "#f4a27d", "#f7d2c2"],
} as const;

export function escalaDe(ind: IndicadorComunas | undefined, oscuro: boolean): readonly string[] {
  if (ind?.escala === "secuencial") return oscuro ? ESCALA_PRECIO.oscuro : ESCALA_PRECIO.claro;
  return oscuro ? ESCALA.oscuro : ESCALA.claro;
}

/** Página que explica el cálculo del índice (src/indice/Indice.tsx), con la comuna de ejemplo. */
export function enlaceIndice(comuna?: string): string {
  return `${import.meta.env.BASE_URL}indice${comuna ? `?${new URLSearchParams({ comuna })}` : ""}`;
}

/** Cómo leer el percentil del indicador elegido. */
export function lectura(ind: IndicadorComunas | undefined): string {
  return ind?.escala === "secuencial" ? "más alto, más cara" : "más es mejor";
}

export type Delimitar = "todas" | "mejores" | "peores" | "rango";
export const CUANTAS = 5;

/** Cuántas van en «las mejores» y «las peores»: 5, o la mitad si hay menos de 10 (para que no se repitan). */
export function cuantas(conDato: number): number {
  return Math.min(CUANTAS, Math.floor(conDato / 2));
}

export function clase(percentil: number): number {
  return percentil < 20 ? 0 : percentil < 40 ? 1 : percentil <= 60 ? 2 : percentil <= 80 ? 3 : 4;
}

/** Percentil nacional (0 a 100, más es mejor) del indicador elegido, o null si la comuna no tiene dato. */
export function percentil(p: PropsComuna, ind: IndicadorComunas): number | null {
  if (ind.tipo === "total") return p.rangos.puntaje ?? null;
  if (ind.tipo === "dimension") return p.rangos[ind.id.slice(4)] ?? null;
  return p.percentiles[ind.id] ?? null;
}

export function valor(p: PropsComuna, ind: IndicadorComunas): number | null {
  if (ind.tipo === "total") return p.puntaje;
  if (ind.tipo === "dimension") return p.dimensiones[ind.id.slice(4)] ?? null;
  return p.valores[ind.id] ?? null;
}

export function textoValor(p: PropsComuna, ind: IndicadorComunas): string {
  const v = valor(p, ind);
  if (v === null || v === undefined) return "Sin dato";
  if (ind.unidad === "%") return `${miles(v, 1)} %`;
  if (ind.unidad.startsWith("$/")) return `$${miles(v, 0)}${ind.unidad.slice(1)}`;
  if (ind.unidad === "puntos") return `${v > 0 ? "+" : ""}${miles(v, 0)} puntos`;
  if (ind.tipo !== "indicador") return `${miles(v, 0)} de 100`;
  return `${miles(v, Math.abs(v) < 100 ? 1 : 0)} ${ind.unidad}`;
}

/** «más seguras / menos seguras» cuando el indicador es de seguridad; si no, «mejor / peor ubicadas». */
export function palabras(ind: IndicadorComunas): { mejor: string; peor: string } {
  if (ind.escala === "secuencial") return { mejor: "más caras", peor: "más baratas" };
  if (ind.id === "calidad_precio") return { mejor: "que más rinden por su precio", peor: "que menos rinden por su precio" };
  const seguridad = ind.id === "dim:seguridad" || ind.dimension === "seguridad";
  return seguridad ? { mejor: "más seguras", peor: "menos seguras" } : { mejor: "mejor ubicadas", peor: "peor ubicadas" };
}

export function sinTildes(s: string): string {
  return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
}

/** Centro aproximado (el de la caja de su parte mayor) y un tamaño para encuadrar la comuna con la cámara. */
export function centro(f: FeatureComuna): { lat: number; lon: number; distancia: number } {
  const partes = f.geometry.type === "Polygon" ? [f.geometry.coordinates] : f.geometry.coordinates;
  const caja = (anillo: number[][]) => {
    const xs = anillo.map((c) => c[0]), ys = anillo.map((c) => c[1]);
    return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
  };
  const [w, s, e, n] = partes.map((p) => caja(p[0])).sort((a, b) => (b[2] - b[0]) * (b[3] - b[1]) - (a[2] - a[0]) * (a[3] - a[1]))[0];
  const km = Math.max((e - w) * 95, (n - s) * 111);
  return { lat: (s + n) / 2, lon: (w + e) / 2, distancia: Math.max(4000, km * 2600) };
}

export interface Resultado {
  estilo: Record<string, EstiloComuna>;
  orden: PropsComuna[];   // las del ámbito con dato, de mejor a peor
  sinDato: PropsComuna[];
}

/** Color, lugar en el ámbito y si cada comuna queda dentro del filtro («delimitar»). */
export function estilos(features: FeatureComuna[], ind: IndicadorComunas, delimitar: Delimitar,
                        rango: [number, number], oscuro: boolean): Resultado {
  const escala = escalaDe(ind, oscuro);
  const props = features.map((f) => f.properties);
  const orden = props.filter((p) => percentil(p, ind) !== null)
    .sort((a, b) => percentil(b, ind)! - percentil(a, ind)! || a.comuna.localeCompare(b.comuna, "es"));
  const sinDato = props.filter((p) => percentil(p, ind) === null);
  const puesto = new Map(orden.map((p, i) => [p.cut, i + 1]));
  const k = cuantas(orden.length);
  const mejores = new Set(orden.slice(0, k).map((p) => p.cut));
  const peores = new Set(k ? orden.slice(-k).map((p) => p.cut) : []);
  const estilo: Record<string, EstiloComuna> = {};
  for (const p of props) {
    const pct = percentil(p, ind);
    const dentro = delimitar === "todas" ? true
      : delimitar === "mejores" ? mejores.has(p.cut)
      : delimitar === "peores" ? peores.has(p.cut)
      : pct !== null && pct >= rango[0] && pct <= rango[1];
    estilo[p.cut] = {
      color: pct === null ? null : escala[clase(pct)], dentro, percentil: pct, valor: textoValor(p, ind),
      etiqueta: dentro && (delimitar !== "todas" || props.length <= 12), puesto: puesto.get(p.cut) ?? null, de: orden.length,
    };
  }
  return { estilo, orden, sinDato };
}
