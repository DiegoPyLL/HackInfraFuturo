// Lo que viene · lógica del chat. Sin frameworks ni build: se edita y se recarga.
// Todo texto que viene del servidor se inserta con textContent (o escapado) para evitar inyección de HTML.

const $ = (sel) => document.querySelector(sel);

const EJEMPLOS = [
  "¿Qué pueden construir al lado de mi casa?",
  "Vivo en Mejillones. ¿Qué proyectos vienen?",
  "¿Las empresas de Mejillones cumplen lo que prometieron?",
  "Vivo en Calbuco. ¿Qué proyectos hay cerca de mi casa?",
  "¿Qué tiene que aportar un edificio nuevo al barrio?",
];
const PASOS_PENSANDO = [
  "Buscando en las fuentes oficiales…",
  "Leyendo la ley vigente…",
  "Cruzando los datos…",
  "Verificando cada cita con el texto oficial…",
];

const portada = $("#portada");
const conversacion = $("#conversacion");
const dock = $("#form-dock");
const botonNuevo = $("#nueva");
let enviando = false;
// Lente de la última respuesta con mapa: en --demo, una pregunta que no nombra la comuna sigue en esa lente.
let ultimaLente = null;

// ---------- placeholder que rota en la portada ----------
(() => {
  const area = $("#pregunta-portada");
  let i = 0;
  const reducir = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reducir) return;
  setInterval(() => {
    if (document.activeElement === area || area.value) return;
    i = (i + 1) % EJEMPLOS.length;
    area.placeholder = `Pregunta de ejemplo: ${EJEMPLOS[i]}`;
  }, 3500);
})();

// ---------- utilidades ----------
function el(tag, attrs = {}, ...hijos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v;
    else if (k === "text") n.textContent = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v);
  }
  for (const h of hijos) if (h) n.append(h);
  return n;
}

function escapar(s) {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

// Markdown mínimo: párrafos, saltos de línea y **negrita**. Se escapa antes de formatear.
function textoFormateado(md) {
  const cont = el("div", { class: "texto" });
  for (const bloque of md.split(/\n{2,}/)) {
    const p = document.createElement("p");
    p.innerHTML = escapar(bloque).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\n/g, "<br>");
    cont.append(p);
  }
  return cont;
}

function urlSegura(u) {
  try {
    const url = new URL(u);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : null;
  } catch { return null; }
}

// Con el mapa al centro (#72), en escritorio la que tiene scroll es la columna de la conversación, no la ventana.
function bajar() {
  const columna = document.querySelector("#principal");
  if (columna && getComputedStyle(columna).overflowY === "auto") columna.scrollTo({ top: columna.scrollHeight, behavior: "smooth" });
  else window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" });
}

function iconoMarca() {
  const s = el("span", { class: "marca-icono", "aria-hidden": "true" });
  s.innerHTML = '<svg viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="currentColor"/><path d="M9 17.5l4.5 4.5L23 11" stroke="#fff" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  return s;
}

// ---------- piezas de la respuesta ----------
function piezaCitas(citas) {
  if (!citas?.length) return null;
  const fila = el("div", { class: "citas" });
  const detalles = el("div");
  citas.forEach((c, i) => {
    const nombre = [c.norma, c.articulo].filter(Boolean).join(" · ") || `Cita ${i + 1}`;
    const det = el("div", { class: "cita-detalle", id: `cita-${Date.now()}-${i}`, hidden: "" },
      el("blockquote", { text: `«${c.texto}»` }));
    const meta = el("div", { class: "meta" }, `${nombre} · ✔ verificada contra el texto oficial`);
    const url = urlSegura(c.url || "");
    if (url) meta.append(" · ", el("a", { href: url, target: "_blank", rel: "noopener", text: "Ver texto oficial" }));
    if (c.oficial === false) meta.append(" · fuente no oficial");
    det.append(meta);
    const chip = el("button", {
      class: "cita", type: "button", "aria-expanded": "false", "aria-controls": det.id, text: `${nombre} ✔`,
      onclick: () => {
        const abierto = chip.getAttribute("aria-expanded") === "true";
        chip.setAttribute("aria-expanded", String(!abierto));
        det.hidden = abierto;
      },
    });
    fila.append(chip);
    detalles.append(det);
  });
  return el("div", {}, fila, detalles);
}

// ---------- mapa al centro (#72) ----------
// El mapa es el protagonista: vive en el panel grande y cada respuesta lo mueve. En el mensaje queda un botón
// para volver a esa vista. Sin panel (otra página), la respuesta trae su propia tarjeta de mapa, como antes.
const panelMapa = $("#panel-mapa");
const lienzoMapa = $("#lienzo-mapa");
const botonesLente = $("#lentes-mapa");
let mapaActual = null; // el `mapa` que se ve en el panel
const CASOS = { ciudad: "Ciudad", industria: "Industria y minería", mar: "Mar y acuicultura" };

