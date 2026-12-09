import { useState } from "react";
import type { Consulta, Salud } from "../tipos";
import { Donar } from "./Donar";
import { Marca } from "./Marca";

const PERFIL_INICIAL = "vivo_aqui";

interface Props {
  salud?: Salud;
  sinApi: boolean;
  /** Lo que trae la URL (?lugar=…&perfil=…&lente=…), por si la persona vuelve al inicio. */
  inicial: Consulta;
  onBuscar: (c: Consulta) => void;
  /** Abrir en el mapa un caso que no es una pregunta al motor («Tu cuadra» en un punto, comparar comunas). */
  onMapa: (c: CasoMapa) => void;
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

/** Una tarjeta de la portada que no es una pregunta al motor: abre el mapa en un caso concreto. */
export type CasoMapa =
  | { clase: "cuadra"; lat: number; lon: number; nombre: string;
      /** el dato de «Tu cuadra» que responde la pregunta y cómo pintar los edificios */
      primero?: string; pintar?: "pisos" | "desde" | "norma" }
  | { clase: "comunas"; comuna: string; indicador: string };

interface Caso {
  etiqueta: string; icono: keyof typeof ICONOS; titulo: string; pregunta: string; destacada?: boolean;
  /** Una consulta que se investiga tal cual, o un caso que se abre en el mapa. */
  consulta?: Consulta; mapa?: CasoMapa;
}

const trazo = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round" } as const;
const ICONOS = {
  caso: <path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11Z M12 12.3a2.3 2.3 0 1 0 0-4.6 2.3 2.3 0 0 0 0 4.6Z" {...trazo} />,
  altura: <path d="M4 20V9l6-4v15M10 20V11l10-3v12M3 20h18M13.5 12.5v.01M13.5 16v.01M17 11.5v.01M17 15v.01" {...trazo} />,
  sol: <path d="M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6 7 7M17 17l1.4 1.4M5.6 18.4 7 17M17 7l1.4-1.4" {...trazo} />,
  comunas: <path d="M9 4 3.5 6v14L9 18l6 2 5.5-2V4L15 6 9 4ZM9 4v14M15 6v14" {...trazo} />,
  antes: <path d="M12 3v18M4 6h5v12H4zM15 6h5v12h-5M7 12H6M18 9.5v5M16.5 12h3" {...trazo} />,
};

/** Un caso de uso completo y cuatro funciones, cada una con un lugar y una pregunta reales. Los cinco se probaron contra
 *  el motor el 8-dic-2026 y responden (tests/test_zona_casos_portada.py cuida los que no dependen de la red):
 *  Mejillones responde con los proyectos en calificación y las sanciones de la SMA; en Av. La Dehesa 1201 el plan
 *  regulador de Lo Barnechea permite 14 m (el MINVU publica la altura solo en cuatro comunas: por eso no es otra);
 *  en Alameda 3500, Estación Central, la población subió 119 % desde el Censo 2017 y los edificios se pintan por el año en
 *  que aparecen (no se parte el mapa en dos años: esas imágenes tienen 10 m por píxel y a esa escala se ven borrosas);
 *  la del sol se arma con código, sin IA; y la comparación sale del índice de comunas. */
const CASOS: Caso[] = [
  { etiqueta: "Caso real", icono: "caso", titulo: "Mejillones", destacada: true,
    pregunta: "¿Qué proyectos industriales vienen y qué han cumplido los que ya están?",
    consulta: { lugar: "Mejillones", pregunta: "¿Qué proyectos industriales vienen y qué han cumplido los que ya están?",
                perfil: "vivo_aqui", lente: "industria" } },
  { etiqueta: "Altura permitida", icono: "altura", titulo: "La Dehesa, Lo Barnechea",
    pregunta: "¿Qué altura se puede construir en Av. La Dehesa 1201?",
    mapa: { clase: "cuadra", lat: -33.3608658, lon: -70.5150523, nombre: "Av. La Dehesa 1201, Lo Barnechea", primero: "norma.altura" } },
  { etiqueta: "Antes y después", icono: "antes", titulo: "Estación Central",
    pregunta: "¿Cómo cambió el barrio con los edificios nuevos?",
    mapa: { clase: "cuadra", lat: -33.453637, lon: -70.689865, nombre: "Alameda 3500, Estación Central",
            primero: "censos", pintar: "desde" } },
  { etiqueta: "Sol y sombra", icono: "sol", titulo: "Plaza Ñuñoa",
    pregunta: "¿Va a haber sol mañana a las 17:00?",
    consulta: { lugar: "Plaza Ñuñoa, Ñuñoa", pregunta: "¿Va a haber sol mañana a las 17:00?", perfil: "vivo_aqui", lente: "" } },
  { etiqueta: "Comparar comunas", icono: "comunas", titulo: "Santiago",
    pregunta: "¿Cuáles son las comunas más seguras?",
    mapa: { clase: "comunas", comuna: "Santiago", indicador: "dim:seguridad" } },
];

/** Para empezar: un caso real y tres funciones, cada una con un lugar y una pregunta concretos que se abren de un toque. */
export function Sugerencias({ salud, onConsulta, onMapa }:
                            { salud?: Salud; onConsulta: (x: Consulta) => void; onMapa: (c: CasoMapa) => void }) {
  if (!salud) return null;
  return (
    <ul className="sugerencias" aria-label="Casos para empezar">
      {CASOS.map((c) => (
        <li key={c.etiqueta}>
          <button type="button" className={c.destacada ? "sugerencia sugerencia-caso" : "sugerencia"}
                  onClick={() => (c.consulta ? onConsulta(c.consulta) : c.mapa && onMapa(c.mapa))}>
            <span className="sugerencia-icono" aria-hidden>
              <svg viewBox="0 0 24 24" width="20" height="20">{ICONOS[c.icono]}</svg>
            </span>
            <span className="sugerencia-texto">
              <small>{c.etiqueta}</small>
              <strong>{c.titulo}</strong>
              <span>{c.pregunta}</span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}

/** Primera pantalla sin agente: qué te preocupa (el problema) y quién pregunta (la persona). */
export function Inicio({ salud, sinApi, inicial, onBuscar, onMapa }: Props) {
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
      {/* un toque y se investiga: son casos ya probados, no hay nada que completar */}
      <Sugerencias salud={salud} onMapa={onMapa}
                   onConsulta={(x) => { if (!sinApi) onBuscar({ ...x, perfil: x.perfil || perfil }); }} />
      <Donar salud={salud} />
    </section>
  );
}
