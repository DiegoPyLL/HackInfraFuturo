import { useRef, type PointerEvent } from "react";
import { MOVIL } from "../hoja";

/**
 * La cabecera de una hoja del celular (Capas, Comunas, Clima, Tu cuadra, Antes y después): un asa para bajarla con el
 * dedo y una × para cerrarla. Sin esto la hoja solo se cerraba tocando de nuevo su botón de arriba, y nada en
 * pantalla lo decía: quien la abría quedaba atrapado. En pantallas grandes no se dibuja (el panel cuelga de su botón).
 */
export function AsaHoja({ onCerrar }: { onCerrar: () => void }) {
  const gesto = useRef<{ y0: number; hoja: HTMLElement } | null>(null);
  const empezar = (e: PointerEvent<HTMLDivElement>) => {
    const hoja = e.currentTarget.parentElement;
    if (!hoja || !window.matchMedia(MOVIL).matches || (e.target as HTMLElement).closest("button")) return;
    gesto.current = { y0: e.clientY, hoja };
    e.currentTarget.setPointerCapture(e.pointerId);
    hoja.style.transition = "none";
  };
  const mover = (e: PointerEvent<HTMLDivElement>) => {
    const g = gesto.current;
    if (g) g.hoja.style.translate = `0 ${Math.max(0, e.clientY - g.y0)}px`; // solo hacia abajo
  };
  const soltar = (e: PointerEvent<HTMLDivElement>, cancelado: boolean) => {
    const g = gesto.current;
    gesto.current = null;
    if (!g) return;
    g.hoja.style.transition = "";
    if (!cancelado && e.clientY - g.y0 > 60) onCerrar(); // se bajó lo suficiente: se cierra
    else g.hoja.style.translate = "";                    // si no, vuelve a su lugar
  };
  return (
    <div className="asa-hoja" onPointerDown={empezar} onPointerMove={mover} onPointerUp={(e) => soltar(e, false)}
         onPointerCancel={(e) => soltar(e, true)}>
      <span className="asa-hoja-barra" aria-hidden />
      <button type="button" className="asa-hoja-cerrar" onClick={onCerrar} aria-label="Cerrar">×</button>
    </div>
  );
}
