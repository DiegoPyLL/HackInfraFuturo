import type { Estado } from "../estado";
import type { Fuente } from "../tipos";

const ETAPAS = ["Identificar la consulta", "Investigar", "Mostrar la ficha", "Explicar en simple"];

function resumen(n: number, s: Estado): string {
  if (n === 1 && s.clasificacion) return `${s.clasificacion.tipo_nombre} · ${s.clasificacion.perfil_nombre}`;
  if (n === 2) {
    const fuentes = Object.values(s.fuentes);
    const listas = fuentes.filter((f) => f.estado !== "en_curso").length;
    return fuentes.length ? `${listas} de ${fuentes.length} fuentes` : "";
  }
  if (n === 3 && s.ficha) return `${s.ficha.datos.length} datos · ${s.ficha.hechos.length} noticias`;
  if (n === 4 && s.respuesta?.disponible) return `${s.respuesta.puntos?.length ?? 0} puntos con cita verificada`;
  return "";
}

export function Etapas({ s }: { s: Estado }) {
  return (
    <ol className="etapas" aria-label="Etapas de la investigación">
      {ETAPAS.map((nombre, i) => {
        const n = i + 1;
        const estado = s.fuera && n > 1 ? "omitida" : s.etapa > n || s.fase === "listo" ? "lista"
          : s.etapa === n ? (s.fase === "error" ? "fallida" : "activa") : "pendiente";
        return (
          <li key={n} className={`etapa etapa-${estado}`} aria-current={estado === "activa" ? "step" : undefined}>
            <span className="etapa-numero" aria-hidden>{estado === "lista" ? "✓" : n}</span>
            <span className="etapa-texto">
              <strong>{nombre}</strong>
              <small>{resumen(n, s) || (estado === "activa" ? "en curso…" : estado === "omitida" ? "no aplica" : "")}</small>
            </span>
          </li>
        );
      })}
    </ol>
  );
}

const ICONO: Record<Fuente["estado"], string> = { en_curso: "◌", ok: "✓", sin_dato: "?", error: "✕" };
const ETIQUETA: Record<Fuente["estado"], string> = { en_curso: "consultando", ok: "con datos", sin_dato: "sin datos", error: "no respondió" };

export function Fuentes({ fuentes }: { fuentes: Record<string, Fuente> }) {
  const lista = Object.values(fuentes);
  if (!lista.length) return null;
  return (
    <section className="tarjeta fuentes" aria-live="polite">
      <h3>Fuentes consultadas en vivo</h3>
      <ul>
        {lista.map((f) => (
          <li key={f.id} className={`fuente fuente-${f.estado}`}>
            <span className="fuente-icono" aria-hidden>{ICONO[f.estado]}</span>
            <span className="fuente-nombre">{f.nombre}</span>
            <span className="fuente-estado">{ETIQUETA[f.estado]}{f.ms != null ? ` · ${(f.ms / 1000).toFixed(1)} s` : ""}</span>
            {f.estado === "error" && f.detalle && <small className="fuente-detalle">{f.detalle}</small>}
          </li>
        ))}
      </ul>
    </section>
  );
}
