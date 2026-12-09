import { useState } from "react";
import { valorar } from "../api";
import { PedirMejora } from "./PedirMejora";

/**
 * «¿Te sirvió?» al final del reporte. Queda en la bitácora de consultas (hif/consultas.py) junto a la pregunta: lo que
 * no sirvió y lo que faltó sale primero en el resumen del equipo. Así cada persona ayuda a mejorar el sistema.
 */
/** `pregunta`: si viene, tras un «No» se ofrece «Pedir que aprendamos a responderlo» (PedirMejora). El reporte la
 *  pasa vacía cuando ya muestra ese botón arriba, porque no hubo respuesta escrita. */
export function Valoracion({ consulta, pregunta = "", lugar }: { consulta: string; pregunta?: string; lugar?: string }) {
  const [dijoNo, setDijoNo] = useState(false);
  const [paso, setPaso] = useState<"preguntar" | "falta" | "enviando" | "gracias" | "error">("preguntar");
  const [comentario, setComentario] = useState("");
  const enviar = async (util: boolean, texto = "") => {
    setPaso("enviando");
    setDijoNo(!util);
    try {
      await valorar(consulta, util, texto);
      setPaso("gracias");
    } catch {
      setPaso("error");
    }
  };
  if (paso === "gracias") {
    return <>
      <p className="valoracion valoracion-gracias" role="status">Gracias: queda anotado y nos ayuda a mejorar.</p>
      {dijoNo && pregunta && <PedirMejora pregunta={pregunta} lugar={lugar} consulta={consulta} titulo="¿Quieres que aprendamos a responderla?" />}
    </>;
  }
  if (paso === "error") return <p className="valoracion nota">No pudimos guardar tu respuesta. Igual, gracias.</p>;
  if (paso === "falta" || (paso === "enviando" && comentario)) {
    return (
      <form className="valoracion valoracion-falta" onSubmit={(e) => { e.preventDefault(); void enviar(false, comentario); }}>
        <label htmlFor={`falta-${consulta}`}>¿Qué te faltó? <small>(opcional, sin nombres ni datos personales)</small></label>
        <textarea id={`falta-${consulta}`} rows={2} maxLength={600} value={comentario} onChange={(e) => setComentario(e.target.value)}
                  placeholder="Por ejemplo: no dijo a qué hora pasa el camión" />
        <div className="valoracion-botones">
          <button type="submit" className="boton-secundario" disabled={paso === "enviando"}>Enviar</button>
          <button type="button" className="enlace" onClick={() => void enviar(false)} disabled={paso === "enviando"}>Enviar sin comentario</button>
        </div>
      </form>
    );
  }
  return (
    <div className="valoracion" role="group" aria-label="¿Te sirvió esta respuesta?">
      <span>¿Te sirvió?</span>
      <button type="button" className="valoracion-boton" disabled={paso === "enviando"} onClick={() => void enviar(true)}>Sí</button>
      <button type="button" className="valoracion-boton" disabled={paso === "enviando"} onClick={() => setPaso("falta")}>No</button>
    </div>
  );
}
