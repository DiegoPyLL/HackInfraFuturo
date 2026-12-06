// Lo que viene · capa Calle: grabar o subir un audio, ubicarlo y verlo en el mapa junto al proyecto más cercano.
// El audio y la dirección van al servidor solo para transcribir y ubicar: no se guardan.
// Sin frameworks ni build. Todo texto del servidor se inserta con textContent.

const $ = (sel) => document.querySelector(sel);
const COLOR = { alta: "#c0392b", media: "#e08a00", baja: "#2e8b57", proyecto: "#0b1626" };
const ETIQUETA_UBICACION = { gps: "tu ubicación", direccion: "la dirección", proyecto: "el proyecto elegido" };
const NOMBRE_LENTE = { ciudad: "🏙️ Ciudad", industria: "⛏️ Industria", mar: "🐟 Mar" };
// Centro de cada territorio de la demo (las precargas de data/lentes/): ahí se buscan proyectos si no hay GPS.
const CENTRO_LENTE = { ciudad: [-33.455, -70.695, 14], industria: [-23.091, -70.411, 13], mar: [-41.780, -73.158, 12] };
const RADIO_PROYECTOS_M = 15000;
const MAX_EN_LISTA = 60; // el desplegable muestra los más cercanos; el mapa, hasta 300

let proyectos = [];
let grabacion = null;   // Blob grabado
let grabador = null;    // MediaRecorder activo
let coords = null;      // {lat, lon} del GPS
let mapa = null;
let capaReportes = null;
let capaProyectos = null;

function el(tag, attrs = {}, ...hijos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v;
    else if (k === "text") n.textContent = v;
    else n.setAttribute(k, v);
  }
  for (const h of hijos) if (h) n.append(h);
  return n;
}

function fechaCorta(iso) {
  try { return new Date(iso).toLocaleString("es-CL", { dateStyle: "medium", timeStyle: "short" }); }
  catch { return iso; }
}

// ---------- grabadora ----------
const botonGrabar = $("#grabar");
const estadoGrabar = $("#grabar-estado");
const escuchar = $("#escuchar");

if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
  botonGrabar.disabled = true;
  estadoGrabar.textContent = "Tu navegador no permite grabar aquí. Sube un audio o escríbelo.";
}

botonGrabar.addEventListener("click", async () => {
  if (grabador?.state === "recording") { grabador.stop(); return; }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const trozos = [];
    grabador = new MediaRecorder(stream);
    grabador.ondataavailable = (e) => e.data.size && trozos.push(e.data);
    grabador.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      grabacion = new Blob(trozos, { type: grabador.mimeType || "audio/webm" });
      escuchar.src = URL.createObjectURL(grabacion);
      escuchar.hidden = false;
      botonGrabar.setAttribute("aria-pressed", "false");
      botonGrabar.classList.remove("grabando");
      $("#grabar-texto").textContent = "Grabar de nuevo";
      estadoGrabar.textContent = "Audio listo. Escúchalo antes de enviarlo.";
    };
    grabador.start();
    botonGrabar.setAttribute("aria-pressed", "true");
    botonGrabar.classList.add("grabando");
    $("#grabar-texto").textContent = "Detener";
    estadoGrabar.textContent = "Grabando… cuenta qué pasa, dónde y desde cuándo.";
  } catch {
    estadoGrabar.textContent = "No pudimos usar el micrófono. Revisa el permiso del navegador, o sube un audio.";
  }
});

$("#archivo").addEventListener("change", (e) => {
  const f = e.target.files[0];
  if (!f) return;
  grabacion = null;
  escuchar.src = URL.createObjectURL(f);
  escuchar.hidden = false;
  estadoGrabar.textContent = `Audio elegido: ${f.name}`;
});

// ---------- ubicación ----------
$("#ubicarme").addEventListener("click", () => {
  const estado = $("#ubicacion-estado");
  if (!navigator.geolocation) { estado.textContent = "Tu navegador no entrega la ubicación. Escribe la dirección."; return; }
  estado.textContent = "Buscando tu ubicación…";
  navigator.geolocation.getCurrentPosition(
    (p) => {
      coords = { lat: p.coords.latitude, lon: p.coords.longitude };
      estado.textContent = `Ubicación lista (±${Math.round(p.coords.accuracy)} m).`;
      mapa?.setView([coords.lat, coords.lon], 16);
      cargarProyectos();
    },
    () => { estado.textContent = "No pudimos obtener tu ubicación. Escribe la dirección o elige el proyecto."; },
    { enableHighAccuracy: true, timeout: 10000 },
  );
});

