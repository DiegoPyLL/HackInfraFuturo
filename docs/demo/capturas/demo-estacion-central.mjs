// Demo en vivo «Lo que viene» · Estación Central, sincronizada con el guion leído a ~155 palabras/min (2:58).
// node demo.mjs [--grabar]   (WEB por omisión http://localhost:5190)
import { createRequire } from "node:module";
import { mkdirSync, writeFileSync } from "node:fs";
import { spawn, execFileSync } from "node:child_process";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/Marbeck-Two/Desktop/Proyectos/herramientas/capturas-demo/node_modules/playwright-core");

const WEB = process.env.WEB || "http://localhost:5190";
const GRABAR = process.argv.includes("--grabar");
const FF = "C:/Users/Marbeck-Two/AppData/Local/uv/cache/archive-v0/87AM47TouWushA7O/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe";
const SAL = "grab2";
const VP = { width: 1440, height: 900 };
const PREGUNTA = "Vivo en Estación Central. ¿Qué se está construyendo alrededor de mi cuadra y cómo afecta al barrio?";
// inicio de cada párrafo (s), proporcional a sus palabras
const P = { 1: 0, 2: 33.1, 3: 45.9, 4: 58.3, 5: 69.9, 6: 83.2, 7: 103.9, 8: 110.5, 9: 129.1, 10: 143.6, fin: 150.5 };

mkdirSync(SAL, { recursive: true });
const nav = await chromium.launch({ channel: "msedge", headless: false,
  args: ["--window-position=0,0", `--window-size=${VP.width + 20},${VP.height + 150}`, "--force-device-scale-factor=1",
         "--autoplay-policy=no-user-gesture-required"] });
const ctx = await nav.newContext({ viewport: VP, locale: "es-CL", timezoneId: "America/Santiago",
  deviceScaleFactor: 1 });
// Voz de AnIA: cada audio que suena, con su hora, para mezclarlo después en el video
const eventos = [];
await ctx.exposeBinding("__audioEv", (_src, ev) => {
  if (ev.tipo === "datos") { writeFileSync(`${SAL}/voz_${ev.id}.mp3`, Buffer.from(ev.b64, "base64")); delete ev.b64; }
  eventos.push(ev);
});
await ctx.addInitScript(() => {
  const orig = HTMLMediaElement.prototype.play;
  let n = 0;
  HTMLMediaElement.prototype.play = function (...a) {
    if (!this.__id) {
      const id = (this.__id = ++n), el = this;
      fetch(el.src).then((r) => r.arrayBuffer()).then((b) => {
        const u = new Uint8Array(b); let s = "";
        for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
        window.__audioEv({ tipo: "datos", id, b64: btoa(s) });
      });
      el.addEventListener("playing", () => window.__audioEv({ tipo: "playing", id, t: Date.now(), pos: el.currentTime }));
      el.addEventListener("pause", () => window.__audioEv({ tipo: "pause", id, t: Date.now(), pos: el.currentTime }));
      el.addEventListener("ended", () => window.__audioEv({ tipo: "ended", id, t: Date.now(), pos: el.currentTime }));
    }
    return orig.apply(this, a);
  };
});

// Puntero visible: flecha + anillo en cada clic (el video de Playwright no dibuja el cursor del sistema)
await ctx.addInitScript(() => {
  const poner = () => {
    if (document.getElementById("__cursor")) return;
    const c = document.createElement("div");
    c.id = "__cursor";
    c.innerHTML = `<svg width="28" height="28" viewBox="0 0 28 28"><path d="M3 2 L3 22 L8.5 16.8 L12.4 25.5 L16 23.9 L12.2 15.4 L19.5 15.4 Z"
      fill="#111" stroke="#fff" stroke-width="1.8" stroke-linejoin="round"/></svg>`;
    Object.assign(c.style, { position: "fixed", left: "0px", top: "0px", zIndex: 2147483647, pointerEvents: "none",
      transform: "translate(720px, 520px)", filter: "drop-shadow(0 2px 3px rgba(0,0,0,.35))" });
    document.documentElement.appendChild(c);
    const st = document.createElement("style");
    st.textContent = `.__anillo{position:fixed;z-index:2147483646;pointer-events:none;width:44px;height:44px;margin:-22px 0 0 -22px;
      border-radius:50%;border:3px solid #116492;background:rgba(17,100,146,.18);animation:__a .55s ease-out forwards}
      @keyframes __a{from{transform:scale(.3);opacity:1}to{transform:scale(1.4);opacity:0}}`;
    document.documentElement.appendChild(st);
    window.__pos = window.__pos || { x: 720, y: 520 };
    window.__mover = (x, y, ms) => new Promise((ok) => {
      const { x: x0, y: y0 } = window.__pos, t0 = performance.now();
      const paso = (t) => {
        const k = Math.min(1, (t - t0) / ms), e = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
        const cx = x0 + (x - x0) * e, cy = y0 + (y - y0) * e;
        c.style.transform = `translate(${cx - 3}px, ${cy - 2}px)`;
        window.__pos = { x: cx, y: cy };
        k < 1 ? requestAnimationFrame(paso) : ok();
      };
      requestAnimationFrame(paso);
    });
    window.__clic = (x, y) => { const a = document.createElement("div"); a.className = "__anillo";
      a.style.left = x + "px"; a.style.top = y + "px"; document.documentElement.appendChild(a); setTimeout(() => a.remove(), 700); };
  };
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", poner) : poner();
});