function marcarLente(slug) {
  botonesLente?.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lente === slug)));
  const capitales = botonesLente?.querySelector("select");
  if (capitales) {
    capitales.value = [...capitales.options].some((o) => o.value === slug) ? slug : "";
    capitales.classList.toggle("activa", Boolean(capitales.value));
  }
}

function mostrarEnMapa(mapa, { enfocar = false } = {}) {
  if (!lienzoMapa || !window.ChileMapa) return false;
  lienzoMapa.firstElementChild?.destruirMapa?.();
  const lienzo = el("div", { class: "lienzo" });
  lienzoMapa.replaceChildren(lienzo);
  window.ChileMapa.dibujar(lienzo, mapa, { central: true });
  mapaActual = mapa;
  marcarLente(mapa.lente);
  // En el celular el mapa queda arriba de la conversación: al pedirlo, se sube hasta él.
  if (enfocar && window.matchMedia("(max-width: 900px)").matches) panelMapa?.scrollIntoView({ behavior: "smooth", block: "start" });
  return true;
}

(async () => {
  if (!botonesLente || !window.ChileMapa) return;
  const cfg = await window.ChileMapa.config();
  const lentes = cfg.lentes || {};
  // Capitales regionales y comunas del Gran Santiago (con `grupo`, scripts/precargar_capitales.py) van en una lista:
  // son muchas para botones.
  const GRUPOS = { "gran-santiago": "Comunas de Santiago", capital: "Capitales regionales" };
  const enLista = Object.entries(lentes).filter(([, l]) => l.grupo);
  for (const [slug, l] of Object.entries(lentes).filter(([, l]) => !l.grupo)) {
    botonesLente.append(el("button", {
      type: "button", class: "lente-boton", "data-lente": slug, "aria-pressed": "false",
      // Elegir un lugar en el mapa también decide la lente de la próxima pregunta que no nombre la comuna.
      onclick: () => { ultimaLente = slug; mostrarEnMapa({ lente: slug, etiqueta: l.titulo }); },
    }, el("span", { class: "lente-nombre", text: l.titulo }), el("span", { class: "lente-caso", text: CASOS[l.caso] || "" })));
  }
  if (enLista.length) {
    const grupos = Object.entries(GRUPOS)
      .map(([g, nombre]) => [nombre, enLista.filter(([, l]) => l.grupo === g)])
      .filter(([, items]) => items.length);
    botonesLente.append(el("select", {
      class: "lente-capitales", "aria-label": "Más lugares precargados",
      onchange: (e) => {
        const slug = e.target.value;
        if (!slug) return;
        ultimaLente = slug;
        mostrarEnMapa({ lente: slug, etiqueta: lentes[slug].titulo });
      },
    }, el("option", { value: "", text: grupos.length > 1 ? "Más lugares…" : `${grupos[0][0]}…` }),
    ...grupos.map(([nombre, items]) => el("optgroup", { label: nombre },
      ...items.map(([slug, l]) => el("option", { value: slug, text: l.titulo }))))));
  }
  // ?lente=<slug> elige el lugar con que abre el mapa (útil para la demo); si no, Calbuco, el centro del guion.
  const pedida = new URLSearchParams(location.search).get("lente");
  const inicial = lentes[pedida] ? pedida : lentes.calbuco ? "calbuco" : Object.keys(lentes)[0];
  if (mapaActual) marcarLente(mapaActual.lente); // una respuesta llegó antes que la configuración
  else if (inicial) mostrarEnMapa({ lente: inicial, etiqueta: lentes[inicial].titulo });
})();

function piezaMapa(mapa) {
  const conPunto = typeof mapa?.lat === "number" && typeof mapa?.lon === "number";
  if (!mapa || (!conPunto && !mapa.lente)) return null;
  if (mostrarEnMapa(mapa)) {
    return el("button", {
      class: "ver-en-mapa", type: "button", onclick: () => mostrarEnMapa(mapa, { enfocar: true }),
    }, el("span", { "aria-hidden": "true", text: "📍" }), `Ver en el mapa: ${mapa.etiqueta || "la ubicación consultada"}`);
  }
  const tarjeta = el("div", { class: "tarjeta tarjeta-mapa" });
  // mapa.js elige Google Maps o OpenStreetMap según la llave que entregue el servidor (#43).
  if (window.ChileMapa) window.ChileMapa.dibujar(tarjeta, mapa);
  else tarjeta.append(el("div", { class: "mapa-falla", text: "No se pudo cargar el mapa." }));
  return tarjeta;
}

