// «Toma acción» después del reporte: el plan de pasos (hif/zona/actuar.py), la carta firmada, los plazos en días
// hábiles y el seguimiento de lo que la persona ya envió. Los datos personales y los trámites viven solo en este
// navegador (localStorage): nunca van al servidor.

import type { Estado } from "./estado";
import type { Hallazgo } from "./tipos";

const API = `${import.meta.env.BASE_URL}api`;

// ---------- tipos (espejo de hif/zona/actuar.py) ----------

export type TipoPaso = "denuncia" | "reclamo" | "solicitud" | "participacion" | "reunion" | "prevencion";

export interface CanalAccion {
  id: string; organismo: string; modo: string;
  web?: { etiqueta: string; url: string };
  telefono?: { numero: string; texto: string; horario?: string };
  correo?: string; presencial?: string; formulario?: string; como?: string[];
  plazo?: { dias?: number; texto: string; fundamento?: string };
  si_no_responden?: { texto: string; organismo?: string; url?: string; dias?: number; fundamento?: string };
  colectivo?: boolean; buscar?: { etiqueta: string; url: string }; verificado?: string;
}

export interface PorQue { texto: string; fuente: string; url: string; fecha: string; verificado: boolean }

export interface Paso {
  id: string; tipo: TipoPaso; titulo: string; destinatario: string; asunto: string; borrador: string;
  por_que: PorQue[]; urgencia: "alta" | "media" | "baja"; origen: string; colectivo: boolean; nota: string;
  canal: CanalAccion;
  /** Lo que conviene tener a mano (checklist de la acción de la lente), si viene. */
  documentos: { nombre: string; donde: string; para_que: string; url: string }[];
}

export interface PlanAccion {
  pasos: Paso[]; emergencias: { numero: string; nombre: string }[]; aviso: string; comuna: string; lugar: string;
}

// ---------- API ----------

/** Lo que el plan necesita del reporte: sin datos personales (la carta se firma aquí, en el navegador). */
export function cuerpoPlan(s: Estado, hallazgos: Hallazgo[]) {
  const datos = (s.ficha?.datos ?? [])
    .filter((d) => d.extra?.hallazgo || d.clave.startsWith("plan_comunal.en_elaboracion"))
    .map((d) => ({ clave: d.clave, etiqueta: d.etiqueta, valor: d.valor, fuente: d.fuente, url: d.url, fecha: d.fecha,
                   extra: { hallazgo: !!d.extra?.hallazgo } }));
  const proyectos = (s.proyectos?.proyectos ?? [])
    .filter((p) => p.estado === "en_tramite" || p.estado === "sancionado")
    .map((p) => ({ nombre: p.nombre, estado: p.estado, tipo: p.tipo, url: p.url, titular: p.titular, fuente: p.fuente,
                   fecha: p.fecha, multa_uta: p.multa_uta ?? 0, procedimientos: p.procedimientos ?? 0 }));
  const paso = s.respuesta?.disponible ? s.respuesta.siguiente_paso : undefined;
  return {
    lugar: { comuna: s.lugar?.comuna ?? "", nombre: s.lugar?.nombre ?? "" },
    datos, proyectos,
    hallazgos: hallazgos.map((h) => ({ tipo: h.tipo, descripcion: h.descripcion })),
    sugerido: paso ?? {},
    acciones: s.acciones ?? [], // con su checklist de documentos, si lo trae
  };
}

async function error(r: Response): Promise<Error> {
  const detalle = await r.json().catch(() => ({}));
  return new Error(detalle.error ?? `La API respondió ${r.status}`);
}

export async function pedirPlan(cuerpo: unknown, senal?: AbortSignal): Promise<PlanAccion> {
  const r = await fetch(`${API}/actuar`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo), signal: senal,
  });
  if (!r.ok) throw await error(r);
  return r.json();
}

/** Un mensaje anónimo a los vecinos: queda en el mapa (capa Calle), sin nombre y marcado como no verificado. */
export async function dejarMensaje(m: { texto: string; lat?: number; lon?: number; lugar?: string }): Promise<{ id: string; texto: string }> {
  const r = await fetch(`${API}/mensaje`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(m),
  });
  if (!r.ok) throw await error(r);
  return r.json();
}

// ---------- días hábiles (lunes a viernes, sin feriados nacionales) ----------

