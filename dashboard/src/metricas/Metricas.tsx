// /metricas: métricas de todo lo que Barrioscopio tiene listo (hif/zona/metricas.py), más los trámites de esta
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
  region: string; ciudad: string; certeza: Certeza; lente: string;
  viviendas: number; viviendas_desocupadas: number; agua_derechos: number; agua_caudal_l_s: number;
}
interface Certeza { verificado: number; aproximado: number; sin_confirmar: number }
interface Fuente { id: string; nombre: string; lentes: number; registros: number; leido: string }
interface Canal {
  id: string; organismo: string; modo: string; plazo_dias: number | null; plazo: string; fundamento: string;
  escalar: string; escalar_dias: number | null; colectivo: boolean; en_linea: boolean; verificado: string;
}
interface Datos {
  generado: string; grupos: string[]; lentes: Lente[]; fuentes: Fuente[]; canales: Canal[];
  vecinos: { total: number; ejemplos: number; por_lente: Record<string, number>; por_tema: Record<string, number> };
  comunas_con_indice: number; indice_fuentes: number;
  pruebas: { total: number; archivos: number; por_area: Record<string, number> } | null;
}

// ---------- formato ----------

const entero = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 0 });
const compacto = new Intl.NumberFormat("es-CL", { notation: "compact", maximumFractionDigits: 1 });
const n = (x: number) => entero.format(x);
const corto = (x: number) => (x < 10000 ? entero.format(x) : compacto.format(x));
const suma = (filas: Lente[], k: keyof Lente) => filas.reduce((t, f) => t + (f[k] as number), 0);
const pct = (x: number, total: number) => (total ? Math.round((x / total) * 100) : 0);
const datosCerteza = (c: Certeza) => c.verificado + c.aproximado + c.sin_confirmar;

/** Una fila por región o ciudad, con la suma de sus comunas. */
interface Grupo {
  nombre: string; comunas: number; poblacion: number; acciones_abiertas: number; en_calificacion: number;
  sancionatorios_en_curso: number; seia_proyectos: number; seia_aprobados: number; sancionatorios: number;
  sma_unidades: number; multa_uta: number; certeza: Certeza;
}
function agrupar(filas: Lente[], clave: "region" | "ciudad"): Grupo[] {
  const salida = new Map<string, Grupo>();
  for (const l of filas) {
    const g = salida.get(l[clave]) ?? { nombre: l[clave], comunas: 0, poblacion: 0, acciones_abiertas: 0, en_calificacion: 0,
      sancionatorios_en_curso: 0, seia_proyectos: 0, seia_aprobados: 0, sancionatorios: 0, sma_unidades: 0, multa_uta: 0,
      certeza: { verificado: 0, aproximado: 0, sin_confirmar: 0 } };
    g.comunas += 1; g.poblacion += l.poblacion; g.acciones_abiertas += l.acciones_abiertas;
    g.en_calificacion += l.en_calificacion; g.sancionatorios_en_curso += l.sancionatorios_en_curso;
    g.seia_proyectos += l.seia_proyectos; g.seia_aprobados += l.seia_aprobados; g.sancionatorios += l.sancionatorios;
    g.sma_unidades += l.sma_unidades; g.multa_uta += l.multa_uta;
    g.certeza.verificado += l.certeza.verificado; g.certeza.aproximado += l.certeza.aproximado;
    g.certeza.sin_confirmar += l.certeza.sin_confirmar;
    salida.set(l[clave], g);
  }
  return [...salida.values()];
}

/** Aviso de la precarga en curso (6-dic-2026, 12:48: unas 4 horas más). Cuando termine, dejarlo en "". */
// Aviso mientras una precarga está corriendo. Vacío: no hay ninguna (las 345 comunas quedaron el 6-dic-2026).
const EN_CARGA: string = "";

// ---------- los casos de la demo y el link al globo ----------

const PREGUNTA_LENTE: Record<string, string> = {
  ciudad: "¿Qué se construye cerca y alcanzan los servicios?",
  industria: "¿Qué proyectos industriales vienen y qué han cumplido?",
  mar: "¿Qué pasa con las salmoneras y el mar del que vivo?",
};
/** Los cuatro casos del pitch: su tema y la pregunta con que se abren en el globo. */
const CASOS: Record<string, { tema: string; pregunta?: string; medidas: string[] }> = {
  calbuco: { tema: "Salmoneras y pesca artesanal", medidas: ["multas_hab", "seia_hab"] },
  mejillones: { tema: "Industria, puerto y termoeléctricas", medidas: ["seia_hab", "en_calificacion"] },
  "estacion-central": { tema: "Edificios en altura y servicios del barrio", medidas: ["desocupadas", "acciones"] },
  colina: { tema: "Data centers e industria", pregunta: "¿Qué data centers e industrias vienen y qué han cumplido?",
            medidas: ["agua_derechos", "en_calificacion"] },
};
/** El globo con la consulta de esa comuna ya hecha (la misma pregunta de su caso o de su lente). */
function enlaceGlobo(l: Lente): string {
  const pregunta = CASOS[l.slug]?.pregunta ?? PREGUNTA_LENTE[l.lente] ?? PREGUNTA_LENTE.ciudad;
  return `${import.meta.env.BASE_URL}?${new URLSearchParams({ lugar: l.comuna, pregunta })}`;
}

