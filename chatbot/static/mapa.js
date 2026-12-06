// Lo que viene · mapa de la respuesta (issue #43). Sin frameworks ni build.
// Usa Google Maps si el servidor entrega una llave de navegador; si no, Leaflet + OpenStreetMap.
// Dibuja: el punto consultado con un radio de 500 m, los proyectos cercanos coloreados por certeza
// (✔ ≈ ?), un buscador de direcciones, cuántos proyectos ✔ hay a 500 m del punto buscado y la foto de
// Street View del punto o de cada proyecto ✔ (botón en su ficha).
// Lee los proyectos tal como los dejan las lentes (data/lentes/<slug>/proyectos.geojson):
// Features GeoJSON u objetos planos, con `nombre` o `titulo`. Los que caen en la misma coordenada
// (p. ej., los ≈ ubicados en el centro de la comuna) se agrupan en un solo pin con el número.
// Todo texto del servidor entra con textContent: nunca como HTML.

(() => {
  const RADIO_M = 500;
  const RADIO_ENCUADRE_M = 40000; // vista inicial: lo que está a menos de 40 km de la dirección o del centro de la lente
  const MAX_LISTA = 12; // proyectos listados por grupo; el resto se resume en «y N más»
  const CERTEZA = {
    "✔": { color: "#0e7a6d", texto: "Dato oficial y vigente", orden: 0 },
    "≈": { color: "#b7791f", texto: "Aproximado", orden: 1 },
    "?": { color: "#6b778a", texto: "Sin dato público", orden: 2 },
  };
  // Punto consultado y su radio: azul Acción de Volutus. El ✔ sigue verde: es un color de significado.
  const PUNTO = { relleno: "#116492", borde: "#0b4a6d" };
  const certeza = (c) => CERTEZA[c] || CERTEZA["?"];
  const simbolo = (c) => (CERTEZA[c] ? c : "?");

  function nodo(tag, attrs = {}, ...hijos) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else n.setAttribute(k, v);
    }
    for (const h of hijos) if (h) n.append(h);
    return n;
  }

  // Solo enlaces http(s): un `javascript:` en los datos no debe llegar a un href.
  function urlSegura(s) {
    try {
      const u = new URL(String(s));
      return u.protocol === "https:" || u.protocol === "http:" ? u.href : null;
    } catch { return null; }
  }

  function enlace(href, texto) {
    const url = urlSegura(href);
    return url ? nodo("a", { href: url, target: "_blank", rel: "noopener", text: texto }) : nodo("span", { text: texto });
  }

  // ---------- datos: Feature GeoJSON u objeto plano → {lat, lon, titulo, certeza, …} ----------
  function normalizar(x) {
    if (!x || typeof x !== "object") return null;
    const esFeature = x.type === "Feature";
    const p = { ...(esFeature ? x.properties || {} : x) };
    if (esFeature && x.geometry?.type === "Point" && !(Number.isFinite(p.lat) && Number.isFinite(p.lon))) {
      [p.lon, p.lat] = x.geometry.coordinates || [];
    }
    if (!Number.isFinite(p.lat) || !Number.isFinite(p.lon)) return null;
    p.titulo ??= p.nombre;
    p.certeza = simbolo(p.certeza);
    return p;
  }

  function aPuntos(lista) {
    const fuente = Array.isArray(lista) ? lista : lista?.type === "FeatureCollection" ? lista.features : [];
    return (fuente || []).map(normalizar).filter(Boolean);
  }

  const relevancia = (p) => (p.sancionatorios?.length || 0) * 1000 + (p.multa_total_uta || 0) * 10 + (p.fiscalizaciones || 0);

  function agrupar(puntos) {
    const grupos = new Map();
    for (const p of puntos) {
      const k = `${p.lat.toFixed(5)},${p.lon.toFixed(5)}`;
      if (!grupos.has(k)) grupos.set(k, { lat: p.lat, lon: p.lon, items: [] });
      grupos.get(k).items.push(p);
    }
    for (const g of grupos.values()) {
      // el color del grupo es el del dato menos seguro: nunca se ve más certeza de la que hay
      g.certeza = g.items.reduce((a, p) => (certeza(p.certeza).orden > certeza(a).orden ? p.certeza : a), "✔");
      g.items.sort((a, b) => relevancia(b) - relevancia(a));
    }
    return [...grupos.values()];
  }

  // ---------- configuración y carga de Google Maps (una sola vez por página) ----------
  let configuracion;
  function config() {
    configuracion ??= fetch("/api/mapa/config")
      .then((r) => (r.ok ? r.json() : { proveedor: "osm" }))
      .catch(() => ({ proveedor: "osm" }));
    return configuracion;
  }

  const lentesCargadas = new Map();
  function cargarLente(slug) {
    if (!lentesCargadas.has(slug)) {
      lentesCargadas.set(slug, fetch(`/api/mapa/lente/${encodeURIComponent(slug)}`)
        .then((r) => (r.ok ? r.json() : null)).catch(() => null));
    }
    return lentesCargadas.get(slug);
  }

  // Mapa base sin red (#72): data/lentes/<slug>/base.geojson, de scripts/precargar_base_offline.py. 404 = no hay.
  const basesCargadas = new Map();
  function cargarBase(slug) {
    if (!basesCargadas.has(slug)) {
      basesCargadas.set(slug, fetch(`/api/mapa/base/${encodeURIComponent(slug)}`)
        .then((r) => (r.ok ? r.json() : null)).catch(() => null));
    }
    return basesCargadas.get(slug);
  }
  const BASE = {
    tierra: "#eef0ea", mar: "#cfe2ee", ruta: "#c4bfb3",
    ancho: { motorway: 3, trunk: 3, primary: 2.5, secondary: 1.8, tertiary: 1.1 },
    tamano: { city: "grande", town: "grande" }, // el resto (village, suburb, neighbourhood) va chico
  };

  let googleListo;
  function cargarGoogle(clave) {
    googleListo ??= new Promise((ok, falla) => {
      window.__chileClaroGoogle = ok;
      const s = document.createElement("script");
      const q = new URLSearchParams({
        key: clave, v: "weekly", loading: "async", libraries: "marker",
        language: "es", region: "CL", callback: "__chileClaroGoogle",
      });
      s.src = `https://maps.googleapis.com/maps/api/js?${q}`;
      s.async = true;
      s.onerror = () => falla(new Error("no cargó Google Maps"));
      document.head.append(s);
    });
    return googleListo;
  }

  // ---------- adaptadores: misma interfaz para Google y Leaflet ----------
  // `central`: el mapa grande del panel (#72). Ahí la rueda del mouse hace zoom; en una tarjeta del chat, no,
  // para que la rueda siga bajando por la conversación.
  function mapaGoogle(caja, centro, mapId, central) {
    const g = window.google.maps;
    const m = new g.Map(caja, {
      center: { lat: centro.lat, lng: centro.lon }, zoom: centro.zoom || 16, mapId: mapId || "DEMO_MAP_ID",
      gestureHandling: central ? "greedy" : "cooperative", streetViewControl: true, mapTypeControl: true, fullscreenControl: true,
    });
    const info = new g.InfoWindow();
    const pin = (color, escala, glifo) => new g.marker.PinElement({
      background: color, borderColor: "#ffffff", glyphColor: "#ffffff", scale: escala,
      ...(glifo ? { glyph: glifo } : {}),
    }).element;
    let principal, radio;
    return {
      marcarPrincipal(p) {
        if (principal) principal.map = null;
        radio?.setMap(null);
        principal = new g.marker.AdvancedMarkerElement({
          map: m, position: { lat: p.lat, lng: p.lon }, title: p.etiqueta || "Punto consultado",
          content: pin(PUNTO.borde, 1.2), zIndex: 1000,
        });
        radio = new g.Circle({
          map: m, center: { lat: p.lat, lng: p.lon }, radius: RADIO_M,
          strokeColor: PUNTO.relleno, strokeWeight: 1, fillColor: PUNTO.relleno, fillOpacity: 0.06, clickable: false,
        });
        m.panTo({ lat: p.lat, lng: p.lon });
      },
      agregarGrupo(grupo, titulo, contenido) {
        const n = grupo.items.length;
        const mk = new g.marker.AdvancedMarkerElement({
          map: m, position: { lat: grupo.lat, lng: grupo.lon }, title: titulo,
          content: pin(certeza(grupo.certeza).color, n > 1 ? 1.15 : 0.9, n > 1 ? String(n) : null), gmpClickable: true,
        });
        mk.addListener("click", () => { info.setContent(contenido()); info.open({ map: m, anchor: mk }); });
      },
      imagen(url, [[sur, oeste], [norte, este]]) {
        const capa = new g.GroundOverlay(url, { north: norte, south: sur, east: este, west: oeste }, { opacity: 0.9, clickable: false });
        return {
          mostrar() { capa.setMap(m); m.fitBounds({ north: norte, south: sur, east: este, west: oeste }, 20); },
          ocultar() { capa.setMap(null); },
        };
      },
      encuadrar(puntos) {
        if (puntos.length < 2) return;
        const b = new g.LatLngBounds();
        puntos.forEach((p) => b.extend({ lat: p.lat, lng: p.lon }));
        m.fitBounds(b, 40);
      },
      destruir() { /* Google libera el mapa cuando su contenedor sale del DOM */ },
      // Capa Calle (#81): los reportes van aparte de los proyectos para poder ocultarlos.
      agregarReportes(grupos, marca, titulo, contenido) {
        this.marcasReportes ??= [];
        for (const gr of grupos) {
          const { clase, texto } = marca(gr);
          const mk = new g.marker.AdvancedMarkerElement({
            map: m, position: { lat: gr.lat, lng: gr.lon }, title: titulo(gr), zIndex: 500, gmpClickable: true,
            content: nodo("div", { class: `mapa-reporte ${clase}` }, nodo("span", { text: texto })),
          });
          mk.addListener("click", () => { info.setContent(contenido(gr)()); info.open({ map: m, anchor: mk }); });
          this.marcasReportes.push(mk);
        }
      },
      mostrarReportes(visible) { (this.marcasReportes || []).forEach((mk) => { mk.map = visible ? m : null; }); },
    };
  }

  function mapaLeaflet(caja, centro, central) {
    const L = window.L;
    const m = L.map(caja, { scrollWheelZoom: Boolean(central) }).setView([centro.lat, centro.lon], centro.zoom || 16);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap" }).addTo(m);
    let capa;
    return {
      // Mapa base sin red (#72), en un pane bajo las teselas (tilePane va en z-index 200). Con internet las teselas
      // lo tapan; sin internet no cargan (Leaflet deja ocultas las que fallan) y este queda de fondo.
      dibujarBase(geo) {
        if (!m.getPane("base")) m.createPane("base").style.zIndex = 150;
        const renderer = L.canvas({ pane: "base" });
        const [o, s, e, n] = Array.isArray(geo.bbox) ? geo.bbox : [];
        if (geo.costa && [o, s, e, n].every(Number.isFinite)) {
          L.rectangle([[s, o], [n, e]], { renderer, stroke: false, fillColor: BASE.mar, fillOpacity: 1, interactive: false }).addTo(m);
        }
        L.geoJSON(geo, {
          renderer, interactive: false,
          filter: (f) => f.properties?.tipo === "tierra" || f.properties?.tipo === "ruta",
          style: (f) => (f.properties.tipo === "tierra"
            ? { stroke: false, fillColor: BASE.tierra, fillOpacity: 1 }
            : { color: BASE.ruta, weight: BASE.ancho[f.properties.clase] || 1, opacity: 1 }),
        }).addTo(m);
        for (const f of geo.features || []) {
          if (f.properties?.tipo !== "lugar" || f.geometry?.type !== "Point") continue;
          const [lon, lat] = f.geometry.coordinates;
          if (!Number.isFinite(lat) || !Number.isFinite(lon)) continue;
          // el nombre entra con textContent; la clase sale de la tabla BASE, nunca de los datos
          const nombre = nodo("span", { text: f.properties.nombre || "" });
          L.marker([lat, lon], { pane: "base", interactive: false, keyboard: false, icon: L.divIcon({
            className: `mapa-base-etiqueta ${BASE.tamano[f.properties.clase] || "chica"}`, html: nombre, iconSize: null,
          }) }).addTo(m);
        }
      },
      marcarPrincipal(p) {
        capa?.remove();
        capa = L.layerGroup().addTo(m);
        const marca = L.circleMarker([p.lat, p.lon], { radius: 9, color: PUNTO.borde, fillColor: PUNTO.relleno, fillOpacity: .9 }).addTo(capa);
        if (p.etiqueta) marca.bindTooltip(p.etiqueta, { permanent: true, direction: "top", offset: [0, -8] });
        L.circle([p.lat, p.lon], { radius: RADIO_M, color: PUNTO.relleno, weight: 1, fillOpacity: .06 }).addTo(capa);
        m.panTo([p.lat, p.lon]);
      },
      agregarGrupo(grupo, titulo, contenido) {
        const n = grupo.items.length;
        const color = certeza(grupo.certeza).color;
        const capaPunto = n > 1
          // el html del ícono solo lleva un número y un color de la tabla CERTEZA: nada que venga de los datos
          ? L.marker([grupo.lat, grupo.lon], { title: titulo, icon: L.divIcon({
              className: "mapa-grupo", iconSize: [30, 30],
              html: `<span style="background:${color}">${Number(n)}</span>` }) })
          : L.circleMarker([grupo.lat, grupo.lon], { radius: 7, color: "#fff", weight: 2, fillColor: color, fillOpacity: 1 });
        capaPunto.bindPopup(() => contenido(), { maxWidth: 300 }).addTo(m);
      },
      imagen(url, limites) {
        const capa = L.imageOverlay(url, limites, { opacity: 0.9, interactive: false });
        return {
          mostrar() { capa.addTo(m); m.fitBounds(limites, { padding: [20, 20] }); },
          ocultar() { capa.remove(); },
        };
      },
      encuadrar(puntos) {
        if (puntos.length >= 2) m.fitBounds(puntos.map((p) => [p.lat, p.lon]), { padding: [30, 30] });
      },
      destruir() { m.remove(); }, // suelta los listeners de Leaflet (resize, teclado) al redibujar el panel
      // Capa Calle (#81): los reportes van en su propia capa para poder ocultarlos.
      agregarReportes(grupos, marca, titulo, contenido) {
        this.capaReportes ??= L.layerGroup().addTo(m);
        for (const gr of grupos) {
          const { clase, texto } = marca(gr); // clase de una lista fija; texto: un número o el ícono
          L.marker([gr.lat, gr.lon], { title: titulo(gr), zIndexOffset: 500, icon: L.divIcon({
            className: "mapa-reporte-icono", iconSize: [26, 26],
            html: `<div class="mapa-reporte ${clase}"><span>${texto}</span></div>` }) })
            .bindPopup(() => contenido(gr)(), { maxWidth: 300 }).addTo(this.capaReportes);
        }
      },
      mostrarReportes(visible) {
        if (!this.capaReportes) return;
        if (visible) this.capaReportes.addTo(m); else this.capaReportes.remove();
      },
    };
  }

  // ---------- hechos de un sancionatorio (fichas SNIFA, hif/lentes/snifa.py; opcionales) ----------
  const GRAVEDAD = { "gravísima": 3, grave: 2, leve: 1 };
  const GRAVEDAD_TEXTO = { "gravísima": ["Gravísimo", "gravisima"], grave: ["Grave", "grave"], leve: ["Leve", "leve"] };
  const rcas = (h) => (h.instrumentos || []).filter((i) => i.sigla === "RCA" && i.numero).map((i) => i.numero);
  const pesoGravedad = (c) => GRAVEDAD[c] || 0;

  function corto(texto, largo = 120) {
    const t = String(texto || "").split("\n")[0].split(/\s*Lo anterior se expresa en/)[0].replace(/[\s:;,.]+$/, "");
    return t.length <= largo ? t : `${t.slice(0, largo).replace(/\s+\S*$/, "")}…`;
  }

  // El hecho más grave (y, a igual gravedad, el que incumple una RCA): qué prometió y no cumplió.
  function resumenHechos(s) {
    const hechos = Array.isArray(s.hechos) ? s.hechos : [];
    if (!hechos.length) return null;
    const h = [...hechos].sort((a, b) => pesoGravedad(b.clasificacion) - pesoGravedad(a.clasificacion)
      || rcas(b).length - rcas(a).length)[0];
    const [adjetivo, clase] = GRAVEDAD_TEXTO[h.clasificacion] || ["", ""];
    const r = rcas(h);
    const cabeza = [adjetivo, hechos.length > 1 ? `${hechos.length} hechos` : "",
      r.length ? `incumple RCA ${r.join(" y ")}` : ""].filter(Boolean).join(" · ");
    return nodo("div", { class: "mapa-popup-hecho" },
      cabeza ? nodo("span", { class: `mapa-popup-gravedad${clase ? ` gravedad-${clase}` : ""}`, text: cabeza }) : null,
      nodo("span", { text: `«${corto(h.hecho)}»` }));
  }

  // ---------- ficha de un proyecto (campos de la lente SEIA + SMA, todos opcionales) ----------
  function detalleProyecto(p, verCalle, vecinos) {
    const partes = [];
    partes.push(nodo("div", { class: "mapa-popup-certeza",
      text: `${p.certeza} ${p.origen_ubicacion || certeza(p.certeza).texto}` }));
    const meta = p.tipo === "unidad_sma"
      ? ["Unidad fiscalizada por la SMA", p.categoria, p.subcategoria]
      : [p.estado, p.titular, p.presentacion,
         Number.isFinite(p.inversion_mmusd) && p.inversion_mmusd > 0 ? `US$ ${p.inversion_mmusd} MM` : "",
         p.fecha_presentacion];
    const textoMeta = meta.filter(Boolean).join(" · ");
    if (textoMeta) partes.push(nodo("div", { text: textoMeta }));
    if (p.detalle) partes.push(nodo("div", { text: p.detalle }));

    const sanc = Array.isArray(p.sancionatorios) ? p.sancionatorios : [];
    if (sanc.length || p.fiscalizaciones) {
      const sma = [
        p.fiscalizaciones ? `${p.fiscalizaciones} fiscalizaciones` : "",
        sanc.length ? `${sanc.length} ${sanc.length === 1 ? "proceso sancionatorio" : "procesos sancionatorios"}` : "",
        p.multa_total_uta > 0 ? `multas por ${p.multa_total_uta} UTA` : "",
      ].filter(Boolean).join(" · ");
      partes.push(nodo("div", { class: "mapa-popup-sma", text: `SMA: ${sma}` }));
      if (sanc.length) {
        const ul = nodo("ul", { class: "mapa-popup-lista" });
        // primero los más graves: solo se muestran 3 (sort estable: a igual gravedad, el orden de la SMA)
        const orden = [...sanc].sort((a, b) => pesoGravedad(b.gravedad_max) - pesoGravedad(a.gravedad_max));
        for (const s of orden.slice(0, 3)) {
          const multa = s.multa_uta ? `${s.multa_uta} UTA${s.estado_pago === "Pagada" ? " (pagada)" : ""}` : "";
          ul.append(nodo("li", {}, enlace(s.link, s.expediente || "Expediente"),
            ` · ${[s.estado, multa].filter(Boolean).join(" · ")}`, resumenHechos(s)));
        }
        if (sanc.length > 3) ul.append(nodo("li", { text: `y ${sanc.length - 3} más` }));
        partes.push(ul);
        const leido = sanc.map((s) => s.snifa_leido).filter(Boolean).sort().pop();
        if (sanc.some((s) => s.hechos?.length)) {
          partes.push(nodo("div", { class: "mapa-popup-certeza",
            text: `Hechos: fichas de SNIFA${leido ? `, leídas el ${leido}` : ""}.` }));
        }
      }
    }
    const ficha = p.link || p.url; // SEIA y SMA usan `link`; las áreas protegidas del MMA, `url`
    if (urlSegura(ficha)) {
      const texto = p.tipo === "unidad_sma" ? "Ficha en SNIFA ↗" : p.link ? "Expediente oficial ↗" : "Ficha oficial ↗";
      partes.push(nodo("div", {}, enlace(ficha, texto)));
    }
    const contador = contadorVecinos(p, vecinos);
    if (contador) partes.push(contador);
    if (verCalle) {
      if (p.certeza === "✔") {
        const boton = nodo("button", { type: "button", class: "mapa-popup-calle", text: "📷 Ver la calle de este proyecto" });
        boton.addEventListener("click", () => verCalle(p));
        partes.push(boton);
      } else {
        // un ≈ está en el centro de la comuna: su foto de la calle mostraría otro lugar
        partes.push(nodo("div", { class: "mapa-popup-certeza", text: "Sin foto de la calle: la ubicación es aproximada." }));
      }
    }
    return partes;
  }

  function popupGrupo(grupo, verCalle, vecinos) {
    return () => {
      const caja = nodo("div", { class: "mapa-popup" });
      const items = grupo.items;
      if (items.length === 1) {
        caja.append(nodo("strong", { text: items[0].titulo || "Proyecto" }), ...detalleProyecto(items[0], verCalle, vecinos));
        return caja;
      }
      caja.append(nodo("strong", { text: `${items.length} proyectos en este punto` }));
      const origen = [...new Set(items.map((p) => p.origen_ubicacion).filter(Boolean))];
      if (grupo.certeza !== "✔") {
        caja.append(nodo("div", { class: "mapa-popup-certeza",
          text: `${grupo.certeza} ${origen.length === 1 ? origen[0] : "Ubicación aproximada: no es la posición exacta de cada uno"}` }));
      }
      // Los reportes de vecinos se ven sin abrir cada proyecto: total arriba y «🗣 N» en cada línea.
      const nVecinos = (p) => vecinos?.porProyecto.get(llaveProyecto(p))?.length || 0;
      const totalVecinos = items.reduce((t, p) => t + nVecinos(p), 0);
      if (totalVecinos) {
        caja.append(nodo("div", { class: "mapa-popup-vecinos",
          text: `🗣 ${totalVecinos} ${totalVecinos === 1 ? "reporte" : "reportes"} de vecinos sobre estos proyectos · no verificados` }));
      }
      const lista = nodo("div", { class: "mapa-popup-grupo" });
      for (const p of items.slice(0, MAX_LISTA)) {
        const n = nVecinos(p);
        lista.append(nodo("details", {}, nodo("summary", { text: `${p.certeza} ${p.titulo || "Proyecto"}${n ? ` · 🗣 ${n}` : ""}` }),
          ...detalleProyecto(p, verCalle, vecinos)));
      }
      caja.append(lista);
      if (items.length > MAX_LISTA) {
        caja.append(nodo("div", { class: "mapa-popup-mas", text: `y ${items.length - MAX_LISTA} más (primero los con fiscalizaciones y sanciones)` }));
      }
      return caja;
    };
  }

  function tituloGrupo(grupo) {
    const n = grupo.items.length;
    return n > 1 ? `${grupo.certeza} ${n} proyectos` : `${grupo.certeza} ${grupo.items[0].titulo || "Proyecto"}`;
  }

  // ---------- piezas de la tarjeta ----------
  function leyenda(puntos) {
    const usados = [...new Set(puntos.map((p) => p.certeza))].sort((a, b) => certeza(a).orden - certeza(b).orden);
    if (!usados.length) return null;
    const l = nodo("div", { class: "mapa-leyenda", "aria-label": "Certeza de cada proyecto" });
    for (const c of usados) {
      const n = puntos.filter((p) => p.certeza === c).length;
      const punto = nodo("span", { class: "mapa-leyenda-punto", "aria-hidden": "true" });
      punto.style.background = certeza(c).color;
      l.append(nodo("span", {}, punto, `${c} ${certeza(c).texto} (${n})`));
    }
    return l;
  }

  function enlaceGoogleMaps(p) {
    const q = new URLSearchParams({ api: "1", map_action: "pano", viewpoint: `${p.lat},${p.lon}` });
    return nodo("a", { href: `https://www.google.com/maps/@?${q}`, target: "_blank", rel: "noopener", text: "Ver la calle en Google Maps ↗" });
  }

  function fotoCalle(p, cfg) {
    const pie = nodo("div", { class: "mapa-calle-pie" }, enlaceGoogleMaps(p));
    const fig = nodo("figure", { class: "mapa-calle" });
    if (cfg.streetview) {
      const img = nodo("img", {
        src: `/api/mapa/streetview?lat=${encodeURIComponent(p.lat)}&lon=${encodeURIComponent(p.lon)}`,
        alt: `Foto de la calle: ${p.etiqueta || "punto consultado"} (Google Street View)`, loading: "lazy",
        width: "640", height: "320",
      });
      img.onerror = () => img.remove(); // 404 = no hay foto en ese punto: queda solo el enlace
      fig.append(img);
    }
    fig.append(pie);
    return fig;
  }

  function metros(a, b) {
    const r = Math.PI / 180;
    const h = Math.sin((b.lat - a.lat) * r / 2) ** 2
      + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin((b.lon - a.lon) * r / 2) ** 2;
    return 2 * 6371000 * Math.asin(Math.sqrt(h));
  }

  // Cuántos proyectos hay a menos de RADIO_M del punto. Solo cuentan los ✔: un ≈ está en el centro de la
  // comuna y su distancia a la dirección no significa nada.
  function cercanos(p, puntos) {
    if (!puntos.length) return null;
    const oficiales = puntos.filter((x) => x.certeza === "✔")
      .map((x) => ({ x, d: metros(p, x) })).filter((o) => o.d <= RADIO_M).sort((a, b) => a.d - b.d);
    const aproximados = puntos.filter((x) => x.certeza !== "✔").length;
    const caja = nodo("div", { class: "mapa-cercanos", role: "status" });
    caja.append(nodo("strong", { text: oficiales.length
      ? `A menos de ${RADIO_M} m: ${oficiales.length} ${oficiales.length === 1 ? "proyecto" : "proyectos"} con ubicación oficial (✔)`
      : `No hay proyectos con ubicación oficial (✔) a menos de ${RADIO_M} m` }));
    if (oficiales.length) {
      const ul = nodo("ul", { class: "mapa-popup-lista" });
      for (const { x, d } of oficiales.slice(0, 5)) ul.append(nodo("li", { text: `${x.titulo || "Proyecto"} · ${Math.round(d)} m` }));
      if (oficiales.length > 5) ul.append(nodo("li", { text: `y ${oficiales.length - 5} más en el mapa` }));
      caja.append(ul);
    }
    if (aproximados) {
      caja.append(nodo("div", { class: "mapa-popup-certeza",
        text: aproximados === 1
          ? "Otro proyecto tiene ubicación aproximada (≈) y no se cuenta por distancia."
          : `Otros ${aproximados} tienen ubicación aproximada (≈) y no se cuentan por distancia.` }));
    }
    return caja;
  }

  // ---------- Capa Calle (#81): reportes de vecinos, por voz, anonimizados y NO verificados ----------
  const GRAVEDAD_REPORTE = { alta: 2, media: 1, baja: 0 };
  const gravedadReporte = (g) => (g in GRAVEDAD_REPORTE ? g : "baja");
  const AVISO_REPORTES = "Reporte ciudadano, no verificado";

  // La Capa Calle guarda el proyecto como «seia:891» o «sma:15996»; el mapa trae id + tipo.
  function llaveProyecto(p) {
    const id = String(p.id ?? "");
    if (!id) return "";
    return id.includes(":") ? id : `${p.tipo === "unidad_sma" ? "sma" : "seia"}:${id}`;
  }

  async function cargarReportes(consulta) {
    try {
      const r = await fetch(`/api/reportes?${new URLSearchParams(consulta)}`);
      if (!r.ok) return [];
      const d = await r.json();
      return (d.reportes || []).filter((x) => Number.isFinite(x.lat) && Number.isFinite(x.lon));
    } catch { return []; } // sin reportes no hay capa: el mapa sigue igual
  }

  // Los reportes se guardan redondeados (~100 m en ciudad, ~500 m en industria y mar): varios caen en el mismo punto y se agrupan en un globo.
  function agruparReportes(reportes) {
    const grupos = new Map();
    for (const r of reportes) {
      const k = `${r.lat.toFixed(4)},${r.lon.toFixed(4)}`;
      if (!grupos.has(k)) grupos.set(k, { lat: r.lat, lon: r.lon, items: [] });
      grupos.get(k).items.push(r);
    }
    for (const g of grupos.values()) {
      g.items.sort((a, b) => GRAVEDAD_REPORTE[gravedadReporte(b.gravedad)] - GRAVEDAD_REPORTE[gravedadReporte(a.gravedad)]
        || String(b.fecha || "").localeCompare(String(a.fecha || "")));
      g.gravedad = gravedadReporte(g.items[0].gravedad); // la más alta del grupo
    }
    return [...grupos.values()];
  }

  // Clase de una lista fija y texto que es un número o un ícono: nada del reporte llega al HTML del marcador.
  const marcaReporte = (g) => ({ clase: `gravedad-${g.gravedad}`, texto: g.items.length > 1 ? String(Number(g.items.length)) : "🗣" });
  const tituloReporte = (g) => (g.items.length > 1
    ? `${g.items.length} reportes de vecinos (no verificados)`
    : `Reporte de vecinos: ${g.items[0].tema_etiqueta || "sin tema"} (no verificado)`);

  function fechaCorta(iso) {
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? "" : d.toLocaleDateString("es-CL", { day: "numeric", month: "short", year: "numeric" });
  }

  function detalleReporte(r) {
    const partes = [nodo("div", { class: "mapa-popup-certeza",
      text: [`Gravedad ${gravedadReporte(r.gravedad)}`, fechaCorta(r.fecha)].filter(Boolean).join(" · ") })];
    if (r.proyecto?.nombre) {
      const d = Number.isFinite(r.proyecto.distancia_m) ? ` (a unos ${r.proyecto.distancia_m} m)` : "";
      partes.push(nodo("div", { text: `Cerca de ${r.proyecto.nombre}${d}` }));
    }
    if (r.texto) partes.push(nodo("div", { class: "mapa-reporte-texto", text: `«${corto(r.texto, 180)}»` }));
    return partes;
  }

  function popupReportes(g) {
    return () => {
      const caja = nodo("div", { class: "mapa-popup" });
      const items = g.items;
      if (items.length === 1) {
        caja.append(nodo("strong", { text: items[0].tema_etiqueta || "Reporte de vecinos" }), ...detalleReporte(items[0]));
      } else {
        caja.append(nodo("strong", { text: `${items.length} reportes de vecinos aquí` }));
        const lista = nodo("div", { class: "mapa-popup-grupo" });
        for (const r of items.slice(0, MAX_LISTA)) {
          lista.append(nodo("details", {}, nodo("summary", { text: `${r.tema_etiqueta || "Reporte"} · ${gravedadReporte(r.gravedad)}` }),
            ...detalleReporte(r)));
        }
        caja.append(lista);
        if (items.length > MAX_LISTA) caja.append(nodo("div", { class: "mapa-popup-mas", text: `y ${items.length - MAX_LISTA} más` }));
      }
      const demo = items.some((r) => r.ejemplo) ? " · de demostración" : "";
      const metros = Math.max(...items.map((r) => r.precision_m || 100));
      caja.append(nodo("div", { class: "mapa-reporte-aviso", text: `${AVISO_REPORTES}${demo}. Ubicación aproximada (unos ${metros} m).` }));
      return caja;
    };
  }

  // «14 vecinos reportan: olor (6), polvo (4)…» en la ficha de un proyecto.
  function contadorVecinos(p, vecinos) {
    const rs = vecinos?.porProyecto.get(llaveProyecto(p));
    if (!rs?.length) return null;
    const temas = new Map();
    for (const r of rs) temas.set(r.tema_etiqueta || "Otro", (temas.get(r.tema_etiqueta || "Otro") || 0) + 1);
    const top = [...temas].sort((a, b) => b[1] - a[1]).slice(0, 3).map(([t, n]) => `${t.toLowerCase()} (${n})`).join(", ");
    return nodo("div", { class: "mapa-popup-vecinos" },
      nodo("strong", { text: `🗣 ${rs.length} ${rs.length === 1 ? "vecino reporta" : "vecinos reportan"}` }), `: ${top}`,
      nodo("div", { class: "mapa-reporte-aviso", text: `${AVISO_REPORTES}.` }));
  }

  function interruptorReportes(n, demo, alCambiar) {
    const casilla = nodo("input", { type: "checkbox", checked: "" });
    casilla.addEventListener("change", () => alCambiar(casilla.checked));
    const icono = nodo("span", { class: "mapa-reporte gravedad-media mapa-reporte-mini", "aria-hidden": "true" }, nodo("span", { text: "🗣" }));
    return nodo("label", { class: "mapa-capa-reportes" }, casilla, icono,
      `Reportes de vecinos (${n}) · no verificados${demo ? " · de demostración" : ""}`);
  }

  function buscador(alElegir) {
    const entrada = nodo("input", { type: "search", class: "mapa-buscar-texto", placeholder: "Busca otra dirección en Chile",
      "aria-label": "Buscar una dirección", maxlength: "200", autocomplete: "street-address" });
    const estado = nodo("div", { class: "mapa-buscar-estado", role: "status" });
    const form = nodo("form", { class: "mapa-buscar" }, entrada, nodo("button", { type: "submit", text: "Buscar" }));
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const q = entrada.value.trim();
      if (!q) return;
      estado.textContent = "Buscando…";
      try {
        const r = await fetch(`/api/mapa/buscar?q=${encodeURIComponent(q)}`);
        const d = await r.json();
        if (!r.ok) throw new Error(d.error || "error");
        const l = d.lugares?.[0];
        if (!l) { estado.textContent = "No encontramos esa dirección en Chile."; return; }
        const nota = d.ejemplo ? " · búsqueda de ejemplo" : d.fuente === "osm" ? ` · datos ${d.atribucion || "© OpenStreetMap"}` : "";
        estado.textContent = `${l.direccion}${nota}`;
        alElegir({ lat: l.lat, lon: l.lon, etiqueta: l.direccion });
      } catch (err) {
        estado.textContent = err.message && err.message !== "error" ? err.message : "No pudimos buscar ahora.";
      }
    });
    return nodo("div", {}, form, estado);
  }

  // ---------- punto de entrada ----------
  // ---------- capa Cielo (#39): Sentinel-2 antes y después, desde la caché del repo (funciona sin red) ----------
  // Solo miniaturas servidas por nosotros: /api/cielo/<lugar>/antes.png o despues.png.
  const urlCielo = (s) => (typeof s === "string" && /^\/api\/cielo\/[a-z0-9-]+\/(antes|despues)\.png$/.test(s) ? s : null);
  const limitesValidos = (l) => Array.isArray(l) && l.length === 2 && l.flat().length === 4 && l.flat().every(Number.isFinite);

  // Plegado por defecto: es inferencia satelital, indicativa, y va aparte de los datos oficiales.
  // Con `adaptador` (el mapa cargó), cada imagen se puede superponer en el mapa; sin red, quedan las miniaturas.
  function panelCielo(c, adaptador) {
    if (!c || !urlCielo(c.antes?.url) || !urlCielo(c.despues?.url)) return null;
    const panel = nodo("details", { class: "cielo" });
    panel.append(nodo("summary", {},
      nodo("span", { class: "cielo-titulo", text: `🛰️ ${c.titulo || "Satélite antes y después"}` }),
      nodo("span", { class: "cielo-etiqueta", text: "Inferencia satelital, indicativa" })));
    const figura = (m, nombre) => nodo("figure", {},
      nodo("img", { src: urlCielo(c[m].url), alt: `Imagen satelital ${nombre.toLowerCase()}, ${c[m].fecha || "sin fecha"}`, loading: "lazy" }),
      nodo("figcaption", { text: `${nombre} · ${c[m].fecha || "sin fecha"}` }));
    panel.append(nodo("div", { class: "cielo-par" }, figura("antes", "Antes"), figura("despues", "Después")));
    if (c.lectura) panel.append(nodo("p", { class: "cielo-lectura", text: c.lectura }));
    const sitio = [c.proyecto, c.certeza_poligono === "≈" ? "área aproximada (≈)" : c.certeza_poligono === "✔" ? "polígono oficial (✔)" : ""]
      .filter(Boolean).join(" · ");
    if (sitio) panel.append(nodo("p", { class: "cielo-nota", text: sitio, title: c.origen_poligono || "" }));
    if (adaptador?.imagen && limitesValidos(c.limites)) {
      const capas = { antes: adaptador.imagen(urlCielo(c.antes.url), c.limites), despues: adaptador.imagen(urlCielo(c.despues.url), c.limites) };
      const botones = nodo("div", { class: "cielo-botones", role: "group", "aria-label": "Imagen satelital en el mapa" });
      const opciones = [["antes", "Antes en el mapa"], ["despues", "Después en el mapa"], ["", "Quitar del mapa"]];
      const elegirCapa = (cual) => {
        Object.entries(capas).forEach(([k, capa]) => (k === cual ? capa.mostrar() : capa.ocultar()));
        botones.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.capa === cual && cual !== "")));
      };
      for (const [cual, texto] of opciones) {
        const b = nodo("button", { type: "button", text: texto, "aria-pressed": "false" });
        b.dataset.capa = cual;
        b.addEventListener("click", () => elegirCapa(cual));
        botones.append(b);
      }
      panel.append(botones);
    }
    if (c.atribucion) panel.append(nodo("p", { class: "cielo-atribucion", text: c.atribucion }));
    return panel;
  }

  // Recibe la tarjeta (ya creada por app.js) y el campo `mapa` de la respuesta:
  //   {lat?, lon?, etiqueta?, lente?: "mejillones", puntos?: [Feature GeoJSON | {lat, lon, titulo|nombre, certeza, …}],
  //    cielo?: {lectura, antes: {fecha, url}, despues: {fecha, url}, limites, atribucion, …}}
  // Con `lente`, suma los proyectos de data/lentes/<lente>/proyectos.geojson. Sin lat/lon, centra en la lente.
  // opciones.central: es el mapa grande del panel (#72). La rueda hace zoom y, si no hay qué mostrar, el panel
  // queda con un aviso en vez de desaparecer. `tarjeta.destruirMapa()` lo suelta antes de redibujar.
  async function dibujar(tarjeta, mapa, opciones = {}) {
    const central = Boolean(opciones.central);
    const caja = nodo("div", { class: "mapa", role: "region", "aria-label": `Mapa: ${mapa.etiqueta || "ubicación consultada"}` });
    const zonaLeyenda = nodo("div");
    const zonaCielo = nodo("div");
    const zonaFoto = nodo("div");
    const pintarCielo = (adaptador) => zonaCielo.replaceChildren(panelCielo(mapa.cielo, adaptador) || "");
    const hayPunto = Number.isFinite(mapa.lat) && Number.isFinite(mapa.lon);
    let adaptador;
    let cfgActual = { proveedor: "osm" };
    let puntos = [];
    const vecinos = { porProyecto: new Map() }; // reportes por proyecto, para el contador de cada ficha
    const elegir = (p) => {
      adaptador?.marcarPrincipal(p);
      zonaFoto.replaceChildren(cercanos(p, puntos) || "", fotoCalle(p, cfgActual));
    };
    const verCalle = (p) => {
      zonaFoto.replaceChildren(fotoCalle({ ...p, etiqueta: p.titulo }, cfgActual));
      zonaFoto.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
    };
    tarjeta.append(caja, zonaLeyenda, zonaCielo, buscador(elegir), zonaFoto);
    pintarCielo(null); // las miniaturas no dependen del mapa: se ven aunque no haya red

    const [cfg, geoLente] = await Promise.all([config(), mapa.lente ? cargarLente(mapa.lente) : null]);
    cfgActual = cfg;
    const lente = cfg.lentes?.[mapa.lente];
    const centro = hayPunto ? { lat: mapa.lat, lon: mapa.lon, zoom: 16 } : lente;
    if (!centro) { // ni punto ni lente conocida: no hay qué mostrar
      if (central) caja.append(nodo("div", { class: "mapa-falla", text: "Ese lugar todavía no tiene mapa." }));
      else tarjeta.remove();
      return;
    }
    puntos = [...aPuntos(mapa.puntos), ...aPuntos(geoLente)];
    const grupos = agrupar(puntos);
    zonaLeyenda.replaceChildren(leyenda(puntos) || "");

    // Leaflet y Google necesitan el contenedor ya en el DOM.
    await new Promise(requestAnimationFrame);
    try {
      if (cfg.proveedor === "google" && cfg.clave) {
        // Sin internet (o con la llave rechazada) Google no carga: entonces se usa Leaflet, que viene en el repo (#72).
        try {
          await cargarGoogle(cfg.clave);
          adaptador = mapaGoogle(caja, centro, cfg.map_id, central);
          tarjeta.dataset.proveedor = "google";
        } catch { adaptador = null; }
      }
      if (!adaptador) {
        if (!window.L) throw new Error("sin Leaflet");
        adaptador = mapaLeaflet(caja, centro, central);
        tarjeta.dataset.proveedor = "osm";
        // Se puede destruir desde ya: mientras espera el mapa base, otra respuesta puede reemplazar el panel.
        tarjeta.destruirMapa = () => adaptador?.destruir?.();
        const geoBase = mapa.lente ? await cargarBase(mapa.lente) : null;
        if (!tarjeta.isConnected) { adaptador.destruir?.(); return; } // el panel ya muestra otro mapa
        if (geoBase) adaptador.dibujarBase(geoBase);
      }
      tarjeta.destruirMapa = () => adaptador?.destruir?.();
      pintarCielo(adaptador);
    } catch {
      caja.append(nodo("div", { class: "mapa-falla", text: "No se pudo cargar el mapa (sin conexión)." }));
      if (hayPunto) zonaFoto.replaceChildren(fotoCalle(mapa, cfg));
      return;
    }
    if (hayPunto) elegir(mapa);
    grupos.forEach((g) => adaptador.agregarGrupo(g, tituloGrupo(g), popupGrupo(g, verCalle, vecinos)));
    // La vista inicial encuadra solo lo cercano a la dirección o al centro de la lente: un punto lejano (otra
    // comuna, una coordenada mal cargada) no aleja el mapa hasta el continente. Igual queda dibujado.
    adaptador.encuadrar([...(hayPunto ? [mapa] : []), ...grupos.filter((g) => metros(centro, g) <= RADIO_ENCUADRE_M)]);

    // Capa Calle (#81): reportes de vecinos de la lente (o cerca del punto), con su interruptor.
    const consulta = lente?.caso ? { lente: lente.caso }
      : hayPunto ? { lat: mapa.lat, lon: mapa.lon, radio_m: RADIO_ENCUADRE_M } : null;
    if (consulta && adaptador.agregarReportes) {
      const reportes = await cargarReportes(consulta);
      for (const r of reportes) {
        const k = r.proyecto?.id ? String(r.proyecto.id) : "";
        if (k) vecinos.porProyecto.set(k, [...(vecinos.porProyecto.get(k) || []), r]);
      }
      if (reportes.length) {
        adaptador.agregarReportes(agruparReportes(reportes), marcaReporte, tituloReporte, popupReportes);
        zonaLeyenda.append(interruptorReportes(reportes.length, reportes.some((r) => r.ejemplo),
          (visible) => adaptador.mostrarReportes(visible)));
      }
    }
  }

  window.ChileMapa = { dibujar, normalizar, agrupar, cercanos, config };
})();
