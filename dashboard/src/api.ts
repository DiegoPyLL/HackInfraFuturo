import type {
  AlturasCuadra, ClimaMapa, ComunasMapa, Consulta, Cuadra, EdificiosCuadra, EntradaSimulacion, Evento, Frase, Hallazgo,
  ExpedienteSeia, InterpretacionCuadra, MapaConfig, NormaCuadra, Salud, Simulacion,
} from "./tipos";

// Prefijo de la API: "/api", que Vite pasa a la API local en Python (hif/zona/api.py).
const API = `${import.meta.env.BASE_URL}api`;

/** Un id al azar por navegador: agrupa las consultas de una misma persona en la bitácora, sin saber quién es. */
function sesion(): string {
  try {
    let s = localStorage.getItem("lqv:sesion");
    if (!s) {
      s = crypto.randomUUID();
      localStorage.setItem("lqv:sesion", s);
    }
    return s;
  } catch {
    return "";
  }
}

export async function salud(): Promise<Salud> {
  const r = await fetch(`${API}/salud`);
  if (!r.ok) throw new Error(`La API respondió ${r.status}`);
  return r.json();
}

/** Qué globo usar: Google 3D, Cesium ion u OSM (solo llaves de navegador). */
export async function mapaConfig(): Promise<MapaConfig> {
  const r = await fetch(`${API}/mapa/config`);
  if (!r.ok) throw new Error(`La API respondió ${r.status}`);
  return r.json();
}

/** Comunas comparadas (#128): las de la región de `comuna`, las de una región («02») o las de todo Chile («todas»). */
export async function comunas(q: { comuna?: string; region?: string }): Promise<ComunasMapa> {
  const r = await fetch(`${API}/comunas?${new URLSearchParams(q as Record<string, string>)}`);
  if (!r.ok) throw new Error(`La API respondió ${r.status}`);
  return r.json();
}

/** Pronóstico de 7 días por comuna, de todo Chile (Open-Meteo, con caché de 3 horas en la API). */
export async function clima(): Promise<ClimaMapa> {
  const r = await fetch(`${API}/clima`);
  if (!r.ok) throw new Error(`La API respondió ${r.status}`);
  return r.json();
}

/** Llama a la API y entrega cada evento apenas llega (NDJSON: un JSON por línea). */
export async function investigar(
  consulta: Consulta,
  alEvento: (e: Evento) => void,
  senal?: AbortSignal,
): Promise<void> {
  const { origen, ...cuerpo } = consulta;
  const r = await fetch(`${API}/investigar`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Sesion": sesion(), ...(origen ? { "X-Origen": origen } : {}) },
    body: JSON.stringify(cuerpo),
    signal: senal,
  });
  if (!r.ok || !r.body) {
    const detalle = await r.json().catch(() => ({}));
    throw new Error(detalle.error ?? `La API respondió ${r.status}`);
  }
  // el id con que quedó en la bitácora de consultas: lo usa «¿Te sirvió?»
  const id = r.headers.get("X-Solicitud-Id");
  if (id) alEvento({ evento: "consulta", id });
  const lector = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let resto = "";
  for (;;) {
    const { value, done } = await lector.read();
    if (done) break;
    resto += value;
    const lineas = resto.split("\n");
    resto = lineas.pop() ?? "";
    for (const linea of lineas) if (linea.trim()) alEvento(JSON.parse(linea));
  }
  if (resto.trim()) alEvento(JSON.parse(resto));
}

async function error(r: Response): Promise<Error> {
  const detalle = await r.json().catch(() => ({}));
  return new Error(detalle.error ?? `La API respondió ${r.status}`);
}

/** URL firmada para conversar con el agente de ElevenLabs (la llave queda en el servidor). */
export async function vozSesion(): Promise<string> {
  const r = await fetch(`${API}/voz/sesion`, { cache: "no-store" });
  if (!r.ok) throw await error(r);
  return (await r.json()).signed_url;
}

/** El reporte corto en voz alta (voz a7NxsR5B1mpwgpVa10g3, eleven_v4). */
export async function leer(frases: Frase[]): Promise<Blob> {
  const r = await fetch(`${API}/voz/leer`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ frases }),
  });
  if (!r.ok) throw await error(r);
  return r.blob();
}

/** «/mejoras …» en el chat: una sugerencia para el equipo (hif/zona/mejoras.py). No pasa por AnIA. */
export async function sugerirMejora(m: { texto: string; lugar?: string; pregunta?: string; pantalla?: string;
                                      motivo?: "sugerencia" | "sin_respuesta"; consulta?: string }): Promise<{ id: string }> {
  const r = await fetch(`${API}/mejoras`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(m),
  });
  if (!r.ok) throw await error(r);
  return r.json();
}

