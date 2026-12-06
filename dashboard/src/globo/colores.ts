import type { EstacionAire, ParametroAire } from "../tipos";

/** Colores de estado (bueno · aviso · serio), siempre con su etiqueta de % de la norma. Sin Cesium: van al bundle inicial. */
export const STATUS = { bueno: "#1f9d55", aviso: "#f2a600", serio: "#dc3c3d" };

export function colorNorma(r: number): string {
  return r >= 1 ? STATUS.serio : r >= 0.5 ? STATUS.aviso : STATUS.bueno;
}

/** El parámetro que manda en una estación: el vigente más cerca de su norma. */
export function principal(e: EstacionAire): ParametroAire | undefined {
  return e.parametros.filter((p) => p.vigente && p.razon_norma !== null)
    .sort((a, b) => (b.razon_norma ?? 0) - (a.razon_norma ?? 0))[0];
}
