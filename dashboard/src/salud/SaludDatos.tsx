// /salud-datos: qué sabemos de cada comuna, qué falta traer y qué no está en línea (hif/zona/salud_datos.py).
// Un mapa de Chile con cada comuna pintada según el estado del dato elegido, filtro por región y por comuna, la ficha
// de la comuna, la matriz comuna × dato y las alertas (contradicciones y registros que caen fuera de su comuna).

import "leaflet/dist/leaflet.css";
import L from "leaflet";
import { useEffect, useMemo, useRef, useState } from "react";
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

// Qué pinta el mapa: lo que sabemos (%), las alertas, o el estado de un dato.
type Vista = "sabemos" | "alertas" | string;

// ---------- colores (validados con dataviz/scripts/validate_palette.js) ----------
// Estados: rojo, ámbar y azul pasan la separación para daltonismo en claro y oscuro (--pairs all). «Cero» es un gris
// neutro a propósito (no hay nada que destacar) y «no está en línea» va con achurado, no solo con color.
// «Lo que sabemos»: rampa ordinal de un solo azul, de claro a oscuro (en oscuro se invierte: lo que más sabemos resalta).

const oscuro = () => window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false;
const COLOR: Record<"claro" | "oscuro", Record<Estado, string>> = {
  claro: { revisar: "#d6392f", no_publicado: "url(#sd-rayado)", falta: "#e2a00c", cero: "#c5ced8", con_dato: "#1d6fc8" },
  oscuro: { revisar: "#d8326f", no_publicado: "url(#sd-rayado)", falta: "#c08a00", cero: "#4a5a6c", con_dato: "#3a86d6" },
};
const MUESTRA: Record<"claro" | "oscuro", Record<Estado, string>> = {
  claro: { ...COLOR.claro, no_publicado: "repeating-linear-gradient(45deg, #7a8796 0 2px, #e6eaef 2px 6px)" },
  oscuro: { ...COLOR.oscuro, no_publicado: "repeating-linear-gradient(45deg, #8b9bb0 0 2px, #2a3747 2px 6px)" },
};
const RAMPA = { claro: ["#8fb8ea", "#6a9fe2", "#4683d6", "#2a66bd", "#164c93"], oscuro: ["#2160b5", "#3a78cf", "#5a92dd", "#7eaae6", "#aac9f0"] };
const TRAMOS = [50, 65, 80, 90]; // % de datos que sabemos (con dato o cero): <50, 50-65, 65-80, 80-90, ≥90
const tramo = (x: number) => TRAMOS.filter((t) => x >= t).length;
const ALERTA = { claro: ["#c5ced8", "#f0a39d", "#d6392f"], oscuro: ["#4a5a6c", "#a1404a", "#d8326f"] };
const tramoAlerta = (n: number) => (n === 0 ? 0 : n < 3 ? 1 : 2);

// Islas lejanas: no entran al encuadre de «Todo Chile» (sí se ven al elegir Valparaíso).
const FUERA_DEL_ENCUADRE = new Set(["05201", "05104"]);

const entero = new Intl.NumberFormat("es-CL");
const n = (x: number) => entero.format(x);
const pct = (x: number, t: number) => (t ? `${Math.round((100 * x) / t)} %` : "—");
const normal = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

