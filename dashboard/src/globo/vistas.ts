import { createWorldImageryAsync, ImageryLayer, IonWorldImageryStyle } from "cesium";

/**
 * Las vistas del mapa. La foto aérea se ve bien desde lejos, pero de cerca se pone borrosa: es lo que da su
 * resolución (unos 30 a 60 cm por píxel en las ciudades). Un mapa de calles se dibuja nítido a cualquier distancia y
 * trae los nombres. Por eso se puede elegir:
 *
 * - **Satélite**: la foto aérea (la de siempre).
 * - **Satélite con nombres**: la misma foto, con las calles y sus nombres encima.
 * - **Calles**: el mapa de calles, sin foto. Con los edificios encima queda como una maqueta.
 *
 * Las tres son las imágenes mundiales de Cesium ion (Bing Maps), con la misma llave que ya usa el globo: no hace falta
 * otra cuenta. (Los mapas base de CARTO, que no pedían llave, ahora devuelven «API key required».) La elección se
 * recuerda en el navegador.
 */
export type Vista = "satelite" | "hibrido" | "calles";

export const VISTAS: { id: Vista; nombre: string; detalle: string }[] = [
  { id: "satelite", nombre: "Satélite", detalle: "La foto aérea" },
  { id: "hibrido", nombre: "Satélite con nombres", detalle: "La foto, con las calles encima" },
  { id: "calles", nombre: "Calles", detalle: "Nítido de cerca" },
];

const CLAVE = "lqv:vista-mapa:v2";

export function leerVista(): Vista {
  try {
    const v = window.localStorage.getItem(CLAVE);
    return VISTAS.some((x) => x.id === v) ? (v as Vista) : "satelite";
  } catch { return "satelite"; }
}

export function guardarVista(v: Vista): void {
  try { window.localStorage.setItem(CLAVE, v); } catch { /* modo privado: no se recuerda */ }
}

/** La capa de una vista que no es la foto sola. */
export function capaVista(v: Exclude<Vista, "satelite">): ImageryLayer {
  const estilo = v === "calles" ? IonWorldImageryStyle.ROAD : IonWorldImageryStyle.AERIAL_WITH_LABELS;
  return ImageryLayer.fromProviderAsync(createWorldImageryAsync({ style: estilo }));
}
