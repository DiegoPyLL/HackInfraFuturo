// /salud-datos: qué sabemos de cada comuna, qué falta traer y qué no está en línea (hif/zona/salud_datos.py).
//
// Chile acostado: el mapa a lo ancho (norte a la izquierda, el mar abajo) y, debajo, una columna por comuna en el mismo
// orden de norte a sur, con una fila por dato. Un hilo une cada comuna del mapa con su columna. Pasar por una fila
// repinta el país con ese dato; pasar por una columna enciende la comuna. Sin mapa base ni teselas: sale sin red.

import { memo, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import "../metricas/metricas.css"; // .met-chip y .met-tabla, las mismas de /metricas
import "./salud.css";

const API = `${import.meta.env.BASE_URL}api`;

// ---------- tipos (espejo de hif/zona/salud_datos.py) ----------

type Estado = "revisar" | "no_publicado" | "falta" | "cero" | "con_dato";
type Celda = [Estado, number | null, string?];
interface InfoEstado { id: Estado; etiqueta: string; icono: string; significa: string }
interface Dato { id: string; nombre: string; tema: string; fuente: string; acceso: string; como: string; comun: Partial<Record<Estado, string>> }
interface Comuna {
  comuna: string; cut_reg: string; region: string; slug: string | null;
  celdas: Record<string, Celda>; cuenta: Record<Estado, number>; sabemos: number; ubicaciones: number;
}
interface Alerta {
  cut: string; comuna: string; dato: string; tipo: string; detalle: string;
  capa?: string; nombre?: string; lat?: number; lon?: number;
}
interface Medicion {
  generado: string; estados: InfoEstado[]; datos: Dato[]; temas: string[];
  regiones: { cut_reg: string; region: string }[];
  resumen: { comunas: number; con_lente: number; celdas: Record<Estado, number> };
  comunas: Record<string, Comuna>; alertas: Alerta[]; sin_guardar?: boolean;
}
interface Historial { generado: string; celdas: Record<Estado, number> }
type Limites = GeoJSON.FeatureCollection<GeoJSON.Geometry, { cut: string; comuna: string; cut_reg: string }>;
type Tema = "claro" | "oscuro";

// Qué pinta el mapa: lo que nos falta saber de cada comuna, sus alertas o el estado de un dato.
type Vista = "sabemos" | "alertas" | string;

// ---------- colores (validados con dataviz/scripts/validate_palette.js) ----------
// Estados: rojo, ámbar y azul pasan la separación para daltonismo en claro y oscuro (--pairs all). «Cero» es un gris
// neutro a propósito (no hay nada que destacar) y «no está en línea» va achurado, no solo con color.
// «Lo que sabemos»: rampa ordinal de un solo azul (en oscuro se invierte: lo que más sabemos es lo que más resalta).

const COLOR: Record<Tema, Record<Estado, string>> = {
  claro: { revisar: "#d6392f", no_publicado: "url(#sd-rayado)", falta: "#e2a00c", cero: "#c5ced8", con_dato: "#1d6fc8" },
  oscuro: { revisar: "#d8326f", no_publicado: "url(#sd-rayado)", falta: "#c08a00", cero: "#4a5a6c", con_dato: "#3a86d6" },
};
const MUESTRA: Record<Tema, Record<Estado, string>> = {
  claro: { ...COLOR.claro, no_publicado: "repeating-linear-gradient(45deg, #7a8796 0 2px, #e6eaef 2px 6px)" },
  oscuro: { ...COLOR.oscuro, no_publicado: "repeating-linear-gradient(45deg, #8b9bb0 0 2px, #2a3747 2px 6px)" },
};
const RAYADO: Record<Tema, [string, string]> = { claro: ["#e6eaef", "#7a8796"], oscuro: ["#2a3747", "#8b9bb0"] };
const RAMPA: Record<Tema, string[]> = {
  claro: ["#8fb8ea", "#6a9fe2", "#4683d6", "#2a66bd", "#164c93"],
  oscuro: ["#2160b5", "#3a78cf", "#5a92dd", "#7eaae6", "#aac9f0"],
};
const ALERTA: Record<Tema, string[]> = { claro: ["#c5ced8", "#f0a39d", "#d6392f"], oscuro: ["#4a5a6c", "#a1404a", "#d8326f"] };
const tramoAlerta = (x: number) => (x === 0 ? 0 : x < 3 ? 1 : 2);

const entero = new Intl.NumberFormat("es-CL");
const n = (x: number) => entero.format(x);
const pct = (x: number, t: number) => (t ? `${Math.round((100 * x) / t)} %` : "—");
const normal = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const detalle = (dato: Dato | undefined, c: Celda) => c[2] ?? dato?.comun?.[c[0]] ?? "";
const sinSaber = (c: Comuna) => (c.cuenta.falta ?? 0) + (c.cuenta.no_publicado ?? 0) + (c.cuenta.revisar ?? 0);
const temaActual = (): Tema => (window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "oscuro" : "claro");
const sinMovimiento = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

// ---------- Chile acostado ----------
// x crece hacia el sur (grados de latitud desde Arica) e y hacia el oeste, con la longitud corregida por cos(lat): así
// el país se ve con su forma real, girado un cuarto de vuelta (no espejado). Rapa Nui y Juan Fernández se acercan a la
// costa, a su misma latitud, y se marcan como recuadro.

const NORTE = -17.4, ESTE = -66.3;
const ISLAS: Record<string, { dlon: number; nombre: string }> = {
  "05201": { dlon: 35.6, nombre: "Rapa Nui (a 3.700 km)" },
  "05104": { dlon: 6.0, nombre: "Juan Fernández (a 670 km)" },
};
const CIUDADES: [string, number][] = [
  ["Arica", -18.48], ["Antofagasta", -23.65], ["La Serena", -29.9], ["Santiago", -33.45], ["Concepción", -36.82],
  ["Temuco", -38.74], ["Puerto Montt", -41.47], ["Coyhaique", -45.57], ["Punta Arenas", -53.16],
];
const CORTO: Record<string, string> = {
  "15": "AyP", "01": "Tar", "02": "Ant", "03": "Ata", "04": "Coq", "05": "Val", "13": "RM", "06": "OH", "07": "Mau",
  "16": "Ñub", "08": "Bío", "09": "Ara", "14": "LRí", "10": "LLa", "11": "Ays", "12": "Mag",
};

const proyectar = (lon: number, lat: number, cut: string): [number, number] =>
  [NORTE - lat, (ESTE - (lon + (ISLAS[cut]?.dlon ?? 0))) * Math.cos((lat * Math.PI) / 180)];

type Caja = [number, number, number, number]; // x0, y0, x1, y1
interface Forma { cut: string; d: string; caja: Caja; centro: [number, number]; lat: number }

function formas(limites: Limites): Map<string, Forma> {
  const salida = new Map<string, Forma>();
  for (const f of limites.features) {
    const cut = f.properties.cut;
    const g = f.geometry;
    const poligonos = g.type === "Polygon" ? [g.coordinates] : g.type === "MultiPolygon" ? g.coordinates : [];
    let d = "";
    const caja: Caja = [Infinity, Infinity, -Infinity, -Infinity];
    let mayor: number[][] = [], area = -1;
    for (const anillos of poligonos) {
      for (const anillo of anillos) {
        d += anillo.map(([lon, lat], i) => {
          const [x, y] = proyectar(lon, lat, cut);
          caja[0] = Math.min(caja[0], x); caja[1] = Math.min(caja[1], y);
          caja[2] = Math.max(caja[2], x); caja[3] = Math.max(caja[3], y);
          return `${i ? "L" : "M"}${x.toFixed(3)} ${y.toFixed(3)}`;
        }).join("") + "Z";
      }
      let a = 0;
      const ext = anillos[0];
      for (let i = 0, j = ext.length - 1; i < ext.length; j = i++) a += (ext[j][0] - ext[i][0]) * (ext[j][1] + ext[i][1]);
      if (Math.abs(a) > area) { area = Math.abs(a); mayor = ext; }
    }
    if (!d) continue;
    const lat = mayor.reduce((t, p) => t + p[1], 0) / mayor.length;
    const lon = mayor.reduce((t, p) => t + p[0], 0) / mayor.length;
    salida.set(cut, { cut, d, caja, centro: proyectar(lon, lat, cut), lat });
  }
  return salida;
}

const unir = (cajas: Caja[]): Caja => cajas.reduce<Caja>((a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]),
  Math.max(a[2], b[2]), Math.max(a[3], b[3])], [Infinity, Infinity, -Infinity, -Infinity]);

