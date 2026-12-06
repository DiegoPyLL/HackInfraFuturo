import { frasesConjunto, METRICAS, tituloConjunto, unir, type ClaveMetrica, type FilaConjunto } from "../conjunto";
import { Escuchar, Fuente } from "./Reporte";

export interface ResumenConjunto {
  /** Los lugares que resume (si cambian, hay que pedirlo de nuevo). */
  clave: string;
  estado: "cargando" | "listo" | "error";
  texto?: string;
  conIa?: boolean;
  motivo?: string;
}

interface Props {
  filas: FilaConjunto[];
  resumen?: ResumenConjunto;
  /** Terminó otro lugar (o se quitó uno) desde que se pidió el resumen. */
  desactualizado: boolean;
  puedeLeer: boolean;
  onActualizar: () => void;
  onLugar: (id: string) => void;
}

function valor(f: FilaConjunto, clave: ClaveMetrica): string {
  const x = f.metricas[clave];
  if (x === null) return "—";
  if (clave === "temas_con_dato" && f.metricas.temas_total !== null) return `${x} de ${f.metricas.temas_total}`;
  return x.toLocaleString("es-CL");
}

const hoy = () => new Date().toLocaleDateString("es-CL", { day: "numeric", month: "long", year: "numeric" });

/** «Reporte de N lugares»: el resumen comparativo, una tabla con las mismas cifras y cada lugar lado a lado. Se
 *  descarga en PDF con la impresión del navegador (estilos.css deja solo este reporte en la página). */
export function ReporteConjunto({ filas, resumen, desactualizado, puedeLeer, onActualizar, onLugar }: Props) {
  const imprimir = () => {
    const antes = document.title;
    document.title = tituloConjunto(filas); // el nombre del PDF
    window.addEventListener("afterprint", () => { document.title = antes; }, { once: true });
    window.print();
  };
  const nombres = filas.map((f) => f.nombre);

  return (
    <section className="reporte reporte-conjunto" aria-labelledby="titulo-conjunto">
      <header className="conjunto-cabeza">
        <div>
          <p className="antetitulo">Reporte de {filas.length} lugares · {hoy()}</p>
          <h2 className="conjunto-titulo" id="titulo-conjunto">{unir(nombres)}</h2>
        </div>
        <div className="conjunto-botones no-imprimir">
          {puedeLeer && resumen?.texto && <Escuchar clave={`conjunto:${resumen.clave}`} frases={frasesConjunto(filas, resumen.texto)} />}
          <button type="button" className="boton-secundario" onClick={imprimir}>Descargar PDF</button>
        </div>
      </header>

      <div className="conjunto-resumen" aria-busy={resumen?.estado === "cargando"}>
        <p className="antetitulo">Resumen comparativo{resumen?.conIa ? " · escrito con IA, con cifras revisadas" : ""}</p>
        {!resumen || resumen.estado === "cargando" ? (
          <><p className="esqueleto" /><p className="esqueleto" /><p className="esqueleto corto" /></>
        ) : resumen.estado === "error" ? (
          <p className="nota nota-error">{resumen.motivo ?? "No pudimos armar el resumen."}</p>
        ) : (
          <>
            <p className="conjunto-resumen-texto">{resumen.texto}</p>
            {resumen.motivo && <p className="nota">{resumen.motivo}</p>}
          </>
        )}
        {desactualizado && resumen?.estado !== "cargando" && (
          <button type="button" className="enlace conjunto-actualizar no-imprimir" onClick={onActualizar}>
            Hay lugares nuevos listos: actualizar el reporte
          </button>
        )}
      </div>

      <div className="conjunto-tabla-marco">
        <table className="conjunto-tabla">
          <caption className="antetitulo">Las mismas cifras en cada lugar</caption>
          <thead>
            <tr>
              <th scope="col"><span className="sr">Cifra</span></th>
              {filas.map((f) => <th scope="col" key={f.id}>{f.nombre}</th>)}
            </tr>
          </thead>
          <tbody>
            {METRICAS.map((m) => (
              <tr key={m.clave}>
                <th scope="row">{m.etiqueta}<small>{m.fuente}</small></th>
                {filas.map((f) => <td key={f.id}>{valor(f, m.clave)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="nota conjunto-nota">«—»: la fuente no tiene ese dato para el lugar. No es cero.</p>

      {filas.map((f) => (
        <article key={f.id} className="conjunto-lugar">
          <header className="conjunto-lugar-cabeza">
            <h3>{f.nombre}</h3>
            <button type="button" className="enlace no-imprimir" onClick={() => onLugar(f.id)}>Ver en el mapa</button>
          </header>
          {f.c.pregunta && <p className="reporte-pregunta-texto">«{f.c.pregunta}»</p>}
          <p className="conjunto-respuesta">
            {f.c.respuesta || "No hubo una respuesta redactada: quedan los datos de las fuentes oficiales."}
            {f.c.respuestaCitas[0] && <> <Fuente cita={f.c.respuestaCitas[0]} /></>}
          </p>
          {f.c.puntos.length > 0 && (
            <ul className="reporte-puntos">
              {f.c.puntos.map((p) => <li key={p.texto}>{p.texto}{p.citas[0] && <> <Fuente cita={p.citas[0]} /></>}</li>)}
            </ul>
          )}
          {f.c.hallazgos.length > 0 && (
            <p className="nota"><strong>Lo que declaraste (no verificado):</strong>{" "}
              {f.c.hallazgos.map((h) => `${h.etiqueta}: «${h.descripcion}» (se acude a ${h.accion.destinatario})`).join(" · ")}</p>
          )}
          {f.c.accion && (
            <p className="conjunto-accion"><strong>Lo que puedes hacer:</strong> {f.c.accion.titulo} · {f.c.accion.destinatario}</p>
          )}
          {f.c.fuenteCifras && <p className="nota">{f.c.fuenteCifras}</p>}
        </article>
      ))}

      <p className="nota conjunto-pie">
        «¿Qué pasa en tu zona?» · Datos de fuentes públicas oficiales de Chile, cada uno con su fuente. Lo que declaró la
        persona no está verificado. No es asesoría legal.
      </p>
    </section>
  );
}
