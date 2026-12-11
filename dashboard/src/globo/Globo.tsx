import "cesium/Build/Cesium/Widgets/widgets.css";
import {
  BlendOption, BoundingSphere, Cartesian2, Cartesian3, Cartographic, Cesium3DTileset, Color, ColorMaterialProperty,
  ConstantProperty,
  createGooglePhotorealistic3DTileset, createOsmBuildingsAsync, CustomDataSource, defined,
  Ellipsoid, EllipsoidalOccluder, Entity, GeoJsonDataSource, HeadingPitchRange, HeightReference, ImageryLayer, Ion, JulianDate,
  Math as CMath, Matrix4, OpenStreetMapImageryProvider, PointPrimitive, PointPrimitiveCollection, PolygonHierarchy,
  PolylineDashMaterialProperty, PolylineOutlineMaterialProperty, Rectangle, sampleTerrainMostDetailed, ScreenSpaceEventHandler, ScreenSpaceEventType,
  SingleTileImageryProvider, Terrain, Transforms, Viewer,
} from "cesium";
import type { DataSource } from "cesium";
import { useEffect, useMemo, useRef, useState } from "react";
import { nombreDia, SEMANA, textoClima, valorClima } from "../clima";
import { enlaceIndice, lectura } from "../comunas";
import { COLOR_PROTEGIDA, ESTADO, miles } from "../componentes/comun";
import { CAPAS_AIRE } from "../componentes/ControlCapas";
import type {
  Afectacion, CapaComunas, EscenarioId, EstacionAire, FeatureMapa, FuenteAire, Lugar, MapaConfig, Marca, PropsComuna,
  Proyectos,
} from "../tipos";
import { ambientar, TERRENO, vestirEdificios } from "./ambiente";
import { centroVisible, configurarControles, duracion, volarAEsfera } from "./camara";
import { colorNorma, principal } from "./colores";
import { quitarCarga } from "../carga";
import { Cuadra, type PedidoCuadra } from "./Cuadra";
import { Division } from "./Division";
import { AsaHoja } from "../componentes/AsaHoja";
import { capaVista, guardarVista, leerVista, type Vista } from "./vistas";
import { LIVIANO } from "../hoja";
import { escribirEnlace, leerEnlace } from "./enlace";
import { Expediente } from "./Expediente";
import { CapaEtiquetas, etiqueta } from "./etiquetas";
import { Navegacion } from "./Navegacion";
import { Pluma, RAMPA_CLARA, RAMPA_OSCURA, type FuentePluma, type VientoPluma } from "./pluma";

// La pluma se mueve partícula por partícula en cada cuadro: con 24.000, era lo que más tiempo se llevaba al mover el
// mapa (un tercio de cada cuadro en un notebook). En un celular van 6.000.
const EQUIPO_LIVIANO = typeof window !== "undefined" && window.matchMedia(LIVIANO).matches;
const PARTICULAS = EQUIPO_LIVIANO ? 6000 : 24000;
const ACELERACION = 30; // 1 s en pantalla = 30 s de viento
const ALTO_NORMA = 500; // m: la columna de la norma en cada estación
const RADIO_AREA: Record<string, number> = { mineria: 250, puerto: 150, sanitaria: 120 };
const VIENTO_QUIETO: VientoPluma = { vel: 3, dir: 225 };
const CHILE = Cartesian3.fromDegrees(-71.5, -33, 5_200_000);
const NINGUNA: Record<string, boolean> = {};

export type Modo = MapaConfig["proveedor"];
export type Seleccion =
  | { tipo: "fuente"; f: FuenteAire }
  | { tipo: "estacion"; e: EstacionAire }
  | { tipo: "proyecto"; p: FeatureMapa["properties"] }
  | { tipo: "comuna"; cut: string };

interface Props {
  config: MapaConfig;
  lugar?: Lugar;
  proyectos?: Proyectos;
  afectacion?: Afectacion;
  escenario: EscenarioId;
  hora: number;
  marca?: Marca;
  precargas: { slug: string; comuna: string; lente: string; centroide?: [number, number] }[];
  onPrecarga: (slug: string) => void;
  onModo: (m: Modo) => void;
  onFallo: (motivo: string) => void;
  /** En la portada: la cámara vuelve a Chile y se mece despacio hasta que la persona toca el globo. */
  inactivo?: boolean;
  /** En la portada, con el chat oculto: el globo se explora (sin vaivén y con los controles de navegación). */
  explorando?: boolean;
  /** Los otros lugares que se están investigando a la vez: un pin cada uno; tocarlo lo lleva al panel. */
  lugares?: PinLugar[];
  onLugar?: (id: string) => void;
  /** Reporte conjunto: la cámara encuadra todos estos puntos. */
  encuadre?: { lat: number; lon: number }[];
  /** Capas apagadas desde el control de capas: id de `proyectos.capas` o de `CAPAS_AIRE` ▶ true. */
  apagadas?: Record<string, boolean>;
  /** Comunas comparadas (#128): polígonos pintados por percentil, con el filtro ya aplicado en `estilo`. */
  comunas?: CapaComunas | null;
  /** Donde van los botones «Tu cuadra» y «Antes y después»: la fila de controles del globo (la arma App). */
  ranura?: HTMLElement | null;
  /** Cuál de los paneles de la fila de controles está abierto (uno a la vez) y cómo abrir otro. */
  panel?: string | null;
  onPanel?: (panel: "cuadra" | "antes" | null) => void;
  /** AnIA pidió revisar una cuadra: «Tu cuadra» se abre en ese punto. `n` cambia en cada pedido. */
  pedidoCuadra?: PedidoCuadra;
}

/** Quita la pantalla de carga cuando el globo ya trajo las imágenes de su primera vista: la cola de teselas se llenó
 *  y volvió a cero. En el modo Google 3D no hay globo que avise: se espera un momento fijo. */
function avisarCuandoCargue(v: Viewer) {
  const globo = v.scene.globe;
  if (!globo) { window.setTimeout(quitarCarga, 2500); return; }
  let pidio = false;
  const dejar = globo.tileLoadProgressEvent.addEventListener((enCola: number) => {
    if (enCola > 0) { pidio = true; return; }
    if (!pidio) return;
    dejar();
    // un respiro para que el último cuadro se dibuje antes de mostrarlo
    window.setTimeout(quitarCarga, 250);
  });
}

export interface PinLugar { id: string; nombre: string; lat: number; lon: number; listo: boolean }

function rampa(oscuro: boolean): Color[] {
  const pasos = (oscuro ? RAMPA_OSCURA : RAMPA_CLARA).map((h) => Color.fromCssColorString(h));
  return Array.from({ length: 24 }, (_, i) => {
    const c = i / 23, x = c * (pasos.length - 1), j = Math.min(pasos.length - 2, Math.floor(x));
    const col = Color.lerp(pasos[j], pasos[j + 1], x - j, new Color());
    col.alpha = 0.3 + 0.65 * c;
    return col;
  });
}

async function alturas(viewer: Viewer, modo: Modo, puntos: { lat: number; lon: number }[]): Promise<number[]> {
  if (modo === "osm" || !puntos.length) return puntos.map(() => 0);
  const cartos = puntos.map((p) => Cartographic.fromDegrees(p.lon, p.lat));
  const muestra = modo === "ion"
    ? sampleTerrainMostDetailed(viewer.terrainProvider, cartos)
    : viewer.scene.sampleHeightMostDetailed(cartos);
  const espera = new Promise<null>((r) => setTimeout(() => r(null), 8000));
  const r = await Promise.race([muestra.catch(() => null), espera]);
  return puntos.map((_, i) => (r?.[i]?.height ?? 0));
}

/** Color de un feature: el suyo propio, el de su estado, el de la capa o gris. */
function colorDe(p: FeatureMapa["properties"], capa?: string): string {
  if (p.color) return p.color;
  if (p.tipo === "area_protegida") return COLOR_PROTEGIDA;
  return p.estado ? ESTADO[p.estado].color : capa ?? "#8a8f98";
}

function vientoDe(a: Afectacion | undefined, hora: number): VientoPluma {
  const h = a?.viento?.horas[Math.min(hora, (a.viento.horas.length || 1) - 1)];
  return h ? { vel: h.vel_ms, dir: h.dir_grados } : VIENTO_QUIETO;
}

