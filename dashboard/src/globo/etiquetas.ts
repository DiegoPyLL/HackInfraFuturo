import {
  Cartesian2, Cartesian3, Cartographic, Color, DistanceDisplayCondition, Entity, LabelStyle, SceneMode, SceneTransforms,
  VerticalOrigin, type DataSource, type Label, type LabelCollection, type Viewer,
} from "cesium";

/**
 * Las etiquetas del globo las escribe la página, no Cesium.
 *
 * Cesium dibuja el texto dentro de la imagen 3D, y esa imagen tiene menos píxeles que la pantalla cuando la pantalla
 * es muy densa (ambiente.ts la deja en 1,5× para no ahogar una tarjeta integrada). En una pantalla al 200 % el
 * navegador estiraba esa imagen y los nombres de las comunas se veían dentados y borrosos.
 *
 * Por eso cada entidad sigue teniendo su `label` de Cesium, pero transparente: Cesium la usa solo para saber dónde va
 * (pegada al suelo, con su desfase y su distancia máxima). Encima del mapa, `CapaEtiquetas` escribe el texto en HTML,
 * con la letra de la app y tan nítido como el resto de la página.
 */
export function etiqueta(texto: string, lejos = 14000) {
  return {
    // transparente del todo: Cesium no la pinta ni la detecta al tocar (su shader descarta lo que tiene alfa 0)
    text: texto, font: "600 13px \"Bricolage Grotesque\", system-ui, sans-serif", fillColor: Color.TRANSPARENT, style: LabelStyle.FILL,
    showBackground: false, verticalOrigin: VerticalOrigin.BOTTOM, pixelOffset: new Cartesian2(0, -12),
    distanceDisplayCondition: new DistanceDisplayCondition(0, lejos), disableDepthTestDistance: Number.POSITIVE_INFINITY,
  };
}

/**
 * Si dos etiquetas chocan en pantalla, se ve la de más prioridad (y, a igual prioridad, la que ya se veía y después la
 * más cercana a la cámara). Las demás se esconden hasta que haya espacio; su dato sigue en la ficha al tocarlas.
 * En Mejillones, por ejemplo, «Jardín Infantil Integra» y «Juan José Latorre» están a 400 m y sus etiquetas de NO₂
 * quedaban una encima de la otra. Las de fuentes sin prioridad (la de «Tu cuadra») se ven siempre.
 */
const PRIORIDAD: Record<string, number> = {
  lugar: 5, lugares: 4, inicio: 4, "aire:sinca": 3, "aire:fuentes": 2, comunas: 1,
};
const SIEMPRE = 100;

type Caja = [number, number, number, number]; // izquierda, arriba, derecha, abajo (px)

const choca = (a: Caja, b: Caja) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];

type Item = { el: HTMLDivElement; texto: string; ancho: number; alto: number; visible: boolean };

const delante = new Cartesian3();
const suelo = new Cartographic();

/**
 * Dónde va la etiqueta en la pantalla.
 *
 * Una etiqueta pegada al suelo Cesium la baja hasta la malla que tenga cargada en ese lugar. Fuera de la vista solo
 * están las teselas 3D más gruesas, que son planas y cruzan por debajo de la curva de la Tierra: en «Tu cuadra» de
 * Ñuñoa, «Vitacura» quedaba a 25 km bajo tierra y, mirando desde arriba, caía en medio del círculo (lo mismo Maipú
 * o Lo Espejo en las esquinas). Si quedó tan hundida, va a la altura del mar: así cae en su lugar, aunque sea fuera
 * de la pantalla. En Chile no hay tierra a más de 500 m bajo el nivel del mar.
 */
function enPantalla(l: Label, escena: Viewer["scene"]): Cartesian2 | undefined {
  const pegada = (l as unknown as { _actualClampedPosition?: Cartesian3 })._actualClampedPosition;
  const altura = pegada ? escena.globe.ellipsoid.cartesianToCartographic(pegada, suelo)?.height : undefined;
  if (altura === undefined || altura > -500) return l.computeScreenSpacePosition(escena);
  const punto = SceneTransforms.worldToWindowCoordinates(escena, l.position);
  if (punto) { punto.x += l.pixelOffset.x; punto.y += l.pixelOffset.y; }
  return punto;
}

export class CapaEtiquetas {
  private items = new Map<Entity, Item>();
  /** Las que se ven en el último cuadro, en el orden en que se pusieron: para saber qué etiqueta se tocó. */
  private puestas: { ent: Entity; caja: Caja }[] = [];

  constructor(private v: Viewer, private capa: HTMLElement) {}

