// El expediente del SEIA de un proyecto, dentro de su ficha del mapa. Muestra lo que ya está guardado en el almacén
// local (hif/lentes/seia_expediente.py): no sale a la red ni gasta. Si el proyecto no se ha leído, o es el sitio
// público, no dibuja nada y la ficha queda como estaba.
import { useEffect, useState } from "react";
import { expedienteSeia } from "../api";
import { CERTEZA, fechaCorta } from "../componentes/comun";
import type { DocumentoSeia, ExpedienteSeia } from "../tipos";

const MAX_NOVEDADES = 6;

/** «1.500,0000 Millones de Dólares» ▸ «1.500 millones de dólares»; «23,2000 …» ▸ «23,2 …». */
const inversion = (t: string) => t.replace(/,(\d*?)0+(?=\s|$)/, (_, d: string) => (d ? `,${d}` : ""))
  .replace(/Millones de Dólares/i, "millones de dólares");
const dia = (iso: string) => new Date(iso).toLocaleDateString("es-CL", { day: "numeric", month: "short", year: "numeric" });

function Documentos({ lista }: { lista: DocumentoSeia[] }) {
  return (
    <ul className="globo-lista">
      {lista.map((d) => (
        <li key={d.url + d.fecha + d.documento}>
          {d.url ? <a href={d.url} target="_blank" rel="noreferrer">{d.documento}</a> : d.documento}
          <small> · {fechaCorta(d.fecha)}{d.de ? ` · ${d.de}` : ""}</small>
        </li>
      ))}
    </ul>
  );
}

export function Expediente({ id }: { id: string }) {
  const [e, setE] = useState<ExpedienteSeia | null>(null);
  useEffect(() => {
    setE(null);
    const corte = new AbortController();
    expedienteSeia(id, corte.signal).then(setE).catch(() => undefined); // sin expediente, la ficha queda como estaba
    return () => corte.abort();
  }, [id]);
  if (!e?.disponible) return null;
  const docs = e.documentos;
  const nuevos = e.novedades?.documentos ?? [];
  return (
    <section className="ficha-expediente" aria-label="Expediente en el SEIA">
      <h4>Expediente en el SEIA</h4>
      {(e.estado || e.presentacion || e.inversion) && (
        <p className="nota">
          {[e.estado && <strong key="e">{e.estado}</strong>, e.presentacion, e.inversion && `Inversión: ${inversion(e.inversion)}`]
            .filter(Boolean).map((x, i) => <span key={i}>{i > 0 && " · "}{x}</span>)}
        </p>
      )}
      {e.novedades && nuevos.length > 0 && (
        <div className="expediente-novedades">
          <p className="nota">
            <strong>{nuevos.length === 1 ? "Entró 1 documento" : `Entraron ${nuevos.length} documentos`}</strong> entre
            el {fechaCorta(e.novedades.desde)} y el {fechaCorta(e.novedades.hasta)}:
          </p>
          <Documentos lista={nuevos.slice(0, MAX_NOVEDADES)} />
          {nuevos.length > MAX_NOVEDADES && <p className="nota">y {nuevos.length - MAX_NOVEDADES} más.</p>}
        </div>
      )}
      {docs && docs.total > 0 && (
        <>
          <p className="nota">
            {docs.total === 1 ? "1 documento" : `${docs.total} documentos`}
            {docs.primero ? ` desde el ${fechaCorta(docs.primero)}` : ""}. Los últimos:
          </p>
          <Documentos lista={docs.ultimos} />
        </>
      )}
      {e.descripcion && (
        <details className="expediente-descripcion">
          <summary>De qué se trata</summary>
          <p className="nota">{e.descripcion}</p>
        </details>
      )}
      <small className="dato-fuente">
        <span aria-hidden>{CERTEZA.oficial.icono}</span>{" "}
        <a href={e.url} target="_blank" rel="noreferrer">SEIA · expediente completo</a>
        {e.leido ? ` · leído el ${dia(e.leido)}` : ""}
      </small>
    </section>
  );
}