function detalle(dato: Dato | undefined, c: Celda): string {
  return c[2] ?? dato?.comun?.[c[0]] ?? "";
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
  const [sel, setSel] = useState(params.get("comuna") ?? "");
  const [busca, setBusca] = useState("");
  const [tema, setTema] = useState(oscuro() ? "oscuro" as const : "claro" as const);

  useEffect(() => {
    document.title = "Salud de los datos · Lo que viene";
    const leer = (ruta: string) => fetch(`${API}/${ruta}`).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`La API respondió ${r.status}`))));
    leer("salud-datos").then(setM).catch((e: Error) => setError(e.message));
    leer("salud-datos/limites").then(setLimites).catch((e: Error) => setError(e.message));
    leer("salud-datos/historial").then((h) => setHistorial(h.mediciones ?? [])).catch(() => undefined);
    const mq = window.matchMedia?.("(prefers-color-scheme: dark)");
    const cambiar = () => setTema(mq.matches ? "oscuro" : "claro");
    mq?.addEventListener("change", cambiar);
    return () => mq?.removeEventListener("change", cambiar);
  }, []);

  // la URL refleja la vista, para compartir un enlace a «agua en Los Lagos»
  useEffect(() => {
    const p = new URLSearchParams();
    if (region) p.set("region", region);
    if (vista !== "sabemos") p.set("dato", vista);
    if (sel) p.set("comuna", sel);
    const q = p.toString();
    window.history.replaceState(null, "", q ? `?${q}` : window.location.pathname);
  }, [region, vista, sel]);

  const datoPorId = useMemo(() => new Map((m?.datos ?? []).map((d) => [d.id, d])), [m]);
  const estados = useMemo(() => new Map((m?.estados ?? []).map((e) => [e.id, e])), [m]);
  const alertasPorCut = useMemo(() => {
    const x = new Map<string, Alerta[]>();
    for (const a of m?.alertas ?? []) x.set(a.cut, [...(x.get(a.cut) ?? []), a]);
    return x;
  }, [m]);

  // comunas visibles: las de la región (o todas) y, si se escribe, las que calzan con el texto
  const visibles = useMemo(() => {
    const q = normal(busca.trim());
    return Object.entries(m?.comunas ?? {})
      .filter(([, c]) => (!region || c.cut_reg === region) && (!q || normal(c.comuna).includes(q)))
      .sort(([, a], [, b]) => a.sabemos - b.sabemos || a.comuna.localeCompare(b.comuna, "es"));
  }, [m, region, busca]);

  const dato = datoPorId.get(vista);
  const cuentaVista = useMemo(() => {
    const c: Record<Estado, number> = { revisar: 0, no_publicado: 0, falta: 0, cero: 0, con_dato: 0 };
    for (const [, x] of visibles) {
      if (dato) c[x.celdas[dato.id]?.[0] ?? "falta"] += 1;
      else for (const e of Object.keys(c) as Estado[]) c[e] += x.cuenta[e] ?? 0;
    }
    return c;
  }, [visibles, dato]);
  const totalVista = Object.values(cuentaVista).reduce((a, b) => a + b, 0);

  /** Color de relleno de una comuna en la vista actual. */
  const relleno = (cut: string): string => {
    const c = m?.comunas[cut];
    if (!c) return tema === "oscuro" ? "#1c2a3b" : "#eef3f8";
    if (vista === "sabemos") return RAMPA[tema][tramo(c.sabemos)];
    if (vista === "alertas") {
      const nAl = (alertasPorCut.get(cut) ?? []).length;
      return ALERTA[tema][tramoAlerta(nAl)];
    }
    return COLOR[tema][c.celdas[vista]?.[0] ?? "falta"];
  };
  const descripcion = (cut: string): string => {
    const c = m?.comunas[cut];
    if (!c) return "Sin medición";
    if (vista === "sabemos") return `Sabemos ${c.sabemos} % de los ${m?.datos.length} datos`;
    if (vista === "alertas") return `${(alertasPorCut.get(cut) ?? []).length} alertas`;
    const celda = c.celdas[vista];
    const e = celda && estados.get(celda[0]);
    return e ? `${e.icono} ${e.etiqueta}${celda[1] != null ? ` · ${n(celda[1])}` : ""}` : "Sin medición";
  };

  const comuna = sel ? m?.comunas[sel] : undefined;
  const nombreRegion = m?.regiones.find((r) => r.cut_reg === region)?.region;

  return (
    <div className="sd">
      <svg width="0" height="0" aria-hidden="true" style={{ position: "absolute" }}>
        <defs>
          <pattern id="sd-rayado" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="6" height="6" fill={tema === "oscuro" ? "#2a3747" : "#e6eaef"} />
            <rect width="2" height="6" fill={tema === "oscuro" ? "#8b9bb0" : "#7a8796"} />
          </pattern>
        </defs>
      </svg>

      <header className="sd-cabeza">
        <div>
          <p className="antetitulo">Lo que viene · salud de los datos</p>
          <h1>¿Qué sabemos de cada comuna?</h1>
          <p className="sd-nota">
            Cada comuna se pinta según el dato elegido. Que no tengamos un dato <strong>no</strong> quiere decir que no
            exista: «falta traerlo» y «no está en línea» son límites nuestros o de la fuente, no de la comuna.
            {m && ` Medido el ${m.generado.slice(0, 10)} a las ${m.generado.slice(11, 16)}`}
            {m?.sin_guardar && " (sin guardar: corre scripts/medir_salud_datos.py)"}.
          </p>
        </div>
        <a className="boton-secundario" href={import.meta.env.BASE_URL}>← Volver al globo</a>
      </header>

      {error && <p className="aviso aviso-error">No pudimos leer la medición: {error}</p>}
      {!m && !error && <p className="sd-nota">Cargando…</p>}

      {m && (
        <>
          <section className="sd-tiles" aria-label="Totales">
            {m.estados.map((e) => (
              <div key={e.id} className="sd-tile" title={e.significa}>
                <span className="sd-tile-etiqueta"><Muestra estado={e.id} tema={tema} /> {e.etiqueta}</span>
                <span className="sd-tile-valor">{n(m.resumen.celdas[e.id] ?? 0)}</span>
                <span className="sd-tile-detalle">{pct(m.resumen.celdas[e.id] ?? 0, Object.values(m.resumen.celdas).reduce((a, b) => a + b, 0))} de las celdas</span>
              </div>
            ))}
          </section>

          <div className="sd-filtros" role="group" aria-label="Filtros">
            <label className="sd-campo">Región
              <select value={region} onChange={(e) => { setRegion(e.target.value); setSel(""); }}>
                <option value="">Todo Chile</option>
                {m.regiones.map((r) => <option key={r.cut_reg} value={r.cut_reg}>{r.region || r.cut_reg}</option>)}
              </select>
            </label>
            <label className="sd-campo">Pintar
              <select value={vista} onChange={(e) => setVista(e.target.value)}>
                <option value="sabemos">Lo que sabemos (% de datos)</option>
                <option value="alertas">Alertas (contradicciones y ubicaciones)</option>
                {m.temas.map((t) => (
                  <optgroup key={t} label={t}>
                    {m.datos.filter((d) => d.tema === t).map((d) => <option key={d.id} value={d.id}>{d.nombre}</option>)}
                  </optgroup>
                ))}
              </select>
            </label>
            <label className="sd-campo sd-busca">Comuna
              <input type="search" list="sd-comunas" placeholder="Escribe para filtrar" value={busca}
                     onChange={(e) => {
                       setBusca(e.target.value);
                       const exacta = Object.entries(m.comunas).find(([, c]) => normal(c.comuna) === normal(e.target.value.trim()));
                       if (exacta) { setSel(exacta[0]); setRegion(exacta[1].cut_reg); }
                     }} />
              <datalist id="sd-comunas">
                {Object.values(m.comunas).filter((c) => !region || c.cut_reg === region).map((c) => <option key={c.comuna + c.cut_reg} value={c.comuna} />)}
              </datalist>
            </label>
          </div>

          <div className="sd-cuerpo">
            <Mapa limites={limites} region={region} sel={sel} relleno={relleno} descripcion={descripcion}
                  nombre={(cut) => m.comunas[cut]?.comuna ?? cut} visible={(cut) => !region || m.comunas[cut]?.cut_reg === region || cut.slice(0, 2) === region}
                  tema={tema} vista={vista} onSel={(cut) => { setSel(cut); const c = m.comunas[cut]; if (c && !region) setRegion(c.cut_reg); }} />

            <aside className="sd-panel">
              <Leyenda vista={vista} dato={dato} tema={tema} cuenta={cuentaVista} total={totalVista} estados={m.estados}
                       visibles={visibles.map(([cut, c]) => ({ cut, c, alertas: (alertasPorCut.get(cut) ?? []).length }))}
                       donde={busca ? `«${busca}»` : nombreRegion ?? "Todo Chile"} />
              {comuna ? (
                <Ficha cut={sel} c={comuna} m={m} tema={tema} alertas={alertasPorCut.get(sel) ?? []} onCerrar={() => setSel("")}
                       onVista={setVista} />
              ) : (
                <p className="sd-nota">Toca una comuna en el mapa o en la tabla para ver cada dato, de dónde sale y cómo conseguir lo que falta.</p>
              )}
            </aside>
          </div>

          <Matriz m={m} filas={visibles} tema={tema} sel={sel} vista={vista} onSel={setSel} onVista={setVista}
                  donde={busca ? `«${busca}»` : nombreRegion ?? "Todo Chile"} />
          <Alertas alertas={(m.alertas ?? []).filter((a) => (!region || m.comunas[a.cut]?.cut_reg === region) && (!sel || a.cut === sel))}
                   datos={datoPorId} />
          <Catalogo datos={m.datos} resumen={m} tema={tema} onVista={setVista} />
          {historial.length > 0 && <Evolucion historial={historial} estados={m.estados} tema={tema} />}
        </>
      )}
    </div>
  );
}

