import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useAgente, type Agente } from "./agente";
import { comparar, interpretarCuadra, mapaConfig, salud as pedirSalud } from "./api";
import { AclaracionVista } from "./componentes/Acciones";
import { Actuar, type PedidoAccion } from "./componentes/Actuar";
import {
  carta, cuerpoPlan, elegirPaso, hoyIso, leerDatos, pedirPlan, sectorDe, textoPasoAgente, textoPasosAgente, vigilarAvisos,
} from "./actuar";
import { BarraConsulta } from "./componentes/BarraConsulta";
import { ControlAfectacion } from "./componentes/ControlAfectacion";
import { ControlCapas, LeyendaCapas } from "./componentes/ControlCapas";
import { ControlClima } from "./componentes/ControlClima";
import { quitarCarga } from "./carga";
import { ControlComunas, type PedidoComunas } from "./componentes/ControlComunas";
import { Conversacion } from "./componentes/Conversacion";
import { FichaVista } from "./componentes/FichaVista";
import { Guia } from "./componentes/Guia";
import { Donar } from "./componentes/Donar";
import { Inicio, Perfiles, Sugerencias, type CasoMapa } from "./componentes/Inicio";
import { LeyendaMapa } from "./componentes/LeyendaMapa";
import { Mapa } from "./componentes/Mapa";
import { PromesaVista, ProyectosVista } from "./componentes/Proyectos";
import { Desplegable, Recorrido } from "./componentes/Recorrido";
import { Reporte } from "./componentes/Reporte";
import { ReporteConjunto, type ResumenConjunto } from "./componentes/ReporteConjunto";
import { Simple } from "./componentes/Simple";
import { Marca as Logo } from "./componentes/Marca";
import { TableroVista } from "./componentes/Tablero";
import {
  armarConjunto, claveConjunto, cuerpoComparar, frasesConjunto, textoAgenteConjunto, unir, type FilaConjunto,
} from "./conjunto";
import { textoCuadraAgente } from "./cuadra";
import { INICIAL, type Estado } from "./estado";
import { useArrastreHoja, type AltoHoja } from "./hoja";
import {
  CONJUNTO, conReporte, etiquetaLugar, hallazgosDe, MAX_EN_CURSO, mismoLugar, terminada, useInvestigaciones,
  type Investigacion, type Investigaciones,
} from "./investigaciones";
import { condensar, frasesNarracion, textoAgente } from "./reporte";
import type { PedidoCuadra } from "./globo/Cuadra";
import { leerEnlace } from "./globo/enlace";
import type { CapaComunas, Consulta, EscenarioId, MapaConfig, Marca, Proyectos, Salud } from "./tipos";
import { encolar } from "./voces";

// CesiumJS pesa ~3 MB: el globo se carga aparte, después de la primera pantalla.
const Globo = lazy(() => import("./globo/Globo"));
/** `VITE_SOLO_RESPUESTA=1`: versión solo con la respuesta y el contraste (lo prometido vs. el historial), sin «Toma acción». */
const SOLO_RESPUESTA = import.meta.env.VITE_SOLO_RESPUESTA === "1";

/** Una sección de detalle, cerrada hasta que la persona la abre. */
function Pliegue({ titulo, resumen, children }: { titulo: string; resumen?: string; children: ReactNode }) {
  const [abierto, setAbierto] = useState(false);
  return (
    <section className="pliegue">
      <button type="button" className="pliegue-cabeza" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
        <span className="pliegue-titulo">{titulo}</span>
        {resumen && <span className="pliegue-resumen">{resumen}</span>}
        <svg className="pliegue-flecha" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
      <Desplegable abierto={abierto}><div className="pliegue-cuerpo">{children}</div></Desplegable>
    </section>
  );
}

/** Cómo va cada lugar, en una línea por lugar (para AnIA). */
function estadoLugar(x: Investigacion): string {
  if (x.enEspera) return "en fila";
  if (x.s.fase === "corriendo") return `revisando, paso ${Math.min(Math.max(x.s.etapa, 1), 4)} de 4`;
  if (conReporte(x.s)) return "lista";
  if (x.s.aclaracion?.bloquea) return `falta un dato: ${x.s.aclaracion.pregunta}`;
  if (x.s.fuera) return "fuera de alcance";
  return "con error";
}

