import type { Estado } from "./estado";
import { conReporte, etiquetaLugar, hallazgosDe, type Investigacion } from "./investigaciones";
import { condensar, type Condensado } from "./reporte";
import type { Frase, Hallazgo } from "./tipos";

/**
 * El reporte conjunto: varios lugares ya investigados, lado a lado. Cada lugar trae su reporte corto (reporte.ts) y
 * las mismas métricas, para poder compararlos; el resumen comparativo lo escribe la API (/api/comparar) y su código
 * revisa que cada número esté en estos datos.
 */

/** Lo que se compara. Mismas claves que hif/zona/comparar.py. Sin dato (null) no es cero. */
export const METRICAS = [
  { clave: "en_tramite", etiqueta: "Proyectos en trámite", fuente: "SEIA y SUBPESCA (solo comunas precargadas)" },
  { clave: "aprobados", etiqueta: "Proyectos o permisos aprobados", fuente: "SEIA, SUBPESCA y permisos de edificación del INE" },
  { clave: "sancionados", etiqueta: "Sancionados por la SMA", fuente: "SMA (solo comunas precargadas)" },
  { clave: "estaciones_aire", etiqueta: "Estaciones que miden el aire", fuente: "SINCA (solo comunas precargadas)" },
  { clave: "temas_con_dato", etiqueta: "Temas de calidad de vida con dato", fuente: "Tablero de calidad de vida" },
  { clave: "datos_oficiales", etiqueta: "Datos oficiales con fuente", fuente: "Ficha del lugar" },
] as const;

export type ClaveMetrica = (typeof METRICAS)[number]["clave"];
export type Metricas = Record<ClaveMetrica, number | null> & { temas_total: number | null };

export interface FilaConjunto {
  id: string;
  n: number;
  nombre: string;
  c: Condensado;
  metricas: Metricas;
  /** Cuándo terminó (para saber si el resumen quedó viejo). */
  fin: number;
}

export function metricas(s: Estado): Metricas {
  const r = s.proyectos?.resumen ?? {};
  // el SEIA, la SMA, la acuicultura y el aire medido solo están en las comunas precargadas
  const precarga = !!s.proyectos?.precarga;
  const permisos = !!s.proyectos?.capas.some((c) => c.id === "permisos_ine");
  return {
    en_tramite: precarga ? r.en_tramite ?? 0 : null,
    aprobados: precarga || permisos ? r.aprobado ?? 0 : null,
    sancionados: precarga ? r.sancionado ?? 0 : null,
    estaciones_aire: s.afectacion?.aire ? s.afectacion.aire.estaciones.filter((e) => e.activa).length : null,
    temas_con_dato: s.tablero ? s.tablero.tablero.filter((c) => c.certeza !== "sin_dato").length : null,
    temas_total: s.tablero ? s.tablero.tablero.length : null,
    datos_oficiales: s.ficha ? s.ficha.datos.length : null,
  };
}

/** Los lugares con reporte, en el orden de las pestañas (o solo los pedidos). */
export function armarConjunto(lista: Investigacion[], hallazgos: Hallazgo[], ids?: string[]): FilaConjunto[] {
  return lista
    .filter((x) => conReporte(x.s) && (!ids || ids.includes(x.id)))
    .map((x) => ({
      id: x.id, n: x.n, nombre: etiquetaLugar(x),
      c: condensar(x.s, hallazgosDe(x, hallazgos, lista), x.consulta.pregunta),
      metricas: metricas(x.s), fin: x.s.fin?.segundos ?? 0,
    }));
}

/** Identifica el grupo de lugares: si cambia (terminó uno nuevo o se quitó uno), el resumen hay que pedirlo de nuevo. */
export const claveConjunto = (filas: FilaConjunto[]) => filas.map((f) => f.id).join("+");

export function unir(xs: string[]): string {
  return xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} y ${xs[xs.length - 1]}`;
}

/** Lo que recibe POST /api/comparar. */
export function cuerpoComparar(filas: FilaConjunto[]) {
  return {
    lugares: filas.map((f) => ({
      nombre: f.nombre, pregunta: f.c.pregunta, respuesta: f.c.respuesta, metricas: f.metricas,
      puntos: f.c.puntos.map((p) => p.texto),
      hallazgos: f.c.hallazgos.map((h) => `${h.etiqueta}: ${h.descripcion}`),
      accion: f.c.accion ? `${f.c.accion.titulo} → ${f.c.accion.destinatario}` : "",
    })),
  };
}

const cifra = (x: number | null) => (x === null ? "sin dato" : x.toLocaleString("es-CL"));

/** El resumen comparativo para AnIA, con las cifras de cada lugar (las mismas de la tabla). */
export function textoAgenteConjunto(filas: FilaConjunto[], resumen: string, conIa: boolean): string {
  const lineas = [`Lugares: ${unir(filas.map((f) => f.nombre))}.`,
                  `Resumen comparativo${conIa ? " (escrito con IA; sus cifras se revisaron con código)" : " (armado con las cifras, sin IA)"}: ${resumen}`];
  for (const f of filas) {
    const m = f.metricas;
    lineas.push(`${f.nombre}: ${METRICAS.map((x) => `${x.etiqueta.toLowerCase()}: ${cifra(m[x.clave])}`).join("; ")}.`
      + (f.c.respuesta ? ` Respuesta: ${f.c.respuesta}` : ""));
  }
  lineas.push("El reporte conjunto ya está en el panel, con el botón «Descargar PDF».");
  return lineas.join("\n");
}

/** Frases con tono para «Escuchar» el reporte conjunto. */
export function frasesConjunto(filas: FilaConjunto[], resumen: string): Frase[] {
  const f: Frase[] = [{ tono: "calma", texto: `El reporte de ${unir(filas.map((x) => x.nombre))}.` }];
  if (resumen) f.push({ tono: "calma", texto: resumen });
  for (const x of filas) if (x.c.respuesta) f.push({ tono: "serio", texto: `En ${x.nombre}: ${x.c.respuesta}` });
  return f;
}

/** El reporte en texto plano: el nombre del PDF y el título de la página mientras se imprime. */
export const tituloConjunto = (filas: FilaConjunto[]) => `Reporte · ${unir(filas.map((f) => f.nombre))}`;
