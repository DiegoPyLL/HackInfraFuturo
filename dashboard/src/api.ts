import type { Consulta, Evento, MapaConfig, Salud } from "./tipos";

// Prefijo de la API: "/api" en desarrollo; "/globo/api" cuando el chat sirve el dashboard compilado (pnpm build:globo).
const API = `${import.meta.env.BASE_URL}api`;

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

/** Llama a la API y entrega cada evento apenas llega (NDJSON: un JSON por línea). */
export async function investigar(
  consulta: Consulta,
  alEvento: (e: Evento) => void,
  senal?: AbortSignal,
): Promise<void> {
  const r = await fetch(`${API}/investigar`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(consulta),
    signal: senal,
  });
  if (!r.ok || !r.body) {
    const detalle = await r.json().catch(() => ({}));
    throw new Error(detalle.error ?? `La API respondió ${r.status}`);
  }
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
