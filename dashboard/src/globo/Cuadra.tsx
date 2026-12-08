import {
  BoundingSphere, Cartesian2, Cartesian3, Cartographic, Color, CustomDataSource, HeadingPitchRange,
  HeightReference, Math as CMath, PolygonHierarchy, PolylineDashMaterialProperty, sampleTerrainMostDetailed,
  ScreenSpaceEventHandler, ScreenSpaceEventType, VerticalOrigin, type Viewer,
} from "cesium";
import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { alturasCuadra, cuadra as pedirCuadra, edificiosCuadra, interpretarCuadra, normaCuadra, simularEdificio } from "../api";
import { AZUL } from "../clima";
import { ESCALA_PRECIO } from "../comunas";
import { Borrador, CERTEZA, fechaCorta, miles, SelloEstado } from "../componentes/comun";
import type {
  AlturasCuadra, Cuadra as DatosCuadra, EdificiosCuadra, GeoManzanas, InterpretacionCuadra, Lugar, MapaConfig, NormaCuadra,
  Simulacion,
} from "../tipos";
import { duracion } from "./camara";
import { STATUS } from "./colores";
import { escribirEnlace, type PuntoEnlace } from "./enlace";

import { etiqueta } from "./etiquetas";

import { AsaHoja } from "../componentes/AsaHoja";

type Modo = MapaConfig["proveedor"];
interface Punto { lat: number; lon: number }

const RADIOS = [300, 500, 1000];
/** Cortes de «personas por manzana» para pintar: hasta 50, 150, 300, 600 y más. */
const CORTES_GENTE = [50, 150, 300, 600];
const GRIS = "#8a8f98";
const ALTO_SIN_DATO = 3; // m: un edificio sin altura anotada se dibuja bajo y gris, nunca con una altura inventada
const RADIO_EDIFICIOS = 400; // m: más lejos son miles de edificios y el globo se pone lento
/** Cuánto debe pasarse una altura estimada desde satélite para decir «parece superar»: su error típico ronda los 4 m. */
const MARGEN_ESTIMADA = 6;
const MARGEN_ANOTADA = 1;
export type Pintar = "pisos" | "desde" | "norma";
const GRAVEDAD = { alta: "Importante", media: "Conviene mirar", info: "Para saber" } as const;
const TIPO_PASO: Record<string, string> = {
  denuncia: "Denuncia", reclamo: "Reclamo", solicitud: "Pregunta formal", participacion: "Participa", reunion: "Reunión",
  prevencion: "Prevención",
};
/** Tramos de «desde qué año se ve»: los más recientes, más intensos. */
const TRAMOS_DESDE: [number, string][] = [[2019, "2017 a 2019"], [2021, "2020 y 2021"], [2023, "2022 y 2023"]];
const COLOR_DESDE = ["#f9b27f", "#f47230", "#c9501a"];

/** ¿El punto está dentro del multipolígono? (rayo horizontal; coordenadas en grados) */
function dentro(lon: number, lat: number, multi: number[][][][]): boolean {
  const enAnillo = (a: number[][]) => {
    let d = false;
    for (let i = 0, j = a.length - 1; i < a.length; j = i++) {
      const [xi, yi] = a[i], [xj, yj] = a[j];
      if ((yi > lat) !== (yj > lat) && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) d = !d;
    }
    return d;
  };
  return multi.some(([exterior, ...huecos]) => enAnillo(exterior) && !huecos.some(enAnillo));
}

/** «Ver su cuadra» desde la ficha de un proyecto. Con `pisos` y `viviendas` (un permiso del INE), simula de inmediato. */
export interface PedidoCuadra {
  lat: number; lon: number; n: number; pisos?: number; viviendas?: number; nombre?: string;
  /** Además, abre «¿Qué significa y qué puedo hacer?» apenas estén los datos (lo pide AnIA). */
  leer?: boolean;
  /** El dato por el que se preguntó (el comienzo de su clave, p. ej. «norma.altura»): va primero y resaltado. */
  primero?: string;
  /** Cómo pintar los edificios al abrir (por omisión, por pisos). «desde»: por el año en que aparecen. */
  pintar?: Pintar;
}

interface Props {
  viewer: Viewer;
  modo: Modo;
  /** Donde se dibuja el botón y el panel: la fila de controles del globo, junto a «Capas». */
  ranura: HTMLElement | null;
  lugar?: Lugar;
  abierto: boolean;
  onAbrir: (abierto: boolean) => void;
  /** Mientras la persona elige un punto, el clic del globo no abre fichas ni lanza consultas. */
  onCapturar: (capturando: boolean) => void;
  /** Con los edificios de esta herramienta a la vista, el globo esconde los suyos (Cesium OSM Buildings). */
  onEdificios: (propios: boolean) => void;
  /** El punto que traía el enlace (#p=lat,lon,radio). */
  inicial?: PuntoEnlace;
  /** El enlace también traía la cámara: el punto inicial se dibuja sin mover el mapa. */
  sinVuelo?: boolean;
  /** «Ver su cuadra» desde la ficha de un proyecto: `n` cambia en cada pedido. */
  pedido?: PedidoCuadra;
}

/** El punto del suelo bajo el cursor (terreno, edificios 3D o el elipsoide). */
function puntoEn(viewer: Viewer, pos: Cartesian2): Punto | null {
  const rayo = viewer.camera.getPickRay(pos);
  let c = rayo && viewer.scene.globe ? viewer.scene.globe.pick(rayo, viewer.scene) : undefined;
  if (!c && viewer.scene.pickPositionSupported) c = viewer.scene.pickPosition(pos);
  c ??= viewer.camera.pickEllipsoid(pos) ?? undefined;
  if (!c) return null;
  const g = Cartographic.fromCartesian(c);
  return { lat: CMath.toDegrees(g.latitude), lon: CMath.toDegrees(g.longitude) };
}

function circulo(p: Punto, radio: number, n = 96): Cartesian3[] {
  const mLat = 111_194.9, mLon = mLat * Math.cos(CMath.toRadians(p.lat));
  return Array.from({ length: n + 1 }, (_, i) => {
    const a = (2 * Math.PI * i) / n;
    return Cartesian3.fromDegrees(p.lon + (radio * Math.sin(a)) / mLon, p.lat + (radio * Math.cos(a)) / mLat);
  });
}