const INICIO = Date.now();
const pg = await ctx.newPage();
const espera = (ms) => pg.waitForTimeout(ms);
let T0 = 0;
const ahora = () => (Date.now() - T0) / 1000;
const log = (m) => console.log(`${ahora().toFixed(1).padStart(6)}s  ${m}`);
let OFF = 0, T_ENV = 0;
async function hasta(seg) { const f = seg + OFF - ahora(); if (f > 0) await espera(f * 1000); else if (f < -0.5) log(`(atrasado ${(-f).toFixed(1)} s)`); }

async function mover(x, y, ms = 700) { await pg.evaluate(([x, y, ms]) => window.__mover(x, y, ms), [x, y, ms]); await pg.mouse.move(x, y); }
async function centro(loc) {
  await loc.scrollIntoViewIfNeeded();
  const b = await loc.boundingBox();
  return [b.x + b.width / 2, b.y + b.height / 2];
}
async function apuntar(loc, ms = 700) { const [x, y] = await centro(loc); await mover(x, y, ms); return [x, y]; }
async function clic(loc, ms = 700) {
  const [x, y] = await apuntar(loc, ms);
  await espera(180);
  await pg.evaluate(([x, y]) => window.__clic(x, y), [x, y]);
  await pg.mouse.click(x, y);
  await espera(250);
}
// desplaza el panel con suavidad hasta que el elemento quede arriba
async function llevar(loc, bloque = "start") {
  await loc.evaluate((el, b) => el.scrollIntoView({ behavior: "smooth", block: b }), bloque);
  await espera(1100);
}
async function rueda(x, y, dy, pasos = 8) { await mover(x, y, 500); for (let i = 0; i < pasos; i++) { await pg.mouse.wheel(0, dy / pasos); await espera(60); } }
const capas = () => pg.getByRole("button", { name: /^Capas/ });
async function marcarCapa(texto) {
  const l = pg.locator("label", { hasText: texto }).first();
  const caja = l.locator("input[type=checkbox]");
  if (!(await caja.isChecked())) await clic(l, 300);
}
async function desmarcarCapa(texto) {
  const l = pg.locator("label", { hasText: texto }).first();
  if (await l.locator("input[type=checkbox]").isChecked()) await clic(l, 450);
}
// un poco más cerca del barrio, con la rueda (el botón «Acercar» salta demasiado)
async function acercarBarrio() {
  await mover(480, 420, 600);
  for (let i = 0; i < 3; i++) { await pg.mouse.wheel(0, -100); await espera(70); }
  await espera(600);
}
const foto = async (n) => { if (!GRABAR) await pg.screenshot({ path: `paso_${n}.png` }); };
const flash = async (ms) => {
  await pg.evaluate(() => { const d = document.createElement("div"); d.id = "__flash";
    Object.assign(d.style, { position: "fixed", inset: "0", background: "#ff00ff", zIndex: 2147483647 }); document.documentElement.appendChild(d); });
  await espera(ms);
};
const sinFlash = () => pg.evaluate(() => document.getElementById("__flash")?.remove());

