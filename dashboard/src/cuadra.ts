// Lo que AnIA recibe cuando revisa «Tu cuadra» (hif/zona/interpretar.py): texto corto, con las mismas cifras de la
// pantalla y las reglas para contarlo. Sin Cesium: va en el paquete inicial.
import type { InterpretacionCuadra } from "./tipos";

const GRAVEDAD = { alta: "importante", media: "conviene mirar", info: "para saber" } as const;
const CERTEZA = { oficial: "dato oficial", aproximado: "aproximado o simulado", sin_dato: "sin dato" } as const;
const TIPO: Record<string, string> = {
  denuncia: "Denuncia", reclamo: "Reclamo", solicitud: "Pregunta formal", participacion: "Observación ciudadana",
  reunion: "Reunión", prevencion: "Prevención",
};

const metros = (m: number) => (m < 1000 ? `${m} m` : `${(m / 1000).toLocaleString("es-CL")} km`);

/** El resultado de «Tu cuadra» como se lo cuenta la pantalla a AnIA. `origen`: de dónde salió el punto («del punto…»).
 *  `enChat`: la persona está en el chat de la portada, con el mapa tapado: AnIA le dice cómo llegar al panel. */
export function textoCuadraAgente(r: InterpretacionCuadra, origen: string, simulado: boolean, enChat = false): string {
  const senales = r.senales.slice(0, 5).map((s, i) =>
    `${i + 1}. [${GRAVEDAD[s.gravedad]} · ${CERTEZA[s.certeza]}] ${s.titulo}: ${s.texto}`);
  // los pasos que salen de una señal; si no hay, los dos generales (reunión con el alcalde y reclamo en la OIRS)
  const pasos = r.plan.pasos.slice(0, r.con_accion ? Math.min(r.con_accion, 4) : 2).map((p, i) =>
    `${i + 1}. ${TIPO[p.tipo] ?? p.tipo}: ${p.titulo} · ante ${p.destinatario}`
    + (p.canal.plazo?.texto ? ` · plazo: ${p.canal.plazo.texto}` : ""));
  return [
    `Tu cuadra: ${metros(r.radio_m)} alrededor ${origen}${r.comuna ? `, en ${r.comuna}` : ""}.`
      + (simulado ? " Incluye un edificio SIMULADO con los pisos y las viviendas que dijo la persona: no es un dato de un proyecto." : ""),
    `Explicación: ${r.interpretacion.texto}`,
    senales.length ? `Señales (de más a menos importante):\n${senales.join("\n")}` : "Señales: ninguna.",
    r.con_accion ? `Pasos que puede dar:\n${pasos.join("\n")}`
      : `No hay un motivo claro para una denuncia con estos datos. Caminos generales:\n${pasos.join("\n")}`,
    "Cómo contarlo: tres o cuatro frases; lo más importante primero, después el primer paso con ante quién y el plazo. "
      + "Usa solo estas cifras. No digas que algo es ilegal. "
      + (enChat
        ? "El panel «Tu cuadra» quedó abierto en el mapa, pero la persona está en el chat y no lo ve: dile que toque "
          + "«Ver el mapa» para ver el borrador de cada paso, que ella completa y envía."
        : "El panel «Tu cuadra» ya quedó abierto con el borrador de cada paso: la persona lo completa y lo envía ella."),
  ].join("\n");
}
