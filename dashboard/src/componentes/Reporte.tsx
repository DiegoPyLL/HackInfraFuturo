import { useEffect, useRef, useState } from "react";
import { anotarHallazgo, leer } from "../api";
import { frasesNarracion, type Condensado } from "../reporte";
import type { Cita, Hallazgo } from "../tipos";
import { Borrador } from "./comun";
import { Desplegable } from "./Recorrido";

/** «▶ Escuchar»: lee el reporte. Con `auto` empieza solo apenas aparece la respuesta final. */
function Escuchar({ c, auto, onSonando }: { c: Condensado; auto?: boolean; onSonando?: (sonando: boolean) => void }) {
  const [estado, setEstado] = useState<"listo" | "cargando" | "sonando" | "error">("listo");
  const [error, setError] = useState("");
  const audio = useRef<HTMLAudioElement | null>(null);
  const avisar = useRef(onSonando);
  avisar.current = onSonando;
  useEffect(() => () => { audio.current?.pause(); avisar.current?.(false); }, []);

  const tocar = async (automatico = false) => {
    if (estado === "sonando") { audio.current?.pause(); setEstado("listo"); avisar.current?.(false); return; }
    setEstado("cargando");
    try {
      const blob = await leer(frasesNarracion(c));
      const a = new Audio(URL.createObjectURL(blob));
      audio.current = a;
      a.onended = () => { setEstado("listo"); avisar.current?.(false); };
      avisar.current?.(true); // el micrófono se pausa antes de que suene
      await a.play();
      setEstado("sonando");
    } catch (e) {
      avisar.current?.(false);
      if (automatico) { setEstado("listo"); return; } // el navegador no dejó sonar solo: queda el botón
      setError((e as Error).message);
      setEstado("error");
    }
  };

  const yaSono = useRef(false);
  useEffect(() => {
    if (auto && !yaSono.current) { yaSono.current = true; void tocar(true); }
  }, [auto]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <>
      <button type="button" className="boton-escuchar" onClick={() => void tocar()} disabled={estado === "cargando"} aria-pressed={estado === "sonando"}>
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          {estado === "sonando"
            ? <path d="M8 6v12M16 6v12" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" />
            : <path d="M8 5.5v13l10.5-6.5z" fill="currentColor" />}
        </svg>
        {estado === "cargando" ? "Preparando…" : estado === "sonando" ? "Pausar" : "Escuchar"}
      </button>
      {estado === "error" && <p className="nota nota-error">{error}</p>}
    </>
  );
}

export function HallazgoTarjeta({ h }: { h: Hallazgo }) {
  const [abierto, setAbierto] = useState(false);
  const [guardado, setGuardado] = useState<"no" | "guardando" | "si" | string>(h.guardado ? "si" : "no");
  const guardar = async () => {
    setGuardado("guardando");
    try {
      const r = await anotarHallazgo({ tipo: h.tipo, descripcion: h.descripcion, guardar: true, lugar: h.lugar });
      setGuardado(r.guardado ? "si" : r.error_guardar ?? "No se pudo guardar.");
    } catch (e) {
      setGuardado((e as Error).message);
    }
  };
  return (
    <li className="hallazgo">
      <div className="hallazgo-cabeza">
        <span className="hallazgo-icono" aria-hidden>{h.icono}</span>
        <span>
          <strong>{h.etiqueta}</strong>
          <small className="sello sello-neutro">declaración tuya · no verificada</small>
        </span>
      </div>
      <p className="hallazgo-texto">«{h.descripcion}»</p>
      <p className="hallazgo-accion">{h.accion.titulo} · <span>{h.accion.destinatario}</span></p>
      <div className="hallazgo-botones">
        <button type="button" className="boton-secundario" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
          {abierto ? "Ocultar borrador" : "Ver borrador"}
        </button>
        {guardado === "si" ? <span className="nota">✓ Guardado anónimo en el mapa de vecinos</span>
          : guardado === "no" ? (
            <button type="button" className="enlace" onClick={guardar}>Guardar anónimo en el mapa de vecinos</button>
          ) : guardado === "guardando" ? <span className="nota">Guardando…</span>
          : <span className="nota nota-error">{guardado}</span>}
      </div>
      <Desplegable abierto={abierto}><Borrador texto={h.accion.borrador} url={h.accion.url || undefined} /></Desplegable>
    </li>
  );
}