/** Tasa por cada `base` habitantes, con un decimal si es chica. */
const tasa = (x: number, poblacion: number, base: number) => (poblacion ? Math.round((x / poblacion) * base * 10) / 10 : 0);
const decimal = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 1 });

/** «SEIA · buscador de proyectos (https://…)» ▶ «SEIA · buscador de proyectos». */
const sinUrl = (t: string) => t.replace(/\s*\(https?:[^)]*\)/g, "").replace(/\s*\([^)]*https?:[^)]*\)/g, "");

// ---------- la página ----------

export function Metricas() {
  const [datos, setDatos] = useState<Datos>();
  const [error, setError] = useState("");
  const [grupo, setGrupo] = useState("");
  const [region, setRegion] = useState("");

  useEffect(() => {
    document.title = "Métricas · Barrioscopio";
    fetch(`${API}/metricas`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`La API respondió ${r.status}`))))
      .then(setDatos)
      .catch((e: Error) => setError(e.message));
  }, []);

  const filas = useMemo(() => (datos?.lentes ?? []).filter((l) => (!grupo || l.grupo === grupo) && (!region || l.region === region)),
                        [datos, grupo, region]);
  const regiones = useMemo(() => agrupar(filas, "region"), [filas]);
  const ciudades = useMemo(() => agrupar(filas, "ciudad"), [filas]);
  const nombresRegion = useMemo(() => [...new Set((datos?.lentes ?? []).map((l) => l.region))].sort((a, b) => a.localeCompare(b, "es")), [datos]);
  const inicio = import.meta.env.BASE_URL;
  if (datos && new URLSearchParams(window.location.search).has("presentar")) return <Presentacion datos={datos} />;

  return (
    <div className="met">
      <header className="met-cabeza">
        <div>
          <p className="antetitulo">Barrioscopio · métricas</p>
          <h1>Lo que está listo para consultar y actuar</h1>
          <p className="met-nota">
            Calculado con los datos oficiales precargados, sin red.
            {datos && ` Actualizado el ${fechaLarga(datos.generado.slice(0, 10))} a las ${datos.generado.slice(11, 16)}.`}
          </p>
          {EN_CARGA && <p className="met-en-carga"><span aria-hidden="true">⟳</span> {EN_CARGA}</p>}
        </div>
        <span className="met-cabeza-botones">
          <a className="boton-secundario" href="?presentar">▶ Modo presentación</a>
          <a className="boton-secundario" href={`${inicio}salud-datos`}>Salud de los datos</a>
          <a className="boton-secundario" href={inicio}>← Volver al globo</a>
        </span>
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
            <label className="met-select">
              <span>Región</span>
              <select value={region} onChange={(e) => setRegion(e.target.value)}>
                <option value="">Todas</option>
                {nombresRegion.map((r) => <option key={r} value={r}>{r}</option>)}
              </select>
            </label>
          </div>

          <Seccion titulo="Cobertura" nota="Lo que alguien puede preguntar hoy sin esperar una investigación nueva.">
            <div className="met-tiles">
              <Tile etiqueta="Comunas precargadas" valor={n(filas.length)}
                    detalle={`de ${datos.lentes.length} en total${EN_CARGA ? " · el resto de las ciudades, hoy cerca de las 17:00" : ""}`} />
              <Tile etiqueta="Personas que viven ahí" valor={corto(suma(filas, "poblacion"))} detalle="Censo 2024" />
              <Tile etiqueta="Registros oficiales leídos" valor={corto(suma(filas, "registros"))}
                    detalle={`${datos.fuentes.length} fuentes distintas`} />
              <Tile etiqueta="Comunas en el índice nacional" valor={n(datos.comunas_con_indice)}
                    detalle={`con ${datos.indice_fuentes} bases nacionales`} />
            </div>
          </Seccion>

          <Juego filas={filas} />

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
                      id: l.slug, etiqueta: l.comuna, valor: l.acciones_abiertas, href: enlaceGlobo(l),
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
                        id: l.slug, etiqueta: l.comuna, valor: l.multa_uta, href: enlaceGlobo(l),
                        detalle: [`${n(l.sancionatorios)} procesos sancionatorios`, `${n(l.sma_unidades)} unidades fiscalizables`],
                      }))} />
              <Barras titulo="Proyectos del SEIA por estado" unidad="proyectos" todas
                      filas={Object.entries(filas.reduce<Record<string, number>>((t, l) => {
                        for (const [k, v] of Object.entries(l.seia_por_estado)) t[k] = (t[k] ?? 0) + v;
                        return t;
                      }, {})).map(([k, v]) => ({ id: k, etiqueta: k, valor: v, detalle: [] }))} />
            </div>
          </Seccion>

          <Seccion titulo="Por región" nota="La suma de las comunas precargadas de cada región. La Metropolitana pesa más porque tiene el Gran Santiago completo.">
            <div className="met-tiles">
              <Tile etiqueta="Regiones con datos" valor={n(regiones.length)} detalle="de 16 regiones del país" />
              {[...regiones].sort((a, b) => b.acciones_abiertas - a.acciones_abiertas).slice(0, 3).map((g) => (
                <Tile key={g.nombre} etiqueta={g.nombre} valor={n(g.acciones_abiertas)}
                      detalle={`acciones abiertas en ${n(g.comunas)} ${g.comunas === 1 ? "comuna" : "comunas"}`} />
              ))}
            </div>
            <div className="met-dos">
              <Barras titulo="Acciones abiertas por región" unidad="acciones" todas filas={regiones.map((g) => filaGrupo(g, g.acciones_abiertas))} />
              <Barras titulo="Multas de la SMA por región" unidad="UTA" todas filas={regiones.map((g) => filaGrupo(g, g.multa_uta))} />
            </div>
            <TablaGrupos grupos={regiones} titulo="Región" />
          </Seccion>

          <Seccion titulo="Por ciudad" nota="Cada capital regional es una ciudad; las 34 comunas del Gran Santiago se suman como una sola.">
            <div className="met-dos">
              <Barras titulo="Personas que viven ahí" unidad="habitantes" filas={ciudades.map((g) => filaGrupo(g, g.poblacion))} />
              <Barras titulo="Proyectos en el SEIA por ciudad" unidad="proyectos" filas={ciudades.map((g) => filaGrupo(g, g.seia_proyectos))} />
            </div>
            <TablaGrupos grupos={ciudades} titulo="Ciudad" />
          </Seccion>

          <Seccion titulo="Cómo se reparte" nota="Qué parte del total pone cada región. Se muestran las 4 más grandes; el resto va en «Otras». Para comparar regiones entre sí, mejor las barras de arriba.">
            <div className="met-donas">
              <Dona titulo="Personas que viven ahí" unidad="habitantes" partes={regiones.map((g) => ({ nombre: g.nombre, valor: g.poblacion }))} />
              <Dona titulo="Acciones abiertas" unidad="acciones" partes={regiones.map((g) => ({ nombre: g.nombre, valor: g.acciones_abiertas }))} />
              <Dona titulo="Multas de la SMA" unidad="UTA" partes={regiones.map((g) => ({ nombre: g.nombre, valor: g.multa_uta }))} />
              <Dona titulo="Proyectos del SEIA por estado" unidad="proyectos" otras="Otros estados"
                    partes={Object.entries(filas.reduce<Record<string, number>>((s, l) => {
                      for (const [k, v] of Object.entries(l.seia_por_estado)) s[k] = (s[k] ?? 0) + v;
                      return s;
                    }, {})).map(([nombre, valor]) => ({ nombre, valor }))} />
            </div>
          </Seccion>

          <PorHabitante regiones={regiones} ciudades={ciudades} filas={filas} />

          <Verificacion filas={filas} regiones={regiones} pruebas={datos.pruebas} />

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

