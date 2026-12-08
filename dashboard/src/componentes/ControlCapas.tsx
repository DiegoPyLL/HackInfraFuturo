import { useState } from "react";
import type { Afectacion, CapaMapa, Certeza, ImagenCapa } from "../tipos";
import { CERTEZA, fechaCorta, miles } from "./comun";
import { AsaHoja } from "./AsaHoja";

/** Las capas del aire no vienen en `proyectos.capas`: el globo las dibuja aparte y las prende con estas llaves. */
export const CAPAS_AIRE = { fuentes: "aire:fuentes", pluma: "aire:pluma", sinca: "aire:sinca" } as const;

type Leyenda = NonNullable<CapaMapa["leyenda"]>;
interface Interruptor { id: string; titulo: string; detalle: string; certeza: Certeza; imagen?: ImagenCapa; leyenda?: Leyenda }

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
  // una capa de imagen (luz nocturna, #105) no trae features, pero se muestra igual
  return capas.filter((c) => c.total || c.imagen).map((c) => ({
    id: c.id, titulo: c.titulo, certeza: c.certeza, imagen: c.imagen, leyenda: c.leyenda,
    detalle: `${c.imagen ? "Imagen" : miles(c.total)} · ${c.fuente}${c.fecha && !c.fuente.includes(c.fecha)
      ? `, ${fechaCorta(c.fecha)}` : ""}`,
  }));
}

/** La rampa de color de una capa de imagen, con sus valores. En google3d el globo no tiene superficie donde pegarla. */
function Rampa({ im }: { im: ImagenCapa }) {
  const n = im.leyenda.length;
  const fondo = `linear-gradient(to right, ${im.leyenda.map((p, k) => `${p.color} ${(100 * k) / Math.max(1, n - 1)}%`).join(", ")})`;
  return (
    <span style={{ display: "flex", flexDirection: "column", gap: 2, marginTop: 4 }}>
      <span aria-hidden="true" style={{ height: 8, borderRadius: 4, background: fondo }} />
      <small style={{ display: "flex", justifyContent: "space-between", fontVariantNumeric: "tabular-nums" }}>
        {im.leyenda.map((p) => <span key={p.valor}>{miles(p.valor, p.valor % 1 ? 1 : 0)}{p.valor >= im.tope ? "+" : ""}</span>)}
      </small>
      <small>{im.unidad} · no se ve en el modo Google 3D</small>
    </span>
  );
}

/** Un cuadrito de color por cada cosa que pinta la capa, con lo que significa. */
function Muestras({ leyenda }: { leyenda: Leyenda }) {
  return (
    <span className="capa-leyenda">
      {leyenda.map((l) => (
        <span key={l.color + l.texto} className="capa-leyenda-item">
          <span className="capa-leyenda-color" style={{ background: l.color }} aria-hidden="true" />{l.texto}
        </span>
      ))}
    </span>
  );
}

/**
 * La leyenda de las capas prendidas, siempre a la vista sobre el mapa (aunque el panel «Capas» esté cerrado):
 * sin ella no se sabe qué operadora es cada color de SUBTEL, ni qué es cada punto de salud o de seguridad.
 */
export function LeyendaCapas({ capas, apagadas }: { capas: CapaMapa[]; apagadas: Record<string, boolean> }) {
  const prendidas = capas.filter((c) => c.leyenda?.length && c.total && !apagadas[c.id]);
  if (!prendidas.length) return null;
  return (
    <section className="leyenda-capas" aria-label="Leyenda de las capas prendidas">
      {prendidas.map((c) => (
        <div key={c.id} className="leyenda-capa">
          <strong>{c.titulo}</strong>
          <Muestras leyenda={c.leyenda!} />
          {c.leyenda_nota && <small>{c.leyenda_nota}</small>}
        </div>
      ))}
    </section>
  );
}

function Fila({ i, encendida, onCambiar }: { i: Interruptor; encendida: boolean; onCambiar: (id: string) => void }) {
  const c = CERTEZA[i.certeza];
  return (
    <label className="capa-interruptor">
      <input type="checkbox" checked={encendida} onChange={() => onCambiar(i.id)} />
      <span className="capa-texto">
        <span className="capa-titulo">{i.titulo}</span>
        <small>{i.detalle}</small>
        {i.imagen && <Rampa im={i.imagen} />}
        {i.leyenda && i.leyenda.length > 0 && <Muestras leyenda={i.leyenda} />}
      </span>
      <span className={`capa-certeza sello-${i.certeza}`} title={c.texto} aria-label={c.texto}>{c.icono}</span>
    </label>
  );
}

/**
 * Prende y apaga las capas del globo: las del aire (fuentes, pluma y SINCA) y las que trae el lugar
 * (`proyectos.capas`). Apagar una capa solo la esconde: el globo no se rehace ni mueve la cámara.
 */
export function ControlCapas({ capas, afectacion, apagadas, onCambiar, abierto: abiertoFuera, onAbrir }: {
  capas: CapaMapa[]; afectacion?: Afectacion; apagadas: Record<string, boolean>; onCambiar: (id: string) => void;
  /** Para abrirlo desde afuera (junto a «Comunas», solo uno abierto a la vez); sin esto, se maneja solo. */
  abierto?: boolean; onAbrir?: (abierto: boolean) => void;
}) {
  const [abiertoPropio, setAbiertoPropio] = useState(false);
  const abierto = abiertoFuera ?? abiertoPropio;
  const setAbierto = onAbrir ?? setAbiertoPropio;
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
          <AsaHoja onCerrar={() => setAbierto(false)} />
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
