import type { EstadoProyecto, Marca, Promesa, Proyecto, Proyectos } from "../tipos";
import { ESTADO, FuenteFecha, SelloEstado, fechaCorta, miles } from "./comun";

const ORDEN: EstadoProyecto[] = ["en_tramite", "sancionado", "en_construccion", "aprobado", "fiscalizado"];
const MAX = 8;

function distancia(m?: number | null) {
  if (m === null || m === undefined) return "ubicación aproximada";
  return m < 1000 ? `a ${miles(m)} m` : `a ${miles(m / 1000, 1)} km`;
}

function Fila({ p, onMarcar }: { p: Proyecto; onMarcar: (m: Marca) => void }) {
  return (
    <li className="proyecto">
      <div className="dato-cabeza">
        <SelloEstado estado={p.estado} />
        <strong>{p.url ? <a href={p.url} target="_blank" rel="noreferrer">{p.nombre}</a> : p.nombre}</strong>
      </div>
      <small className="dato-fuente">
        {[p.titular, p.tipologia, p.fecha && fechaCorta(p.fecha), distancia(p.distancia_m),
          p.superficie_ha ? `${miles(p.superficie_ha, 1)} ha` : "",
          p.inversion_mmusd ? `US$ ${miles(p.inversion_mmusd, 1)} millones` : ""].filter(Boolean).join(" · ")}
      </small>
      {p.lat !== null && p.distancia_m !== null && (
        <button type="button" className="enlace" onClick={() => onMarcar({ id: p.id, nombre: p.nombre, lat: p.lat, lon: p.lon })}>
          Ver en el mapa
        </button>
      )}
    </li>
  );
}

export function ProyectosVista({ p, onMarcar }: { p: Proyectos; onMarcar: (m: Marca) => void }) {
  const r = p.resumen;
  const radio = p.radio_m ? `a menos de ${miles(p.radio_m / 1000, 1)} km` : "en toda la comuna";
  return (
    <section className="tarjeta" aria-labelledby="titulo-proyectos">
      <p className="antetitulo">Lo que viene · {radio}</p>
      <h3 id="titulo-proyectos">Proyectos y su estado</h3>
      <ul className="resumen-estados">
        {ORDEN.filter((e) => r[e]).map((e) => (
          <li key={e}><span className="punto" style={{ background: ESTADO[e].color }} aria-hidden />
            <strong>{miles(r[e])}</strong> {ESTADO[e].texto.toLowerCase()}</li>
        ))}
      </ul>
      {(r.sin_ubicacion_precisa > 0 || r.otros_estados > 0) && (
        <p className="nota">
          {r.sin_ubicacion_precisa > 0 && `${miles(r.sin_ubicacion_precisa)} sin ubicación precisa (no se dibujan). `}
          {r.otros_estados > 0 && `${miles(r.otros_estados)} rechazados, desistidos o no admitidos (no se listan).`}
        </p>
      )}
      <ul className="proyectos">{p.proyectos.slice(0, MAX).map((x) => <Fila key={x.id} p={x} onMarcar={onMarcar} />)}</ul>
      {p.total > MAX && <p className="nota">Y {miles(p.total - MAX)} más en el mapa.</p>}
      {p.no_sabemos.map((n) => <p key={n.dato} className="nota">? {n.dato}: {n.solicitud}</p>)}
    </section>
  );
}

export function PromesaVista({ items, onMarcar }: { items: Promesa[]; onMarcar: (m: Marca) => void }) {
  if (!items.length) return null;
  return (
    <section className="tarjeta" aria-labelledby="titulo-promesa">
      <p className="antetitulo">Fiscalización</p>
      <h3 id="titulo-promesa">Lo que prometieron y lo que muestra la fiscalización</h3>
      <p className="nota">Lo que prometen está en su Resolución de Calificación Ambiental (RCA). La Superintendencia del Medio Ambiente (SMA) fiscaliza y sanciona.</p>
      <ul className="promesas">
        {items.map((u) => {
          const sanciones = u.sanciones.filter((s) => s.sancion);
          return (
            <li key={u.id} className="promesa">
              <div className="dato-cabeza">
                <SelloEstado estado={sanciones.length ? "sancionado" : "fiscalizado"} />
                <strong><a href={u.url} target="_blank" rel="noreferrer">{u.unidad}</a></strong>
              </div>
              <small className="dato-fuente">{u.categoria}{u.proyecto !== u.unidad ? ` · ${u.proyecto}` : ""}</small>
              <div className="promesa-columnas">
                <div>
                  <h5>Prometió</h5>
                  {u.compromiso_rca.length ? (
                    <ul>{u.compromiso_rca.map((r, i) => <li key={`${r.descripcion}-${i}`}><a href={r.url} target="_blank" rel="noreferrer">{r.descripcion}</a></li>)}</ul>
                  ) : <p className="sin-dato">Sin RCA asociada en la SMA</p>}
                </div>
                <div>
                  <h5>Historial</h5>
                  <p>{miles(u.fiscalizaciones)} fiscalizaciones{u.multa_total_uta ? ` · multas por ${miles(u.multa_total_uta, 1)} UTA` : ""}</p>
                  <ul>
                    {u.sanciones.map((s, i) => (
                      <li key={`${s.expediente}-${i}`}>
                        <a href={s.url} target="_blank" rel="noreferrer">{s.expediente}</a> · {s.estado}
                        {s.multa_uta ? ` · ${miles(s.multa_uta, 1)} UTA` : ""}{s.inicio ? ` · desde ${fechaCorta(s.inicio)}` : ""}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
              <div className="promesa-pie">
                <FuenteFecha fuente={u.fuente} fecha={u.fecha} />
                {u.lat !== null && (
                  <button type="button" className="enlace" onClick={() => onMarcar({ id: u.id, nombre: u.unidad, lat: u.lat, lon: u.lon })}>
                    Ver en el mapa
                  </button>
                )}
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