// ---------- juego «¿Cuál tiene más?» ----------

interface Pregunta { titulo: string; valor: (l: Lente) => number | null; formato: (x: number) => string; fuente: string }
const PREGUNTAS: Pregunta[] = [
  { titulo: "¿Cuál tiene más multas de la SMA por habitante?", valor: (l) => (l.poblacion ? l.multa_uta / l.poblacion * 1e4 : null),
    formato: (x) => `${decimal.format(x)} UTA por 10 mil hab.`, fuente: "SMA y Censo 2024" },
  { titulo: "¿Cuál tiene más proyectos en el SEIA por habitante?", valor: (l) => (l.poblacion ? l.seia_proyectos / l.poblacion * 1e4 : null),
    formato: (x) => `${decimal.format(x)} proyectos por 10 mil hab.`, fuente: "SEIA y Censo 2024" },
  { titulo: "¿Dónde hay más acciones abiertas hoy?", valor: (l) => l.acciones_abiertas,
    formato: (x) => `${n(x)} acciones abiertas`, fuente: "SEIA (en calificación) y SMA (en curso)" },
  { titulo: "¿Cuál tiene más procesos sancionatorios por cada 100 unidades fiscalizables?",
    valor: (l) => (l.sma_unidades ? l.sancionatorios / l.sma_unidades * 100 : null),
    formato: (x) => `${decimal.format(x)} por 100 unidades`, fuente: "SMA (SNIFA)" },
  { titulo: "¿Cuál tiene más habitantes?", valor: (l) => l.poblacion || null, formato: (x) => `${n(x)} habitantes`, fuente: "Censo 2024 (INE)" },
  { titulo: "¿Cuál tiene más proyectos en calificación (donde todavía se puede opinar)?", valor: (l) => l.en_calificacion,
    formato: (x) => `${n(x)} en calificación`, fuente: "SEIA" },
];
const RECORD = "lqv-metricas-record";

interface Ronda { p: Pregunta; a: Lente; b: Lente }

function nuevaRonda(filas: Lente[], antes?: Ronda): Ronda | null {
  for (let intento = 0; intento < 60; intento++) {
    const p = PREGUNTAS[Math.floor(Math.random() * PREGUNTAS.length)];
    if (antes && p === antes.p && PREGUNTAS.length > 1 && intento < 30) continue;
    const con = filas.filter((l) => (p.valor(l) ?? 0) > 0);
    if (con.length < 2) continue;
    const a = con[Math.floor(Math.random() * con.length)];
    const b = con[Math.floor(Math.random() * con.length)];
    const va = p.valor(a)!, vb = p.valor(b)!;
    // sin empates ni casi empates: la diferencia tiene que notarse (al menos 10%)
    if (a.slug === b.slug || Math.abs(va - vb) / Math.max(va, vb) < 0.1) continue;
    return { p, a, b };
  }
  return null;
}