function piezaFicha(ficha) {
  if (!ficha?.capas?.length) return null;
  const t = el("div", { class: "tarjeta ficha" }, el("p", { class: "tarjeta-titulo", text: ficha.titulo || "Ficha" }));
  ficha.capas.forEach((capa, i) => {
    const d = el("details", i === 0 ? { open: "" } : {}, el("summary", { text: capa.titulo }));
    const metaDe = (it) => [it.fuente, it.responsable && `responde: ${it.responsable}`, it.fecha].filter(Boolean).join(" · ");
    // Ítems «chip» (p. ej. proveedores de internet, #99): una lista compacta con una sola línea de fuente.
    const chips = (capa.items || []).filter((it) => it.chip);
    for (const it of capa.items || []) {
      if (it.chip) {
        if (it !== chips[0]) continue;
        d.append(el("div", { class: "dato" },
          el("ul", { class: "chips" }, ...chips.map((c) => el("li", { class: "chip", title: c.advertencia || "" },
            el("strong", { text: c.dato }), ` ${c.valor}`))),
          el("div", { class: "dato-meta", text: `${metaDe(it)}${it.certeza === "≈" ? " · ≈ dato regional" : ""}` })));
        continue;
      }
      const meta = metaDe(it);
      const valor = it.enlace && it.url
        ? el("a", { class: "dato-valor", href: it.url, target: "_blank", rel: "noopener", text: it.enlace })
        : el("span", { class: "dato-valor", text: it.valor });
      d.append(el("div", { class: "dato" },
        el("div", { class: "dato-fila" }, el("span", { class: "dato-nombre", text: it.dato }), valor),
        it.enlace && it.valor ? el("div", { class: "dato-meta", text: it.valor }) : null,
        meta ? el("div", { class: "dato-meta", text: meta }) : null));
    }
    t.append(d);
  });
  return t;
}

function piezaAccion(accion) {
  if (!accion?.borrador) return null;
  const area = el("textarea", { "aria-label": "Borrador de la solicitud" });
  area.value = accion.borrador;
  const nota = el("span", { class: "boton-nota" });
  const copiar = el("button", {
    class: "boton", type: "button", text: "Copiar borrador",
    onclick: async () => {
      try { await navigator.clipboard.writeText(area.value); nota.textContent = "Copiado. Revísalo antes de enviarlo."; }
      catch { area.select(); nota.textContent = "Selecciónalo y cópialo con Ctrl+C."; }
    },
  });
  return el("div", { class: "tarjeta" },
    el("p", { class: "tarjeta-titulo", text: "¿A quién le pregunto?" }),
    el("div", { class: "accion" },
      el("h4", { text: accion.titulo || "Solicitud" }),
      accion.destinatario ? el("p", { class: "para", text: `Para: ${accion.destinatario}` }) : null,
      area,
      el("div", { class: "botones" }, copiar, nota)));
}

function piezaFuentes(fuentes) {
  if (!fuentes?.length) return null;
  const lista = el("ul");
  for (const f of fuentes) {
    const url = urlSegura(f.url || "");
    const li = el("li");
    li.append(url ? el("a", { href: url, target: "_blank", rel: "noopener", text: f.titulo || url }) : (f.titulo || "Fuente"));
    if (f.vigencia) li.append(` · vigente desde ${f.vigencia}`);
    if (f.oficial === false) li.append(el("span", { class: "no-oficial", text: "fuente no oficial" }));
    lista.append(li);
  }
  return el("details", { class: "fuentes" }, el("summary", { text: `Fuentes consultadas (${fuentes.length})` }), lista);
}

// ---------- mensajes ----------
function agregarUsuario(texto) {
  conversacion.append(el("div", { class: "msg msg-usuario" }, el("div", { class: "burbuja", text: texto })));
}

function agregarPensando() {
  const estado = el("span", { text: PASOS_PENSANDO[0] });
  const puntos = el("span", { class: "puntos", "aria-hidden": "true" }, el("i"), el("i"), el("i"));
  const msg = el("div", { class: "msg msg-agente" },
    el("div", { class: "encabezado" }, iconoMarca(), "Lo que viene"),
    el("div", { class: "pensando", role: "status" }, puntos, estado));
  conversacion.append(msg);
  let i = 0;
  const t = setInterval(() => { i = (i + 1) % PASOS_PENSANDO.length; estado.textContent = PASOS_PENSANDO[i]; }, 2600);
  return { msg, parar: () => clearInterval(t) };
}

