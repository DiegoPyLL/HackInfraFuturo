/* Voz del secretario de «Investiga tu caso» (#9). Lo inserta modulos/investigar.py.
 *
 * - Cada frase llega como un elemento .fc-secretario-linea con su texto (data-fc-texto) y, si hay voz natural, su
 *   audio de ElevenLabs (data-fc-src). Se reproducen en orden y de a una: nunca dos voces a la vez.
 * - Sin audio (se eligió la voz del navegador, o ElevenLabs no respondió), la frase se lee con la voz del navegador
 *   (speechSynthesis, es-CL): si la voz natural falla en plena demo, el secretario no se queda mudo.
 * - «Silenciar al secretario» corta lo que suena y lo que venga. Volver a pulsarlo lo reactiva desde la próxima frase.
 * - Nunca empieza sola: las frases solo existen después de que la persona pulsó «Investigar».
 * - Cada frase suena una sola vez aunque Streamlit vuelva a dibujar la página. Sin red propia ni localStorage.
 */
(function () {
  "use strict";
  if (window.__fcSecretario) { window.__fcSecretario.revisar(); return; }

  var VOZ = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
  var s = { cola: [], sonando: false, silencio: false, vistos: {}, audio: null };

  function vozEspanol() {
    var voces = (VOZ && window.speechSynthesis.getVoices()) || [];
    var lang = function (v) { return (v.lang || "").toLowerCase().replace("_", "-"); };
    return voces.filter(function (v) { return lang(v) === "es-cl"; })[0] ||
           voces.filter(function (v) { return lang(v).indexOf("es") === 0; })[0] || null;
  }

  function pintar() {
    document.querySelectorAll("[data-fc-accion='silenciar-secretario']").forEach(function (b) {
      b.setAttribute("aria-pressed", s.silencio ? "true" : "false");
      var t = b.querySelector("span");
      var texto = s.silencio ? "Activar la voz del secretario" : "Silenciar al secretario";
      if (t && t.textContent !== texto) t.textContent = texto;
    });
    document.querySelectorAll(".fc-secretario").forEach(function (g) {
      var estado = s.silencio ? "silencio" : (s.sonando ? "hablando" : "esperando");
      if (g.getAttribute("data-estado") !== estado) g.setAttribute("data-estado", estado);
    });
  }

  function terminar() { s.sonando = false; s.audio = null; siguiente(); }

  function siguiente() {
    if (s.sonando || s.silencio || !s.cola.length) { pintar(); return; }
    var item = s.cola.shift();
    if (window.__fcVoz && window.__fcVoz.detener) window.__fcVoz.detener();   // corta «Escuchar respuesta»
    if (item.src) {
      var a = new Audio(item.src);
      s.audio = a; s.sonando = true; pintar();
      a.onended = terminar; a.onerror = terminar;
      var p = a.play();
      if (p && p.catch) p.catch(function () { terminar(); });
    } else if (VOZ && item.texto) {
      var u = new SpeechSynthesisUtterance(item.texto);
      var v = vozEspanol();
      if (v) { u.voice = v; u.lang = v.lang; } else { u.lang = "es-CL"; }
      s.sonando = true; pintar();
      u.onend = terminar; u.onerror = terminar;
      window.speechSynthesis.speak(u);
    } else {
      siguiente();
    }
  }

  function revisar() {
    document.querySelectorAll(".fc-secretario-linea").forEach(function (el) {
      var id = el.getAttribute("data-fc-id");
      if (!id || s.vistos[id]) return;
      s.vistos[id] = true;
      if (s.silencio) return;
      s.cola.push({ src: el.getAttribute("data-fc-src") || "", texto: el.getAttribute("data-fc-texto") || "",
                    modo: el.getAttribute("data-fc-modo") || "" });
    });
    siguiente();
  }

  function silenciar() {
    s.silencio = !s.silencio;
    if (s.silencio) {
      s.cola = [];
      if (s.audio) { try { s.audio.pause(); } catch (e) { /* nada */ } }
      if (VOZ) window.speechSynthesis.cancel();
      s.sonando = false; s.audio = null;
    }
    pintar();
  }

  document.addEventListener("click", function (ev) {
    var b = ev.target && ev.target.closest ? ev.target.closest("[data-fc-accion='silenciar-secretario']") : null;
    if (b) silenciar();
  });

  var pendiente = null;
  new MutationObserver(function () {
    if (pendiente) return;
    pendiente = setTimeout(function () { pendiente = null; revisar(); }, 40);
  }).observe(document.body, { childList: true, subtree: true });

  window.__fcSecretario = { revisar: revisar, silenciar: silenciar, estado: function () { return s; } };
  revisar();
})();
