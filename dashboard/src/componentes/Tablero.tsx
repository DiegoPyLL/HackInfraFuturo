import type { Celda, Escenario, Tablero } from "../tipos";
import { Borrador, FuenteFecha, Sello, miles } from "./comun";

function CeldaVista({ c, onAire }: { c: Celda; onAire?: () => void }) {
  return (
    <li className={`celda celda-${c.certeza}`}>
      <div className="celda-cabeza">
        <span className="celda-icono" aria-hidden>{c.icono}</span>
        <strong>{c.nombre}</strong>
        <Sello certeza={c.certeza} />
      </div>
      <small className="celda-indicador">{c.indicador}</small>
      <p className="celda-valor">{c.valor}</p>
      {c.certeza !== "sin_dato" && <FuenteFecha fuente={c.fuente} url={c.url} fecha={c.fecha} />}
      {c.dimension === "aire" && onAire && c.certeza !== "sin_dato" && (
        <button type="button" className="enlace enlace-bloque" onClick={onAire}>Ver las estaciones en el globo</button>
      )}
      {c.estandar && <small className="dato-fuente">Estándar: {c.estandar}</small>}
      {c.nota && <small className="dato-advertencia">{c.nota}</small>}
      {c.solicitud && (
        <details className="celda-solicitud">
          <summary>¿Cómo pedir este dato? · {c.solicitud.destinatario}</summary>
          <Borrador texto={c.solicitud.borrador} url={c.solicitud.url} />
        </details>
      )}
    </li>
  );
}

function valor(n: number | null, unidad: string) {
  return n === null ? <span className="sin-dato">Sin dato</span> : <>{miles(n, unidad === "hectáreas" || unidad.includes("USD") ? 1 : 0)}</>;
}

function delta(a: number | null, b: number | null) {
  if (a === null || b === null || b === a) return null;
  const d = b - a;
  return <small className="delta">{d > 0 ? "+" : "−"}{miles(Math.abs(d), Number.isInteger(d) ? 0 : 1)}</small>;
}

function Escenarios({ es }: { es: Escenario[] }) {
  return (
    <div className="escenarios">
      <h4>Escenarios: hoy, con lo aprobado y con lo que está en trámite</h4>
      <div className="tabla-envoltura">
        <table>
          <thead>
            <tr><th scope="col">Indicador</th><th scope="col">Hoy</th><th scope="col">Con lo aprobado</th>
              <th scope="col">Con lo en trámite</th><th scope="col">Estándar</th></tr>
          </thead>
          <tbody>
            {es.map((e) => (
              <tr key={e.indicador}>
                <th scope="row">
                  {e.indicador}<small>{e.unidad}</small>
                </th>
                <td>{valor(e.hoy, e.unidad)}</td>
                <td>{valor(e.con_aprobados, e.unidad)} {delta(e.hoy, e.con_aprobados)}</td>
                <td>{valor(e.con_en_tramite, e.unidad)} {delta(e.con_aprobados ?? e.hoy, e.con_en_tramite)}</td>
                <td className="estandar">{e.estandar}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="notas-escenarios">
        {es.map((e) => (
          <li key={e.indicador}>
            <strong>{e.indicador}:</strong> <FuenteFecha fuente={e.fuente} url={e.url} fecha={e.fecha} />
            {e.nota && <small className="dato-fuente"> {e.nota}</small>}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function TableroVista({ t, onAire }: { t: Tablero; onAire?: () => void }) {
  const conDato = t.tablero.filter((c) => c.certeza !== "sin_dato").length;
  return (
    <section className="tarjeta tablero" aria-labelledby="titulo-tablero">
      <p className="antetitulo">Calidad de vida · {t.zona}</p>
      <h3 id="titulo-tablero">Tablero común</h3>
      <p className="nota">
        {conDato} de {t.tablero.length} indicadores con dato y fuente. «Sin dato» no quiere decir «no hay»: te dejamos la
        solicitud para pedirlo.
      </p>
      <ul className="celdas">{t.tablero.map((c) => <CeldaVista key={`${c.dimension}:${c.indicador}`} c={c} onAire={onAire} />)}</ul>
      {t.escenarios.length > 0 && <Escenarios es={t.escenarios} />}
    </section>
  );
}
