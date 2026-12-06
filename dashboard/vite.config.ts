import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// /api va a la API local en Python (hif/zona/api.py), que levanta `pnpm dev` junto con Vite.
const API = `http://127.0.0.1:${process.env.ZONA_API_PORT ?? "8765"}`;

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": { target: API, changeOrigin: true } } },
});
