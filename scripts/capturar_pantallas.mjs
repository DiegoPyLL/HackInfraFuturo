// Capturas del globo «¿Qué pasa en tu zona?» para Pantallas/ (jurado y video de respaldo).
//
// Usa Playwright sin interfaz (headless) y no agrega dependencias: recibe la ruta de playwright-core por variable
// de entorno. Usa un solo puerto, el de la API. Playwright sirve el dashboard compilado desde el disco y pasa cada
// llamada a /api a la API en Python, en el mismo origen. Antes de correrlo:
//   1. cd dashboard && npx -y pnpm@10 install --frozen-lockfile && npx -y pnpm@10 run build && cd ..
//      git checkout -- dashboard/tsconfig.tsbuildinfo     (el build lo modifica; no va al repo)
//   2. uv run python -m hif.zona.api --port 8094
// Después:
//   PLAYWRIGHT_CORE=/ruta/a/node_modules/playwright-core node scripts/capturar_pantallas.mjs
// Variables opcionales: API (por omisión http://127.0.0.1:8094), DIST (por omisión dashboard/dist),
// GL (swiftshader para dibujar sin GPU), SALIDA (por omisión Pantallas), SOLO (pasos separados por coma: portada, mejillones,
// lentes, aereo-mineria, celular).

import { createRequire } from "node:module";
import { existsSync, mkdirSync, readFileSync } from "node:fs";
import { extname, join, normalize } from "node:path";

const require = createRequire(import.meta.url);
if (!process.env.PLAYWRIGHT_CORE) {
  console.error("Falta PLAYWRIGHT_CORE: la ruta a node_modules/playwright-core.");
  process.exit(2);
}
const { chromium } = require(process.env.PLAYWRIGHT_CORE);

const API = process.env.API || "http://127.0.0.1:8094";
const DIST = process.env.DIST || "dashboard/dist";
const SALIDA = process.env.SALIDA || "Pantallas";
const SOLO = (process.env.SOLO || "").split(",").filter(Boolean);
// La web usa el mismo origen que la API: Playwright responde las páginas desde DIST y deja pasar /api a la API.
// Así no se abre otro puerto ni hay pedidos entre orígenes (CORS).
const WEB = API;
const ESCRITORIO = { width: 1440, height: 900 };
const CELULAR = { width: 390, height: 844 };
const TIPOS = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".png": "image/png", ".jpg": "image/jpeg", ".svg": "image/svg+xml", ".otf": "font/otf", ".woff2": "font/woff2",
  ".wasm": "application/wasm", ".xml": "application/xml", ".glb": "model/gltf-binary", ".ktx2": "image/ktx2" };
const fallas = [];

if (!existsSync(join(DIST, "index.html"))) {
  console.error(`No está ${DIST}/index.html: compila el dashboard (cd dashboard && npx -y pnpm@10 run build).`);
  process.exit(2);
}

const espera = (ms) => new Promise((r) => setTimeout(r, ms));

async function nuevaPagina(navegador, viewport) {
  const movil = viewport.width < 600;
  const ctx = await navegador.newContext({
    viewport, deviceScaleFactor: 1, locale: "es-CL", timezoneId: "America/Santiago", isMobile: movil, hasTouch: movil,
  });
  await ctx.route(`${WEB}/**`, async (route) => {
    const url = new URL(route.request().url());
    // /api llega a la API en Python tal cual, con el streaming de la investigación.
    if (url.pathname.startsWith("/api/")) return route.continue();
    const ruta = normalize(join(DIST, decodeURIComponent(url.pathname)));
    const archivo = ruta.startsWith(normalize(DIST)) && existsSync(ruta) && extname(ruta) ? ruta : join(DIST, "index.html");
    return route.fulfill({ status: 200, body: readFileSync(archivo),
      contentType: TIPOS[extname(archivo)] || "application/octet-stream" });
  });
  const pagina = await ctx.newPage();
  pagina.setDefaultTimeout(60000);
  return pagina;
}

async function guardar(pagina, nombre) {
  const ruta = join(SALIDA, `${nombre}.png`);
  // El globo se dibuja por software (sin GPU): cada captura puede tardar más de 15 s.
  await pagina.screenshot({ path: ruta, timeout: 120000 });
  console.log("✓", ruta);
}

// Corre un paso y sigue aunque falle: una pantalla que no sale queda anotada, no frena las demás.
async function paso(nombre, fn) {
  if (SOLO.length && !SOLO.includes(nombre)) return;
  try { await fn(); } catch (e) {
    const msg = String(e.message || e).split("\n")[0];
    fallas.push(`${nombre}: ${msg}`);
    console.log("✗", nombre, "→", msg);
  }
}

