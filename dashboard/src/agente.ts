import { useConversation } from "@elevenlabs/react";
import { useCallback, useEffect, useRef, useState } from "react";
import { anotarHallazgo, sugerirMejora, vozSesion } from "./api";
import { etiquetaLugar, MAX_EN_CURSO, type Investigacion } from "./investigaciones";
import type { Consulta, Hallazgo } from "./tipos";
import { detener as detenerNarracion, estadoVoces, useVoces } from "./voces";

/** Lo que se ve en el hilo: mensajes y lo que hizo el agente con sus herramientas. */
export type Item =
  | { id: string; tipo: "persona"; texto: string }
  | { id: string; tipo: "agente"; texto: string }
  | { id: string; tipo: "hallazgo"; hallazgo: Hallazgo }
  | { id: string; tipo: "investigando"; inv: string; lugar: string; pregunta: string }
  | { id: string; tipo: "listo"; inv?: string; texto: string; ok: boolean }
  | { id: string; tipo: "aviso"; texto: string };

export type EstadoAgente = "apagado" | "conectando" | "conectado" | "error";

/** «/mejoras que se pueda…» (o «/mejora»): una sugerencia para el equipo. Devuelve el texto, o null si no es eso. */
export function comandoMejoras(texto: string): string | null {
  const m = /^\/mejoras?(?=$|[\s:,.-])[\s:,.-]*/i.exec(texto.trim());
  return m ? texto.trim().slice(m[0].length).trim() : null;
}

/**
 * Lo que terminó mientras conversaban (una investigación, el resumen comparativo). El turnero se lo cuenta a AnIA
 * apenas nadie está hablando, uno a la vez; así la respuesta suena sola sin pisar a nadie.
 */
export interface Aviso {
  clave: string;
  /** La primera línea: «Terminó la investigación #2: Copiapó.» */
  titulo: string;
  texto: string;
  /** Lo que se ve en el hilo: «✓ Copiapó listo». */
  etiqueta: string;
  ok: boolean;
  inv?: string;
  conjunto?: boolean;
}

/** Prefijo de los mensajes de la pantalla (no los dijo la persona): igual que AVISO en hif/zona/voz.py. */
export const AVISO = "[Aviso de la app";
const SILENCIO = 1500; // ms sin voz ni teclas antes de entregar un aviso
const MANTENER_SILENCIO = 15_000; // ms: menos que el turn_timeout (30 s) del agente, para que no hable sola
const ESPERA_RESPUESTA = 10_000; // ms: si AnIA no responde (p. ej. usó skip_turn), el turnero no se queda esperando
const VOZ = 0.5; // puntaje de voz (VAD de ElevenLabs) desde el que la persona está hablando
const VOZ_SEGURA = 0.7; // …y desde el que, sostenido, corta la narración

let contador = 0;
const id = () => `i${Date.now()}-${contador++}`;
const normal = (t: string) => t.replace(/\s+/g, " ").trim();
export const SALUDO_POR_DEFECTO = "¡Hola! Soy AnIA, ¿en qué te puedo ayudar?";
// Respaldo para salas con mucho eco: ?microfono=turnos pausa el micrófono mientras suena una voz (no se puede
// interrumpir hablando, pero queda el botón Callar).
const POR_TURNOS = typeof window !== "undefined" && new URLSearchParams(window.location.search).get("microfono") === "turnos";

