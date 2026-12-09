/**
 * El alto de lo que de verdad se ve en pantalla.
 *
 * En un celular, `100vh` puede medir más que lo visible: cuenta el espacio que tapan las barras del navegador. Pasa en
 * Safari y, sobre todo, en los navegadores que abren las apps (Instagram, Facebook, TikTok en iOS), cuya barra de
 * abajo queda encima de la página. Lo que se pega al borde inferior con esas unidades (la hoja de resultados, las
 * listas de «Capas» y «Comunas») queda escondido detrás de la barra y no se puede alcanzar.
 *
 * Aquí se mide con JavaScript y se escribe en `--alto-vista` (px), que estilos.css usa en vez de `100vh`/`100dvh`.
 * Sin JavaScript queda el valor de CSS (`100dvh`, o `100vh` donde no existe).
 */

/** Cuánto puede encoger la vista una barra del navegador. Más que esto es el teclado, y el teclado no cuenta: si la
 *  pantalla se achicara al escribir, el mapa y la hoja saltarían con cada tecla. */
const MAX_BARRA = 150;

export function altoVista(): number {
  const dentro = window.innerHeight;
  const v = window.visualViewport;
  if (v && v.height > 0 && v.height < dentro && dentro - v.height <= MAX_BARRA) return Math.round(v.height);
  return dentro;
}

/** Mantiene `--alto-vista` al día: al cargar, al girar el teléfono y cuando las barras del navegador aparecen o se
 *  esconden. Los navegadores de las apps suelen informar un alto equivocado al abrir y corregirlo un momento después,
 *  así que se vuelve a medir varias veces en los primeros segundos. */
export function seguirAltoVista(): void {
  const raiz = document.documentElement;
  let anterior = 0;
  const medir = () => {
    const alto = altoVista();
    if (alto === anterior || alto <= 0) return;
    anterior = alto;
    raiz.style.setProperty("--alto-vista", `${alto}px`);
  };
  medir();
  window.addEventListener("resize", medir);
  window.addEventListener("orientationchange", medir);
  window.addEventListener("pageshow", medir);
  window.visualViewport?.addEventListener("resize", medir);
  for (const ms of [100, 300, 700, 1500, 3000]) window.setTimeout(medir, ms);
}

/**
 * `?diag=1`: un recuadro con las medidas que da este navegador. Sirve para ver, desde el teléfono de otra persona, por
 * qué algo queda cortado (se abre la página con `?diag=1` y se manda una captura).
 */
export function mostrarDiagnostico(): void {
  const caja = document.createElement("pre");
  caja.setAttribute("aria-label", "Diagnóstico de pantalla");
  caja.style.cssText = "position:fixed;z-index:99999;top:4px;left:4px;right:4px;margin:0;padding:8px 10px;"
    + "font:12px/1.35 ui-monospace,Menlo,Consolas,monospace;white-space:pre-wrap;word-break:break-all;"
    + "background:rgba(0,0,0,.86);color:#fff;border-radius:10px;pointer-events:none";
  const regla = (alto: string) => {
    const el = document.createElement("div");
    el.style.cssText = `position:fixed;top:0;left:0;width:0;height:${alto};visibility:hidden`;
    document.body.appendChild(el);
    const px = el.getBoundingClientRect().height;
    el.remove();
    return Math.round(px);
  };
  const pintar = () => {
    const v = window.visualViewport;
    const estilo = getComputedStyle(document.documentElement);
    const hoja = document.querySelector<HTMLElement>(".panel");
    const app = document.querySelector<HTMLElement>(".app-globo");
    caja.textContent = [
      "DIAGNÓSTICO DE PANTALLA (manda una captura de esto)",
      `innerHeight: ${window.innerHeight} · innerWidth: ${window.innerWidth}`,
      `visualViewport: ${v ? `${Math.round(v.height)} (arriba ${Math.round(v.offsetTop)})` : "no hay"}`,
      `html.clientHeight: ${document.documentElement.clientHeight} · screen: ${screen.width}×${screen.height}`,
      `100vh: ${regla("100vh")} · 100dvh: ${regla("100dvh")} · 100svh: ${regla("100svh")} · 100lvh: ${regla("100lvh")}`,
      `--alto-vista: ${estilo.getPropertyValue("--alto-vista").trim()}`,
      `margen seguro abajo: ${regla("env(safe-area-inset-bottom, 0px)")} · arriba: ${regla("env(safe-area-inset-top, 0px)")}`,
      `app: ${app ? Math.round(app.getBoundingClientRect().bottom) : "-"} · borde de la hoja: ${hoja ? Math.round(hoja.getBoundingClientRect().bottom) : "-"}`,
      navigator.userAgent.slice(0, 220),
    ].join("\n");
  };
  document.body.appendChild(caja);
  pintar();
  window.setInterval(pintar, 700);
}
