import { useEffect, useState, type ReactNode } from "react";
import type { Estado } from "../estado";
import type { Fuente } from "../tipos";

const PASOS = ["Entendiendo tu consulta", "Revisando fuentes oficiales", "Armando la ficha", "Explicándolo en simple"];

type EstadoPaso = "pendiente" | "activa" | "lista" | "fallida" | "omitida";

function estadoPaso(n: number, s: Estado): EstadoPaso {
  if (s.fuera && n > 1) return "omitida";
  if (s.aclaracion?.bloquea && n > 1) return "pendiente"; // falta el lugar: lo que sigue espera la respuesta
  if (s.etapa > n || s.fase === "listo") return "lista";
  if (s.etapa === n) return s.fase === "error" ? "fallida" : "activa";
  return "pendiente";
}

function resumen(n: number, s: Estado): string {
  if (n === 1 && s.clasificacion) return `${s.clasificacion.tipo_nombre} · ${s.clasificacion.perfil_nombre}`;
  if (n === 2) {
    const fuentes = Object.values(s.fuentes);
    const listas = fuentes.filter((f) => f.estado !== "en_curso").length;
    return fuentes.length ? `${listas} de ${fuentes.length} fuentes` : "";
  }
  if (n === 3 && s.ficha) return `${s.ficha.datos.length} datos con fuente`;
  if (n === 4 && s.respuesta) return s.respuesta.disponible ? `${s.respuesta.puntos?.length ?? 0} puntos con cita verificada` : "sin IA: queda la ficha";
  return "";
}

const ICONO: Record<Fuente["estado"], string> = { en_curso: "", ok: "✓", sin_dato: "?", error: "✕" };
const ETIQUETA: Record<Fuente["estado"], string> = { en_curso: "consultando", ok: "con datos", sin_dato: "sin datos", error: "no respondió" };

function Fuentes({ fuentes }: { fuentes: Fuente[] }) {
  return (
    <ul className="fuentes" aria-live="polite">
      {fuentes.map((f, i) => (
        <li key={f.id} className={`fuente fuente-${f.estado}`} style={{ animationDelay: `${Math.min(i, 8) * 40}ms` }}>
          <span className="fuente-icono" aria-hidden>{ICONO[f.estado]}</span>
          <span className="fuente-nombre">{f.nombre}</span>
          <span className="fuente-estado">{ETIQUETA[f.estado]}{f.ms != null ? ` · ${(f.ms / 1000).toFixed(1)} s` : ""}</span>
          {f.estado === "error" && f.detalle && <small className="fuente-detalle">{f.detalle}</small>}
        </li>
      ))}
    </ul>
  );
}

/** Abre y cierra con una transición de alto (grid 0fr → 1fr); el contenido queda en el DOM. */
export function Desplegable({ abierto, children }: { abierto: boolean; children: ReactNode }) {
  return (
    <div className="desplegable" data-abierto={abierto} inert={!abierto}>
      <div className="desplegable-interior">{children}</div>
    </div>
  );
}

interface Props {
  s: Estado;
  /** La aclaración (lugar o perfil) va dentro del paso 1, donde se identificó la consulta. */
  aclaracion?: ReactNode;
}

/** Los 4 pasos de la investigación. Mientras corre se ven abiertos; al terminar se pliegan en una línea. */
export function Recorrido({ s, aclaracion }: Props) {
  const corriendo = s.fase === "corriendo";
  const terminado = s.fase === "listo" && !s.fuera && !s.aclaracion?.bloquea;
  const [abierto, setAbierto] = useState(true);
  useEffect(() => { setAbierto(!terminado); }, [terminado]);

  const fuentes = Object.values(s.fuentes);
  const conDatos = fuentes.filter((f) => f.estado === "ok").length;

  const pasos = (
    <ol className="pasos" aria-label="Pasos de la investigación">
      {PASOS.map((nombre, i) => {
        const n = i + 1;
        const estado = estadoPaso(n, s);
        const detalle = estado === "pendiente" ? "" : resumen(n, s) || (estado === "activa" ? "en curso…" : estado === "omitida" ? "no aplica" : "");
        return (
          <li key={n} className={`paso paso-${estado}`} aria-current={estado === "activa" ? "step" : undefined}>
            <span className="paso-marca" aria-hidden>{estado === "lista" ? "✓" : estado === "fallida" ? "!" : ""}</span>
            <div className="paso-cuerpo">
              <p className="paso-titulo">{nombre}</p>
              {detalle && <p className="paso-detalle">{detalle}</p>}
              {n === 1 && s.clasificacion && (
                <Desplegable abierto={estado === "activa" || !corriendo || !!aclaracion}>
                  <p className="paso-motivo">
                    {s.lente && <span className="sello sello-lente"><span aria-hidden>{s.lente.icono}</span> {s.lente.nombre}</span>}
                    {s.clasificacion.motivo}
                  </p>
                </Desplegable>
              )}
              {n === 1 && aclaracion}
              {n === 2 && fuentes.length > 0 && (
                <Desplegable abierto={estado === "activa" || !corriendo}>
                  <Fuentes fuentes={fuentes} />
                </Desplegable>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );

  return (
    <section className={terminado ? "recorrido recorrido-listo" : "recorrido"} aria-label="La investigación">
      {terminado ? (
        <button type="button" className="recorrido-resumen" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
          <span className="recorrido-check" aria-hidden>✓</span>
          <span>
            Revisamos {fuentes.length} fuentes{conDatos ? ` (${conDatos} con datos)` : ""}
            {s.fin ? ` en ${Math.round(s.fin.segundos).toLocaleString("es-CL")} s` : ""}
          </span>
          <svg className="recorrido-flecha" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
            <path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </button>
      ) : null}
      <Desplegable abierto={abierto}>
        {pasos}
        {terminado && (
          <p className="nota recorrido-nota">
            Datos públicos (GeoIDE, INE, Sernageomin, SEIA, SMA, SINCA, Open-Meteo, OpenStreetMap). Cada cita se verifica
            con código contra su fuente.
          </p>
        )}
      </Desplegable>
    </section>
  );
}
