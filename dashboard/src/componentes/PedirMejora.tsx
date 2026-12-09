import { useState } from "react";
import { sugerirMejora } from "../api";

/**
 * «Pedir que aprendamos a responderlo»: cuando el reporte no trae una respuesta escrita a la pregunta, o la persona
 * dijo que no le sirvió. Queda en las sugerencias del equipo (hif/zona/mejoras.py) con el motivo `sin_respuesta`, la
 * pregunta, el lugar y el id de la consulta en la bitácora, que tiene la traza completa. El equipo las lee con
 * `scripts/ver_mejoras.py --pendientes`.
 */
export function PedirMejora({ pregunta, lugar, consulta, titulo = "¿No responde lo que preguntaste?" }:
  { pregunta: string; lugar?: string; consulta?: string; titulo?: string }) {
  const [paso, setPaso] = useState<"ofrecer" | "enviando" | "listo" | "error">("ofrecer");
  if (!pregunta.trim()) return null;
  if (paso === "listo") {
    return <p className="pedir-mejora pedir-mejora-listo" role="status">
      Listo: tu pregunta quedó anotada para que aprendamos a responderla.</p>;
  }
  const pedir = async () => {
    setPaso("enviando");
    try {
      await sugerirMejora({ texto: `Aprender a responder: «${pregunta}»`, pregunta, lugar, pantalla: "reporte",
                            motivo: "sin_respuesta", consulta });
      setPaso("listo");
    } catch {
      setPaso("error");
    }
  };
  return (
    <div className="pedir-mejora" role="group" aria-label={titulo}>
      <span>{titulo}</span>
      <button type="button" className="boton-secundario" disabled={paso === "enviando"} onClick={() => void pedir()}>
        {paso === "enviando" ? "Anotando…" : "Pedir que aprendamos a responderlo"}
      </button>
      {paso === "error" && <small className="nota">No pudimos anotarla ahora. Intenta de nuevo en un momento.</small>}
    </div>
  );
}
