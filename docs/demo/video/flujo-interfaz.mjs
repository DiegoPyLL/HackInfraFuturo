// Graba el flujo completo de la interfaz, sin gasto: /api va a una API en modo público (8781) y AnIA es simulada.
// Uso: node video.mjs <carpeta-salida>
import { createRequire } from "node:module";
import { mkdirSync, readdirSync, renameSync } from "node:fs";
import path from "node:path";

const require = createRequire("C:/Users/Marbeck-Two/Desktop/Proyectos/herramientas/capturas-demo/");
const { chromium } = require("playwright-core");
const salida = process.argv[2];
const puerto = process.env.PUERTO ?? "5181";
const API = "http://127.0.0.1:8781";
const [ANCHO, ALTO] = [1280, 720];
mkdirSync(salida, { recursive: true });

const PREGUNTA = "Vivo en Mejillones. ¿Qué industrias vienen y han cumplido las que ya están?";
const RESPUESTA = "Revisé las fuentes oficiales de Mejillones. En el Servicio de Evaluación Ambiental hay 7 proyectos en trámite, la mayoría de energía y de puerto. De los que ya operan, la Superintendencia del Medio Ambiente sancionó a 2. Hay 2 estaciones que miden el aire y la simulación del viento muestra hacia dónde se va el humo hoy. No encontré datos oficiales de ruido ni de olores para tu sector, así que eso no lo puedo afirmar. Si quieres actuar, hay un proyecto en evaluación donde puedes opinar por escrito, y tengo la carta lista: te la abro en «Toma acción» cuando me digas.";

const navegador = await chromium.launch({ channel: "msedge", headless: true,
                                          args: ["--ignore-gpu-blocklist", "--use-angle=d3d11", "--enable-gpu"] });
const contexto = await navegador.newContext({ viewport: { width: ANCHO, height: ALTO },
                                              recordVideo: { dir: salida, size: { width: ANCHO, height: ALTO } } });
await contexto.addInitScript(() => {
  try { localStorage.setItem("lqv:guia-mapa:v1", "1"); } catch { /* da igual */ }
  // el video no graba el puntero: se dibuja uno, y un rótulo que dice qué se está mostrando
  window.addEventListener("DOMContentLoaded", () => {
    const p = document.createElement("div");
    p.id = "__puntero";
    p.style.cssText = "position:fixed;z-index:99999;left:0;top:0;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:50%;"
      + "background:rgba(244,114,48,.35);border:2px solid #f47230;pointer-events:none;transition:scale 120ms ease-out;translate:640px 500px;";
    const r = document.createElement("div");
    r.id = "__rotulo";
    r.style.cssText = "position:fixed;z-index:99998;left:50%;bottom:76px;translate:-50% 0;max-width:620px;padding:9px 16px;border-radius:999px;"
      + "background:rgba(10,25,41,.92);color:#fff;font:600 15px/1.3 Geist,system-ui,sans-serif;pointer-events:none;opacity:0;"
      + "transition:opacity 250ms ease-out;text-align:center;box-shadow:0 6px 24px rgba(0,0,0,.35);";
    document.body.append(p, r);
    addEventListener("mousemove", (e) => { p.style.translate = `${e.clientX}px ${e.clientY}px`; }, true);
    addEventListener("mousedown", () => { p.style.scale = ".7"; }, true);
    addEventListener("mouseup", () => { p.style.scale = "1"; }, true);
  });
});
await contexto.route("**/api/**", async (ruta) => {
  const u = new URL(ruta.request().url());
  if (u.pathname === "/api/mapa/config") return ruta.continue();
  if (u.pathname.startsWith("/api/voz")) return ruta.fulfill({ status: 503, contentType: "application/json", body: '{"error":"sin voz en la grabación"}' });
  if (u.pathname === "/api/salud") {
    const r = await ruta.fetch({ url: API + u.pathname });
    const d = await r.json();
    return ruta.fulfill({ response: r, json: { ...d, voz: true, agente: { nombre: "AnIA", saludo: "¡Hola! Soy AnIA, ¿en qué te puedo ayudar?" } } });
  }
  return ruta.continue({ url: API + u.pathname + u.search }); // sin pasar por aquí la respuesta: el avance llega de a poco
});