  /** Pone cada etiqueta en su lugar. Va después de cada cuadro que dibuja Cesium. */
  pintar(): void {
    const v = this.v;
    if (v.isDestroyed()) return;
    const escena = v.scene;
    const camara = v.camera.positionWC, mira = v.camera.directionWC;
    const en3d = escena.mode === SceneMode.SCENE3D;
    const ancho = escena.canvas.clientWidth, alto = escena.canvas.clientHeight;
    const candidatas: { ent: Entity; item: Item; x: number; y: number; prioridad: number; distancia: number }[] = [];
    const vistas = new Set<Entity>();
    const nuevas: Item[] = [];

    const fuentes: DataSource[] = [v.dataSourceDisplay.defaultDataSource];
    for (let i = 0; i < v.dataSources.length; i++) fuentes.push(v.dataSources.get(i));
    // (también las escondidas: sus etiquetas se esconden, pero no se borran)
    for (const ds of fuentes) {
      if (!ds.show) continue;
      const nombre = ds.name ?? ""; // hay fuentes sin nombre (p. ej. un GeoJsonDataSource creado sin él)
      const prioridad = PRIORIDAD[nombre] ?? (nombre.startsWith("capa:") ? 1 : SIEMPRE);
      // Cesium guarda las etiquetas de las entidades en la colección de su agrupador (no tiene un acceso público)
      const coleccion = (ds.clustering as unknown as { _labelCollection?: LabelCollection })._labelCollection;
      if (!coleccion || coleccion.isDestroyed()) continue;
      for (let i = 0; i < coleccion.length; i++) {
        const l = coleccion.get(i);
        const ent = l.id;
        if (!l.show || !(ent instanceof Entity) || !l.text) continue; // las que Cesium no mostraría
        const distancia = en3d ? Cartesian3.distance(camara, l.position) : v.camera.positionCartographic.height;
        const ddc = l.distanceDisplayCondition;
        if (ddc && (distancia < ddc.near || distancia > ddc.far)) continue;
        if (en3d && Cartesian3.dot(Cartesian3.subtract(l.position, camara, delante), mira) <= 0) continue; // a la espalda
        const punto = enPantalla(l, escena); // con el suelo bajo ella y su desfase
        if (!punto || !Number.isFinite(punto.x) || !Number.isFinite(punto.y)) continue;
        if (punto.x < -400 || punto.x > ancho + 400 || punto.y < -10 || punto.y > alto + 200) continue; // fuera de la vista
        let item = this.items.get(ent);
        if (!item) {
          const el = document.createElement("div");
          el.className = "globo-etiqueta";
          el.hidden = true;
          this.capa.appendChild(el);
          item = { el, texto: "", ancho: 0, alto: 0, visible: false };
          this.items.set(ent, item);
        }
        if (item.texto !== l.text) {
          item.texto = l.text;
          item.el.textContent = l.text;
          nuevas.push(item);
        }
        vistas.add(ent);
        candidatas.push({ ent, item, x: punto.x, y: punto.y, prioridad, distancia });
      }
    }

    // medir las nuevas de una vez (una sola pasada de diseño del navegador)
    for (const it of nuevas) { it.el.style.visibility = "hidden"; it.el.hidden = false; }
    for (const it of nuevas) { it.ancho = it.el.offsetWidth; it.alto = it.el.offsetHeight; }
    for (const it of nuevas) { it.el.style.visibility = ""; it.el.hidden = !it.visible; }

    candidatas.sort((a, b) => b.prioridad - a.prioridad || Number(b.item.visible) - Number(a.item.visible)
                              || a.distancia - b.distancia);
    const puestas: { ent: Entity; caja: Caja }[] = [];
    for (const c of candidatas) {
      // ancladas abajo al centro, como las dejaba Cesium (VerticalOrigin.BOTTOM)
      const izq = Math.round(c.x - c.item.ancho / 2), arriba = Math.round(c.y - c.item.alto);
      const caja: Caja = [izq, arriba, izq + c.item.ancho, arriba + c.item.alto];
      const mostrar = c.prioridad === SIEMPRE || !puestas.some((p) => choca(p.caja, caja));
      if (mostrar) {
        puestas.push({ ent: c.ent, caja });
        c.item.el.style.transform = `translate(${izq}px, ${arriba}px)`;
      }
      if (c.item.visible !== mostrar) { c.item.visible = mostrar; c.item.el.hidden = !mostrar; }
    }
    this.puestas = puestas;

    // las que ya no están: se esconden; las de entidades que se fueron del globo, se borran
    const vivas = new Set(fuentes.map((ds) => ds.entities));
    for (const [ent, item] of this.items) {
      if (vistas.has(ent)) continue;
      if (item.visible) { item.visible = false; item.el.hidden = true; }
      if (!vivas.has(ent.entityCollection) || !ent.entityCollection.contains(ent)) {
        item.el.remove();
        this.items.delete(ent);
      }
    }
  }

  /** La entidad de la etiqueta que queda bajo un punto de la pantalla (la de arriba, si hay dos). */
  entidadEn(x: number, y: number): Entity | undefined {
    for (let i = this.puestas.length - 1; i >= 0; i--) {
      const [izq, arriba, der, abajo] = this.puestas[i].caja;
      if (x >= izq && x <= der && y >= arriba && y <= abajo) return this.puestas[i].ent;
    }
    return undefined;
  }

  destruir(): void {
    for (const item of this.items.values()) item.el.remove();
    this.items.clear();
    this.puestas = [];
  }
}
