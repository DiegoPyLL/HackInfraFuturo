import { fechaCorta } from "./componentes/comun";
import type { Estado } from "./estado";
import type { Cita, Frase, Hallazgo, Prensa } from "./tipos";

/**
 * El reporte corto: la pregunta de la persona, la respuesta directa y lo que encontramos, en un minuto.
 * Es la única fuente para la tarjeta, lo que recibe el agente y lo que se lee en voz alta.
 */
export interface Condensado {
  lugar: string;
  /** La pregunta tal como la hizo la persona. */
  pregunta: string;
  /** La respuesta directa a esa pregunta (etapa 4, con citas verificadas). Vacía si no hubo explicación con IA. */
  respuesta: string;
  /** Las citas de la respuesta, cuando el motor la tomó de un punto (así no pierde su fuente). */
  respuestaCitas: Cita[];
  cifras: { valor: string; etiqueta: string }[];
  /** De dónde salen las cifras, su alcance y su fecha: pueden no coincidir con un número citado de otra fuente. */
  fuenteCifras: string;
  /** Los resultados que sostienen la respuesta, cada uno con su fuente. */
  puntos: { texto: string; citas: Cita[] }[];
  accion?: { titulo: string; destinatario: string; borrador: string; url?: string };
  hallazgos: Hallazgo[];
  noSabemos: string[];
  /** Lo principal del tablero de calidad de vida (riesgos, agua, servicios, seguridad…), cada uno con su fuente. */
  tablero: string[];
  /** Los temas del tablero sin dato: se dicen, no se callan. */
  tableroSinDato: string[];
  /** El checklist de documentos del predio, si la persona compra o construye. */
  documentos: string[];
  /** Lo más reciente de la prensa sobre la pregunta y sobre la comuna: el titular del medio, literal. No es dato oficial. */
  noticias: { texto: string; fecha: string; medio: string; url: string }[];
  oficial: boolean; // ¿hay explicación con citas verificadas? (sin IA quedan solo los datos)
  /** Sin respuesta escrita: la frase de una noticia que responde la pregunta, textual. No es dato oficial. */
  prensa?: Prensa;
}

const MAX_CIFRAS = 3;
const MAX_NOTICIAS = 4;
const MAX_TABLERO = 8;
const MAX_FILA = 240;
// Qué le importa más a quien pregunta por un lugar: primero los riesgos y el agua, después servicios y seguridad.
const PRIORIDAD = ["riesgos", "agua", "servicios", "seguridad", "calidad_vida", "aire", "verde", "conectividad",
  "ruido_luz", "fiscalizacion", "trabajo"];

function corta(t: string): string {
  if (t.length <= MAX_FILA) return t;
  const corte = t.slice(0, MAX_FILA);
  const fin = corte.lastIndexOf(". ");
  return fin > 60 ? corte.slice(0, fin + 1) : `${corte.trimEnd()}…`;
}

function resumenTablero(s: Estado): { tablero: string[]; sinDato: string[] } {
  const celdas = s.tablero?.tablero ?? [];
  const con = celdas.filter((c) => c.certeza !== "sin_dato")
    .sort((a, b) => PRIORIDAD.indexOf(a.dimension) - PRIORIDAD.indexOf(b.dimension));
  const primeras = PRIORIDAD.map((d) => con.find((c) => c.dimension === d)).filter((c) => c !== undefined);
  const resto = con.filter((c) => !primeras.includes(c));
  const elegidas = [...primeras, ...resto].slice(0, MAX_TABLERO);
  return {
    tablero: elegidas.map((c) => `${c.indicador}: ${corta(c.valor)} (${c.fuente})`),
    sinDato: celdas.filter((c) => c.certeza === "sin_dato").map((c) => c.indicador),
  };
}
const MAX_PUNTOS = 3;
const MAX_RESPUESTA = 360; // caracteres: la respuesta es de una o dos frases; si viene más larga, se corta en una frase
const n = (x: number) => x.toLocaleString("es-CL");

function cifras(s: Estado): Condensado["cifras"] {
  const r = s.proyectos?.resumen ?? {};
  const lista: Condensado["cifras"] = [];
  if (r.en_tramite) lista.push({ valor: n(r.en_tramite), etiqueta: r.en_tramite === 1 ? "proyecto en trámite" : "proyectos en trámite" });
  if (r.sancionado) lista.push({ valor: n(r.sancionado), etiqueta: r.sancionado === 1 ? "sancionado por la SMA" : "sancionados por la SMA" });
  const estaciones = s.afectacion?.aire?.estaciones.filter((e) => e.activa).length ?? 0;
  if (estaciones) lista.push({ valor: n(estaciones), etiqueta: estaciones === 1 ? "estación mide el aire" : "estaciones miden el aire" });
  if (r.aprobado && lista.length < MAX_CIFRAS) lista.push({ valor: n(r.aprobado), etiqueta: "proyectos aprobados" });
  if (s.tablero && lista.length < MAX_CIFRAS) {
    const con = s.tablero.tablero.filter((c) => c.certeza !== "sin_dato").length;
    lista.push({ valor: `${con}/${s.tablero.tablero.length}`, etiqueta: "temas de calidad de vida con dato" });
  }
  if (s.ficha && lista.length < MAX_CIFRAS) lista.push({ valor: n(s.ficha.datos.length), etiqueta: "datos oficiales con fuente" });
  return lista.slice(0, MAX_CIFRAS);
}