/**
 * Las estaciones de aire que entran al encuadre de la pluma: las que están hasta 5 km más lejos del lugar que la fuente
 * más lejana; si ninguna, la más cercana. Las estaciones de una comuna sin medición propia pueden estar en otra ciudad
 * (las de Colina, en Santiago, a 17–33 km): sin este filtro, el encuadre se va a esa ciudad y el lugar queda en el borde.
 */
function estacionesCercanas(centro: Cartesian3 | null, fuentes: Cartesian3[], estaciones: Cartesian3[]): Cartesian3[] {
  if (!centro || !estaciones.length) return estaciones;
  const alcance = Math.max(0, ...fuentes.map((p) => Cartesian3.distance(centro, p))) + 5000;
  const cerca = estaciones.filter((p) => Cartesian3.distance(centro, p) <= alcance);
  if (cerca.length) return cerca;
  return [estaciones.reduce((a, b) => (Cartesian3.distance(centro, b) < Cartesian3.distance(centro, a) ? b : a))];
}

export default function Globo(props: Props) {
  const { config, lugar, proyectos, afectacion, escenario, hora, marca, precargas, onPrecarga, onModo, onFallo, inactivo,
          explorando, lugares, onLugar, encuadre, apagadas = NINGUNA, comunas, ranura, panel, onPanel } = props;
  const div = useRef<HTMLDivElement>(null);
  const capaEtiquetas = useRef<HTMLDivElement>(null);
  const etiquetas = useRef<CapaEtiquetas | null>(null);
  const [viewer, setViewer] = useState<Viewer>();
  const [modo, setModo] = useState<Modo>(config.proveedor);
  const [seleccion, setSeleccion] = useState<Seleccion | null>(null);
  const viento = useRef<VientoPluma>(VIENTO_QUIETO);
  const suelos = useRef<{ fuentes: number[]; estaciones: number[] } | null>(null);
  const pluma = useRef<{
    sim: Pluma; puntos: PointPrimitive[]; marcos: Matrix4[]; fuentes: FuenteAire[]; coleccion: PointPrimitiveCollection;
  } | null>(null);
  // Cada capa vive en sus propias fuentes de datos: apagarla solo cambia `show`, sin rehacer nada ni mover la cámara.
  const grupos = useRef(new Map<string, DataSource[]>());
  const apagadasRef = useRef(apagadas);
  apagadasRef.current = apagadas;
  const agrupar = (id: string, ds: DataSource) => {
    ds.show = !apagadasRef.current[id];
    grupos.current.set(id, [...(grupos.current.get(id) ?? []), ds]);
  };
  // Las capas con `imagen` (luz nocturna, #105) son ImageryLayer del globo: se prenden igual, con `show`.
  const imagenes = useRef(new Map<string, ImageryLayer>());
  const alElegir = useRef(onPrecarga);
  alElegir.current = onPrecarga;
  const alLugar = useRef(onLugar);
  alLugar.current = onLugar;
  // «Tu cuadra»: mientras la persona elige un punto, el clic no abre fichas ni lanza consultas.
  const capturando = useRef(false);
  const [pedidoCuadra, setPedidoCuadra] = useState<PedidoCuadra>();
  // el pedido también puede venir de afuera (AnIA): vale el último, venga de la ficha o de la conversación
  useEffect(() => { if (props.pedidoCuadra) setPedidoCuadra(props.pedidoCuadra); }, [props.pedidoCuadra?.n]); // eslint-disable-line react-hooks/exhaustive-deps
  // Los edificios de Cesium (modo ion) se esconden mientras «Tu cuadra» dibuja los suyos, pintados por pisos.
  const edificiosCesium = useRef<Cesium3DTileset | null>(null);
  // El enlace recuerda la cámara y el punto de «Tu cuadra» (#v=…&p=…): se lee una vez, al abrir.
  const [enlace] = useState(leerEnlace);
  const respetarVista = useRef(!!enlace.vista);
  const explorable = useRef(false);
  explorable.current = !inactivo || !!explorando;

  // ---------- el visor, una sola vez ----------
  useEffect(() => {
    let cancelado = false;
    let v: Viewer | undefined;
    (async () => {
      let m: Modo = config.proveedor;
      let google: Cesium3DTileset | undefined;
      if (m === "google3d") {
        try {
          google = await createGooglePhotorealistic3DTileset({ key: config.google_key ?? undefined });
        } catch {
          m = config.cesium_token ? "ion" : "osm"; // la llave no tiene Map Tiles API: se sigue sin Google
        }
      }
      if (config.cesium_token) Ion.defaultAccessToken = config.cesium_token;
      if (cancelado || !div.current) return;
      try {
        v = new Viewer(div.current, {
          animation: false, timeline: false, baseLayerPicker: false, geocoder: false, homeButton: false,
          sceneModePicker: false, navigationHelpButton: false, infoBox: false, selectionIndicator: false,
          fullscreenButton: false,
          showRenderLoopErrors: false, // un error al dibujar lleva al mapa plano (ver más abajo), sin el panel de Cesium
          globe: m === "google3d" ? false : undefined,
          baseLayer: m === "google3d" ? false : m === "ion" ? ImageryLayer.fromWorldImagery({})
            : new ImageryLayer(new OpenStreetMapImageryProvider({ url: "https://tile.openstreetmap.org/", maximumLevel: 19 })),
          terrain: m === "ion" ? Terrain.fromWorldTerrain(TERRENO) : undefined,
        });
      } catch (err) {
        onFallo((err as Error).message || "WebGL no disponible");
        return;
      }
      if (google) v.scene.primitives.add(google);
      // #163: si el navegador le quita el contexto WebGL al globo (celular, poca memoria de GPU), el búfer de dibujo
      // queda en 0×0 y Cesium falla con «Expected width to be greater than 0» y deja de dibujar para siempre, con un
      // panel de error en inglés. Cesium no recupera el contexto, así que la app pasa al mapa plano, que sí funciona.
      // (Al destruir el visor, Cesium suelta el contexto a propósito: eso no cuenta.)
      v.scene.canvas.addEventListener("webglcontextlost", () => cancelado || onFallo("se perdió el acceso a la tarjeta gráfica"));
      v.scene.renderError.addEventListener((_s: unknown, err: unknown) =>
        onFallo((err as Error)?.message?.split("\n")[0] || "error al dibujar"));
      if (m === "ion") {
        v.scene.globe.depthTestAgainstTerrain = true;
        ambientar(v);
        createOsmBuildingsAsync().then((t) => {
          if (v!.isDestroyed()) return;
          vestirEdificios(t);
          edificiosCesium.current = v!.scene.primitives.add(t);
        }).catch(() => {});
      }
      if (enlace.vista) { // el enlace traía la cámara: se abre mirando lo mismo
        const c = enlace.vista;
        v.camera.setView({ destination: Cartesian3.fromDegrees(c.lon, c.lat, c.alto),
                           orientation: { heading: CMath.toRadians(c.rumbo), pitch: CMath.toRadians(c.inclinacion), roll: 0 } });
      } else {
        v.camera.setView({ destination: CHILE });
      }
      configurarControles(v);
      // cada vez que la cámara se detiene, el enlace guarda dónde quedó (solo mientras el globo se explora)
      v.camera.moveEnd.addEventListener(() => {
        if (!explorable.current || v!.isDestroyed()) return;
        const g = v!.camera.positionCartographic;
        escribirEnlace({ vista: { lat: CMath.toDegrees(g.latitude), lon: CMath.toDegrees(g.longitude), alto: g.height,
                                  rumbo: CMath.toDegrees(v!.camera.heading), inclinacion: CMath.toDegrees(v!.camera.pitch) } });
      });
      const clic = new ScreenSpaceEventHandler(v.scene.canvas);
      clic.setInputAction((e: ScreenSpaceEventHandler.PositionedEvent) => {
        if (capturando.current) return; // «Tu cuadra» está eligiendo un punto
        // un nombre escrito encima del mapa cuenta como tocar su punto
        const encima = etiquetas.current?.entidadEn(e.position.x, e.position.y);
        const p = encima ? { id: encima } : v!.scene.pick(e.position);
        const info = defined(p) && p.id instanceof Entity ? p.id.properties?.getValue(JulianDate.now())?.info : null;
        if (info?.tipo === "precarga") alElegir.current(info.slug);
        else if (info?.tipo === "investigacion") alLugar.current?.(info.id);
        else setSeleccion(info ?? null);
      }, ScreenSpaceEventType.LEFT_CLICK);
      setModo(m);
      onModo(m);
      setViewer(v);
      avisarCuandoCargue(v);
      if (import.meta.env.DEV) (window as unknown as { __globo: Viewer }).__globo = v; // pruebas de punta a punta
    })();
    return () => {
      cancelado = true;
      if (v && !v.isDestroyed()) v.destroy();
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------- la vista del mapa: la foto aérea, la foto con nombres o las calles (globo/vistas.ts) ----------
  const [vista, setVista] = useState<Vista>(leerVista);
  useEffect(() => {
    if (!viewer || modo !== "ion" || vista === "satelite") return;
    const foto = viewer.imageryLayers.get(0);
    // el mapa va justo encima de la foto y debajo de lo demás (luz nocturna, «Antes y después»)
    const capa = capaVista(vista);
    viewer.imageryLayers.add(capa, 1);
    // si la cuenta de Cesium no tiene esa imagen, se vuelve a la foto en vez de dejar el mapa en blanco
    const quitarError = capa.errorEvent.addEventListener(() => setVista("satelite"));
    foto.show = false;
    viewer.scene.globe.showWaterEffect = vista !== "calles"; // el mapa de calles ya trae su mar
    viewer.scene.requestRender();
    return () => {
      quitarError();
      if (viewer.isDestroyed()) return;
      viewer.imageryLayers.remove(capa, true);
      foto.show = true;
      viewer.scene.globe.showWaterEffect = true;
      viewer.scene.requestRender();
    };
  }, [viewer, vista, modo]);

  // ---------- quién manda la cámara (#132) ----------
  // Si la persona ya movió el mapa, los encuadres automáticos (la pluma, las comunas) no vuelan: quedan como un botón
  // «Encuadrar …». Tocar el mapa también corta un vuelo automático que esté en curso.
  const movio = useRef(!!enlace.vista);
  const [pendiente, setPendiente] = useState<{ texto: string; ir: () => void } | null>(null);
  const encuadrar = (texto: string, volar: () => void) => {
    if (!movio.current) { volar(); return; }
    setPendiente({ texto, ir: () => { volar(); movio.current = false; setPendiente(null); } });
  };
  useEffect(() => {
    if (!viewer) return;
    const h = new ScreenSpaceEventHandler(viewer.scene.canvas);
    let abajo: Cartesian2 | null = null;
    const tomar = () => { movio.current = true; viewer.camera.cancelFlight(); };
    h.setInputAction((e: ScreenSpaceEventHandler.PositionedEvent) => { abajo = e.position.clone(); viewer.camera.cancelFlight(); },
                     ScreenSpaceEventType.LEFT_DOWN);
    h.setInputAction((m: ScreenSpaceEventHandler.MotionEvent) => {
      if (abajo && Cartesian2.distance(abajo, m.endPosition) > 4) movio.current = true; // arrastrar, no un clic
    }, ScreenSpaceEventType.MOUSE_MOVE);
    h.setInputAction(() => { abajo = null; }, ScreenSpaceEventType.LEFT_UP);
    for (const t of [ScreenSpaceEventType.RIGHT_DOWN, ScreenSpaceEventType.MIDDLE_DOWN, ScreenSpaceEventType.WHEEL,
                     ScreenSpaceEventType.PINCH_START]) h.setInputAction(tomar, t);
    return () => { if (!h.isDestroyed()) h.destroy(); };
  }, [viewer]);

  // ---------- portada: de vuelta a Chile y un vaivén lento (±9°, ciclo de ~2 min) ----------
  const primeraVista = useRef(true);
  useEffect(() => {
    if (!viewer || !inactivo) return;
    if (!primeraVista.current) viewer.camera.flyTo({ destination: CHILE, duration: 1.6 });
    primeraVista.current = false;
  }, [viewer, inactivo]);
  useEffect(() => {
    if (!viewer || !inactivo || explorando) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const t0 = performance.now();
    let antes = t0;
    let quieto = false;
    const tocar = new ScreenSpaceEventHandler(viewer.scene.canvas);
    for (const tipo of [ScreenSpaceEventType.LEFT_DOWN, ScreenSpaceEventType.RIGHT_DOWN, ScreenSpaceEventType.WHEEL,
                        ScreenSpaceEventType.PINCH_START]) {
      tocar.setInputAction(() => { quieto = true; }, tipo);
    }
    const quitar = viewer.scene.preRender.addEventListener(() => {
      const ahora = performance.now();
      const dt = Math.min(0.1, (ahora - antes) / 1000);
      antes = ahora;
      if (!quieto) viewer.camera.rotate(Cartesian3.UNIT_Z, -0.004 * Math.sin((ahora - t0) / 20000) * dt);
    });
    return () => {
      quitar();
      if (!tocar.isDestroyed()) tocar.destroy();
    };
  }, [viewer, inactivo, explorando]);

  const oscuro = modo !== "osm";
  const lut = useMemo(() => rampa(oscuro), [oscuro]);

  // ---------- pines de inicio: las zonas precargadas (solo en la portada) ----------
  useEffect(() => {
    if (!viewer || !inactivo) return;
    const ds = new CustomDataSource("inicio");
    const pines: { ent: Entity; pos: Cartesian3 }[] = [];
    for (const p of precargas) {
      if (!p.centroide) continue;
      const pos = Cartesian3.fromDegrees(p.centroide[1], p.centroide[0]);
      pines.push({ pos, ent: ds.entities.add({
        position: pos,
        point: { pixelSize: 14, color: Color.fromCssColorString("#f47230"), outlineColor: Color.WHITE, outlineWidth: 3,
                 heightReference: modo === "osm" ? HeightReference.NONE : HeightReference.CLAMP_TO_GROUND,
                 disableDepthTestDistance: Number.POSITIVE_INFINITY },
        // el nombre va pegado al suelo, como su punto: a nivel del mar quedaba más abajo y tapaba el punto
        label: { ...etiqueta(`${p.comuna} ›`, 9e7), pixelOffset: new Cartesian2(0, -13),
                 heightReference: modo === "osm" ? HeightReference.NONE : HeightReference.CLAMP_TO_GROUND },
        properties: { info: { tipo: "precarga", slug: p.slug } },
      }) });
    }
    viewer.dataSources.add(ds);
    // Los pines se dibujan por encima de todo, para que un cerro no los tape. Pero así también se veían los del otro
    // lado del horizonte: mirando Viña del Mar hacia el sur aparecían «Cabo de Hornos» y «Torres del Paine» flotando
    // sobre los cerros. Los que quedan detrás de la curva de la Tierra se esconden.
    const horizonte = new EllipsoidalOccluder(Ellipsoid.WGS84, viewer.camera.positionWC);
    const quitar = viewer.scene.preRender.addEventListener(() => {
      horizonte.cameraPosition = viewer.camera.positionWC;
      for (const { ent, pos } of pines) {
        const ver = horizonte.isPointVisible(pos);
        if (ent.show !== ver) ent.show = ver;
      }
    });
    return () => {
      quitar();
      if (!viewer.isDestroyed()) viewer.dataSources.remove(ds, true);
    };
  }, [viewer, inactivo, precargas, modo]);

  // ---------- los otros lugares que se investigan a la vez: un pin cada uno ----------
  const clavePines = (lugares ?? []).map((x) => `${x.id}:${x.lat}:${x.lon}:${x.listo}:${x.nombre}`).join("|");
  useEffect(() => {
    if (!viewer || !lugares?.length) return;
    const ds = new CustomDataSource("lugares");
    for (const x of lugares) {
      ds.entities.add({
        position: Cartesian3.fromDegrees(x.lon, x.lat),
        point: { pixelSize: 13, color: Color.fromCssColorString(x.listo ? "#ffd60a" : "#8a8f98"), outlineColor: Color.fromCssColorString("#141414"),
                 outlineWidth: 3, heightReference: modo === "osm" ? HeightReference.NONE : HeightReference.CLAMP_TO_GROUND,
                 disableDepthTestDistance: Number.POSITIVE_INFINITY },
        label: { ...etiqueta(`${x.nombre}${x.listo ? " ✓" : " …"} ›`, 9e7), pixelOffset: new Cartesian2(0, -13),
                 heightReference: modo === "osm" ? HeightReference.NONE : HeightReference.CLAMP_TO_GROUND },
        properties: { info: { tipo: "investigacion", id: x.id } },
      });
    }
    viewer.dataSources.add(ds);
    return () => { if (!viewer.isDestroyed()) viewer.dataSources.remove(ds, true); };
  }, [viewer, clavePines, modo]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------- reporte conjunto: todos los lugares en cuadro ----------
  const claveEncuadre = (encuadre ?? []).map((x) => `${x.lat.toFixed(3)},${x.lon.toFixed(3)}`).join("|");
  useEffect(() => {
    if (!viewer || !encuadre?.length) return;
    const esfera = BoundingSphere.fromPoints(encuadre.map((x) => Cartesian3.fromDegrees(x.lon, x.lat)));
    viewer.camera.flyToBoundingSphere(esfera, {
      offset: new HeadingPitchRange(0, CMath.toRadians(-70), Math.max(esfera.radius * 3.2, 60_000)), duration: 2,
    });
  }, [viewer, claveEncuadre]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------- el lugar y los proyectos ----------
  const lugarVolado = useRef<{ clave: string; radio: number } | null>(null);
  const volarAlLugar = (l: Lugar, radio: number) => {
    if (!viewer) return;
    // en el celular el lugar queda al medio del mapa visible, no detrás de la hoja de resultados
    const rumbo = viewer.camera.heading, inclinacion = CMath.toRadians(-40), rango = radio * 3.2;
    const centro = centroVisible(viewer, Cartesian3.fromDegrees(l.lon, l.lat), rumbo, inclinacion, rango);
    viewer.camera.flyToBoundingSphere(new BoundingSphere(centro, radio), {
      offset: new HeadingPitchRange(rumbo, inclinacion, rango), duration: duracion(2),
    });
  };
  useEffect(() => {
    if (!viewer || !lugar) return;
    let vivo = true;
    const ds = new CustomDataSource("lugar");
    const suelo = modo === "osm" ? HeightReference.NONE : HeightReference.CLAMP_TO_GROUND;
    ds.entities.add({
      position: Cartesian3.fromDegrees(lugar.lon, lugar.lat),
      point: { pixelSize: 12, color: Color.WHITE, outlineColor: Color.BLACK, outlineWidth: 3, heightReference: suelo,
               disableDepthTestDistance: Number.POSITIVE_INFINITY },
      label: { ...etiqueta(lugar.nombre, 9e6), pixelOffset: new Cartesian2(0, -14), heightReference: suelo },
    });
    viewer.dataSources.add(ds);
    const propias: DataSource[] = [];
    const ids: string[] = [];
    for (const capa of proyectos?.capas ?? []) {
      if (!capa.total) continue;
      ids.push(capa.id);
      const puntos = new CustomDataSource(`capa:${capa.id}`);
      const poligonos: FeatureMapa[] = [];
      for (const f of capa.geojson.features) {
        if (f.geometry.type !== "Point") { poligonos.push(f); continue; }
        const [lon, lat] = f.geometry.coordinates as [number, number];
        const p = f.properties;
        const color = colorDe(p, capa.color);
        puntos.entities.add({
          position: Cartesian3.fromDegrees(lon, lat),
          point: { pixelSize: p.tipo === "permiso" ? Math.min(12, 5 + Math.sqrt(p.peso || 1)) : 6,
                   color: Color.fromCssColorString(color), outlineColor: Color.WHITE, outlineWidth: 1.5,
                   heightReference: suelo, disableDepthTestDistance: 2000 },
          properties: { info: { tipo: "proyecto", p } },
        });
      }
      agrupar(capa.id, puntos);
      propias.push(puntos);
      viewer.dataSources.add(puntos);
      if (!poligonos.length) continue;
      GeoJsonDataSource.load({ type: "FeatureCollection", features: poligonos }, { clampToGround: modo !== "osm" })
        .then((g) => {
          if (!vivo || viewer.isDestroyed()) return;
          for (const ent of g.entities.values) {
            const p = ent.properties?.getValue(JulianDate.now()) as FeatureMapa["properties"];
            const color = Color.fromCssColorString(colorDe(p, capa.color));
            if (ent.polygon) {
              const tenue = p.tipo === "area_protegida" || p.tipo === "zona_drones"; // zonas grandes: se ve el terreno
              ent.polygon.material = new ColorMaterialProperty(color.withAlpha(tenue ? 0.2 : 0.5));
              ent.polygon.outline = new ConstantProperty(false);
            }
            if (ent.polyline) { // líneas (aerovías de la DGAC): punteadas, porque son corredores en altura, no caminos
              ent.polyline.material = p.tipo === "aerovia"
                ? new PolylineDashMaterialProperty({ color, dashLength: 16 })
                : new ColorMaterialProperty(color);
              ent.polyline.width = new ConstantProperty(2.5);
            }
            ent.properties?.addProperty("info", { tipo: "proyecto", p });
          }
          agrupar(capa.id, g);
          propias.push(g);
          viewer.dataSources.add(g);
        }).catch(() => {});
    }
    // primer vuelo: al lugar, una vez por consulta. Si después llegan proyectos más lejos, se amplía solo si la
    // persona no ha movido el mapa (la pluma ajusta el encuadre cuando llega).
    const radio = Math.max(lugar.radio_m, proyectos?.radio_m ?? 0, 3000);
    const clave = `${lugar.lat.toFixed(5)},${lugar.lon.toFixed(5)}`;
    let nuevo = lugarVolado.current?.clave !== clave;
    if (nuevo && respetarVista.current) {
      // el enlace traía la cámara: la primera consulta no la mueve (queda el botón «Volver a …»)
      respetarVista.current = false;
      lugarVolado.current = { clave, radio };
      nuevo = false;
    }
    if (nuevo) { movio.current = false; setPendiente(null); }
    if (nuevo || (!movio.current && radio > (lugarVolado.current?.radio ?? 0))) {
      lugarVolado.current = { clave, radio };
      volarAlLugar(lugar, radio);
    }
    return () => {
      vivo = false;
      ids.forEach((id) => grupos.current.delete(id));
      if (viewer.isDestroyed()) return;
      viewer.dataSources.remove(ds, true);
      propias.forEach((d) => viewer.dataSources.remove(d, true));
    };
  }, [viewer, lugar, proyectos, modo]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------- capas de imagen sobre el terreno (luz nocturna, #105) ----------
  useEffect(() => {
    // En google3d no hay globo (globe: false) ni dónde pegar la imagen: el control de capas lo avisa.
    if (!viewer || !lugar || !viewer.scene.globe) return;
    let vivo = true;
    const propias = new Map<string, ImageryLayer>();
    for (const capa of proyectos?.capas ?? []) {
      const im = capa.imagen;
      if (!im) continue;
      SingleTileImageryProvider.fromUrl(im.url, { rectangle: Rectangle.fromDegrees(im.oeste, im.sur, im.este, im.norte) })
        .then((proveedor) => {
          if (!vivo || viewer.isDestroyed()) return;
          const capaImagen = viewer.imageryLayers.addImageryProvider(proveedor);
          capaImagen.alpha = 0.85; // semitransparente: se lee el terreno debajo
          capaImagen.show = !apagadasRef.current[capa.id];
          propias.set(capa.id, capaImagen);
          imagenes.current.set(capa.id, capaImagen);
          viewer.scene.requestRender();
        }).catch(() => {});
    }
    return () => {
      vivo = false;
      for (const [id, capaImagen] of propias) {
        if (imagenes.current.get(id) === capaImagen) imagenes.current.delete(id);
        if (!viewer.isDestroyed()) viewer.imageryLayers.remove(capaImagen, true);
      }
    };
  }, [viewer, lugar, proyectos]);

  // ---------- suelo de fuentes y estaciones, y la pluma ----------
  const fuentes = afectacion?.fuentes ?? [];
  const estaciones = afectacion?.aire?.estaciones ?? [];
  const [suelosListos, setSuelosListos] = useState(0);

  useEffect(() => {
    if (!viewer || !afectacion) return;
    let vivo = true;
    suelos.current = null;
    (async () => {
      const [f, e] = await Promise.all([alturas(viewer, modo, fuentes), alturas(viewer, modo, estaciones)]);
      if (!vivo || viewer.isDestroyed()) return;
      suelos.current = { fuentes: f, estaciones: e };
      setSuelosListos((n) => n + 1);
      // encuadre: el lugar, las chimeneas y las estaciones cercanas, mirando de lado a la pluma
      const hoy = fuentes.map((x, i) => [x, i] as const).filter(([x]) => x.intensidad.hoy > 0);
      const posFuentes = (hoy.length ? hoy : fuentes.map((x, i) => [x, i] as const))
        .map(([x, i]) => Cartesian3.fromDegrees(x.lon, x.lat, f[i]));
      const posEstaciones = estaciones.map((x, i) => Cartesian3.fromDegrees(x.lon, x.lat, e[i]));
      const centro = lugar ? Cartesian3.fromDegrees(lugar.lon, lugar.lat) : null;
      const pos = [...(centro ? [centro] : []), ...posFuentes, ...estacionesCercanas(centro, posFuentes, posEstaciones)];
      if (!pos.length) return;
      const esfera = BoundingSphere.fromPoints(pos);
      const hacia = (vientoDe(afectacion, afectacion.viento?.ahora ?? 0).dir + 180) % 360;
      encuadrar("Encuadrar la pluma", () => volarAEsfera(viewer, esfera, CMath.toRadians(hacia - 90), CMath.toRadians(-35),
                                                          Math.max(esfera.radius * 2.2, 8000), 2.5));
    })();
    return () => {
      vivo = false;
      setPendiente((x) => (x?.texto === "Encuadrar la pluma" ? null : x));
    };
  }, [viewer, afectacion, modo]); // eslint-disable-line react-hooks/exhaustive-deps

  // la colección de puntos de la pluma (una vez por afectación)
  useEffect(() => {
    if (!viewer || !afectacion || !fuentes.length || !suelos.current) return;
    const s = suelos.current.fuentes;
    const coleccion = viewer.scene.primitives.add(new PointPrimitiveCollection({ blendOption: BlendOption.TRANSLUCENT }));
    const puntos = Array.from({ length: PARTICULAS }, () => coleccion.add({ show: false, pixelSize: 3 }) as PointPrimitive);
    const marcos = fuentes.map((f, i) => Transforms.eastNorthUpToFixedFrame(Cartesian3.fromDegrees(f.lon, f.lat, s[i])));
    coleccion.show = !apagadasRef.current[CAPAS_AIRE.pluma];
    pluma.current = { sim: new Pluma(PARTICULAS), puntos, marcos, fuentes, coleccion };
    const local = new Cartesian3(), mundo = new Cartesian3();
    let antes = performance.now();
    // En el celular, mientras un dedo mueve el mapa la pluma se queda quieta: ese tiempo es para que el mapa siga al dedo.
    let dedos = 0;
    const baja = () => { dedos++; };
    const sube = () => { dedos = Math.max(0, dedos - 1); };
    const lienzo = viewer.scene.canvas;
    if (EQUIPO_LIVIANO) {
      lienzo.addEventListener("pointerdown", baja);
      window.addEventListener("pointerup", sube);
      window.addEventListener("pointercancel", sube);
    }
    const quitar = viewer.scene.preRender.addEventListener(() => {
      const pl = pluma.current;
      if (!pl) return;
      const ahora = performance.now();
      if (!pl.coleccion.show || dedos > 0) { antes = ahora; return; } // apagada o moviendo el mapa: la simulación queda en pausa
      const dt = Math.min(0.1, (ahora - antes) / 1000);
      antes = ahora;
      pl.sim.paso(dt * ACELERACION, viento.current);
      const { sim } = pl;
      for (let k = 0; k < sim.n; k++) {
        const p = pl.puntos[k];
        if (!sim.activa(k)) { if (p.show) p.show = false; continue; }
        local.x = sim.x[k]; local.y = sim.y[k]; local.z = sim.z[k];
        Matrix4.multiplyByPoint(pl.marcos[sim.fuente[k]], local, mundo);
        p.position = mundo;
        const c = Math.min(1, Math.pow(sim.concentracion(k) * 1.6, 0.6));
        p.color = lut[Math.round(c * (lut.length - 1))];
        p.pixelSize = 2.5 + 4 * c;
        p.show = true;
      }
    });
    viewer.scene.requestRenderMode = false;
    return () => {
      quitar();
      lienzo.removeEventListener("pointerdown", baja);
      window.removeEventListener("pointerup", sube);
      window.removeEventListener("pointercancel", sube);
      pluma.current = null;
      if (!viewer.isDestroyed()) {
        viewer.scene.primitives.remove(coleccion);
        viewer.scene.requestRenderMode = true;
      }
    };
  }, [viewer, afectacion, suelosListos, lut]); // eslint-disable-line react-hooks/exhaustive-deps

  // el escenario reparte las partículas; la hora cambia el viento (la pluma gira sola)
  useEffect(() => {
    viento.current = vientoDe(afectacion, hora);
  }, [afectacion, hora]);
  useEffect(() => {
    const pl = pluma.current;
    if (!pl) return;
    const config: FuentePluma[] = pl.fuentes.map((f) => ({
      altura: f.altura_m, ascenso: f.ascenso_m, intensidad: f.intensidad[escenario],
      radio: RADIO_AREA[f.tipo_fuente] ?? 25,
    }));
    const referencia = pl.fuentes.reduce((t, f) => t + f.intensidad.en_tramite, 0);
    pl.sim.configurar(config, viento.current, referencia);
  }, [escenario, suelosListos, afectacion, lut]);

  // ---------- chimeneas y estaciones ----------
  useEffect(() => {
    if (!viewer || !afectacion || !suelos.current) return;
    const s = suelos.current;
    const ds = new CustomDataSource(CAPAS_AIRE.fuentes);
    const dsEstaciones = new CustomDataSource(CAPAS_AIRE.sinca);
    fuentes.forEach((f, i) => {
      const activa = f.intensidad[escenario] > 0;
      const base = Cartesian3.fromDegrees(f.lon, f.lat, s.fuentes[i]);
      const tope = Cartesian3.fromDegrees(f.lon, f.lat, s.fuentes[i] + f.altura_m);
      ds.entities.add({
        position: tope,
        polyline: { positions: [base, tope], width: activa ? 3 : 2,
                    material: activa ? Color.WHITE.withAlpha(0.95)
                      : new PolylineDashMaterialProperty({ color: Color.WHITE.withAlpha(0.6), dashLength: 8 }) },
        point: { pixelSize: activa ? 6 + 5 * Math.min(1, f.intensidad[escenario]) : 6,
                 color: activa ? Color.WHITE : Color.WHITE.withAlpha(0.15), outlineColor: Color.BLACK.withAlpha(0.7),
                 outlineWidth: 2 },
        label: activa ? etiqueta(f.nombre, 4500) : undefined, // las que aún no emiten se leen al tocarlas
        properties: { info: { tipo: "fuente", f } },
      });
    });
    estaciones.forEach((e, i) => {
      const p = principal(e);
      const suelo = s.estaciones[i];
      const centro = (alto: number) => Cartesian3.fromDegrees(e.lon, e.lat, suelo + alto / 2);
      const info = { info: { tipo: "estacion", e } };
      dsEstaciones.entities.add({ // la norma: el cilindro vacío que la medición llena
        position: centro(ALTO_NORMA),
        cylinder: { length: ALTO_NORMA, topRadius: 110, bottomRadius: 110, fill: !!p,
                    material: Color.WHITE.withAlpha(0.07), outline: true,
                    outlineColor: p ? Color.WHITE.withAlpha(0.75) : Color.fromCssColorString("#8a8f98") },
        properties: info,
      });
      const ultimo = Math.max(...e.parametros.map((x) => Number((x.hasta || "0").slice(0, 4))));
      const texto = p
        ? `${e.nombre}\n${p.parametro}: ${miles(p.promedio, 1)} ${p.unidad} en ${p.anio} · ${miles((p.razon_norma ?? 0) * 100)}% de la norma (${miles(p.norma_anual)})`
        : `${e.nombre}\nsin medir desde ${ultimo}`;
      dsEstaciones.entities.add({
        position: p ? centro(Math.max(12, (p.razon_norma ?? 0) * ALTO_NORMA))
          : Cartesian3.fromDegrees(e.lon, e.lat, suelo + ALTO_NORMA),
        cylinder: p ? { length: Math.max(12, (p.razon_norma ?? 0) * ALTO_NORMA), topRadius: 90, bottomRadius: 90,
                        material: Color.fromCssColorString(colorNorma(p.razon_norma ?? 0)).withAlpha(0.9) } : undefined,
        label: { ...etiqueta(`✔ ${texto}`, 30000), pixelOffset: new Cartesian2(0, p ? -8 : -4) },
        properties: info,
      });
    });
    agrupar(CAPAS_AIRE.fuentes, ds);
    agrupar(CAPAS_AIRE.sinca, dsEstaciones);
    viewer.dataSources.add(ds);
    viewer.dataSources.add(dsEstaciones);
    return () => {
      grupos.current.delete(CAPAS_AIRE.fuentes);
      grupos.current.delete(CAPAS_AIRE.sinca);
      if (viewer.isDestroyed()) return;
      viewer.dataSources.remove(ds, true);
      viewer.dataSources.remove(dsEstaciones, true);
    };
  }, [viewer, afectacion, escenario, suelosListos]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------- prender y apagar capas (sin rehacerlas) ----------
  useEffect(() => {
    if (!viewer || viewer.isDestroyed()) return;
    for (const [id, lista] of grupos.current) lista.forEach((d) => { d.show = !apagadas[id]; });
    for (const [id, capaImagen] of imagenes.current) capaImagen.show = !apagadas[id];
    if (pluma.current) pluma.current.coleccion.show = !apagadas[CAPAS_AIRE.pluma];
    setSeleccion((sel) => {
      if (sel?.tipo === "fuente" && apagadas[CAPAS_AIRE.fuentes]) return null;
      if (sel?.tipo === "estacion" && apagadas[CAPAS_AIRE.sinca]) return null;
      return sel;
    });
    viewer.scene.requestRender();
  }, [viewer, apagadas]);

  // ---------- comunas comparadas (#128) ----------
  // Los polígonos se arman una vez por ámbito; el filtro y el indicador solo cambian colores, bordes y nombres.
  const featuresComunas = comunas?.features;
  const comunasRef = useRef(comunas);
  comunasRef.current = comunas;
  const comunasGeo = useRef<{ partes: Map<string, Entity[]>; bordes: Map<string, Entity[]>; nombres: Map<string, Entity> } | null>(null);
  const pintarComunas = () => {
    const geo = comunasGeo.current, c = comunasRef.current;
    if (!geo || !c || !viewer || viewer.isDestroyed()) return;
    const tinta = oscuro ? Color.WHITE : Color.fromCssColorString("#191919");
    for (const [cut, partes] of geo.partes) {
      const e = c.estilo[cut];
      const propia = cut === c.propia;
      const relleno = e?.color && e.dentro ? Color.fromCssColorString(e.color).withAlpha(0.62) : null;
      for (const parte of partes) {
        parte.show = !!relleno;
        if (relleno) parte.polygon!.material = new ColorMaterialProperty(relleno);
      }
      for (const borde of geo.bordes.get(cut) ?? []) {
        borde.polyline!.width = new ConstantProperty(propia ? 3.5 : e?.dentro ? 1.5 : 1);
        borde.polyline!.material = propia ? new ColorMaterialProperty(tinta)
          : e?.color ? new ColorMaterialProperty(Color.WHITE.withAlpha(e.dentro ? 0.85 : 0.3))
          : new PolylineDashMaterialProperty({ color: Color.WHITE.withAlpha(0.75), dashLength: 10 }); // sin dato
      }
      const nombre = geo.nombres.get(cut);
      if (nombre) nombre.show = !!e?.etiqueta && !propia; // la comuna consultada ya lleva el nombre del lugar
    }
    viewer.scene.requestRender();
  };

  useEffect(() => {
    if (!viewer || !featuresComunas?.length) return;
    const ds = new CustomDataSource("comunas");
    const geo = { partes: new Map<string, Entity[]>(), bordes: new Map<string, Entity[]>(), nombres: new Map<string, Entity>() };
    let [oeste, sur, este, norte] = [180, 90, -180, -90];
    for (const f of featuresComunas) {
      const cut = f.properties.cut;
      const info = { info: { tipo: "comuna", cut } };
      const poligonos = f.geometry.type === "Polygon" ? [f.geometry.coordinates] : f.geometry.coordinates;
      const partes: Entity[] = [], bordes: Entity[] = [];
      let mayor = { area: -1, lon: 0, lat: 0 };
      for (const [exterior, ...huecos] of poligonos) {
        const pos = (anillo: number[][]) => Cartesian3.fromDegreesArray(anillo.flatMap(([x, y]) => [x, y]));
        partes.push(ds.entities.add({
          polygon: { hierarchy: new PolygonHierarchy(pos(exterior), huecos.map((h) => new PolygonHierarchy(pos(h)))),
                     material: Color.TRANSPARENT },
          properties: info,
        }));
        bordes.push(ds.entities.add({
          polyline: { positions: pos(exterior), width: 1.5, clampToGround: true, material: Color.WHITE.withAlpha(0.6) },
          properties: info,
        }));
        const xs = exterior.map((c) => c[0]), ys = exterior.map((c) => c[1]);
        const [w, s2, e, n] = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
        // Isla de Pascua y Juan Fernández se pintan, pero no estiran el encuadre hasta el medio del Pacífico
        if ((w + e) / 2 > -77) [oeste, sur, este, norte] = [Math.min(oeste, w), Math.min(sur, s2), Math.max(este, e), Math.max(norte, n)];
        if ((e - w) * (n - s2) > mayor.area) mayor = { area: (e - w) * (n - s2), lon: (w + e) / 2, lat: (s2 + n) / 2 };
      }
      geo.partes.set(cut, partes);
      geo.bordes.set(cut, bordes);
      geo.nombres.set(cut, ds.entities.add({
        position: Cartesian3.fromDegrees(mayor.lon, mayor.lat), show: false,
        label: { ...etiqueta(f.properties.comuna, 4e6),
                 heightReference: modo === "osm" ? HeightReference.NONE : HeightReference.CLAMP_TO_GROUND },
        properties: info,
      }));
    }
    // El borde de afuera de la región que se compara: una línea gruesa con los colores de la marca,
    // encima de los bordes finos de las comunas, para que se vea dónde termina lo que se está comparando.
    for (const anillo of comunasRef.current?.contornos ?? []) {
      ds.entities.add({
        polyline: { positions: Cartesian3.fromDegreesArray(anillo.flatMap(([x, y]) => [x, y])), width: 5, clampToGround: true, zIndex: 2,
                    material: new PolylineOutlineMaterialProperty({ color: Color.fromCssColorString("#ffd60a"),
                                                                    outlineColor: Color.fromCssColorString("#141414"), outlineWidth: 2 }) },
      });
    }
    viewer.dataSources.add(ds);
    comunasGeo.current = geo;
    pintarComunas();
    if (oeste > este) [oeste, sur, este, norte] = [-76, -56, -66, -17]; // solo islas: todo Chile continental
    const margen = Math.max(0.05, (norte - sur) * 0.08);
    const caja = Rectangle.fromDegrees(oeste - margen, sur - margen, este + margen, norte + margen);
    encuadrar("Encuadrar las comunas", () => viewer.camera.flyTo({ destination: caja, duration: duracion(1.8) }));
    return () => {
      comunasGeo.current = null;
      setPendiente((x) => (x?.texto === "Encuadrar las comunas" ? null : x));
      if (!viewer.isDestroyed()) viewer.dataSources.remove(ds, true);
    };
  }, [viewer, featuresComunas, modo]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { pintarComunas(); }, [comunas?.estilo, comunas?.propia, oscuro]); // eslint-disable-line react-hooks/exhaustive-deps

  // al pasar el mouse por una comuna: su nombre, el valor y su lugar (el tooltip sigue al puntero sin re-renderizar)
  const [comunaBajo, setComunaBajo] = useState("");
  const tooltip = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!viewer || !featuresComunas?.length) return;
    const h = new ScreenSpaceEventHandler(viewer.scene.canvas);
    let cuadro = 0;
    let ultimo: Cartesian2 | null = null;
    h.setInputAction((m: ScreenSpaceEventHandler.MotionEvent) => {
      ultimo = m.endPosition;
      if (tooltip.current) tooltip.current.style.transform = `translate(${ultimo.x + 14}px, ${ultimo.y + 14}px)`;
      if (cuadro) return;
      cuadro = requestAnimationFrame(() => {
        cuadro = 0;
        if (!ultimo || viewer.isDestroyed()) return;
        const p = viewer.scene.pick(ultimo);
        const info = defined(p) && p.id instanceof Entity ? p.id.properties?.getValue(JulianDate.now())?.info : null;
        setComunaBajo(info?.tipo === "comuna" ? info.cut : "");
      });
    }, ScreenSpaceEventType.MOUSE_MOVE);
    return () => {
      cancelAnimationFrame(cuadro);
      if (!h.isDestroyed()) h.destroy();
      setComunaBajo("");
    };
  }, [viewer, featuresComunas]);
  const comunaPorCut = useMemo(() => new Map((featuresComunas ?? []).map((f) => [f.properties.cut, f.properties])),
                               [featuresComunas]);

  // ---------- las etiquetas: Cesium dice dónde va cada una y la página escribe el texto (globo/etiquetas.ts) ----------
  useEffect(() => {
    if (!viewer || !capaEtiquetas.current) return;
    const capa = new CapaEtiquetas(viewer, capaEtiquetas.current);
    etiquetas.current = capa;
    const quitar = viewer.scene.postRender.addEventListener(() => capa.pintar());
    viewer.scene.requestRender();
    return () => { quitar(); capa.destruir(); etiquetas.current = null; };
  }, [viewer]);

  // ---------- marcar desde el panel ----------
  useEffect(() => {
    if (!viewer || !marca) return;
    const rumbo = viewer.camera.heading, inclinacion = CMath.toRadians(-35), rango = marca.distancia ?? 3500;
    const centro = centroVisible(viewer, Cartesian3.fromDegrees(marca.lon, marca.lat), rumbo, inclinacion, rango);
    viewer.camera.flyToBoundingSphere(new BoundingSphere(centro, 200), {
      offset: new HeadingPitchRange(rumbo, inclinacion, rango), duration: 1.6,
    });
  }, [viewer, marca]);

  return (
    <>
      <div ref={div} className="globo-lienzo" />
      <div ref={capaEtiquetas} className="globo-etiquetas" aria-hidden />
      {viewer && (!inactivo || explorando) && (
        <Navegacion viewer={viewer} onMover={() => { movio.current = true; }} pendiente={pendiente}
                    vista={modo === "ion" ? vista : undefined} onVista={(v) => { setVista(v); guardarVista(v); }}
                    volver={lugar ? { texto: `Volver a ${lugar.nombre}`,
                                      ir: () => { movio.current = false; setPendiente(null);
                                                  volarAlLugar(lugar, lugarVolado.current?.radio ?? Math.max(lugar.radio_m, 3000)); } }
                          : undefined} />
      )}
      {comunas && (
        <div ref={tooltip} className="globo-tooltip" hidden={!comunaBajo || !comunaPorCut.get(comunaBajo)} aria-hidden>
          {comunaBajo && comunaPorCut.get(comunaBajo) && (
            <TooltipComuna p={comunaPorCut.get(comunaBajo)!} c={comunas} />
          )}
        </div>
      )}
      {viewer && (
        <>
          <Cuadra viewer={viewer} modo={modo} ranura={(!inactivo || explorando) && ranura ? ranura : null} lugar={lugar}
                  abierto={panel === "cuadra"} onAbrir={(a) => onPanel?.(a ? "cuadra" : null)}
                  onCapturar={(c) => { capturando.current = c; if (c) setSeleccion(null); }}
                  onEdificios={(propios) => { if (edificiosCesium.current) edificiosCesium.current.show = !propios; }}
                  inicial={enlace.punto} sinVuelo={!!enlace.vista} pedido={pedidoCuadra} />
          <Division viewer={viewer} modo={modo} ranura={(!inactivo || explorando) && ranura ? ranura : null}
                    abierto={panel === "antes"} onAbrir={(a) => onPanel?.(a ? "antes" : null)} />
        </>
      )}
      {seleccion && <Ficha s={seleccion} escenario={escenario} comunas={comunas} comunaPorCut={comunaPorCut}
                           onCerrar={() => setSeleccion(null)}
                           onCuadra={(pedido) => { setSeleccion(null); setPedidoCuadra({ ...pedido, n: Date.now() }); }} />}
    </>
  );
}

function TooltipComuna({ p, c }: { p: PropsComuna; c: CapaComunas }) {
  const e = c.estilo[p.cut];
  return (
    <>
      <strong>{p.comuna}</strong>
      <small>{e?.valor ?? "Sin dato"}{e?.percentil !== null && e?.percentil !== undefined ? ` · percentil ${miles(e.percentil)}` : ""}</small>
      {e?.puesto && <small>{e.puesto}° de {e.de} en {c.ambito}</small>}
      {c.clima && c.clima.dia >= 0 && c.clima.mapa.comunas[p.cut]?.cielo[c.clima.dia] && (
        <small>{c.clima.mapa.comunas[p.cut].cielo[c.clima.dia]}</small>
      )}
    </>
  );
}

function Ficha({ s, escenario, comunas, comunaPorCut, onCerrar, onCuadra }: {
  s: Seleccion; escenario: EscenarioId; comunas?: CapaComunas | null; comunaPorCut: Map<string, PropsComuna>;
  onCerrar: () => void;
  /** «Ver su cuadra»: lleva la herramienta «Tu cuadra» al punto del proyecto. */
  onCuadra?: (pedido: Omit<PedidoCuadra, "n">) => void;
}) {
  const comuna = s.tipo === "comuna" ? comunaPorCut.get(s.cut) : undefined;
  if (s.tipo === "comuna" && (!comuna || !comunas)) return null;
  return (
    <aside className="globo-ficha tarjeta" aria-live="polite">
      {/* en el celular la ficha es una hoja: se baja con el dedo o se cierra con su × (la de escritorio se esconde) */}
      <AsaHoja onCerrar={onCerrar} />
      <button type="button" className="globo-cerrar" onClick={onCerrar} aria-label="Cerrar">×</button>
      {s.tipo === "fuente" && (
        <>
          <p className="antetitulo">≈ Fuente simulada · {s.f.tipo_nombre}</p>
          <h3>{s.f.nombre}</h3>
          <p className="nota">
            Emite {s.f.contaminante} a ~{miles(s.f.altura_m)} m.{" "}
            {s.f.intensidad[escenario] > 0 ? `Intensidad relativa ${miles(s.f.intensidad[escenario], 2)}.`
              : "En este escenario aún no emite: tiene RCA, pero la SMA no la ha fiscalizado."}
          </p>
          <p className="nota">{s.f.fundamento}</p>
          <ul className="globo-lista">
            {s.f.proyectos.map((p) => (
              <li key={p.nombre + p.url}>
                {p.url ? <a href={p.url} target="_blank" rel="noreferrer">{p.nombre}</a> : p.nombre}
                <small> · {p.escenario === "hoy" ? `fiscalizado ${p.fiscalizaciones} veces` : "RCA aprobada, sin fiscalizar"}</small>
              </li>
            ))}
          </ul>
          {s.f.total_proyectos > s.f.proyectos.length && <p className="nota">y {s.f.total_proyectos - s.f.proyectos.length} proyectos más en el mismo lugar.</p>}
          <small className="dato-fuente">{s.f.fuente}</small>
        </>
      )}
      {s.tipo === "estacion" && (
        <>
          <p className="antetitulo">✔ Estación SINCA · {s.e.activa ? "activa" : "sin datos recientes"}</p>
          <h3>{s.e.nombre}</h3>
          <p className="nota">{s.e.propietario}</p>
          <ul className="globo-lista">
            {s.e.parametros.map((p) => (
              <li key={p.parametro}>
                <strong>{p.parametro}</strong> {p.promedio !== null ? `${miles(p.promedio, 1)} ${p.unidad}` : "—"} en {p.anio}
                {p.razon_norma !== null && <small> · {miles(p.razon_norma * 100)}% de la norma anual ({miles(p.norma_anual)})</small>}
                {!p.vigente && <small> · dejó de medirse en {p.hasta.slice(0, 4)}</small>}
              </li>
            ))}
          </ul>
          <small className="dato-fuente"><a href={s.e.url} target="_blank" rel="noreferrer">SINCA · MMA</a> · promedios anuales orientativos</small>
        </>
      )}
      {s.tipo === "comuna" && comuna && comunas?.clima && (
        <FichaClima cut={comuna.cut} nombre={comuna.comuna} region={comuna.region} propia={comuna.cut === comunas.propia}
                    clima={comunas.clima} />
      )}
      {s.tipo === "comuna" && comuna && comunas && !comunas.clima && (() => {
        const e = comunas.estilo[comuna.cut];
        const ind = comunas.indicador;
        const porHabitante = ind.unidad.includes("hab") || ind.id === "dim:seguridad";
        return (
          <>
            <p className="antetitulo">✔ {comuna.region} · {ind.nombre}</p>
            <h3>{comuna.comuna}{comuna.cut === comunas.propia ? " · tu comuna" : ""}</h3>
            <p className="nota">
              <strong>{e?.valor ?? "Sin dato"}</strong>
              {e?.percentil !== null && e?.percentil !== undefined && <> · percentil {miles(e.percentil)} del país</>}
              {e?.puesto && <> · {e.puesto}° de {e.de} en {comunas.ambito} (1° = {comunas.palabras.mejor.replace(/s$/, "")})</>}
            </p>
            {porHabitante && comuna.poblacion !== null && comuna.poblacion < 10000 && (
              <p className="nota">Tiene {miles(comuna.poblacion)} habitantes: con poca población, pocos casos mueven mucho la
                tasa (y en comunas mineras o turísticas la población flotante no está en el censo).</p>
            )}
            <ul className="globo-lista">
              {comunas.dimensiones.map((d) => (
                <li key={d.clave}>{d.nombre}: {comuna.rangos[d.clave] !== undefined ? <>percentil {miles(comuna.rangos[d.clave])}</>
                  : <span className="sin-dato">sin dato</span>}</li>
              ))}
              {comuna.lugar && comuna.de && <li>Índice comparativo: lugar {comuna.lugar} de {comuna.de} en el país ·{" "}
                <a href={enlaceIndice(comuna.comuna)} target="_blank" rel="noreferrer">cómo se calcula</a></li>}
            </ul>
            <small className="dato-fuente">{ind.fuente}{ind.fecha ? ` · ${ind.fecha}` : ""} · percentil frente a las comunas con
              dato ({lectura(ind)})</small>
            {ind.advertencia && <small className="dato-advertencia">{ind.advertencia}</small>}
          </>
        );
      })()}
      {s.tipo === "proyecto" && (
        <>
          {/* un detalle largo (p. ej. la explicación de una tasa) va como texto, no como rótulo en mayúsculas */}
          {(s.p.estado || (s.p.detalle ?? "").length <= 60) && (
            <p className="antetitulo">{s.p.estado ? ESTADO[s.p.estado].texto : s.p.detalle || s.p.tipo}</p>
          )}
          <h3>{s.p.url ? <a href={s.p.url} target="_blank" rel="noreferrer">{s.p.nombre}</a> : s.p.nombre}</h3>
          {s.p.titular && <p className="nota">{s.p.titular}</p>}
          {!s.p.estado && (s.p.detalle ?? "").length > 60 && <p className="nota">{s.p.detalle}</p>}
          <small className="dato-fuente">{s.p.fuente}{s.p.fecha ? ` · ${s.p.fecha}` : ""}</small>
          {s.p.id?.startsWith("seia:") && <Expediente id={s.p.id} />}
          {onCuadra && typeof s.p.lat === "number" && typeof s.p.lon === "number" && (() => {
            // un permiso de edificación del INE dice sus unidades y sus pisos: la simulación parte con esos números
            const pisos = s.p.tipo === "permiso" ? Number(/(\d+) pisos/.exec(s.p.nombre ?? "")?.[1]) : NaN;
            const unidades = s.p.tipo === "permiso" ? Number(/([\d.]+) unidades/.exec(s.p.nombre ?? "")?.[1]?.replace(/\./g, "")) : NaN;
            const conDatos = pisos >= 1 && unidades >= 1;
            // las «unidades» de un comercio, una bodega o una oficina no son viviendas: ahí no llega gente a vivir
            const habitacional = /casa|vivienda|departamento|edificio o bloque|habitacional/i.test(s.p.nombre ?? "");
            return (
              <button type="button" className="boton-secundario ficha-cuadra"
                      onClick={() => onCuadra({ lat: s.p.lat!, lon: s.p.lon!, ...(conDatos ? { pisos, viviendas: habitacional ? unidades : 0, nombre: s.p.nombre } : {}) })}>
                {conDatos ? "Simular este edificio: vecinos y sombra" : "Ver su cuadra: quién vive alrededor"}
              </button>
            );
          })()}
        </>
      )}
    </aside>
  );
}

/** Ficha de una comuna con la capa «Clima»: el día elegido y los 7 días, con su fuente. */
function FichaClima({ cut, nombre, region, propia, clima }: {
  cut: string; nombre: string; region: string; propia: boolean; clima: NonNullable<CapaComunas["clima"]>;
}) {
  const { mapa, dia, variable } = clima;
  const c = mapa.comunas[cut];
  if (!c) return <><h3>{nombre}</h3><p className="nota">Sin pronóstico para esta comuna.</p></>;
  const serie = (id: string) => (c[id] as (number | null)[] | undefined) ?? [];
  const grados = (x: number | null | undefined) => (x === null || x === undefined ? "—" : `${miles(x, 0)}°`);
  return (
    <>
      <p className="antetitulo">≈ Pronóstico · {region}</p>
      <h3>{nombre}{propia ? " · tu comuna" : ""}</h3>
      <p className="nota">
        <strong>{variable.nombre}, {nombreDia(mapa.fechas, dia).toLowerCase()}: {textoClima(valorClima(c, variable, dia), variable)}</strong>
        {dia !== SEMANA && c.cielo[dia] ? ` · ${c.cielo[dia]}` : ""}
      </p>
      <ul className="globo-lista">
        {mapa.fechas.map((f, i) => (
          <li key={f} className={i === dia ? "clima-dia activo" : "clima-dia"}>
            <strong>{nombreDia(mapa.fechas, i)}</strong> · {c.cielo[i] ?? "—"} · {grados(serie("temp_min")[i])} / {grados(serie("temp_max")[i])}
            {(serie("lluvia_prob")[i] ?? 0) > 0 && <> · lluvia {miles(serie("lluvia_prob")[i]!, 0)} %{(serie("lluvia_mm")[i] ?? 0) > 0 ? ` (${miles(serie("lluvia_mm")[i]!, 1)} mm)` : ""}</>}
            {(serie("nieve")[i] ?? 0) > 0 && <> · nieve {miles(serie("nieve")[i]!, 1)} cm</>}
          </li>
        ))}
      </ul>
      <small className="dato-fuente"><a href={mapa.url} target="_blank" rel="noreferrer">{mapa.fuente}</a> · {mapa.licencia} ·
        punto: {c.origen} ({miles(c.lat, 2)}, {miles(c.lon, 2)})</small>
      <small className="dato-advertencia">{mapa.nota}</small>
    </>
  );
}