// ---------- piezas ----------

function Muestra({ estado, tema }: { estado: Estado; tema: "claro" | "oscuro" }) {
  return <span className="sd-muestra" style={{ background: MUESTRA[tema][estado] }} aria-hidden="true" />;
}

function Mapa(p: {
  limites?: Limites; region: string; sel: string; tema: "claro" | "oscuro"; vista: Vista;
  relleno: (cut: string) => string; descripcion: (cut: string) => string; nombre: (cut: string) => string;
  visible: (cut: string) => boolean; onSel: (cut: string) => void;
}) {
  const caja = useRef<HTMLDivElement>(null);
  const mapa = useRef<L.Map | undefined>(undefined);
  const capa = useRef<L.GeoJSON | undefined>(undefined);
  const ultimo = useRef(p);
  ultimo.current = p; // el tooltip y el clic leen siempre la vista actual

  useEffect(() => {
    if (!caja.current || mapa.current) return;
    mapa.current = L.map(caja.current, { zoomSnap: 0.25, attributionControl: true, minZoom: 3, maxZoom: 12 })
      .setView([-37, -71], 4);
    mapa.current.attributionControl.setPrefix("").addAttribution("Límites: DPA 2018 (SUBDERE, IGM, INE)");
    return () => { mapa.current?.remove(); mapa.current = undefined; capa.current = undefined; };
  }, []);

  useEffect(() => {
    if (!mapa.current || !p.limites || capa.current) return;
    capa.current = L.geoJSON(p.limites, {
      onEachFeature: (f, layer) => {
        const cut = f.properties.cut;
        layer.bindTooltip(() => `<strong>${ultimo.current.nombre(cut)}</strong><br>${ultimo.current.descripcion(cut)}`,
                          { sticky: true, className: "sd-tip", direction: "top" });
        layer.on("click", () => ultimo.current.onSel(cut));
      },
    }).addTo(mapa.current);
  }, [p.limites]);

  // repintar: cambia la vista, la región, la selección o el tema
  useEffect(() => {
    const borde = p.tema === "oscuro" ? "#0d1520" : "#ffffff";
    capa.current?.setStyle((f) => {
      const cut = (f?.properties as { cut: string }).cut;
      const dentro = p.visible(cut);
      const elegida = cut === p.sel;
      return {
        fillColor: p.relleno(cut), fillOpacity: dentro ? 0.92 : 0.18,
        color: elegida ? (p.tema === "oscuro" ? "#eef3f8" : "#0a1929") : borde,
        weight: elegida ? 2.5 : dentro ? 0.6 : 0.3,
      };
    });
    if (p.sel) capa.current?.eachLayer((l) => { if ((l as L.GeoJSON & { feature: GeoJSON.Feature<GeoJSON.Geometry, { cut: string }> }).feature.properties.cut === p.sel) (l as L.Path).bringToFront(); });
  });

  // encuadre: la región elegida o Chile continental
  useEffect(() => {
    if (!mapa.current || !capa.current) return;
    const caja = L.latLngBounds([]);
    capa.current.eachLayer((l) => {
      const cut = (l as L.GeoJSON & { feature: GeoJSON.Feature<GeoJSON.Geometry, { cut: string }> }).feature.properties.cut;
      if (p.region ? cut.slice(0, 2) === p.region : !FUERA_DEL_ENCUADRE.has(cut)) caja.extend((l as L.Polygon).getBounds());
    });
    if (caja.isValid()) mapa.current.fitBounds(caja, { padding: [12, 12] });
  }, [p.region, p.limites]);

  return <div ref={caja} className="sd-mapa" role="img" aria-label="Mapa de las comunas de Chile pintadas según el dato elegido. La misma información está en la tabla de abajo." />;
}

