// /indice: cómo se calcula el índice comparativo de comunas (hif/zona/metodo.py), paso a paso con los datos reales de
// una comuna, su validación contra el ICVU 2025 y pesos que la persona puede cambiar aquí mismo (no salen del navegador).

import { useEffect, useMemo, useState, type ReactNode } from "react";
import "../metricas/metricas.css";
import "./indice.css";

const API = `${import.meta.env.BASE_URL}api`;

// ---------- tipos (espejo de hif/zona/metodo.py) ----------

interface Rho { rho: number | null; n: number }
interface Indicador {
  id: string; nombre: string; dimension: string; sentido: number; unidad: string; icvu_equivalente: string;
  fuente: string; url: string; fecha: string; responsable: string; con_dato: number; validacion: Rho | null;
  advertencia: string;
}
interface Dimension { id: string; nombre: string; indicadores: string[]; validacion: Rho | null }
interface Comuna {
  cut: string; comuna: string; region: string; cut_reg: string; dimensiones: Record<string, number>;
  puntaje: number | null; icvu: string | null;
}
interface Ejemplo {
  cut: string; comuna: string; region: string; poblacion: number | null; valores: Record<string, number | null>;
  percentiles: Record<string, number | null>; dimensiones: Record<string, number>; puntaje: number | null;
  lugar: number | null; de: number | null; precio: string | null;
}
interface Metodo {
  disponible: boolean; motivo?: string; generado: string; total: number; indicadores: Indicador[];
  dimensiones: Dimension[]; comunas: Comuna[]; ejemplo: Ejemplo | null;
  validacion: null | {
    puntaje: Rho & { por_nivel: Record<string, { comunas: number; puntaje_promedio: number | null }> };
    precio_venta: Rho; fuente: { fuente: string; url: string; fecha: string };
  };
}

// ---------- formato y cálculo ----------

const formato = (d: number) => new Intl.NumberFormat("es-CL", { minimumFractionDigits: d, maximumFractionDigits: d });
const f0 = formato(0), f1 = formato(1), f2 = formato(2);
const num = (x: number | null | undefined, d = 1) => (x === null || x === undefined ? "sin dato" : (d === 0 ? f0 : d === 2 ? f2 : f1).format(x));
const NIVELES_ICVU: Record<string, number> = { "Bajo": 1, "Medio bajo": 2, "Medio alto": 3, "Alto": 4 };
const PESO_BASE = 3;

function valorConUnidad(v: number | null | undefined, unidad: string): string {
  if (v === null || v === undefined) return "Sin dato";
  if (unidad === "%") return `${f1.format(v)} %`;
  return `${(Math.abs(v) < 100 ? f1 : f0).format(v)} ${unidad}`;
}

/** Rangos con empates promediados, como hif/zona/indice.py. */
function rangos(xs: number[]): number[] {
  const orden = xs.map((_, i) => i).sort((a, b) => xs[a] - xs[b]);
  const r = new Array<number>(xs.length);
  for (let i = 0; i < orden.length;) {
    let j = i;
    while (j + 1 < orden.length && xs[orden[j + 1]] === xs[orden[i]]) j++;
    for (let k = i; k <= j; k++) r[orden[k]] = (i + j) / 2 + 1;
    i = j + 1;
  }
  return r;
}

function spearman(xs: number[], ys: number[]): number | null {
  if (xs.length < 10) return null;
  const rx = rangos(xs), ry = rangos(ys);
  const mx = rx.reduce((a, b) => a + b, 0) / rx.length, my = ry.reduce((a, b) => a + b, 0) / ry.length;
  let cov = 0, vx = 0, vy = 0;
  for (let i = 0; i < rx.length; i++) { cov += (rx[i] - mx) * (ry[i] - my); vx += (rx[i] - mx) ** 2; vy += (ry[i] - my) ** 2; }
  return vx && vy ? cov / Math.sqrt(vx * vy) : null;
}

