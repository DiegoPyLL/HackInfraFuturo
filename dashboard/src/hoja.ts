import { useMemo, useRef, type PointerEvent, type RefObject } from "react";
import { altoVista } from "./vista";

/** La pantalla es de celular (el mismo corte que usa estilos.css). */
export const MOVIL = "(max-width: 760px)";
/** Equipo liviano: un celular o una tableta (pantalla chica o que se usa con el dedo). Ahí el mapa se dibuja más barato. */
export const LIVIANO = "(max-width: 760px), (pointer: coarse)";

/**
 * En el celular, los resultados van en una hoja que sube desde abajo, con tres altos: cerrada (solo el asa), media
 * (el mapa arriba, la hoja abajo) y completa (para leer). Se cambia tocando el asa o arrastrándola.
 */
export type AltoHoja = "cerrada" | "media" | "completa";

/** Los mismos números que estilos.css usa en `--alto-hoja`. */
const CERRADA = 48, MEDIA = 0.46, MARGEN_ARRIBA = 60;

/**
 * Arrastrar el asa de la hoja: mientras el dedo se mueve, la hoja lo sigue (se escribe `--alto-hoja` en la raíz); al
 * soltar, queda en el alto más cercano de los tres. Un toque sin arrastre no hace nada aquí: lo recibe el `onClick`
 * del botón. En pantallas grandes no hay hoja y esto no actúa.
 */
export function useArrastreHoja(raiz: RefObject<HTMLElement | null>, alSoltar: (a: AltoHoja) => void) {
  const gesto = useRef<{ y0: number; alto0: number; movio: boolean } | null>(null);
  const ignorarClic = useRef(false);
  const soltar = useRef(alSoltar);
  soltar.current = alSoltar;

  return useMemo(() => {
    const altoCon = (y: number) => {
      const g = gesto.current!;
      return Math.min(altoVista() - MARGEN_ARRIBA, Math.max(CERRADA, g.alto0 + g.y0 - y));
    };
    const terminar = (e: PointerEvent<HTMLElement>, cancelado: boolean) => {
      const g = gesto.current;
      gesto.current = null;
      if (!g) return;
      const el = raiz.current;
      el?.classList.remove("arrastrando");
      el?.style.removeProperty("--alto-hoja");
      if (!g.movio || cancelado) return;
      gesto.current = g;
      const alto = altoCon(e.clientY);
      gesto.current = null;
      const altos: [AltoHoja, number][] = [["cerrada", CERRADA], ["media", altoVista() * MEDIA],
                                           ["completa", altoVista() - MARGEN_ARRIBA]];
      soltar.current(altos.reduce((a, b) => (Math.abs(b[1] - alto) < Math.abs(a[1] - alto) ? b : a))[0]);
      // el navegador manda un clic al soltar: ese no cuenta como toque
      ignorarClic.current = true;
      window.setTimeout(() => { ignorarClic.current = false; }, 350);
    };
    return {
      /** ¿El clic que acaba de llegar es el final de un arrastre? (y entonces no hay que tratarlo como un toque) */
      fueArrastre: () => {
        const fue = ignorarClic.current;
        ignorarClic.current = false;
        return fue;
      },
      asa: {
        onPointerDown: (e: PointerEvent<HTMLElement>) => {
          const hoja = e.currentTarget.parentElement;
          if (!hoja || !window.matchMedia(MOVIL).matches) return;
          gesto.current = { y0: e.clientY, alto0: hoja.getBoundingClientRect().height, movio: false };
          e.currentTarget.setPointerCapture(e.pointerId);
        },
        onPointerMove: (e: PointerEvent<HTMLElement>) => {
          const g = gesto.current, el = raiz.current;
          if (!g || !el) return;
          if (!g.movio && Math.abs(e.clientY - g.y0) < 6) return; // todavía puede ser un toque
          g.movio = true;
          el.classList.add("arrastrando");
          el.style.setProperty("--alto-hoja", `${altoCon(e.clientY)}px`);
        },
        onPointerUp: (e: PointerEvent<HTMLElement>) => terminar(e, false),
        onPointerCancel: (e: PointerEvent<HTMLElement>) => terminar(e, true),
      },
    };
  }, [raiz]);
}
