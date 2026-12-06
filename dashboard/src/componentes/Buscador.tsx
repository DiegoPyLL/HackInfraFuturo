import { useEffect, useState } from "react";
import type { Consulta, Salud } from "../tipos";

const PERFILES: [string, string][] = [
  ["", "Sin perfil"], ["vivo_aqui", "Vivo aquí"], ["trabajo_aqui", "Trabajo aquí"], ["busco_vivir", "Busco dónde vivir"],
  ["construyo", "Construyo o invierto"], ["municipio", "Municipio"],
];

interface Props {
  salud?: Salud;
  corriendo: boolean;
  onBuscar: (c: Consulta) => void;
  inicial?: Consulta;
  /** Lo que elige la persona en una aclaración (perfil o lugar) vuelve al buscador. */
  forzar?: Partial<Consulta> & { n: number };
}

export function Buscador({ salud, corriendo, onBuscar, inicial, forzar }: Props) {
  const [lugar, setLugar] = useState(inicial?.lugar || "Buin");
  const [pregunta, setPregunta] = useState(inicial?.pregunta || "¿Qué van a construir cerca de mi casa?");
  const [perfil, setPerfil] = useState(inicial?.lugar ? inicial.perfil : "vivo_aqui");
  const [lente, setLente] = useState(inicial?.lente ?? "");

  useEffect(() => {
    if (!forzar) return;
    if (forzar.perfil !== undefined) setPerfil(forzar.perfil);
    if (forzar.lugar !== undefined) setLugar(forzar.lugar);
  }, [forzar]);

  const enviar = (e?: React.FormEvent) => {
    e?.preventDefault();
    if (pregunta.trim() && !corriendo) onBuscar({ lugar: lugar.trim(), pregunta: pregunta.trim(), perfil, lente });
  };

  const lentes: [string, string][] = [["", "Automática"],
    ...Object.entries(salud?.lentes ?? {}).map(([id, l]) => [id, `${l.icono} ${l.nombre}`] as [string, string])];

  return (
    <form className="buscador tarjeta" onSubmit={enviar}>
      <div className="buscador-campos">
        <label className="campo campo-lugar">
          <span>Lugar</span>
          <input value={lugar} onChange={(e) => setLugar(e.target.value)} maxLength={200}
                 placeholder="Dirección, sector o comuna" />
        </label>
        <label className="campo campo-pregunta">
          <span>Tu pregunta</span>
          <input value={pregunta} onChange={(e) => setPregunta(e.target.value)} maxLength={500}
                 placeholder="¿Qué van a construir cerca de mi casa?" />
        </label>
        <button className="boton-principal" type="submit" disabled={corriendo || !pregunta.trim()}>
          {corriendo ? "Investigando…" : "Investigar"}
        </button>
      </div>
      <details className="buscador-pie">
        <summary>Perfil, lente y ejemplos</summary>
        <div className="buscador-opciones">
          <div className="segmentos" role="radiogroup" aria-label="¿Quién pregunta? (opcional)">
            {PERFILES.map(([id, nombre]) => (
              <button key={id} type="button" role="radio" aria-checked={perfil === id}
                      className={perfil === id ? "segmento activo" : "segmento"} onClick={() => setPerfil(id)}>
                {nombre}
              </button>
            ))}
          </div>
          {lentes.length > 1 && (
            <div className="segmentos" role="radiogroup" aria-label="Lente">
              {lentes.map(([id, nombre]) => (
                <button key={id} type="button" role="radio" aria-checked={lente === id}
                        className={lente === id ? "segmento activo" : "segmento"} onClick={() => setLente(id)}>
                  {nombre}
                </button>
              ))}
            </div>
          )}
        </div>
        {salud && (
          <div className="ejemplos">
            <span>Prueba:</span>
            {salud.ejemplos.map((x) => (
              <button key={x.lugar + x.pregunta} type="button" className="chip" disabled={corriendo}
                      onClick={() => { setLugar(x.lugar); setPregunta(x.pregunta); setPerfil(x.perfil); setLente(x.lente ?? ""); }}>
                {x.lente ? `${salud.lentes[x.lente as keyof Salud["lentes"]]?.icono ?? ""} ` : ""}{x.lugar.split(",")[0]} · {x.pregunta}
              </button>
            ))}
          </div>
        )}
      </details>
    </form>
  );
}