export function App() {
  const [salud, setSalud] = useState<Salud>();
  const [sinApi, setSinApi] = useState(false);
  const [config, setConfig] = useState<MapaConfig>();
  const [modo, setModo] = useState<MapaConfig["proveedor"]>();
  const [sinGlobo, setSinGlobo] = useState("");
  // sin globo 3D no hay nada que esperar: la pantalla de carga se va (con globo, la quita él cuando está listo)
  useEffect(() => { if (sinGlobo) quitarCarga(); }, [sinGlobo]);
  const [panel, setPanel] = useState(true);
  // En el celular el panel es una hoja que sube desde abajo: a media pantalla o completa (cerrada = `panel` en falso).
  const [hoja, setHoja] = useState<"media" | "completa">("media");
  const altoHoja: AltoHoja = panel ? hoja : "cerrada";
  const raiz = useRef<HTMLDivElement>(null);
  const arrastre = useArrastreHoja(raiz, (a) => {
    if (a === "cerrada") setPanel(false);
    else { setPanel(true); setHoja(a); }
  });
  const [marca, setMarca] = useState<Marca>();
  const [escenario, setEscenario] = useState<EscenarioId>("hoy");
  const [hora, setHora] = useState(0);
  // Capas del globo: cada capa parte como dice `visible`; lo que la persona cambia vale solo para esos proyectos.
  const [ajustesCapas, setAjustesCapas] = useState<{ de?: Proyectos; cambios: Record<string, boolean> }>({ cambios: {} });
  // Paneles del globo: «Capas» o «Comunas» (#128), uno abierto a la vez; y las comunas pintadas, si están activas.
  const [panelGlobo, setPanelGlobo] = useState<"capas" | "comunas" | "clima" | "cuadra" | "antes" | null>(null);
  // Donde el globo pone «Tu cuadra» y «Antes y después» (dashboard/src/globo/Cuadra.tsx y Division.tsx).
  const [ranura, setRanura] = useState<HTMLElement | null>(null);
  // AnIA pidió revisar una cuadra: el globo abre «Tu cuadra» en ese punto (y simula el edificio, si lo pidió).
  const [pedidoCuadra, setPedidoCuadra] = useState<PedidoCuadra>();
  // Un caso de la portada pidió comparar las comunas de una región con un indicador (componentes/Inicio.tsx)
  const [pedidoComunas, setPedidoComunas] = useState<PedidoComunas>();
  const [capaComunas, setCapaComunas] = useState<CapaComunas | null>(null);
  // «Clima» pinta las mismas comunas: si las dos están activas, se ve la que se tocó al último.
  const [capaClima, setCapaClima] = useState<CapaComunas | null>(null);
  const [ultimaCapa, setUltimaCapa] = useState<"comunas" | "clima">("comunas");
  const alCapaComunas = useCallback((c: CapaComunas | null) => { setCapaComunas(c); if (c) setUltimaCapa("comunas"); }, []);
  const alCapaClima = useCallback((c: CapaComunas | null) => { setCapaClima(c); if (c) setUltimaCapa("clima"); }, []);
  const capaPintada = ultimaCapa === "clima" ? capaClima ?? capaComunas : capaComunas ?? capaClima;
  // En la portada: «Ver el mapa» oculta el chat para explorar el globo y tocar las ciudades; «Volver al chat» lo trae.
  // Un enlace que trae la cámara o un punto (#v=…&p=…) abre directo en el mapa.
  const [verMapa, setVerMapa] = useState(() => { const e = leerEnlace(); return !!(e.vista || e.punto); });

  // ?lugar=Buin&pregunta=…&perfil=vivo_aqui&lente=mar abre la consulta ya escrita y la corre (enlaces para la demo).
  const [inicial] = useState<Consulta>(() => {
    const q = new URLSearchParams(window.location.search);
    return { lugar: q.get("lugar") ?? "", pregunta: q.get("pregunta") ?? "", perfil: q.get("perfil") ?? "",
             lente: q.get("lente") ?? "" };
  });
  // Lo que precarga la portada: la URL la primera vez; vacío después de «Nueva consulta».
  const [semilla, setSemilla] = useState<Consulta>(inicial);
  const [perfil, setPerfil] = useState(inicial.perfil || "vivo_aqui");
  const [detalle, setDetalle] = useState(false);
  // el reporte conjunto: qué lugares entran (todos los listos, o los que pidió la persona) y su resumen comparativo
  const [idsConjunto, setIdsConjunto] = useState<string[]>();
  const [resumen, setResumen] = useState<ResumenConjunto>();
  const pedido = useRef<AbortController | null>(null);
  // lo que AnIA abrió en «Toma acción» con tomar_accion (un paso y lo que contó la persona para la carta)
  const [pedidoAccion, setPedidoAccion] = useState<PedidoAccion>();
  // los plazos de «Mis trámites» que la persona pidió que le avisemos (con la app abierta)
  useEffect(() => vigilarAvisos(), []);

  useEffect(() => {
    pedirSalud().then(setSalud).catch(() => setSinApi(true));
    mapaConfig().then(setConfig).catch(() => setConfig({ proveedor: "osm", google_key: null, cesium_token: null }));
  }, []);

  // lo último de cada cosa, para lo que corre fuera del render (el fin de una investigación, el resumen comparativo)
  const vivo = useRef<{ agente?: Agente; salud?: Salud; inv?: Investigaciones }>({});

  /** Terminó un lugar: AnIA lo cuenta apenas nadie esté hablando; sin su voz, suena la narración (una a la vez). */
  const alTerminar = (x: Investigacion, final: Estado) => {
    const { agente: ag, salud: sa, inv: iv } = vivo.current;
    const lista = iv?.actual() ?? [];
    const c = condensar(final, hallazgosDe(x, ag?.hallazgos ?? [], lista), x.consulta.pregunta);
    const lugar = etiquetaLugar(x);
    const ok = conReporte(final);
    if (ag?.conversando) {
      ag.avisar({
        clave: x.id, titulo: `Terminó la investigación #${x.n}: ${lugar}.`, ok, inv: x.id,
        texto: textoAgente(c, final) + (ok && !SOLO_RESPUESTA ? "\nPara actuar: hay pasos listos en «Toma acción» (reclamar, denunciar, pedir "
          + "información o participar, con la carta escrita). Ofrécelos y, si quiere, usa tomar_accion." : ""),
        etiqueta: ok ? `${lugar} listo` : `${lugar}: ${final.aclaracion?.bloquea ? "falta un dato" : final.fuera ? "fuera de alcance" : "no se pudo terminar"}`,
      });
    }
    if (!ag?.enVoz && sa?.narrar && sa.narrar_solo !== false && ok && (c.respuesta || c.cifras.length)) encolar({ clave: x.id, frases: frasesNarracion(c) });
  };
  const inv = useInvestigaciones(alTerminar);

  const actual = inv.lista.find((x) => x.id === inv.foco);
  const s = actual?.s ?? INICIAL;
  const consulta = actual?.consulta ?? null;
  const enInicio = inv.lista.length === 0;
  const enConjunto = inv.foco === CONJUNTO;

  const resumenLugares = () => inv.actual().map((x) => `#${x.n} ${etiquetaLugar(x)} (${estadoLugar(x)})`).join("; ");

  /** El reporte corto de un lugar, como lo recibe AnIA. */
  const digest = (x: Investigacion) => {
    const lista = inv.actual();
    return textoAgente(condensar(x.s, hallazgosDe(x, vivo.current.agente?.hallazgos ?? [], lista), x.consulta.pregunta), x.s);
  };

  const enfocarLugar = useCallback((id: string) => {
    inv.enfocar(id);
    setPanel(true);
  }, [inv.enfocar]); // eslint-disable-line react-hooks/exhaustive-deps

  /** Pide el resumen comparativo; cuando llega, AnIA lo cuenta (o suena la narración, sin su voz). */
  const pedirResumen = (filas: FilaConjunto[]) => {
    const clave = claveConjunto(filas);
    pedido.current?.abort();
    const control = new AbortController();
    pedido.current = control;
    setResumen({ clave, estado: "cargando" });
    comparar(cuerpoComparar(filas), control.signal).then((r) => {
      if (control.signal.aborted) return;
      setResumen({ clave, estado: "listo", texto: r.resumen, conIa: r.con_ia, motivo: r.motivo });
      const { agente: ag, salud: sa } = vivo.current;
      if (ag?.conversando) {
        ag.avisar({ clave: `conjunto:${clave}`, titulo: `Listo el resumen comparativo de ${unir(filas.map((f) => f.nombre))}.`,
                    texto: textoAgenteConjunto(filas, r.resumen, r.con_ia), etiqueta: `Reporte de ${filas.length} lugares listo`,
                    ok: true, conjunto: true });
      }
      if (!ag?.enVoz && sa?.narrar && sa.narrar_solo !== false) encolar({ clave: `conjunto:${clave}`, frases: frasesConjunto(filas, r.resumen) });
    }).catch((e) => {
      if (control.signal.aborted) return;
      setResumen({ clave, estado: "error", motivo: `No pudimos armar el resumen: ${(e as Error).message}` });
    });
  };

  /** Abre el reporte conjunto (todos los lugares listos, o los nombrados) y pide su resumen si hace falta. */
  /** Una tarjeta de la portada que se abre en el mapa: «Tu cuadra» en un punto concreto, o las comunas pintadas. */
  const abrirCasoMapa = (c: CasoMapa) => {
    setVerMapa(true);
    setPanelGlobo(c.clase);
    if (c.clase === "cuadra") setPedidoCuadra({ lat: c.lat, lon: c.lon, nombre: c.nombre, primero: c.primero, pintar: c.pintar, n: Date.now() });
    else setPedidoComunas({ comuna: c.comuna, indicador: c.indicador, n: Date.now() });
  };

  const abrirConjunto = (nombres: string[] = []): FilaConjunto[] => {
    const lista = inv.actual();
    const listos = lista.filter((x) => conReporte(x.s));
    const elegidos = nombres.length ? listos.filter((x) => nombres.some((n) => mismoLugar(n, x))) : listos;
    if (elegidos.length < 2) return [];
    const ids = nombres.length ? elegidos.map((x) => x.id) : undefined;
    const filas = armarConjunto(lista, vivo.current.agente?.hallazgos ?? [], ids);
    setIdsConjunto(ids);
    inv.enfocar(CONJUNTO);
    setPanel(true);
    if (!resumen || resumen.clave !== claveConjunto(filas) || resumen.estado === "error") pedirResumen(filas);
    return filas;
  };

  const conAgente = !!salud?.voz;
  const agente = useAgente({
    onInvestigar: (c) => {
      const r = inv.lanzar({ ...c, origen: "agente" });
      setPanel(true);
      return { ...r, listo: !r.nueva && terminada(r.inv.s) ? digest(r.inv) : undefined };
    },
    onConjunto: (nombres) => {
      const filas = abrirConjunto(nombres);
      if (filas.length < 2) {
        return `Para el reporte conjunto hacen falta al menos dos lugares listos. Ahora: ${resumenLugares() || "ninguno"}.`;
      }
      return `Abrí en el panel el reporte de ${unir(filas.map((f) => f.nombre))}. El resumen comparativo llega en unos `
        + "segundos como «[Aviso de la app]»: no lo adelantes; confirma en una frase.";
    },
    onMostrar: (texto) => {
      const x = inv.actual().find((y) => mismoLugar(texto, y));
      if (!x) return `No encuentro «${texto}» entre los lugares de esta conversación (${resumenLugares() || "todavía ninguno"}). Para revisarlo, usa investigar.`;
      enfocarLugar(x.id);
      return `Listo: el mapa y el panel muestran ${etiquetaLugar(x)} (#${x.n}, ${estadoLugar(x)}).`;
    },
    onAccion: async ({ lugar, paso, detalles }) => {
      const lista = inv.actual();
      const x = (lugar ? lista.find((y) => mismoLugar(lugar, y)) : undefined)
        ?? lista.find((y) => y.id === inv.foco && conReporte(y.s)) ?? [...lista].reverse().find((y) => conReporte(y.s));
      if (!x) {
        return lugar ? `No encuentro «${lugar}» entre los lugares de esta conversación (${resumenLugares() || "ninguno"}). `
          + "Para actuar primero hay que investigarlo." : "Todavía no hay un reporte listo: primero hay que investigar un lugar.";
      }
      if (!conReporte(x.s)) return `${etiquetaLugar(x)} todavía se está revisando; los pasos aparecen cuando termine.`;
      enfocarLugar(x.id);
      const plan = await pedirPlan(cuerpoPlan(x.s, hallazgosDe(x, vivo.current.agente?.hallazgos ?? [], lista)));
      const elegido = paso ? elegirPaso(plan.pasos, paso) : undefined;
      setPedidoAccion({ inv: x.id, paso: elegido?.id ?? "", detalles: elegido ? detalles : "", n: Date.now() });
      if (paso && !elegido) return `No encontré «${paso}» entre los pasos.\n${textoPasosAgente(plan, etiquetaLugar(x))}`;
      if (!elegido) return textoPasosAgente(plan, etiquetaLugar(x));
      const datos = leerDatos();
      return textoPasoAgente(elegido, carta(elegido, datos, x.s.lugar?.comuna ?? "", hoyIso(), detalles,
                                              sectorDe(x.s.lugar, datos)), !!detalles);
    },
    onCuadra: async ({ lugar, pisos, viviendas }) => {
      const lista = inv.actual();
      const nombrado = lugar ? lista.find((y) => mismoLugar(lugar, y)) : undefined;
      if (lugar && !nombrado?.s.lugar) {
        return `No tengo «${lugar}» ubicado en el mapa (${resumenLugares() || "todavía no hay lugares"}). Para revisar esa `
          + "cuadra, primero usa investigar con ese lugar, o pídele que marque el punto con el botón «Tu cuadra».";
      }
      // el punto: el lugar que nombró; si no, el que marcó con «Tu cuadra»; si no, el lugar que se está mirando
      const marcado = leerEnlace().punto;
      const mirando = lista.find((y) => y.id === inv.foco)?.s.lugar;
      const de = nombrado?.s.lugar ?? (marcado ? undefined : mirando);
      const punto = de ? { lat: de.lat, lon: de.lon, radio: 500 } : marcado;
      if (!punto) {
        return "Falta el punto. Pídele que toque «Tu cuadra» en el mapa y marque el lugar que le importa, o que te diga la "
          + "comuna para investigarla primero.";
      }
      const conEdificio = !!pisos && viviendas !== undefined;
      setPedidoCuadra({ lat: punto.lat, lon: punto.lon, n: Date.now(), leer: true, ...(conEdificio ? { pisos, viviendas } : {}) });
      const r = await interpretarCuadra({
        lat: punto.lat, lon: punto.lon, radio: punto.radio,
        ...(conEdificio ? { simulacion: { pisos: pisos!, viviendas: viviendas!, frente_m: 30, fondo_m: 30 } } : {}),
      });
      return textoCuadraAgente(r, de ? `del centro de ${de.nombre || de.comuna}` : "del punto que marcó en el mapa", conEdificio,
                               enInicio && !verMapa);
    },
    resumenLugares,
    // AnIA empieza a contar un lugar: el globo va ahí (salvo que la persona esté mirando el reporte conjunto)
    onAvisoEntregado: (a) => {
      if (a.conjunto) inv.enfocar(CONJUNTO);
      else if (a.inv && inv.foco !== CONJUNTO && inv.actual().some((x) => x.id === a.inv)) enfocarLugar(a.inv);
    },
    perfil: salud?.perfiles[perfil] ?? perfil, comuna: s.lugar?.comuna, saludo: salud?.agente?.saludo,
  });
  vivo.current = { agente, salud, inv };

  const hallazgosActual = useMemo(() => hallazgosDe(actual, agente.hallazgos, inv.lista), [actual, agente.hallazgos, inv.lista]);
  const condensado = useMemo(() => condensar(s, hallazgosActual, consulta?.pregunta), [s, hallazgosActual, consulta]);
  const filas = useMemo(() => armarConjunto(inv.lista, agente.hallazgos, idsConjunto), [inv.lista, agente.hallazgos, idsConjunto]);
  const desactualizado = !!resumen && resumen.clave !== claveConjunto(filas) && filas.length >= 2;

  /** Corre una consulta desde la pantalla (portada sin agente, pines, ?lugar=&pregunta=) y la muestra. */
  const buscar = (c: Consulta) => {
    setPanel(true);
    inv.lanzar({ origen: "pantalla", ...c }, { enfocar: true });
  };

  const autoCorrida = useRef(false);
  useEffect(() => {
    if (salud && inicial.lugar && inicial.pregunta && !autoCorrida.current) {
      autoCorrida.current = true;
      buscar({ ...inicial, origen: "enlace" });
    }
  }, [salud]); // eslint-disable-line react-hooks/exhaustive-deps

  // Cada afectación nueva parte en «hoy» y en la hora actual del viento.
  useEffect(() => {
    setEscenario("hoy");
    setHora(s.afectacion?.viento?.ahora ?? 0);
  }, [s.afectacion]);
  // al cambiar de lugar, el detalle se cierra y la marca del mapa se va
  useEffect(() => {
    setDetalle(false);
    setMarca(undefined);
  }, [inv.foco]);

  const corriendo = s.fase === "corriendo";

  const nuevaConsulta = () => {
    inv.reiniciar();
    pedido.current?.abort();
    setResumen(undefined);
    setIdsConjunto(undefined);
    setSemilla({ lugar: "", pregunta: "", perfil: consulta?.perfil ?? "", lente: "" });
    setVerMapa(false);
    agente.reiniciar();
    if (window.location.search) window.history.replaceState(null, "", window.location.pathname);
  };

  /** «+ Otro lugar»: la misma pregunta en otro lugar, en paralelo. AnIA se entera y lo contará al terminar. */
  const agregarLugar = (lugar: string) => {
    const base = consulta ?? inv.actual()[inv.actual().length - 1]?.consulta;
    if (!base) return;
    const r = inv.lanzar({ ...base, lugar, lente: "", origen: "pantalla" }, { enfocar: true });
    setPanel(true);
    if (r.nueva) {
      agente.contar(`La persona agregó desde la pantalla otro lugar: ${lugar} (investigación #${r.inv.n}, con la pregunta `
        + `«${base.pregunta}»). Su resultado te llegará como «[Aviso de la app]».`);
    }
  };

  const aclarar = (valor: string) => {
    if (!s.aclaracion || !actual) return;
    inv.relanzar(actual.id, { [s.aclaracion.campo]: valor });
  };
  const marcar = useCallback((m: Marca) => setMarca({ ...m, id: `${m.id}:${Date.now()}` }), []);

  const precargas = useMemo(() => Object.values(salud?.precargas ?? {}), [salud]);
  const elegirPrecarga = useCallback((slug: string) => {
    const p = salud?.precargas[slug];
    const ejemplo = salud?.ejemplos.find((x) => x.lugar.toLowerCase() === p?.comuna.toLowerCase());
    if (!p) return;
    const consulta = ejemplo ?? { lugar: p.comuna, pregunta: salud!.lentes[p.lente].pregunta, perfil: "vivo_aqui", lente: p.lente };
    buscar(consulta);
  }, [salud]); // eslint-disable-line react-hooks/exhaustive-deps

  const verEstaciones = () => {
    const es = s.afectacion?.aire?.estaciones ?? [];
    if (!es.length) return;
    marcar({ id: "sinca", nombre: "Estaciones SINCA", lat: es.reduce((a, e) => a + e.lat, 0) / es.length,
             lon: es.reduce((a, e) => a + e.lon, 0) / es.length, distancia: 9000 });
  };

  // los otros lugares, como pines en el globo; en el reporte conjunto, la cámara los encuadra a todos
  const pines = useMemo(() => inv.lista.filter((x) => x.id !== inv.foco && x.s.lugar).map((x) => (
    { id: x.id, nombre: etiquetaLugar(x), lat: x.s.lugar!.lat, lon: x.s.lugar!.lon, listo: conReporte(x.s) })), [inv.lista, inv.foco]);
  const encuadre = useMemo(() => (enConjunto ? pines.filter((p) => filas.some((f) => f.id === p.id)) : undefined),
                            [enConjunto, pines, filas]);

  const hayPluma = !!s.afectacion?.fuentes.length;
  const apagadas = useMemo(() => ({
    ...Object.fromEntries((s.proyectos?.capas ?? []).map((c) => [c.id, !c.visible])),
    ...(ajustesCapas.de === s.proyectos ? ajustesCapas.cambios : {}),
  }), [s.proyectos, ajustesCapas]);
  const cambiarCapa = (id: string) => setAjustesCapas((a) => ({
    de: s.proyectos, cambios: { ...(a.de === s.proyectos ? a.cambios : {}), [id]: !apagadas[id] },
  }));

  const listoReporte = conReporte(s);
  const perfilNombre = consulta?.perfil ? salud?.perfiles[consulta.perfil] : undefined;
  const fuentesListas = Object.values(s.fuentes).length;

  return (
    <div ref={raiz} className={`${enInicio ? (verMapa ? "app-globo en-inicio viendo-mapa" : "app-globo en-inicio") : "app-globo"} hoja-${altoHoja}`}>
      <div className="globo">
        {config && !sinGlobo && (
          <Suspense fallback={<div className="globo-cargando">Cargando el globo…</div>}>
            <Globo config={config} lugar={s.lugar} proyectos={s.proyectos} afectacion={s.afectacion}
                   escenario={escenario} hora={hora} marca={marca} precargas={precargas} onPrecarga={elegirPrecarga}
                   onModo={setModo} onFallo={setSinGlobo} inactivo={enInicio} explorando={enInicio && verMapa}
                   lugares={pines} onLugar={enfocarLugar} encuadre={encuadre}
                   apagadas={apagadas} comunas={capaPintada}
                   ranura={ranura} panel={panelGlobo} onPanel={setPanelGlobo} pedidoCuadra={pedidoCuadra} />
          </Suspense>
        )}
        {sinGlobo && (
          <div className="globo-respaldo">
            <p className="aviso">El globo 3D no pudo abrir ({sinGlobo}). Queda el mapa plano.</p>
            <Mapa lugar={s.lugar} ficha={s.ficha} proyectos={s.proyectos} marca={marca} />
          </div>
        )}
        <div className="globo-velo" aria-hidden />
      </div>

      {enInicio && config && !sinGlobo && (
        <div className="alternar-mapa">
          {verMapa && <p className="alternar-mapa-ayuda">Toca una ciudad para ver qué pasa ahí</p>}
          <button type="button" className="alternar-mapa-boton" aria-pressed={verMapa}
                  onClick={() => {
                    setVerMapa(!verMapa);
                    // de vuelta al chat, el cursor queda en la caja para seguir escribiendo
                    if (verMapa) requestAnimationFrame(() => document.querySelector<HTMLTextAreaElement>(".capa-inicio textarea")?.focus());
                  }}>
            {verMapa ? (
              <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
                <path d="M20 12a8 8 0 0 1-11.6 7.1L4 20l1-4.1A8 8 0 1 1 20 12Z" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
              </svg>
            ) : (
              <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
                <path d="M9 4 3.5 6v14L9 18l6 2 5.5-2V4L15 6 9 4Zm0 0v14m6-12v14" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
              </svg>
            )}
            <span>{verMapa ? "Volver al chat" : "Ver el mapa"}</span>
          </button>
        </div>
      )}

      {enInicio ? (
        <main className="capa-inicio" inert={verMapa} aria-hidden={verMapa}>
          {conAgente ? (
            <section className={agente.items.length ? "inicio inicio-conversando" : "inicio"} aria-labelledby="titulo-inicio">
              {!agente.items.length && (
                <>
                  <Logo />
                  {/* AnIA abre la conversación con su pregunta; al escribir, queda como su primer mensaje del hilo */}
                  <h1 id="titulo-inicio" className="inicio-titulo">{agente.saludo}</h1>
                  <p className="inicio-bajada">Te ayudo a entender qué pasa en tu casa o tu barrio con datos oficiales. Escríbeme o toca «Hablar».</p>
                </>
              )}
              <Conversacion agente={agente}
                            onDirecto={(t) => buscar({ pregunta: t.slice(0, 500), lugar: "", perfil, lente: "" })} />
              {!agente.items.length && (
                <>
                  <Perfiles salud={salud} perfil={perfil} onPerfil={setPerfil} />
                  <Sugerencias salud={salud} onConsulta={(x) => agente.enviar(`Estoy en ${x.lugar}. ${x.pregunta}`)}
                               onMapa={abrirCasoMapa} />
                  <Donar salud={salud} />
                </>
              )}
            </section>
          ) : (
            <Inicio salud={salud} sinApi={sinApi} inicial={semilla} onBuscar={buscar} onMapa={abrirCasoMapa} />
          )}
        </main>
      ) : (
        <>
          <BarraConsulta consulta={enConjunto ? null : consulta} lugar={s.lugar?.nombre}
                         perfil={enConjunto ? undefined : s.clasificacion?.perfil_nombre ?? perfilNombre}
                         investigaciones={inv.lista} foco={inv.foco}
                         onFoco={(f) => (f === CONJUNTO ? abrirConjunto() : enfocarLugar(f))}
                         onQuitar={inv.quitar} onAgregar={agregarLugar} onNueva={nuevaConsulta} />

          <aside className={panel ? "panel abierto" : "panel"} aria-label="Lo que encontramos">
            <button type="button" className="panel-asa" aria-expanded={panel} {...arrastre.asa}
                    onClick={() => { if (!arrastre.fueArrastre()) setPanel(!panel); }}
                    aria-label={panel ? "Ocultar el panel" : "Mostrar el panel"}>
              <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
                <path d={panel ? "M9 6l6 6-6 6" : "M15 6l-6 6 6 6"} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              {!panel && <span>Resultados</span>}
            </button>
            {/* solo en el celular: la hoja a pantalla completa, para leer, y de vuelta */}
            {panel && (
              <button type="button" className="hoja-ampliar" aria-pressed={hoja === "completa"}
                      aria-label={hoja === "completa" ? "Achicar el panel" : "Agrandar el panel"}
                      onClick={() => setHoja(hoja === "completa" ? "media" : "completa")}>
                <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
                  <path d={hoja === "completa" ? "M6 9l6 6 6-6" : "M6 15l6-6 6 6"} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </button>
            )}
            <div className="panel-contenido" hidden={!panel}>
              {sinApi && <p className="aviso">No hay conexión con la API. Corre <code>pnpm dev</code> en <code>dashboard/</code>.</p>}
              {conAgente && <Conversacion agente={agente} compacta onLugar={enfocarLugar} />}
              {enConjunto ? (
                filas.length >= 2 ? (
                  <ReporteConjunto filas={filas} resumen={resumen} desactualizado={desactualizado} puedeLeer={!!salud?.narrar}
                                   onActualizar={() => { setIdsConjunto(undefined); pedirResumen(armarConjunto(inv.lista, agente.hallazgos)); }}
                                   onLugar={enfocarLugar} />
                ) : (
                  <p className="aviso">El reporte conjunto necesita al menos dos lugares listos.</p>
                )
              ) : (
                <>
                  {actual?.enEspera && (
                    <p className="aviso">En fila: empieza apenas termine uno de los {MAX_EN_CURSO} lugares que se están revisando.</p>
                  )}
                  <Recorrido s={s} aclaracion={s.aclaracion &&
                    <AclaracionVista a={s.aclaracion} onElegir={aclarar} deshabilitado={corriendo && s.aclaracion.bloquea} />} />
                  {s.error && <p className="aviso aviso-error">{s.error}</p>}
                  {s.fuera && <section className="tarjeta"><p className="antetitulo">Fuera de alcance</p><p>{s.fuera}</p></section>}
                  {listoReporte && actual && (
                    <Reporte c={condensado} clave={actual.id} consulta={s.consulta} puedeLeer={!!salud?.narrar} detalle={detalle} onDetalle={() => setDetalle(!detalle)}
                             soloRespuesta={SOLO_RESPUESTA} />
                  )}
                  {!s.fuera && corriendo && s.etapa >= 3 && (
                    <section className="reporte reporte-esperando" aria-busy>
                      <p className="antetitulo">Armando tu reporte…</p>
                      <p className="esqueleto" /><p className="esqueleto corto" />
                    </section>
                  )}
                  {listoReporte && SOLO_RESPUESTA && !!s.promesa?.length && (
                    <section className="tarjeta">
                      <p className="antetitulo">Contraste: lo que prometieron frente a su historial</p>
                      <PromesaVista items={s.promesa} onMarcar={marcar} />
                    </section>
                  )}
                  {listoReporte && detalle && !SOLO_RESPUESTA && (
                    <>
                      {s.respuesta && <Simple r={s.respuesta} />}
                      {(s.tablero || s.proyectos || s.promesa?.length || s.ficha) && (
                        <div className="pliegues">
                          {s.tablero && (
                            <Pliegue titulo="Calidad de vida"
                                     resumen={`${s.tablero.tablero.filter((c) => c.certeza !== "sin_dato").length} de ${s.tablero.tablero.length} con dato`}>
                              <TableroVista t={s.tablero} onAire={s.afectacion?.aire ? verEstaciones : undefined} />
                            </Pliegue>
                          )}
                          {s.proyectos && (
                            <Pliegue titulo="Proyectos cerca" resumen={`${s.proyectos.total.toLocaleString("es-CL")}`}>
                              <ProyectosVista p={s.proyectos} onMarcar={marcar} />
                            </Pliegue>
                          )}
                          {!!s.promesa?.length && (
                            <Pliegue titulo="Lo que prometieron" resumen={`${s.promesa.length} empresas`}>
                              <PromesaVista items={s.promesa} onMarcar={marcar} />
                            </Pliegue>
                          )}
                          {s.ficha && (
                            <Pliegue titulo="Ficha completa" resumen={`${s.ficha.datos.length} datos · ${fuentesListas} fuentes`}>
                              <FichaVista ficha={s.ficha} />
                            </Pliegue>
                          )}
                        </div>
                      )}
                    </>
                  )}
                  {/* después de todo el informe: qué hacer, ante quién y en qué plazo (las acciones de la lente van aquí) */}
                  {listoReporte && actual && !SOLO_RESPUESTA && (
                    <Actuar key={actual.id} s={s} hallazgos={hallazgosActual} pregunta={condensado.pregunta}
                            pedido={pedidoAccion?.inv === actual.id ? pedidoAccion : undefined} />
                  )}
                </>
              )}
            </div>
          </aside>
        </>
      )}

      {(enInicio ? verMapa : !enConjunto) && config && !sinGlobo && (
        <div className={enInicio ? "controles-globo controles-portada" : "controles-globo"}>
          {!enInicio && (
            <ControlCapas capas={s.proyectos?.capas ?? []} afectacion={s.afectacion} apagadas={apagadas} onCambiar={cambiarCapa}
                          abierto={panelGlobo === "capas"} onAbrir={(a) => setPanelGlobo(a ? "capas" : null)} />
          )}
          {/* comparar comunas y ver el clima no necesitan una consulta: también se abren desde la portada */}
          <ControlComunas comuna={enInicio ? pedidoComunas?.comuna : s.lugar?.comuna} pedido={pedidoComunas}
                          oscuro={modo !== "osm"} abierto={panelGlobo === "comunas"}
                          onAbrir={(a) => setPanelGlobo(a ? "comunas" : null)} onCapa={alCapaComunas} onIr={marcar} />
          <ControlClima comuna={s.lugar?.comuna} oscuro={modo !== "osm"} abierto={panelGlobo === "clima"}
                        onAbrir={(a) => setPanelGlobo(a ? "clima" : null)} onCapa={alCapaClima} onIr={marcar} />
          {/* «Tu cuadra» y «Antes y después» los dibuja el globo aquí: necesitan su cámara y sus capas */}
          <div className="ranura-herramientas" ref={setRanura} />
          {!enInicio && <LeyendaCapas capas={s.proyectos?.capas ?? []} apagadas={apagadas} />}
        </div>
      )}
      {/* con las comunas pintadas y su panel cerrado: qué se está viendo y qué significa cada color */}
      {!enInicio && !enConjunto && capaPintada && panelGlobo !== "comunas" && panelGlobo !== "clima" && config && !sinGlobo && (
        <LeyendaMapa capa={capaPintada} oscuro={modo !== "osm"} onAbrir={() => setPanelGlobo(capaPintada.clima ? "clima" : "comunas")} />
      )}
      {/* la guía de primera vez sale al explorar el mapa desde la portada; con un reporte abierto ya hay bastante en pantalla */}
      {/* la guía de primera vez no tapa una herramienta que ya se abrió (un caso de la portada) */}
      {enInicio && verMapa && !panelGlobo && config && !sinGlobo && <Guia />}

      {!enInicio && !enConjunto && hayPluma && s.afectacion && (
        <ControlAfectacion a={s.afectacion} escenario={escenario} onEscenario={setEscenario} hora={hora} onHora={setHora}
                           fondoOscuro={modo !== "osm"} />
      )}
    </div>
  );
}
