// /consultas: la bitácora de consultas (hif/consultas.py, docs/CONSULTAS.md). Qué pregunta la gente, qué no sabemos
// responder, qué fuente falla y qué opinan; y cada consulta con su trazabilidad completa. Solo para el equipo: la API
// la sirve desde el computador del servidor o con la llave CONSULTAS_TOKEN.

import { useCallback, useEffect, useState, type ReactNode } from "react";
import "./consultas.css";

const API = `${import.meta.env.BASE_URL}api`;
const CLAVE_LLAVE = "lqv:consultas-llave";

// ---------- tipos (espejo de hif/consultas.py) ----------

interface Fila {
  id: string; inicio: string; estado: string; canal: string; origen: string; pregunta: string; lugar_pedido: string;
  comuna: string; tipo: string; perfil: string; lente: string; respuesta: string; con_respuesta: number;
  segundos: number | null; fuentes_ok: number; fuentes_error: number; sesion: string; visitante: string;
}
interface Grupo { pregunta: string; huella: string; veces: number; personas: number; respondidas: number; comunas: string[]; ultima: string; ultima_id: string }
interface Conteo { valor: string; veces: number }
interface FuenteResumen { fuente: string; nombre: string; veces: number; ok: number; sin_dato: number; error: number; ms_promedio: number; tasa_error: number }
interface Resumen {
  totales: { consultas: number; personas: number; sesiones: number; preguntas_distintas: number; respondidas: number;
             tasa_respuesta: number | null; segundos_mediana: number | null; segundos_p90: number | null;
             tokens_entrada: number; tokens_salida: number; solicitudes: number; errores_servidor: number };
  por_dia: { dia: string; consultas: number }[]; por_estado: Conteo[]; por_tipo: Conteo[]; por_canal: Conteo[];
  por_origen: Conteo[]; por_comuna: Conteo[]; frecuentes: Grupo[]; sin_respuesta: Grupo[]; fuentes: FuenteResumen[];
  valoraciones: { total: number; utiles: number; no_utiles: number; comentarios: { cuando: string; util: number; comentario: string; consulta: string; pregunta: string }[] };
  rutas: { ruta: string; veces: number; ms_mediana: number | null; ms_p90: number | null }[];
  estados: Record<string, string>;
  almacen: { megas?: number; consultas: number; solicitudes: number; primera?: string; retencion_dias?: { consultas: number; solicitudes: number } };
}
interface Detalle extends Fila {
  fin: string; solicitud: string; version: string; huella: string; perfil_pedido: string; lente_pedida: string;
  horizonte: string; motivo: string; lugar: string; region: string; alcance: string; lat: number | null; lon: number | null;
  precarga: string; modelo: string; puntos: number; citas_descartadas: number; no_sabemos: string[]; aclaracion: string;
  error: string; datos: number; hechos: number; descartados: number; proyectos: number; fuentes_sin_dato: number;
  tokens_entrada: number; tokens_salida: number; busquedas: number; llamadas: string[]; eventos: number;
  fuentes: { fuente: string; nombre: string; estado: string; ms: number; detalle: string }[];
  valoraciones: { cuando: string; util: number; comentario: string }[];
  request?: { ruta: string; metodo: string; estado: number; ms: number; bytes: number; agente: string } | null;
  misma_pregunta: number; traza?: Record<string, unknown>[];
}

// ---------- formato ----------

const entero = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 0 });
const n = (x: number | null | undefined) => (x === null || x === undefined ? "—" : entero.format(x));
const hora = (iso: string) => (iso ? new Date(iso).toLocaleString("es-CL", { dateStyle: "short", timeStyle: "short" }) : "—");
const seg = (x: number | null | undefined) => (x === null || x === undefined ? "—" : `${x.toLocaleString("es-CL", { maximumFractionDigits: 1 })} s`);
const ESTADO_CLASE: Record<string, string> = { respondida: "bueno", sin_respuesta: "aviso", aclaracion: "aviso", fuera_de_alcance: "neutro", error: "serio", cortada: "neutro", en_curso: "neutro" };
const ESTADO_TEXTO: Record<string, string> = { respondida: "Respondida", sin_respuesta: "Sin respuesta", aclaracion: "Pidió un dato", fuera_de_alcance: "Fuera de alcance", error: "Error", cortada: "Cortada", en_curso: "En curso" };