/**
 * Suma una fuente de datos al globo y devuelve cómo quitarla. `dataSources.add` termina en otro turno: si la limpieza
 * llega antes (React monta dos veces cada efecto en desarrollo), `remove` no la encuentra y la capa quedaría pegada
 * para siempre. Aquí, si ya se pidió quitarla, se quita apenas termina de entrar.
 */
function montar(viewer: Viewer, ds: CustomDataSource): () => void {
  let quitada = false;
  const quitar = () => { if (!viewer.isDestroyed()) viewer.dataSources.remove(ds, true); };
  void viewer.dataSources.add(ds).then(() => { if (quitada) quitar(); });
  return () => { quitada = true; quitar(); };
}

const anillo = (coords: number[][]) => Cartesian3.fromDegreesArray(coords.flatMap(([x, y]) => [x, y]));

function centroDe(coords: number[][]): Punto {
  const n = coords.length || 1;
  return { lon: coords.reduce((a, c) => a + c[0], 0) / n, lat: coords.reduce((a, c) => a + c[1], 0) / n };
}

function tramo(valor: number, cortes: number[]): number {
  const i = cortes.findIndex((c) => valor <= c);
  return i === -1 ? cortes.length : i;
}

const distancia = (m: number) => (m < 1000 ? `${miles(m)} m` : `${miles(m / 1000, 1)} km`);

/** Cuadrito de color con su texto, para las leyendas del panel. */
function Muestra({ color, texto }: { color: string; texto: string }) {
  return (
    <span className="capa-leyenda-item">
      <span className="capa-leyenda-color" style={{ background: color }} aria-hidden="true" />{texto}
    </span>
  );
}

function Fuente({ certeza, fuente, url, fecha }: { certeza: keyof typeof CERTEZA; fuente: string; url?: string; fecha?: string }) {
  if (!fuente) return null;
  return (
    <small className="dato-fuente">
      <span className={`cuadra-certeza sello-${certeza}`} title={CERTEZA[certeza].texto}>{CERTEZA[certeza].icono}</span>{" "}
      {url ? <a href={url} target="_blank" rel="noreferrer">{fuente}</a> : fuente}{fecha ? ` · ${fechaCorta(fecha)}` : ""}
    </small>
  );
}

/**
 * «Tu cuadra»: la persona marca un punto del mapa y ve lo que hay alrededor (manzanas del Censo 2024, proyectos,
 * salud, Carabineros y plazas), los edificios en 3D pintados por pisos y, si quiere, simula un edificio nuevo: la
 * sombra que daría el día con menos sol y cuánta gente llegaría. Todo con su fuente; lo simulado va marcado ≈.
 */
