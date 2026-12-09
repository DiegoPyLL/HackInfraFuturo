// Worker de Cloudflare para Barrioscopio (docs/DESPLIEGUE.md). Igual que la landing de Volutus: Cloudflare sirve
// dist/ directamente y solo invoca este Worker para /api, /v1 y /mcp, que reenvía a la API de Python.
//
// La API corre aparte (Docker, en Oracle Cloud detrás de un Cloudflare Tunnel): su dirección va en API_ORIGEN
// (wrangler.jsonc). Las respuestas se pasan tal cual, sin leerlas: /api/investigar manda eventos en vivo (NDJSON) y
// el MCP responde por SSE, y esperar a la API no cuenta como tiempo de CPU del Worker.

const RUTAS_API = /^\/(api|v1|mcp)(\/|$)/;

export default {
  async fetch(peticion, env) {
    const url = new URL(peticion.url);
    if (!RUTAS_API.test(url.pathname)) return env.ASSETS.fetch(peticion);

    const destino = new URL(url.pathname + url.search, env.API_ORIGEN);
    const cabeceras = new Headers(peticion.headers);
    // El tope por IP del modo público (hif/zona/publico.py) lee X-Forwarded-For: se reemplaza por la IP que vio
    // Cloudflare, para que nadie se salte el tope inventando la cabecera.
    const ip = peticion.headers.get("cf-connecting-ip");
    if (ip) cabeceras.set("x-forwarded-for", ip);
    cabeceras.set("x-forwarded-host", url.host);
    cabeceras.set("x-forwarded-proto", "https");

    try {
      return await fetch(destino, {
        method: peticion.method,
        headers: cabeceras,
        body: ["GET", "HEAD"].includes(peticion.method) ? undefined : peticion.body,
        redirect: "manual",
      });
    } catch (error) {
      console.error("La API no respondió", destino.pathname, error);
      return Response.json({ error: "El servidor de datos no responde ahora. Intenta de nuevo en un momento." },
        { status: 502 });
    }
  },
};
