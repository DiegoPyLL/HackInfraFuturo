// Chile Claro · mapa de la respuesta (issue #43). Sin frameworks ni build.
// Usa Google Maps si el servidor entrega una llave de navegador; si no, Leaflet + OpenStreetMap.
// Dibuja: el punto consultado con un radio de 500 m, los proyectos cercanos coloreados por certeza
// (✔ ≈ ?), un buscador de direcciones y la foto de Street View del punto.
// Todo texto del servidor entra con textContent: nunca como HTML.

(() => {
  const RADIO_M = 500;
  const CERTEZA = {
    "✔": { color: "#0e7a6d", texto: "Dato oficial y vigente" },
    "≈": { color: "#b7791f", texto: "Aproximado" },
    "?": { color: "#6b778a", texto: "Sin dato público" },
  };
  const certeza = (c) => CERTEZA[c] || CERTEZA["?"];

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

  // ---------- configuración y carga de Google Maps (una sola vez por página) ----------
  let configuracion;
  function config() {
    configuracion ??= fetch("/api/mapa/config")
      .then((r) => (r.ok ? r.json() : { proveedor: "osm" }))
      .catch(() => ({ proveedor: "osm" }));
    return configuracion;
  }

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
  function mapaGoogle(caja, centro, mapId) {
    const g = window.google.maps;
    const m = new g.Map(caja, {
      center: { lat: centro.lat, lng: centro.lon }, zoom: 16, mapId: mapId || "DEMO_MAP_ID",
      gestureHandling: "cooperative", streetViewControl: true, mapTypeControl: true, fullscreenControl: true,
    });
    const info = new g.InfoWindow();
    const pin = (color, escala) => new g.marker.PinElement({
      background: color, borderColor: "#ffffff", glyphColor: "#ffffff", scale: escala,
    }).element;
    let principal, radio;
    return {
      marcarPrincipal(p) {
        if (principal) principal.map = null;
        radio?.setMap(null);
        principal = new g.marker.AdvancedMarkerElement({
          map: m, position: { lat: p.lat, lng: p.lon }, title: p.etiqueta || "Punto consultado",
          content: pin("#0a5c52", 1.2),
        });
        radio = new g.Circle({
          map: m, center: { lat: p.lat, lng: p.lon }, radius: RADIO_M,
          strokeColor: "#0e7a6d", strokeWeight: 1, fillColor: "#0e7a6d", fillOpacity: 0.06, clickable: false,
        });
        m.panTo({ lat: p.lat, lng: p.lon });
      },
      agregarProyecto(p, contenido) {
        const mk = new g.marker.AdvancedMarkerElement({
          map: m, position: { lat: p.lat, lng: p.lon }, title: `${p.certeza || "?"} ${p.titulo || "Proyecto"}`,
          content: pin(certeza(p.certeza).color, 0.9), gmpClickable: true,
        });
        mk.addListener("click", () => { info.setContent(contenido()); info.open({ map: m, anchor: mk }); });
      },
      encuadrar(puntos) {
        if (puntos.length < 2) return;
        const b = new g.LatLngBounds();
        puntos.forEach((p) => b.extend({ lat: p.lat, lng: p.lon }));
        m.fitBounds(b, 40);
      },
    };
  }

  function mapaLeaflet(caja, centro) {
    const L = window.L;
    const m = L.map(caja, { scrollWheelZoom: false }).setView([centro.lat, centro.lon], 16);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap" }).addTo(m);
    let capa;
    return {
      marcarPrincipal(p) {
        capa?.remove();
        capa = L.layerGroup().addTo(m);
        const marca = L.circleMarker([p.lat, p.lon], { radius: 9, color: "#0a5c52", fillColor: "#0e7a6d", fillOpacity: .9 }).addTo(capa);
        if (p.etiqueta) marca.bindTooltip(p.etiqueta, { permanent: true, direction: "top", offset: [0, -8] });
        L.circle([p.lat, p.lon], { radius: RADIO_M, color: "#0e7a6d", weight: 1, fillOpacity: .06 }).addTo(capa);
        m.panTo([p.lat, p.lon]);
      },
      agregarProyecto(p, contenido) {
        const c = certeza(p.certeza).color;
        L.circleMarker([p.lat, p.lon], { radius: 7, color: "#fff", weight: 2, fillColor: c, fillOpacity: 1 })
          .bindPopup(() => contenido()).addTo(m);
      },
      encuadrar(puntos) {
        if (puntos.length >= 2) m.fitBounds(puntos.map((p) => [p.lat, p.lon]), { padding: [30, 30] });
      },
    };
  }

  // ---------- piezas de la tarjeta ----------
  function popupProyecto(p) {
    return () => nodo("div", { class: "mapa-popup" },
      nodo("strong", { text: p.titulo || "Proyecto" }),
      nodo("div", { class: "mapa-popup-certeza", text: `${p.certeza || "?"} ${certeza(p.certeza).texto}` }),
      p.detalle ? nodo("div", { text: p.detalle }) : null);
  }

  function leyenda(puntos) {
    const usados = [...new Set(puntos.map((p) => (CERTEZA[p.certeza] ? p.certeza : "?")))];
    if (!usados.length) return null;
    const l = nodo("div", { class: "mapa-leyenda", "aria-label": "Certeza de cada proyecto" });
    for (const c of usados) {
      const punto = nodo("span", { class: "mapa-leyenda-punto", "aria-hidden": "true" });
      punto.style.background = certeza(c).color;
      l.append(nodo("span", {}, punto, `${c} ${certeza(c).texto}`));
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
        estado.textContent = `${l.direccion}${d.ejemplo ? " · búsqueda de ejemplo" : ""}`;
        alElegir({ lat: l.lat, lon: l.lon, etiqueta: l.direccion });
      } catch (err) {
        estado.textContent = err.message && err.message !== "error" ? err.message : "No pudimos buscar ahora.";
      }
    });
    return nodo("div", {}, form, estado);
  }

  // ---------- punto de entrada ----------
  // Recibe la tarjeta (ya creada por app.js) y el campo `mapa` de la respuesta:
  // {lat, lon, etiqueta, puntos?: [{lat, lon, titulo, certeza: "✔"|"≈"|"?", detalle}]}
  async function dibujar(tarjeta, mapa) {
    const caja = nodo("div", { class: "mapa", role: "region", "aria-label": `Mapa: ${mapa.etiqueta || "ubicación consultada"}` });
    const puntos = (mapa.puntos || []).filter((p) => typeof p.lat === "number" && typeof p.lon === "number");
    const zonaFoto = nodo("div");
    let adaptador;
    let cfgActual = { proveedor: "osm" };
    const elegir = (p) => {
      adaptador?.marcarPrincipal(p);
      zonaFoto.replaceChildren(fotoCalle(p, cfgActual));
    };
    tarjeta.append(caja, leyenda(puntos) || "", buscador(elegir), zonaFoto);

    cfgActual = await config();
    // Leaflet y Google necesitan el contenedor ya en el DOM.
    await new Promise(requestAnimationFrame);
    try {
      if (cfgActual.proveedor === "google" && cfgActual.clave) {
        await cargarGoogle(cfgActual.clave);
        adaptador = mapaGoogle(caja, mapa, cfgActual.map_id);
        tarjeta.dataset.proveedor = "google";
      } else {
        if (!window.L) throw new Error("sin Leaflet");
        adaptador = mapaLeaflet(caja, mapa);
        tarjeta.dataset.proveedor = "osm";
      }
    } catch {
      caja.append(nodo("div", { class: "mapa-falla", text: "No se pudo cargar el mapa (sin conexión)." }));
      zonaFoto.replaceChildren(fotoCalle(mapa, cfgActual));
      return;
    }
    elegir(mapa);
    puntos.forEach((p) => adaptador.agregarProyecto(p, popupProyecto(p)));
    adaptador.encuadrar([mapa, ...puntos]);
  }

  window.ChileMapa = { dibujar };
})();