function Leyenda(p: {
  vista: Vista; dato?: Dato; tema: "claro" | "oscuro"; cuenta: Record<Estado, number>; total: number;
  estados: InfoEstado[]; visibles: { cut: string; c: Comuna; alertas: number }[]; donde: string;
}) {
  if (p.vista === "sabemos") {
    const etiquetas = ["menos de 50 %", "50 a 65 %", "65 a 80 %", "80 a 90 %", "90 % o más"];
    const cuenta = [0, 0, 0, 0, 0];
    for (const v of p.visibles) cuenta[tramo(v.c.sabemos)] += 1;
    return (
      <section className="sd-leyenda">
        <h2>Lo que sabemos · {p.donde}</h2>
        <p className="sd-nota">Porcentaje de los datos del catálogo que tienen respuesta (hay datos o la fuente dice cero).</p>
        <ul>{etiquetas.map((t, i) => (
          <li key={t}><span className="sd-muestra" style={{ background: RAMPA[p.tema][i] }} aria-hidden="true" />{t}<span className="sd-num">{cuenta[i]}</span></li>
        ))}</ul>
      </section>
    );
  }
  if (p.vista === "alertas") {
    const etiquetas = ["Sin alertas", "1 o 2", "3 o más"];
    const cuenta = [0, 0, 0];
    for (const v of p.visibles) cuenta[tramoAlerta(v.alertas)] += 1;
    return (
      <section className="sd-leyenda">
        <h2>Alertas · {p.donde}</h2>
        <p className="sd-nota">Fuentes que se contradicen y registros con coordenadas fuera de su comuna (en otra región, lejos o imposibles).</p>
        <ul>{etiquetas.map((t, i) => (
          <li key={t}><span className="sd-muestra" style={{ background: ALERTA[p.tema][i] }} aria-hidden="true" />{t}<span className="sd-num">{cuenta[i]}</span></li>
        ))}</ul>
      </section>
    );
  }
  return (
    <section className="sd-leyenda">
      <h2>{p.dato?.nombre ?? p.vista} · {p.donde}</h2>
      {p.dato && <p className="sd-nota">{p.dato.fuente}{p.dato.acceso === "no_en_linea" ? " · no publica datos abiertos" : p.dato.acceso === "con_traba" ? " · en línea con traba (captcha)" : ""}</p>}
      <ul>{p.estados.map((e) => (
        <li key={e.id} title={e.significa}>
          <Muestra estado={e.id} tema={p.tema} /><span className="sd-icono" aria-hidden="true">{e.icono}</span>{e.etiqueta}
          <span className="sd-num">{n(p.cuenta[e.id])} <small>{pct(p.cuenta[e.id], p.total)}</small></span>
        </li>
      ))}</ul>
    </section>
  );
}

