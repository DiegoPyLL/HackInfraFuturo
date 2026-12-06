// Copia los archivos estáticos de CesiumJS (workers, assets, widgets) a public/cesium/, una vez por versión.
// Vite los sirve tal cual en /cesium/ y main.tsx fija window.CESIUM_BASE_URL. public/cesium/ no va al repo.
import { cpSync, existsSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const raiz = join(dirname(fileURLToPath(import.meta.url)), "..");
const paquete = dirname(createRequire(import.meta.url).resolve("cesium/package.json"));
const version = JSON.parse(readFileSync(join(paquete, "package.json"), "utf8")).version;
const destino = join(raiz, "public", "cesium");
const sello = join(destino, ".version");

if (existsSync(sello) && readFileSync(sello, "utf8") === version) process.exit(0);
for (const carpeta of ["Workers", "Assets", "ThirdParty", "Widgets"]) {
  cpSync(join(paquete, "Build", "Cesium", carpeta), join(destino, carpeta), { recursive: true });
}
writeFileSync(sello, version);
console.log(`Cesium ${version} copiado a public/cesium/`);