// ---------- preparación (no se ve en el video final: se recorta) ----------
await pg.goto(WEB + "/", { waitUntil: "domcontentloaded" });
await pg.locator("textarea").first().waitFor();
await espera(6000); // el globo carga sus teselas
let ff = null, tFlash = 0;
if (GRABAR) {
  await pg.bringToFront();
  const tit = (await pg.title()).slice(0, 20);
  console.log(execFileSync("powershell", ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "encima.ps1", tit, "1"]).toString().trim());
  await espera(800);
  // dónde quedó la página en la pantalla física: un cuadro magenta y una captura del escritorio
  await flash(600);
  execFileSync(FF, ["-loglevel", "error", "-y", "-f", "gdigrab", "-i", "desktop", "-frames:v", "1", `${SAL}/cal.png`]);
  await sinFlash();
  const caja = JSON.parse(execFileSync("uv", ["run", "--with", "pillow", "python", "-c", `
from PIL import Image; import json
im = Image.open(r"${SAL}/cal.png").convert("RGB"); w, h = im.size; px = im.load()
xs = [x for x in range(0, w, 2) if px[x, h // 2] == (255, 0, 255)]; ys = [y for y in range(0, h, 2) if px[w // 3, y] == (255, 0, 255)]
print(json.dumps([min(xs), min(ys), max(xs) - min(xs) + 2, max(ys) - min(ys) + 2]))`]).toString());
  console.log("CAJA", caja);
  const [x, y] = caja;
  ff = spawn(FF, ["-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
    `ddagrab=output_idx=0:framerate=30:draw_mouse=0:offset_x=${x}:offset_y=${y}:video_size=${VP.width}x${VP.height},hwdownload,format=bgra`,
    "-c:v", "h264_nvenc", "-preset", "p5", "-cq", "17", "-pix_fmt", "yuv420p", `${SAL}/rec.mkv`], { stdio: ["pipe", "inherit", "inherit"] });
  await espera(2500);
  tFlash = Date.now(); await flash(400); await sinFlash(); // marca de sincronía para el audio
  await espera(1500);
}
const corte = Date.now();
T0 = Date.now();
log("inicio");

// P1 · portada: el globo con las comunas; el puntero recorre la portada sin apuro
await mover(560, 300, 1800);
await hasta(6);
await apuntar(pg.getByText("Estación Central", { exact: true }).first(), 1600);
await hasta(16);
await mover(980, 590, 1800);
await hasta(25);
await apuntar(pg.locator("textarea").first(), 1400);
await foto(1);

// P2 · la pregunta del vecino, escrita a ritmo humano mientras se lee
await hasta(P[2] + 1.5);
await clic(pg.locator("textarea").first(), 300);
await pg.locator("textarea").first().pressSequentially(PREGUNTA, { delay: 22 });
await hasta(P[2] + 8);
await clic(pg.getByRole("button", { name: "Enviar" }), 500);
T_ENV = ahora();
log("enviada");

// P3 · el globo vuela a Estación Central y cruza las capas
await pg.getByText(/Revisamos \d+ fuentes/).waitFor({ timeout: 60000 });
OFF = Math.max(0, ahora() - (T_ENV + 9));
log("respuesta lista · desfase " + OFF.toFixed(1));
await foto(3);
await acercarBarrio();
await clic(capas(), 500);
// de a una capa: se prende, se ve y se apaga, para no saturar el mapa
let previa = null;
for (const c of ["Plazas y parques", "Hospitales, urgencias", "Comisarías", "Calidad del agua", "Cobertura móvil 4G"]) {
  if (c !== "Plazas y parques" && ahora() > P[4] + OFF - 2) break; // si viene atrasado, no se pasa del párrafo
  await marcarCapa(c); if (previa) await desmarcarCapa(previa); previa = c; log("capa " + c); await espera(500);
}
await desmarcarCapa(previa);
await clic(capas(), 400); // cierra el panel de capas
log("fin P3");

// P4 · lo que prometieron (SEIA) contra lo que fiscalizó y sancionó la SMA
await hasta(P[4]);
await clic(pg.getByRole("button", { name: "Ver todo el detalle" }), 600);
await espera(400);
const prometieron = pg.getByRole("button", { name: /Lo que prometieron/ }).first();
await llevar(prometieron, "start");
await clic(prometieron, 500);
await espera(600);
await rueda(1200, 500, 300, 6);
await hasta(P[4] + 7);
if (ahora() < P[5] + OFF - 2) await rueda(1200, 500, 350, 8);
await foto(4);
log("fin P4");

