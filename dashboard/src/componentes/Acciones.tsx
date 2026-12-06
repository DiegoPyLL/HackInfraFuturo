import type { AccionLente, Aclaracion } from "../tipos";
import { Borrador } from "./comun";

/** «¿A quién le pregunto?»: borradores por lente. Nunca se envían solos: la persona los revisa y los manda. */
export function AccionesVista({ items }: { items: AccionLente[] }) {
  if (!items.length) return null;
  return (
    <section className="tarjeta" aria-labelledby="titulo-acciones">
      <p className="antetitulo">¿A quién le pregunto?</p>
      <h3 id="titulo-acciones">Qué puedes hacer</h3>
      <p className="nota">Son borradores: revísalos, complétalos y envíalos tú. No enviamos nada por ti.</p>
      <ul className="acciones">
        {items.map((a) => (
          <li key={a.titulo}>
            <details>
              <summary><strong>{a.titulo}</strong><small>{a.canal} · {a.destinatario}</small></summary>
              <Borrador texto={a.borrador} url={a.url} />
            </details>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function AclaracionVista({ a, onElegir, deshabilitado }: {
  a: Aclaracion; onElegir: (valor: string) => void; deshabilitado: boolean;
}) {
  return (
    <div className={a.bloquea ? "aclaracion aclaracion-bloquea" : "aclaracion"} role="group" aria-label={a.pregunta}>
      <span>{a.pregunta}</span>
      {a.opciones.map((o) => (
        <button key={o.valor} type="button" className="chip" disabled={deshabilitado} onClick={() => onElegir(o.valor)}>
          {o.etiqueta}
        </button>
      ))}
    </div>
  );
}
