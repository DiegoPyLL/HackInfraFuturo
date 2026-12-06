import { ConversationProvider } from "@elevenlabs/react";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./estilos.css";

// CesiumJS carga sus workers y assets desde aquí (los copia scripts/copiar-cesium.mjs a public/cesium/), bajo la base de Vite.
(window as unknown as { CESIUM_BASE_URL: string }).CESIUM_BASE_URL = `${import.meta.env.BASE_URL}cesium/`;

createRoot(document.getElementById("raiz")!).render(
  <StrictMode>
    {/* El agente de ElevenLabs (src/agente.ts) usa useConversation, que vive dentro de este proveedor. */}
    <ConversationProvider>
      <App />
    </ConversationProvider>
  </StrictMode>,
);