interface Opciones {
  /** Empieza (o encuentra) la investigación de un lugar y vuelve al tiro. `listo`: el resultado, si ya terminó. */
  onInvestigar: (c: Consulta) => { inv: Investigacion; nueva: boolean; listo?: string };
  /** Abre el reporte conjunto y pide el resumen comparativo; devuelve lo que se le dice al agente. */
  onConjunto: (lugares: string[]) => string;
  /** Lleva el globo y el panel a un lugar; devuelve lo que se le dice al agente. */
  onMostrar: (lugar: string) => string;
  /** «Toma acción»: abre los pasos (o uno, con los detalles para la carta) y devuelve lo que se le dice al agente. */
  onAccion: (p: { lugar: string; paso: string; detalles: string }) => Promise<string>;
  /** «Tu cuadra»: lee lo que hay alrededor de un punto exacto y devuelve lo que se le dice al agente. */
  onCuadra: (p: { lugar: string; pisos?: number; viviendas?: number }) => Promise<string>;
  /** Las investigaciones de la conversación, en una línea por lugar. */
  resumenLugares: () => string;
  /** Se entregó un aviso: el globo va a ese lugar mientras AnIA lo cuenta. */
  onAvisoEntregado?: (a: Aviso) => void;
  /** Perfil elegido en los chips «¿Quién pregunta?». */
  perfil: string;
  /** Comuna que se está mirando, para que un hallazgo sin lugar quede en esa zona. */
  comuna?: string;
  /** Con esto abre AnIA la conversación (viene de /api/salud). */
  saludo?: string;
}

/**
 * Pide el micrófono al navegador en el mismo toque del botón. Devuelve "" si lo dio o, si no, qué pasó y qué hacer,
 * en simple. Antes el permiso se pedía recién al abrir la sesión: si el teléfono lo negaba, la pantalla decía
 * «Permission denied» (o solo «AnIA no respondió») y el botón quedaba pintado como si estuviera escuchando.
 */
async function pedirMicrofono(): Promise<string> {
  if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
    return "Este navegador no deja usar el micrófono en esta dirección (hace falta https). Puedes escribirle a AnIA.";
  }
  try {
    const flujo = await navigator.mediaDevices.getUserMedia({ audio: true });
    flujo.getTracks().forEach((t) => t.stop()); // solo era para el permiso: la sesión abre el suyo
    return "";
  } catch (e) {
    const nombre = (e as DOMException).name;
    if (nombre === "NotAllowedError" || nombre === "SecurityError") {
      return "El navegador no tiene permiso para usar el micrófono. Toca el ícono que está a la izquierda de la dirección, "
        + "entra a Permisos, deja Micrófono en «Permitir» y vuelve a tocar el micrófono. Si no aparece, revisa en los "
        + "ajustes del teléfono que el navegador tenga permiso de micrófono. Mientras tanto puedes escribirle a AnIA.";
    }
    if (nombre === "NotFoundError" || nombre === "OverconstrainedError") return "No encontramos un micrófono en este equipo. Puedes escribirle a AnIA.";
    if (nombre === "NotReadableError" || nombre === "AbortError") {
      return "Otra aplicación está usando el micrófono (¿una llamada o una grabación?). Ciérrala y vuelve a tocar el micrófono.";
    }
    return `No se pudo abrir el micrófono (${nombre || (e as Error).message}). Puedes escribirle a AnIA.`;
  }
}

