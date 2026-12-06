// /metricas: métricas de todo lo que «Lo que viene» tiene listo (hif/zona/metricas.py), más los trámites de esta
// persona, que se cuentan aquí mismo con lo guardado en el navegador (nunca van al servidor).

import { useEffect, useMemo, useState, type ReactNode } from "react";
import { fechaLarga, habilesHasta, leerTramites, type Tramite } from "../actuar";
import "./metricas.css";

const API = `${import.meta.env.BASE_URL}api`;

// ---------- tipos (espejo de hif/zona/metricas.py) ----------

interface Lente {
  slug: string; comuna: string; grupo: string; generado: string; poblacion: number;
  seia_proyectos: number; seia_aprobados: number; seia_por_estado: Record<string, number>; en_calificacion: number;
  sma_unidades: number; sancionatorios: number; sancionatorios_en_curso: number; fiscalizaciones: number;
  multa_uta: number; acciones_abiertas: number; fuentes: number; registros: number;
}
interface Fuente { id: string; nombre: string; lentes: number; registros: number; leido: string }
interface Canal {
  id: string; organismo: string; modo: string; plazo_dias: number | null; plazo: string; fundamento: string;
  escalar: string; escalar_dias: number | null; colectivo: boolean; en_linea: boolean; verificado: string;
}
interface Datos {
  generado: string; grupos: string[]; lentes: Lente[]; fuentes: Fuente[]; canales: Canal[];
  vecinos: { total: number; ejemplos: number; por_lente: Record<string, number>; por_tema: Record<string, number> };
  comunas_con_indice: number; indice_fuentes: number;
}

// ---------- formato ----------

const entero = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 0 });
const compacto = new Intl.NumberFormat("es-CL", { notation: "compact", maximumFractionDigits: 1 });
const n = (x: number) => entero.format(x);
const corto = (x: number) => (x < 10000 ? entero.format(x) : compacto.format(x));
const suma = (filas: Lente[], k: keyof Lente) => filas.reduce((t, f) => t + (f[k] as number), 0);
/** «SEIA · buscador de proyectos (https://…)» ▶ «SEIA · buscador de proyectos». */
const sinUrl = (t: string) => t.replace(/\s*\(https?:[^)]*\)/g, "").replace(/\s*\([^)]*https?:[^)]*\)/g, "");

// ---------- la página ----------

