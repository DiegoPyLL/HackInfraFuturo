import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import {
  carta, cuerpoPlan, dejarMensaje, descargar, enlaceReporte, faltanPersonales, fechaLarga, guardarDatos, guardarTramites,
  habilesHasta, hoyIso, ics, imprimirCarta, leerDatos, leerTramites, mailto, nuevoTramite, pedirPermisoAviso, pedirPlan,
  pendientes, puedeAvisar, sectorDe, whatsapp,
  type DatosPersonales, type Paso, type PlanAccion, type TipoPaso, type Tramite,
} from "../actuar";
import type { Estado } from "../estado";
import type { Hallazgo } from "../tipos";
import "./actuar.css";
import { Desplegable } from "./Recorrido";

const TIPO: Record<TipoPaso, string> = {
  denuncia: "Denuncia", reclamo: "Reclamo", solicitud: "Pregunta formal", participacion: "Participa",
  reunion: "Reunión", prevencion: "Prepárate",
};
const VISIBLES = 3;

/** Lo que pidió AnIA con `tomar_accion`: abrir la sección o un paso, y sumar a su carta lo que contó la persona. */
export interface PedidoAccion { inv: string; paso: string; detalles: string; n: number }

interface Props {
  s: Estado;
  hallazgos: Hallazgo[];
  pregunta: string;
  pedido?: PedidoAccion;
}