const p = await contexto.newPage();
p.on("pageerror", (e) => console.log("ERROR JS:", e.message));
const esperar = (ms) => p.waitForTimeout(ms);
const rotulo = (texto) => p.evaluate((t) => {
  const r = document.getElementById("__rotulo");
  if (!r) return;
  r.textContent = t;
  r.style.opacity = t ? "1" : "0";
}, texto);
let raton = { x: 640, y: 500 };
const ir = async (x, y, pasos = 28) => { await p.mouse.move(x, y, { steps: pasos }); raton = { x, y }; };
const sobre = async (localizador) => {
  const l = typeof localizador === "string" ? p.locator(localizador).first() : localizador;
  await l.scrollIntoViewIfNeeded().catch(() => {});
  const c = await l.boundingBox();
  if (!c) throw new Error(`no se ve: ${localizador}`);
  await ir(c.x + c.width / 2, c.y + c.height / 2);
  return l;
};
const clic = async (localizador, pausa = 350) => { await sobre(localizador); await esperar(pausa); await p.mouse.down(); await esperar(90); await p.mouse.up(); await esperar(450); };
const hilo = (items) => p.evaluate((xs) => { xs.forEach((x, i) => window.__anIAHilo({ id: `v${Date.now()}${i}`, ...x })); }, items);
const bajar = async (selector, hasta, ms = 1400) => p.locator(selector).evaluate((el, [destino, duracion]) => new Promise((listo) => {
  const desde = el.scrollTop, fin = destino === "fin" ? el.scrollHeight - el.clientHeight : destino, t0 = performance.now();
  const paso = (t) => {
    const k = Math.min(1, (t - t0) / duracion), s = k < .5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
    el.scrollTop = desde + (fin - desde) * s;
    if (k < 1) requestAnimationFrame(paso); else listo();
  };
  requestAnimationFrame(paso);
}), [hasta, ms]);
const marca = (nombre) => console.log(`${((Date.now() - t0) / 1000).toFixed(1)} s · ${nombre}`);

const t0 = Date.now();
await p.goto(`http://localhost:${puerto}/`);
await p.waitForSelector(".conversacion");
await p.waitForFunction(() => !!window.__globo, null, { timeout: 60000 });
// de día, para que se vean las sombras: la hora del globo queda en las 17:30 mientras dura la grabación
await p.evaluate(async () => {
  const url = performance.getEntriesByType("resource").map((e) => e.name).find((n) => n.includes("deps/cesium.js"));
  const C = await import(url);
  const hora = C.JulianDate.fromIso8601("2026-12-07T20:30:00Z");
  setInterval(() => { if (window.__globo && !window.__globo.isDestroyed()) window.__globo.clock.currentTime = hora.clone(); }, 400);
});
await esperar(3500);

// 1 · la portada
marca("portada");
await rotulo("Portada: le cuentas a AnIA qué te preocupa");
await esperar(2200);
await clic("#mensaje");
await p.keyboard.type(PREGUNTA, { delay: 38 });
await esperar(700);
await sobre(".caja .enviar");
await esperar(400);
await p.locator("#mensaje").fill("");
await hilo([{ tipo: "agente", texto: "¡Hola! Soy AnIA, ¿en qué te puedo ayudar?" }, { tipo: "persona", texto: PREGUNTA }]);
await esperar(1500);
await hilo([{ tipo: "agente", texto: "Voy a revisar las fuentes oficiales de Mejillones. Dame unos segundos." }]);
await esperar(2000);