function useApi() {
  const [llave, setLlave] = useState(() => sessionStorage.getItem(CLAVE_LLAVE) ?? "");
  const pedir = useCallback(async <T,>(ruta: string): Promise<T> => {
    const r = await fetch(`${API}${ruta}`, { headers: llave ? { Authorization: `Bearer ${llave}` } : {} });
    if (r.status === 403) throw new Error("sin-permiso");
    if (!r.ok) throw new Error(`La API respondió ${r.status}`);
    return r.json();
  }, [llave]);
  const guardar = (x: string) => { sessionStorage.setItem(CLAVE_LLAVE, x); setLlave(x); };
  return { pedir, llave, guardar };
}

export function Consultas() {
  const { pedir, llave, guardar } = useApi();
  const [resumen, setResumen] = useState<Resumen>();
  const [filas, setFilas] = useState<Fila[]>([]);
  const [siguiente, setSiguiente] = useState("");
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(false);
  const [q, setQ] = useState("");
  const [filtros, setFiltros] = useState({ estado: "", canal: "", comuna: "", valorada: "", huella: "" });
  const [dias, setDias] = useState(30);
  const [abierta, setAbierta] = useState<Detalle | null>(null);
  const [llaveNueva, setLlaveNueva] = useState("");

  const parametros = useCallback((extra: Record<string, string> = {}) => {
    const p = new URLSearchParams();
    if (q.trim()) p.set("q", q.trim());
    for (const [k, v] of Object.entries({ ...filtros, ...extra })) if (v) p.set(k, v);
    return p;
  }, [q, filtros]);

  const cargar = useCallback(async (mas = false) => {
    setCargando(true);
    setError("");
    try {
      const p = parametros(mas && siguiente ? { antes: siguiente } : {});
      p.set("limite", "50");
      const [lista, res] = await Promise.all([
        pedir<{ consultas: Fila[]; siguiente: string }>(`/consultas?${p}`),
        mas ? Promise.resolve(undefined) : pedir<Resumen>(`/consultas/resumen?dias=${dias}`),
      ]);
      setFilas((xs) => (mas ? [...xs, ...lista.consultas] : lista.consultas));
      setSiguiente(lista.siguiente);
      if (res) setResumen(res);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setCargando(false);
    }
  }, [pedir, parametros, siguiente, dias]);

  useEffect(() => { void cargar(); }, [filtros, dias, llave]); // eslint-disable-line react-hooks/exhaustive-deps

  const abrir = async (id: string) => {
    try { setAbierta(await pedir<Detalle>(`/consultas/${encodeURIComponent(id)}?traza=1`)); } catch (e) { setError((e as Error).message); }
  };
  const filtrar = (k: keyof typeof filtros, v: string) => setFiltros((f) => ({ ...f, [k]: f[k] === v ? "" : v }));

  if (error === "sin-permiso") {
    return (
      <main className="bitacora bitacora-llave">
        <h1>Bitácora de consultas</h1>
        <p>Las preguntas pueden decir dónde vive alguien: se leen solo desde el computador del servidor o con la llave
          del equipo (<code>CONSULTAS_TOKEN</code>).</p>
        <form onSubmit={(e) => { e.preventDefault(); guardar(llaveNueva.trim()); }}>
          <input type="password" value={llaveNueva} onChange={(e) => setLlaveNueva(e.target.value)} placeholder="Llave" aria-label="Llave" />
          <button type="submit" className="boton-secundario">Entrar</button>
        </form>
      </main>
    );
  }

  const t = resumen?.totales;
  const descargar = (formato: "csv" | "jsonl") => {
    const p = parametros({ formato });
    void fetch(`${API}/consultas/exportar?${p}`, { headers: llave ? { Authorization: `Bearer ${llave}` } : {} })
      .then((r) => r.blob()).then((b) => {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(b);
        a.download = `consultas.${formato}`;
        a.click();
        URL.revokeObjectURL(a.href);
      });
  };

  return (
    <main className="bitacora">
      <header className="bitacora-cabeza">
        <div>
          <p className="antetitulo">Barrioscopio · equipo</p>
          <h1>Bitácora de consultas</h1>
          <p className="nota">Cada pregunta queda con lo que entendió el sistema, las fuentes que usó, lo que respondió
            y si le sirvió a quien preguntó. Sin RUT, correos, teléfonos ni nombres; quien pregunta es un seudónimo.</p>
        </div>
        <label className="bitacora-dias">Últimos
          <select value={dias} onChange={(e) => setDias(Number(e.target.value))}>
            {[1, 7, 30, 90, 365].map((d) => <option key={d} value={d}>{d === 1 ? "1 día" : `${d} días`}</option>)}
          </select>
        </label>
      </header>

      {error && <p className="aviso aviso-error">{error}</p>}

      {t && (
        <section className="bitacora-cifras" aria-label="Totales">
          <Cifra valor={n(t.consultas)} texto="consultas" />
          <Cifra valor={n(t.personas)} texto="personas distintas" />
          <Cifra valor={n(t.preguntas_distintas)} texto="preguntas distintas" />
          <Cifra valor={t.tasa_respuesta === null ? "—" : `${Math.round(t.tasa_respuesta * 100)} %`} texto="respondidas con citas" />
          <Cifra valor={seg(t.segundos_mediana)} texto={`demora típica · p90 ${seg(t.segundos_p90)}`} />
          <Cifra valor={`${n(resumen.valoraciones.utiles)} / ${n(resumen.valoraciones.no_utiles)}`} texto="les sirvió / no les sirvió" />
          <Cifra valor={n(t.solicitudes)} texto={`requests · ${n(t.errores_servidor)} con error`} />
        </section>
      )}

      {resumen && (
        <div className="bitacora-paneles">
          <Panel titulo="Lo que más preguntan">
            <ListaGrupos grupos={resumen.frecuentes} onFiltrar={(h) => filtrar("huella", h)} />
          </Panel>
          <Panel titulo="Sin respuesta todavía" nota="Lo que la gente pregunta y el sistema aún no sabe responder: lo próximo que hay que construir.">
            <ListaGrupos grupos={resumen.sin_respuesta} onFiltrar={(h) => filtrar("huella", h)} vacio="Todas las preguntas se respondieron alguna vez." />
          </Panel>
          <Panel titulo="Fuentes que fallan">
            <table className="bitacora-tabla"><thead><tr><th>Fuente</th><th>Veces</th><th>Error</th><th>ms</th></tr></thead>
              <tbody>{resumen.fuentes.slice(0, 8).map((f) => (
                <tr key={f.fuente}><td>{f.nombre || f.fuente}</td><td>{n(f.veces)}</td>
                  <td className={f.tasa_error > 0.2 ? "malo" : ""}>{Math.round(f.tasa_error * 100)} %</td><td>{n(f.ms_promedio)}</td></tr>
              ))}</tbody></table>
          </Panel>
          <Panel titulo="Lo que opinan">
            {resumen.valoraciones.comentarios.length ? (
              <ul className="bitacora-comentarios">{resumen.valoraciones.comentarios.map((c) => (
                <li key={c.cuando + c.consulta}><button type="button" className="enlace" onClick={() => void abrir(c.consulta)}>
                  {c.util ? "👍" : "👎"} «{c.comentario}»</button><small>{c.pregunta}</small></li>
              ))}</ul>
            ) : <p className="nota">Todavía nadie dejó un comentario.</p>}
          </Panel>
          <Panel titulo="Por dónde llegan">
            <Barras filas={[...resumen.por_canal, ...resumen.por_origen.filter((x) => x.valor !== "(sin dato)").map((x) => ({ ...x, valor: `· ${x.valor}` }))]} />
          </Panel>
          <Panel titulo="Comunas">
            <Barras filas={resumen.por_comuna.slice(0, 10)} onElegir={(v) => filtrar("comuna", v)} />
          </Panel>
        </div>
      )}

      <section className="bitacora-lista">
        <form className="bitacora-buscar" onSubmit={(e) => { e.preventDefault(); void cargar(); }}>
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar en preguntas, lugares y respuestas…" aria-label="Buscar" />
          <button type="submit" className="boton-secundario" disabled={cargando}>Buscar</button>
          <button type="button" className="enlace" onClick={() => descargar("csv")}>CSV</button>
          <button type="button" className="enlace" onClick={() => descargar("jsonl")}>JSON Lines</button>
        </form>
        <div className="bitacora-filtros">
          {Object.keys(ESTADO_TEXTO).map((e) => (
            <button key={e} type="button" className={filtros.estado === e ? "chip activo" : "chip"} onClick={() => filtrar("estado", e)}>{ESTADO_TEXTO[e]}</button>
          ))}
          <button type="button" className={filtros.valorada === "no_util" ? "chip activo" : "chip"} onClick={() => filtrar("valorada", "no_util")}>No les sirvió</button>
          {(["web", "api_v1", "mcp"] as const).map((c) => (
            <button key={c} type="button" className={filtros.canal === c ? "chip activo" : "chip"} onClick={() => filtrar("canal", c)}>{c}</button>
          ))}
          {filtros.comuna && <button type="button" className="chip activo" onClick={() => filtrar("comuna", filtros.comuna)}>{filtros.comuna} ×</button>}
          {filtros.huella && <button type="button" className="chip activo" onClick={() => filtrar("huella", filtros.huella)}>misma pregunta ×</button>}
        </div>
        <table className="bitacora-tabla bitacora-consultas">
          <thead><tr><th>Cuándo</th><th>Pregunta</th><th>Lugar</th><th>Estado</th><th>Demora</th></tr></thead>
          <tbody>
            {filas.map((f) => (
              <tr key={f.id} onClick={() => void abrir(f.id)} tabIndex={0} onKeyDown={(e) => { if (e.key === "Enter") void abrir(f.id); }}>
                <td>{hora(f.inicio)}<small>{f.canal}{f.origen ? ` · ${f.origen}` : ""}</small></td>
                <td>{f.pregunta}{f.respuesta && <small>{f.respuesta.slice(0, 140)}{f.respuesta.length > 140 ? "…" : ""}</small>}</td>
                <td>{f.comuna || f.lugar_pedido || "—"}</td>
                <td><span className={`sello sello-${ESTADO_CLASE[f.estado] ?? "neutro"}`}>{ESTADO_TEXTO[f.estado] ?? f.estado}</span></td>
                <td>{seg(f.segundos)}</td>
              </tr>
            ))}
            {!filas.length && !cargando && <tr><td colSpan={5} className="nota">No hay consultas con esos filtros.</td></tr>}
          </tbody>
        </table>
        {siguiente && <button type="button" className="boton-detalle" onClick={() => void cargar(true)} disabled={cargando}>Ver más</button>}
      </section>

      {abierta && <Ficha d={abierta} onCerrar={() => setAbierta(null)} onMisma={(h) => { filtrar("huella", h); setAbierta(null); }} />}
    </main>
  );
}

