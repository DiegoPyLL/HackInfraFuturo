import { useState } from "react";
import { CONJUNTO, conReporte, etiquetaLugar, type Foco, type Investigacion } from "../investigaciones";
import type { Consulta } from "../tipos";

interface Props {
  /** La consulta del lugar que se está mirando (no hay en el reporte conjunto). */
  consulta: Consulta | null;
  /** El lugar ya ubicado por el motor, si llegó; si no, lo que escribió la persona. */
  lugar?: string;
  perfil?: string;
  investigaciones: Investigacion[];
  foco: Foco;
  onFoco: (f: string) => void;
  onQuitar: (id: string) => void;
  /** «+ Otro lugar»: la misma pregunta en otro lugar, en paralelo. */
  onAgregar: (lugar: string) => void;
  onNueva: () => void;
}

/** Cómo va un lugar, en pocas letras: ✓ listo, 2/4 corriendo, en espera, ⚠ con error o esperando aclarar. */
function estadoCorto(x: Investigacion): { texto: string; clase: string; titulo: string } {
  const s = x.s;
  if (x.enEspera) return { texto: "en espera", clase: "espera", titulo: "Empieza apenas termine otro lugar" };
  if (s.fase === "corriendo") return { texto: `${Math.min(s.etapa, 4)}/4`, clase: "corriendo", titulo: "Revisando fuentes oficiales" };
  if (s.aclaracion?.bloquea) return { texto: "⚠", clase: "aviso", titulo: s.aclaracion.pregunta };
  if (s.fuera) return { texto: "⚠", clase: "aviso", titulo: "Fuera de alcance" };
  if (conReporte(s)) return { texto: "✓", clase: "listo", titulo: "Listo" };
  return { texto: "⚠", clase: "aviso", titulo: s.error ?? "No se pudo terminar" };
}

/** La consulta en curso, compacta arriba del globo; debajo, una pestaña por lugar y la salida a una consulta nueva. */
export function BarraConsulta({ consulta, lugar, perfil, investigaciones, foco, onFoco, onQuitar, onAgregar, onNueva }: Props) {
  const [agregando, setAgregando] = useState(false);
  const [otro, setOtro] = useState("");
  const donde = lugar || consulta?.lugar;
  const listos = investigaciones.filter((x) => conReporte(x.s)).length;
  // Con un solo lugar no hay fila de pestañas: «Otro lugar» va en la barra. (Antes la fila salía siempre y, con un
  // solo lugar, su único botón quedaba tapado por «Capas».) La fila aparece con dos lugares o al agregar uno.
  const conPestanas = investigaciones.length > 1 || listos >= 2 || agregando;
  const agregar = (e: React.FormEvent) => {
    e.preventDefault();
    if (!otro.trim()) return;
    onAgregar(otro.trim());
    setOtro("");
    setAgregando(false);
  };

  return (
    <div className="barra-arriba">
      <header className="barra-consulta">
        <p className="barra-texto">
          {foco === CONJUNTO ? (
            <span className="barra-lugar"><span aria-hidden>📄</span> Reporte de {listos} lugares</span>
          ) : (
            <>
              {donde && <span className="barra-lugar"><span aria-hidden>📍</span> {donde}</span>}
              {perfil && <span className="barra-perfil">{perfil}</span>}
              {consulta && <span className="barra-pregunta" title={consulta.pregunta}>{consulta.pregunta}</span>}
            </>
          )}
        </p>
        {!conPestanas && foco !== CONJUNTO && (
          <button type="button" className="boton-otro" onClick={() => setAgregando(true)} aria-label="Agregar otro lugar"
                  title={consulta?.pregunta ? `La misma pregunta en otro lugar: «${consulta.pregunta}»` : "Otro lugar"}>
            <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
              <path d="M12 21s-6.5-5.6-6.5-10.5a6.5 6.5 0 0 1 13 0C18.5 15.4 12 21 12 21Zm0-13v5m-2.5-2.5h5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <span>Otro lugar</span>
          </button>
        )}
        <button type="button" className="boton-nueva" onClick={onNueva} aria-label="Nueva consulta">
          <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
            <path d="M12 5v14M5 12h14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
          <span>Nueva consulta</span>
        </button>
      </header>

      {conPestanas && <nav className="pestanas" aria-label="Lugares que se están investigando">
        {investigaciones.length > 1 && investigaciones.map((x) => {
          const e = estadoCorto(x);
          const activa = foco === x.id;
          return (
            <span key={x.id} className={activa ? "pestana activa" : "pestana"}>
              <button type="button" className="pestana-boton" aria-current={activa ? "page" : undefined}
                      onClick={() => onFoco(x.id)} title={`${etiquetaLugar(x)} · ${e.titulo}`}>
                <span className="pestana-nombre">{etiquetaLugar(x)}</span>
                <span className={`pestana-estado pestana-${e.clase}`}>{e.texto}</span>
              </button>
              <button type="button" className="pestana-quitar" aria-label={`Quitar ${etiquetaLugar(x)}`} onClick={() => onQuitar(x.id)}>×</button>
            </span>
          );
        })}
        {listos >= 2 && (
          <button type="button" className={foco === CONJUNTO ? "pestana pestana-conjunto activa" : "pestana pestana-conjunto"}
                  aria-current={foco === CONJUNTO ? "page" : undefined} onClick={() => onFoco(CONJUNTO)}>
            <span aria-hidden>📄</span> Reporte de los {listos}
          </button>
        )}
        {agregando ? (
          <form className="pestana pestana-agregar" onSubmit={agregar}>
            <label className="sr" htmlFor="otro-lugar">Otro lugar</label>
            <input id="otro-lugar" autoFocus value={otro} maxLength={200} placeholder="Otro lugar, p. ej. Copiapó"
                   onChange={(e) => setOtro(e.target.value)}
                   onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); setAgregando(false); } }} />
            <button type="submit" disabled={!otro.trim()}>Agregar</button>
          </form>
        ) : (
          <button type="button" className="pestana pestana-mas" onClick={() => setAgregando(true)}
                  title={consulta?.pregunta ? `La misma pregunta en otro lugar: «${consulta.pregunta}»` : "Otro lugar"}>
            + Otro lugar
          </button>
        )}
      </nav>}
    </div>
  );
}