// Feriados nacionales de Chile 2026 y 2027 (date.nager.at, revisados el 6-dic-2026). Un feriado regional o una
// elección nueva corre el plazo un día: por eso la fecha se muestra como aproximada.
const FERIADOS = new Set([
  "2026-01-01", "2026-04-03", "2026-04-04", "2026-05-01", "2026-05-21", "2026-06-21", "2026-06-29", "2026-07-16",
  "2026-08-15", "2026-09-18", "2026-09-19", "2026-10-12", "2026-10-31", "2026-11-01", "2026-12-08", "2026-12-25",
  "2027-01-01", "2027-03-26", "2027-03-27", "2027-05-01", "2027-05-21", "2027-06-21", "2027-06-28", "2027-07-16",
  "2027-08-15", "2027-09-17", "2027-09-18", "2027-09-19", "2027-10-11", "2027-10-31", "2027-11-01", "2027-12-08",
  "2027-12-25",
]);

const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const desdeIso = (t: string) => new Date(`${t}T12:00:00`);

export function esHabil(d: Date): boolean {
  const dia = d.getDay();
  return dia !== 0 && dia !== 6 && !FERIADOS.has(iso(d));
}

/** El día en que vence un plazo de `dias` días hábiles contado desde el día siguiente a `desde` (ISO). */
export function sumarHabiles(desde: string, dias: number): string {
  const d = desdeIso(desde);
  let n = 0;
  while (n < dias) {
    d.setDate(d.getDate() + 1);
    if (esHabil(d)) n++;
  }
  return iso(d);
}

/** Días hábiles que faltan hasta `hasta` (0 si vence hoy; negativo si ya venció). */
export function habilesHasta(hasta: string, hoy = iso(new Date())): number {
  if (hasta === hoy) return 0;
  const signo = hasta > hoy ? 1 : -1;
  const d = desdeIso(hoy);
  let n = 0;
  while (iso(d) !== hasta) {
    d.setDate(d.getDate() + signo);
    if (esHabil(d)) n += signo;
  }
  return n;
}

export const hoyIso = () => iso(new Date());

export function fechaLarga(t: string): string {
  return desdeIso(t).toLocaleDateString("es-CL", { day: "numeric", month: "long", year: "numeric" });
}

// ---------- la carta ----------

export interface DatosPersonales { nombre: string; rut: string; correo: string; telefono: string; direccion: string }
export const SIN_DATOS: DatosPersonales = { nombre: "", rut: "", correo: "", telefono: "", direccion: "" };

const CLAVE_DATOS = "hif.actuar.datos";

export function leerDatos(): DatosPersonales {
  try {
    return { ...SIN_DATOS, ...JSON.parse(localStorage.getItem(CLAVE_DATOS) ?? "{}") };
  } catch {
    return SIN_DATOS;
  }
}

export function guardarDatos(d: DatosPersonales | null) {
  if (d) localStorage.setItem(CLAVE_DATOS, JSON.stringify(d));
  else localStorage.removeItem(CLAVE_DATOS);
}

const o = (valor: string, marcador: string) => valor.trim() || `[${marcador}]`;

/** La carta completa: encabezado, quién escribe, el borrador, los antecedentes con su fuente y la firma. */
export function carta(p: Paso, d: DatosPersonales, comuna: string, fecha = hoyIso()): string {
  const lineas = [
    `${comuna || "[ciudad]"}, ${fechaLarga(fecha)}`, "",
    "Señor(a)", p.destinatario, "Presente", "",
    `Asunto: ${p.asunto}`, "",
    `${o(d.nombre, "tu nombre completo")}, RUT ${o(d.rut, "tu RUT")}, con domicilio en ${o(d.direccion, "tu dirección")}`
      + `${comuna ? `, comuna de ${comuna}` : ""}, a usted respetuosamente digo:`, "",
    p.borrador,
  ];
  if (p.por_que.length) {
    lineas.push("", "Antecedentes:");
    p.por_que.forEach((x) => {
      const origen = x.verificado
        ? ` (Fuente: ${x.fuente}${x.fecha ? `, ${x.fecha}` : ""}${x.url ? `, ${x.url}` : ""})`
        : " (según mi propia observación)";
      lineas.push(`- ${x.texto}${origen}`);
    });
  }
  lineas.push("", `Solicito que la respuesta se me notifique al correo ${o(d.correo, "tu correo")}.`, "",
              "Saluda atentamente,", "", o(d.nombre, "tu nombre"), `RUT ${o(d.rut, "tu RUT")}`);
  if (d.telefono.trim()) lineas.push(`Teléfono: ${d.telefono.trim()}`);
  if (d.correo.trim()) lineas.push(d.correo.trim());
  return lineas.join("\n");
}

