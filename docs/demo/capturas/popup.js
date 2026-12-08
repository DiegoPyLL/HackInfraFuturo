// Abre una lente en el chat (--demo), abre el popup del punto que tiene el expediente pedido y lo captura.
// uso: node popup.js <salida.png> <pregunta> <lente> <expediente>
const path = require("path");
const { chromium } = require("playwright-core");

(async () => {
  const [salida, pregunta, lente, expediente] = process.argv.slice(2);
  const browser = await chromium.launch({ executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe" });
  const page = await browser.newPage({ viewport: { width: 1366, height: 1100 } });
  const errores = [];
  page.on("pageerror", (e) => errores.push(String(e)));
  // Leaflet no expone sus mapas: se guardan al crearse (addInitHook) para abrir el popup sin simular clics.
  await page.addInitScript(() => {
    let real;
    Object.defineProperty(window, "L", { configurable: true, get: () => real, set: (v) => {
      real = v; v?.Map?.addInitHook?.(function () { (window.__mapas ||= []).push(this); });
    } });
  });
  await page.goto(`http://localhost:8095/?q=${encodeURIComponent(pregunta)}&perfil=vecino`);
  await page.waitForSelector(".leaflet-marker-icon, .leaflet-interactive", { timeout: 30000 });
  await page.waitForTimeout(1500);
  const r = await page.evaluate(async ([lente, exp]) => {
    const geo = await (await fetch(`/api/mapa/lente/${lente}`)).json();
    const f = geo.features.find((f) => (f.properties.sancionatorios || []).some((s) => s.expediente === exp));
    if (!f) return { error: `sin feature con ${exp}` };
    const [lon, lat] = f.geometry.coordinates;
    const mapas = (window.__mapas || []).filter((m) => m.getContainer().isConnected);
    if (!mapas.length) return { error: `sin mapa Leaflet en pantalla (${(window.__mapas || []).length} creados)` };
    let capa = null;
    for (const mapa of mapas) mapa.eachLayer((l) => { const ll = l.getLatLng?.(); if (ll && l.getPopup?.() && Math.abs(ll.lat - lat) < 1e-5 && Math.abs(ll.lng - lon) < 1e-5) capa = l; });
    if (!capa) return { error: "sin marcador en esas coordenadas" };
    capa.openPopup();
    const pop = document.querySelector(".leaflet-popup-content");
    if (!pop) return { error: `el popup no se abrió (${mapas.length} mapas en pantalla)` };
    for (const d of pop.querySelectorAll("details")) if (d.textContent.includes(exp)) d.open = true;
    return { nombre: f.properties.nombre };
  }, [lente, expediente]);
  if (r.error) { console.log(r.error); await browser.close(); process.exit(1); }
  await page.waitForTimeout(900);
  const pop = page.locator(".leaflet-popup").first();
  await pop.scrollIntoViewIfNeeded();
  // el popup tiene scroll propio (max-height 300px): se lleva al expediente pedido
  await page.evaluate((exp) => {
    const a = [...document.querySelectorAll(".leaflet-popup-content a")].find((a) => a.textContent === exp);
    const li = a?.closest("li"), caja = li?.closest(".mapa-popup");
    if (li && caja) caja.scrollTop = li.getBoundingClientRect().top - caja.getBoundingClientRect().top + caja.scrollTop - 40;
  }, expediente);
  await page.waitForTimeout(400);
  await pop.scrollIntoViewIfNeeded();
  const caja = await pop.boundingBox();
  await page.screenshot({ path: salida, clip: { x: Math.max(0, caja.x - 16), y: Math.max(0, caja.y - 16),
                                                width: caja.width + 32, height: caja.height + 32 } });
  const texto = await page.evaluate((exp) => {
    const li = [...document.querySelectorAll(".leaflet-popup-content li")].find((li) => li.textContent.includes(exp));
    return li ? li.innerText : "(sin li)";
  }, expediente);
  console.log(`${r.nombre}\n--- ítem ${expediente}:\n${texto}`);
  console.log("errores JS:", errores.length ? errores : "ninguno");
  await browser.close();
})();