/** Encuadre animado (ease-out, 520 ms; sin movimiento si la persona lo pidió). */
function useEncuadre(destino: Caja | undefined): Caja | undefined {
  const [actual, setActual] = useState(destino);
  const desde = useRef(destino);
  useEffect(() => {
    if (!destino) return;
    const origen = desde.current;
    if (!origen || sinMovimiento()) { desde.current = destino; setActual(destino); return; }
    const t0 = performance.now();
    let id = 0;
    const paso = (t: number) => {
      const k = Math.min(1, (t - t0) / 520);
      const e = 1 - Math.pow(1 - k, 3);
      const c = origen.map((v, i) => v + (destino[i] - v) * e) as Caja;
      desde.current = c;
      setActual(c);
      if (k < 1) id = requestAnimationFrame(paso);
    };
    id = requestAnimationFrame(paso);
    return () => cancelAnimationFrame(id);
  }, [destino?.join(",")]); // eslint-disable-line react-hooks/exhaustive-deps
  return actual;
}

// ---------- la página ----------

export function SaludDatos() {
  const [m, setM] = useState<Medicion>();
  const [limites, setLimites] = useState<Limites>();
  const [historial, setHistorial] = useState<Historial[]>([]);
  const [error, setError] = useState("");
  const params = new URLSearchParams(window.location.search);
  const [region, setRegion] = useState(params.get("region") ?? "");
  const [vista, setVista] = useState<Vista>(params.get("dato") ?? "sabemos");
  const [previa, setPrevia] = useState<Vista | null>(null); // la fila bajo el puntero repinta el mapa sin fijarla
  const [sel, setSel] = useState(params.get("comuna") ?? "");
  const [hov, setHov] = useState("");
  const [busca, setBusca] = useState("");
  const [tema, setTema] = useState<Tema>(temaActual());

  useEffect(() => {
    document.title = "Salud de los datos · Lo que viene";
    const leer = (ruta: string) => fetch(`${API}/${ruta}`).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`La API respondió ${r.status}`))));
    leer("salud-datos").then(setM).catch((e: Error) => setError(e.message));
    leer("salud-datos/limites").then(setLimites).catch((e: Error) => setError(e.message));
    leer("salud-datos/historial").then((h) => setHistorial(h.mediciones ?? [])).catch(() => undefined);
    const mq = window.matchMedia?.("(prefers-color-scheme: dark)");
    const cambiar = () => setTema(temaActual());
    mq?.addEventListener("change", cambiar);
    return () => mq?.removeEventListener("change", cambiar);
  }, []);

  useEffect(() => { // la URL refleja la vista: se puede compartir «agua en Los Lagos, Chonchi»
    const p = new URLSearchParams();
    if (region) p.set("region", region);
    if (vista !== "sabemos") p.set("dato", vista);
    if (sel) p.set("comuna", sel);
    const q = p.toString();
    window.history.replaceState(null, "", q ? `?${q}` : window.location.pathname);
  }, [region, vista, sel]);

  const alertasPorCut = useMemo(() => {
    const x = new Map<string, Alerta[]>();
    for (const a of m?.alertas ?? []) x.set(a.cut, [...(x.get(a.cut) ?? []), a]);
    return x;
  }, [m]);

  // «lo que sabemos»: cuántos datos nos faltan por comuna, en hasta cinco tonos según cómo se reparten
  const faltan = useMemo(() => {
    const valores = [...new Set(Object.values(m?.comunas ?? {}).map(sinSaber))].sort((a, b) => b - a);
    const tono = new Map<number, number>();
    valores.forEach((v, i) => tono.set(v, valores.length <= 1 ? 4 : Math.round((i * 4) / (valores.length - 1))));
    return { valores, tono };
  }, [m]);

  const pintada = previa ?? vista;
  const color = (fila: Vista, cut: string): string => {
    const c = m?.comunas[cut];
    if (!c) return tema === "oscuro" ? "#1c2a3b" : "#eef3f8";
    if (fila === "sabemos") return RAMPA[tema][faltan.tono.get(sinSaber(c)) ?? 0];
    if (fila === "alertas") return ALERTA[tema][tramoAlerta((alertasPorCut.get(cut) ?? []).length)];
    return COLOR[tema][c.celdas[fila]?.[0] ?? "falta"];
  };

  const nombreRegion = m?.regiones.find((r) => r.cut_reg === region)?.region;
  const visibles = useMemo(() => Object.entries(m?.comunas ?? {}).filter(([, c]) => !region || c.cut_reg === region), [m, region]);
  const activa = sel || hov;

  return (
    <div className="sd">
      <svg width="0" height="0" aria-hidden="true" style={{ position: "absolute" }}>
        <defs>
          <pattern id="sd-rayado" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="5" height="5" fill={RAYADO[tema][0]} />
            <rect width="1.6" height="5" fill={RAYADO[tema][1]} />
          </pattern>
        </defs>
      </svg>

      <header className="sd-cabeza">
        <p className="antetitulo">Lo que viene · salud de los datos</p>
        <a className="boton-secundario" href={import.meta.env.BASE_URL}>← Volver al globo</a>
      </header>

      {error && <p className="aviso aviso-error">No pudimos leer la medición: {error}</p>}
      {!m && !error && <p className="sd-nota">Cargando…</p>}

      {m && (
        <>
          <Titular m={m} filas={visibles} tema={tema} donde={nombreRegion} />

          <div className="sd-filtros" role="group" aria-label="Filtros">
            <div className="sd-migas">
              <button type="button" className={`sd-miga${region ? "" : " activa"}`} onClick={() => { setRegion(""); setSel(""); }}>Todo Chile</button>
              {region && <><span aria-hidden="true">›</span><span className="sd-miga activa">{nombreRegion}</span></>}
              {sel && m.comunas[sel] && <><span aria-hidden="true">›</span><span className="sd-miga activa">{m.comunas[sel].comuna}</span></>}
            </div>
            <label className="sd-campo">
              <span className="sd-sr">Región</span>
              <select value={region} onChange={(e) => { setRegion(e.target.value); setSel(""); }}>
                <option value="">Elegir región…</option>
                {m.regiones.map((r) => <option key={r.cut_reg} value={r.cut_reg}>{r.region || r.cut_reg}</option>)}
              </select>
            </label>
            <label className="sd-campo">
              <span className="sd-sr">Buscar comuna</span>
              <input type="search" list="sd-comunas" placeholder="Buscar comuna" value={busca}
                     onChange={(e) => {
                       setBusca(e.target.value);
                       const exacta = Object.entries(m.comunas).find(([, c]) => normal(c.comuna) === normal(e.target.value.trim()));
                       if (exacta) { setSel(exacta[0]); setRegion(exacta[1].cut_reg); setBusca(""); }
                     }} />
              <datalist id="sd-comunas">
                {Object.values(m.comunas).map((c) => <option key={c.comuna + c.cut_reg} value={c.comuna} />)}
              </datalist>
            </label>
          </div>

          <Lienzo m={m} limites={limites} region={region} tema={tema} vista={vista} pintada={pintada} sel={sel} hov={hov}
                  color={color} faltan={faltan} alertasPorCut={alertasPorCut}
                  onVista={setVista} onPrevia={setPrevia} onHov={setHov}
                  onSel={(cut) => { setSel(cut === sel ? "" : cut); const c = m.comunas[cut]; if (c && !region) setRegion(c.cut_reg); }}
                  onRegion={(r) => { setRegion(r); setSel(""); }} />

          <div className="sd-abajo">
            {activa && m.comunas[activa] ? (
              <Ficha cut={activa} c={m.comunas[activa]} m={m} tema={tema} fija={!!sel} alertas={alertasPorCut.get(activa) ?? []}
                     onCerrar={() => setSel("")} onVista={setVista} />
            ) : (
              <section className="sd-seccion sd-pista">
                <h2>Pasa por una comuna</h2>
                <p className="sd-nota">
                  En el mapa o en su columna. Tócala para dejar su ficha fija: cada dato, de dónde sale y cómo conseguir lo
                  que falta. Pasa por una fila para pintar todo el país con ese dato; tócala para dejarlo.
                </p>
              </section>
            )}
            <Alertas alertas={(m.alertas ?? []).filter((a) => (!region || m.comunas[a.cut]?.cut_reg === region) && (!sel || a.cut === sel))}
                     datos={new Map(m.datos.map((d) => [d.id, d]))} donde={sel ? m.comunas[sel]?.comuna : nombreRegion} />
          </div>

          <details className="sd-seccion sd-tabla-alterna">
            <summary>Ver como tabla (comuna por dato)</summary>
            <Matriz m={m} filas={[...visibles].sort(([, a], [, b]) => a.sabemos - b.sabemos || a.comuna.localeCompare(b.comuna, "es"))}
                    tema={tema} sel={sel} onSel={setSel} />
          </details>
          {historial.length > 0 && <Evolucion historial={historial} estados={m.estados} tema={tema} />}
          <p className="sd-nota sd-pie">
            Medido el {m.generado.slice(0, 10)} a las {m.generado.slice(11, 16)}{m.sin_guardar ? " (sin guardar: corre scripts/medir_salud_datos.py)" : ""}.
            Límites comunales: DPA 2018 (SUBDERE, IGM e INE). Se guarda en data/salud/.
          </p>
        </>
      )}
    </div>
  );
}

