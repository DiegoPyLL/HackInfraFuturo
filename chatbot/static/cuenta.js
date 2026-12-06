// Lo que viene · cuentas opcionales e historial («Mis consultas»).
// Nada aquí es necesario para preguntar: si /api/cuenta falla, el botón no aparece y el chat sigue igual.
// Usa `el` y `enviar` de app.js. Todo texto del servidor se inserta con textContent.

(() => {
  const boton = document.querySelector("#cuenta-boton");
  const dialogo = document.querySelector("#cuenta-dialogo");
  const cuerpo = document.querySelector("#cuenta-cuerpo");
  const nota = document.querySelector(".dock-nota");
  if (!boton || !dialogo || !cuerpo) return;

  const NOTA_BASE = "Explica y cita la norma; no es asesoría legal ni reemplaza el Certificado de Informaciones Previas.";
  const PERFILES = ["vecino", "municipio", "profesional"];
  const AVISOS = {
    google: null,
    error: "No pudimos entrar con Google. Intenta de nuevo o entra con tu correo.",
    cancelado: "Cancelaste el acceso con Google. No guardamos nada.",
  };
  let estado = { sesion: false, usuario: null, google: false, largo_minimo: 10 };
  let pestana = "entrar";
  let aviso = "";

  async function api(metodo, ruta, datos) {
    const opciones = { method: metodo, headers: {} };
    if (datos !== undefined) {
      opciones.headers["Content-Type"] = "application/json";
      opciones.body = JSON.stringify(datos);
    }
    const res = await fetch(ruta, opciones);
    const json = await res.json().catch(() => ({}));
    return { ok: res.ok, status: res.status, datos: json };
  }

  function pintarBoton() {
    boton.textContent = estado.sesion ? "Mis consultas" : "Entrar";
    boton.hidden = false;
    if (nota) nota.textContent = estado.sesion
      ? `${NOTA_BASE} Tu pregunta se guarda en «Mis consultas».`
      : `${NOTA_BASE} Tu conversación no se guarda.`;
  }

  async function refrescar() {
    try {
      const r = await api("GET", "/api/cuenta");
      if (r.ok) estado = r.datos;
    } catch { /* sin cuentas: el chat funciona igual */ }
    pintarBoton();
  }

  function cerrar() { if (dialogo.open) dialogo.close(); }

  function encabezado(titulo) {
    return el("div", { class: "dialogo-cabeza" },
      el("h2", { text: titulo }),
      el("button", { class: "dialogo-cerrar", type: "button", "aria-label": "Cerrar", text: "×", onclick: cerrar }));
  }

  // ---------- sin sesión: entrar o crear cuenta ----------
  function vistaAcceso() {
    const crear = pestana === "crear";
    const error = el("p", { class: "dialogo-error", role: "alert", text: aviso });
    aviso = "";
    const correo = el("input", { type: "email", name: "correo", required: "", autocomplete: "email", maxlength: "254" });
    const clave = el("input", {
      type: "password", name: "contrasena", required: "", minlength: String(estado.largo_minimo), maxlength: "256",
      autocomplete: crear ? "new-password" : "current-password",
    });
    const nombre = el("input", { type: "text", name: "nombre", autocomplete: "name", maxlength: "80" });
    const enviarBoton = el("button", { class: "boton", type: "submit", text: crear ? "Crear cuenta" : "Entrar" });

    const form = el("form", { class: "dialogo-form" },
      crear ? el("label", {}, el("span", { text: "Nombre (opcional)" }), nombre) : null,
      el("label", {}, el("span", { text: "Correo" }), correo),
      el("label", {}, el("span", { text: crear ? `Contraseña (mínimo ${estado.largo_minimo} caracteres)` : "Contraseña" }), clave),
      error,
      enviarBoton);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      enviarBoton.disabled = true;
      error.textContent = "";
      try {
        const datos = { correo: correo.value, contrasena: clave.value };
        if (crear) datos.nombre = nombre.value;
        const r = await api("POST", crear ? "/api/cuenta/registro" : "/api/cuenta/entrar", datos);
        if (!r.ok) { error.textContent = r.datos.error || "No pudimos completar la acción."; return; }
        await refrescar();
        pintar();
      } catch {
        error.textContent = "No hay conexión con el servidor.";
      } finally {
        enviarBoton.disabled = false;
      }
    });

    const pestanas = el("div", { class: "dialogo-pestanas", role: "tablist" },
      ...[["entrar", "Entrar"], ["crear", "Crear cuenta"]].map(([id, texto]) => el("button", {
        type: "button", role: "tab", "aria-selected": String(pestana === id), text: texto,
        onclick: () => { pestana = id; pintar(); },
      })));

    return [
      encabezado(crear ? "Crear cuenta" : "Entrar"),
      el("p", { class: "dialogo-texto", text: "La cuenta es opcional. Sirve para guardar tus preguntas y volver a abrirlas. Sin cuenta, la app funciona igual y no guarda nada." }),
      pestanas,
      form,
      estado.google ? el("div", { class: "dialogo-google" },
        el("span", { text: "o" }),
        el("a", { class: "boton secundario", href: "/auth/google", text: "Continuar con Google" })) : null,
      el("p", { class: "dialogo-pie" },
        "Qué guardamos y cómo borrarlo: ",
        el("a", { href: "https://github.com/DiegoPyLL/HackInfraFuturo/blob/main/docs/PRIVACIDAD.md", target: "_blank", rel: "noopener", text: "aviso de privacidad" }),
        "."),
    ];
  }

  // ---------- con sesión: Mis consultas ----------
  const LENTES = { "estacion-central": "Estación Central", mejillones: "Mejillones", calbuco: "Calbuco" };

  function fecha(iso) {
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? iso : d.toLocaleString("es-CL", { dateStyle: "medium", timeStyle: "short" });
  }

  function itemConsulta(c, alBorrar) {
    const meta = [fecha(c.fecha), LENTES[c.lente] || c.lente, c.origen === "globo" ? "globo 3D" : "chat"].filter(Boolean).join(" · ");
    const abrir = c.origen === "globo"
      ? el("a", { class: "boton secundario", href: `/globo/?${new URLSearchParams({ pregunta: c.pregunta, lugar: c.lente || "" })}`, target: "_blank", rel: "noopener", text: "Abrir en el globo" })
      : el("button", {
        class: "boton secundario", type: "button", text: "Volver a preguntar",
        onclick: () => { cerrar(); enviar(c.pregunta, PERFILES.includes(c.perfil) ? c.perfil : "vecino"); },
      });
    const borrar = el("button", {
      class: "boton-texto", type: "button", text: "Borrar",
      onclick: async () => {
        borrar.disabled = true;
        const r = await api("DELETE", `/api/cuenta/consultas/${c.id}`).catch(() => ({ ok: false }));
        if (r.ok || r.status === 404) alBorrar(); else borrar.disabled = false;
      },
    });
    return el("li", { class: "consulta" },
      el("div", { class: "consulta-meta", text: meta }),
      el("p", { class: "consulta-pregunta", text: c.pregunta }),
      c.resumen ? el("p", { class: "consulta-resumen", text: c.resumen }) : null,
      el("div", { class: "botones" }, abrir, borrar));
  }

  function vistaHistorial() {
    const u = estado.usuario || {};
    const lista = el("ul", { class: "consultas" }, el("li", { class: "dialogo-texto", text: "Cargando…" }));
    const error = el("p", { class: "dialogo-error", role: "alert", text: aviso });
    aviso = "";

    async function cargar() {
      const r = await api("GET", "/api/cuenta/consultas").catch(() => ({ ok: false, status: 0 }));
      if (r.status === 401) { await refrescar(); pintar(); return; }
      if (!r.ok) { lista.replaceChildren(el("li", { class: "dialogo-error", text: "No pudimos cargar tus consultas." })); return; }
      const consultas = r.datos.consultas || [];
      lista.replaceChildren(...(consultas.length
        ? consultas.map((c) => itemConsulta(c, cargar))
        : [el("li", { class: "dialogo-texto", text: "Todavía no hay consultas. Las preguntas que hagas con la sesión iniciada aparecen aquí." })]));
    }
    cargar();

    const borrarTodo = el("button", {
      class: "boton-texto", type: "button", text: "Borrar todo",
      onclick: async () => {
        if (!confirm("¿Borrar todas tus consultas? No se pueden recuperar.")) return;
        const r = await api("DELETE", "/api/cuenta/consultas").catch(() => ({ ok: false }));
        if (!r.ok) error.textContent = "No pudimos borrar las consultas.";
        cargar();
      },
    });
    const salir = el("button", {
      class: "boton-texto", type: "button", text: "Cerrar sesión",
      onclick: async () => { await api("POST", "/api/cuenta/salir").catch(() => {}); await refrescar(); cerrar(); },
    });
    const eliminar = el("button", {
      class: "boton-texto peligro", type: "button", text: "Eliminar mi cuenta",
      onclick: async () => {
        if (!confirm("¿Eliminar tu cuenta? Se borran tu cuenta y todas tus consultas. No se puede deshacer.")) return;
        const r = await api("DELETE", "/api/cuenta", { confirmar: true }).catch(() => ({ ok: false }));
        if (!r.ok) { error.textContent = "No pudimos eliminar la cuenta. Intenta de nuevo."; return; }
        await refrescar();
        aviso = "Eliminamos tu cuenta y todas tus consultas.";
        pintar();
      },
    });

    return [
      encabezado("Mis consultas"),
      el("p", { class: "dialogo-texto", text: `Sesión iniciada como ${u.nombre ? `${u.nombre} (${u.correo})` : u.correo}.` }),
      // Al vincular Google, la contraseña se borra (nadie verificó el correo): se avisa cómo entrar la próxima vez.
      u.con_google && !u.con_contrasena ? el("p", { class: "dialogo-texto", text: "Entras con Google. Esta cuenta no usa contraseña." }) : null,
      error,
      lista,
      el("div", { class: "dialogo-acciones" }, borrarTodo, salir, eliminar),
    ];
  }

  function pintar() {
    cuerpo.replaceChildren(...(estado.sesion ? vistaHistorial() : vistaAcceso()).filter(Boolean));
  }

  boton.addEventListener("click", () => { pintar(); dialogo.showModal(); });
  dialogo.addEventListener("click", (e) => { if (e.target === dialogo) cerrar(); });

  // Regreso desde Google: /?cuenta=google|error|cancelado. Se limpia la URL para no repetir el aviso.
  (async () => {
    await refrescar();
    const p = new URLSearchParams(location.search);
    const resultado = p.get("cuenta");
    if (!(resultado in AVISOS)) return;
    p.delete("cuenta");
    history.replaceState(null, "", `${location.pathname}${p.toString() ? `?${p}` : ""}${location.hash}`);
    aviso = AVISOS[resultado] || "";
    pintar();
    dialogo.showModal();
  })();
})();