// P5 · aire SINCA (el globo marca el MP10 frente a la norma) y luz nocturna VIIRS
await hasta(P[5]);
const ohiggins = pg.getByText(/Parque O'Higgins/).filter({ visible: true });
let n = await ohiggins.count(), hecho = false;
for (let i = 0; i < n && !hecho; i++) {
  const bb = await ohiggins.nth(i).boundingBox();
  if (bb && bb.x < 960 && bb.y > 100 && bb.y < 720) { await mover(bb.x + bb.width / 2, bb.y + bb.height / 2 + 10, 1000); hecho = true; }
}
if (!hecho) await mover(700, 560, 1000);
await hasta(P[5] + 6.5);
await clic(capas(), 600);
await marcarCapa("Luz nocturna (VIIRS)");
await espera(400);
await mover(640, 300, 1400);
await foto(5);
await hasta(P[6] - 1.5);
await desmarcarCapa("Luz nocturna (VIIRS)");
await clic(capas(), 400);
log("fin P5");

// P6 · Toma acción: opinar a tiempo, con la observación ciudadana redactada
const toma = pg.getByText(/^Toma acción$/i).first();
await llevar(toma, "start");
await hasta(P[6] + 2.5);
const opinar = pg.getByRole("button", { name: /Opinar sobre «MEJORAMIENTO RUTA 68/ }).first();
await llevar(opinar, "center");
await clic(opinar, 800);
await espera(600);
await llevar(opinar, "start");
await apuntar(pg.getByText(/MEJORAMIENTO RUTA 68.*está en evaluación ambiental/).first(), 800);
await hasta(P[6] + 8);
const plazo = pg.getByText(/Ley 19\.300, arts\. 26 a 30 bis/).nth(1);
await llevar(plazo, "center");
await apuntar(plazo, 700);
await hasta(P[6] + 13);
const carta = pg.getByRole("textbox", { name: /Carta: Observación ciudadana.*RUTA 68/ }).first();
await llevar(carta, "center");
await apuntar(carta, 700);
await rueda(1220, 450, 160, 4);
await foto(6);
await hasta(P[6] + 17.5);
const pdf = pg.locator("button", { hasText: "Descargar PDF" }).filter({ visible: true });
for (let i = 0; i < await pdf.count(); i++) {
  const bb = await pdf.nth(i).boundingBox();
  if (bb && bb.y > 200 && bb.y < 860) { await mover(bb.x + bb.width / 2, bb.y + bb.height / 2, 800); break; }
}
log("fin P6");

// P7 · 52 comunas: comparación nacional
await hasta(P[7]);
await clic(pg.getByRole("button", { name: "Comunas" }), 800);
await espera(800);
const todo = pg.getByText("Todo Chile", { exact: true }).first();
if (await todo.count()) await clic(todo, 600);
await clic(pg.getByRole("button", { name: "Ver desde arriba" }), 600);
await espera(1200);
await clic(pg.getByText("Encuadrar las comunas").first(), 600);
await mover(720, 430, 1200);
await foto(7);
log("fin P7");

// P8 · lo difícil: datos de distintos organismos, cada cita verificada contra su fuente
await hasta(P[8]);
const pintar = pg.locator("label", { hasText: "Pintar las comunas" }).first();
if (await pintar.locator("input").isChecked()) await clic(pintar, 500);
await clic(pg.getByRole("button", { name: "Comunas" }), 600);
await clic(pg.getByRole("button", { name: "Ver inclinado" }), 600);
await espera(800);
await clic(pg.getByRole("button", { name: "Volver a Estación Central" }), 900);
await espera(2200);
await acercarBarrio();
const ficha = pg.getByRole("button", { name: /Ficha completa/ }).first();
await llevar(ficha, "start");
await clic(ficha, 700);
await espera(800);
await rueda(1200, 560, 500, 10);
await hasta(P[8] + 11);
await rueda(1200, 560, 500, 10);
await foto(8);
log("fin P8");

// P9-P10 · de vuelta al reporte del barrio
await hasta(P[9]);
const reporte = pg.getByText(/^Tu reporte/i).first();
await llevar(reporte, "start");
await mover(1120, 300, 1500);
await hasta(P[9] + 6);
await mover(560, 450, 2000);
await foto(9);
await hasta(P[10]);
await mover(700, 380, 3000);
await hasta(P.fin);
log("fin");

const fin = Date.now();
if (ff) { ff.stdin.write("q"); await new Promise((ok) => ff.on("close", ok)); }
await ctx.close();
await nav.close();
writeFileSync(`${SAL}/meta.json`, JSON.stringify({ tFlash, corte, fin, T_ENV, OFF, eventos }, null, 1));
console.log("META listo");

