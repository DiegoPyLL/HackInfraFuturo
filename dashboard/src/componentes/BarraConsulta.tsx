import type { Consulta } from "../tipos";

interface Props {
  consulta: Consulta;
  /** El lugar ya ubicado por el motor, si llegó; si no, lo que escribió la persona. */
  lugar?: string;
  perfil?: string;
  onNueva: () => void;
}

/** La consulta en curso, compacta arriba del globo, y la salida a una consulta nueva. */
export function BarraConsulta({ consulta, lugar, perfil, onNueva }: Props) {
  const donde = lugar || consulta.lugar;
  return (
    <header className="barra-consulta">
      <p className="barra-texto">
        {donde && <span className="barra-lugar"><span aria-hidden>📍</span> {donde}</span>}
        {perfil && <span className="barra-perfil">{perfil}</span>}
        <span className="barra-pregunta" title={consulta.pregunta}>{consulta.pregunta}</span>
      </p>
      <button type="button" className="boton-nueva" onClick={onNueva}>
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M12 5v14M5 12h14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
        Nueva consulta
      </button>
    </header>
  );
}