export function useAgente(opciones: Opciones) {
  const { saludo = SALUDO_POR_DEFECTO } = opciones;
  const [items, setItems] = useState<Item[]>([]);
  const [hallazgos, setHallazgos] = useState<Hallazgo[]>([]);
  const [estado, setEstado] = useState<EstadoAgente>("apagado");
  const [voz, setVoz] = useState(false); // ¿la sesión es de voz? (AnIA responde hablando)
  const [microfono, setMicrofono] = useState(false); // ¿la persona quiere el micrófono abierto?
  const [pensando, setPensando] = useState(false);
  const [callada, setCallada] = useState(false); // la persona tocó «Callar»: el resto de esa respuesta no suena
  const [hayAvisos, setHayAvisos] = useState(0);
  const [error, setError] = useState("");
  // por qué no se pudo abrir el micrófono, en simple ("" si no hay problema): la conversación sigue por escrito
  const [sinMicrofono, setSinMicrofono] = useState("");
  const { sonando, cargando } = useVoces();

  const ref = useRef({ ...opciones, saludo, hallazgos, items, voz, estado });
  ref.current = { ...opciones, saludo, hallazgos, items, voz, estado };
  const pendientes = useRef<string[]>([]);
  const ultimoEscrito = useRef("");
  const agregar = useCallback((it: Item) => setItems((xs) => {
    const nuevos = [...xs, it];
    ref.current.items = nuevos;
    return nuevos;
  }), []);
  // AnIA saluda una sola vez por conversación: la primera sesión abre con el saludo (que ya está en el hilo, así que
  // su eco no se repite); las siguientes (al cambiar entre texto y voz) abren sin saludo y con lo conversado.
  const yaSaludo = useRef(false);
  const ecoSaludo = useRef(false);
  const continuar = useRef(false);
  const saludoEnHilo = useCallback(() => {
    if (!ref.current.items.length) {
      const it: Item = { id: id(), tipo: "agente", texto: ref.current.saludo };
      ref.current.items = [it];
      setItems([it]);
    }
  }, []);

  // ---------- el turnero: quién tiene la palabra ----------
  const avisos = useRef<Aviso[]>([]);
  const esperandoDesde = useRef(0); // >0: AnIA va a responder (se le mandó algo o la persona terminó de hablar)
  const ultimaVoz = useRef(0); // la última vez que la persona habló (VAD)
  const vozDesde = useRef(0); // desde cuándo la persona habla sin parar (para cortar la narración)
  const ultimaTecla = useRef(0);
  const ultimoAgente = useRef(0);

  const conversacion = useConversation({
    onConnect: () => {
      setEstado("conectado");
      setError("");
      const c = conversacionRef.current;
      const { perfil: p, items: hilo } = ref.current;
      if (p) c?.sendContextualUpdate(`La persona eligió el perfil «${p}».`);
      // al cambiar entre texto y voz la sesión es nueva: el agente recibe lo conversado hasta ahora
      // (sin los mensajes que todavía no se envían: esos van enseguida como mensajes de la persona)
      if (continuar.current) {
        const dichos = hilo.filter((x) => x.tipo === "persona" || x.tipo === "agente") as { tipo: string; texto: string }[];
        const previos = dichos.slice(0, dichos.length - pendientes.current.length).slice(-12);
        if (previos.length) {
          c?.sendContextualUpdate(`Conversación hasta ahora:\n${previos.map((x) => `${x.tipo === "persona" ? "Persona" : "Tú"}: ${x.texto}`).join("\n")}`);
        }
        const lugares = ref.current.resumenLugares();
        if (lugares) c?.sendContextualUpdate(`Lugares de esta conversación: ${lugares}`);
      }
      for (const t of pendientes.current.splice(0)) {
        esperandoDesde.current = Date.now();
        c?.sendUserMessage(t);
      }
    },
    onDisconnect: () => { setEstado("apagado"); setPensando(false); esperandoDesde.current = 0; },
    onError: (m) => { setEstado("error"); setError(String(m)); setPensando(false); },
    onMessage: ({ message: crudo, role }) => {
      // algunos modelos escriben «skip_turn» en vez de llamar la herramienta: eso no va al hilo
      const message = role === "agent" ? crudo?.replace(/\bskip_turn\b/gi, "").trim() : crudo;
      if (!message?.trim()) return;
      if (role === "agent") {
        esperandoDesde.current = 0;
        ultimoAgente.current = Date.now();
        if (ecoSaludo.current) {
          ecoSaludo.current = false;
          if (normal(message) === normal(ref.current.saludo)) return; // el saludo ya está en el hilo
        }
        setPensando(false);
        agregar({ id: id(), tipo: "agente", texto: message });
        return;
      }
      if (message.trimStart().startsWith(AVISO)) return; // el eco de un aviso: en el hilo ya está «✓ Copiapó listo»
      if (!ref.current.voz) return; // por texto, lo que escribió la persona ya está en el hilo
      // en voz, lo que dijo la persona llega transcrito: AnIA va a responder
      esperandoDesde.current = Date.now();
      if (ultimoEscrito.current && normal(message) === ultimoEscrito.current) { ultimoEscrito.current = ""; return; }
      agregar({ id: id(), tipo: "persona", texto: message });
    },
    onVadScore: ({ vadScore }) => {
      const ahora = Date.now();
      if (vadScore >= VOZ) ultimaVoz.current = ahora;
      if (vadScore >= VOZ_SEGURA) {
        if (!vozDesde.current) vozDesde.current = ahora;
        // la persona habla encima de la narración: gana ella
        if (ahora - vozDesde.current > 250 && (estadoVoces().sonando || estadoVoces().cargando)) detenerNarracion();
      } else if (vadScore < 0.3) {
        vozDesde.current = 0;
      }
    },
    // la persona interrumpió a AnIA: la narración tampoco sigue
    onInterruption: () => detenerNarracion(),
    // lo que AnIA alcanzó a decir antes de que la interrumpieran: el hilo muestra eso, no la respuesta entera
    onAgentResponseCorrection: ({ original_agent_response: original, corrected_agent_response: dicho }) => {
      setItems((xs) => {
        const i = xs.map((x) => x.tipo === "agente" && normal(x.texto) === normal(original)).lastIndexOf(true);
        if (i < 0) return xs;
        const nuevos = xs.map((x, j) => (j === i ? { ...x, texto: `${dicho.trim()}…` } : x));
        ref.current.items = nuevos;
        return nuevos;
      });
    },
  });
  const conversacionRef = useRef(conversacion);
  conversacionRef.current = conversacion;

  const hablando = conversacion.isSpeaking;
  const conectado = conversacion.status === "connected";
  const narrando = !!(sonando || cargando);

  // El micrófono queda abierto mientras AnIA habla: así la persona la puede interrumpir (el navegador cancela el eco).
  // Por turnos (?microfono=turnos), se pausa mientras suena una voz.
  const silenciado = !microfono || (POR_TURNOS && (hablando || narrando));
  useEffect(() => {
    if (voz && conectado) conversacionRef.current.setMuted(silenciado);
  }, [voz, conectado, silenciado]);

  // ---------- Callar: el resto de la respuesta de AnIA no suena ----------
  const callar = useCallback((motivo = "La persona te hizo callar") => {
    const c = conversacionRef.current;
    if (!ref.current.voz || c.status !== "connected" || !c.isSpeaking) return;
    c.setVolume({ volume: 0 });
    setCallada(true);
    c.sendContextualUpdate(`${motivo}: no escuchó el final de tu última respuesta. `
      + "No la repitas salvo que te lo pida; espera a que hable.");
  }, []);
  // vuelve el volumen cuando AnIA lleva medio segundo escuchando (ya terminó esa respuesta)
  useEffect(() => {
    if (hablando || !callada) return;
    const t = setTimeout(() => {
      setCallada(false);
      if (conversacionRef.current.status === "connected" && ref.current.voz) conversacionRef.current.setVolume({ volume: 1 });
    }, 500);
    return () => clearTimeout(t);
  }, [hablando, callada]);
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      callar("La persona te hizo callar con la tecla Esc");
      detenerNarracion();
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, [callar]);

  // ---------- una voz a la vez: gana la que empezó última ----------
  const antes = useRef({ hablando: false, narrando: false });
  useEffect(() => {
    if (hablando && !antes.current.hablando && narrando) detenerNarracion(); // AnIA empezó a hablar
    if (narrando && !antes.current.narrando && hablando) callar("La persona puso a sonar la narración del reporte");
    antes.current = { hablando, narrando };
  }, [hablando, narrando, callar]);
  // mientras suena la narración la persona está escuchando: que no corra la espera de turno de AnIA
  useEffect(() => {
    if (!narrando || !voz || !conectado) return;
    const t = setInterval(() => conversacionRef.current.sendUserActivity(), 2000);
    return () => clearInterval(t);
  }, [narrando, voz, conectado]);

  // ---------- las herramientas: responden al tiro; lo largo llega después como aviso ----------
  const herramientas = useRef({
    anotar_hallazgo: async (p: Record<string, unknown>) => {
      try {
        const h = await anotarHallazgo({ tipo: String(p.tipo ?? "otro"), descripcion: String(p.descripcion ?? ""),
                                         lugar: String(p.lugar ?? "") || ref.current.comuna || "" });
        setHallazgos((xs) => [...xs, h]);
        agregar({ id: id(), tipo: "hallazgo", hallazgo: h });
        return `Anotado: ${h.etiqueta}${h.lugar ? ` (${h.lugar})` : ""}. A quién acudir: ${h.accion.destinatario} (${h.accion.canal}). Es una declaración de la persona, no un dato verificado.`;
      } catch (e) {
        return `No se pudo anotar: ${(e as Error).message}`;
      }
    },
    investigar: async (p: Record<string, unknown>) => {
      const consulta: Consulta = { lugar: String(p.lugar ?? "").trim(), pregunta: String(p.pregunta ?? "").trim(),
                                   perfil: String(p.perfil ?? "") || ref.current.perfil, lente: "" };
      if (!consulta.pregunta) return "Falta la pregunta: pregúntale a la persona qué quiere saber.";
      const { inv, nueva, listo } = ref.current.onInvestigar(consulta);
      const lugar = etiquetaLugar(inv);
      if (nueva) agregar({ id: id(), tipo: "investigando", inv: inv.id, lugar, pregunta: consulta.pregunta });
      const que = listo ? `La investigación #${inv.n} (${lugar}) ya había terminado. Cuéntale el resultado ahora:\n${listo}`
        : !nueva ? `Ya estaba revisando ${lugar} (#${inv.n}); sigue en curso.`
        : inv.enEspera ? `${lugar} (#${inv.n}) quedó en fila: ya hay ${MAX_EN_CURSO} lugares revisándose a la vez y empieza apenas termine uno.`
        : `Empecé a revisar ${lugar} (investigación #${inv.n}).`;
      return listo ? que : `${que} El resultado te llegará como «[Aviso de la app]»: no lo adelantes. `
        + `Confirma en una frase y sigue conversando.\nLugares de esta conversación: ${ref.current.resumenLugares()}`;
    },
    reporte_conjunto: async (p: Record<string, unknown>) =>
      ref.current.onConjunto(Array.isArray(p.lugares) ? p.lugares.map(String).filter((x) => x.trim()) : []),
    mostrar_lugar: async (p: Record<string, unknown>) => ref.current.onMostrar(String(p.lugar ?? "")),
    tomar_accion: async (p: Record<string, unknown>) => {
      try {
        return await ref.current.onAccion({ lugar: String(p.lugar ?? "").trim(), paso: String(p.paso ?? "").trim(),
                                            detalles: String(p.detalles ?? "").trim() });
      } catch (e) {
        return `No pude abrir los pasos: ${(e as Error).message}. Dile que los tiene en «Toma acción», bajo el reporte.`;
      }
    },
    revisar_cuadra: async (p: Record<string, unknown>) => {
      const entero = (v: unknown) => (Number.isFinite(Number(v)) && String(v ?? "").trim() !== "" ? Math.round(Number(v)) : undefined);
      try {
        return await ref.current.onCuadra({ lugar: String(p.lugar ?? "").trim(), pisos: entero(p.pisos), viviendas: entero(p.viviendas) });
      } catch (e) {
        return `No pude leer la cuadra: ${(e as Error).message}. Dile que puede verla con el botón «Tu cuadra» del mapa.`;
      }
    },
  });
  if (import.meta.env.DEV) (window as unknown as { __anIA: unknown }).__anIA = herramientas.current; // pruebas de punta a punta
  // ...y para ver el hilo con mensajes sin abrir una conversación de verdad (que gasta): __anIAHilo({ id, tipo, texto })
  if (import.meta.env.DEV) (window as unknown as { __anIAHilo: unknown }).__anIAHilo = agregar;

  const abrir = useCallback(async (conVoz: boolean) => {
    setEstado("conectando");
    try {
      const signedUrl = await vozSesion();
      continuar.current = yaSaludo.current;
      ecoSaludo.current = !yaSaludo.current;
      yaSaludo.current = true;
      conversacionRef.current.startSession({
        signedUrl,
        textOnly: !conVoz,
        // La primera sesión abre con el saludo de AnIA; al cambiar entre texto y voz, sin volver a saludar.
        overrides: { conversation: { textOnly: !conVoz },
                     agent: { firstMessage: continuar.current ? "" : ref.current.saludo } },
        clientTools: herramientas.current,
      });
    } catch (e) {
      setEstado("error");
      setError((e as Error).message);
      setPensando(false);
    }
  }, []);

  /** Algo terminó: se le cuenta a AnIA apenas nadie esté hablando. */
  const avisar = useCallback((a: Aviso) => {
    if (avisos.current.some((x) => x.clave === a.clave)) return;
    avisos.current.push(a);
    setHayAvisos(avisos.current.length);
  }, []);

  useEffect(() => {
    if (!hayAvisos) return;
    const t = setInterval(() => {
      if (!avisos.current.length) { setHayAvisos(0); return; }
      const c = conversacionRef.current;
      if (c.status !== "connected") {
        // la sesión se cerró (por ejemplo, por tiempo): se reabre en el mismo modo para contarlo
        if (ref.current.estado === "apagado" && yaSaludo.current) void abrir(ref.current.voz);
        return;
      }
      const ahora = Date.now();
      // por voz la narración también tiene la palabra; por texto AnIA escribe y no se cruzan
      const narra = ref.current.voz && (!!estadoVoces().sonando || !!estadoVoces().cargando);
      const ocupado = c.isSpeaking || narra
        || (esperandoDesde.current > 0 && ahora - esperandoDesde.current < ESPERA_RESPUESTA)
        || ahora - ultimaVoz.current < SILENCIO || ahora - ultimaTecla.current < SILENCIO
        || ahora - ultimoAgente.current < 800;
      if (ocupado) return;
      const a = avisos.current.shift()!;
      const quedan = avisos.current.length;
      setHayAvisos(quedan);
      esperandoDesde.current = ahora;
      setPensando(true);
      const breve = quedan ? ` (Hay ${quedan} ${quedan === 1 ? "resultado más esperando" : "resultados más esperando"}: sé breve.)` : "";
      c.sendUserMessage(`${AVISO} · no lo dijo la persona] ${a.titulo}${breve}\n${a.texto}`);
      agregar({ id: id(), tipo: "listo", inv: a.inv, texto: a.etiqueta, ok: a.ok });
      ref.current.onAvisoEntregado?.(a);
    }, 400);
    return () => clearInterval(t);
  }, [hayAvisos, abrir, agregar]);

  // En silencio, ElevenLabs le devuelve el turno a AnIA a los `turn_timeout` s (máx. 30) y ella habla sola aunque el
  // prompt le pida skip_turn. Mientras nadie espera nada de ella, la pantalla marca actividad y ese reloj no se cumple.
  useEffect(() => {
    const t = setInterval(() => {
      const c = conversacionRef.current;
      if (c.status !== "connected" || c.isSpeaking || avisos.current.length) return;
      if (esperandoDesde.current > 0 && Date.now() - esperandoDesde.current < ESPERA_RESPUESTA) return;
      c.sendUserActivity();
    }, MANTENER_SILENCIO);
    return () => clearInterval(t);
  }, []);

  const enviar = useCallback((texto: string) => {
    const t = texto.trim();
    if (!t) return;
    const mejora = comandoMejoras(t);
    if (mejora !== null) { // va al equipo, no a AnIA: no abre la conversación ni gasta
      agregar({ id: id(), tipo: "persona", texto: t });
      if (!mejora) {
        agregar({ id: id(), tipo: "aviso", texto: "Escribe tu idea después de /mejoras, por ejemplo: «/mejoras que se pueda descargar el mapa»." });
        return;
      }
      const ultima = [...ref.current.items].reverse().find((x) => x.tipo === "investigando");
      sugerirMejora({ texto: mejora, lugar: ref.current.comuna || (ultima?.tipo === "investigando" ? ultima.lugar : ""),
                      pregunta: ultima?.tipo === "investigando" ? ultima.pregunta : "", pantalla: "chat" })
        .then(() => agregar({ id: id(), tipo: "aviso", texto: "¡Gracias! Tu sugerencia le llegó al equipo, que la va a revisar." }))
        .catch((e) => agregar({ id: id(), tipo: "aviso", texto: `No pudimos guardar tu sugerencia: ${(e as Error).message}` }));
      return;
    }
    saludoEnHilo();
    agregar({ id: id(), tipo: "persona", texto: t });
    ultimoEscrito.current = normal(t);
    setPensando(true);
    detenerNarracion(); // la persona tomó la palabra
    if (conversacionRef.current.status === "connected") {
      esperandoDesde.current = Date.now();
      conversacionRef.current.sendUserMessage(t);
    } else {
      pendientes.current.push(t);
      if (estado === "apagado" || estado === "error") void abrir(ref.current.voz);
    }
  }, [abrir, agregar, estado, saludoEnHilo]);

  /** La persona escribe: la narración se corta y AnIA no toma el turno mientras tanto. */
  const escribiendo = useCallback(() => {
    ultimaTecla.current = Date.now();
    detenerNarracion();
    if (conversacionRef.current.status === "connected") conversacionRef.current.sendUserActivity();
  }, []);

  /** El botón del micrófono. La primera vez abre la sesión de voz; después solo enciende o apaga el micrófono:
   *  AnIA sigue respondiendo con voz aunque la persona prefiera escribir. */
  const alternarMicrofono = useCallback(() => {
    const status = conversacionRef.current.status;
    if (ref.current.voz && (status === "connected" || status === "connecting")) {
      setMicrofono((m) => !m);
      return;
    }
    setSinMicrofono("");
    // primero el permiso, en el mismo toque: sin él no se abre la voz y el botón no queda prendido
    void pedirMicrofono().then((motivo) => {
      if (motivo) { setSinMicrofono(motivo); return; }
      setVoz(true);
      ref.current.voz = true;
      setMicrofono(true);
      detenerNarracion(); // desde ahora las respuestas las dice AnIA
      saludoEnHilo(); // si empieza hablando, AnIA saluda en voz y el saludo queda escrito en el hilo
      if (conversacionRef.current.status === "connected") conversacionRef.current.endSession(); // de la sesión de texto a una de voz
      void abrir(true);
    });
  }, [abrir, saludoEnHilo]);

  /** «Terminar»: se corta la conversación (y el micrófono). El hilo queda; si vuelve a escribir, sigue sin saludo. */
  const terminar = useCallback(() => {
    avisos.current = []; // sin esto, un aviso pendiente reabriría la sesión
    setHayAvisos(0);
    pendientes.current = [];
    esperandoDesde.current = 0;
    setPensando(false);
    setMicrofono(false);
    setVoz(false);
    ref.current.voz = false;
    detenerNarracion();
    if (conversacionRef.current.status === "connected") conversacionRef.current.endSession();
  }, []);

  const reiniciar = useCallback(() => {
    if (conversacionRef.current.status === "connected") conversacionRef.current.endSession();
    pendientes.current = [];
    avisos.current = [];
    esperandoDesde.current = 0;
    setHayAvisos(0);
    yaSaludo.current = false;
    ecoSaludo.current = false;
    ref.current.items = [];
    setItems([]);
    setHallazgos([]);
    setPensando(false);
    setVoz(false);
    setMicrofono(false);
    setCallada(false);
    detenerNarracion();
  }, []);

  // la persona cierra la pestaña: se corta la sesión (no queda el micrófono abierto)
  useEffect(() => () => { if (conversacionRef.current.status === "connected") conversacionRef.current.endSession(); }, []);

  return {
    saludo, items, hallazgos, estado, voz, microfono, silenciado, narrando, error, sinMicrofono, pensando, hablando, callada,
    /** ¿Ya hay conversación? (sin ella, lo que termina no se le avisa a AnIA) */
    conversando: items.length > 0,
    /** ¿AnIA dice las respuestas con su voz? (si no, suena la narración del reporte) */
    enVoz: voz && conectado,
    /** El estado real del micrófono según el SDK (para depurar y para las pruebas). */
    mudo: conversacion.isMuted,
    enviar, escribiendo, alternarMicrofono, reiniciar, terminar, callar, avisar,
    /** Contexto para AnIA sin que responda (p. ej. la persona agregó un lugar desde la pantalla). */
    contar: (texto: string) => { if (conversacionRef.current.status === "connected") conversacionRef.current.sendContextualUpdate(texto); },
  };
}

export type Agente = ReturnType<typeof useAgente>;