/** Dos comunas, una pregunta: la persona elige y se revela el dato con su fuente. Puntaje, racha y récord. */
function Juego({ filas }: { filas: Lente[] }) {
  const [ronda, setRonda] = useState<Ronda | null>(() => nuevaRonda(filas));
  const [elegida, setElegida] = useState<string>();
  const [puntos, setPuntos] = useState({ bien: 0, jugadas: 0, racha: 0 });
  const [record, setRecord] = useState(() => Number(localStorage.getItem(RECORD) || 0));
  useEffect(() => { setRonda(nuevaRonda(filas)); setElegida(undefined); }, [filas]);
  if (!ronda) return null;
  const { p, a, b } = ronda;
  const ganadora = p.valor(a)! > p.valor(b)! ? a.slug : b.slug;
  const acerto = elegida === ganadora;
  const elegir = (slug: string) => {
    if (elegida) return;
    setElegida(slug);
    const bien = slug === ganadora;
    const racha = bien ? puntos.racha + 1 : 0;
    setPuntos({ bien: puntos.bien + (bien ? 1 : 0), jugadas: puntos.jugadas + 1, racha });
    if (racha > record) { setRecord(racha); localStorage.setItem(RECORD, String(racha)); }
  };
  const siguiente = () => { setRonda(nuevaRonda(filas, ronda)); setElegida(undefined); };
  return (
    <section className="met-seccion met-juego" aria-live="polite">
      <div className="met-juego-cabeza">
        <h2>¿Cuál tiene más?</h2>
        <p className="met-juego-marcador">
          <span><strong>{puntos.bien}</strong> de {puntos.jugadas}</span>
          <span>Racha <strong>{puntos.racha}</strong>{puntos.racha >= 3 ? " 🔥" : ""}</span>
          <span>Récord <strong>{record}</strong></span>
        </p>
      </div>
      <p className="met-juego-pregunta">{p.titulo}</p>
      <div className="met-juego-opciones">
        {[a, b].map((l) => {
          const estado = !elegida ? "" : l.slug === ganadora ? " gana" : l.slug === elegida ? " pierde" : " revelada";
          return (
            <button key={l.slug} type="button" className={`met-juego-opcion${estado}`} onClick={() => elegir(l.slug)}
                    disabled={!!elegida} aria-pressed={elegida === l.slug}>
              <span className="met-juego-comuna">{l.comuna}</span>
              <span className="met-juego-region">{l.region}</span>
              {elegida && <span className="met-juego-dato">{p.formato(p.valor(l)!)}</span>}
            </button>
          );
        })}
      </div>
      {elegida ? (
        <div className="met-juego-resultado">
          <p className={acerto ? "met-juego-bien" : "met-juego-mal"}>
            <span aria-hidden="true">{acerto ? "✓" : "✕"}</span> {acerto ? "¡Bien!" : "No esta vez."}{" "}
            {(ganadora === a.slug ? a : b).comuna} tiene {decimal.format(Math.max(p.valor(a)!, p.valor(b)!) / Math.min(p.valor(a)!, p.valor(b)!))} veces más.
            <small> Fuente: {p.fuente}.</small>
            <span className="met-juego-links">
              Ver en el globo: <a href={enlaceGlobo(a)}>{a.comuna}</a> · <a href={enlaceGlobo(b)}>{b.comuna}</a>
            </span>
          </p>
          <button type="button" className="met-boton" onClick={siguiente} autoFocus>Siguiente →</button>
        </div>
      ) : (
        <p className="met-nota">Toca la comuna que crees. Juega con las comunas del filtro de arriba.</p>
      )}
    </section>
  );
}

interface Parte { nombre: string; valor: number }
const SLOTS = 4; // 4 con nombre + «Otras»: validado con la skill dataviz (claro y oscuro, también el cierre de la dona)

/** Dona de una sola distribución: las 4 partes más grandes y el resto en «Otras». Leyenda con nombre, valor y %,
 *  así el color nunca es la única pista. Al pasar el mouse (o con el teclado en la leyenda) se destaca una parte. */
