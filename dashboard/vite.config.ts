import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// /api va a la API local en Python (hif/zona/api.py), que levanta `pnpm dev` junto con Vite.
const API = `http://127.0.0.1:${process.env.ZONA_API_PORT ?? "8765"}`;

// `vite build --mode globo` (pnpm build:globo) compila para servirlo desde el chat en /globo/
// (chatbot/globo.py). La base va aquí y no como --base /globo/ porque Git Bash en Windows
// convierte ese argumento en una ruta de disco.
export default defineConfig(({ mode }) => ({
  base: mode === "globo" ? "/globo/" : "/",
  plugins: [react()],
  // fs.allow: las fuentes Geist se toman de chatbot/static/marca/ (un solo lugar para la marca de las dos pantallas).
  server: { port: 5173, fs: { allow: [".."] }, proxy: { "/api": { target: API, changeOrigin: true } } },
}));
