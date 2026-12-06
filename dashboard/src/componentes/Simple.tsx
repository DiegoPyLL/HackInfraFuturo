import { useState } from "react";
import type { Cita, Respuesta } from "../tipos";

function fecha(iso: string): string {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return iso;
  return new Date(`${iso}T12:00:00`).toLocaleDateString("es-CL", { day: "numeric", month: "long", year: "numeric" });
}

function CitaVista({ c }: { c: Cita }) {
  return (
    <li className="cita">
      <span className={c.oficial ? "sello sello-oficial" : "sello sello-prensa"}>
        {c.oficial ? "✔ Oficial" : "Prensa · no oficial"}
      </span>
      <blockquote>«{c.texto_citado}»</blockquote>
      <small>
        {c.url ? <a href={c.url} target="_blank" rel="noreferrer">{c.titulo}</a> : c.titulo}
        {c.articulo ? ` · ${c.articulo}` : ""}{c.fecha ? ` · ${fecha(c.fecha)}` : ""}
      </small>
    </li>
  );
}

export function Simple({ r }: { r?: Respuesta }) {
  const [copiado, setCopiado] = useState(false);
  if (!r) {
    return (
      <section className="tarjeta simple simple-esperando" aria-busy>
        <p className="antetitulo">En simple</p>
        <p className="esqueleto" />
        <p className="esqueleto corto" />
      </section>
    );
  }
  if (!r.disponible) {
    return (
      <section className="tarjeta simple">
        <p className="antetitulo">En simple</p>
        <p>{r.motivo}</p>
      </section>
    );
  }
  const paso = r.siguiente_paso;
  const copiar = async () => {
    if (!paso?.borrador) return;
    await navigator.clipboard.writeText(paso.borrador);
    setCopiado(true);
    setTimeout(() => setCopiado(false), 1800);
  };
  return (
    <section className="tarjeta simple" aria-live="polite">
      <p className="antetitulo">En simple</p>
      {/* Si el titular traía cifras sin cita, el motor lo cambia por el primer punto: no se muestra dos veces. */}
      {r.respuesta?.trim() !== r.puntos?.[0]?.texto.trim() && <p className="respuesta">{r.respuesta}</p>}
      {!!r.puntos?.length && (
        <ol className="puntos">
          {r.puntos.map((p) => (
            <li key={p.texto}>
              <p>{p.texto}</p>
              <details>
                <summary>De dónde sale ({p.citas.length} cita{p.citas.length === 1 ? "" : "s"} verificada{p.citas.length === 1 ? "" : "s"})</summary>
                <ul className="citas">{p.citas.map((c) => <CitaVista key={c.fuente_id + c.texto_citado} c={c} />)}</ul>
              </details>
            </li>
          ))}
        </ol>
      )}
      {!!r.no_sabemos?.length && (
        <div className="no-sabemos">
          <p className="antetitulo">Lo que no sabemos</p>
          <ul>{r.no_sabemos.map((x) => <li key={x}>{x}</li>)}</ul>
        </div>
      )}
      {paso?.accion && (
        <div className="siguiente-paso">
          <p className="antetitulo">Siguiente paso</p>
          <p><strong>{paso.accion}</strong>{paso.destinatario ? <> · <span>{paso.destinatario}</span></> : null}</p>
          {paso.borrador && (
            <>
              <pre className="borrador">{paso.borrador}</pre>
              <button type="button" className="boton-secundario" onClick={copiar}>
                {copiado ? "Copiado ✓" : "Copiar borrador"}
              </button>
            </>
          )}
        </div>
      )}
      {(!!r.citas_descartadas || !!r.advertencias?.length) && (
        <p className="nota">
          {r.citas_descartadas ? `${r.citas_descartadas} cita(s) no calzaron con las fuentes y no se muestran. ` : ""}
          {r.advertencias?.join(" ")}
        </p>
      )}
    </section>
  );
}