/** Puntaje con los pesos elegidos: promedio ponderado de las dimensiones que la comuna tiene (las sin dato no cuentan). */
function puntaje(c: Comuna, pesos: Record<string, number>): number | null {
  let suma = 0, total = 0;
  for (const [dim, w] of Object.entries(pesos)) {
    const v = c.dimensiones[dim];
    if (w > 0 && v !== undefined && v !== null) { suma += w * v; total += w; }
  }
  return total ? suma / total : null;
}

// ---------- página ----------

export function Indice() {
  const [comuna, setComuna] = useState(() => new URLSearchParams(window.location.search).get("comuna") ?? "");
  const [datos, setDatos] = useState<Metodo>();
  const [error, setError] = useState("");
  const [pesos, setPesos] = useState<Record<string, number>>({});
  const [ambito, setAmbito] = useState<"pais" | "region">("pais");

  useEffect(() => {
    document.title = "¿Cómo se calcula el índice? · Barrioscopio";
    fetch(`${API}/indice/metodo?${new URLSearchParams({ comuna })}`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`La API respondió ${r.status}`))))
      .then((m: Metodo) => {
        setDatos(m);
        setPesos((p) => (Object.keys(p).length ? p : Object.fromEntries(m.dimensiones.map((d) => [d.id, PESO_BASE]))));
      })
      .catch((e: Error) => setError(e.message));
  }, [comuna]);

  const elegir = (nombre: string) => {
    setComuna(nombre);
    const q = new URLSearchParams(window.location.search);
    q.set("comuna", nombre);
    window.history.replaceState(null, "", `${window.location.pathname}?${q}`);
  };

  const inicio = import.meta.env.BASE_URL;
  const e = datos?.ejemplo ?? null;
  return (
    <div className="met ind">
      <header className="met-cabeza">
        <div>
          <p className="antetitulo">Barrioscopio · índice comparativo de comunas</p>
          <h1>¿Cómo se calcula el puntaje de cada comuna?</h1>
          <p className="met-nota">
            Un puntaje sin su cálculo no sirve de mucho. Aquí está cada paso con los datos reales de una comuna, qué tan
            bien se parece a otro índice y qué pasa si tú decides qué pesa más.
          </p>
        </div>
        <span className="met-cabeza-botones">
          {datos?.disponible && (
            <label className="met-select">
              Comuna de ejemplo
              <select value={e?.comuna ?? ""} onChange={(ev) => elegir(ev.target.value)}>
                {[...datos.comunas].sort((a, b) => a.comuna.localeCompare(b.comuna, "es")).map((c) => (
                  <option key={c.cut} value={c.comuna}>{c.comuna}</option>
                ))}
              </select>
            </label>
          )}
          <a className="boton-secundario" href={e ? `${inicio}?${new URLSearchParams({ lugar: e.comuna })}` : inicio}>← Volver al globo</a>
        </span>
      </header>

      {error && <p className="aviso aviso-error">No pudimos leer el cálculo: {error}</p>}
      {!datos && !error && <p className="met-nota">Cargando…</p>}
      {datos && !datos.disponible && <p className="aviso">{datos.motivo}</p>}
      {datos?.disponible && e && (
        <>
          <Resumen datos={datos} e={e} />
          <Pasos datos={datos} e={e} />
          <Pesos datos={datos} e={e} pesos={pesos} setPesos={setPesos} ambito={ambito} setAmbito={setAmbito} />
          <Validacion datos={datos} />
          <Otros />
          <PorQue datos={datos} e={e} />
          <NoMide datos={datos} e={e} />
        </>
      )}
    </div>
  );
}

function Seccion({ titulo, nota, children, id }: { titulo: string; nota?: ReactNode; children: ReactNode; id?: string }) {
  return (
    <section className="met-seccion" id={id}>
      <h2>{titulo}</h2>
      {nota && <p className="met-nota">{nota}</p>}
      {children}
    </section>
  );
}

