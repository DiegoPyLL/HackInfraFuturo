import { ConversationProvider } from "@elevenlabs/react";
import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { quitarCarga } from "./carga";
import "./estilos.css";
import { mostrarDiagnostico, seguirAltoVista } from "./vista";

// El alto de lo que se ve, para estilos.css (--alto-vista). Con ?diag=1, las medidas del navegador en pantalla.
seguirAltoVista();
if (new URLSearchParams(window.location.search).has("diag")) mostrarDiagnostico();

// CesiumJS carga sus workers y assets desde aquí (los copia scripts/copiar-cesium.mjs a public/cesium/), bajo la base de Vite.
(window as unknown as { CESIUM_BASE_URL: string }).CESIUM_BASE_URL = `${import.meta.env.BASE_URL}cesium/`;

// /metricas es una página propia (src/metricas/Metricas.tsx): no carga el globo ni el agente
const Metricas = lazy(() => import("./metricas/Metricas").then((m) => ({ default: m.Metricas })));
// /indice: cómo se calcula el índice comparativo de comunas (src/indice/Indice.tsx), también sin globo
const Indice = lazy(() => import("./indice/Indice").then((m) => ({ default: m.Indice })));
// /salud-datos también (src/salud/SaludDatos.tsx): qué sabemos de cada comuna, en un mapa
const SaludDatos = lazy(() => import("./salud/SaludDatos").then((m) => ({ default: m.SaludDatos })));
// /consultas: la bitácora de consultas, para el equipo (src/consultas/Consultas.tsx, hif/consultas.py)
const Consultas = lazy(() => import("./consultas/Consultas").then((m) => ({ default: m.Consultas })));
const ruta = window.location.pathname.slice(import.meta.env.BASE_URL.length - 1).replace(/\/+$/, "");
// Las páginas sin globo no tienen nada pesado que esperar: la pantalla de carga se va apenas se dibujan
if (["/metricas", "/indice", "/consultas", "/salud-datos"].includes(ruta)) requestAnimationFrame(quitarCarga);

createRoot(document.getElementById("raiz")!).render(ruta === "/metricas" || ruta === "/indice" ? (
  <StrictMode>
    <Suspense fallback={null}>{ruta === "/metricas" ? <Metricas /> : <Indice />}</Suspense>
  </StrictMode>
) : ruta === "/consultas" ? (
  <StrictMode>
    <Suspense fallback={null}><Consultas /></Suspense>
  </StrictMode>
) : ruta === "/salud-datos" ? (
  <StrictMode>
    <Suspense fallback={null}><SaludDatos /></Suspense>
  </StrictMode>
) : (
  <StrictMode>
    {/* El agente de ElevenLabs (src/agente.ts) usa useConversation, que vive dentro de este proveedor. */}
    <ConversationProvider>
      <App />
    </ConversationProvider>
  </StrictMode>
));
