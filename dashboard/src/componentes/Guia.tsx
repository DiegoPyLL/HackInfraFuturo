import { useState } from "react";

const CLAVE = "lqv:guia-mapa:v1";

function vista(): boolean {
  try { return window.localStorage.getItem(CLAVE) === "1"; } catch { return true; } // sin almacenamiento: no insistir
}

/**
 * Guía de tres pasos, la primera vez que la persona llega al mapa. Se cierra con «Entendido» y no vuelve a salir en
 * ese navegador; el botón «?» de la navegación sigue explicando los gestos.
 */
export function Guia() {
  const [abierta, setAbierta] = useState(() => !vista());
  if (!abierta) return null;
  const cerrar = () => {
    try { window.localStorage.setItem(CLAVE, "1"); } catch { /* modo privado: se cierra igual */ }
    setAbierta(false);
  };
  return (
    <aside className="guia tarjeta" aria-label="Cómo se usa el mapa">
      <p className="antetitulo">Cómo se usa</p>
      <ol>
        <li><strong>Elige un lugar.</strong> Pregunta por una comuna o toca una ciudad en el mapa.</li>
        <li><strong>Marca tu cuadra.</strong> Con «Tu cuadra» tocas un punto y ves cuánta gente vive ahí, qué proyectos hay
          y qué pasaría con un edificio nuevo.</li>
        <li><strong>Compara y comparte.</strong> «Antes y después» muestra cómo cambió el lugar. El enlace de la página
          guarda lo que estás mirando.</li>
      </ol>
      <button type="button" className="boton-secundario" onClick={cerrar}>Entendido</button>
    </aside>
  );
}