function Resumen({ datos, e }: { datos: Metodo; e: Ejemplo }) {
  const dims = datos.dimensiones.filter((d) => e.dimensiones[d.id] !== undefined)
    .sort((a, b) => e.dimensiones[b.id] - e.dimensiones[a.id]);
  const mejor = dims[0], peor = dims[dims.length - 1];
  return (
    <div className="met-tiles">
      <div className="met-tile destacado">
        <span className="met-tile-etiqueta">Puntaje de {e.comuna}</span>
        <strong className="met-tile-valor">{num(e.puntaje)} <small>de 100</small></strong>
        <span className="met-tile-detalle">Lugar {e.lugar} de {e.de} comunas</span>
      </div>
      {mejor && (
        <div className="met-tile">
          <span className="met-tile-etiqueta">Su mejor dimensión</span>
          <strong className="met-tile-valor">{num(e.dimensiones[mejor.id], 0)}</strong>
          <span className="met-tile-detalle">{mejor.nombre}</span>
        </div>
      )}
      {peor && peor !== mejor && (
        <div className="met-tile">
          <span className="met-tile-etiqueta">Su dimensión más débil</span>
          <strong className="met-tile-valor">{num(e.dimensiones[peor.id], 0)}</strong>
          <span className="met-tile-detalle">{peor.nombre}</span>
        </div>
      )}
      <div className="met-tile">
        <span className="met-tile-etiqueta">Con qué se calcula</span>
        <strong className="met-tile-valor">{datos.indicadores.filter((i) => i.con_dato > 0).length} <small>indicadores</small></strong>
        <span className="met-tile-detalle">{datos.dimensiones.length} dimensiones, bases oficiales</span>
      </div>
    </div>
  );
}

