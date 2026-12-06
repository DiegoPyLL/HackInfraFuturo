import { useConversation } from "@elevenlabs/react";
import { useCallback, useEffect, useRef, useState } from "react";
import { anotarHallazgo, vozSesion } from "./api";
import type { Estado } from "./estado";
import { condensar, textoAgente } from "./reporte";
import type { Consulta, Hallazgo } from "./tipos";

/** Lo que se ve en el hilo: mensajes y lo que hizo el agente con sus herramientas. */
export type Item =
  | { id: string; tipo: "persona"; texto: string }
  | { id: string; tipo: "agente"; texto: string }
  | { id: string; tipo: "hallazgo"; hallazgo: Hallazgo }
  | { id: string; tipo: "investigando"; lugar: string; pregunta: string }
  | { id: string; tipo: "aviso"; texto: string };

export type EstadoAgente = "apagado" | "conectando" | "conectado" | "error";

// ElevenLabs espera a una herramienta de cliente 120 s como máximo; respondemos antes y, si la investigación
// sigue, el resultado le llega al agente después como actualización de contexto.
const ESPERA_MAXIMA = 110_000;

let contador = 0;
const id = () => `i${Date.now()}-${contador++}`;
const normal = (t: string) => t.replace(/\s+/g, " ").trim();
export const SALUDO_POR_DEFECTO = "¡Hola! Soy AnIA, ¿en qué te puedo ayudar?";

interface Opciones {
  /** Corre la investigación de siempre (el globo, los 4 pasos) y entrega el estado final. */
  onInvestigar: (c: Consulta) => Promise<Estado>;
  /** Perfil elegido en los chips «¿Quién pregunta?». */
  perfil: string;
  /** Comuna ya ubicada, para que un hallazgo sin lugar quede en la zona que se está mirando. */
  comuna?: string;
  /** Con esto abre AnIA la conversación (viene de /api/salud). */
  saludo?: string;
}

