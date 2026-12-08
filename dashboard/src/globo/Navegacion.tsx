import { Math as CMath, type Viewer } from "cesium";
import { useEffect, useState } from "react";
import { acercar, orientar } from "./camara";
import { VISTAS, type Vista } from "./vistas";

const ARRIBA = CMath.toRadians(-89.5);
const INCLINADA = CMath.toRadians(-45);

interface Accion { texto: string; ir: () => void }

interface Props {
  viewer: Viewer;
  /** Avisa que la persona movió la cámara: desde ahí los encuadres automáticos esperan un clic. */
  onMover: () => void;
  /** «Volver a Mejillones»: el encuadre del lugar consultado. */
  volver?: Accion;
  /** Un encuadre automático que no se hizo porque la persona ya había movido el mapa (#132). */
  pendiente?: Accion | null;
  /** La vista del mapa (satélite, calles, simple) y cómo cambiarla; sin esto no sale el botón. */
  vista?: Vista;
  onVista?: (v: Vista) => void;
}

/** Botones de navegación del globo (#132): acercar, alejar, brújula, vista, volver al lugar y ayuda con los gestos. */
export function Navegacion({ viewer, onMover, volver, pendiente, vista, onVista }: Props) {
  const [vistas, setVistas] = useState(false);
  const [rumbo, setRumbo] = useState(0);
  const [desdeArriba, setDesdeArriba] = useState(false);
  const [ayuda, setAyuda] = useState(false);

  useEffect(() => {
    const cam = viewer.camera;
    const leer = () => {
      setRumbo(CMath.toDegrees(cam.heading));
      setDesdeArriba(cam.pitch < CMath.toRadians(-80));
    };
    cam.percentageChanged = 0.01;
    leer();
    const quitar = cam.changed.addEventListener(leer);
    return () => quitar();
  }, [viewer]);

  useEffect(() => {
    if (!ayuda) return;
    const cerrar = (e: KeyboardEvent) => { if (e.key === "Escape") setAyuda(false); };
    window.addEventListener("keydown", cerrar);
    return () => window.removeEventListener("keydown", cerrar);
  }, [ayuda]);

  const mover = (accion: () => void) => () => { onMover(); accion(); };
  const norte = Math.round(((rumbo % 360) + 360) % 360);

  return (
    <div className="navegacion-globo" role="toolbar" aria-label="Navegación del globo">
      {pendiente && (
        <button type="button" className="nav-encuadrar" onClick={pendiente.ir}>
          <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true">
            <path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" fill="none" stroke="currentColor" strokeWidth="2"
                  strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          {pendiente.texto}
        </button>
      )}
      <div className="nav-grupo">
        <button type="button" aria-label="Acercar" title="Acercar" onClick={mover(() => acercar(viewer, 0.5))}>
          <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
            <path d="M12 5v14M5 12h14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </button>
        <button type="button" aria-label="Alejar" title="Alejar" onClick={mover(() => acercar(viewer, 2))}>
          <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
            <path d="M5 12h14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </button>
      </div>
      <div className="nav-grupo">
        <button type="button" className="nav-brujula" title={norte ? `Rumbo ${norte}°: volver al norte` : "Norte arriba"}
                aria-label={norte ? `Brújula: rumbo ${norte} grados. Volver al norte` : "Brújula: norte arriba"}
                onClick={mover(() => orientar(viewer, { heading: 0 }))}>
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" style={{ transform: `rotate(${-rumbo}deg)` }}>
            <path d="M12 3l3.5 9h-7z" fill="#e2483d" />
            <path d="M12 21l-3.5-9h7z" fill="currentColor" opacity=".55" />
          </svg>
        </button>
        <button type="button" className="nav-texto" onClick={mover(() => orientar(viewer, { pitch: desdeArriba ? INCLINADA : ARRIBA }))}
                aria-label={desdeArriba ? "Ver inclinado" : "Ver desde arriba"}
                title={desdeArriba ? "Ver inclinado (3D)" : "Ver desde arriba (2D)"}>
          {desdeArriba ? "3D" : "2D"}
        </button>
        {volver && (
          <button type="button" aria-label={volver.texto} title={volver.texto} onClick={volver.ir}>
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
              <circle cx="12" cy="12" r="3.2" fill="currentColor" />
              <path d="M12 2.5v3.5M12 18v3.5M2.5 12H6M18 12h3.5" fill="none" stroke="currentColor" strokeWidth="2"
                    strokeLinecap="round" />
              <circle cx="12" cy="12" r="7" fill="none" stroke="currentColor" strokeWidth="1.6" />
            </svg>
          </button>
        )}
        {vista && onVista && (
          <button type="button" aria-label="Cambiar la vista del mapa" title="Vista del mapa" aria-expanded={vistas}
                  aria-controls="vistas-mapa" onClick={() => { setVistas(!vistas); setAyuda(false); }}>
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
              <path d="M12 3 3 8l9 5 9-5-9-5Zm-9 9 9 5 9-5M3 16l9 5 9-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        )}
        <button type="button" className="nav-texto" aria-label="Cómo moverse por el globo" title="Cómo moverse por el globo"
                aria-expanded={ayuda} aria-controls="ayuda-globo" onClick={() => { setAyuda(!ayuda); setVistas(false); }}>?</button>
      </div>
      {vistas && vista && onVista && (
        <div id="vistas-mapa" className="nav-vistas tarjeta" role="radiogroup" aria-label="Vista del mapa">
          {VISTAS.map((v) => (
            <button key={v.id} type="button" role="radio" aria-checked={vista === v.id}
                    className={vista === v.id ? "nav-vista activa" : "nav-vista"}
                    onClick={() => { onVista(v.id); setVistas(false); }}>
              <span className={`nav-vista-muestra nav-vista-${v.id}`} aria-hidden />
              <span><strong>{v.nombre}</strong><small>{v.detalle}</small></span>
            </button>
          ))}
        </div>
      )}
      {ayuda && (
        <div id="ayuda-globo" className="nav-ayuda tarjeta" role="dialog" aria-label="Cómo moverse por el globo">
          <button type="button" className="globo-cerrar" onClick={() => setAyuda(false)} aria-label="Cerrar">×</button>
          <h4>Con el mouse</h4>
          <ul>
            <li><strong>Arrastrar</strong>: mover el mapa</li>
            <li><strong>Clic derecho y arrastrar</strong> (o Ctrl + arrastrar): inclinar y girar</li>
            <li><strong>Rueda</strong>: acercar y alejar</li>
            <li><strong>Clic</strong> en una comuna, chimenea o proyecto: su ficha</li>
          </ul>
          <h4>En pantalla táctil</h4>
          <ul>
            <li><strong>Un dedo</strong>: mover el mapa</li>
            <li><strong>Pellizcar</strong>: acercar y alejar</li>
            <li><strong>Dos dedos hacia arriba o abajo</strong>: inclinar</li>
          </ul>
          <p className="nota">La brújula vuelve al norte; «2D» mira desde arriba y «3D» en ángulo.</p>
        </div>
      )}
    </div>
  );
}
