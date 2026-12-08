import { escalaClima, nombreDia, rangosClima } from "../clima";
import { escalaDe } from "../comunas";
import type { CapaComunas } from "../tipos";

/**
 * Leyenda chica de lo que está pintado en las comunas (un indicador de «Comunas» o una variable de «Clima»), abajo a
 * la derecha del mapa. Sale cuando el panel está cerrado: sin ella, el mapa quedaba pintado y nada decía qué era ni
 * qué significaba cada color. Tocarla abre el panel para cambiarlo.
 */
export function LeyendaMapa({ capa, oscuro, onAbrir }: { capa: CapaComunas; oscuro: boolean; onAbrir: () => void }) {
  const clima = capa.clima;
  const colores = clima ? escalaClima(clima.variable, oscuro) : escalaDe(capa.indicador, oscuro);
  const titulo = clima ? clima.variable.nombre : capa.indicador.nombre.split(" (")[0];
  const bajada = clima ? nombreDia(clima.mapa.fechas, clima.dia) : capa.ambito;
  const rangos = clima ? rangosClima(clima.variable) : [];
  const unidad = clima?.variable.unidad ? ` ${clima.variable.unidad}` : "";
  // los extremos de la escala: en el clima, los valores; en un indicador, qué significa cada punta
  const [menos, mas] = clima ? [`${rangos[0]}${unidad}`, `${rangos[rangos.length - 1]}${unidad}`] : [capa.palabras.peor, capa.palabras.mejor];
  return (
    <button type="button" className="leyenda-mapa" onClick={onAbrir} aria-label={`Leyenda del mapa: ${titulo}, ${bajada}. Toca para cambiarlo.`}>
      <strong>{titulo}</strong>
      <small className="leyenda-mapa-bajada">{bajada}</small>
      <span className="leyenda-mapa-colores" aria-hidden>
        {colores.map((c) => <span key={c} style={{ background: c }} />)}
        <span className="leyenda-mapa-sin-dato" />
      </span>
      <span className="leyenda-mapa-extremos"><small>{menos}</small><small>{mas}</small><small>sin dato</small></span>
    </button>
  );
}