export async function anotarHallazgo(h: { tipo: string; descripcion: string; lugar?: string; guardar?: boolean;
                                          lat?: number; lon?: number }): Promise<Hallazgo> {
  const r = await fetch(`${API}/hallazgo`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(h),
  });
  if (!r.ok) throw await error(r);
  return r.json();
}

/** El resumen comparativo del reporte conjunto: sus cifras se revisan con código en la API (hif/zona/comparar.py). */
export async function comparar(cuerpo: unknown, senal?: AbortSignal): Promise<{ resumen: string; con_ia: boolean; motivo?: string }> {
  const r = await fetch(`${API}/comparar`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo), signal: senal,
  });
  if (!r.ok) throw await error(r);
  return r.json();
}

/** «Tu cuadra»: lo que hay alrededor de un punto exacto (manzanas del Censo 2024, proyectos y servicios). */
export async function cuadra(lat: number, lon: number, radio: number, senal?: AbortSignal): Promise<Cuadra> {
  const r = await fetch(`${API}/cuadra?${new URLSearchParams({ lat: String(lat), lon: String(lon), radio: String(radio) })}`,
                        { signal: senal });
  if (!r.ok) throw await error(r);
  return r.json();
}

/** Edificios de OpenStreetMap alrededor del punto, con sus pisos cuando están anotados. */
export async function edificiosCuadra(lat: number, lon: number, radio: number, senal?: AbortSignal): Promise<EdificiosCuadra> {
  const r = await fetch(`${API}/cuadra/edificios?${new URLSearchParams({ lat: String(lat), lon: String(lon), radio: String(radio) })}`,
                        { signal: senal });
  if (!r.ok) throw await error(r);
  return r.json();
}

/** Simula un edificio en el punto: sombra, gente que llega, traslados y plazas. */
export async function simularEdificio(entrada: EntradaSimulacion, senal?: AbortSignal): Promise<Simulacion> {
  const r = await fetch(`${API}/cuadra/simular`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(entrada), signal: senal,
  });
  if (!r.ok) throw await error(r);
  return r.json();
}

const punto = (lat: number, lon: number, radio: number) =>
  new URLSearchParams({ lat: String(lat), lon: String(lon), radio: String(radio) });

/** Lo guardado del expediente de un proyecto del SEIA (`id`: «seia:123»). Sin red ni gasto: sale del almacén local. */
export async function expedienteSeia(id: string, senal?: AbortSignal): Promise<ExpedienteSeia> {
  const r = await fetch(`${API}/proyecto/expediente?id=${encodeURIComponent(id)}`, { signal: senal });
  if (!r.ok) throw await error(r);
  return r.json();
}

/** La altura que permite el plan regulador en el punto, donde el MINVU la publica. */
export async function normaCuadra(lat: number, lon: number, radio: number, senal?: AbortSignal): Promise<NormaCuadra> {
  const r = await fetch(`${API}/cuadra/norma?${punto(lat, lon, radio)}`, { signal: senal });
  if (!r.ok) throw await error(r);
  return r.json();
}

/** Altura estimada desde satélite y año en que aparece cada edificio (Google Open Buildings 2.5D). */
export async function alturasCuadra(lat: number, lon: number, radio: number, senal?: AbortSignal): Promise<AlturasCuadra> {
  const r = await fetch(`${API}/cuadra/alturas?${punto(lat, lon, radio)}`, { signal: senal });
  if (!r.ok) throw await error(r);
  return r.json();
}

/** Qué significa lo encontrado en el punto y qué pasos dar (denuncia, observación, solicitud), con su borrador. */
export async function interpretarCuadra(cuerpo: { lat: number; lon: number; radio: number; permiso?: string;
                                                  simulacion?: Omit<EntradaSimulacion, "lat" | "lon" | "radio"> },
                                        senal?: AbortSignal): Promise<InterpretacionCuadra> {
  const r = await fetch(`${API}/cuadra/interpretar`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo), signal: senal,
  });
  if (!r.ok) throw await error(r);
  return r.json();
}

/** «¿Te sirvió?»: queda junto a la consulta en la bitácora (hif/consultas.py). */
export async function valorar(consulta: string, util: boolean, comentario = ""): Promise<void> {
  const r = await fetch(`${API}/consultas/${encodeURIComponent(consulta)}/valoracion`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Sesion": sesion() },
    body: JSON.stringify({ util, comentario }),
  });
  if (!r.ok) throw new Error(`La API respondió ${r.status}`);
}