export function Metricas() {
  const [datos, setDatos] = useState<Datos>();
  const [error, setError] = useState("");
  const [grupo, setGrupo] = useState("");

  useEffect(() => {
    document.title = "Métricas · Lo que viene";
    fetch(`${API}/metricas`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`La API respondió ${r.status}`))))
      .then(setDatos)
      .catch((e: Error) => setError(e.message));
  }, []);

  const filas = useMemo(() => (datos?.lentes ?? []).filter((l) => !grupo || l.grupo === grupo), [datos, grupo]);
  const inicio = import.meta.env.BASE_URL;

  return (
    <div className="met">
      <header className="met-cabeza">
        <div>
          <p className="antetitulo">Lo que viene · métricas</p>
          <h1>Lo que está listo para consultar y actuar</h1>
          <p className="met-nota">
            Calculado con los datos oficiales precargados, sin red.
            {datos && ` Actualizado el ${fechaLarga(datos.generado.slice(0, 10))} a las ${datos.generado.slice(11, 16)}.`}
          </p>
        </div>
        <a className="boton-secundario" href={inicio}>← Volver al globo</a>
      </header>

      {error && <p className="aviso aviso-error">No pudimos leer las métricas: {error}</p>}
      {!datos && !error && <p className="met-nota">Calculando…</p>}

      {datos && (
        <>
          <div className="met-filtros" role="group" aria-label="Filtrar por grupo de comunas">
            {["", ...datos.grupos].map((g) => {
              const cuantas = g ? datos.lentes.filter((l) => l.grupo === g).length : datos.lentes.length;
              return (
                <button key={g || "todas"} type="button" className={`met-chip${grupo === g ? " activo" : ""}`}
                        aria-pressed={grupo === g} onClick={() => setGrupo(g)}>
                  {g || "Todas"} <small>{cuantas}</small>
                </button>
              );
            })}
          </div>

          <Seccion titulo="Cobertura" nota="Lo que alguien puede preguntar hoy sin esperar una investigación nueva.">
            <div className="met-tiles">
              <Tile etiqueta="Comunas precargadas" valor={n(filas.length)} detalle={`de ${datos.lentes.length} en total`} />
              <Tile etiqueta="Personas que viven ahí" valor={corto(suma(filas, "poblacion"))} detalle="Censo 2024" />
              <Tile etiqueta="Registros oficiales leídos" valor={corto(suma(filas, "registros"))}
                    detalle={`${datos.fuentes.length} fuentes distintas`} />
              <Tile etiqueta="Comunas en el índice nacional" valor={n(datos.comunas_con_indice)}
                    detalle={`con ${datos.indice_fuentes} bases nacionales`} />
            </div>
          </Seccion>

          <Seccion titulo="Dónde se puede actuar hoy"
                   nota="Proyectos en calificación ambiental (se puede opinar en el SEIA) y procesos sancionatorios en curso en la SMA (se puede denunciar si siguen incumpliendo). Son las acciones que «Toma acción» arma con carta y plazo.">
            <div className="met-tiles">
              <Tile etiqueta="Acciones abiertas" valor={n(suma(filas, "acciones_abiertas"))} destacado
                    detalle={`en ${filas.filter((l) => l.acciones_abiertas > 0).length} comunas`} />
              <Tile etiqueta="Proyectos en calificación" valor={n(suma(filas, "en_calificacion"))} detalle="opinar en el SEIA" />
              <Tile etiqueta="Sancionatorios en curso" valor={n(suma(filas, "sancionatorios_en_curso"))} detalle="denunciar a la SMA" />
              <Tile etiqueta="Canales con plazo legal" valor={`${datos.canales.filter((c) => c.plazo_dias).length} de ${datos.canales.length}`}
                    detalle="se calcula el día en que vence" />
            </div>
            <Barras titulo="Acciones abiertas por comuna" unidad="acciones"
                    filas={filas.map((l) => ({
                      id: l.slug, etiqueta: l.comuna, valor: l.acciones_abiertas,
                      detalle: [`${n(l.en_calificacion)} proyectos en calificación`, `${n(l.sancionatorios_en_curso)} sancionatorios en curso`, l.grupo],
                    }))} />
          </Seccion>

          <Seccion titulo="Proyectos y fiscalización" nota="Lo que muestra el historial de cada comuna en el SEIA y la SMA.">
            <div className="met-tiles">
              <Tile etiqueta="Proyectos en el SEIA" valor={corto(suma(filas, "seia_proyectos"))}
                    detalle={`${corto(suma(filas, "seia_aprobados"))} aprobados`} />
              <Tile etiqueta="Unidades fiscalizables SMA" valor={corto(suma(filas, "sma_unidades"))}
                    detalle={`${corto(suma(filas, "fiscalizaciones"))} fiscalizaciones`} />
              <Tile etiqueta="Procesos sancionatorios" valor={corto(suma(filas, "sancionatorios"))} detalle="SMA, todos los estados" />
              <Tile etiqueta="Multas de la SMA" valor={`${corto(suma(filas, "multa_uta"))} UTA`} detalle="suma de lo cursado" />
            </div>
            <div className="met-dos">
              <Barras titulo="Multas de la SMA por comuna" unidad="UTA"
                      filas={filas.map((l) => ({
                        id: l.slug, etiqueta: l.comuna, valor: l.multa_uta,
                        detalle: [`${n(l.sancionatorios)} procesos sancionatorios`, `${n(l.sma_unidades)} unidades fiscalizables`],
                      }))} />
              <Barras titulo="Proyectos del SEIA por estado" unidad="proyectos" todas
                      filas={Object.entries(filas.reduce<Record<string, number>>((t, l) => {
                        for (const [k, v] of Object.entries(l.seia_por_estado)) t[k] = (t[k] ?? 0) + v;
                        return t;
                      }, {})).map(([k, v]) => ({ id: k, etiqueta: k, valor: v, detalle: [] }))} />
            </div>
          </Seccion>

          <Seccion titulo="Fuentes oficiales" nota="Cada fuente, en cuántas comunas está precargada y cuántos registros se leyeron (todas las comunas).">
            <TablaFuentes fuentes={datos.fuentes} total={datos.lentes.length} />
          </Seccion>

          <Seccion titulo="Toma acción" nota="Los canales a los que llevan los pasos: ante quién, en qué plazo y a quién reclamar si no responden.">
            <TusTramites />
            <TablaCanales canales={datos.canales} />
          </Seccion>

          <Seccion titulo="Vecinos" nota="Reportes anónimos dejados en el mapa (no verificados). Se cuentan sin su texto ni su ubicación.">
            <div className="met-tiles">
              <Tile etiqueta="Reportes en el mapa" valor={n(datos.vecinos.total)}
                    detalle={datos.vecinos.ejemplos ? `${n(datos.vecinos.ejemplos)} son de ejemplo` : "todavía sin reportes"} />
              {Object.entries(datos.vecinos.por_tema).slice(0, 3).map(([tema, cuantos]) => (
                <Tile key={tema} etiqueta={tema} valor={n(cuantos)} detalle="reportes" />
              ))}
            </div>
          </Seccion>

          <Seccion titulo="Todas las comunas" nota="La tabla con cada número de los gráficos. Toca un encabezado para ordenar.">
            <TablaComunas filas={filas} />
          </Seccion>
        </>
      )}
    </div>
  );
}