// ---------- el titular: una frase que es también la leyenda ----------

function Titular({ m, filas, tema, donde }: { m: Medicion; filas: [string, Comuna][]; tema: Tema; donde?: string }) {
  const c: Record<Estado, number> = { revisar: 0, no_publicado: 0, falta: 0, cero: 0, con_dato: 0 };
  for (const [, x] of filas) for (const e of Object.keys(c) as Estado[]) c[e] += x.cuenta[e] ?? 0;
  const total = Object.values(c).reduce((a, b) => a + b, 0);
  const sabemos = total ? Math.round((100 * (c.con_dato + c.cero)) / total) : 0;
  const Trozo = ({ e, children }: { e: Estado; children: React.ReactNode }) => (
    <span className="sd-trozo"><span className="sd-muestra" style={{ background: MUESTRA[tema][e] }} aria-hidden="true" />{children}</span>
  );
  return (
    <section className="sd-titular" aria-live="polite">
      <h1>
        De {donde ? <>las {filas.length} comunas de {donde}</> : <>las {filas.length} comunas de Chile</>} sabemos
        el <span className="sd-cifra">{sabemos} %</span> de lo que hay que saber.
      </h1>
      <p>
        <Trozo e="con_dato"><strong>{n(c.con_dato)}</strong> datos los tenemos</Trozo>,{" "}
        <Trozo e="cero">en <strong>{n(c.cero)}</strong> la fuente dice que no hay</Trozo>. Lo que falta:{" "}
        <Trozo e="falta"><strong>{n(c.falta)}</strong> están en línea y no los hemos traído</Trozo>,{" "}
        <Trozo e="no_publicado"><strong>{n(c.no_publicado)}</strong> no se publican en línea</Trozo> y{" "}
        <Trozo e="revisar"><strong>{n(c.revisar)}</strong> se contradicen</Trozo>.
      </p>
      <p className="sd-nota">Que no tengamos un dato no quiere decir que no exista: es un límite nuestro o de la fuente, no de la comuna.</p>
    </section>
  );
}

