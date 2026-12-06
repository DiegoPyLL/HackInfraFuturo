import { useState } from "react";
import type { Afectacion, CapaMapa, Certeza } from "../tipos";
import { CERTEZA, fechaCorta, miles } from "./comun";

/** Las capas del aire no vienen en `proyectos.capas`: el globo las dibuja aparte y las prende con estas llaves. */
export const CAPAS_AIRE = { fuentes: "aire:fuentes", pluma: "aire:pluma", sinca: "aire:sinca" } as const;

interface Interruptor { id: string; titulo: string; detalle: string; certeza: Certeza }

function interruptoresAire(a?: Afectacion): Interruptor[] {
  if (!a) return [];
  const lista: Interruptor[] = [];
  if (a.fuentes.length) {
    lista.push({ id: CAPAS_AIRE.fuentes, titulo: "Fuentes que emiten", certeza: "aproximado",
                 detalle: `${miles(a.fuentes.length)} ubicadas · SEIA y SMA` });
    lista.push({ id: CAPAS_AIRE.pluma, titulo: "Pluma simulada", certeza: "aproximado",
                 detalle: a.viento && a.viento.certeza !== "sin_dato" ? `con el viento de ${a.viento.fuente.split(" · ")[0]}`
                   : "con un viento típico" });
  }
  const estaciones = a.aire?.estaciones ?? [];
  if (estaciones.length) {
    const activas = estaciones.filter((e) => e.activa).length;
    lista.push({ id: CAPAS_AIRE.sinca, titulo: "Estaciones de calidad del aire", certeza: "oficial",
                 detalle: `${activas === estaciones.length ? `${miles(activas)} activas`
                   : `${miles(estaciones.length)} en total, ${miles(activas)} activas`} · SINCA, MMA` });
  }
  return lista;
}

function interruptoresLugar(capas: CapaMapa[]): Interruptor[] {
  return capas.filter((c) => c.total).map((c) => ({
    id: c.id, titulo: c.titulo, certeza: c.certeza,
    detalle: `${miles(c.total)} · ${c.fuente}${c.fecha && !c.fuente.includes(c.fecha) ? `, ${fechaCorta(c.fecha)}` : ""}`,
  }));
}

function Fila({ i, encendida, onCambiar }: { i: Interruptor; encendida: boolean; onCambiar: (id: string) => void }) {
  const c = CERTEZA[i.certeza];
  return (
    <label className="capa-interruptor">
      <input type="checkbox" checked={encendida} onChange={() => onCambiar(i.id)} />
      <span className="capa-texto">
        <span className="capa-titulo">{i.titulo}</span>
        <small>{i.detalle}</small>
      </span>
      <span className={`capa-certeza sello-${i.certeza}`} title={c.texto} aria-label={c.texto}>{c.icono}</span>
    </label>
  );
}

/**
 * Prende y apaga las capas del globo: las del aire (fuentes, pluma y SINCA) y las que trae el lugar
 * (`proyectos.capas`). Apagar una capa solo la esconde: el globo no se rehace ni mueve la cámara.
 */
export function ControlCapas({ capas, afectacion, apagadas, onCambiar }: {
  capas: CapaMapa[]; afectacion?: Afectacion; apagadas: Record<string, boolean>; onCambiar: (id: string) => void;
}) {
  const [abierto, setAbierto] = useState(false);
  const aire = interruptoresAire(afectacion);
  const lugar = interruptoresLugar(capas);
  const todas = [...aire, ...lugar];
  if (!todas.length) return null;
  const encendidas = todas.filter((i) => !apagadas[i.id]).length;

  return (
    <section className="control-capas" aria-label="Capas del globo">
      <button type="button" className="control-capas-asa" aria-expanded={abierto} aria-controls="lista-capas"
              onClick={() => setAbierto(!abierto)}>
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M12 3l9 5-9 5-9-5 9-5zM3 13l9 5 9-5M3 17.5l9 5 9-5" fill="none" stroke="currentColor" strokeWidth="1.8"
                strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        Capas <small>{encendidas} de {todas.length}</small>
      </button>
      {abierto && (
        <div id="lista-capas" className="control-capas-lista">
          {aire.length > 0 && (
            <fieldset>
              <legend>Contaminación del aire</legend>
              {aire.map((i) => <Fila key={i.id} i={i} encendida={!apagadas[i.id]} onCambiar={onCambiar} />)}
            </fieldset>
          )}
          {lugar.length > 0 && (
            <fieldset>
              <legend>En la zona</legend>
              {lugar.map((i) => <Fila key={i.id} i={i} encendida={!apagadas[i.id]} onCambiar={onCambiar} />)}
            </fieldset>
          )}
        </div>
      )}
    </section>
  );
}