function Cifra({ valor, texto }: { valor: string; texto: string }) {
  return <div className="bitacora-cifra"><strong>{valor}</strong><span>{texto}</span></div>;
}

function Panel({ titulo, nota, children }: { titulo: string; nota?: string; children: ReactNode }) {
  return <section className="bitacora-panel"><h2>{titulo}</h2>{nota && <p className="nota">{nota}</p>}{children}</section>;
}

function ListaGrupos({ grupos, onFiltrar, vacio = "Todavía no hay consultas." }: { grupos: Grupo[]; onFiltrar: (h: string) => void; vacio?: string }) {
  if (!grupos.length) return <p className="nota">{vacio}</p>;
  return (
    <ol className="bitacora-grupos">{grupos.slice(0, 10).map((g) => (
      <li key={g.huella}><button type="button" className="enlace" onClick={() => onFiltrar(g.huella)}>{g.pregunta}</button>
        <small>{n(g.veces)} {g.veces === 1 ? "vez" : "veces"} · {n(g.personas)} {g.personas === 1 ? "persona" : "personas"}
          {g.comunas.length ? ` · ${g.comunas.join(", ")}` : ""}</small></li>
    ))}</ol>
  );
}

function Barras({ filas, onElegir }: { filas: Conteo[]; onElegir?: (v: string) => void }) {
  const max = Math.max(1, ...filas.map((f) => f.veces));
  if (!filas.length) return <p className="nota">Sin datos.</p>;
  return (
    <ul className="bitacora-barras">{filas.map((f) => (
      <li key={f.valor}>
        {onElegir ? <button type="button" className="enlace" onClick={() => onElegir(f.valor)}>{f.valor}</button> : <span>{f.valor}</span>}
        <span className="bitacora-barra" style={{ width: `${(f.veces / max) * 100}%` }} aria-hidden /><small>{n(f.veces)}</small>
      </li>
    ))}</ul>
  );
}