/** Corchetes que la persona todavía tiene que llenar. */
export const pendientes = (texto: string) => [...new Set(texto.match(/\[[^\]]{2,60}\]/g) ?? [])];

export function mailto(para: string, asunto: string, cuerpo: string): string {
  return `mailto:${encodeURIComponent(para)}?subject=${encodeURIComponent(asunto)}&body=${encodeURIComponent(cuerpo)}`;
}

export const whatsapp = (texto: string) => `https://wa.me/?text=${encodeURIComponent(texto)}`;

/** Descarga en PDF con la impresión del navegador: una ventana aparte con solo la carta. */
export function imprimirCarta(asunto: string, texto: string) {
  const w = window.open("", "_blank", "width=820,height=900");
  if (!w) return false;
  const seguro = (t: string) => t.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]!);
  w.document.write(`<!doctype html><html lang="es"><head><meta charset="utf-8"><title>${seguro(asunto)}</title>
<style>body{font:15px/1.6 Georgia,serif;margin:2.5cm;color:#111}pre{white-space:pre-wrap;font:inherit;margin:0}
@page{margin:2cm}</style></head><body><pre>${seguro(texto)}</pre></body></html>`);
  w.document.close();
  w.focus();
  w.print();
  return true;
}

/** El enlace que reabre este mismo reporte (lugar y pregunta), para compartirlo con los vecinos. */
export function enlaceReporte(lugar: string, pregunta: string): string {
  const q = new URLSearchParams({ lugar, pregunta });
  return `${window.location.origin}${window.location.pathname}?${q.toString()}`;
}

// ---------- seguimiento: «Mis trámites» ----------

export interface Tramite {
  id: string; titulo: string; organismo: string; lugar: string; enviado: string; folio: string;
  dias?: number; vence?: string; plazoTexto?: string;
  escalar?: { texto: string; url?: string; dias?: number };
  respondido?: boolean;
}

const CLAVE_TRAMITES = "hif.actuar.tramites";

export function leerTramites(): Tramite[] {
  try {
    const t = JSON.parse(localStorage.getItem(CLAVE_TRAMITES) ?? "[]");
    return Array.isArray(t) ? t : [];
  } catch {
    return [];
  }
}

export function guardarTramites(t: Tramite[]) {
  localStorage.setItem(CLAVE_TRAMITES, JSON.stringify(t));
  window.dispatchEvent(new Event("hif-tramites"));
}

export function nuevoTramite(p: Paso, lugar: string, enviado: string, folio: string): Tramite {
  const dias = p.canal.plazo?.dias;
  const s = p.canal.si_no_responden;
  return {
    id: `${p.id}-${Date.now().toString(36)}`, titulo: p.titulo, organismo: p.destinatario, lugar, enviado,
    folio: folio.trim(), dias, vence: dias ? sumarHabiles(enviado, dias) : undefined, plazoTexto: p.canal.plazo?.texto,
    escalar: s ? { texto: s.texto, url: s.url, dias: s.dias } : undefined,
  };
}

/** Un recordatorio para el calendario (.ics) el día en que vence el plazo. */
export function ics(t: Tramite): string {
  const dia = (t.vence ?? t.enviado).replaceAll("-", "");
  const siguiente = sumarHabiles(t.vence ?? t.enviado, 1).replaceAll("-", "");
  const texto = (x: string) => x.replace(/[\\;,]/g, (c) => `\\${c}`).replace(/\n/g, "\\n");
  return [
    "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Que pasa en tu zona//Toma accion//ES", "BEGIN:VEVENT",
    `UID:${t.id}@que-pasa-en-tu-zona`, `DTSTAMP:${new Date().toISOString().replace(/[-:]/g, "").slice(0, 15)}Z`,
    `DTSTART;VALUE=DATE:${dia}`, `DTEND;VALUE=DATE:${siguiente}`,
    `SUMMARY:${texto(`Vence el plazo: ${t.titulo}`)}`,
    `DESCRIPTION:${texto(`${t.organismo}${t.folio ? ` · N° ${t.folio}` : ""}. ${t.escalar?.texto ?? "Revisa si te respondieron."}`)}`,
    "END:VEVENT", "END:VCALENDAR",
  ].join("\r\n");
}

export function descargar(nombre: string, contenido: string, tipo: string) {
  const url = URL.createObjectURL(new Blob([contenido], { type: tipo }));
  const a = Object.assign(document.createElement("a"), { href: url, download: nombre });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
