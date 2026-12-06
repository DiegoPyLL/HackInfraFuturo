import { Cartesian3, ConstantProperty, SceneTransforms, type Cartesian2, type Entity, type Viewer } from "cesium";

/**
 * Etiquetas que no se pisan: si dos chocan en pantalla, se ve la de más prioridad (y, a igual prioridad, la más
 * cercana a la cámara). Las demás se esconden hasta que haya espacio; su dato sigue en la ficha al tocarlas.
 * En Mejillones, por ejemplo, «Jardín Infantil Integra» y «Juan José Latorre» están a 400 m y sus etiquetas de NO₂
 * quedaban una encima de la otra.
 */
const PRIORIDAD: Record<string, number> = {
  lugar: 5, lugares: 4, inicio: 4, "aire:sinca": 3, "aire:fuentes": 2, comunas: 1,
};

type Caja = [number, number, number, number]; // izquierda, arriba, derecha, abajo (px)

const choca = (a: Caja, b: Caja) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];

/** Caja aproximada de una etiqueta anclada abajo al centro (como las del globo: 13 px, con fondo). */
function caja(punto: Cartesian2, texto: string, desfase?: Cartesian2): Caja {
  const lineas = texto.split("\n");
  const ancho = Math.max(...lineas.map((l) => l.length)) * 7.4 + 14;
  const alto = lineas.length * 17 + 8;
  const x = punto.x + (desfase?.x ?? 0), y = punto.y + (desfase?.y ?? 0);
  return [x - ancho / 2, y - alto, x + ancho / 2, y];
}

/** Recalcula qué etiquetas se ven. Devuelve true si cambió alguna (hay que volver a dibujar). */
export function ordenarEtiquetas(v: Viewer): boolean {
  const t = v.clock.currentTime;
  const camara = v.camera.positionWC;
  const candidatas: { ent: Entity; prioridad: number; distancia: number; caja: Caja }[] = [];
  for (let i = 0; i < v.dataSources.length; i++) {
    const ds = v.dataSources.get(i);
    const nombre = ds.name ?? ""; // hay fuentes sin nombre (p. ej. un GeoJsonDataSource creado sin él)
    const prioridad = PRIORIDAD[nombre] ?? (nombre.startsWith("capa:") ? 1 : undefined);
    if (prioridad === undefined || !ds.show) continue;
    for (const ent of ds.entities.values) {
      const etiqueta = ent.label;
      if (!etiqueta || !ent.show) continue;
      const pos = ent.position?.getValue(t);
      if (!pos) continue;
      const distancia = Cartesian3.distance(camara, pos);
      const ddc = etiqueta.distanceDisplayCondition?.getValue(t);
      if (ddc && (distancia < ddc.near || distancia > ddc.far)) continue; // Cesium ya la esconde por distancia
      const punto = SceneTransforms.worldToWindowCoordinates(v.scene, pos);
      if (!punto) continue;
      candidatas.push({ ent, prioridad, distancia,
                        caja: caja(punto, String(etiqueta.text?.getValue(t) ?? ""), etiqueta.pixelOffset?.getValue(t)) });
    }
  }
  candidatas.sort((a, b) => b.prioridad - a.prioridad || a.distancia - b.distancia);
  const puestas: Caja[] = [];
  let cambio = false;
  for (const c of candidatas) {
    const mostrar = !puestas.some((p) => choca(p, c.caja));
    if (mostrar) puestas.push(c.caja);
    const etiqueta = c.ent.label!;
    if ((etiqueta.show?.getValue(t) ?? true) !== mostrar) {
      etiqueta.show = new ConstantProperty(mostrar);
      cambio = true;
    }
  }
  return cambio;
}