// ---------- el lienzo: mapa acostado, hilos y franjas ----------

interface Col { cut: string; reg: string; x: number; w: number }
type Fila = { tipo: "tema"; texto: string; y: number } | { tipo: "fila"; id: Vista; nombre: string; y: number; titulo: string };

const ALTO_FILA = 11, PASO_FILA = 13, ALTO_TEMA = 20, ALTO_HILOS = 96;

function Lienzo(p: {
  m: Medicion; limites?: Limites; region: string; tema: Tema; vista: Vista; pintada: Vista; sel: string; hov: string;
  color: (fila: Vista, cut: string) => string; faltan: { valores: number[]; tono: Map<number, number> };
  alertasPorCut: Map<string, Alerta[]>;
  onVista: (v: Vista) => void; onPrevia: (v: Vista | null) => void; onHov: (cut: string) => void; onSel: (cut: string) => void;
  onRegion: (r: string) => void;
}) {
  const caja = useRef<HTMLDivElement>(null);
  const [ancho, setAncho] = useState(1200);
  const [tip, setTip] = useState<{ x: number; y: number; cut: string; fila?: Vista } | null>(null);
  useLayoutEffect(() => {
    if (!caja.current) return;
    const ro = new ResizeObserver(([e]) => setAncho(Math.max(640, Math.round(e.contentRect.width))));
    ro.observe(caja.current);
    return () => ro.disconnect();
  }, []);

  const angosto = ancho < 900;
  const IZQ = angosto ? 130 : 210, DER = 44;
  const ALTO_MAPA = p.region ? 300 : Math.round(Math.min(250, Math.max(170, ancho * 0.165)));

  const geo = useMemo(() => (p.limites ? formas(p.limites) : new Map<string, Forma>()), [p.limites]);

  // regiones de norte a sur (por la latitud media de sus comunas) y comunas de norte a sur dentro de cada una
  const orden = useMemo(() => {
    const lat = (cut: string) => geo.get(cut)?.lat ?? -70; // Antártica, sin polígono, al final de Magallanes
    const porRegion = new Map<string, string[]>();
    for (const [cut, c] of Object.entries(p.m.comunas)) porRegion.set(c.cut_reg, [...(porRegion.get(c.cut_reg) ?? []), cut]);
    const media = (cuts: string[]) => cuts.reduce((t, c) => t + lat(c), 0) / cuts.length;
    return [...porRegion.entries()].sort((a, b) => media(b[1]) - media(a[1]))
      .map(([reg, cuts]) => ({ reg, cuts: cuts.sort((a, b) => lat(b) - lat(a)) }));
  }, [geo, p.m]);

  const grupos = p.region ? orden.filter((g) => g.reg === p.region) : orden;
  const SEP = p.region ? 0 : 3;
  const total = grupos.reduce((t, g) => t + g.cuts.length, 0);
  const cw = (ancho - IZQ - DER - SEP * (grupos.length - 1)) / Math.max(1, total);
  const cols: Col[] = [];
  const tramos: { reg: string; x0: number; x1: number }[] = [];
  {
    let x = IZQ;
    for (const g of grupos) {
      const x0 = x;
      for (const cut of g.cuts) { cols.push({ cut, reg: g.reg, x, w: cw }); x += cw; }
      tramos.push({ reg: g.reg, x0, x1: x });
      x += SEP;
    }
  }
  const colDe = new Map(cols.map((c) => [c.cut, c]));

  // filas: un resumen (lo que sabemos, alertas) y los datos agrupados por tema
  const filas: Fila[] = [];
  const y0 = ALTO_MAPA + ALTO_HILOS;
  {
    let y = y0;
    const fila = (id: Vista, nombre: string, titulo: string) => { filas.push({ tipo: "fila", id, nombre, y, titulo }); y += PASO_FILA; };
    filas.push({ tipo: "tema", texto: "Resumen", y }); y += ALTO_TEMA;
    fila("sabemos", "Lo que sabemos", "Cuántos de los datos del catálogo tienen respuesta en cada comuna");
    fila("alertas", "Alertas", "Fuentes que se contradicen y registros fuera de su comuna");
    for (const t of p.m.temas) {
      y += 6;
      filas.push({ tipo: "tema", texto: t, y }); y += ALTO_TEMA;
      for (const d of p.m.datos.filter((x) => x.tema === t)) {
        fila(d.id, d.nombre, `${d.fuente} · ${d.acceso === "no_en_linea" ? "no publica datos abiertos" : d.acceso === "con_traba" ? "en línea, con captcha" : "en línea"}`);
      }
    }
  }
  const soloFilas = filas.filter((f): f is Extract<Fila, { tipo: "fila" }> => f.tipo === "fila");
  const yFin = (soloFilas.at(-1)?.y ?? y0) + ALTO_FILA;
  const alto = yFin + 44;

  // encuadre del mapa: la región elegida o el país continental con las islas acercadas
  const destino = useMemo<Caja | undefined>(() => {
    const cajas = [...geo.values()].filter((f) => !p.region || p.m.comunas[f.cut]?.cut_reg === p.region).map((f) => f.caja);
    return cajas.length ? unir(cajas) : undefined;
  }, [geo, p.region, p.m]);
  const enc = useEncuadre(destino);
  const PAD = 10, ARRIBA = p.region ? 10 : 30; // arriba van los nombres de las ciudades
  const tr = useMemo(() => {
    if (!enc) return null;
    const [x0, y0b, x1, y1] = enc;
    const s = Math.min((ancho - 2 * PAD) / (x1 - x0), (ALTO_MAPA - ARRIBA - PAD) / (y1 - y0b));
    const tx = PAD + (ancho - 2 * PAD - (x1 - x0) * s) / 2 - x0 * s;
    const ty = ARRIBA + (ALTO_MAPA - ARRIBA - PAD - (y1 - y0b) * s) / 2 - y0b * s;
    return { s, tx, ty };
  }, [enc, ancho, ALTO_MAPA, ARRIBA]);
  const pt = (x: number, y: number): [number, number] => (tr ? [x * tr.s + tr.tx, y * tr.s + tr.ty] : [0, 0]);

  const activa = p.hov || p.sel;
  const filaDe = (y: number) => soloFilas.find((f) => y >= f.y - 1 && y < f.y + PASO_FILA - 1);
  const colEn = (x: number) => cols.find((c) => x >= c.x && x < c.x + c.w + SEP);

  const sobreFranjas = (e: React.MouseEvent<SVGRectElement>) => {
    const r = (e.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect();
    const x = e.clientX - r.left, y = e.clientY - r.top;
    const c = colEn(x), f = filaDe(y);
    p.onHov(c?.cut ?? "");
    setTip(c ? { x, y, cut: c.cut, fila: f?.id } : null);
  };

  const tipo = (cut: string, fila?: Vista) => {
    const c = p.m.comunas[cut];
    if (!c) return null;
    const f = fila ?? p.pintada;
    if (f === "sabemos") return { titulo: c.comuna, linea: `Sabemos ${c.sabemos} %: nos faltan ${sinSaber(c)} de ${p.m.datos.length} datos`, extra: c.region };
    if (f === "alertas") return { titulo: c.comuna, linea: `${(p.alertasPorCut.get(cut) ?? []).length} alertas`, extra: c.region };
    const d = p.m.datos.find((x) => x.id === f);
    const celda = c.celdas[f];
    const e = celda && p.m.estados.find((x) => x.id === celda[0]);
    return { titulo: `${c.comuna} · ${d?.nombre ?? f}`, linea: e ? `${e.icono} ${e.etiqueta}${celda[1] != null && celda[0] === "con_dato" ? ` · ${n(celda[1])}` : ""}` : "—",
             extra: celda && d ? detalle(d, celda) : "" };
  };
  const t = tip && tipo(tip.cut, tip.fila);
  const nombreFila = soloFilas.find((f) => f.id === p.pintada)?.nombre;

  return (
    <div ref={caja} className="sd-lienzo">
      <div className="sd-lienzo-cabeza">
        <span>Norte</span>
        <span className="sd-pintado">El mapa muestra: <strong>{nombreFila}</strong>{p.pintada !== p.vista && <small> (vista previa)</small>}</span>
        <span>Sur</span>
      </div>
      <svg width={ancho} height={alto} className="sd-svg" role="img"
           aria-label={`Chile acostado, de norte a sur, con sus comunas pintadas según «${nombreFila}». Debajo, una columna por comuna y una fila por dato. La misma información está en la tabla de más abajo.`}
           onMouseLeave={() => { p.onHov(""); setTip(null); p.onPrevia(null); }}>

        {/* ciudades de referencia */}
        {!p.region && tr && CIUDADES.map(([nombre, lat]) => {
          const [x] = pt(NORTE - lat, 0);
          return <g key={nombre} className="sd-ciudad"><text x={x} y={12} textAnchor="middle">{nombre}</text><line x1={x} x2={x} y1={16} y2={24} /></g>;
        })}

        {/* hilos: de la costa de cada comuna a su columna */}
        <g className="sd-hilos">
          {tr && cols.map((c) => {
            const f = geo.get(c.cut);
            if (!f) return null;
            const [x1, y1] = pt(f.centro[0], f.caja[3]);
            const x2 = c.x + c.w / 2, y2 = y0 - 4, ym = (Math.max(y1, ALTO_MAPA - 4) + y2) / 2;
            return <path key={c.cut} d={`M${x1.toFixed(1)} ${y1.toFixed(1)}C${x1.toFixed(1)} ${ym.toFixed(1)} ${x2.toFixed(1)} ${ym.toFixed(1)} ${x2.toFixed(1)} ${y2}`}
                         className={c.cut === activa ? "activo" : ""} />;
          })}
        </g>

        {/* el mapa */}
        {tr && (
          <g transform={`translate(${tr.tx} ${tr.ty}) scale(${tr.s})`}>
            <Mapa geo={geo} region={p.region} m={p.m} color={p.color} pintada={p.pintada} tema={p.tema}
                  onHov={(cut) => { p.onHov(cut); }} onSel={p.onSel} onTip={(cut, e) => {
                    const r = (e.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect();
                    setTip(cut ? { x: e.clientX - r.left, y: e.clientY - r.top, cut } : null);
                  }} />
            {activa && geo.get(activa) && <path d={geo.get(activa)!.d} className="sd-contorno" vectorEffect="non-scaling-stroke" />}
            {!p.region && Object.entries(ISLAS).map(([cut, isla]) => {
              const f = geo.get(cut);
              if (!f) return null;
              const [cx, cy] = [f.centro[0], f.caja[3]];
              return <text key={cut} x={cx} y={cy + 0.55} className="sd-isla" fontSize={11 / tr.s} textAnchor="middle">{isla.nombre}</text>;
            })}
          </g>
        )}

        {/* franjas: una fila por dato, una columna por comuna */}
        <Franjas filas={soloFilas} cols={cols} color={p.color} />
        {filas.map((f, i) => f.tipo === "tema" ? (
          <text key={i} x={8} y={f.y + 14} className="sd-tema">{f.texto}</text>
        ) : (
          <g key={f.id} className={`sd-etiqueta${f.id === p.vista ? " fija" : ""}${f.id === p.pintada ? " pintada" : ""}`}
             onMouseEnter={() => p.onPrevia(f.id)} onMouseLeave={() => p.onPrevia(null)} onClick={() => p.onVista(f.id)}>
            <title>{f.titulo}</title>
            <rect x={0} y={f.y - 1} width={IZQ - 6} height={PASO_FILA} rx={4} className="sd-etiqueta-fondo" />
            {f.id === p.vista && <rect x={0} y={f.y} width={3} height={ALTO_FILA} rx={1.5} className="sd-etiqueta-marca" />}
            <text x={10} y={f.y + 9.5}>{recortar(f.nombre, angosto ? 18 : 30)}</text>
            <text x={ancho - 4} y={f.y + 9.5} textAnchor="end" className="sd-etiqueta-pct">{porcentaje(f.id, cols, p.m, p.alertasPorCut)}</text>
          </g>
        ))}
        <rect x={IZQ} y={y0} width={ancho - IZQ - DER} height={yFin - y0} fill="transparent" style={{ cursor: "pointer" }}
              onMouseMove={sobreFranjas} onClick={() => tip && p.onSel(tip.cut)}
              onMouseLeave={() => { p.onHov(""); setTip(null); }} />
        {[p.sel, p.hov].filter(Boolean).map((cut, i) => {
          const c = colDe.get(cut);
          return c ? <rect key={i} x={c.x - 1} y={y0 - 2} width={Math.max(c.w, 2) + 2} height={yFin - y0 + 4} rx={2}
                           className={i === 0 && cut === p.sel ? "sd-columna fija" : "sd-columna"} /> : null;
        })}

        {/* regiones bajo las franjas: tocar una entra a ella */}
        {tramos.map((tr2) => {
          const nombre = p.m.regiones.find((r) => r.cut_reg === tr2.reg)?.region ?? tr2.reg;
          const w = tr2.x1 - tr2.x0;
          const texto = p.region ? nombre : w > nombre.length * 6.4 ? nombre : w > 22 ? CORTO[tr2.reg] ?? tr2.reg : "";
          return (
            <g key={tr2.reg} className="sd-region" onClick={() => p.onRegion(p.region ? "" : tr2.reg)}>
              <title>{p.region ? "Volver a todo Chile" : `Entrar a ${nombre}`}</title>
              <rect x={tr2.x0} y={yFin + 6} width={Math.max(w, 1)} height={26} fill="transparent" />
              <line x1={tr2.x0} x2={tr2.x1} y1={yFin + 9} y2={yFin + 9} />
              <text x={(tr2.x0 + tr2.x1) / 2} y={yFin + 24} textAnchor="middle">{texto}</text>
            </g>
          );
        })}
      </svg>
      {t && tip && (
        <div className="sd-tip" style={{ left: Math.min(Math.max(tip.x, 120), ancho - 120), top: tip.y }}>
          <strong>{t.titulo}</strong>
          <span>{t.linea}</span>
          {t.extra && <small>{t.extra}</small>}
        </div>
      )}
      <Leyenda pintada={p.pintada} tema={p.tema} m={p.m} faltan={p.faltan} />
    </div>
  );
}

const recortar = (s: string, max: number) => (s.length > max ? `${s.slice(0, max - 1)}…` : s);

function porcentaje(fila: Vista, cols: Col[], m: Medicion, alertas: Map<string, Alerta[]>): string {
  if (!cols.length) return "";
  if (fila === "alertas") return String(cols.reduce((t, c) => t + (alertas.get(c.cut)?.length ?? 0), 0));
  if (fila === "sabemos") {
    const total = cols.length * m.datos.length;
    const sabemos = cols.reduce((t, c) => t + m.datos.length - sinSaber(m.comunas[c.cut]), 0);
    return pct(sabemos, total);
  }
  const si = cols.filter((c) => { const e = m.comunas[c.cut]?.celdas[fila]?.[0]; return e === "con_dato" || e === "cero"; }).length;
  return pct(si, cols.length);
}

const Mapa = memo(function Mapa(p: {
  geo: Map<string, Forma>; region: string; m: Medicion; color: (fila: Vista, cut: string) => string; pintada: Vista; tema: Tema;
  onHov: (cut: string) => void; onSel: (cut: string) => void; onTip: (cut: string, e: React.MouseEvent<SVGPathElement>) => void;
}) {
  return (
    <g className="sd-comunas">
      {[...p.geo.values()].map((f) => {
        const dentro = !p.region || p.m.comunas[f.cut]?.cut_reg === p.region;
        return (
          <path key={f.cut} d={f.d} fill={p.color(p.pintada, f.cut)} fillOpacity={dentro ? 1 : 0.14} vectorEffect="non-scaling-stroke"
                onMouseEnter={() => p.onHov(f.cut)} onMouseMove={(e) => p.onTip(f.cut, e)}
                onMouseLeave={(e) => { p.onHov(""); p.onTip("", e); }} onClick={() => p.onSel(f.cut)} />
        );
      })}
    </g>
  );
}, (a, b) => a.geo === b.geo && a.region === b.region && a.pintada === b.pintada && a.tema === b.tema && a.m === b.m);

const Franjas = memo(function Franjas({ filas, cols, color }: {
  filas: Extract<Fila, { tipo: "fila" }>[]; cols: Col[]; color: (fila: Vista, cut: string) => string;
}) {
  const hueco = cols[0] && cols[0].w > 5 ? 1 : 0;
  return (
    <g className="sd-franjas" aria-hidden="true">
      {filas.map((f) => (
        <g key={f.id}>
          {cols.map((c) => <rect key={c.cut} x={c.x} y={f.y} width={Math.max(c.w - hueco, 0.6)} height={ALTO_FILA} fill={color(f.id, c.cut)} />)}
        </g>
      ))}
    </g>
  );
}, (a, b) => a.cols.length === b.cols.length && a.cols[0]?.x === b.cols[0]?.x && a.cols[0]?.w === b.cols[0]?.w &&
  a.cols[0]?.cut === b.cols[0]?.cut && a.filas.length === b.filas.length && a.filas[0]?.y === b.filas[0]?.y &&
  a.color("sabemos", a.cols[0]?.cut ?? "") === b.color("sabemos", b.cols[0]?.cut ?? "") &&
  a.color("con_dato_prueba", a.cols[0]?.cut ?? "") === b.color("con_dato_prueba", b.cols[0]?.cut ?? ""));

function Leyenda({ pintada, tema, m, faltan }: { pintada: Vista; tema: Tema; m: Medicion; faltan: { valores: number[]; tono: Map<number, number> } }) {
  if (pintada === "sabemos") {
    return (
      <div className="sd-leyenda" aria-label="Leyenda">
        <span>Datos que nos faltan por comuna:</span>
        {faltan.valores.map((v) => (
          <span key={v} className="sd-trozo"><span className="sd-muestra" style={{ background: RAMPA[tema][faltan.tono.get(v) ?? 0] }} aria-hidden="true" />{v}</span>
        ))}
        <span className="sd-nota">(de {m.datos.length}; más oscuro, más sabemos)</span>
      </div>
    );
  }
  if (pintada === "alertas") {
    return (
      <div className="sd-leyenda" aria-label="Leyenda">
        {["Sin alertas", "1 o 2", "3 o más"].map((t, i) => (
          <span key={t} className="sd-trozo"><span className="sd-muestra" style={{ background: ALERTA[tema][i] }} aria-hidden="true" />{t}</span>
        ))}
      </div>
    );
  }
  return (
    <div className="sd-leyenda" aria-label="Leyenda">
      {m.estados.map((e) => (
        <span key={e.id} className="sd-trozo" title={e.significa}>
          <span className="sd-muestra" style={{ background: MUESTRA[tema][e.id] }} aria-hidden="true" />{e.icono} {e.etiqueta}
        </span>
      ))}
    </div>
  );
}

// ---------- piezas de abajo ----------

function Muestra({ estado, tema }: { estado: Estado; tema: Tema }) {
  return <span className="sd-muestra" style={{ background: MUESTRA[tema][estado] }} aria-hidden="true" />;
}

function Ficha(p: { cut: string; c: Comuna; m: Medicion; tema: Tema; fija: boolean; alertas: Alerta[]; onCerrar: () => void; onVista: (v: Vista) => void }) {
  const estados = new Map(p.m.estados.map((e) => [e.id, e]));
  return (
    <section className="sd-seccion sd-ficha" aria-label={`Datos de ${p.c.comuna}`}>
      <div className="sd-ficha-cabeza">
        <div>
          <h2>{p.c.comuna}</h2>
          <p className="sd-nota">{p.c.region} · CUT {p.cut} · sabemos {p.c.sabemos} %{p.c.slug ? "" : " · sin precarga"}{p.fija ? "" : " · tócala para fijarla"}</p>
        </div>
        {p.fija && <button type="button" className="sd-cerrar" onClick={p.onCerrar} aria-label="Cerrar la ficha">×</button>}
      </div>
      <div className="sd-ficha-temas">
        {p.m.temas.map((t) => (
          <div key={t} className="sd-ficha-tema">
            <h3>{t}</h3>
            <ul>
              {p.m.datos.filter((d) => d.tema === t).map((d) => {
                const celda = p.c.celdas[d.id];
                if (!celda) return null;
                const e = estados.get(celda[0]);
                const txt = detalle(d, celda);
                return (
                  <li key={d.id}>
                    <button type="button" className="sd-fila-dato" onClick={() => p.onVista(d.id)} title="Pintar el mapa con este dato">
                      <Muestra estado={celda[0]} tema={p.tema} />
                      <span className="sd-dato-nombre">{d.nombre}</span>
                      <span className="sd-dato-estado">{e?.etiqueta}{celda[1] != null && celda[0] === "con_dato" ? ` · ${n(celda[1])}` : ""}</span>
                    </button>
                    {txt && <p className="sd-dato-detalle">{txt}</p>}
                    {(celda[0] === "falta" || celda[0] === "no_publicado") && d.como && <p className="sd-dato-detalle">Cómo conseguirlo: {d.como}</p>}
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}

const TIPO_ALERTA: Record<string, string> = {
  contradiccion: "Fuentes que se contradicen", otra_region: "Cae en otra región", lejos: "Lejos de su comuna",
  coordenada_imposible: "Coordenada imposible",
};

function Alertas({ alertas, datos, donde }: { alertas: Alerta[]; datos: Map<string, Dato>; donde?: string }) {
  const [tipo, setTipo] = useState("");
  const [todas, setTodas] = useState(false);
  const cuenta = new Map<string, number>();
  for (const a of alertas) cuenta.set(a.tipo, (cuenta.get(a.tipo) ?? 0) + 1);
  const filtradas = alertas.filter((a) => !tipo || a.tipo === tipo);
  const filas = todas ? filtradas : filtradas.slice(0, 12);
  return (
    <section className="sd-seccion sd-alertas">
      <div className="sd-seccion-cabeza">
        <h2>Alertas{donde ? ` · ${donde}` : ""} <small>{n(alertas.length)}</small></h2>
        <p className="sd-nota">
          No suponemos qué puede haber en cada zona («en el norte no hay salmoneras»): comparamos cada registro con el
          límite oficial de su comuna y cada fuente con otra que mida lo mismo. Lo que no cuadra se revisa a mano.
        </p>
      </div>
      <div className="sd-chips" role="group" aria-label="Tipo de alerta">
        <button type="button" className={`met-chip${!tipo ? " activo" : ""}`} onClick={() => setTipo("")}>Todas <small>{alertas.length}</small></button>
        {[...cuenta].map(([k, c]) => (
          <button key={k} type="button" className={`met-chip${tipo === k ? " activo" : ""}`} onClick={() => setTipo(k)}>{TIPO_ALERTA[k] ?? k} <small>{c}</small></button>
        ))}
      </div>
      {filtradas.length === 0 ? <p className="sd-nota">Sin alertas aquí.</p> : (
        <ul className="sd-lista-alertas">
          {filas.map((a, i) => (
            <li key={i}>
              <span className="sd-alerta-tipo">{TIPO_ALERTA[a.tipo] ?? a.tipo}</span>
              <span><strong>{a.comuna}</strong> · {datos.get(a.dato)?.nombre ?? a.dato}{a.nombre ? <>: {a.nombre}</> : null}</span>
              <span className="sd-nota">{a.detalle}{a.lat != null && a.lon != null && (
                <> <a href={`https://www.openstreetmap.org/?mlat=${a.lat}&mlon=${a.lon}#map=12/${a.lat}/${a.lon}`} target="_blank" rel="noreferrer">Ver el punto</a></>
              )}</span>
            </li>
          ))}
        </ul>
      )}
      {filtradas.length > 12 && (
        <button type="button" className="boton-secundario sd-mas" onClick={() => setTodas(!todas)}>{todas ? "Mostrar menos" : `Mostrar las ${filtradas.length}`}</button>
      )}
    </section>
  );
}

function Matriz(p: { m: Medicion; filas: [string, Comuna][]; tema: Tema; sel: string; onSel: (cut: string) => void }) {
  const estados = new Map(p.m.estados.map((e) => [e.id, e]));
  return (
    <div className="sd-matriz-caja">
      <table className="sd-matriz">
        <thead>
          <tr>
            <th scope="col" className="sd-matriz-comuna">Comuna</th>
            <th scope="col" className="num">Sabemos</th>
            {p.m.datos.map((d) => <th key={d.id} scope="col" className="sd-matriz-dato" title={`${d.nombre} · ${d.fuente}`}><span>{d.nombre}</span></th>)}
          </tr>
        </thead>
        <tbody>
          {p.filas.map(([cut, c]) => (
            <tr key={cut} className={cut === p.sel ? "elegida" : ""} onClick={() => p.onSel(cut)}>
              <th scope="row" className="sd-matriz-comuna">{c.comuna}</th>
              <td className="num">{c.sabemos} %</td>
              {p.m.datos.map((d) => {
                const celda = c.celdas[d.id];
                const e = celda && estados.get(celda[0]);
                return (
                  <td key={d.id} className="sd-celda" title={`${c.comuna} · ${d.nombre}: ${e?.etiqueta ?? "—"}. ${celda ? detalle(d, celda) : ""}`}>
                    {celda && <span className="sd-cuadro" style={{ background: MUESTRA[p.tema][celda[0]] }}><span className="sd-sr">{e?.etiqueta}</span></span>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Evolucion({ historial, estados, tema }: { historial: Historial[]; estados: InfoEstado[]; tema: Tema }) {
  return (
    <section className="sd-seccion">
      <div className="sd-seccion-cabeza">
        <h2>Cómo avanza</h2>
        <p className="sd-nota">Una fila por medición guardada en data/salud/historial.jsonl (solo cuando algo cambió).</p>
      </div>
      <div className="sd-tabla-caja">
        <table className="met-tabla">
          <thead><tr><th>Medición</th>{estados.map((e) => <th key={e.id} className="num"><Muestra estado={e.id} tema={tema} /> {e.etiqueta}</th>)}</tr></thead>
          <tbody>{[...historial].reverse().map((h) => (
            <tr key={h.generado}><td>{h.generado.replace("T", " ").slice(0, 16)}</td>{estados.map((e) => <td key={e.id} className="num">{n(h.celdas[e.id] ?? 0)}</td>)}</tr>
          ))}</tbody>
        </table>
      </div>
    </section>
  );
}