// Enlaces a otras vistas (por ejemplo, el globo 3D de afectación del aire en /globo/).
// Solo rutas del mismo sitio ("/…") o http(s); se abren en otra pestaña para no perder la conversación.
function piezaEnlaces(enlaces) {
  const validos = (enlaces || []).filter((e) => e?.url && (e.url.startsWith("/") || urlSegura(e.url)));
  if (!validos.length) return null;
  const t = el("div", { class: "tarjeta" }, el("p", { class: "tarjeta-titulo", text: "Ver más" }));
  for (const e of validos) {
    t.append(el("div", { class: "accion" },
      e.descripcion ? el("p", { class: "para", text: e.descripcion }) : null,
      el("a", { class: "boton", href: e.url, target: "_blank", rel: "noopener", text: e.titulo || "Abrir" })));
  }
  return t;
}

function pintarRespuesta(msg, r) {
  msg.querySelector(".pensando")?.remove();
  for (const a of r.advertencias || []) msg.append(el("div", { class: "advertencia", text: a }));
  msg.append(
    textoFormateado(r.respuesta || ""),
    piezaCitas(r.citas) || "",
    piezaMapa(r.mapa) || "",
    piezaFicha(r.ficha) || "",
    piezaAccion(r.accion) || "",
    piezaEnlaces(r.enlaces) || "",
    piezaFuentes(r.fuentes) || "",
  );
}

function pintarError(msg, texto) {
  msg.querySelector(".pensando")?.remove();
  msg.append(el("div", { class: "advertencia error", text: texto }));
}

// ---------- envío ----------
function modoChat() {
  if (!portada.hidden) {
    portada.hidden = true;
    conversacion.hidden = false;
    dock.hidden = false;
    botonNuevo.hidden = false;
    document.body.classList.add("chateando");
  }
}

async function enviar(pregunta, perfil) {
  pregunta = pregunta.trim();
  if (!pregunta || enviando) return;
  enviando = true;
  modoChat();
  $("#perfil-dock").value = perfil;
  document.querySelectorAll(".enviar").forEach((b) => (b.disabled = true));
  agregarUsuario(pregunta);
  const { msg, parar } = agregarPensando();
  bajar();
  try {
    const res = await fetch("/api/preguntar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pregunta, perfil, lente: ultimaLente }),
    });
    const datos = await res.json().catch(() => ({}));
    parar();
    if (!res.ok) pintarError(msg, datos.error || "No pudimos responder ahora.");
    else {
      if (datos.mapa?.lente) ultimaLente = datos.mapa.lente;
      pintarRespuesta(msg, datos);
    }
  } catch {
    parar();
    pintarError(msg, "No hay conexión con el servidor. Revisa tu internet e intenta de nuevo.");
  } finally {
    enviando = false;
    document.querySelectorAll(".enviar").forEach((b) => (b.disabled = false));
    $("#pregunta-dock").focus();
    bajar();
  }
}

// Enter envía; Shift+Enter hace salto de línea.
function enterEnvia(area, form) {
  area.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
  });
}

const formPortada = $("#form-portada");
enterEnvia($("#pregunta-portada"), formPortada);
formPortada.addEventListener("submit", (e) => {
  e.preventDefault();
  enviar($("#pregunta-portada").value, $("#perfil-portada").value);
  $("#pregunta-portada").value = "";
});

const areaDock = $("#pregunta-dock");
enterEnvia(areaDock, dock);
areaDock.addEventListener("input", () => { areaDock.style.height = "auto"; areaDock.style.height = `${areaDock.scrollHeight}px`; });
dock.addEventListener("submit", (e) => {
  e.preventDefault();
  enviar(areaDock.value, $("#perfil-dock").value);
  areaDock.value = "";
  areaDock.style.height = "auto";
});

document.querySelectorAll(".ejemplo").forEach((b) =>
  b.addEventListener("click", () => enviar(b.dataset.pregunta, $("#perfil-portada").value)));

// ?q=<pregunta>&perfil=<perfil> abre la conversación con esa pregunta (útil para un QR o un link de demo).
(() => {
  const p = new URLSearchParams(location.search);
  const q = p.get("q");
  if (q) enviar(q.slice(0, 2000), ["vecino", "municipio", "profesional"].includes(p.get("perfil")) ? p.get("perfil") : "vecino");
})();

botonNuevo.addEventListener("click", () => {
  conversacion.replaceChildren();
  conversacion.hidden = true;
  dock.hidden = true;
  botonNuevo.hidden = true;
  portada.hidden = false;
  document.body.classList.remove("chateando");
  $("#pregunta-portada").focus();
});