function Ficha({ d, onCerrar, onMisma }: { d: Detalle; onCerrar: () => void; onMisma: (h: string) => void }) {
  const [traza, setTraza] = useState(false);
  useEffect(() => {
    const cerrar = (e: KeyboardEvent) => { if (e.key === "Escape") onCerrar(); };
    window.addEventListener("keydown", cerrar);
    return () => window.removeEventListener("keydown", cerrar);
  }, [onCerrar]);
  const fila = (k: string, v: ReactNode) => (v === "" || v === null || v === undefined ? null : <><dt>{k}</dt><dd>{v}</dd></>);
  return (
    <aside className="bitacora-ficha" role="dialog" aria-label="Detalle de la consulta">
      <button type="button" className="globo-cerrar" onClick={onCerrar} aria-label="Cerrar">×</button>
      <p className="antetitulo">{d.id}</p>
      <h2>{d.pregunta}</h2>
      <p><span className={`sello sello-${ESTADO_CLASE[d.estado] ?? "neutro"}`}>{ESTADO_TEXTO[d.estado] ?? d.estado}</span>{" "}
        {d.misma_pregunta > 1 && <button type="button" className="enlace" onClick={() => onMisma(d.huella)}>
          y {d.misma_pregunta - 1} {d.misma_pregunta === 2 ? "vez más" : "veces más"} la misma pregunta</button>}</p>
      {d.respuesta && <blockquote className="bitacora-respuesta">{d.respuesta}</blockquote>}
      {d.error && <p className="aviso aviso-error">{d.error}</p>}
      {d.aclaracion && <p className="aviso">Pidió: {d.aclaracion}</p>}
      <h3>Lo que se pidió y lo que entendió</h3>
      <dl className="bitacora-campos">
        {fila("Lugar pedido", d.lugar_pedido)}{fila("Lugar ubicado", [d.lugar, d.comuna, d.region].filter(Boolean).join(" · "))}
        {fila("Coordenadas", d.lat !== null ? `${d.lat}, ${d.lon} (${d.alcance})` : "")}{fila("Tipo", d.tipo)}{fila("Motivo", d.motivo)}
        {fila("Perfil", d.perfil || d.perfil_pedido)}{fila("Lente", d.lente)}{fila("Precarga", d.precarga)}
      </dl>
      <h3>Cómo lo hizo</h3>
      <dl className="bitacora-campos">
        {fila("Demora", seg(d.segundos))}{fila("Modelo", d.modelo)}{fila("Puntos con cita", d.puntos)}
        {fila("Citas descartadas", d.citas_descartadas || "")}{fila("Datos en la ficha", d.datos)}{fila("Proyectos", d.proyectos || "")}
        {fila("Tokens", d.tokens_entrada || d.tokens_salida ? `${n(d.tokens_entrada)} entrada · ${n(d.tokens_salida)} salida` : "")}
        {fila("No sabe", d.no_sabemos.length ? d.no_sabemos.join(" · ") : "")}
      </dl>
      <table className="bitacora-tabla"><thead><tr><th>Fuente</th><th>Estado</th><th>ms</th></tr></thead>
        <tbody>{d.fuentes.map((f) => (
          <tr key={f.fuente}><td>{f.nombre || f.fuente}{f.detalle && <small>{f.detalle}</small>}</td>
            <td className={f.estado === "error" ? "malo" : ""}>{f.estado}</td><td>{n(f.ms)}</td></tr>
        ))}</tbody></table>
      <h3>De dónde vino</h3>
      <dl className="bitacora-campos">
        {fila("Cuándo", `${hora(d.inicio)} → ${hora(d.fin)}`)}{fila("Canal", [d.canal, d.origen].filter(Boolean).join(" · "))}
        {fila("Persona (seudónimo)", d.visitante)}{fila("Sesión", d.sesion)}{fila("Versión del código", d.version)}
        {fila("Request", d.request ? `${d.request.metodo} ${d.request.ruta} · ${d.request.estado} · ${n(d.request.bytes)} bytes · ${d.request.agente}` : "")}
      </dl>
      {d.valoraciones.length > 0 && (<><h3>Lo que dijo</h3><ul className="bitacora-comentarios">{d.valoraciones.map((v) => (
        <li key={v.cuando}>{v.util ? "👍 Le sirvió" : "👎 No le sirvió"}{v.comentario && <> · «{v.comentario}»</>}</li>))}</ul></>)}
      <button type="button" className="boton-secundario" onClick={() => setTraza(!traza)}>{traza ? "Ocultar la traza" : `Ver la traza (${d.eventos} eventos)`}</button>
      {traza && <pre className="bitacora-traza">{(d.traza ?? []).map((e) => JSON.stringify(e)).join("\n")}</pre>}
    </aside>
  );
}