const consulta = (lugar, pregunta, extra = {}) =>
  `${WEB}/?${new URLSearchParams({ lugar, pregunta, perfil: "vivo_aqui", ...extra })}`;

async function esperarInvestigacion(pagina, maxMs = 150000) {
  await pagina.waitForFunction(() => /Revisamos \d+ fuentes/.test(document.body.innerText), null, { timeout: maxMs });
  await espera(15000); // el vuelo de la cámara y las teselas del globo (sin GPU, lento)
  await pagina.waitForLoadState("networkidle").catch(() => {});
}

// Lleva el inicio de un elemento al borde de arriba de su panel con scroll.
async function arriba(loc) {
  await loc.first().evaluate((n) => n.scrollIntoView({ block: "start", behavior: "instant" }));
  await espera(800);
}

const pliegue = (p, titulo) =>
  p.locator(".panel .pliegue", { has: p.locator(".pliegue-titulo", { hasText: titulo }) }).first();

async function abrirPliegue(p, titulo) {
  const cabeza = pliegue(p, titulo).locator(".pliegue-cabeza");
  if ((await cabeza.getAttribute("aria-expanded")) !== "true") await cabeza.click();
  await espera(1000);
  await arriba(pliegue(p, titulo));
}

async function cerrarPliegue(p, titulo) {
  const cabeza = pliegue(p, titulo).locator(".pliegue-cabeza");
  if ((await cabeza.getAttribute("aria-expanded")) === "true") await cabeza.click();
}

const MEJILLONES = consulta("Mejillones",
  "¿Cómo afectan al aire de Mejillones las chimeneas que hay y los proyectos que vienen?", { lente: "industria" });

