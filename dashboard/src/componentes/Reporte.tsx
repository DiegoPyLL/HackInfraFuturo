import { useState } from "react";
import { anotarHallazgo } from "../api";
import { frasesNarracion, type Condensado } from "../reporte";
import type { Cita, Frase, Hallazgo } from "../tipos";
import { tocar, useVoces } from "../voces";
import { Borrador, fechaCorta } from "./comun";
import { Desplegable } from "./Recorrido";
import { PedirMejora } from "./PedirMejora";
import { Valoracion } from "./Valoracion";

/** «▶ Escuchar»: lee en voz alta por el canal único de narración (voces.ts): si sonaba otra cosa, la corta. */
export function Escuchar({ clave, frases }: { clave: string; frases: Frase[] }) {
  const { sonando, cargando } = useVoces();
  const [error, setError] = useState("");
  const estado = cargando === clave ? "cargando" : sonando === clave ? "sonando" : "listo";
  const alTocar = async () => {
    setError("");
    try {
      await tocar({ clave, frases });
    } catch (e) {
      setError((e as Error).message);
    }
  };
  return (
    <>
      <button type="button" className="boton-escuchar" onClick={() => void alTocar()} aria-pressed={estado === "sonando"}>
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          {estado === "listo"
            ? <path d="M8 5.5v13l10.5-6.5z" fill="currentColor" />
            : <path d="M8 6v12M16 6v12" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" />}
        </svg>
        {estado === "cargando" ? "Preparando…" : estado === "sonando" ? "Pausar" : "Escuchar"}
      </button>
      {error && <p className="nota nota-error">{error}</p>}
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
export function Fuente({ cita }: { cita: Cita }) {
  return (
    <a className={cita.oficial ? "reporte-fuente" : "reporte-fuente reporte-fuente-prensa"} href={cita.url || undefined}
       target="_blank" rel="noreferrer" title={`«${cita.texto_citado}»`}>
      {cita.oficial ? "✔" : "no oficial ·"} {cita.titulo.length > 38 ? `${cita.titulo.slice(0, 36)}…` : cita.titulo}
    </a>
  );
}

interface Props {
  c: Condensado;
  /** Sin «Lo que puedes hacer» ni el botón del detalle (versión solo respuesta + contraste). */
  soloRespuesta?: boolean;
  /** Su id en la bitácora de consultas: con él, «¿Te sirvió?». */
  consulta?: string;
  /** Identifica la narración de este reporte (la investigación): la que suena sola usa la misma. */
  clave: string;
  puedeLeer: boolean;
  detalle: boolean;
  onDetalle: () => void;
}

/** «Tu reporte»: lo esencial en un minuto. El resto queda tras «Ver todo el detalle». La respuesta final suena sola
 *  desde App (una a la vez, por voces.ts); aquí queda el botón para volver a escucharla. */
export function Reporte({ c, clave, consulta, puedeLeer, detalle, onDetalle, soloRespuesta = false }: Props) {
  const [borrador, setBorrador] = useState(false);
  return (
    <section className="reporte" aria-labelledby="titulo-reporte">
      <header className="reporte-cabeza">
        <p className="antetitulo" id="titulo-reporte">Tu reporte{c.lugar ? ` · ${c.lugar}` : ""}</p>
        {puedeLeer && (c.respuesta || c.cifras.length > 0) && <Escuchar clave={clave} frases={frasesNarracion(c)} />}
      </header>

      {/* la pregunta ya está en la barra de arriba: aquí va en una línea, sin caja propia */}
      {c.pregunta && <p className="reporte-pregunta-linea" title={c.pregunta}><span className="sr">Tu pregunta: </span>«{c.pregunta}»</p>}

      <div className="reporte-respuesta">
        <p className="sr">Respuesta</p>
        {c.respuesta
          ? <p className="reporte-frase">{c.respuesta}{c.respuestaCitas[0] && <> <Fuente cita={c.respuestaCitas[0]} /></>}</p>
          : c.prensa
          ? <figure className="reporte-prensa">
              <figcaption className="antetitulo">Según la prensa · no es dato oficial</figcaption>
              <blockquote className="reporte-frase">«{c.prensa.frase}»</blockquote>
              <small><a href={c.prensa.url} target="_blank" rel="noreferrer">{c.prensa.medio}</a>
                {c.prensa.fecha ? ` · ${fechaCorta(c.prensa.fecha)}` : ""} · frase copiada tal cual de la noticia</small>
            </figure>
          : <p className="nota">No tenemos una respuesta redactada para esta pregunta. {c.noticias.length > 0
              ? "Esto es lo que dice la prensa y, más abajo, los resultados de las fuentes oficiales."
              : "Estos son los resultados de las fuentes oficiales."}</p>}
        {!c.respuesta && !c.prensa && c.pregunta && <PedirMejora pregunta={c.pregunta} lugar={c.lugar} consulta={consulta} />}
      </div>

      {c.noticias.length > 0 && (
        <div className="reporte-noticias">
          <p className="antetitulo">En la prensa · no es dato oficial</p>
          <ul>
            {c.noticias.map((x) => (
              <li key={x.url}>
                {x.texto}{" "}
                <small><a href={x.url} target="_blank" rel="noreferrer">{x.medio}</a>{x.fecha ? ` · ${fechaCorta(x.fecha)}` : ""}</small>
              </li>
            ))}
          </ul>
        </div>
      )}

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

      {c.accion && !soloRespuesta && (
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

      {consulta && <Valoracion key={consulta} consulta={consulta} pregunta={c.respuesta || c.prensa ? c.pregunta : ""} lugar={c.lugar} />}

      {!soloRespuesta && <button type="button" className="boton-detalle" aria-expanded={detalle} onClick={onDetalle}>
        {detalle ? "Ocultar el detalle" : "Ver todo el detalle"}
        <svg className="pliegue-flecha" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>}
    </section>
  );
}
