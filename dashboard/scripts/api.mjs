// Levanta la API del agente de zonas (python -m hif.zona.api) con el Python del entorno virtual del repo.
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const raiz = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const candidatos = [join(raiz, ".venv", "bin", "python"), join(raiz, ".venv", "Scripts", "python.exe")];
const python = candidatos.find(existsSync) ?? "python3";
if (python === "python3") console.warn("No encontré .venv: uso python3 del sistema (pip install -e . en la raíz).");

// --recargar: la API se reinicia sola cuando cambia el código de hif/ (y con eso vuelve a leer el .env).
const api = spawn(python, ["-m", "hif.zona.api", "--port", process.env.ZONA_API_PORT ?? "8765", "--recargar"], {
  cwd: raiz,
  stdio: "inherit",
  env: { ...process.env, PYTHONUNBUFFERED: "1" },
});
for (const senal of ["SIGINT", "SIGTERM"]) process.on(senal, () => api.kill(senal));
api.on("exit", (codigo) => process.exit(codigo ?? 0));
