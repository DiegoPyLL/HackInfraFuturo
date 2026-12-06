import { ConversationProvider } from "@elevenlabs/react";
import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./estilos.css";

// CesiumJS carga sus workers y assets desde aquí (los copia scripts/copiar-cesium.mjs a public/cesium/), bajo la base de Vite.
(window as unknown as { CESIUM_BASE_URL: string }).CESIUM_BASE_URL = `${import.meta.env.BASE_URL}cesium/`;

// /metricas es una página propia (src/metricas/Metricas.tsx): no carga el globo ni el agente
const Metricas = lazy(() => import("./metricas/Metricas").then((m) => ({ default: m.Metricas })));
// /salud-datos también (src/salud/SaludDatos.tsx): qué sabemos de cada comuna, en un mapa
const SaludDatos = lazy(() => import("./salud/SaludDatos").then((m) => ({ default: m.SaludDatos })));
const ruta = window.location.pathname.slice(import.meta.env.BASE_URL.length - 1).replace(/\/+$/, "");

createRoot(document.getElementById("raiz")!).render(ruta === "/metricas" ? (
  <StrictMode>
    <Suspense fallback={null}><Metricas /></Suspense>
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