function unir(xs: string[]): string {
  return xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} y ${xs[xs.length - 1]}`;
}

function fuenteCifras(s: Estado): string {
  const fuentes: string[] = [];
  // el SEIA y la SMA solo están en las comunas precargadas; en el resto, las cifras son los permisos del INE
  if (s.proyectos?.precarga) fuentes.push("SEIA", "SMA");
  if (s.proyectos?.capas.some((c) => c.id === "permisos_ine")) fuentes.push("permisos de edificación del INE");
  if (s.afectacion?.aire?.estaciones.some((e) => e.activa)) fuentes.push("SINCA");
  const alcance = !s.proyectos ? "" : s.proyectos.radio_m
    ? `a menos de ${n(Math.round(s.proyectos.radio_m / 100) / 10)} km` : "en toda la comuna";
  const fecha = s.proyectos?.fecha ? fechaCorta(s.proyectos.fecha.slice(0, 10)) : "";
  return `Cifras de datos oficiales${fuentes.length ? ` (${unir(fuentes)})` : ""}${alcance ? `, ${alcance}` : ""}`
    + `${fecha ? `, al ${fecha}` : ""}.`;
}

/** La respuesta completa si es corta; si no, hasta la última frase que cabe. Nunca a media frase. */
function acotar(t: string): string {
  const limpio = t.trim();
  if (limpio.length <= MAX_RESPUESTA) return limpio;
  const corte = limpio.slice(0, MAX_RESPUESTA);
  const fin = Math.max(corte.lastIndexOf(". "), corte.lastIndexOf("? "), corte.lastIndexOf("! "));
  return fin > 0 ? corte.slice(0, fin + 1) : limpio;
}

/** Las noticias de la ficha: primero las que responden la pregunta (`pista`), después las del radar de la comuna. */
function noticias(s: Estado): Condensado["noticias"] {
  const hechos = (s.ficha?.hechos ?? []).filter((h) => h.referencias[0]?.url);
  return [...hechos.filter((h) => h.busqueda === "pista"), ...hechos.filter((h) => h.busqueda !== "pista")]
    .slice(0, MAX_NOTICIAS)
    .map((h) => ({ texto: h.texto, fecha: h.fecha, medio: h.referencias[0].medio || h.referencias[0].titulo, url: h.referencias[0].url }));
}

export function condensar(s: Estado, hallazgos: Hallazgo[] = [], pregunta = ""): Condensado {
  const r = s.respuesta;
  const oficial = !!r?.disponible;
  const respuesta = oficial ? acotar(r?.respuesta || r?.puntos?.[0]?.texto || "") : "";
  // si el motor cambió el titular por el primer punto, ese punto no se repite: la respuesta se queda con sus citas
  const todos = oficial ? r?.puntos ?? [] : [];
  const igual = todos.find((p) => p.texto.trim() === respuesta);
  const puntos = todos.filter((p) => p !== igual).slice(0, MAX_PUNTOS);
  const lista = cifras(s);
  const paso = oficial ? r?.siguiente_paso : undefined;
  const primera = s.acciones?.[0];
  const accion = paso?.accion
    ? { titulo: paso.accion, destinatario: paso.destinatario, borrador: paso.borrador }
    : primera ? { titulo: primera.titulo, destinatario: primera.destinatario, borrador: primera.borrador, url: primera.url }
    : undefined;
  const { tablero, sinDato } = resumenTablero(s);
  const documentos = (s.acciones ?? []).flatMap((a) => a.documentos ?? []).map((d) => `${d.nombre} (${d.donde})`);
  return {
    tablero, tableroSinDato: sinDato, documentos, noticias: noticias(s),
    lugar: s.lugar?.nombre ?? s.clasificacion?.lugar ?? "",
    pregunta: (pregunta || s.clasificacion?.pregunta || "").trim(),
    respuesta, respuestaCitas: igual?.citas ?? [], cifras: lista, fuenteCifras: lista.length ? fuenteCifras(s) : "",
    puntos, accion, hallazgos,
    noSabemos: (oficial ? r?.no_sabemos ?? [] : []).slice(0, 3), oficial,
    prensa: oficial ? undefined : r?.prensa,
  };
}

/** Lo que recibe el agente de ElevenLabs al terminar `investigar`: texto plano, primero la respuesta a la pregunta. */
export function textoAgente(c: Condensado, s: Estado): string {
  const lineas = [`Lugar: ${c.lugar || "sin ubicar"}.`];
  if (c.pregunta) lineas.push(`Pregunta de la persona: «${c.pregunta}»`);
  if (s.fuera) return [...lineas, `Fuera de alcance: ${s.fuera}`].join("\n");
  if (s.aclaracion) lineas.push(`Falta un dato para investigar: ${s.aclaracion.pregunta}`);
  if (s.error) lineas.push(`Hubo un error: ${s.error}`);
  lineas.push(c.respuesta
    ? `Respuesta directa a su pregunta (fuentes oficiales, citas verificadas): ${c.respuesta}`
    : c.prensa
    ? `Respuesta desde la prensa (NO es dato oficial; es la frase textual de la noticia, di el medio y la fecha): `
      + `según ${c.prensa.medio}${c.prensa.fecha ? ` (${c.prensa.fecha})` : ""}, «${c.prensa.frase}»`
    : "No hay respuesta redactada con IA: responde solo con los resultados de abajo, sin inventar.");
  if (c.cifras.length) {
    lineas.push(`Resultados en cifras: ${c.cifras.map((x) => `${x.valor} ${x.etiqueta}`).join("; ")}. ${c.fuenteCifras} `
      + "Si un número de la respuesta no coincide con estas cifras, es porque viene de otra fuente: dilo así, sin elegir uno.");
  }
  c.puntos.forEach((p, i) => lineas.push(`Resultado ${i + 1} (${p.citas.length ? "con cita verificada" : "sin cita"}): ${p.texto}`));
  if (c.noticias.length) {
    lineas.push("Noticias recientes (prensa: NO es dato oficial; son titulares literales, di siempre el medio y la fecha, "
      + `y no agregues nada que no esté aquí): ${c.noticias.map((x, i) =>
        `${i + 1}) ${x.fecha ? `${fechaCorta(x.fecha)}, ` : ""}${x.medio}: «${x.texto}»`).join(" ")}`);
  }
  if (c.hallazgos.length) {
    lineas.push(`Lo que declaró la persona (no verificado): ${c.hallazgos.map((h) => `${h.etiqueta}: ${h.descripcion}`).join("; ")}.`);
  }
  if (c.tablero.length) {
    lineas.push("Calidad de vida y entorno (fuentes oficiales; los datos de la comuna son de toda la comuna, no de la "
      + `calle): ${c.tablero.join(" | ")}`);
  }
  if (c.tableroSinDato.length) lineas.push(`Sin dato (dilo si te preguntan): ${c.tableroSinDato.join("; ")}.`);
  if (c.accion) lineas.push(`Acción sugerida: ${c.accion.titulo} → ${c.accion.destinatario}.`);
  if (c.documentos.length) lineas.push(`Documentos para revisar antes de comprar o construir: ${c.documentos.join("; ")}.`);
  if (c.noSabemos.length) lineas.push(`Lo que no sabemos: ${c.noSabemos.join("; ")}.`);
  lineas.push("La pregunta, la respuesta y los resultados también quedan en la tarjeta «Tu reporte» del panel.");
  return lineas.join("\n");
}

/** Frases con tono para leer en voz alta (el servidor convierte el tono en etiquetas de ElevenLabs). */
export function frasesNarracion(c: Condensado): Frase[] {
  const f: Frase[] = [];
  if (c.pregunta) f.push({ tono: "calma", texto: `Preguntaste: ${c.pregunta}` });
  if (c.respuesta) f.push({ tono: "calma", texto: c.lugar ? `La respuesta, en ${c.lugar}: ${c.respuesta}` : `La respuesta: ${c.respuesta}` });
  if (c.cifras.length) f.push({ tono: "enfasis", texto: `Lo que encontramos: ${c.cifras.map((x) => `${x.valor} ${x.etiqueta}`).join(", ")}.` });
  c.puntos.forEach((p) => f.push({ tono: "serio", texto: p.texto }));
  if (c.noticias[0]) f.push({ tono: "serio", texto: `En la prensa, según ${c.noticias[0].medio}: ${c.noticias[0].texto}` });
  c.hallazgos.forEach((h) => f.push({ tono: "cercano", texto: `Tú nos contaste: ${h.descripcion}. Para eso se acude a ${h.accion.destinatario}.` }));
  if (c.accion) f.push({ tono: "cercano", texto: `Lo que puedes hacer: ${c.accion.titulo}, ante ${c.accion.destinatario}.` });
  return f;
}