export function useAgente({ onInvestigar, perfil, comuna, saludo = SALUDO_POR_DEFECTO }: Opciones) {
  const [items, setItems] = useState<Item[]>([]);
  const [hallazgos, setHallazgos] = useState<Hallazgo[]>([]);
  const [estado, setEstado] = useState<EstadoAgente>("apagado");
  const [voz, setVoz] = useState(false); // ¿la sesión es de voz? (AnIA responde hablando)
  const [microfono, setMicrofono] = useState(false); // ¿la persona quiere el micrófono abierto?
  const [narrando, setNarrando] = useState(false); // ¿suena la narración del reporte («Escuchar»)?
  const [pausaEco, setPausaEco] = useState(false);
  const [esperaSaludo, setEsperaSaludo] = useState(false); // la sesión de voz recién abre: AnIA va a saludar
  const [pensando, setPensando] = useState(false);
  const [error, setError] = useState("");

  const ref = useRef({ onInvestigar, perfil, comuna, hallazgos, items, voz, saludo });
  ref.current = { onInvestigar, perfil, comuna, hallazgos, items, voz, saludo };
  const pendientes = useRef<string[]>([]);
  const ultimoEscrito = useRef("");
  const agregar = useCallback((it: Item) => setItems((xs) => [...xs, it]), []);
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
      }
      for (const t of pendientes.current.splice(0)) c?.sendUserMessage(t);
    },
    onDisconnect: () => { setEstado("apagado"); setPensando(false); },
    onError: (m) => { setEstado("error"); setError(String(m)); setPensando(false); },
    onMessage: ({ message, role }) => {
      if (!message?.trim()) return;
      if (role === "agent") {
        if (ecoSaludo.current) {
          ecoSaludo.current = false;
          if (normal(message) === normal(ref.current.saludo)) return; // el saludo ya está en el hilo
        }
        setPensando(false);
        agregar({ id: id(), tipo: "agente", texto: message });
      } else if (ref.current.voz) {
        // en voz, lo que dijo la persona llega transcrito; lo que escribió ya está en el hilo
        if (ultimoEscrito.current && normal(message) === ultimoEscrito.current) { ultimoEscrito.current = ""; return; }
        agregar({ id: id(), tipo: "persona", texto: message });
      }
    },
  });
  const conversacionRef = useRef(conversacion);
  conversacionRef.current = conversacion;

  // Mientras AnIA habla (o suena la narración del reporte) el micrófono no escucha: así no capta esa voz.
  // Después de hablar espera un momento más, para no tomar la cola del audio como si fuera la persona.
  const hablando = conversacion.isSpeaking;
  useEffect(() => {
    if (hablando) { setPausaEco(true); setEsperaSaludo(false); return; }
    const t = setTimeout(() => setPausaEco(false), 600);
    return () => clearTimeout(t);
  }, [hablando]);
  // si el saludo no llega a sonar (por ejemplo, sin audio), el micrófono no se queda esperando para siempre
  useEffect(() => {
    if (!esperaSaludo) return;
    const t = setTimeout(() => setEsperaSaludo(false), 10_000);
    return () => clearTimeout(t);
  }, [esperaSaludo]);
  const silenciado = !microfono || hablando || pausaEco || narrando || esperaSaludo;
  const conectado = conversacion.status === "connected";
  useEffect(() => {
    if (voz && conectado) conversacionRef.current.setMuted(silenciado);
  }, [voz, conectado, silenciado]);

  const herramientas = useRef({
    anotar_hallazgo: async (p: Record<string, unknown>) => {
      try {
        const h = await anotarHallazgo({ tipo: String(p.tipo ?? "otro"), descripcion: String(p.descripcion ?? ""),
                                         lugar: String(p.lugar ?? "") || ref.current.comuna || "" });
        setHallazgos((xs) => [...xs, h]);
        agregar({ id: id(), tipo: "hallazgo", hallazgo: h });
        return `Anotado: ${h.etiqueta}. A quién acudir: ${h.accion.destinatario} (${h.accion.canal}). Es una declaración de la persona, no un dato verificado.`;
      } catch (e) {
        return `No se pudo anotar: ${(e as Error).message}`;
      }
    },
    investigar: async (p: Record<string, unknown>) => {
      const consulta: Consulta = { lugar: String(p.lugar ?? ""), pregunta: String(p.pregunta ?? ""),
                                   perfil: String(p.perfil ?? "") || ref.current.perfil, lente: "" };
      if (!consulta.pregunta.trim()) return "Falta la pregunta: pregúntale a la persona qué quiere saber.";
      agregar({ id: id(), tipo: "investigando", lugar: consulta.lugar, pregunta: consulta.pregunta });
      const trabajo = ref.current.onInvestigar(consulta);
      const final = await Promise.race([trabajo, new Promise<null>((r) => setTimeout(() => r(null), ESPERA_MAXIMA))]);
      if (!final) {
        void trabajo.then((s) => conversacionRef.current.sendContextualUpdate(
          `La investigación terminó. Resultado:\n${textoAgente(condensar(s, ref.current.hallazgos, consulta.pregunta), s)}`));
        return "La investigación sigue en curso: los resultados van apareciendo en el mapa. Dile que le cuentas apenas termine.";
      }
      return textoAgente(condensar(final, ref.current.hallazgos, consulta.pregunta), final);
    },
  });

  const abrir = useCallback(async (conVoz: boolean) => {
    setEstado("conectando");
    try {
      const signedUrl = await vozSesion();
      continuar.current = yaSaludo.current;
      ecoSaludo.current = !yaSaludo.current;
      yaSaludo.current = true;
      if (conVoz && !continuar.current) setEsperaSaludo(true); // el micrófono espera a que AnIA termine de saludar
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

  const enviar = useCallback((texto: string) => {
    const t = texto.trim();
    if (!t) return;
    saludoEnHilo();
    agregar({ id: id(), tipo: "persona", texto: t });
    ultimoEscrito.current = normal(t);
    setPensando(true);
    if (conversacionRef.current.status === "connected") conversacionRef.current.sendUserMessage(t);
    else {
      pendientes.current.push(t);
      if (estado === "apagado" || estado === "error") void abrir(ref.current.voz);
    }
  }, [abrir, agregar, estado, saludoEnHilo]);

  /** El botón del micrófono. La primera vez abre la sesión de voz; después solo enciende o apaga el micrófono:
   *  AnIA sigue respondiendo con voz aunque la persona prefiera escribir. */
  const alternarMicrofono = useCallback(() => {
    const status = conversacionRef.current.status;
    if (ref.current.voz && (status === "connected" || status === "connecting")) {
      setMicrofono((m) => !m);
      return;
    }
    setVoz(true);
    ref.current.voz = true;
    setMicrofono(true);
    saludoEnHilo(); // si empieza hablando, AnIA saluda en voz y el saludo queda escrito en el hilo
    if (status === "connected") conversacionRef.current.endSession(); // de la sesión de texto a una de voz
    void abrir(true);
  }, [abrir, saludoEnHilo]);

  const reiniciar = useCallback(() => {
    if (conversacionRef.current.status === "connected") conversacionRef.current.endSession();
    pendientes.current = [];
    yaSaludo.current = false;
    ecoSaludo.current = false;
    ref.current.items = [];
    setItems([]);
    setHallazgos([]);
    setPensando(false);
    setVoz(false);
    setMicrofono(false);
    setNarrando(false);
    setEsperaSaludo(false);
  }, []);

  // la persona cierra la pestaña: se corta la sesión (no queda el micrófono abierto)
  useEffect(() => () => { if (conversacionRef.current.status === "connected") conversacionRef.current.endSession(); }, []);

  return {
    saludo, items, hallazgos, estado, voz, microfono, silenciado, narrando, error, pensando, hablando,
    /** El estado real del micrófono según el SDK (para depurar y para las pruebas). */
    mudo: conversacion.isMuted,
    enviar, alternarMicrofono, reiniciar, setNarrando,
    marcarGuardado: (h: Hallazgo, guardado: Hallazgo) =>
      setHallazgos((xs) => xs.map((x) => (x === h ? guardado : x))),
  };
}

export type Agente = ReturnType<typeof useAgente>;
