import { useSyncExternalStore } from "react";
import { leer } from "./api";
import type { Frase } from "./tipos";

/**
 * Un solo canal para la narración de los reportes («▶ Escuchar» y la respuesta que suena sola): nunca suenan dos
 * audios a la vez. Las narraciones automáticas hacen fila; la que pide la persona corta lo que suena.
 * La voz de AnIA va por el SDK de ElevenLabs: agente.ts decide quién gana (la voz que empezó última).
 */
export interface Pedido { clave: string; frases: Frase[] }
export interface EstadoVoces { sonando: string | null; cargando: string | null }

let estado: EstadoVoces = { sonando: null, cargando: null };
let cola: Pedido[] = [];
let audio: HTMLAudioElement | null = null;
let url = "";
let turno = 0; // cambia al detener: una carga en curso ya no suena
const oyentes = new Set<() => void>();

function fijar(e: EstadoVoces) {
  estado = e;
  for (const f of oyentes) f();
}

function soltar() {
  audio?.pause();
  audio = null;
  if (url) URL.revokeObjectURL(url);
  url = "";
}

function siguiente() {
  const p = cola.shift();
  if (p) void reproducir(p, true);
}

async function reproducir(p: Pedido, automatico: boolean): Promise<void> {
  const mio = ++turno;
  soltar();
  fijar({ sonando: null, cargando: p.clave });
  try {
    const blob = await leer(p.frases);
    if (mio !== turno) return; // se detuvo mientras cargaba
    url = URL.createObjectURL(blob);
    const a = new Audio(url);
    audio = a;
    a.onended = () => {
      if (mio !== turno) return;
      soltar();
      fijar({ sonando: null, cargando: null });
      siguiente();
    };
    await a.play();
    if (mio !== turno) return;
    fijar({ sonando: p.clave, cargando: null });
  } catch (e) {
    if (mio !== turno) return;
    soltar();
    fijar({ sonando: null, cargando: null });
    if (!automatico) throw e; // el botón muestra el error
    cola = []; // el navegador no deja sonar solo (sin un toque antes): quedan los botones «Escuchar»
  }
}

/** Una narración automática: suena cuando termine lo que está sonando. */
export function encolar(p: Pedido) {
  if (estado.sonando === p.clave || estado.cargando === p.clave || cola.some((x) => x.clave === p.clave)) return;
  if (estado.sonando || estado.cargando) cola.push(p);
  else void reproducir(p, true);
}

/** «▶ Escuchar»: corta lo que suena y lee esto (si ya sonaba, lo detiene). */
export async function tocar(p: Pedido): Promise<void> {
  if (estado.sonando === p.clave || estado.cargando === p.clave) {
    detener();
    return;
  }
  cola = [];
  await reproducir(p, false);
}

/** Corta lo que suena y vacía la fila: la persona (o AnIA) tomó la palabra. */
export function detener() {
  turno++;
  cola = [];
  soltar();
  if (estado.sonando || estado.cargando) fijar({ sonando: null, cargando: null });
}

export const estadoVoces = () => estado;

function suscribir(f: () => void) {
  oyentes.add(f);
  return () => { oyentes.delete(f); };
}

export function useVoces(): EstadoVoces {
  return useSyncExternalStore(suscribir, estadoVoces);
}
