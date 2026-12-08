// Captura el chat (--demo) tras una pregunta: la vista tal cual (1440x900) y la página completa.
// uso: node vista.js <prefijo-salida> <pregunta>
const path = require("path");
const { chromium } = require("playwright-core");

(async () => {
  const [salida, pregunta] = process.argv.slice(2);
  const browser = await chromium.launch({ executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe" });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errores = [];
  page.on("pageerror", (e) => errores.push(String(e)));
  page.on("response", (r) => { if (r.status() >= 400) errores.push(`${r.status()} ${r.url()}`); });
  await page.goto(`http://localhost:8095/?q=${encodeURIComponent(pregunta)}&perfil=vecino`);
  await page.waitForSelector(".leaflet-marker-icon, .leaflet-interactive", { timeout: 30000 }).catch(() => {});
  await page.waitForTimeout(6000); // mosaicos del mapa y animaciones
  await page.screenshot({ path: `${salida}-vista.png` });
  await page.screenshot({ path: `${salida}-completa.png`, fullPage: true });
  // el bloque «Qué incumplieron» a la vista dentro de la columna del chat
  await page.evaluate(() => {
    const b = [...document.querySelectorAll("strong")].find((e) => /^Qué incumpli/.test(e.textContent)) || [...document.querySelectorAll("p, div")].find((e) => e.childElementCount === 0 && e.textContent.startsWith("Sí. La SMA tiene"));
    b?.scrollIntoView({ block: "start" });
  });
  await page.waitForTimeout(600);
  await page.screenshot({ path: `${salida}-bloque.png` });
  const texto = await page.evaluate(() => document.body.innerText);
  console.log("¿«Qué incumplieron» en pantalla?", /Qué incumpli/.test(texto));
  console.log("errores en consola:", errores.length ? errores.slice(0, 5) : "ninguno");
  await browser.close();
})();