function Ficha(p: { cut: string; c: Comuna; m: Medicion; tema: "claro" | "oscuro"; alertas: Alerta[]; onCerrar: () => void; onVista: (v: Vista) => void }) {
  const estados = new Map(p.m.estados.map((e) => [e.id, e]));
  return (
    <section className="sd-ficha" aria-label={`Datos de ${p.c.comuna}`}>
      <div className="sd-ficha-cabeza">
        <div>
          <h2>{p.c.comuna}</h2>
          <p className="sd-nota">{p.c.region} · CUT {p.cut} · sabemos {p.c.sabemos} %{p.c.slug ? "" : " · sin precarga"}</p>
        </div>
        <button type="button" className="sd-cerrar" onClick={p.onCerrar} aria-label="Cerrar la ficha">×</button>
      </div>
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
                    <span className="sd-dato-estado">{e?.icono} {e?.etiqueta}{celda[1] != null && celda[0] === "con_dato" ? ` · ${n(celda[1])}` : ""}</span>
                  </button>
                  {txt && <p className="sd-dato-detalle">{txt}</p>}
                  {(celda[0] === "falta" || celda[0] === "no_publicado") && d.como && <p className="sd-dato-detalle">Cómo conseguirlo: {d.como}</p>}
                </li>
              );
            })}
          </ul>
        </div>
      ))}
      {p.alertas.length > 0 && (
        <div className="sd-ficha-tema">
          <h3>Alertas ({p.alertas.length})</h3>
          <ul>{p.alertas.slice(0, 12).map((a, i) => (
            <li key={i} className="sd-alerta-item"><strong>{a.capa ?? a.dato}</strong>{a.nombre ? `: ${a.nombre}` : ""}. {a.detalle}</li>
          ))}</ul>
          {p.alertas.length > 12 && <p className="sd-nota">Y {p.alertas.length - 12} más en la tabla de alertas.</p>}
        </div>
      )}
    </section>
  );
}