// ---------- mapa ----------
function iniciarMapa() {
  const caja = $("#mapa");
  if (!window.L) { caja.append(el("div", { class: "mapa-falla", text: "No se pudo cargar el mapa (sin conexión)." })); return; }
  mapa = L.map(caja, { scrollWheelZoom: false });
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap" }).addTo(mapa);
  capaProyectos = L.layerGroup().addTo(mapa);
  capaReportes = L.layerGroup().addTo(mapa);
  centrarEnLente(lenteElegida());
}

function etiquetaProyecto(p) {
  return [p.nombre, p.estado_texto || p.estado, p.fuente].filter(Boolean).join(" · ");
}

function pintarProyectos() {
  if (!capaProyectos) return;
  capaProyectos.clearLayers();
  for (const p of proyectos) {
    L.circleMarker([p.lat, p.lon], { radius: 6, color: COLOR.proyecto, weight: 2, fillColor: "#fff", fillOpacity: 1 })
      .bindTooltip(etiquetaProyecto(p), { direction: "top", offset: [0, -6] })
      .addTo(capaProyectos);
  }
}

// Proyectos cerca de tu ubicación o, sin GPS, del territorio de la lente elegida (motor del #33).
async function cargarProyectos() {
  const lente = lenteElegida();
  const [lat, lon] = coords ? [coords.lat, coords.lon] : (CENTRO_LENTE[lente] || CENTRO_LENTE.ciudad);
  const q = new URLSearchParams({ lat, lon, radio_m: RADIO_PROYECTOS_M, limite: 300 });
  if (lente) q.set("lente", lente);
  try {
    proyectos = (await (await fetch(`/api/proyectos?${q}`)).json()).proyectos || [];
  } catch { proyectos = []; }
  llenarProyectos();
  pintarProyectos();
}

function lenteElegida() { return document.querySelector('input[name="lente"]:checked')?.value || ""; }

function centrarEnLente(lente) {
  const [lat, lon, z] = CENTRO_LENTE[lente] || CENTRO_LENTE.ciudad;
  mapa?.setView([lat, lon], z);
}

function llenarProyectos() {
  const sel = $("#proyecto");
  sel.replaceChildren(el("option", { value: "", text: "— No sé cuál es —" }));
  for (const p of proyectos.slice(0, MAX_EN_LISTA)) sel.append(el("option", { value: p.id, text: etiquetaProyecto(p) }));
}

// La lente mueve el mapa a su territorio de demo y trae sus proyectos.
document.querySelectorAll('input[name="lente"]').forEach((r) => r.addEventListener("change", () => {
  if (!coords) centrarEnLente(lenteElegida());
  cargarProyectos();
}));

function pintarReportes(reportes) {
  const lista = $("#lista-reportes");
  lista.replaceChildren();
  capaReportes?.clearLayers();
  for (const r of reportes) {
    if (capaReportes) {
      const m = L.circleMarker([r.lat, r.lon], { radius: 7, color: COLOR[r.gravedad], fillColor: COLOR[r.gravedad], fillOpacity: .85 });
      const pop = el("div", {}, el("strong", { text: r.tema_etiqueta }), el("p", { text: r.texto }));
      m.bindPopup(pop).addTo(capaReportes);
    }
    lista.append(el("li", {},
      el("span", { class: `bola ${r.gravedad}`, "aria-label": `gravedad ${r.gravedad}` }),
      el("span", {},
        el("strong", { text: `${r.tema_etiqueta} · ` }),
        `${NOMBRE_LENTE[r.lente] || ""} · ${r.proyecto ? r.proyecto.nombre : "sin proyecto cercano"}`,
        el("span", { class: "dato-meta", text: ` · ${fechaCorta(r.fecha)}${r.ejemplo ? " · ejemplo" : ""}` }))));
  }
  if (!reportes.length) lista.append(el("li", { class: "dato-meta", text: "Todavía no hay reportes." }));
}

async function cargarReportes() {
  try {
    const r = await fetch("/api/reportes");
    pintarReportes((await r.json()).reportes || []);
  } catch { /* el mapa sigue sirviendo sin la lista */ }
}