/** La fuente de un dato, en una pastilla: ✔ si es oficial, «no oficial» si viene de la web o la prensa. */
function Fuente({ cita }: { cita: Cita }) {
  return (
    <a className={cita.oficial ? "reporte-fuente" : "reporte-fuente reporte-fuente-prensa"} href={cita.url || undefined}
       target="_blank" rel="noreferrer" title={`«${cita.texto_citado}»`}>
      {cita.oficial ? "✔" : "no oficial ·"} {cita.titulo.length > 38 ? `${cita.titulo.slice(0, 36)}…` : cita.titulo}
    </a>
  );
}

interface Props {
  c: Condensado;
  puedeLeer: boolean;
  /** La respuesta final suena sola (cuando AnIA no la está diciendo ya con su voz). */
  autoplay?: boolean;
  /** Avisa cuándo suena, para pausar el micrófono mientras tanto. */
  onSonando?: (sonando: boolean) => void;
  detalle: boolean;
  onDetalle: () => void;
}

/** «Tu reporte»: lo esencial en un minuto. El resto queda tras «Ver todo el detalle». */
export function Reporte({ c, puedeLeer, autoplay, onSonando, detalle, onDetalle }: Props) {
  const [borrador, setBorrador] = useState(false);
  return (
    <section className="reporte" aria-labelledby="titulo-reporte">
      <header className="reporte-cabeza">
        <p className="antetitulo" id="titulo-reporte">Tu reporte{c.lugar ? ` · ${c.lugar}` : ""}</p>
        {puedeLeer && (c.respuesta || c.cifras.length > 0) && <Escuchar c={c} auto={autoplay} onSonando={onSonando} />}
      </header>

      {c.pregunta && (
        <div className="reporte-pregunta">
          <p className="antetitulo">Tu pregunta</p>
          <p className="reporte-pregunta-texto">«{c.pregunta}»</p>
        </div>
      )}

      <div className="reporte-respuesta">
        <p className="antetitulo">Respuesta</p>
        {c.respuesta
          ? <p className="reporte-frase">{c.respuesta}{c.respuestaCitas[0] && <> <Fuente cita={c.respuestaCitas[0]} /></>}</p>
          : <p className="nota">No tenemos una respuesta redactada para esta pregunta. Estos son los resultados de las fuentes oficiales.</p>}
      </div>

      {(c.cifras.length > 0 || c.puntos.length > 0) && <p className="antetitulo reporte-resultados">Lo que encontramos</p>}

      {c.cifras.length > 0 && (
        <ul className="cifras">
          {c.cifras.map((x) => (
            <li key={x.etiqueta} className="cifra"><strong>{x.valor}</strong><span>{x.etiqueta}</span></li>
          ))}
        </ul>
      )}
      {c.fuenteCifras && <p className="nota reporte-fuente-cifras">{c.fuenteCifras}</p>}

      {c.puntos.length > 0 && (
        <ul className="reporte-puntos">
          {c.puntos.map((p) => {
            const cita = p.citas[0];
            return (
              <li key={p.texto}>
                {p.texto}{cita && <> <Fuente cita={cita} /></>}
              </li>
            );
          })}
        </ul>
      )}

      {c.hallazgos.length > 0 && (
        <div className="reporte-bloque">
          <p className="antetitulo">Lo que declaraste</p>
          <ul className="hallazgos">{c.hallazgos.map((h, i) => <HallazgoTarjeta key={`${h.tipo}-${i}`} h={h} />)}</ul>
        </div>
      )}

      {c.accion && (
        <div className="reporte-bloque reporte-accion">
          <p className="antetitulo">Lo que puedes hacer</p>
          <p><strong>{c.accion.titulo}</strong> · {c.accion.destinatario}</p>
          {c.accion.borrador && (
            <>
              <button type="button" className="boton-secundario" aria-expanded={borrador} onClick={() => setBorrador(!borrador)}>
                {borrador ? "Ocultar borrador" : "Ver borrador"}
              </button>
              <Desplegable abierto={borrador}><Borrador texto={c.accion.borrador} url={c.accion.url || undefined} /></Desplegable>
            </>
          )}
        </div>
      )}

      {c.noSabemos.length > 0 && (
        <p className="nota reporte-no-sabemos">
          <strong>No sabemos:</strong> {c.noSabemos[0]}{c.noSabemos.length > 1 ? ` (y ${c.noSabemos.length - 1} más en el detalle)` : ""}
        </p>
      )}

      <button type="button" className="boton-detalle" aria-expanded={detalle} onClick={onDetalle}>
        {detalle ? "Ocultar el detalle" : "Ver todo el detalle"}
        <svg className="pliegue-flecha" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
    </section>
  );
}