export function Cuadra({ viewer, modo, ranura, lugar, abierto, onAbrir, onCapturar, onEdificios, inicial, sinVuelo, pedido }: Props) {
  const [punto, setPunto] = useState<Punto | null>(inicial ? { lat: inicial.lat, lon: inicial.lon } : null);
  const [radio, setRadio] = useState(inicial && RADIOS.includes(inicial.radio) ? inicial.radio : 500);
  const [eligiendo, setEligiendo] = useState(false);
  const [datos, setDatos] = useState<DatosCuadra | null>(null);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState("");
  // Los edificios en 3D se ven de entrada: es lo que hace entender la cuadra de un vistazo (se pueden apagar)
  const [verEdificios, setVerEdificios] = useState(true);
  const [edificios, setEdificios] = useState<EdificiosCuadra | null>(null);
  const [errorEdificios, setErrorEdificios] = useState("");
  // la altura que permite el plan (donde está publicada) y la estimada desde satélite: llegan aparte, sin frenar lo demás
  const [norma, setNorma] = useState<NormaCuadra | null>(null);
  // el dato que respondería la pregunta de un caso de la portada: se muestra primero (PedidoCuadra.primero)
  const [primero, setPrimero] = useState("");
  const [normaEstado, setNormaEstado] = useState<"" | "cargando" | "error">("");
  const [alturas, setAlturas] = useState<AlturasCuadra | null>(null);
  const [alturasEstado, setAlturasEstado] = useState<"" | "cargando" | "error">("");
  const [pintar, setPintar] = useState<Pintar>("pisos");
  // de los datos a la acción: qué significa lo encontrado y qué pasos dar
  const [lectura, setLectura] = useState<InterpretacionCuadra | null>(null);
  const [leyendo, setLeyendo] = useState(false);
  const [errorLectura, setErrorLectura] = useState("");
  const basesSuelo = useRef<{ de: EdificiosCuadra; bases: number[] } | null>(null);
  const [intento, setIntento] = useState(0);
  const [forma, setForma] = useState({ pisos: "20", viviendas: "200", frente_m: "30", fondo_m: "30" });
  const [sim, setSim] = useState<Simulacion | null>(null);
  const [simulando, setSimulando] = useState(false);
  const [errorSim, setErrorSim] = useState("");
  const [hora, setHora] = useState(0);
  // de qué permiso salieron los pisos y las viviendas de la simulación, si la persona llegó desde su ficha
  const [desde, setDesde] = useState("");
  const simPendiente = useRef(false);
  const lecturaPendiente = useRef(false);
  const oscuro = modo !== "osm";
  const suelo = modo === "osm" ? HeightReference.NONE : HeightReference.CLAMP_TO_GROUND;
  const rampaGente = oscuro ? ESCALA_PRECIO.oscuro : ESCALA_PRECIO.claro;
  const rampaPisos = oscuro ? AZUL.oscuro : AZUL.claro;
  // de dónde vino el punto: si la persona lo tocó en el mapa ya lo está mirando y la cámara no se mueve
  const origen = useRef<"clic" | "otro">("otro");
  // el punto que traía el enlace, si el enlace también traía la cámara: se dibuja sin mover el mapa
  const puntoQuieto = useRef(inicial && sinVuelo ? punto : null);

  const elegir = (p: Punto, de: "clic" | "otro") => {
    origen.current = de;
    setPrimero(""); // otro punto ya no responde la pregunta del caso
    setPunto(p);
    setSim(null);
    setErrorSim("");
    setEdificios(null);
    setAlturas(null);
    setNorma(null);
    setLectura(null);
    setErrorLectura("");
  };

  // ---------- abrir, cerrar y elegir el punto ----------
  useEffect(() => {
    if (abierto && !punto) setEligiendo(true);
    if (!abierto) setEligiendo(false);
  }, [abierto]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!pedido) return;
    elegir({ lat: pedido.lat, lon: pedido.lon }, "otro");
    setPrimero(pedido.primero ?? "");
    setVerEdificios(true);
    setPintar(pedido.pintar ?? "pisos");
    setEligiendo(false);
    onAbrir(true);
    lecturaPendiente.current = !!pedido.leer;
    if (pedido.pisos && pedido.viviendas !== undefined) {
      setForma((f) => ({ ...f, pisos: String(pedido.pisos), viviendas: String(pedido.viviendas) }));
      setDesde(pedido.nombre ?? ""); // sin nombre no viene de un permiso: es un edificio que la persona imaginó
      simPendiente.current = true;
    } else {
      setDesde("");
    }
  }, [pedido?.n]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    onCapturar(eligiendo);
    if (!eligiendo) return;
    const lienzo = viewer.scene.canvas;
    lienzo.style.cursor = "crosshair";
    const h = new ScreenSpaceEventHandler(lienzo);
    h.setInputAction((e: ScreenSpaceEventHandler.PositionedEvent) => {
      const p = puntoEn(viewer, e.position);
      if (!p) return;
      elegir(p, "clic");
      setEligiendo(false);
    }, ScreenSpaceEventType.LEFT_CLICK);
    const salir = (e: KeyboardEvent) => { if (e.key === "Escape") setEligiendo(false); };
    window.addEventListener("keydown", salir);
    return () => {
      lienzo.style.cursor = "";
      window.removeEventListener("keydown", salir);
      if (!h.isDestroyed()) h.destroy();
      onCapturar(false);
    };
  }, [viewer, eligiendo]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------- los datos del punto ----------
  useEffect(() => {
    escribirEnlace({ punto: punto ? { ...punto, radio } : null });
    if (!punto) { setDatos(null); setError(""); return; }
    const control = new AbortController();
    setCargando(true);
    setError("");
    pedirCuadra(punto.lat, punto.lon, radio, control.signal)
      .then((d) => { setDatos(d); setCargando(false); })
      .catch((e) => {
        if (control.signal.aborted) return;
        setDatos(null);
        setCargando(false);
        setError((e as Error).message || "No pudimos leer este punto.");
      });
    return () => control.abort();
  }, [punto, radio]);

  // la norma del plan regulador: consulta lenta (GeoIDE), aparte de los datos del punto
  useEffect(() => {
    if (!punto) { setNorma(null); setNormaEstado(""); return; }
    const control = new AbortController();
    setNormaEstado("cargando");
    normaCuadra(punto.lat, punto.lon, Math.min(radio, RADIO_EDIFICIOS), control.signal)
      .then((n) => { setNorma(n); setNormaEstado(""); })
      .catch(() => { if (!control.signal.aborted) { setNorma(null); setNormaEstado("error"); } });
    return () => control.abort();
  }, [punto, radio, intento]); // eslint-disable-line react-hooks/exhaustive-deps

  const encuadrar = async () => {
    if (!punto) return;
    const p = punto;
    // Con relieve, el suelo no está a la altura del elipsoide (en Santiago, unos 550 m más arriba; en La Dehesa, 850):
    // si se apunta a altura 0 la cámara mira un punto bajo tierra y la cuadra queda corrida hacia arriba, casi fuera.
    let alto = 0;
    if (modo === "ion") {
      const carto = Cartographic.fromDegrees(p.lon, p.lat);
      const espera = new Promise<null>((listo) => setTimeout(() => listo(null), 2500));
      const muestra = await Promise.race([sampleTerrainMostDetailed(viewer.terrainProvider, [carto]).catch(() => null), espera]);
      if (viewer.isDestroyed()) return;
      alto = muestra?.[0]?.height ?? viewer.scene.globe.getHeight(carto) ?? 0;
    }
    viewer.camera.flyToBoundingSphere(new BoundingSphere(Cartesian3.fromDegrees(p.lon, p.lat, alto), radio), {
      offset: new HeadingPitchRange(viewer.camera.heading, CMath.toRadians(-45), radio * 3.4), duration: duracion(1.4),
    });
  };
  useEffect(() => {
    if (!punto) return;
    if (punto === puntoQuieto.current) return;
    const lejos = viewer.camera.positionCartographic.height > radio * 12;
    if (origen.current !== "clic" || lejos) void encuadrar();
  }, [punto]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------- el punto, el radio, las manzanas y los servicios más cercanos ----------
  const afectadas = useMemo(() => new Map((sim?.manzanas.features ?? []).map((f) => [f.properties.id, f.properties])), [sim]);
  useEffect(() => {
    if (!punto) return;
    const ds = new CustomDataSource("cuadra");
    ds.entities.add({
      position: Cartesian3.fromDegrees(punto.lon, punto.lat),
      point: { pixelSize: 13, color: Color.fromCssColorString("#f47230"), outlineColor: Color.WHITE, outlineWidth: 3,
               heightReference: suelo, disableDepthTestDistance: Number.POSITIVE_INFINITY },
      // con terreno, la etiqueta también va pegada al suelo: si no, queda a nivel del mar, lejos de su punto
      label: { ...etiqueta(sim ? "Edificio simulado" : "Tu punto", 9e5), pixelOffset: new Cartesian2(0, -16), heightReference: suelo },
    });
    ds.entities.add({
      polyline: { positions: circulo(punto, radio), width: 2.5, clampToGround: true,
                  material: new PolylineDashMaterialProperty({ color: Color.WHITE.withAlpha(0.9), dashLength: 14 }) },
    });
    const pintar = (geo: GeoManzanas | undefined, conSombra: boolean) => {
      for (const f of geo?.features ?? []) {
        const p = f.properties;
        const gente = p.personas ?? 0;
        const sombra = conSombra ? afectadas.get(p.id) : undefined;
        if (conSombra && !sombra) continue;
        const color = Color.fromCssColorString(gente ? rampaGente[tramo(gente, CORTES_GENTE)] : GRIS);
        for (const [exterior, ...huecos] of f.geometry.coordinates) {
          if (!conSombra) {
            ds.entities.add({
              polygon: { hierarchy: new PolygonHierarchy(anillo(exterior), huecos.map((h) => new PolygonHierarchy(anillo(h)))),
                         material: color.withAlpha(gente ? 0.42 : 0.12) },
            });
            ds.entities.add({ polyline: { positions: anillo(exterior), width: 1, clampToGround: true, material: Color.WHITE.withAlpha(0.55) } });
          } else {
            ds.entities.add({ polyline: { positions: anillo(exterior), width: 3, clampToGround: true, material: Color.WHITE } });
          }
        }
        if (sombra?.pierden_sol) {
          const c = centroDe(f.geometry.coordinates[0][0]);
          ds.entities.add({
            position: Cartesian3.fromDegrees(c.lon, c.lat),
            label: { ...etiqueta(`≈ ${miles(sombra.pierden_sol)} con menos sol`, 4000), heightReference: suelo,
                     pixelOffset: new Cartesian2(0, 0), verticalOrigin: VerticalOrigin.CENTER },
          });
        }
      }
    };
    pintar(datos?.manzanas, false);
    if (sim) pintar(sim.manzanas, true);
    for (const s of datos?.puntos ?? []) {
      ds.entities.add({
        position: Cartesian3.fromDegrees(s.lon, s.lat),
        point: { pixelSize: 9, color: Color.fromCssColorString(s.tipo === "salud" ? "#1f9d55" : "#257de0"), outlineColor: Color.WHITE,
                 outlineWidth: 2, heightReference: suelo, disableDepthTestDistance: Number.POSITIVE_INFINITY },
        label: { ...etiqueta(s.nombre, 6000), heightReference: suelo },
      });
    }
    const quitar = montar(viewer, ds);
    viewer.scene.requestRender();
    return quitar;
  }, [viewer, punto, radio, datos, sim, afectadas, modo]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------- edificios en 3D, pintados por pisos ----------
  const puedeEdificios = modo !== "google3d"; // en la foto 3D de Google los edificios ya están
  useEffect(() => {
    if (!punto || !verEdificios || !puedeEdificios) { setEdificios(null); setErrorEdificios(""); return; }
    const control = new AbortController();
    setErrorEdificios("");
    edificiosCuadra(punto.lat, punto.lon, Math.min(radio, RADIO_EDIFICIOS), control.signal)
      .then(setEdificios)
      .catch((e) => { if (!control.signal.aborted) setErrorEdificios((e as Error).message || "No pudimos traer los edificios."); });
    return () => control.abort();
  }, [punto, radio, verEdificios, puedeEdificios, intento]);

  // con los edificios en pantalla, se pide su altura estimada desde satélite (tarda unos segundos la primera vez)
  useEffect(() => {
    if (!punto || !edificios || !verEdificios) { setAlturas(null); setAlturasEstado(""); return; }
    const control = new AbortController();
    setAlturasEstado("cargando");
    alturasCuadra(punto.lat, punto.lon, Math.min(radio, RADIO_EDIFICIOS), control.signal)
      .then((a) => { setAlturas(a); setAlturasEstado(""); })
      .catch(() => { if (!control.signal.aborted) { setAlturas(null); setAlturasEstado("error"); } });
    return () => control.abort();
  }, [edificios, verEdificios]); // eslint-disable-line react-hooks/exhaustive-deps

  const hayDesde = !!alturas?.disponible;
  const hayNorma = !!norma?.zonas?.features.length;
  const pintarPor: Pintar = (pintar === "desde" && !hayDesde) || (pintar === "norma" && !hayNorma) ? "pisos" : pintar;

  useEffect(() => {
    if (!edificios || !verEdificios) return;
    let vivo = true;
    let quitar = () => {};
    const ds = new CustomDataSource("cuadra:edificios");
    const feats = edificios.geojson.features;
    const cortes = edificios.tramos.slice(0, -1).map((t) => t.hasta);
    (async () => {
      // con terreno (Cesium ion), cada edificio parte de la altura del suelo en su centro; sin terreno, de cero.
      // Se mide una vez por juego de edificios: cambiar cómo se pintan no vuelve a consultar el terreno.
      let bases: number[] = basesSuelo.current?.de === edificios ? basesSuelo.current.bases : feats.map(() => 0);
      if (modo === "ion" && feats.length && basesSuelo.current?.de !== edificios) {
        const cartos = feats.map((f) => { const c = centroDe(f.geometry.coordinates[0]); return Cartographic.fromDegrees(c.lon, c.lat); });
        const espera = new Promise<null>((r) => setTimeout(() => r(null), 8000));
        const r = await Promise.race([sampleTerrainMostDetailed(viewer.terrainProvider, cartos).catch(() => null), espera]);
        if (r) bases = r.map((c) => c.height ?? 0);
        basesSuelo.current = { de: edificios, bases };
      }
      if (!vivo || viewer.isDestroyed()) return;
      const zonas = norma?.zonas?.features ?? [];
      feats.forEach((f, i) => {
        const p = f.properties;
        const est = alturas?.estimadas[p.id];
        // la altura anotada en OpenStreetMap manda; la estimada desde satélite solo llena lo que falta, y va marcada
        const estimada = !p.altura_m && !!est?.altura_m;
        const altura = p.altura_m ?? est?.altura_m ?? null;
        const pisos = p.pisos ?? est?.pisos ?? null;
        const c = centroDe(f.geometry.coordinates[0]);
        const zona = pintarPor === "norma" ? zonas.find((z) => dentro(c.lon, c.lat, z.geometry.coordinates)) : undefined;
        let tono = GRIS, veredicto = "";
        if (pintarPor === "pisos") {
          if (pisos) tono = rampaPisos[tramo(pisos, cortes)];
        } else if (pintarPor === "desde") {
          if (est?.cambio && est.desde) tono = COLOR_DESDE[tramo(est.desde, TRAMOS_DESDE.slice(0, -1).map((t) => t[0]))];
        } else if (zona && altura) {
          const tope = zona.properties.altura_max_m;
          const supera = altura > tope + (estimada ? MARGEN_ESTIMADA : MARGEN_ANOTADA);
          tono = supera ? (estimada ? STATUS.aviso : STATUS.serio) : STATUS.bueno;
          veredicto = supera
            ? `${estimada ? "Parece superar" : "Supera"} los ${miles(tope, 1)} m que permite hoy la zona ${zona.properties.zona}. Pudo aprobarse con una norma anterior.`
            : `Dentro de los ${miles(tope, 1)} m que permite la zona ${zona.properties.zona}.`;
        }
        const resaltado = tono !== GRIS;
        const cambio = est?.cambio && est.desde
          ? ` · ${est.cambio === "nuevo" ? "se ve desde" : "creció en"} ${est.desde} (≈ satélite)` : "";
        ds.entities.add({
          polygon: { hierarchy: new PolygonHierarchy(anillo(f.geometry.coordinates[0])), height: bases[i],
                     extrudedHeight: bases[i] + (altura ?? ALTO_SIN_DATO),
                     material: Color.fromCssColorString(tono).withAlpha(resaltado ? (estimada ? 0.82 : 0.94) : 0.45),
                     outline: !!altura, outlineColor: Color.BLACK.withAlpha(0.35) },
          properties: { info: { tipo: "proyecto", p: {
            id: p.id, nombre: p.nombre || (p.uso ? `Edificio (${p.uso})` : "Edificio"), tipo: "edificio", estado: null,
            detalle: (altura ? `≈ ${miles(pisos)} pisos · ${miles(altura, 1)} m${estimada ? " (estimada desde satélite)" : ""}`
              : "Sin altura anotada ni estimada") + cambio,
            titular: veredicto,
            fuente: estimada ? `${alturas!.fuente} · estimación de un modelo, ${alturas!.anio}`
              : `${edificios.fuente} · ${p.origen_altura === "pisos" ? `pisos × ${miles(edificios.altura_piso_m, 1)} m` : p.origen_altura === "altura" ? "altura anotada" : "sin altura"}`,
            fecha: "", url: `https://www.openstreetmap.org/${p.id.replace("osm:", "")}` } } },
        });
      });
      quitar = montar(viewer, ds);
      onEdificios(true);
      viewer.scene.requestRender();
    })();
    return () => {
      vivo = false;
      onEdificios(false);
      quitar();
    };
  }, [viewer, edificios, verEdificios, modo, alturas, norma, pintarPor]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------- el edificio simulado y su sombra ----------
  const pasos = sim?.sombra.pasos ?? [];
  useEffect(() => {
    if (!sim || !sim.sombra.planta) return;
    let vivo = true;
    const ds = new CustomDataSource("cuadra:simulacion");
    const planta = anillo(sim.sombra.planta);
    // todas las horas, muy tenues: donde se juntan más, la sombra dura más
    for (const p of sim.sombra.pasos) {
      ds.entities.add({ polygon: { hierarchy: new PolygonHierarchy(anillo(p.poligono)), material: Color.BLACK.withAlpha(0.055) } });
    }
    const quitar = montar(viewer, ds);
    (async () => {
      // El edificio parte de la altura real del suelo en el punto. «Pegado al suelo» no sirve para un volumen: Cesium
      // lo apoya en la altura mínima aproximada de la zona y, cerca de la cordillera, queda enterrado.
      let base = 0;
      if (modo !== "osm") {
        const carto = [Cartographic.fromDegrees(sim.entrada.lon, sim.entrada.lat)];
        const muestra = modo === "ion" ? sampleTerrainMostDetailed(viewer.terrainProvider, carto)
          : viewer.scene.sampleHeightMostDetailed(carto);
        const espera = new Promise<null>((r) => setTimeout(() => r(null), 8000));
        const r = await Promise.race([muestra.catch(() => null), espera]);
        base = r?.[0]?.height ?? 0;
      }
      if (!vivo || viewer.isDestroyed()) return;
      ds.entities.add({
        polygon: { hierarchy: new PolygonHierarchy(planta), height: base, extrudedHeight: base + sim.entrada.altura_m,
                   material: Color.fromCssColorString("#f47230").withAlpha(0.92), outline: true, outlineColor: Color.WHITE },
      });
      viewer.scene.requestRender();
    })();
    viewer.scene.requestRender();
    return () => {
      vivo = false;
      quitar();
    };
  }, [viewer, sim, modo]);

  useEffect(() => {
    const p = pasos[hora];
    if (!p) return;
    const ds = new CustomDataSource("cuadra:sombra");
    const pos = anillo([...p.poligono, p.poligono[0]]);
    ds.entities.add({ polygon: { hierarchy: new PolygonHierarchy(anillo(p.poligono)), material: Color.fromCssColorString("#0a1929").withAlpha(0.45) } });
    ds.entities.add({ polyline: { positions: pos, width: 2, clampToGround: true, material: Color.WHITE.withAlpha(0.9) } });
    const quitar = montar(viewer, ds);
    viewer.scene.requestRender();
    return quitar;
  }, [viewer, sim, hora]); // eslint-disable-line react-hooks/exhaustive-deps

  const simular = () => {
    if (!punto) return;
    const n = (texto: string) => Number(texto.replace(",", "."));
    setSimulando(true);
    setErrorSim("");
    simularEdificio({ lat: punto.lat, lon: punto.lon, radio, pisos: n(forma.pisos), viviendas: n(forma.viviendas),
                      frente_m: n(forma.frente_m), fondo_m: n(forma.fondo_m) })
      .then((r) => {
        setSim(r);
        // parte en la hora de la sombra más corta (cerca del mediodía)
        const corta = r.sombra.pasos.reduce((mejor, p, i, lista) => (p.largo_m < lista[mejor].largo_m ? i : mejor), 0);
        setHora(corta);
      })
      .catch((e) => { setSim(null); setErrorSim((e as Error).message || "No pudimos simular."); })
      .finally(() => setSimulando(false));
  };

  // llegó desde la ficha de un permiso: apenas están el punto y sus números, se calcula sin pedir otro clic
  useEffect(() => {
    if (!simPendiente.current || !punto) return;
    simPendiente.current = false;
    simular();
  }, [punto, forma]); // eslint-disable-line react-hooks/exhaustive-deps

  /** Pide la interpretación de lo que hay en pantalla: los datos del punto y, si la hay, la simulación. */
  const interpretar = () => {
    if (!punto) return;
    const n = (texto: string) => Number(texto.replace(",", "."));
    setLeyendo(true);
    setErrorLectura("");
    interpretarCuadra({
      lat: punto.lat, lon: punto.lon, radio, permiso: sim && desde ? desde : "",
      ...(sim ? { simulacion: { pisos: n(forma.pisos), viviendas: n(forma.viviendas), frente_m: n(forma.frente_m), fondo_m: n(forma.fondo_m) } } : {}),
    }).then(setLectura)
      .catch((e) => { setLectura(null); setErrorLectura((e as Error).message || "No pudimos interpretar este punto."); })
      .finally(() => setLeyendo(false));
  };
  // si cambian el radio o la simulación, la lectura anterior ya no corresponde a lo que se ve
  useEffect(() => { setLectura(null); }, [radio, sim]);

  // AnIA pidió leer esta cuadra: cuando ya están los datos de ESTE punto (y la simulación, si la pidió), se interpreta
  useEffect(() => {
    if (!lecturaPendiente.current || !punto || !datos || cargando || simulando || simPendiente.current) return;
    if (Math.abs(datos.punto.lat - punto.lat) > 1e-6 || Math.abs(datos.punto.lon - punto.lon) > 1e-6) return;
    if (pedido?.pisos && !sim) return;
    lecturaPendiente.current = false;
    interpretar();
  }, [punto, datos, cargando, sim, simulando]); // eslint-disable-line react-hooks/exhaustive-deps

  const quitar = () => {
    setDesde("");
    setPunto(null);
    setSim(null);
    setEdificios(null);
    setEligiendo(true);
  };

  const campo = (clave: keyof typeof forma, texto: string, unidad = "") => (
    <label className="cuadra-campo">
      <span>{texto}</span>
      <span className="cuadra-entrada">
        <input type="text" inputMode="decimal" value={forma[clave]} aria-label={texto}
               onChange={(e) => setForma({ ...forma, [clave]: e.target.value.replace(/[^\d.,]/g, "").slice(0, 6) })}
               onKeyDown={(e) => { if (e.key === "Enter") simular(); }} />
        {unidad && <small>{unidad}</small>}
      </span>
    </label>
  );

  const paso = pasos[hora];
  if (!ranura) return null; // el chat de la portada tapa el mapa: lo dibujado sigue ahí, sin controles
  return createPortal(
    <section className="control-capas control-cuadra" aria-label="Tu cuadra">
      <button type="button" className={punto ? "control-capas-asa activa" : "control-capas-asa"} aria-expanded={abierto}
              aria-controls="panel-cuadra" onClick={() => onAbrir(!abierto)}>
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 1 1 13 0c0 5.4-6.5 11-6.5 11Z" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
          <circle cx="12" cy="10" r="2.3" fill="currentColor" />
        </svg>
        Tu cuadra {punto && <small>{distancia(radio)}</small>}
      </button>
      {eligiendo && !abierto && <p className="cuadra-ayuda">Toca el mapa en el punto que te interesa</p>}
      {abierto && (
        <div id="panel-cuadra" className="control-capas-lista cuadra-panel">
          <AsaHoja onCerrar={() => onAbrir(false)} />
          {!punto || eligiendo ? (
            <>
              <p className="cuadra-titulo">Toca el mapa en el punto que te interesa</p>
              <p className="nota">Tu casa, una esquina, un sitio vacío. Verás cuánta gente vive alrededor, qué proyectos hay y,
                si quieres, qué pasaría si ahí se levanta un edificio.</p>
              <div className="cuadra-botones">
                {lugar && <button type="button" className="boton-secundario" onClick={() => { elegir({ lat: lugar.lat, lon: lugar.lon }, "otro"); setEligiendo(false); }}>Usar {lugar.nombre}</button>}
                {punto && <button type="button" className="enlace" onClick={() => setEligiendo(false)}>Cancelar</button>}
              </div>
            </>
          ) : (
            <>
              <div className="cuadra-cabeza">
                <p className="antetitulo">{datos?.comuna?.comuna ?? "Tu punto"} · a menos de</p>
                <div className="cuadra-radios" role="group" aria-label="Radio">
                  {RADIOS.map((r) => (
                    <button key={r} type="button" className={r === radio ? "chip activo" : "chip"} aria-pressed={r === radio}
                            onClick={() => { setRadio(r); setSim(null); }}>{distancia(r)}</button>
                  ))}
                </div>
              </div>
              {error && <p className="aviso aviso-error">{error}</p>}
              {cargando && !datos && <><p className="esqueleto" /><p className="esqueleto corto" /></>}
              {datos && (
                <ul className={cargando ? "cuadra-datos cargando" : "cuadra-datos"}>
                  {/* la norma del plan tarda más que el resto: mientras llega, se avisa arriba que viene */}
                  {primero.startsWith("norma") && !norma && normaEstado === "cargando" && (
                    <li className="cuadra-primero"><span className="cuadra-etiqueta">Consultando el plan regulador…</span><p className="esqueleto corto" /></li>
                  )}
                  {[...datos.datos, ...(norma?.datos ?? [])]
                    .map((d, i) => ({ d, i, va: primero && d.clave.startsWith(primero) ? 0 : 1 }))
                    .sort((a, b) => a.va - b.va || a.i - b.i)
                    .map(({ d, va }) => (
                    <li key={d.clave} className={va === 0 ? "cuadra-primero" : undefined}>
                      <span className="cuadra-etiqueta">{d.etiqueta}</span>
                      <strong className={d.certeza === "sin_dato" ? "cuadra-valor sin-dato" : d.valor.length > 28 ? "cuadra-valor largo" : "cuadra-valor"}>{d.valor}</strong>
                      {d.detalle && <small>{d.detalle}</small>}
                      <Fuente certeza={d.certeza} fuente={d.fuente} url={d.url} fecha={d.fecha} />
                    </li>
                  ))}
                </ul>
              )}
              {datos && normaEstado === "cargando" && <p className="nota">Buscando la altura que permite el plan regulador…</p>}
              {datos && normaEstado === "error" && (
                <p className="nota">GeoIDE (MINVU) no respondió por la altura permitida.{" "}
                  <button type="button" className="enlace" onClick={() => setIntento(intento + 1)}>Reintentar</button></p>
              )}
              {datos && datos.manzanas.features.length > 0 && (
                <div className="cuadra-leyenda">
                  <small>Personas por manzana</small>
                  <span className="capa-leyenda">
                    {["hasta 50", "51 a 150", "151 a 300", "301 a 600", "más de 600"].map((t, i) => <Muestra key={t} color={rampaGente[i]} texto={t} />)}
                  </span>
                </div>
              )}
              {datos && datos.proyectos.lista.length > 0 && (
                <details className="cuadra-pliegue">
                  <summary>Los {miles(datos.proyectos.lista.length)} proyectos más cercanos</summary>
                  <ul className="cuadra-proyectos">
                    {datos.proyectos.lista.map((p) => (
                      <li key={p.id}>
                        <a href={p.url} target="_blank" rel="noreferrer">{p.nombre}</a>
                        <small><SelloEstado estado={p.estado} /> a {distancia(p.distancia_m)}</small>
                      </li>
                    ))}
                  </ul>
                </details>
              )}

              <label className="capa-interruptor cuadra-interruptor">
                <input type="checkbox" checked={verEdificios && puedeEdificios} disabled={!puedeEdificios}
                       onChange={() => setVerEdificios(!verEdificios)} />
                <span className="capa-texto">
                  <span className="capa-titulo">Ver los edificios en 3D</span>
                  <small>{puedeEdificios ? "Por pisos, por año en que aparecen o contra lo que permite el plan" : "En el modo Google 3D los edificios ya se ven en la foto"}</small>
                </span>
              </label>
              {verEdificios && errorEdificios && (
                <p className="aviso aviso-error">{errorEdificios}{" "}
                  <button type="button" className="enlace" onClick={() => setIntento(intento + 1)}>Reintentar</button></p>
              )}
              {verEdificios && puedeEdificios && !edificios && !errorEdificios && <p className="nota">Trayendo los edificios…</p>}
              {verEdificios && edificios && (
                <div className="cuadra-leyenda">
                  <div className="cuadra-radios cuadra-pintar" role="group" aria-label="Pintar los edificios por">
                    <button type="button" className={pintarPor === "pisos" ? "chip activo" : "chip"} aria-pressed={pintarPor === "pisos"}
                            onClick={() => setPintar("pisos")}>Pisos</button>
                    <button type="button" className={pintarPor === "desde" ? "chip activo" : "chip"} aria-pressed={pintarPor === "desde"}
                            disabled={!hayDesde} onClick={() => setPintar("desde")}>Nuevos</button>
                    <button type="button" className={pintarPor === "norma" ? "chip activo" : "chip"} aria-pressed={pintarPor === "norma"}
                            disabled={!hayNorma} onClick={() => setPintar("norma")}>Lo permitido</button>
                  </div>
                  {pintarPor === "pisos" && (
                    <span className="capa-leyenda">
                      {edificios.tramos.map((t, i) => <Muestra key={t.texto} color={rampaPisos[i]} texto={t.texto} />)}
                      <Muestra color={GRIS} texto="sin altura" />
                    </span>
                  )}
                  {pintarPor === "desde" && (
                    <>
                      <span className="capa-leyenda">
                        {TRAMOS_DESDE.map(([, texto], i) => <Muestra key={texto} color={COLOR_DESDE[i]} texto={`se ve o crece desde ${texto}`} />)}
                        <Muestra color={GRIS} texto="ya estaba en 2016, o sin dato" />
                      </span>
                      <small>≈ {miles(alturas?.nuevos)} edificios aparecen o crecen entre 2017 y {alturas?.anio}. Es el año en que
                        el modelo empieza a verlos en las imágenes de satélite, no la fecha de su permiso.</small>
                    </>
                  )}
                  {pintarPor === "norma" && (
                    <>
                      <span className="capa-leyenda">
                        <Muestra color={STATUS.bueno} texto="dentro de lo permitido" />
                        <Muestra color={STATUS.serio} texto="supera (altura anotada)" />
                        <Muestra color={STATUS.aviso} texto="parece superar (altura estimada)" />
                        <Muestra color={GRIS} texto="sin altura o sin zona" />
                      </span>
                      <small>Compara cada edificio con la altura que hoy permite su zona del plan regulador (MINVU). Un edificio
                        que la supera no es ilegal por eso: pudo aprobarse con una norma anterior.</small>
                    </>
                  )}
                  {!hayNorma && normaEstado === "" && norma && (
                    <small>«Lo permitido» no está disponible aquí: el MINVU no publica la altura por zona en esta comuna.</small>
                  )}
                  <small>{edificios.nota}{" "}
                    {alturasEstado === "cargando" && "Estimando la altura del resto desde satélite…"}
                    {alturasEstado === "error" && "No pudimos estimar la altura del resto ahora."}
                    {alturas?.nota}</small>
                  <small className="dato-fuente">
                    <a href={edificios.url} target="_blank" rel="noreferrer">{edificios.licencia}</a>
                    {alturas?.disponible && <> · <a href={alturas.url} target="_blank" rel="noreferrer">{alturas.fuente}</a> ({alturas.licencia})</>}
                  </small>
                </div>
              )}

              <details className="cuadra-pliegue cuadra-simular" open={!!sim || simulando || !!desde}>
                <summary>¿Y si aquí se levanta un edificio?</summary>
                <p className="nota">{desde
                  ? <>Partimos con los pisos y las unidades del permiso del INE ({desde}). Si no es de viviendas, las
                      viviendas parten en 0. Cámbialos si quieres. El ancho y el largo son supuestos: el permiso no los dice.</>
                  : "Escribe cómo sería. Es una simulación: no es un dato de ningún proyecto."}</p>
                <div className="cuadra-forma">
                  {campo("pisos", "Pisos")}
                  {campo("viviendas", "Viviendas")}
                  {campo("frente_m", "Ancho", "m")}
                  {campo("fondo_m", "Largo", "m")}
                </div>
                <button type="button" className="boton-secundario" disabled={simulando} onClick={simular}>
                  {simulando ? "Calculando…" : sim ? "Volver a calcular" : "Calcular"}
                </button>
                {errorSim && <p className="aviso aviso-error">{errorSim}</p>}
                {sim && (
                  <div className="cuadra-resultado" aria-live="polite">
                    {paso && (
                      <label className="cuadra-hora">
                        <span>Sombra el 21 de junio a las <strong>{paso.hora}</strong> · {miles(paso.largo_m)} m de largo</span>
                        <input type="range" min={0} max={pasos.length - 1} step={1} value={hora}
                               onChange={(e) => setHora(Number(e.target.value))}
                               aria-valuetext={`${paso.hora}, sombra de ${miles(paso.largo_m)} metros`} />
                        <small>{sim.sombra.desde} — {sim.sombra.hasta}</small>
                      </label>
                    )}
                    <ul className="cuadra-frases">
                      {sim.frases.map((f) => (
                        <li key={f.clave}>
                          <p>{f.texto}</p>
                          {f.como && <small>Cómo se calcula: {f.como}.</small>}
                          <Fuente certeza={f.certeza} fuente={f.fuente} url={f.url} />
                        </li>
                      ))}
                    </ul>
                    <details className="cuadra-pliegue">
                      <summary>Qué supone y qué no sabemos</summary>
                      <ul className="globo-lista">
                        {(sim.sombra.supuestos ?? []).map((t) => <li key={t}>{t}</li>)}
                        {sim.entrada.altura_supuesta && <li>Altura: {miles(sim.entrada.pisos)} pisos × 2,7 m = {miles(sim.entrada.altura_m, 1)} m.</li>}
                        {sim.no_sabemos.map((t) => <li key={t}><strong>No sabemos:</strong> {t}</li>)}
                      </ul>
                    </details>
                    <small className="dato-advertencia">{sim.aviso}</small>
                  </div>
                )}
              </details>

              <section className="cuadra-lectura" aria-live="polite">
                <p className="cuadra-titulo">¿Qué significa y qué puedo hacer?</p>
                {!lectura && (
                  <>
                    <p className="nota">Leemos lo que encontramos aquí{sim ? " y tu simulación" : ""}, te decimos qué conviene mirar y,
                      si hay motivo, ante quién reclamar o denunciar, con el borrador listo.</p>
                    <button type="button" className="boton-secundario" disabled={leyendo || !datos} onClick={interpretar}>
                      {leyendo ? "Leyendo los datos…" : "Interpretar y ver qué hacer"}
                    </button>
                    {errorLectura && <p className="aviso aviso-error">{errorLectura}</p>}
                  </>
                )}
                {lectura && (
                  <>
                    <p className="cuadra-interpretacion">{lectura.interpretacion.texto}</p>
                    <small className="dato-fuente">
                      {lectura.interpretacion.con_ia ? "Explicación escrita por IA; sus cifras se revisaron contra los datos."
                        : `Explicación armada con reglas, sin IA. ${lectura.interpretacion.motivo}`}
                    </small>
                    {lectura.senales.length > 0 && (
                      <ul className="cuadra-senales">
                        {lectura.senales.map((s) => (
                          <li key={s.clave} className={`senal-${s.gravedad}`}>
                            <span className="senal-gravedad">{GRAVEDAD[s.gravedad]}</span>
                            <strong>{s.titulo}</strong>
                            <small>{s.texto}</small>
                            <Fuente certeza={s.certeza} fuente={s.fuente} url={s.url} />
                          </li>
                        ))}
                      </ul>
                    )}
                    <p className="antetitulo">Qué puedes hacer</p>
                    {lectura.con_accion === 0 && (
                      <p className="nota">Con lo que encontramos no hay un motivo claro para una denuncia. Si ves un problema que
                        los datos no muestran, estos dos caminos sirven igual:</p>
                    )}
                    {lectura.plan.pasos.map((p, i) => (
                      <details key={p.id} className="cuadra-paso" open={i === 0 && lectura.con_accion > 0}>
                        <summary>
                          <span className="senal-gravedad">{TIPO_PASO[p.tipo] ?? p.tipo}</span> {p.titulo}
                          <small>Ante: {p.destinatario}</small>
                        </summary>
                        {p.por_que.length > 0 && (
                          <ul className="globo-lista">
                            {p.por_que.map((c) => (
                              <li key={c.texto}>{c.texto} <small>· {c.verificado ? "" : "no verificado · "}{c.url
                                ? <a href={c.url} target="_blank" rel="noreferrer">{c.fuente}</a> : c.fuente}</small></li>
                            ))}
                          </ul>
                        )}
                        {p.canal.plazo?.texto && <small><strong>Plazo:</strong> {p.canal.plazo.texto}</small>}
                        {p.canal.presencial && !p.canal.web && <small><strong>Dónde:</strong> {p.canal.presencial}</small>}
                        {p.nota && <small>{p.nota}</small>}
                        {p.borrador && <Borrador texto={p.borrador} url={p.canal.web?.url ?? p.canal.buscar?.url} />}
                        {p.canal.si_no_responden?.texto && <small><strong>Si no responden:</strong> {p.canal.si_no_responden.texto}</small>}
                      </details>
                    ))}
                    <small className="dato-advertencia">{lectura.plan.aviso} {lectura.aviso}</small>
                    <button type="button" className="enlace" onClick={() => setLectura(null)}>Volver a interpretar</button>
                  </>
                )}
              </section>

              <div className="cuadra-botones">
                <button type="button" className="enlace" onClick={() => { setDesde(""); setEligiendo(true); }}>Elegir otro punto</button>
                <button type="button" className="enlace" onClick={() => void encuadrar()}>Encuadrar</button>
                <button type="button" className="enlace" onClick={quitar}>Quitar</button>
              </div>
              {datos && <small className="dato-advertencia">{datos.aviso}</small>}
            </>
          )}
        </div>
      )}
    </section>,
    ranura,
  );
}