function pintarResultado(r, conAudio) {
  const cerca = r.proyecto && r.ubicacion === "proyecto"
    ? `Lo asociamos a «${r.proyecto.nombre}», el proyecto que elegiste.`
    : r.proyecto
    ? `Lo asociamos a «${r.proyecto.nombre}», ${r.proyecto.distancia_m < (r.precision_m || 100) ? `a menos de ${r.precision_m || 100} m` : `a unos ${r.proyecto.distancia_m} m`}.`
    : "No hay un proyecto registrado a menos de 1 km: queda en el mapa como reporte suelto.";
  const caja = el("div", { class: "tarjeta resultado" },
    el("p", { class: "tarjeta-titulo", text: "Reporte recibido. ¡Gracias!" }),
    r.ejemplo && conAudio ? el("div", { class: "advertencia", text: "Modo demo: la transcripción de tu audio es de ejemplo." }) : null,
    el("blockquote", { text: `«${r.texto}»` }),
    el("div", { class: "dato" },
      el("div", { class: "dato-fila" }, el("span", { class: "dato-nombre", text: "Territorio" }), el("span", { class: "dato-valor", text: NOMBRE_LENTE[r.lente] || r.lente }))),
    el("div", { class: "dato" },
      el("div", { class: "dato-fila" }, el("span", { class: "dato-nombre", text: "Tema" }), el("span", { class: "dato-valor", text: r.tema_etiqueta }))),
    el("div", { class: "dato" },
      el("div", { class: "dato-fila" }, el("span", { class: "dato-nombre", text: "Gravedad" }),
        el("span", { class: `dato-valor gravedad-${r.gravedad}`, text: r.gravedad }))),
    r.motivo?.length ? el("p", { class: "dato-meta", text: `Por qué: dijiste «${r.motivo.join("», «")}».` }) : null,
    el("p", { text: r.ubicacion === "proyecto"
      ? `${cerca} Guardamos un punto aproximado (a unos ${r.precision_m || 100} m).`
      : `${cerca} Ubicado según ${ETIQUETA_UBICACION[r.ubicacion] || "lo que indicaste"}; guardamos un punto aproximado (a unos ${r.precision_m || 100} m), no tu dirección.` }),
    el("p", { class: "dato-meta", text: "Guardamos el texto sin RUT, correos, teléfonos ni nombres de personas. Nosotros no guardamos tu audio. Lo borramos a los 90 días." }));
  $("#resultado").replaceChildren(caja);
  mapa?.setView([r.lat, r.lon], 16);
}

// ---------- envío ----------
$("#form-reporte").addEventListener("submit", async (e) => {
  e.preventDefault();
  const estado = $("#envio-estado");
  const boton = $("#enviar-reporte");
  const fd = new FormData();
  const archivo = $("#archivo").files[0];
  if (grabacion) fd.append("audio", grabacion, `reporte.${(grabacion.type.split("/")[1] || "webm").split(";")[0]}`);
  else if (archivo) fd.append("audio", archivo, archivo.name);
  const texto = $("#texto").value.trim();
  if (texto) fd.append("texto", texto);
  if (!fd.has("audio") && !texto) { estado.textContent = "Graba un audio, súbelo o escribe lo que pasa."; return; }
  if (coords) { fd.append("lat", coords.lat); fd.append("lon", coords.lon); }
  const direccion = $("#direccion").value.trim();
  if (direccion) fd.append("direccion", direccion);
  if ($("#proyecto").value) fd.append("proyecto", $("#proyecto").value);
  if (lenteElegida()) fd.append("lente", lenteElegida());
  if (!coords && !direccion && !$("#proyecto").value) { estado.textContent = "Indica dónde es: tu ubicación, una dirección o el proyecto."; return; }

  boton.disabled = true;
  const conAudio = fd.has("audio") && !texto; // con texto escrito, el audio no se transcribe
  estado.textContent = conAudio ? "Transcribiendo tu audio…" : "Enviando…";
  try {
    const res = await fetch("/api/reportes", { method: "POST", body: fd });
    const datos = await res.json().catch(() => ({}));
    if (!res.ok) { estado.textContent = datos.error || "No pudimos guardar tu reporte."; return; }
    estado.textContent = "";
    pintarResultado(datos, conAudio);
    const lente = lenteElegida(); // la persona sigue en el mismo territorio: no se resetea la lente
    $("#form-reporte").reset();
    document.querySelector(`input[name="lente"][value="${lente}"]`).checked = true;
    grabacion = null; coords = null;
    cargarProyectos();
    escuchar.hidden = true;
    $("#grabar-texto").textContent = "Grabar audio";
    estadoGrabar.textContent = "";
    $("#ubicacion-estado").textContent = "";
    cargarReportes();
  } catch {
    estado.textContent = "No hay conexión con el servidor. Intenta de nuevo.";
  } finally {
    boton.disabled = false;
  }
});

// ---------- inicio ----------
(async () => {
  iniciarMapa();
  cargarProyectos();
  cargarReportes();
})();
