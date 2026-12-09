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
let audio: HTMLAudioElement | null = null; // lo que suena ahora (el canal, mientras lee)
let url = "";

/**
 * El reproductor es uno solo y se «desbloquea» con un toque de la persona.
 *
 * En un teléfono, sobre todo en iOS, el navegador solo deja sonar un audio que parte dentro de un toque. «Escuchar»
 * primero baja el audio y recién después lo reproduce: para entonces el toque ya venció y el navegador lo bloqueaba,
 * sin sonido. Con un reproductor que ya sonó una vez dentro de un toque (aquí, 0,05 s de silencio), el navegador deja
 * que ese mismo reproductor suene después por código. Se desbloquea con el primer toque en la página y, por si acaso,
 * otra vez al tocar «Escuchar».
 */
let canal: HTMLAudioElement | null = null;
let desbloqueado = false;
let desbloqueando = false; // un intento a la vez: un toque dispara touchend y click
const SILENCIO = "data:audio/wav;base64,UklGRrQBAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YZABAACAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICA";

export function desbloquear(): void {
  if (desbloqueado || desbloqueando || typeof Audio === "undefined") return;
  const a = canal ?? (canal = new Audio());
  a.preload = "auto";
  a.setAttribute("playsinline", "");
  if (audio === a) return; // está leyendo: ya suena
  desbloqueando = true;
  a.src = SILENCIO;
  const intento = a.play();
  if (!intento) { desbloqueando = false; return; }
  intento.then(() => {
    desbloqueado = true;
    if (a.src === SILENCIO) a.pause();
  }).catch(() => { /* sin toque válido todavía: se intenta en el siguiente */ })
    .finally(() => { desbloqueando = false; });
}

if (typeof window !== "undefined") {
  // click, touchend y keydown son los gestos que los navegadores aceptan para dejar sonar audio
  for (const gesto of ["click", "touchend", "keydown"]) {
    window.addEventListener(gesto, desbloquear, { capture: true, passive: true });
  }
}
let turno = 0; // cambia al detener: una carga en curso ya no suena
const oyentes = new Set<() => void>();

function fijar(e: EstadoVoces) {
  estado = e;
  for (const f of oyentes) f();
}

function soltar() {
  audio?.pause();
  audio = null; // el canal se conserva: ya está desbloqueado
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
    const a = canal ?? (canal = new Audio());
    a.src = url;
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
    if (!automatico) {
      // el botón muestra el error; si fue el navegador el que no dejó sonar, se dice cómo seguir
      const nombre = (e as DOMException)?.name;
      if (nombre === "NotAllowedError") throw new Error("El navegador no dejó sonar el audio. Toca «Escuchar» otra vez.");
      throw e;
    }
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
  desbloquear(); // dentro del toque, antes de esperar al audio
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
