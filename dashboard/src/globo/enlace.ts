// El enlace recuerda lo que la persona está mirando: la cámara del globo y el punto de «Tu cuadra».
// Va en el fragmento (#v=…&p=…): no viaja al servidor y no recarga la página al cambiar.
//
//   #v=-33.4383,-70.6469,1800,-35,40   cámara: latitud, longitud, altura en metros, rumbo e inclinación en grados
//   &p=-33.4520,-70.6830,500           «Tu cuadra»: latitud, longitud y radio en metros

export interface Vista { lat: number; lon: number; alto: number; rumbo: number; inclinacion: number }
export interface PuntoEnlace { lat: number; lon: number; radio: number }

function numeros(texto: string | null, cuantos: number): number[] | null {
  if (!texto) return null;
  const n = texto.split(",").map(Number);
  return n.length === cuantos && n.every(Number.isFinite) ? n : null;
}

const enRango = (lat: number, lon: number) => Math.abs(lat) <= 90 && Math.abs(lon) <= 180;

export function leerEnlace(fragmento: string = window.location.hash): { vista?: Vista; punto?: PuntoEnlace } {
  const q = new URLSearchParams(fragmento.replace(/^#/, ""));
  const v = numeros(q.get("v"), 5);
  const p = numeros(q.get("p"), 3);
  return {
    vista: v && enRango(v[0], v[1]) && v[2] > 0 && v[2] < 4e7 && v[4] <= 0 && v[4] >= -90
      ? { lat: v[0], lon: v[1], alto: v[2], rumbo: v[3], inclinacion: v[4] } : undefined,
    punto: p && enRango(p[0], p[1]) && p[2] >= 100 && p[2] <= 1500 ? { lat: p[0], lon: p[1], radio: Math.round(p[2]) } : undefined,
  };
}

/** Cambia una parte del enlace y deja el resto. `null` la quita. No agrega una entrada al historial. */
export function escribirEnlace(cambios: { vista?: Vista | null; punto?: PuntoEnlace | null }): void {
  const q = new URLSearchParams(window.location.hash.replace(/^#/, ""));
  if (cambios.vista !== undefined) {
    const v = cambios.vista;
    if (v) q.set("v", [v.lat.toFixed(5), v.lon.toFixed(5), Math.round(v.alto), Math.round(v.rumbo), Math.round(v.inclinacion)].join(","));
    else q.delete("v");
  }
  if (cambios.punto !== undefined) {
    const p = cambios.punto;
    if (p) q.set("p", [p.lat.toFixed(5), p.lon.toFixed(5), p.radio].join(","));
    else q.delete("p");
  }
  // las comas se leen mejor sin codificar, y son válidas en un fragmento
  const fragmento = q.toString().replace(/%2C/g, ",");
  const destino = `${window.location.pathname}${window.location.search}${fragmento ? `#${fragmento}` : ""}`;
  if (destino !== `${window.location.pathname}${window.location.search}${window.location.hash}`) {
    window.history.replaceState(window.history.state, "", destino);
  }
}
