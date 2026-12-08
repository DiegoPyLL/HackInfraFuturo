import { useEffect, useState } from "react";
import { MOVIL } from "../hoja";
import type { Afectacion, EscenarioId } from "../tipos";
import { RAMPA_CLARA, RAMPA_OSCURA } from "../globo/pluma";
import { colorNorma } from "../globo/colores";
import { miles } from "./comun";
import { Desplegable } from "./Recorrido";

const ESCENARIOS: { id: EscenarioId; texto: string }[] = [
  { id: "hoy", texto: "Hoy" }, { id: "aprobado", texto: "+ aprobados" }, { id: "en_tramite", texto: "+ en trámite" },
];
const RUMBOS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"];

export function rumbo(grados: number): string {
  return RUMBOS[Math.round((((grados % 360) + 360) % 360) / 22.5) % 16];
}

function horaCorta(t: string): string {
  const d = new Date(t);
  return Number.isNaN(d.getTime()) ? t : d.toLocaleString("es-CL", { weekday: "short", hour: "2-digit", minute: "2-digit" });
}

interface Props {
  a: Afectacion;
  escenario: EscenarioId;
  onEscenario: (e: EscenarioId) => void;
  hora: number;
  onHora: (h: number) => void;
  fondoOscuro: boolean;
}

export function ControlAfectacion({ a, escenario, onEscenario, hora, onHora, fondoOscuro }: Props) {
  const horas = a.viento?.horas ?? [];
  const [andando, setAndando] = useState(false);
  // la leyenda y las fuentes parten cerradas: abiertas ocupaban un cuarto de la pantalla de un notebook
  const [leyenda, setLeyenda] = useState(false);
  // En el celular parte como una píldora (la hora y el viento); al tocarla se abre el control entero.
  const [movil, setMovil] = useState(() => window.matchMedia(MOVIL).matches);
  const [abierto, setAbierto] = useState(false);
  useEffect(() => {
    const m = window.matchMedia(MOVIL);
    const cambio = () => setMovil(m.matches);
    m.addEventListener("change", cambio);
    return () => m.removeEventListener("change", cambio);
  }, []);
  useEffect(() => {
    if (!andando || horas.length < 2) return;
    const t = setInterval(() => onHora((hora + 1) % horas.length), 1400);
    return () => clearInterval(t);
  }, [andando, hora, horas.length, onHora]);

  const h = horas[Math.min(hora, horas.length - 1)];
  const sinUbicar = a.sin_ubicacion[escenario];
  const rampa = fondoOscuro ? RAMPA_OSCURA : RAMPA_CLARA;
  const vigentes = (a.aire?.estaciones ?? []).filter((e) => e.activa).length;

  if (movil && !abierto) {
    return (
      <button type="button" className="control-aire-pildora" onClick={() => setAbierto(true)}
              aria-label="Abrir la simulación del viento">
        {h ? (
          <>
            <span className="flecha-viento" style={{ transform: `rotate(${h.dir_grados + 180}deg)` }} aria-hidden>↑</span>
            {miles(h.vel_ms, 1)} m/s del {rumbo(h.dir_grados)}
          </>
        ) : "≈ Pluma"}
        <small>{ESCENARIOS.find((e) => e.id === escenario)?.texto}</small>
      </button>
    );
  }

  return (
    <section className="control-aire tarjeta" aria-label="Simulación de la afectación del aire">
      {movil && (
        <button type="button" className="control-cerrar" onClick={() => setAbierto(false)} aria-label="Cerrar la simulación del viento">×</button>
      )}
      <div className="control-fila">
        <div className="segmentos" role="radiogroup" aria-label="Escenario">
          {ESCENARIOS.map((e) => (
            <button key={e.id} type="button" role="radio" aria-checked={escenario === e.id}
                    className={escenario === e.id ? "segmento activo" : "segmento"} onClick={() => onEscenario(e.id)}>
              {e.texto} <small>{a.conteo[e.id]}</small>
            </button>
          ))}
        </div>
        {h && (
          <div className="control-viento">
            <button type="button" className="boton-icono" onClick={() => setAndando(!andando)}
                    aria-label={andando ? "Pausar el viento" : "Animar el viento hora a hora"}>{andando ? "❚❚" : "▶"}</button>
            <input type="range" min={0} max={Math.max(0, horas.length - 1)} value={Math.min(hora, horas.length - 1)}
                   onChange={(e) => { setAndando(false); onHora(Number(e.target.value)); }} aria-label="Hora del viento" />
            <span className="control-dato">
              <span className="flecha-viento" style={{ transform: `rotate(${h.dir_grados + 180}deg)` }} aria-hidden>↑</span>
              {horaCorta(h.t)}{hora === a.viento?.ahora ? " (ahora)" : ""} · {miles(h.vel_ms, 1)} m/s del {rumbo(h.dir_grados)}
            </span>
          </div>
        )}
        <button type="button" className="control-mas" aria-expanded={leyenda} onClick={() => setLeyenda(!leyenda)}>
          Leyenda{/* el texto no cambia al abrir (la flecha gira): más largo, le quitaba lugar a la hora del viento */}
          <svg className="pliegue-flecha" viewBox="0 0 24 24" width="14" height="14" aria-hidden="true">
            <path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </button>
      </div>
      <Desplegable abierto={leyenda}>
      <div className="control-detalle">
      <div className="control-fila control-leyenda">
        <span className="leyenda-item">
          <span className="rampa" style={{ background: `linear-gradient(90deg, ${rampa.join(",")})` }} aria-hidden />
          <span><strong>≈ Pluma simulada</strong> · concentración relativa, de poca a mucha</span>
        </span>
        <span className="leyenda-item">
          <span className="chimenea" aria-hidden />{a.conteo[escenario]} fuentes emitiendo
          {a.conteo.en_tramite > a.conteo[escenario] && <> · las punteadas aún no emiten</>}
        </span>
        {a.aire && (
          <span className="leyenda-item">
            <span className="columna" style={{ background: colorNorma(0.1) }} aria-hidden />
            <span className="columna" style={{ background: colorNorma(0.7) }} aria-hidden />
            <span className="columna" style={{ background: colorNorma(1.2) }} aria-hidden />
            <span><strong>✔ SINCA medido</strong> · {vigentes} estaciones activas; el cilindro es la norma
              {a.aire.dejaron_de_medirse.length > 0 &&
                <> · sin medir: {a.aire.dejaron_de_medirse.map((d) => `${d.parametro} (${d.hasta.slice(0, 4)})`).join(", ")}</>}
            </span>
          </span>
        )}
        {sinUbicar > 0 && <span className="leyenda-item sin-dato">? {sinUbicar} emisores sin ubicación exacta: no se simulan</span>}
        {a.viento && (
          <small className="dato-fuente">
            Viento: <a href={a.viento.url} target="_blank" rel="noreferrer">{a.viento.fuente}</a>
            {a.viento.certeza === "sin_dato" ? ` · ${a.viento.nota}` : ""}
          </small>
        )}
      </div>
      <details className="control-nota">
        <summary>¿Cómo se simula?</summary>
        <p className="nota">{a.nota}</p>
      </details>
      </div>
      </Desplegable>
    </section>
  );
}
