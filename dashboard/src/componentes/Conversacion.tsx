import { useEffect, useRef, useState } from "react";
import type { Agente, Item } from "../agente";

function Burbuja({ it, onLugar }: { it: Item; onLugar?: (id: string) => void }) {
  if (it.tipo === "persona") return <li className="burbuja burbuja-persona">{it.texto}</li>;
  if (it.tipo === "agente") return <li className="burbuja burbuja-agente">{it.texto}</li>;
  if (it.tipo === "aviso") return <li className="hilo-aviso">{it.texto}</li>;
  if (it.tipo === "investigando") {
    const texto = <><span aria-hidden>🔎</span> Revisando fuentes oficiales{it.lugar ? ` de ${it.lugar}` : ""}…</>;
    return (
      <li className="hilo-fila">
        {onLugar ? <button type="button" className="hilo-evento" onClick={() => onLugar(it.inv)}>{texto}</button>
          : <span className="hilo-evento">{texto}</span>}
      </li>
    );
  }
  if (it.tipo === "listo") {
    const { inv } = it;
    return (
      <li className="hilo-fila">
        <button type="button" className={it.ok ? "hilo-listo" : "hilo-listo con-aviso"}
                onClick={inv && onLugar ? () => onLugar(inv) : undefined} disabled={!inv || !onLugar}>
          {it.ok ? "✓" : "⚠"} {it.texto}{inv && onLugar ? " · ver" : ""}
        </button>
      </li>
    );
  }
  const h = it.hallazgo;
  return (
    <li className="hilo-hallazgo">
      <span className="hilo-hallazgo-icono" aria-hidden>{h.icono}</span>
      <span>
        <strong>Anotado · {h.etiqueta}</strong>
        <small>Se acude a {h.accion.destinatario}</small>
      </span>
    </li>
  );
}

interface Props {
  agente: Agente;
  /** En el panel del mapa el hilo es más bajo y la caja más compacta. */
  compacta?: boolean;
  /** Si el agente no responde: investigar directo con lo que la persona escribió (el motor saca el lugar del texto). */
  onDirecto?: (texto: string) => void;
  /** Tocar «Revisando Temuco…» o «✓ Temuco listo» lleva el globo y el panel a ese lugar. */
  onLugar?: (id: string) => void;
}

/** La conversación con el agente de ElevenLabs: por texto, o por voz si la persona toca el micrófono. */
export function Conversacion({ agente, compacta, onDirecto, onLugar }: Props) {
  const [texto, setTexto] = useState("");
  const hilo = useRef<HTMLOListElement>(null);
  const { items, estado, voz, microfono, silenciado, narrando, pensando, hablando, callada, error } = agente;

  useEffect(() => {
    const el = hilo.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }, [items.length, pensando]);

  const enviar = (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!texto.trim()) return;
    agente.enviar(texto);
    setTexto("");
  };

  const ultimaPersona = [...items].reverse().find((x) => x.tipo === "persona")?.texto;
  const enVoz = voz && estado === "conectado";
  const estadoTexto = estado === "conectando" ? "Conectando con AnIA…"
    : estado === "error" ? (compacta ? "AnIA no respondió. Escribe de nuevo para reintentar." : `No pudimos hablar con AnIA: ${error}`)
    : enVoz ? (
      hablando ? (callada ? "AnIA se calló" : microfono && !silenciado ? "AnIA está hablando · puedes interrumpirla" : "AnIA está hablando")
      : narrando ? "Suena la respuesta · Esc la detiene"
      : !microfono ? "Micrófono apagado · AnIA sigue respondiendo con voz"
      : silenciado ? "Micrófono en pausa…" : "Te escucho. Habla cuando quieras.")
    : narrando ? "Suena la respuesta · escribe o pulsa Esc para detenerla" : "";
  // el botón: «Hablar» abre la voz; después solo enciende o apaga el micrófono (la voz de AnIA sigue)
  const boton = !voz ? { clase: "microfono", texto: "Hablar", etiqueta: "Hablar con AnIA", pulsado: false, tachado: false }
    : microfono ? { clase: silenciado ? "microfono activo en-pausa" : "microfono activo", texto: silenciado ? "En pausa" : "Micrófono",
                    etiqueta: "Apagar el micrófono", pulsado: true, tachado: false }
    : { clase: "microfono", texto: "Micrófono apagado", etiqueta: "Encender el micrófono", pulsado: false, tachado: true };

  return (
    <div className={compacta ? "conversacion conversacion-compacta" : "conversacion"}>
      {items.length > 0 && (
        <ol className="hilo" ref={hilo} aria-live="polite" aria-label="Conversación con el agente">
          {items.map((it) => <Burbuja key={it.id} it={it} onLugar={onLugar} />)}
          {pensando && <li className="burbuja burbuja-agente burbuja-pensando" aria-label="El agente está escribiendo"><span /><span /><span /></li>}
        </ol>
      )}

      {estado === "error" && onDirecto && ultimaPersona && (
        <button type="button" className="boton-secundario directo" onClick={() => onDirecto(ultimaPersona)}>
          Buscar sin el agente, con lo que escribiste
        </button>
      )}

      <form className="caja" onSubmit={enviar}>
        <label className="sr" htmlFor={compacta ? "mensaje-panel" : "mensaje"}>Tu mensaje</label>
        <textarea id={compacta ? "mensaje-panel" : "mensaje"} className="caja-texto" rows={compacta ? 1 : 2} maxLength={1000}
                  value={texto} autoFocus={!compacta}
                  placeholder={items.length ? "Escribe tu respuesta…" : "Cuéntale a AnIA qué está pasando con tu casa o tu barrio…"}
                  onChange={(e) => { setTexto(e.target.value); agente.escribiendo(); }}
                  onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) enviar(e); }} />
        <div className="caja-pie">
          <button type="button" className={boton.clase} onClick={agente.alternarMicrofono}
                  aria-pressed={boton.pulsado} aria-label={boton.etiqueta} data-mudo={agente.mudo ? "si" : "no"}>
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
              <rect x="9" y="3" width="6" height="11" rx="3" fill="none" stroke="currentColor" strokeWidth="1.8" />
              <path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
              {boton.tachado && <path d="M4 4l16 16" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />}
            </svg>
            <span>{boton.texto}</span>
          </button>
          {enVoz && hablando && !callada && (
            <button type="button" className="callar" onClick={() => agente.callar()} title="Callar a AnIA (Esc)">
              <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
                <rect x="6.5" y="6.5" width="11" height="11" rx="2" fill="currentColor" />
              </svg>
              <span>Callar</span>
            </button>
          )}
          {(estado === "conectado" || estado === "conectando") && (
            <button type="button" className="callar" onClick={() => agente.terminar()} title="Terminar la conversación con AnIA">
              <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
                <path d="M6 6l12 12M18 6L6 18" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
              </svg>
              <span>Terminar</span>
            </button>
          )}
          {estadoTexto && <span className={estado === "error" ? "caja-estado caja-estado-error" : "caja-estado"}>{estadoTexto}</span>}
          <button className="enviar" type="submit" disabled={!texto.trim()} aria-label="Enviar">
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
              <path d="M12 19V5M6 11l6-6 6 6" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        </div>
      </form>
    </div>
  );
}
