import { useMemo, useState } from "react";
import type { Consulta, Salud } from "../tipos";
import { Marca } from "./Marca";

const PERFIL_INICIAL = "vivo_aqui";

interface Props {
  salud?: Salud;
  sinApi: boolean;
  /** Lo que trae la URL (?lugar=…&perfil=…&lente=…), por si la persona vuelve al inicio. */
  inicial: Consulta;
  onBuscar: (c: Consulta) => void;
}

/** «¿Quién pregunta?»: la persona se identifica con un toque. */
export function Perfiles({ salud, perfil, onPerfil }: { salud?: Salud; perfil: string; onPerfil: (id: string) => void }) {
  const perfiles = Object.entries(salud?.perfiles ?? {}).filter(([id]) => id !== "no_dice");
  if (!perfiles.length) return null;
  return (
    <div className="perfiles" role="radiogroup" aria-labelledby="t-perfil">
      <span id="t-perfil" className="perfiles-etiqueta">¿Quién pregunta?</span>
      {perfiles.map(([id, nombre]) => (
        <button key={id} type="button" role="radio" aria-checked={perfil === id}
                className={perfil === id ? "chip activo" : "chip"} onClick={() => onPerfil(id)}>
          {nombre}
        </button>
      ))}
    </div>
  );
}

/** Un ejemplo por cada zona precargada (ciudad, industria, mar): las que tienen datos completos. */
export function Sugerencias({ salud, onElegir }: { salud?: Salud; onElegir: (x: Consulta) => void }) {
  const sugerencias = useMemo(() => {
    if (!salud) return [];
    const comunas = Object.values(salud.precargas).map((p) => p.comuna.toLowerCase());
    const vistas = new Set<string>();
    return salud.ejemplos.filter((x) => {
      const comuna = comunas.find((c) => x.lugar.toLowerCase().includes(c));
      if (!comuna || vistas.has(comuna)) return false;
      vistas.add(comuna);
      return true;
    }).slice(0, 3);
  }, [salud]);
  if (!sugerencias.length) return null;
  return (
    <ul className="sugerencias" aria-label="Preguntas de ejemplo">
      {sugerencias.map((x) => {
        const icono = x.lente ? salud?.lentes[x.lente as keyof Salud["lentes"]]?.icono : "🏙️";
        return (
          <li key={x.lugar + x.pregunta}>
            <button type="button" className="sugerencia" onClick={() => onElegir(x)}>
              <span className="sugerencia-icono" aria-hidden>{icono ?? "📍"}</span>
              <span className="sugerencia-texto">
                <strong>{x.lugar.split(",").pop()?.trim()}</strong>
                <span>{x.pregunta}</span>
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

/** Primera pantalla sin agente: qué te preocupa (el problema) y quién pregunta (la persona). */
export function Inicio({ salud, sinApi, inicial, onBuscar }: Props) {
  const [pregunta, setPregunta] = useState(inicial.pregunta);
  const [lugar, setLugar] = useState(inicial.lugar);
  const [perfil, setPerfil] = useState(inicial.perfil || PERFIL_INICIAL);
  const [lente, setLente] = useState(inicial.lente ?? "");

  const listo = !!pregunta.trim() && !sinApi;
  const enviar = (e?: React.FormEvent) => {
    e?.preventDefault();
    if (listo) onBuscar({ pregunta: pregunta.trim(), lugar: lugar.trim(), perfil, lente });
  };

  return (
    <section className="inicio" aria-labelledby="titulo-inicio">
      <Marca />
      <h1 id="titulo-inicio" className="inicio-titulo">¿Qué pasa en tu zona?</h1>
      <p className="inicio-bajada">Cuéntanos qué te preocupa. Revisamos las fuentes oficiales y te lo explicamos en simple.</p>

      <form className="caja" onSubmit={enviar}>
        <label className="sr" htmlFor="pregunta">Tu pregunta</label>
        <textarea id="pregunta" className="caja-texto" rows={2} maxLength={500} value={pregunta} autoFocus
                  placeholder="Ej.: ¿Qué van a construir cerca de mi casa?"
                  onChange={(e) => setPregunta(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) enviar(e);
                  }} />
        <div className="caja-pie">
          <label className="caja-lugar">
            <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
              <path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11Z" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
              <circle cx="12" cy="10" r="2.3" fill="none" stroke="currentColor" strokeWidth="1.8" />
            </svg>
            <span className="sr">Lugar (opcional)</span>
            <input value={lugar} onChange={(e) => setLugar(e.target.value)} maxLength={200}
                   placeholder="Comuna o dirección (opcional)" />
          </label>
          <button className="enviar" type="submit" disabled={!listo} aria-label="Investigar">
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
              <path d="M12 19V5M6 11l6-6 6 6" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        </div>
      </form>

      {sinApi && (
        <p className="aviso inicio-aviso">
          No hay conexión con la API. Corre <code>pnpm dev</code> en <code>dashboard/</code>.
        </p>
      )}

      <Perfiles salud={salud} perfil={perfil} onPerfil={setPerfil} />
      <Sugerencias salud={salud} onElegir={(x) => { setPregunta(x.pregunta); setLugar(x.lugar); setPerfil(x.perfil || PERFIL_INICIAL); setLente(x.lente ?? ""); }} />
    </section>
  );
}