// 2 · la investigación
marca("investigación");
await rotulo("AnIA revisa las fuentes oficiales; el mapa vuela al lugar");
await p.evaluate((pregunta) => window.__anIA.investigar({ lugar: "Mejillones", pregunta, perfil: "vivo_aqui" }),
                 "¿Qué proyectos industriales vienen y qué han cumplido los que ya están?");
await p.waitForSelector(".reporte:not(.reporte-esperando)", { timeout: 90000 });
await esperar(3500);

// 3 · la respuesta de AnIA, resumida
marca("respuesta");
await hilo([{ tipo: "listo", texto: "Mejillones listo", ok: true }, { tipo: "agente", texto: RESPUESTA }]);
await rotulo("AnIA responde en tres líneas: el reporte y el mapa quedan a la vista");
await esperar(3200);
await rotulo("«Ver todo» abre el mensaje completo");
await clic(".conversacion-compacta .burbuja-mas");
await esperar(2600);
await clic(".conversacion-compacta .burbuja-mas");
await esperar(700);
await rotulo("«Ver la conversación» abre todo lo que se habló");
await clic(".hilo-plegar");
await esperar(2600);
await clic(".hilo-plegar");
await esperar(600);

// 4 · el mapa: se acerca un poco al pueblo y gira, sin perder la pluma
marca("mapa");
await rotulo("Más mapa a la vista: la pluma del viento sobre Mejillones");
await ir(250, 350);
await esperar(900);
for (let i = 0; i < 2; i++) { await p.mouse.wheel(0, -260); await esperar(900); }
await esperar(1200);
await ir(420, 420);
await p.mouse.down({ button: "right" });
await ir(500, 395, 45);
await p.mouse.up({ button: "right" });
await esperar(2200);
await rotulo("El viento, en una fila; la leyenda se abre solo si la pides");
await esperar(1400);
await clic(".control-mas");
await rotulo(""); // el rótulo taparía la leyenda abierta
await esperar(2800);
await clic(".control-mas");
await rotulo("Y el viento se puede animar hora a hora");
await clic(".control-viento .boton-icono");
await esperar(4200);
await clic(".control-viento .boton-icono");

// 5 · el reporte y «Toma acción»
marca("reporte");
await rotulo("El reporte: la respuesta, las cifras y qué puedes hacer");
await ir(1075, 430);
await bajar(".panel-contenido", 150, 1500);
await esperar(2400);
await rotulo("«Toma acción»: los pasos parten cerrados");
const actuar = await p.locator(".actuar").evaluate((el) => el.offsetTop - 12);
await bajar(".panel-contenido", actuar, 1800);
await esperar(2200);
await clic(".paso-cabeza");
await esperar(1200);
await bajar(".panel-contenido", actuar + 330, 1600);
await esperar(2200);
await clic(p.locator(".paso-cabeza[aria-expanded=true]").first());
await rotulo("Lo secundario va plegado: vecinos, mensajes y emergencias");
await bajar(".panel-contenido", "fin", 1600);
await esperar(900);
await clic(p.locator(".actuar-plegable-cabeza").nth(2));
await bajar(".panel-contenido", "fin", 700);
await esperar(2200);

// 6 · el panel se esconde y queda el mapa entero
marca("mapa entero");
await bajar(".panel-contenido", 0, 1200);
await rotulo("Y si quieres solo el mapa, el panel se esconde");
await clic(".panel-asa");
await esperar(1200);
await ir(700, 380);
await p.mouse.down();
await ir(560, 420, 45);
await p.mouse.up();
await esperar(2600);
await clic(".panel-asa");
await rotulo("");
await esperar(1800);
marca("fin");

const video = p.video();
await contexto.close();
const origen = await video.path();
const destino = path.join(salida, "flujo.webm");
renameSync(origen, destino);
console.log("video:", destino, "· archivos:", readdirSync(salida).join(", "));
await navegador.close();