async function capturar(navegador) {
  await paso("portada", async () => {
    for (const [nombre, vista] of [["01-portada-escritorio", ESCRITORIO], ["02-portada-celular", CELULAR]]) {
      const p = await nuevaPagina(navegador, vista);
      await p.goto(`${WEB}/`);
      await p.waitForLoadState("networkidle").catch(() => {});
      await espera(6000);
      await guardar(p, nombre);
      await p.context().close();
    }
  });

  await paso("mejillones", async () => {
    const p = await nuevaPagina(navegador, ESCRITORIO);
    await p.goto(`${WEB}/`);
    await p.waitForLoadState("networkidle").catch(() => {});
    await espera(4000);
    // Se escribe la consulta en la portada, como lo haría una persona, y se ven los pasos mientras investiga.
    await p.fill("#pregunta", "¿Cómo afectan al aire de Mejillones las chimeneas que hay y los proyectos que vienen?");
    const lugar = p.locator('input[placeholder*="Comuna"]');
    if (await lugar.count()) await lugar.fill("Mejillones");
    await p.getByRole("button", { name: "Investigar" }).click();
    await p.waitForFunction(() => /Revisando fuentes oficiales/.test(document.body.innerText));
    await espera(1000);
    await guardar(p, "03-investigando");
    await esperarInvestigacion(p);
    await guardar(p, "04-resultado-y-pluma");

    // Pasos plegados: se abren para ver las fuentes revisadas.
    const pasos = p.getByRole("button", { name: /Revisamos \d+ fuentes/ });
    await pasos.click();
    await espera(800);
    await guardar(p, "05-fuentes-revisadas");
    await pasos.click();

    // «Ver borrador» de la primera acción: el borrador queda abierto en las capturas siguientes.
    await p.getByRole("button", { name: "Ver borrador" }).first().click();
    await espera(2500);

    // Escenario «+ en trámite» de la pluma: suma las fuentes de los proyectos que todavía se evalúan.
    await p.getByRole("radio", { name: /\+ en trámite/ }).click();
    await espera(6000);
    await guardar(p, "06-escenario-y-borrador");
    await p.getByRole("radio", { name: /^Hoy/ }).click();

    // Panel de capas con salud, internet, seguridad, áreas verdes y luz encendidas.
    const asaCapas = p.locator(".control-capas:not(.control-comunas) .control-capas-asa");
    await asaCapas.click();
    const filas = p.locator("#lista-capas label");
    const n = await filas.count();
    for (let i = 0; i < n; i++) {
      const fila = filas.nth(i);
      const texto = (await fila.innerText()).toLowerCase();
      const casilla = fila.locator("input[type=checkbox]");
      if (/salud|cesfam|cobertura|internet|comisar|plaza|parque|verde|luz/.test(texto) && !(await casilla.isChecked())) {
        await casilla.click({ force: true });
      }
    }
    await espera(6000);
    await guardar(p, "07-capas-encendidas");
    await asaCapas.click();

    // Todo el detalle.
    await p.getByRole("button", { name: /Ver todo el detalle/ }).click();
    await espera(800);
    const simple = p.locator(".panel .antetitulo", { hasText: "En simple" });
    if (await simple.count()) {
      await arriba(simple.locator("xpath=.."));
      await guardar(p, "09-en-simple-requiere-llave");
    }
    await abrirPliegue(p, "Calidad de vida");
    await guardar(p, "10-calidad-de-vida");
    const tabla = p.locator(".panel table").first();
    if (await tabla.count()) {
      await tabla.evaluate((t) => t.scrollIntoView({ block: "center", behavior: "instant" }));
      await espera(800);
      await guardar(p, "11-escenarios-hoy-aprobado-en-tramite");
    }
    await cerrarPliegue(p, "Calidad de vida");
    await abrirPliegue(p, "Proyectos cerca");
    await guardar(p, "12-proyectos-cerca");
    await cerrarPliegue(p, "Proyectos cerca");
    await abrirPliegue(p, "Lo que prometieron");
    await guardar(p, "13-promesa-vs-historial");
    await cerrarPliegue(p, "Lo que prometieron");
    await abrirPliegue(p, "Ficha completa");
    await guardar(p, "14-ficha-completa");
    await cerrarPliegue(p, "Ficha completa");

    // Toma acción: pasos con canal, plazo y la carta; «Ya lo envié» pasa a «Mis trámites».
    await arriba(p.locator(".panel").getByText("Qué puedes hacer ahora").locator("xpath=.."));
    await guardar(p, "15-toma-accion");
    const carta = p.locator(".panel").getByText(/Tu carta, lista para enviar/i).first();
    if (await carta.count()) {
      await arriba(carta);
      await guardar(p, "16-carta-lista");
    }
    const envie = p.getByRole("button", { name: /Ya lo envié/ }).first();
    if (await envie.count()) {
      // «Ya lo envié» pide la fecha y el folio; «Anotar» lo suma a «Mis trámites» (queda solo en este navegador).
      await envie.click();
      await p.getByRole("button", { name: "Anotar" }).first().click();
      await espera(1000);
      const tramites = p.locator(".panel .tramites").first();
      if (await tramites.count()) await arriba(tramites);
      else await arriba(p.locator(".panel").getByText(/Lo anotamos en/).first());
      await guardar(p, "17-mis-tramites");
    }
    // Compartir el reporte y dejar un mensaje anónimo a los vecinos (no se publica nada).
    const anonimo = p.getByRole("button", { name: /Publicar anónimo en el mapa/ });
    if (await anonimo.count()) {
      await anonimo.evaluate((b) => b.scrollIntoView({ block: "end", behavior: "instant" }));
      await espera(800);
      await guardar(p, "18-compartir-y-mensaje-a-vecinos");
    }

    // Comparar comunas, al final: la app no deja apagar el color de las comunas, que taparía las otras capturas.
    await arriba(p.locator(".panel .reporte, .panel section").first());
    const asaComunas = p.locator(".control-comunas .control-capas-asa");
    await asaComunas.click();
    await p.waitForFunction(() => !/Cargando las comunas/.test(document.querySelector("#lista-comunas")?.innerText || ""), null,
      { timeout: 30000 }).catch(() => {});
    await espera(6000);
    await guardar(p, "08-comparar-comunas");
    await asaComunas.click();

    // Varios lugares a la vez y el reporte conjunto. El botón queda bajo los controles del globo: el clic va directo.
    await p.getByRole("button", { name: "+ Otro lugar" }).dispatchEvent("click");
    await p.fill("#otro-lugar", "Calbuco");
    await p.press("#otro-lugar", "Enter");
    await p.getByRole("button", { name: /Reporte de los 2/ }).waitFor({ timeout: 150000 });
    await espera(12000);
    await guardar(p, "19-varios-lugares");
    await p.getByRole("button", { name: /Reporte de los 2/ }).click();
    await espera(8000);
    await guardar(p, "20-reporte-conjunto");
    await p.context().close();
  });

  await paso("lentes", async () => {
    // La lente Mar (Calbuco), la lente Ciudad (Estación Central) y los data centers de Colina.
    for (const [nombre, url] of [
      ["21-lente-mar-calbuco", consulta("Calbuco",
        "Soy pescador: ¿cuántas concesiones de acuicultura nuevas vienen y quién ha sido sancionado?", { lente: "mar" })],
      ["22-lente-ciudad-estacion-central", consulta("Estación Central",
        "¿Cuánta gente nueva llega y alcanzan los servicios?", { lente: "ciudad" })],
      ["23-data-centers-colina", consulta("Colina",
        "¿Se va a instalar un data center cerca de mi casa y qué pasa con el agua y el ruido?")],
    ]) {
      const p = await nuevaPagina(navegador, ESCRITORIO);
      await p.goto(url);
      await esperarInvestigacion(p);
      await guardar(p, nombre);
      await p.context().close();
    }
  });

  await paso("aereo-mineria", async () => {
    // Capas del PR #141: aeródromos, helipuertos, aerovías y zonas sin drones (DGAC), y minería (Sernageomin, SIGEX).
    // Leen data/nacional/ (scripts/precargar_nacional.py aerodromos aerovias pistas mineria pasivos sigex).
    const p = await nuevaPagina(navegador, ESCRITORIO);
    await p.goto(consulta("Calama", "¿Puedo volar un dron cerca de mi casa y qué minería hay alrededor?"));
    await esperarInvestigacion(p);
    // Se aleja la cámara para que entren el aeropuerto, sus zonas sin drones, las aerovías y las faenas mineras.
    for (let i = 0; i < 3; i++) { await p.getByRole("button", { name: "Alejar" }).click(); await espera(1500); }
    await espera(6000);
    const asaCapas = p.locator(".control-capas:not(.control-comunas) .control-capas-asa");
    for (const [nombre, patron, apagar] of [
      ["26-capas-aereo-y-drones", /aeród|helipuert|dron|aerov|ruta.? aérea/, /miner|pasivo|sigex|exploraci/],
      ["27-capas-mineria", /miner|pasivo|sigex|exploraci/, /aeród|helipuert|dron|aerov|ruta.? aérea/],
    ]) {
      await asaCapas.click();
      const filas = p.locator("#lista-capas label");
      let encendidas = 0;
      for (let i = 0; i < await filas.count(); i++) {
        const fila = filas.nth(i);
        const texto = (await fila.innerText()).toLowerCase();
        const casilla = fila.locator("input[type=checkbox]");
        const debe = patron.test(texto) ? true : apagar.test(texto) ? false : null;
        if (debe === null) continue;
        if (debe) encendidas++;
        if ((await casilla.isChecked()) !== debe) await casilla.click({ force: true });
      }
      if (!encendidas) fallas.push(`${nombre}: el panel de capas no trae esas capas`);
      await espera(6000);
      await guardar(p, nombre);
      await asaCapas.click();
    }
    // La ficha del lugar con las frases de aviación y minería.
    await p.getByRole("button", { name: /Ver todo el detalle/ }).click();
    await abrirPliegue(p, "Ficha completa");
    const frase = pliegue(p, "Ficha completa").getByText(/aeródromo|drones|minera/i).first();
    if (await frase.count()) await arriba(frase);
    await guardar(p, "28-ficha-aereo-y-mineria");
    await p.context().close();
  });

  await paso("celular", async () => {
    const c = await nuevaPagina(navegador, CELULAR);
    await c.goto(MEJILLONES);
    await esperarInvestigacion(c);
    await guardar(c, "24-resultado-celular");
    const actuar = c.getByText("Qué puedes hacer ahora").first();
    if (await actuar.count()) {
      await arriba(actuar.locator("xpath=.."));
      await guardar(c, "25-toma-accion-celular");
    }
    await c.context().close();
  });
}

mkdirSync(SALIDA, { recursive: true });
// GPU por omisión (ANGLE sobre EGL). Si el globo sale negro o en blanco, GL=swiftshader lo dibuja por software (lento).
const ARGS_GL = process.env.GL === "swiftshader"
  ? ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
  : ["--use-angle=gl-egl", "--ignore-gpu-blocklist", "--enable-gpu"];
const navegador = await chromium.launch({ headless: true, args: ARGS_GL });
try {
  await capturar(navegador);
} finally {
  await navegador.close();
}
if (fallas.length) {
  console.log(`\n${fallas.length} pasos con fallas:`);
  for (const f of fallas) console.log(" -", f);
  process.exitCode = 1;
} else {
  console.log("\nTodas las pantallas salieron.");
}