function Dona({ titulo, unidad, partes, otras = "Otras" }: { titulo: string; unidad: string; partes: Parte[]; otras?: string }) {
  const [activa, setActiva] = useState<string>();
  const orden = partes.filter((x) => x.valor > 0).sort((a, b) => b.valor - a.valor);
  const total = orden.reduce((s, x) => s + x.valor, 0);
  const visibles: (Parte & { clase: string })[] = orden.slice(0, SLOTS).map((x, i) => ({ ...x, clase: `met-cat-${i + 1}` }));
  const resto = orden.slice(SLOTS);
  if (resto.length) visibles.push({ nombre: resto.length === 1 ? resto[0].nombre : `${otras} (${resto.length})`,
                                    valor: resto.reduce((s, x) => s + x.valor, 0), clase: "met-cat-otras" });
  const R = 52, C = 2 * Math.PI * R, HUECO = visibles.length > 1 ? 2 : 0;
  let acumulado = 0;
  const foco = visibles.find((x) => x.nombre === activa);
  return (
    <figure className="met-dona">
      <figcaption>{titulo} <small>({unidad})</small></figcaption>
      {total === 0 ? <p className="met-nota">Sin datos en este grupo.</p> : (
        <div className="met-dona-cuerpo">
          <svg viewBox="0 0 140 140" role="img" aria-label={`${titulo}: ${visibles.map((x) => `${x.nombre} ${pct(x.valor, total)}%`).join(", ")}`}
               onMouseLeave={() => setActiva(undefined)}>
            <g transform="rotate(-90 70 70)">
              {visibles.map((x) => {
                const largo = (x.valor / total) * C;
                const arco = <circle key={x.nombre} className={`met-dona-arco ${x.clase}${activa && activa !== x.nombre ? " tenue" : ""}`}
                                     cx="70" cy="70" r={R} strokeDasharray={`${Math.max(0.5, largo - HUECO)} ${C}`}
                                     strokeDashoffset={-acumulado} onMouseEnter={() => setActiva(x.nombre)} />;
                acumulado += largo;
                return arco;
              })}
            </g>
            <text x="70" y="66" className="met-dona-centro">{foco ? `${pct(foco.valor, total)}%` : corto(total)}</text>
            <text x="70" y="84" className="met-dona-sub">{foco ? foco.nombre.slice(0, 18) : "total"}</text>
          </svg>
          <ul className="met-leyenda">
            {visibles.map((x) => (
              <li key={x.nombre} tabIndex={0} className={activa === x.nombre ? "activa" : ""}
                  onMouseEnter={() => setActiva(x.nombre)} onMouseLeave={() => setActiva(undefined)}
                  onFocus={() => setActiva(x.nombre)} onBlur={() => setActiva(undefined)}>
                <span className={`met-muestra ${x.clase}`} aria-hidden="true" />
                <span className="met-leyenda-nombre">{x.nombre}</span>
                <span className="met-leyenda-valor">{pct(x.valor, total)}% <small>· {corto(x.valor)}</small></span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </figure>
  );
}

/** Métricas realistas: por habitante y como tasa, para comparar una región chica con la Metropolitana. */
function PorHabitante({ regiones, ciudades, filas }: { regiones: Grupo[]; ciudades: Grupo[]; filas: Lente[] }) {
  const pob = suma(filas, "poblacion");
  const total = { acciones: suma(filas, "acciones_abiertas"), proyectos: suma(filas, "seia_proyectos"),
                  aprobados: suma(filas, "seia_aprobados"), multas: suma(filas, "multa_uta"),
                  sancionatorios: suma(filas, "sancionatorios"), unidades: suma(filas, "sma_unidades") };
  const fila = (g: Grupo, valor: number, extra: string): Fila => ({ id: g.nombre, etiqueta: g.nombre, valor,
    detalle: [extra, `${n(g.comunas)} ${g.comunas === 1 ? "comuna" : "comunas"} · ${corto(g.poblacion)} habitantes`] });
  return (
    <Seccion titulo="En proporción a la población"
             nota="Los totales favorecen a la región más poblada. Estas tasas comparan en igualdad: por habitante o por unidad fiscalizada. Ojo: la población es la de las comunas precargadas de cada región, no la de toda la región.">
      <div className="met-tiles">
        <Tile etiqueta="Acciones abiertas por 100 mil hab." valor={decimal.format(tasa(total.acciones, pob, 1e5))} destacado
              detalle={`${n(total.acciones)} acciones · ${corto(pob)} habitantes`} />
        <Tile etiqueta="Proyectos SEIA por 10 mil hab." valor={decimal.format(tasa(total.proyectos, pob, 1e4))}
              detalle={`${pct(total.aprobados, total.proyectos)}% aprobados`} />
        <Tile etiqueta="Multas por 10 mil hab." valor={`${decimal.format(tasa(total.multas, pob, 1e4))} UTA`} detalle="lo cursado por la SMA" />
        <Tile etiqueta="Sancionatorios por 100 unidades SMA" valor={decimal.format(tasa(total.sancionatorios, total.unidades, 100))}
              detalle={`${n(total.sancionatorios)} procesos en ${n(total.unidades)} unidades`} />
      </div>
      <div className="met-dos">
        <Barras titulo="Acciones abiertas por 100 mil habitantes, por región" unidad="por 100 mil hab." todas
                filas={regiones.map((g) => fila(g, tasa(g.acciones_abiertas, g.poblacion, 1e5), `${n(g.acciones_abiertas)} acciones abiertas`))} />
        <Barras titulo="Multas por 10 mil habitantes, por región" unidad="UTA por 10 mil hab." todas
                filas={regiones.map((g) => fila(g, tasa(g.multa_uta, g.poblacion, 1e4), `${n(g.multa_uta)} UTA en total`))} />
        <Barras titulo="Sancionatorios por cada 100 unidades fiscalizables, por región" unidad="por 100 unidades" todas
                filas={regiones.map((g) => fila(g, tasa(g.sancionatorios, g.sma_unidades, 100), `${n(g.sancionatorios)} procesos en ${n(g.sma_unidades)} unidades`))} />
        <Barras titulo="Proyectos SEIA por 10 mil habitantes, por ciudad" unidad="por 10 mil hab."
                filas={ciudades.map((g) => fila(g, tasa(g.seia_proyectos, g.poblacion, 1e4), `${n(g.seia_proyectos)} proyectos · ${pct(g.seia_aprobados, g.seia_proyectos)}% aprobados`))} />
      </div>
    </Seccion>
  );
}

function filaGrupo(g: Grupo, valor: number): Fila {
  return { id: g.nombre, etiqueta: g.nombre, valor, detalle: [
    `${n(g.comunas)} ${g.comunas === 1 ? "comuna" : "comunas"} · ${corto(g.poblacion)} habitantes`,
    `${n(g.en_calificacion)} en calificación · ${n(g.sancionatorios_en_curso)} sancionatorios en curso`,
    `${pct(g.certeza.verificado, datosCerteza(g.certeza))}% de los datos verificados (✔)`,
  ] };
}

function TablaGrupos({ grupos, titulo }: { grupos: Grupo[]; titulo: string }) {
  const lista = [...grupos].sort((a, b) => b.acciones_abiertas - a.acciones_abiertas || b.poblacion - a.poblacion);
  return (
    <div className="met-tabla-caja">
      <table className="met-tabla">
        <thead>
          <tr>
            <th>{titulo}</th><th className="num">Comunas</th><th className="num">Población</th>
            <th className="num">Acciones abiertas</th><th className="num">Proyectos SEIA</th>
            <th className="num">Sancionatorios</th><th className="num">Multas (UTA)</th><th className="num">Datos ✔</th>
          </tr>
        </thead>
        <tbody>
          {lista.map((g) => (
            <tr key={g.nombre}>
              <td>{g.nombre}</td><td className="num">{n(g.comunas)}</td><td className="num">{n(g.poblacion)}</td>
              <td className="num">{n(g.acciones_abiertas)}</td><td className="num">{n(g.seia_proyectos)}</td>
              <td className="num">{n(g.sancionatorios)}</td><td className="num">{n(g.multa_uta)}</td>
              <td className="num">{pct(g.certeza.verificado, datosCerteza(g.certeza))}%</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const CALCULOS = [
  { que: "Acciones abiertas", como: "Proyectos en calificación ambiental + procesos sancionatorios en curso", fuente: "SEIA y SMA" },
  { que: "Proyectos en calificación", como: "Proyectos del SEIA cuyo estado es «En calificación»: todavía se puede opinar", fuente: "SEIA" },
  { que: "Sancionatorios en curso", como: "Procesos de la SMA de las unidades de la comuna cuyo estado empieza con «En curso»", fuente: "SMA (SNIFA)" },
  { que: "Multas", como: "Suma de las multas cursadas por la SMA, en UTA", fuente: "SMA" },
  { que: "Población", como: "Habitantes de la comuna", fuente: "Censo 2024 (INE)" },
  { que: "Región y ciudad", como: "Cada capital es una ciudad; las 34 comunas del Gran Santiago cuentan como una", fuente: "Tabla de capitales (Censo 2024)" },
  { que: "Certeza de un dato", como: "✔ sale tal cual de la fuente oficial · ≈ se calculó o aproximó (por ejemplo, la distancia a un punto) · ? la fuente no lo confirma", fuente: "Cada dato precargado" },
  { que: "Citas de la explicación", como: "Una cita solo llega a la persona si el texto está literal en la fuente que se leyó; las cifras no toleran ni un dígito de diferencia", fuente: "hif/verify.py" },
];

function Verificacion({ filas, regiones, pruebas }: { filas: Lente[]; regiones: Grupo[]; pruebas: Datos["pruebas"] }) {
  const c = filas.reduce<Certeza>((t, l) => ({ verificado: t.verificado + l.certeza.verificado,
    aproximado: t.aproximado + l.certeza.aproximado, sin_confirmar: t.sin_confirmar + l.certeza.sin_confirmar }),
    { verificado: 0, aproximado: 0, sin_confirmar: 0 });
  const total = datosCerteza(c);
  const niveles = [
    { id: "verificado", etiqueta: "✔ Verificado", valor: c.verificado, detalle: ["Sale tal cual de la fuente oficial"] },
    { id: "aproximado", etiqueta: "≈ Aproximado", valor: c.aproximado, detalle: ["Calculado o aproximado a partir de la fuente"] },
    { id: "sin_confirmar", etiqueta: "? Sin confirmar", valor: c.sin_confirmar, detalle: ["La fuente no lo confirma: la app lo dice"] },
  ];
  return (
    <Seccion titulo="Cómo verificamos" nota="Cada dato precargado lleva su nivel de certeza, y el código se revisa con pruebas automáticas antes de cada cambio.">
      <div className="met-tiles">
        <Tile etiqueta="Datos con nivel de certeza" valor={corto(total)} detalle={`en ${n(filas.length)} comunas`} />
        <Tile etiqueta="Verificados (✔)" valor={`${pct(c.verificado, total)}%`} detalle={`${corto(c.verificado)} datos`} destacado />
        <Tile etiqueta="Aproximados (≈)" valor={`${pct(c.aproximado, total)}%`} detalle={`${corto(c.aproximado)} datos`} />
        {pruebas
          ? <Tile etiqueta="Pruebas automáticas" valor={n(pruebas.total)} detalle={`en ${n(pruebas.archivos)} archivos de pytest`} />
          : <Tile etiqueta="Sin confirmar (?)" valor={`${pct(c.sin_confirmar, total)}%`} detalle={`${corto(c.sin_confirmar)} datos`} />}
      </div>
      <div className="met-dos">
        <Barras titulo="Datos precargados por nivel de certeza" unidad="datos" todas orden="fijo" filas={niveles} />
        <Barras titulo="Datos verificados (✔) por región" unidad="%" todas
                filas={regiones.map((g) => ({ id: g.nombre, etiqueta: g.nombre, valor: pct(g.certeza.verificado, datosCerteza(g.certeza)),
                  detalle: [`${n(g.certeza.verificado)} de ${n(datosCerteza(g.certeza))} datos`] }))} />
      </div>
      {pruebas && (
        <Barras titulo="Pruebas automáticas por área" unidad="pruebas" todas
                filas={Object.entries(pruebas.por_area).map(([area, cuantas]) => ({ id: area, etiqueta: area, valor: cuantas, detalle: [] }))} />
      )}
      <div className="met-tabla-caja">
        <table className="met-tabla">
          <thead><tr><th>Número</th><th>Cómo se calcula</th><th>De dónde sale</th></tr></thead>
          <tbody>
            {CALCULOS.map((x) => <tr key={x.que}><td><strong>{x.que}</strong></td><td>{x.como}</td><td>{x.fuente}</td></tr>)}
          </tbody>
        </table>
      </div>
    </Seccion>
  );
}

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

interface Fila { id: string; etiqueta: string; valor: number; detalle: string[]; href?: string }

/** Barras horizontales de una sola serie (un color), de mayor a menor, con el valor en la punta y el detalle al
 *  pasar el mouse o con el teclado. */
function Barras({ titulo, unidad, filas, todas: siempreTodas, orden: modo }: { titulo: string; unidad: string; filas: Fila[]; todas?: boolean; orden?: "fijo" }) {
  const [todas, setTodas] = useState(false);
  const [tip, setTip] = useState<{ x: number; y: number; f: Fila }>();
  const orden = [...filas].filter((f) => f.valor > 0).sort((a, b) => (modo === "fijo" ? 0 : b.valor - a.valor));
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
            <span className="met-barra-nombre">{f.href ? <a href={f.href} title={`Ver ${f.etiqueta} en el globo`}>{f.etiqueta}</a> : f.etiqueta}</span>
            <span className="met-barra-pista">
              <span className="met-barra" style={{ width: `${(f.valor / max) * 100}%` }} />
              <span className="met-barra-valor">{Number.isInteger(f.valor) ? corto(f.valor) : decimal.format(f.valor)}</span>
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
          <span>{Number.isInteger(tip.f.valor) ? n(tip.f.valor) : decimal.format(tip.f.valor)} {unidad}</span>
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
                  {c.num ? n(l[c.k] as number) : c.k === "comuna" ? <a href={enlaceGlobo(l)}>{l.comuna}</a> : String(l[c.k])}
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

// ---------- modo presentación (/metricas?presentar): las cifras de los cuatro casos, a pantalla completa ----------

interface Medida { etiqueta: string; valor: (l: Lente) => number; formato: (x: number) => string; fuente: string; extra?: (l: Lente) => string }
const MEDIDAS: Record<string, Medida> = {
  seia_hab: { etiqueta: "proyectos en el SEIA por cada 10 mil habitantes", valor: (l) => tasa(l.seia_proyectos, l.poblacion, 1e4),
              formato: (x) => decimal.format(x), fuente: "SEIA y Censo 2024", extra: (l) => `${n(l.seia_proyectos)} proyectos para ${n(l.poblacion)} habitantes` },
  multas_hab: { etiqueta: "UTA en multas de la SMA por cada 10 mil habitantes", valor: (l) => tasa(l.multa_uta, l.poblacion, 1e4),
                formato: (x) => decimal.format(x), fuente: "SMA y Censo 2024", extra: (l) => `${n(l.multa_uta)} UTA en ${n(l.sancionatorios)} procesos sancionatorios` },
  en_calificacion: { etiqueta: "proyectos en calificación ambiental: todavía se puede opinar", valor: (l) => l.en_calificacion,
                     formato: (x) => n(x), fuente: "SEIA", extra: (l) => `y ${n(l.sancionatorios_en_curso)} sancionatorios en curso en la SMA` },
  acciones: { etiqueta: "acciones abiertas hoy: proyectos para opinar y sancionatorios en curso", valor: (l) => l.acciones_abiertas,
              formato: (x) => n(x), fuente: "SEIA y SMA", extra: (l) => `${n(l.en_calificacion)} en calificación · ${n(l.sancionatorios_en_curso)} sancionatorios en curso` },
  desocupadas: { etiqueta: "viviendas desocupadas según el Censo 2024", valor: (l) => l.viviendas_desocupadas, formato: (x) => n(x),
                 fuente: "Censo 2024 (INE)", extra: (l) => `el ${decimal.format(tasa(l.viviendas_desocupadas, l.viviendas, 100))}% de sus ${n(l.viviendas)} viviendas` },
  agua_derechos: { etiqueta: "derechos de agua otorgados en la comuna", valor: (l) => l.agua_derechos, formato: (x) => n(x),
                   fuente: "DGA", extra: (l) => `${n(l.agua_caudal_l_s)} litros por segundo en total` },
};
/** Para comparar con el promedio, la desocupación va en % (si no, gana la comuna con más viviendas). */
const COMPARA: Record<string, (l: Lente) => number> = { desocupadas: (l) => tasa(l.viviendas_desocupadas, l.viviendas, 100) };

interface Lamina { antetitulo: string; cifra: string; texto: string; contexto?: string; fuente?: string; href?: string; cta?: string }

/** Por caso, las dos medidas donde la comuna queda más arriba entre todas las precargadas: lo que más la distingue. */
function laminas(datos: Datos): Lamina[] {
  const todas = datos.lentes;
  const total = (k: keyof Lente) => todas.reduce((s, l) => s + (l[k] as number), 0);
  const salida: Lamina[] = [{
    antetitulo: `Barrioscopio · ${n(todas.length)} comunas`, cifra: n(total("acciones_abiertas")),
    texto: "acciones abiertas hoy en las comunas precargadas: proyectos donde todavía se puede opinar y sancionatorios en curso",
    contexto: `${n(total("en_calificacion"))} proyectos en calificación · ${n(total("sancionatorios_en_curso"))} sancionatorios en curso${EN_CARGA ? `. ${EN_CARGA}` : ""}`,
    fuente: "SEIA y SMA",
  }];
  for (const [slug, caso] of Object.entries(CASOS)) {
    const l = todas.find((x) => x.slug === slug);
    if (!l) continue;
    for (const clave of caso.medidas) {
      const m = MEDIDAS[clave];
      const compara = COMPARA[clave] ?? m.valor;
      const v = compara(l);
      const valores = todas.map(compara);
      const puesto = 1 + valores.filter((x) => x > v).length;
      const promedio = valores.reduce((s, x) => s + x, 0) / valores.length;
      const veces = promedio ? v / promedio : 0;
      const contexto = [m.extra?.(l), puesto <= 10 ? `${puesto}ª de ${todas.length} comunas` : "",
                        veces >= 1.3 ? `${decimal.format(veces)} veces el promedio de las ${todas.length}` : ""].filter(Boolean).join(" · ");
      salida.push({ antetitulo: `${l.comuna} · ${caso.tema}`, cifra: m.formato(m.valor(l)), texto: m.etiqueta, contexto,
                    fuente: m.fuente, href: enlaceGlobo(l), cta: `Ver ${l.comuna} en el globo →` });
    }
  }
  salida.push({
    antetitulo: "Barrioscopio", cifra: "A tiempo",
    texto: "El problema no es que la información no exista. Es que llega después del plazo.",
    contexto: "Una pregunta y, en minutos, qué viene, cómo se portó esa empresa, qué plazo corre y un borrador listo para enviar.",
    href: import.meta.env.BASE_URL, cta: "Probar en el globo →",
  });
  return salida;
}

const SEGUNDOS = 8;

function Presentacion({ datos }: { datos: Datos }) {
  const lista = useMemo(() => laminas(datos), [datos]);
  const [i, setI] = useState(0);
  const [pausa, setPausa] = useState(false);
  const ir = (d: number) => setI((x) => (x + d + lista.length) % lista.length);
  useEffect(() => {
    if (pausa) return;
    const t = window.setTimeout(() => ir(1), SEGUNDOS * 1000);
    return () => window.clearTimeout(t);
  }, [i, pausa, lista.length]);
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if (e.key === "ArrowRight" || e.key === "PageDown") ir(1);
      else if (e.key === "ArrowLeft" || e.key === "PageUp") ir(-1);
      else if (e.key === " ") { e.preventDefault(); setPausa((p) => !p); }
      else if (e.key === "Escape" && !document.fullscreenElement) window.location.search = "";
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, [lista.length]);
  const l = lista[i];
  return (
    <div className="met-pres">
      <div className="met-pres-barra">
        <a href="?" className="met-pres-boton">← Métricas</a>
        <span className="met-pres-puntos" role="tablist" aria-label="Láminas">
          {lista.map((x, k) => (
            <button key={k} type="button" role="tab" aria-selected={k === i} aria-label={`Lámina ${k + 1}: ${x.antetitulo}`}
                    className={k === i ? "activo" : ""} onClick={() => setI(k)} />
          ))}
        </span>
        <span>
          <button type="button" className="met-pres-boton" onClick={() => setPausa(!pausa)}>{pausa ? "▶ Seguir" : "❚❚ Pausa"}</button>
          <button type="button" className="met-pres-boton" onClick={() => document.documentElement.requestFullscreen?.()}>⛶ Pantalla completa</button>
        </span>
      </div>
      <article key={i} className="met-pres-lamina" aria-live="polite">
        <p className="met-pres-antetitulo">{l.antetitulo}</p>
        <p className="met-pres-cifra">{l.cifra}</p>
        <p className="met-pres-texto">{l.texto}</p>
        {l.contexto && <p className="met-pres-contexto">{l.contexto}</p>}
        <p className="met-pres-pie">
          {l.fuente && <small>Fuente: {l.fuente}</small>}
          {l.href && <a className="met-boton" href={l.href}>{l.cta}</a>}
        </p>
      </article>
      {!pausa && <div key={`p${i}`} className="met-pres-progreso" style={{ animationDuration: `${SEGUNDOS}s` }} />}
      <p className="met-pres-ayuda">← → para cambiar · espacio para pausar · Esc para salir</p>
    </div>
  );
}