function Pasos({ datos, e }: { datos: Metodo; e: Ejemplo }) {
  const dimNombre = Object.fromEntries(datos.dimensiones.map((d) => [d.id, d.nombre]));
  const conDato = datos.indicadores.filter((i) => e.percentiles[i.id] !== null && e.percentiles[i.id] !== undefined);
  const ejemploMas = conDato.find((i) => i.sentido > 0);
  const ejemploMenos = conDato.find((i) => i.sentido < 0);
  const dims = datos.dimensiones.filter((d) => e.dimensiones[d.id] !== undefined);
  return (
    <Seccion titulo="El cálculo, en cuatro pasos" nota={<>Con los datos reales de <strong>{e.comuna}</strong>. Cambia la comuna arriba a la derecha.</>}>
      <ol className="ind-pasos">
        <li>
          <h3>Se juntan los datos oficiales de cada comuna</h3>
          <p>
            {datos.indicadores.length} indicadores de bases oficiales ({datos.indicadores.filter((i) => i.con_dato > 0).length} con
            datos en esta versión), los mismos para las {datos.total} comunas. Cada uno lleva su fuente y su fecha. Un dato
            que no existe se deja <em>sin dato</em>: no se rellena con un promedio.
          </p>
          <div className="met-tabla-caja">
            <table className="met-tabla">
              <thead>
                <tr><th>Indicador</th><th>Dimensión</th><th className="num">{e.comuna}</th><th className="num">Percentil</th><th>Fuente</th><th className="num">Comunas con dato</th></tr>
              </thead>
              <tbody>
                {datos.indicadores.map((i) => (
                  <tr key={i.id}>
                    <td>{i.nombre}{i.sentido < 0 && <small> · más es peor</small>}</td>
                    <td>{dimNombre[i.dimension]}</td>
                    <td className="num">{valorConUnidad(e.valores[i.id], i.unidad)}</td>
                    <td className="num">{e.percentiles[i.id] === null || e.percentiles[i.id] === undefined ? <span className="met-tenue">—</span> : f0.format(e.percentiles[i.id]!)}</td>
                    <td>{i.fuente ? <>{i.url ? <a href={i.url} target="_blank" rel="noreferrer">{i.fuente}</a> : i.fuente}{i.fecha && <small> · {i.fecha}</small>}</>
                      : <small className="met-tenue">Sin datos en esta versión del índice</small>}</td>
                    <td className="num">{i.con_dato} de {datos.total}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </li>
        <li>
          <h3>Cada dato se pasa a percentil nacional</h3>
          <p>
            El percentil dice qué parte de las comunas con dato queda por debajo. Así se pueden juntar cosas que se
            miden distinto (porcentajes, tasas, m²) y un valor extremo no aplasta a los demás.
          </p>
          {ejemploMas && (
            <p className="ind-ejemplo">
              {e.comuna} tiene {valorConUnidad(e.valores[ejemploMas.id], ejemploMas.unidad)} en «{ejemploMas.nombre.split(" (")[0].toLowerCase()}»:
              queda en el <strong>percentil {f0.format(e.percentiles[ejemploMas.id]!)}</strong>, es decir, mejor que el{" "}
              {f0.format(e.percentiles[ejemploMas.id]!)} % de las comunas con dato.
            </p>
          )}
          {ejemploMenos && (
            <p className="ind-ejemplo">
              Cuando más es peor, se da vuelta: en «{ejemploMenos.nombre.toLowerCase()}», {e.comuna} tiene{" "}
              {valorConUnidad(e.valores[ejemploMenos.id], ejemploMenos.unidad)} y queda en el{" "}
              <strong>percentil {f0.format(e.percentiles[ejemploMenos.id]!)}</strong>: un percentil alto siempre es mejor.
            </p>
          )}
        </li>
        <li>
          <h3>Cada dimensión es el promedio de sus indicadores</h3>
          <p>Los percentiles van con un decimal para que la cuenta cuadre.</p>
          <ul className="ind-formulas">
            {dims.map((d) => {
              const partes = d.indicadores.filter((i) => e.percentiles[i] !== null && e.percentiles[i] !== undefined);
              return (
                <li key={d.id}>
                  <span>{d.nombre}</span>
                  <code>
                    {partes.length > 1 ? `promedio(${partes.map((i) => f1.format(e.percentiles[i]!)).join("; ")})` : f1.format(e.percentiles[partes[0]]!)}
                    {" = "}<strong>{num(e.dimensiones[d.id])}</strong>
                  </code>
                </li>
              );
            })}
          </ul>
        </li>
        <li>
          <h3>El puntaje es el promedio de las dimensiones</h3>
          <p>Todas pesan lo mismo. Más abajo puedes darles otro peso.</p>
          <p className="ind-formula">
            <code>promedio({dims.map((d) => num(e.dimensiones[d.id])).join("; ")}) = <strong>{num(e.puntaje)}</strong></code>
            <span>→ lugar {e.lugar} de {e.de} comunas</span>
          </p>
        </li>
      </ol>
    </Seccion>
  );
}

function Pesos({ datos, e, pesos, setPesos, ambito, setAmbito }: {
  datos: Metodo; e: Ejemplo; pesos: Record<string, number>; setPesos: (p: Record<string, number>) => void;
  ambito: "pais" | "region"; setAmbito: (a: "pais" | "region") => void;
}) {
  const total = Object.values(pesos).reduce((a, b) => a + b, 0);
  const iguales = datos.dimensiones.every((d) => pesos[d.id] === pesos[datos.dimensiones[0].id]) && total > 0;
  const propia = datos.comunas.find((c) => c.cut === e.cut);
  const calculado = useMemo(() => {
    const filas = datos.comunas.map((c) => ({ c, p: puntaje(c, pesos) })).filter((x) => x.p !== null) as { c: Comuna; p: number }[];
    filas.sort((a, b) => b.p - a.p || a.c.comuna.localeCompare(b.c.comuna, "es"));
    const lugar = new Map(filas.map((x, i) => [x.c.cut, i + 1]));
    const conIcvu = filas.filter((x) => x.c.icvu && NIVELES_ICVU[x.c.icvu]);
    const rho = spearman(conIcvu.map((x) => NIVELES_ICVU[x.c.icvu!]), conIcvu.map((x) => x.p));
    return { filas, lugar, rho, n: conIcvu.length };
  }, [datos, pesos]);
  const enAmbito = calculado.filas.filter((x) => ambito === "pais" || x.c.cut_reg === propia?.cut_reg);
  const lugarAmbito = enAmbito.findIndex((x) => x.c.cut === e.cut) + 1;
  const miPuntaje = propia ? puntaje(propia, pesos) : null;
  const k = Math.min(5, Math.floor(enAmbito.length / 2));
  const fila = (x: { c: Comuna; p: number }) => (
    <li key={x.c.cut} className={x.c.cut === e.cut ? "propia" : ""}>
      <span>{x.c.comuna}</span><span className="num">{f1.format(x.p)}</span>
    </li>
  );
  return (
    <Seccion id="pesos" titulo="¿Qué pesa más? Decídelo tú"
             nota={<>No hay una respuesta única: depende de lo que te importa. Cuando la OCDE dejó que las personas
               eligieran los pesos de su índice de bienestar (Better Life Index), los promedios quedaron casi parejos:
               cada tema entre un 8 % y un 11 %, con la salud arriba. Por eso partimos con pesos iguales. Lo que muevas
               aquí no sale de tu navegador.</>}>
      <div className="ind-pesos-caja">
        <div className="ind-pesos">
          {datos.dimensiones.map((d) => (
            <label key={d.id} className="ind-peso">
              <span className="ind-peso-nombre">{d.nombre}</span>
              <input type="range" min={0} max={5} step={1} value={pesos[d.id] ?? PESO_BASE}
                     aria-valuetext={`${pesos[d.id] ?? PESO_BASE} de 5`}
                     onChange={(ev) => setPesos({ ...pesos, [d.id]: Number(ev.target.value) })} />
              <span className="ind-peso-valor">{total ? `${f0.format(((pesos[d.id] ?? 0) / total) * 100)} %` : "—"}</span>
            </label>
          ))}
          <button type="button" className="boton-secundario" disabled={iguales && pesos[datos.dimensiones[0].id] === PESO_BASE}
                  onClick={() => setPesos(Object.fromEntries(datos.dimensiones.map((d) => [d.id, PESO_BASE])))}>
            Volver a pesos iguales
          </button>
        </div>
        <div className="ind-resultado">
          <div className="met-tiles">
            <div className="met-tile destacado">
              <span className="met-tile-etiqueta">{e.comuna} con tus pesos</span>
              <strong className="met-tile-valor">{num(miPuntaje)}</strong>
              <span className="met-tile-detalle">
                Lugar {calculado.lugar.get(e.cut) ?? "—"} de {calculado.filas.length}
                {e.lugar && calculado.lugar.get(e.cut) !== e.lugar && ` (con pesos iguales: ${e.lugar})`}
              </span>
            </div>
            <div className="met-tile">
              <span className="met-tile-etiqueta">Parecido con el ICVU</span>
              <strong className="met-tile-valor">{calculado.rho === null ? "—" : f2.format(calculado.rho)}</strong>
              <span className="met-tile-detalle">Spearman en {calculado.n} comunas (1 = mismo orden)</span>
            </div>
          </div>
          <div className="segmentos" role="radiogroup" aria-label="Ámbito del ranking">
            {([["pais", "Todo Chile"], ["region", e.region || "Su región"]] as const).map(([id, texto]) => (
              <button key={id} type="button" role="radio" aria-checked={ambito === id}
                      className={ambito === id ? "segmento activo" : "segmento"} onClick={() => setAmbito(id)}>{texto}</button>
            ))}
          </div>
          <div className="ind-ranking">
            <div><h4>Las {k} más arriba</h4><ol>{enAmbito.slice(0, k).map(fila)}</ol></div>
            <div><h4>Las {k} más abajo</h4><ol>{enAmbito.slice(-k).reverse().map(fila)}</ol></div>
          </div>
          {lugarAmbito > 0 && <p className="met-nota">{e.comuna} queda en el lugar {lugarAmbito} de {enAmbito.length}{ambito === "region" ? ` en ${e.region}` : " del país"}.</p>}
        </div>
      </div>
    </Seccion>
  );
}

function Validacion({ datos }: { datos: Metodo }) {
  const v = datos.validacion;
  const [tip, setTip] = useState<{ x: number; y: number; texto: string[] }>();
  if (!v) return null;
  const filas = [
    ...datos.indicadores.filter((i) => i.validacion?.rho !== null && i.validacion?.rho !== undefined)
      .map((i) => ({ id: i.id, nombre: i.nombre.split(" (")[0], rho: i.validacion!.rho!, n: i.validacion!.n, nota: i.icvu_equivalente ? `En el ICVU: ${i.icvu_equivalente}` : "Sin equivalente directo en el ICVU" })),
  ].sort((a, b) => b.rho - a.rho);
  const precio = v.precio_venta.rho;
  const niveles = Object.entries(v.puntaje.por_nivel);
  return (
    <Seccion titulo="¿Se parece a otro índice?"
             nota={<>Lo comparamos con el <a href={v.fuente.url} target="_blank" rel="noreferrer">{v.fuente.fuente}</a>, un
               índice independiente que clasifica 99 comunas en cuatro niveles. Si nuestros datos están bien leídos, las
               comunas que el ICVU pone arriba deberían quedar más arriba aquí.</>}>
      <div className="met-tiles">
        <div className="met-tile destacado">
          <span className="met-tile-etiqueta">Parecido del puntaje con el ICVU</span>
          <strong className="met-tile-valor">{num(v.puntaje.rho, 2)}</strong>
          <span className="met-tile-detalle">Spearman en {v.puntaje.n} comunas: 1 = mismo orden, 0 = nada que ver</span>
        </div>
        {niveles.map(([nivel, x]) => (
          <div key={nivel} className="met-tile">
            <span className="met-tile-etiqueta">Nivel {nivel.toLowerCase()} en el ICVU</span>
            <strong className="met-tile-valor">{num(x.puntaje_promedio)}</strong>
            <span className="met-tile-detalle">puntaje promedio aquí · {x.comunas} comunas</span>
          </div>
        ))}
      </div>
      <figure className="met-barras ind-rho">
        <figcaption>Parecido de cada indicador con el ICVU <small>(Spearman, de −1 a 1)</small></figcaption>
        <ul onMouseLeave={() => setTip(undefined)}>
          {filas.map((f) => (
            <li key={f.id} tabIndex={0} aria-label={`${f.nombre}: ${f2.format(f.rho)}. ${f.nota}`}
                onMouseMove={(ev) => setTip({ x: ev.clientX, y: ev.clientY, texto: [f.nombre, `Spearman ${f2.format(f.rho)} en ${f.n} comunas`, f.nota] })}
                onFocus={(ev) => { const r = ev.currentTarget.getBoundingClientRect(); setTip({ x: r.left + r.width / 2, y: r.top, texto: [f.nombre, `Spearman ${f2.format(f.rho)} en ${f.n} comunas`, f.nota] }); }}
                onBlur={() => setTip(undefined)}>
              <span className="met-barra-nombre">{f.nombre}</span>
              <span className="met-barra-pista">
                <span className="met-barra" style={{ width: `${Math.max(0, f.rho) * 100}%` }} />
                <span className="met-barra-valor">{f2.format(f.rho)}</span>
              </span>
            </li>
          ))}
        </ul>
        {tip && (
          <div className="met-tip" role="tooltip" style={{ left: tip.x, top: tip.y }}>
            <strong>{tip.texto[0]}</strong><span>{tip.texto[1]}</span><small>{tip.texto[2]}</small>
          </div>
        )}
      </figure>
      <p className="aviso">
        <strong>Parecerse al ICVU no es lo mismo que importar más.</strong> El ICVU también mide empleo, negocios e
        ingresos. {precio !== null && <>El precio del m² se le parece más ({f2.format(precio)} en {v.precio_venta.n} comunas) que
        cualquiera de nuestros indicadores, y el precio no es calidad de vida. </>}
        Que la seguridad o la salud se le parezcan poco dice que el ICVU mide otra cosa, no que no importen. Por eso no
        usamos este parecido para fijar los pesos.
      </p>
    </Seccion>
  );
}

const OTROS = [
  { nombre: "ICVU 2025", quien: "Cámara Chilena de la Construcción e Instituto de Estudios Urbanos UC", url: "https://estudiosurbanos.uc.cl/wp-content/uploads/2026/07/DOCUMENTO-ICVU-2025-1.pdf",
    mide: "99 comunas · 6 dimensiones y 36 variables: trabajo, negocios, cultura, movilidad, salud y medio ambiente, vivienda",
    pesos: "Análisis de componentes principales (ACP) para pesar las variables de cada dimensión", junta: "Promedio de las dimensiones" },
  { nombre: "Índice de Desarrollo Humano", quien: "PNUD (también tiene versión por comuna, 2026)", url: "https://hdr.undp.org/data-center/human-development-index",
    mide: "Salud, educación e ingresos", pesos: "Iguales", junta: "Media geométrica desde 2010: una dimensión mala no se compensa con otra buena" },
  { nombre: "Índice de Progreso Social", quien: "Social Progress Imperative", url: "https://www.socialprogress.org/methodology",
    mide: "12 componentes solo sociales y ambientales (sin PIB)", pesos: "ACP dentro de cada componente, con límites de mejor y peor caso", junta: "Promedio simple de componentes y de dimensiones" },
  { nombre: "Better Life Index", quien: "OCDE", url: "https://www.oecd.org/en/data/tools/well-being-data-monitor/better-life-index.html",
    mide: "11 temas de bienestar", pesos: "Iguales dentro de cada tema; cada persona elige cuánto pesa cada tema (0 a 5)", junta: "Escala de mínimo a máximo y promedio" },
  { nombre: "AreaVibes (app, EE. UU.)", quien: "Empresa privada", url: "https://www.areavibes.com/methodology/",
    mide: "9 categorías: servicios, transporte, costo de vida, delitos, empleo, salud, vivienda, colegios y opiniones de vecinos", pesos: "Fijos, elegidos por la empresa", junta: "Nota de 0 a 100 con letras de A+ a F" },
];

function Otros() {
  return (
    <Seccion titulo="Cómo lo hacen otros" nota="No hay un método único. Estos son los índices de referencia y lo que hace cada uno.">
      <div className="met-tabla-caja">
        <table className="met-tabla">
          <thead><tr><th>Índice</th><th>Qué mide</th><th>Cómo pesa</th><th>Cómo junta</th></tr></thead>
          <tbody>
            {OTROS.map((o) => (
              <tr key={o.nombre}>
                <td><a href={o.url} target="_blank" rel="noreferrer">{o.nombre}</a><br /><small>{o.quien}</small></td>
                <td>{o.mide}</td><td>{o.pesos}</td><td>{o.junta}</td>
              </tr>
            ))}
            <tr className="ind-nuestro">
              <td><strong>Barrioscopio</strong><br /><small>este índice</small></td>
              <td>346 comunas · 5 dimensiones y 10 indicadores de bases oficiales</td>
              <td>Iguales; tú puedes cambiarlos aquí</td>
              <td>Percentil nacional y promedio</td>
            </tr>
          </tbody>
        </table>
      </div>
    </Seccion>
  );
}

function PorQue({ datos, e }: { datos: Metodo; e: Ejemplo }) {
  const dims = datos.dimensiones.filter((d) => e.dimensiones[d.id] !== undefined);
  const peor = [...dims].sort((a, b) => e.dimensiones[a.id] - e.dimensiones[b.id])[0];
  const max = Math.max(...datos.dimensiones.map((d) => d.indicadores.length));
  return (
    <Seccion titulo="Por qué lo calculamos así">
      <ul className="ind-razones">
        <li><strong>Percentiles y no valores crudos.</strong> Permiten juntar porcentajes, tasas y m², y una comuna con un
          valor extremo no se come al resto. El costo: dicen en qué lugar está la comuna, no cuánto le falta para un
          estándar. Para eso, la ficha de la comuna compara con un estándar cuando existe (por ejemplo, los 10 m² de
          áreas verdes por habitante del SIEDU).</li>
        <li><strong>Pesos iguales.</strong> No hay una base objetiva para decir que el agua importa el doble que la
          seguridad. El ICVU y el Índice de Progreso Social pesan con ACP, pero eso sirve con muchas variables por
          dimensión y aquí hay {max === 1 ? "una" : `a lo más ${max}`}. Cuando la OCDE dejó elegir a las personas, los
          pesos quedaron casi parejos.</li>
        <li><strong>Promedio simple.</strong> Es fácil de seguir, pero un buen resultado compensa uno malo. Por eso
          mostramos cada dimensión junto al puntaje{peor && <>: en {e.comuna}, {peor.nombre.toLowerCase()} queda en{" "}
          {num(e.dimensiones[peor.id], 0)} aunque el puntaje sea {num(e.puntaje)}</>}. El Índice de Desarrollo Humano usa media geométrica para que eso
          no pase; lo dejamos como alternativa.</li>
        <li><strong>El precio va aparte.</strong> Más caro no es mejor, y si el precio entrara el índice mediría
          ingresos. En el globo, el botón «Comunas» lo muestra como un eje propio: calidad de vida frente a precio.</li>
      </ul>
    </Seccion>
  );
}

function NoMide({ datos, e }: { datos: Metodo; e: Ejemplo }) {
  const vacios = datos.indicadores.filter((i) => i.con_dato === 0);
  // un par de comunas sin dato (comunas nuevas, Antártica) no merecen una línea; un hueco mayor, sí
  const parciales = datos.indicadores.filter((i) => i.con_dato > 0 && i.con_dato < datos.total - 5);
  return (
    <Seccion titulo="Lo que no mide y lo que falta">
      <ul className="ind-razones">
        <li><strong>No mide</strong> empleo, ingresos, transporte ni vivienda (hacinamiento, materialidad). Son parte del
          ICVU y explican buena parte de las diferencias con él.</li>
        {vacios.map((i) => (
          <li key={i.id}><strong>{i.nombre.split(" (")[0]}:</strong> sin datos en esta versión del índice (la base no se pudo
            leer al generarlo). Su dimensión se calcula con lo que queda.</li>
        ))}
        {parciales.map((i) => (
          <li key={i.id}><strong>{i.nombre.split(" (")[0]}:</strong> {i.con_dato} de {datos.total} comunas con dato.
            {i.id === "areas_verdes" && " Si un municipio declaró una superficie que cambió cinco veces o más de un año a otro, el dato se descarta por dudoso."}</li>
        ))}
        {datos.indicadores.filter((i) => i.advertencia && !["delitos", "violentos"].includes(i.id)).map((i) => (
          <li key={`adv-${i.id}`}><strong>{i.nombre.split(" (")[0]}:</strong> {i.advertencia}</li>
        ))}
        <li><strong>Delitos:</strong> son casos policiales (denuncias y detenciones). Lo que no se denuncia no aparece, así
          que una tasa baja no prueba que haya menos delitos.</li>
        {e.precio && <li><strong>Precio de {e.comuna}:</strong> {e.precio}</li>}
      </ul>
      <p className="met-nota">Datos generados el {datos.generado}. Código: hif/zona/indice.py y hif/zona/metodo.py.</p>
    </Seccion>
  );
}