// ---------- piezas ----------

function Seccion({ titulo, nota, children }: { titulo: string; nota: string; children: ReactNode }) {
  return (
    <section className="met-seccion">
      <h2>{titulo}</h2>
      <p className="met-nota">{nota}</p>
      {children}
    </section>
  );
}

function Tile({ etiqueta, valor, detalle, destacado }: { etiqueta: string; valor: string; detalle?: string; destacado?: boolean }) {
  return (
    <div className={`met-tile${destacado ? " destacado" : ""}`}>
      <span className="met-tile-etiqueta">{etiqueta}</span>
      <strong className="met-tile-valor">{valor}</strong>
      {detalle && <span className="met-tile-detalle">{detalle}</span>}
    </div>
  );
}

interface Fila { id: string; etiqueta: string; valor: number; detalle: string[] }

/** Barras horizontales de una sola serie (un color), de mayor a menor, con el valor en la punta y el detalle al
 *  pasar el mouse o con el teclado. */
function Barras({ titulo, unidad, filas, todas: siempreTodas }: { titulo: string; unidad: string; filas: Fila[]; todas?: boolean }) {
  const [todas, setTodas] = useState(false);
  const [tip, setTip] = useState<{ x: number; y: number; f: Fila }>();
  const orden = [...filas].filter((f) => f.valor > 0).sort((a, b) => b.valor - a.valor);
  const visibles = siempreTodas || todas ? orden : orden.slice(0, 12);
  const max = Math.max(1, ...orden.map((f) => f.valor));
  const mostrar = (f: Fila, e: { clientX: number; clientY: number }) => setTip({ x: e.clientX, y: e.clientY, f });
  return (
    <figure className="met-barras">
      <figcaption>{titulo} <small>({unidad})</small></figcaption>
      {orden.length === 0 && <p className="met-nota">Sin datos en este grupo.</p>}
      <ul onMouseLeave={() => setTip(undefined)}>
        {visibles.map((f) => (
          <li key={f.id} tabIndex={0} aria-label={`${f.etiqueta}: ${n(f.valor)} ${unidad}. ${f.detalle.join(". ")}`}
              onMouseMove={(e) => mostrar(f, e)}
              onFocus={(e) => { const r = e.currentTarget.getBoundingClientRect(); setTip({ x: r.left + r.width / 2, y: r.top, f }); }}
              onBlur={() => setTip(undefined)}>
            <span className="met-barra-nombre">{f.etiqueta}</span>
            <span className="met-barra-pista">
              <span className="met-barra" style={{ width: `${(f.valor / max) * 100}%` }} />
              <span className="met-barra-valor">{corto(f.valor)}</span>
            </span>
          </li>
        ))}
      </ul>
      {!siempreTodas && orden.length > 12 && (
        <button type="button" className="enlace" onClick={() => setTodas(!todas)}>
          {todas ? "Ver solo las 12 primeras" : `Ver las ${orden.length}`}
        </button>
      )}
      {tip && (
        <div className="met-tip" role="tooltip" style={{ left: tip.x, top: tip.y }}>
          <strong>{tip.f.etiqueta}</strong>
          <span>{n(tip.f.valor)} {unidad}</span>
          {tip.f.detalle.map((d) => <small key={d}>{d}</small>)}
        </div>
      )}
    </figure>
  );
}