function Matriz(p: { m: Medicion; filas: [string, Comuna][]; tema: "claro" | "oscuro"; sel: string; vista: Vista; donde: string; onSel: (cut: string) => void; onVista: (v: Vista) => void }) {
  const estados = new Map(p.m.estados.map((e) => [e.id, e]));
  const [todas, setTodas] = useState(false);
  const filas = todas ? p.filas : p.filas.slice(0, 60);
  return (
    <section className="sd-seccion">
      <div className="sd-seccion-cabeza">
        <h2>Comuna por dato · {p.donde}</h2>
        <p className="sd-nota">{p.filas.length} comunas, de la que menos sabemos a la que más. Toca una fila para ver su ficha y una columna para pintar el mapa con ese dato.</p>
      </div>
      <div className="sd-matriz-caja">
        <table className="sd-matriz">
          <thead>
            <tr>
              <th scope="col" className="sd-matriz-comuna">Comuna</th>
              <th scope="col" className="num">Sabemos</th>
              {p.m.datos.map((d) => (
                <th key={d.id} scope="col" className={`sd-matriz-dato${p.vista === d.id ? " activo" : ""}`}>
                  <button type="button" onClick={() => p.onVista(d.id)} title={`${d.nombre} (${d.tema}) · ${d.fuente}`}><span>{d.nombre}</span></button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filas.map(([cut, c]) => (
              <tr key={cut} className={cut === p.sel ? "elegida" : ""} onClick={() => p.onSel(cut)}>
                <th scope="row" className="sd-matriz-comuna"><button type="button" onClick={() => p.onSel(cut)}>{c.comuna}</button></th>
                <td className="num">{c.sabemos} %</td>
                {p.m.datos.map((d) => {
                  const celda = c.celdas[d.id];
                  const e = celda && estados.get(celda[0]);
                  return (
                    <td key={d.id} className="sd-celda" title={`${c.comuna} · ${d.nombre}: ${e?.etiqueta ?? "—"}${celda?.[1] != null ? ` (${n(celda[1])})` : ""}. ${celda ? detalle(d, celda) : ""}`}>
                      {celda && <span className="sd-cuadro" style={{ background: MUESTRA[p.tema][celda[0]] }}><span className="sd-sr">{e?.etiqueta}</span></span>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {p.filas.length > 60 && (
        <button type="button" className="boton-secundario sd-mas" onClick={() => setTodas(!todas)}>
          {todas ? "Mostrar menos" : `Mostrar las ${p.filas.length} comunas`}
        </button>
      )}
    </section>
  );
}

const TIPO_ALERTA: Record<string, string> = {
  contradiccion: "Fuentes que se contradicen", otra_region: "Cae en otra región", lejos: "Lejos de su comuna",
  coordenada_imposible: "Coordenada imposible",
};

function Alertas({ alertas, datos }: { alertas: Alerta[]; datos: Map<string, Dato> }) {
  const [tipo, setTipo] = useState("");
  const [todas, setTodas] = useState(false);
  const cuenta = new Map<string, number>();
  for (const a of alertas) cuenta.set(a.tipo, (cuenta.get(a.tipo) ?? 0) + 1);
  const filtradas = alertas.filter((a) => !tipo || a.tipo === tipo);
  const filas = todas ? filtradas : filtradas.slice(0, 40);
  return (
    <section className="sd-seccion">
      <div className="sd-seccion-cabeza">
        <h2>Alertas ({n(alertas.length)})</h2>
        <p className="sd-nota">
          No hay reglas como «en el norte no hay salmoneras»: se compara cada registro con coordenadas con el polígono
          oficial de su comuna, y cada fuente con otra que mida lo mismo. Lo que no cuadra queda aquí para revisarlo a mano.
        </p>
      </div>
      <div className="sd-chips" role="group" aria-label="Tipo de alerta">
        <button type="button" className={`met-chip${!tipo ? " activo" : ""}`} onClick={() => setTipo("")}>Todas <small>{alertas.length}</small></button>
        {[...cuenta].map(([t, c]) => (
          <button key={t} type="button" className={`met-chip${tipo === t ? " activo" : ""}`} onClick={() => setTipo(t)}>{TIPO_ALERTA[t] ?? t} <small>{c}</small></button>
        ))}
      </div>
      {filtradas.length === 0 ? <p className="sd-nota">Sin alertas con estos filtros.</p> : (
        <div className="sd-tabla-caja">
          <table className="met-tabla">
            <thead><tr><th>Comuna</th><th>Dato</th><th>Tipo</th><th>Registro</th><th>Qué pasa</th></tr></thead>
            <tbody>{filas.map((a, i) => (
              <tr key={i}>
                <td>{a.comuna}</td>
                <td>{datos.get(a.dato)?.nombre ?? a.dato}</td>
                <td>{TIPO_ALERTA[a.tipo] ?? a.tipo}</td>
                <td>{a.nombre ?? "—"}{a.lat != null && a.lon != null && (
                  <> <a href={`https://www.openstreetmap.org/?mlat=${a.lat}&mlon=${a.lon}#map=12/${a.lat}/${a.lon}`} target="_blank" rel="noreferrer">ver punto</a></>
                )}</td>
                <td>{a.detalle}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {filtradas.length > 40 && (
        <button type="button" className="boton-secundario sd-mas" onClick={() => setTodas(!todas)}>{todas ? "Mostrar menos" : `Mostrar las ${filtradas.length}`}</button>
      )}
    </section>
  );
}

function Catalogo({ datos, resumen, tema, onVista }: { datos: Dato[]; resumen: Medicion; tema: "claro" | "oscuro"; onVista: (v: Vista) => void }) {
  const ACCESO: Record<string, string> = { abierto: "En línea, abierto", con_traba: "En línea con traba", no_en_linea: "No está en línea" };
  return (
    <section className="sd-seccion">
      <div className="sd-seccion-cabeza">
        <h2>Catálogo de datos</h2>
        <p className="sd-nota">Cada dato, de dónde sale, cómo se accede y en cuántas comunas está en cada estado.</p>
      </div>
      <div className="sd-tabla-caja">
        <table className="met-tabla">
          <thead><tr><th>Dato</th><th>Tema</th><th>Fuente</th><th>Acceso</th><th>Estado en las comunas</th></tr></thead>
          <tbody>{datos.map((d) => {
            const fila = resumen.estados.map((e) => ({ e, x: Object.values(resumen.comunas).filter((c) => c.celdas[d.id]?.[0] === e.id).length }));
            const total = fila.reduce((a, b) => a + b.x, 0);
            return (
              <tr key={d.id}>
                <td><button type="button" className="sd-enlace" onClick={() => { onVista(d.id); window.scrollTo({ top: 0, behavior: "smooth" }); }}>{d.nombre}</button></td>
                <td>{d.tema}</td><td>{d.fuente}</td><td>{ACCESO[d.acceso] ?? d.acceso}</td>
                <td>
                  <span className="sd-barra" role="img" aria-label={fila.map((f) => `${f.e.etiqueta}: ${f.x}`).join(", ")}>
                    {fila.filter((f) => f.x).map((f) => (
                      <span key={f.e.id} style={{ flexGrow: f.x, background: MUESTRA[tema][f.e.id] }} title={`${f.e.etiqueta}: ${f.x} de ${total}`} />
                    ))}
                  </span>
                </td>
              </tr>
            );
          })}</tbody>
        </table>
      </div>
    </section>
  );
}

function Evolucion({ historial, estados, tema }: { historial: Historial[]; estados: InfoEstado[]; tema: "claro" | "oscuro" }) {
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