/** «Toma acción»: después del reporte, qué hacer, ante quién, por qué canal y en qué plazo, con la carta lista. */
export function Actuar({ s, hallazgos, pregunta, pedido }: Props) {
  const [plan, setPlan] = useState<PlanAccion>();
  const [error, setError] = useState("");
  const [todos, setTodos] = useState(false);
  const [datos, setDatos] = useState<DatosPersonales>(leerDatos);
  const [recordar, setRecordar] = useState(() => !!localStorage.getItem("hif.actuar.datos"));

  const cuerpo = useMemo(() => cuerpoPlan(s, hallazgos), [s, hallazgos]);
  const clave = JSON.stringify(cuerpo);
  useEffect(() => {
    const control = new AbortController();
    setError("");
    pedirPlan(cuerpo, control.signal).then(setPlan).catch((e) => {
      if (!control.signal.aborted) setError((e as Error).message);
    });
    return () => control.abort();
  }, [clave]); // eslint-disable-line react-hooks/exhaustive-deps

  const cambiarDatos = (d: DatosPersonales) => {
    setDatos(d);
    if (recordar) guardarDatos(d);
  };
  const cambiarRecordar = (si: boolean) => {
    setRecordar(si);
    guardarDatos(si ? datos : null);
  };

  const seccion = useRef<HTMLElement>(null);
  // AnIA abrió la sección o un paso: si el paso está más abajo de los visibles, se muestran todos
  useEffect(() => {
    if (!pedido || !plan) return;
    const i = plan.pasos.findIndex((p) => p.id === pedido.paso);
    if (i >= VISIBLES) setTodos(true);
    if (i < 0) seccion.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [pedido?.n, plan]); // eslint-disable-line react-hooks/exhaustive-deps

  const lugar = s.lugar?.nombre ?? plan?.lugar ?? "";
  const comuna = s.lugar?.comuna ?? plan?.comuna ?? "";
  const sector = sectorDe(s.lugar, datos);
  const pasos = plan?.pasos ?? [];
  const visibles = todos ? pasos : pasos.slice(0, VISIBLES);

  return (
    <section className="actuar" aria-labelledby="titulo-actuar" ref={seccion}>
      <header className="actuar-cabeza">
        <p className="antetitulo">Toma acción</p>
        <h3 id="titulo-actuar">Qué puedes hacer ahora</h3>
        <p className="nota">{plan?.aviso ?? "Armando los pasos con los canales oficiales…"}</p>
      </header>

      <MisTramites />

      {error && <p className="aviso aviso-error">No pudimos armar los pasos: {error}</p>}
      {!plan && !error && <><p className="esqueleto" /><p className="esqueleto corto" /></>}

      {plan && (
        <>
          <DatosVista datos={datos} onDatos={cambiarDatos} recordar={recordar} onRecordar={cambiarRecordar} />
          <ol className="pasos-accion">
            {visibles.map((p, i) => (
              <PasoVista key={p.id} p={p} n={i + 1} datos={datos} onDatos={cambiarDatos} comuna={comuna} sector={sector}
                         lugar={lugar} pregunta={pregunta} abiertoInicial={false}
                         pedido={pedido?.paso === p.id ? pedido : undefined} />
            ))}
          </ol>
          {pasos.length > VISIBLES && (
            <button type="button" className="boton-detalle" aria-expanded={todos} onClick={() => setTodos(!todos)}>
              {todos ? "Ver menos pasos" : `Ver los ${pasos.length} pasos`}
            </button>
          )}
          {/* lo que no es el paso a paso va plegado: abierto, duplicaba el alto de la sección */}
          <Plegable titulo="Suma a tus vecinos"><Compartir lugar={lugar} pregunta={pregunta} /></Plegable>
          <Plegable titulo="Deja un mensaje a los vecinos"><MensajeVecinos s={s} /></Plegable>
          <Plegable titulo="¿Es una emergencia?">
            <p className="actuar-emergencias">
              {plan.emergencias.map((e) => (
                <a key={e.numero} href={`tel:${e.numero}`} className="chip chip-tel">{e.numero} · {e.nombre}</a>
              ))}
            </p>
          </Plegable>
        </>
      )}
    </section>
  );
}

/** Un bloque secundario de «Toma acción», cerrado hasta que la persona lo abre. */
function Plegable({ titulo, children }: { titulo: string; children: ReactNode }) {
  const [abierto, setAbierto] = useState(false);
  return (
    <div className="actuar-plegable">
      <button type="button" className="actuar-plegable-cabeza" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
        {titulo}
        <svg className="pliegue-flecha" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
      <Desplegable abierto={abierto}><div className="actuar-plegable-cuerpo">{children}</div></Desplegable>
    </div>
  );
}

// ---------- tus datos ----------

function DatosVista({ datos, onDatos, recordar, onRecordar }: {
  datos: DatosPersonales; onDatos: (d: DatosPersonales) => void; recordar: boolean; onRecordar: (si: boolean) => void;
}) {
  const campo = (k: keyof DatosPersonales, etiqueta: string, tipo = "text", auto = "") => (
    <label className="campo">
      <span>{etiqueta}</span>
      <input type={tipo} value={datos[k]} autoComplete={auto} onChange={(e) => onDatos({ ...datos, [k]: e.target.value })} />
    </label>
  );
  const listos = Object.values(datos).filter((x) => x.trim()).length;
  return (
    <details className="actuar-datos">
      <summary>
        <span>Tus datos para firmar las cartas <small>(opcional)</small></span>
        <small className="sello sello-neutro">{listos ? `${listos} de 5 listos` : "no salen de este navegador"}</small>
      </summary>
      <div className="actuar-datos-cuerpo">
        <p className="nota">Se ponen en las cartas aquí mismo. No los enviamos a ningún servidor.</p>
        <div className="campos">
          {campo("nombre", "Nombre completo", "text", "name")}
          {campo("rut", "RUT")}
          {campo("correo", "Correo (para la respuesta)", "email", "email")}
          {campo("telefono", "Teléfono", "tel", "tel")}
          {campo("direccion", "Dirección", "text", "street-address")}
        </div>
        <label className="casilla">
          <input type="checkbox" checked={recordar} onChange={(e) => onRecordar(e.target.checked)} />
          Recordarlos en este navegador
        </label>
      </div>
    </details>
  );
}

// ---------- un paso ----------

function PasoVista({ p, n, datos, onDatos, comuna, sector, lugar, pregunta, abiertoInicial, pedido }: {
  p: Paso; n: number; datos: DatosPersonales; onDatos: (d: DatosPersonales) => void; comuna: string; sector: string;
  lugar: string; pregunta: string; abiertoInicial: boolean; pedido?: PedidoAccion;
}) {
  const [abierto, setAbierto] = useState(abiertoInicial || !!pedido);
  const [detalles, setDetalles] = useState(pedido?.detalles ?? "");
  const li = useRef<HTMLLIElement>(null);
  // AnIA eligió este paso: se abre, se trae a la vista y, si la persona contó algo, entra a la carta
  useEffect(() => {
    if (!pedido) return;
    setAbierto(true);
    if (pedido.detalles) {
      setDetalles(pedido.detalles);
      setEditado((e) => (e === undefined ? e : `${e}\n\nDetalle de lo ocurrido: ${pedido.detalles}`));
    }
    setTimeout(() => li.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);
  }, [pedido?.n]); // eslint-disable-line react-hooks/exhaustive-deps
  const [editado, setEditado] = useState<string>();
  const [copiado, setCopiado] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [anotado, setAnotado] = useState<Tramite>();
  const [fecha, setFecha] = useState(hoyIso);
  const [folio, setFolio] = useState("");
  const c = p.canal;
  const generada = p.borrador ? carta(p, datos, comuna, undefined, detalles, sector) : "";
  const texto = editado ?? generada;
  const faltan = pendientes(texto);

  const copiar = async () => {
    await navigator.clipboard.writeText(texto);
    irAEnviar();
    setCopiado(true);
    setTimeout(() => setCopiado(false), 1800);
  };
  const anotar = () => {
    const t = nuevoTramite(p, lugar, fecha, folio);
    guardarTramites([t, ...leerTramites()]);
    setAnotado(t);
    setEnviando(false);
    setSalio(false);
  };

  // La persona fue a enviar (portal, correo, PDF o copió la carta): al volver a la pestaña le preguntamos si lo envió
  // y, con un «Sí», queda anotado con su plazo. Nada se envía por ella.
  const [salio, setSalio] = useState(false);
  const [volvio, setVolvio] = useState(false);
  const seguimiento = useRef<HTMLDivElement>(null);
  const irAEnviar = () => {
    if (anotado || p.tipo === "prevencion") return;
    setSalio(true);
    setVolvio(false);
  };
  useEffect(() => {
    if (!salio) return;
    const alVolver = () => {
      if (document.visibilityState !== "visible") return;
      setVolvio(true);
      setTimeout(() => seguimiento.current?.scrollIntoView({ behavior: "smooth", block: "center" }), 60);
    };
    document.addEventListener("visibilitychange", alVolver);
    return () => document.removeEventListener("visibilitychange", alVolver);
  }, [salio]);
  // los campos que faltaban al abrir el paso quedan a la vista mientras se escriben (si no, desaparecerían a la
  // primera letra); con todo listo, el recuadro lo confirma
  const [pedidos] = useState(() => faltanPersonales(datos));
  const faltanDatos = p.borrador && editado === undefined ? pedidos : [];
  const quedan = faltanDatos.filter((x) => !datos[x.clave].trim()).length;
  const invitacion = `${p.titulo}${lugar ? ` (${lugar})` : ""}. ${p.nota || "Si te pasa lo mismo, súmate: entre más vecinos, más peso."}`
    + `\nRevisa el reporte: ${enlaceReporte(lugar, pregunta)}`;

  return (
    <li className={`paso-accion urgencia-${p.urgencia}${pedido ? " paso-pedido" : ""}`} ref={li}>
      <button type="button" className="paso-cabeza" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
        <span className="paso-numero" aria-hidden>{n}</span>
        <span className="paso-titulos">
          <span className="paso-etiquetas">
            <small className={`sello paso-tipo paso-tipo-${p.tipo}`}>{TIPO[p.tipo]}</small>
            {p.urgencia === "alta" && <small className="sello sello-urgente">Primero esto</small>}
            {c.plazo?.dias && <small className="sello sello-neutro">responden en {c.plazo.dias} días hábiles</small>}
          </span>
          <strong>{p.titulo}</strong>
          <small className="paso-destinatario">{p.destinatario} · {c.modo}</small>
        </span>
        <svg className="pliegue-flecha" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>

      <Desplegable abierto={abierto}>
        <div className="paso-cuerpo">
          {p.por_que.length > 0 && (
            <div className="paso-bloque">
              <p className="antetitulo">Por qué</p>
              <ul className="paso-porque">
                {p.por_que.map((x) => (
                  <li key={x.texto}>
                    {x.verificado ? x.texto : <em>«{x.texto}»</em>}{" "}
                    {x.verificado
                      ? <a className="reporte-fuente" href={x.url || undefined} target="_blank" rel="noreferrer">✔ {x.fuente}</a>
                      : <small className="sello sello-neutro">declaración tuya · no verificada</small>}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="paso-bloque">
            <p className="antetitulo">Dónde y cómo</p>
            <div className="paso-canales">
              {c.web && <a className="boton-principal" href={c.web.url} target="_blank" rel="noreferrer" onClick={irAEnviar}>{c.web.etiqueta} ↗</a>}
              {c.formulario && <a className="boton-secundario" href={c.formulario} target="_blank" rel="noreferrer" onClick={irAEnviar}>Formulario (PDF) ↗</a>}
              {c.telefono && (
                <a className="boton-secundario" href={`tel:${c.telefono.numero}`}>
                  Llamar al {c.telefono.texto}{c.telefono.horario ? ` (${c.telefono.horario})` : ""}
                </a>
              )}
              {c.correo && <a className="boton-secundario" href={mailto(c.correo, p.asunto, texto)} onClick={irAEnviar}>Escribir a {c.correo}</a>}
              {c.buscar && (
                <a className="boton-secundario" href={c.buscar.url} target="_blank" rel="noreferrer"
                   title="Búsqueda web: no es un canal oficial">{c.buscar.etiqueta} ↗</a>
              )}
            </div>
            {c.presencial && <p className="nota">En persona: {c.presencial}</p>}
            {c.como && c.como.length > 0 && <ol className="paso-como">{c.como.map((x) => <li key={x}>{x}</li>)}</ol>}
          </div>

          {p.documentos.length > 0 && (
            <div className="paso-bloque">
              <p className="antetitulo">Lo que necesitas</p>
              <ul className="paso-porque">
                {p.documentos.map((d) => (
                  <li key={d.nombre}>
                    <strong>{d.nombre}</strong>{d.para_que ? `: ${d.para_que}` : ""}
                    {d.donde && <small> · {d.donde}</small>}
                    {d.url && <> <a href={d.url} target="_blank" rel="noreferrer">↗</a></>}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {(c.plazo || c.si_no_responden) && (
            <div className="paso-bloque paso-plazos">
              {c.plazo && (
                <p><strong>Plazo:</strong> {c.plazo.texto}{c.plazo.fundamento && <small> ({c.plazo.fundamento})</small>}</p>
              )}
              {c.si_no_responden && (
                <p>
                  <strong>Si no responden:</strong> {c.si_no_responden.texto}
                  {c.si_no_responden.url && <> <a href={c.si_no_responden.url} target="_blank" rel="noreferrer">{c.si_no_responden.organismo} ↗</a></>}
                </p>
              )}
            </div>
          )}

          {p.nota && <p className="aviso paso-nota">{p.nota}</p>}

          {p.borrador && (
            <div className="paso-bloque">
              <p className="antetitulo">Tu carta, lista para enviar</p>
              {faltanDatos.length > 0 && (
                <div className="carta-faltan">
                  <p className="nota">
                    {quedan === 0 ? "✓ Tus datos ya están en la carta." : `Para firmarla ${quedan === 1 ? "falta un dato tuyo" : `faltan ${quedan} datos tuyos`}.`}
                    {" "}No salen de este navegador y se usan en todas las cartas.
                  </p>
                  <div className="campos">
                    {faltanDatos.map((x) => (
                      <label className="campo" key={x.clave}>
                        <span>{x.etiqueta}</span>
                        <input type={x.tipo} autoComplete={x.auto || undefined} value={datos[x.clave]}
                               onChange={(e) => onDatos({ ...datos, [x.clave]: e.target.value })} />
                      </label>
                    ))}
                  </div>
                </div>
              )}
              <textarea className="paso-carta" value={texto} rows={12} aria-label={`Carta: ${p.asunto}`}
                        onChange={(e) => setEditado(e.target.value)} />
              {faltan.length > 0 && (
                <p className="nota">Completa lo que está entre corchetes: {faltan.slice(0, 4).join(", ")}{faltan.length > 4 ? "…" : ""}</p>
              )}
              <div className="paso-botones">
                <button type="button" className="boton-secundario" onClick={copiar}>{copiado ? "Copiada ✔" : "Copiar la carta"}</button>
                <a className="boton-secundario" href={mailto(c.correo ?? "", p.asunto, texto)} onClick={irAEnviar}>Abrir en mi correo</a>
                <button type="button" className="boton-secundario" onClick={() => { imprimirCarta(p.asunto, texto); irAEnviar(); }}>Descargar PDF</button>
                {p.colectivo && (
                  <a className="boton-secundario" href={whatsapp(invitacion)} target="_blank" rel="noreferrer">Invitar vecinos por WhatsApp</a>
                )}
                {editado !== undefined && (
                  <button type="button" className="enlace" onClick={() => setEditado(undefined)}>Volver a la carta original</button>
                )}
              </div>
            </div>
          )}

          {p.tipo !== "prevencion" && (
            <div className={`paso-bloque paso-seguimiento${salio && volvio ? " paso-pregunta" : ""}`} ref={seguimiento}>
              {anotado ? (
                <Anotado t={anotado} />
              ) : salio && !enviando ? (
                <div className="seguimiento-form" role="group" aria-label="¿Lo enviaste?">
                  <p className="seguimiento-pregunta">
                    <strong>¿Ya lo enviaste a {p.destinatario}?</strong>{" "}
                    {c.plazo?.dias ? `Si es así, anotamos que te deben responder en ${c.plazo.dias} días hábiles.` : "Si es así, lo anotamos en «Mis trámites»."}
                  </p>
                  <label className="campo"><span>N° de solicitud o folio (opcional)</span>
                    <input value={folio} onChange={(e) => setFolio(e.target.value)} />
                  </label>
                  <button type="button" className="boton-principal" onClick={anotar}>Sí, anótalo</button>
                  <button type="button" className="boton-secundario" onClick={() => setSalio(false)}>Todavía no</button>
                  <button type="button" className="enlace" onClick={() => setEnviando(true)}>Lo envié otro día</button>
                </div>
              ) : enviando ? (
                <div className="seguimiento-form">
                  <label className="campo"><span>¿Cuándo lo enviaste?</span>
                    <input type="date" value={fecha} max={hoyIso()} onChange={(e) => setFecha(e.target.value || hoyIso())} />
                  </label>
                  <label className="campo"><span>N° de solicitud o folio (opcional)</span>
                    <input value={folio} onChange={(e) => setFolio(e.target.value)} />
                  </label>
                  <button type="button" className="boton-principal" onClick={anotar}>Anotar</button>
                  <button type="button" className="enlace" onClick={() => { setEnviando(false); setFecha(hoyIso()); }}>Cancelar</button>
                </div>
              ) : (
                <button type="button" className="boton-secundario" onClick={() => setEnviando(true)}>
                  Ya lo envié: avísame del plazo
                </button>
              )}
            </div>
          )}
        </div>
      </Desplegable>
    </li>
  );
}

// ---------- recién anotado: recordatorios ----------

/** Lo que se ofrece apenas se anota un trámite: el recordatorio de calendario y, si se puede, un aviso del navegador. */
function Anotado({ t }: { t: Tramite }) {
  const [aviso, setAviso] = useState<"" | "listo" | "negado">(t.avisar ? "listo" : "");
  const avisar = async () => {
    if (!(await pedirPermisoAviso())) return setAviso("negado");
    guardarTramites(leerTramites().map((x) => (x.id === t.id ? { ...x, avisar: true } : x)));
    setAviso("listo");
  };
  const negadoAntes = puedeAvisar() && Notification.permission === "denied";
  return (
    <div className="anotado">
      <p className="nota">
        ✓ Lo anotamos en «Mis trámites»{t.folio ? ` (N° ${t.folio})` : ""}.
        {t.vence ? ` Te deben responder hasta el ${fechaLarga(t.vence)} (aprox.).` : ""}
      </p>
      {t.vence && (
        <div className="paso-botones">
          <button type="button" className="boton-principal" onClick={() => descargar(`plazo-${t.id}.ics`, ics(t), "text/calendar")}>
            Agregar el plazo a mi calendario
          </button>
          {puedeAvisar() && !negadoAntes && aviso === "" && (
            <button type="button" className="boton-secundario" onClick={avisar}>Avisarme en este navegador</button>
          )}
        </div>
      )}
      {aviso === "listo" && (
        <p className="nota">✓ Te avisaremos un día hábil antes y cuando venza, al abrir esta página. El calendario te avisa aunque no la abras.</p>
      )}
      {(aviso === "negado" || (negadoAntes && t.vence)) && (
        <p className="nota">El navegador no permite avisos de esta página: usa el recordatorio de calendario.</p>
      )}
    </div>
  );
}

// ---------- mis trámites ----------

function estadoTramite(t: Tramite): { texto: string; clase: string } {
  if (t.respondido) return { texto: "Te respondieron", clase: "bien" };
  if (!t.vence) return { texto: t.plazoTexto ?? "Sin plazo legal fijo: pregunta por tu número de ingreso.", clase: "neutro" };
  const faltan = habilesHasta(t.vence);
  if (faltan > 0) return { texto: `Faltan ${faltan} día${faltan === 1 ? "" : "s"} hábil${faltan === 1 ? "" : "es"} (hasta el ${fechaLarga(t.vence)})`, clase: "neutro" };
  if (faltan === 0) return { texto: "El plazo vence hoy", clase: "aviso" };
  return { texto: `Venció el ${fechaLarga(t.vence)}. ${t.escalar?.texto ?? "Pregunta por tu solicitud."}`, clase: "serio" };
}

function MisTramites() {
  const [lista, setLista] = useState<Tramite[]>(leerTramites);
  useEffect(() => {
    const leer = () => setLista(leerTramites());
    window.addEventListener("hif-tramites", leer);
    window.addEventListener("storage", leer);
    return () => {
      window.removeEventListener("hif-tramites", leer);
      window.removeEventListener("storage", leer);
    };
  }, []);
  if (!lista.length) return null;
  const cambiar = (id: string, f: (t: Tramite) => Tramite | null) =>
    guardarTramites(lista.map((t) => (t.id === id ? f(t) : t)).filter((t): t is Tramite => !!t));
  return (
    <div className="tramites">
      <p className="antetitulo">Mis trámites · {lista.length}</p>
      <ul>
        {lista.map((t) => {
          const e = estadoTramite(t);
          return (
            <li key={t.id} className={`tramite tramite-${e.clase}`}>
              <strong>{t.titulo}</strong>
              <small>{t.organismo}{t.lugar ? ` · ${t.lugar}` : ""} · enviado el {fechaLarga(t.enviado)}{t.folio ? ` · N° ${t.folio}` : ""}</small>
              <span className="tramite-estado">{e.texto}</span>
              {e.clase === "serio" && t.escalar?.url && (
                <a href={t.escalar.url} target="_blank" rel="noreferrer">Ir a reclamar ↗</a>
              )}
              <span className="tramite-botones">
                {t.vence && !t.respondido && (
                  <button type="button" className="enlace" onClick={() => descargar(`plazo-${t.id}.ics`, ics(t), "text/calendar")}>
                    Recordatorio en mi calendario
                  </button>
                )}
                {!t.respondido && <button type="button" className="enlace" onClick={() => cambiar(t.id, (x) => ({ ...x, respondido: true }))}>Me respondieron</button>}
                <button type="button" className="enlace" onClick={() => cambiar(t.id, () => null)}>Quitar</button>
              </span>
            </li>
          );
        })}
      </ul>
      <p className="nota">Las fechas cuentan días hábiles (lunes a viernes, sin feriados nacionales): son aproximadas.</p>
    </div>
  );
}

// ---------- compartir y dejar un mensaje ----------

function Compartir({ lugar, pregunta }: { lugar: string; pregunta: string }) {
  const [copiado, setCopiado] = useState(false);
  const enlace = enlaceReporte(lugar, pregunta);
  const texto = `Revisé con datos oficiales qué pasa en ${lugar || "mi barrio"}: «${pregunta}». Míralo y veamos qué hacemos juntos: ${enlace}`;
  const copiar = async () => {
    await navigator.clipboard.writeText(enlace);
    setCopiado(true);
    setTimeout(() => setCopiado(false), 1800);
  };
  const compartir = typeof navigator.share === "function"
    ? () => navigator.share({ title: `Qué pasa en ${lugar}`, text: texto, url: enlace }).catch(() => undefined) : undefined;
  return (
    <div className="actuar-bloque">
      <p className="nota">Un reclamo de muchos pesa más: algunos trámites, como pedir participación ciudadana en el SEIA, necesitan 10 personas o 2 organizaciones.</p>
      <div className="paso-botones">
        <a className="boton-secundario" href={whatsapp(texto)} target="_blank" rel="noreferrer">Enviar por WhatsApp</a>
        <a className="boton-secundario" href={mailto("", `Qué pasa en ${lugar}`, texto)}>Enviar por correo</a>
        <button type="button" className="boton-secundario" onClick={copiar}>{copiado ? "Enlace copiado ✔" : "Copiar el enlace"}</button>
        {compartir && <button type="button" className="boton-secundario" onClick={compartir}>Compartir…</button>}
      </div>
    </div>
  );
}

function MensajeVecinos({ s }: { s: Estado }) {
  const [texto, setTexto] = useState("");
  const [estado, setEstado] = useState<"" | "enviando" | "listo" | string>("");
  const enviar = async () => {
    setEstado("enviando");
    try {
      await dejarMensaje({ texto: texto.trim(), lat: s.lugar?.lat, lon: s.lugar?.lon, lugar: s.lugar?.nombre });
      setEstado("listo");
      setTexto("");
    } catch (e) {
      setEstado((e as Error).message);
    }
  };
  return (
    <div className="actuar-bloque">
      <p className="nota">Queda en el mapa de esta zona, sin tu nombre y marcado como no verificado. No escribas datos personales: igual borramos RUT, correos y teléfonos.</p>
      <textarea className="paso-carta" rows={3} maxLength={600} value={texto} aria-label="Mensaje a los vecinos"
                placeholder="Por ejemplo: el camión de la planta pasa de noche por la calle Los Aromos. ¿A alguien más le pasa?"
                onChange={(e) => { setTexto(e.target.value); if (estado === "listo") setEstado(""); }} />
      <div className="paso-botones">
        <button type="button" className="boton-secundario" disabled={!texto.trim() || estado === "enviando"} onClick={enviar}>
          {estado === "enviando" ? "Publicando…" : "Publicar anónimo en el mapa"}
        </button>
        {estado === "listo" && <span className="nota">✓ Publicado. Quien revise esta zona lo verá en el mapa de vecinos.</span>}
        {estado && estado !== "listo" && estado !== "enviando" && <span className="nota nota-error">{estado}</span>}
      </div>
    </div>
  );
}