function TablaFuentes({ fuentes, total }: { fuentes: Fuente[]; total: number }) {
  return (
    <div className="met-tabla-caja">
      <table className="met-tabla">
        <thead><tr><th>Fuente</th><th>Comunas</th><th className="num">Registros</th><th>Leída</th></tr></thead>
        <tbody>
          {fuentes.map((f) => (
            <tr key={f.id}>
              <td>{sinUrl(f.nombre)}</td>
              <td>
                <span className="met-cobertura" title={`${f.lentes} de ${total} comunas`}>
                  <span className="met-cobertura-pista"><span style={{ width: `${(f.lentes / total) * 100}%` }} /></span>
                  {f.lentes} de {total}
                </span>
              </td>
              <td className="num">{n(f.registros)}</td>
              <td>{f.leido ? fechaLarga(f.leido) : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TablaCanales({ canales }: { canales: Canal[] }) {
  return (
    <div className="met-tabla-caja">
      <table className="met-tabla">
        <thead><tr><th>Ante quién</th><th>Qué se hace</th><th>Plazo para responder</th><th>Si no responden</th></tr></thead>
        <tbody>
          {[...canales].sort((a, b) => (a.plazo_dias ?? 999) - (b.plazo_dias ?? 999)).map((c) => (
            <tr key={c.id}>
              <td>{c.organismo}{c.colectivo && <small className="sello sello-neutro met-sello">mejor en grupo</small>}</td>
              <td>{c.modo}</td>
              <td>{c.plazo_dias ? <><strong>{c.plazo_dias} días hábiles</strong>{c.fundamento && <small> · {c.fundamento}</small>}</> : <span className="met-tenue">sin plazo legal fijo</span>}</td>
              <td>{c.escalar ? <>{c.escalar}{c.escalar_dias ? <small> · {c.escalar_dias} días</small> : null}</> : <span className="met-tenue">—</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

type Orden = { k: keyof Lente; desc: boolean };
const COLUMNAS: { k: keyof Lente; t: string; num?: boolean }[] = [
  { k: "comuna", t: "Comuna" }, { k: "grupo", t: "Grupo" }, { k: "poblacion", t: "Población", num: true },
  { k: "acciones_abiertas", t: "Acciones abiertas", num: true }, { k: "en_calificacion", t: "En calificación", num: true },
  { k: "sancionatorios_en_curso", t: "Sancionatorios en curso", num: true }, { k: "seia_proyectos", t: "Proyectos SEIA", num: true },
  { k: "sma_unidades", t: "Unidades SMA", num: true }, { k: "multa_uta", t: "Multas (UTA)", num: true },
  { k: "registros", t: "Registros", num: true },
];

function TablaComunas({ filas }: { filas: Lente[] }) {
  const [orden, setOrden] = useState<Orden>({ k: "acciones_abiertas", desc: true });
  const lista = [...filas].sort((a, b) => {
    const x = a[orden.k], y = b[orden.k];
    const c = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "es");
    return orden.desc ? -c : c;
  });
  return (
    <div className="met-tabla-caja">
      <table className="met-tabla">
        <thead>
          <tr>
            {COLUMNAS.map((c) => (
              <th key={c.k} className={c.num ? "num" : ""}
                  aria-sort={orden.k === c.k ? (orden.desc ? "descending" : "ascending") : "none"}>
                <button type="button" onClick={() => setOrden({ k: c.k, desc: orden.k === c.k ? !orden.desc : !!c.num })}>
                  {c.t}{orden.k === c.k ? (orden.desc ? " ↓" : " ↑") : ""}
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {lista.map((l) => (
            <tr key={l.slug}>
              {COLUMNAS.map((c) => (
                <td key={c.k} className={c.num ? "num" : ""}>
                  {c.num ? n(l[c.k] as number) : String(l[c.k])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ---------- los trámites de esta persona (solo en este navegador) ----------

function estado(t: Tramite): "respondido" | "vencido" | "pronto" | "en_plazo" | "sin_plazo" {
  if (t.respondido) return "respondido";
  if (!t.vence) return "sin_plazo";
  const faltan = habilesHasta(t.vence);
  return faltan < 0 ? "vencido" : faltan <= 2 ? "pronto" : "en_plazo";
}

const ESTADOS = [
  { k: "en_plazo", t: "En plazo", icono: "◷", clase: "neutro" },
  { k: "pronto", t: "Vencen en 2 días hábiles o menos", icono: "!", clase: "aviso" },
  { k: "vencido", t: "Vencidos: se puede reclamar", icono: "✕", clase: "serio" },
  { k: "respondido", t: "Respondidos", icono: "✓", clase: "bien" },
  { k: "sin_plazo", t: "Sin plazo legal fijo", icono: "–", clase: "neutro" },
] as const;

function TusTramites() {
  const [lista, setLista] = useState<Tramite[]>(leerTramites);
  useEffect(() => {
    const leer = () => setLista(leerTramites());
    window.addEventListener("storage", leer);
    return () => window.removeEventListener("storage", leer);
  }, []);
  const cuenta = lista.reduce<Record<string, number>>((t, x) => ({ ...t, [estado(x)]: (t[estado(x)] ?? 0) + 1 }), {});
  return (
    <div className="met-tramites">
      <p className="met-tramites-titulo">
        <strong>Tus trámites</strong> <small>· se cuentan solo en este navegador; no los conocemos</small>
      </p>
      {lista.length === 0 ? (
        <p className="met-nota">Todavía no anotas ninguno. En «Toma acción», cuando envíes una carta, toca «Sí, anótalo».</p>
      ) : (
        <ul className="met-estados">
          <li className="met-estado"><strong>{n(lista.length)}</strong><span>Anotados</span></li>
          {ESTADOS.filter((e) => cuenta[e.k]).map((e) => (
            <li key={e.k} className={`met-estado met-estado-${e.clase}`}>
              <strong><span aria-hidden="true">{e.icono}</span> {n(cuenta[e.k])}</strong><span>{e.t}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
