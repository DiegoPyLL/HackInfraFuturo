import { useEffect, useReducer, useRef, useState } from "react";
import { investigar, salud as pedirSalud } from "./api";
import { AccionesVista, AclaracionVista } from "./componentes/Acciones";
import { Buscador } from "./componentes/Buscador";
import { Etapas, Fuentes } from "./componentes/Etapas";
import { FichaVista } from "./componentes/FichaVista";
import { Mapa } from "./componentes/Mapa";
import { PromesaVista, ProyectosVista } from "./componentes/Proyectos";
import { Simple } from "./componentes/Simple";
import { TableroVista } from "./componentes/Tablero";
import { INICIAL, reducir } from "./estado";
import type { Consulta, Marca, Salud, SensorRuido } from "./tipos";

export function App() {
  const [s, despachar] = useReducer(reducir, INICIAL);
  const [salud, setSalud] = useState<Salud>();
  const [sinApi, setSinApi] = useState(false);
  const control = useRef<AbortController | null>(null);
  const ultima = useRef<Consulta | null>(null);
  const [marca, setMarca] = useState<Marca>();
  const [forzar, setForzar] = useState<Partial<Consulta> & { n: number }>();

  // ?lugar=Buin&pregunta=…&perfil=vivo_aqui&lente=mar abre la consulta ya escrita y la corre (enlaces para la demo).
  const [inicial] = useState<Consulta>(() => {
    const q = new URLSearchParams(window.location.search);
    return { lugar: q.get("lugar") ?? "", pregunta: q.get("pregunta") ?? "", perfil: q.get("perfil") ?? "",
             lente: q.get("lente") ?? "" };
  });

  useEffect(() => {
    pedirSalud().then(setSalud).catch(() => setSinApi(true));
  }, []);

  const buscar = async (consulta: Consulta) => {
    ultima.current = consulta;
    setMarca(undefined);
    control.current?.abort();
    control.current = new AbortController();
    despachar({ tipo: "empezar" });
    try {
      await investigar(consulta, (e) => despachar({ tipo: "evento", e }), control.current.signal);
    } catch (err) {
      if ((err as Error).name !== "AbortError") despachar({ tipo: "fallo", mensaje: (err as Error).message });
    }
  };

  const autoCorrida = useRef(false);
  useEffect(() => {
    if (salud && inicial.lugar && inicial.pregunta && !autoCorrida.current) {
      autoCorrida.current = true;
      void buscar(inicial);
    }
  }, [salud]); // eslint-disable-line react-hooks/exhaustive-deps

  const corriendo = s.fase === "corriendo";

  // Aclaración: el perfil se elige sin perder la búsqueda (se vuelve a correr); el lugar es necesario para seguir.
  const aclarar = (valor: string) => {
    if (!s.aclaracion || !ultima.current) return;
    const cambio = { [s.aclaracion.campo]: valor };
    setForzar({ ...cambio, n: Date.now() });
    void buscar({ ...ultima.current, ...cambio });
  };
  const marcar = (m: Marca) => {
    setMarca(m);
    document.querySelector(".mapa")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  };
  return (
    <div className="app">
      <header className="cabecera">
        <div>
          <p className="marca">Agente investigador de zonas</p>
          <h1>¿Qué pasa en tu zona?</h1>
          <p className="bajada">
            Pregunta por cualquier lugar de Chile. Revisamos en vivo los planes reguladores, los permisos de edificación,
            las áreas de riesgo, los relaves y la prensa reciente; en Mejillones y Calbuco, también el SEIA, la SMA y la
            acuicultura. Te lo explicamos en simple, con fuentes, y te decimos a quién preguntar.
          </p>
        </div>
        <span className={salud?.ia ? "estado-ia estado-ia-ok" : "estado-ia"}>
          {sinApi ? "API apagada" : salud ? (salud.ia ? `IA: ${salud.modelo}` : "Sin IA: solo ficha") : "Conectando…"}
          {salud && (salud.firecrawl ? " · Firecrawl ✔" : " · sin Firecrawl")}
        </span>
      </header>

      {sinApi && (
        <p className="aviso">No hay conexión con la API local. Corre <code>pnpm dev</code> en <code>dashboard/</code> (levanta la API y la web).</p>
      )}

      <Buscador salud={salud} corriendo={corriendo} onBuscar={buscar} inicial={inicial} forzar={forzar} />

      {s.fase !== "inicio" && (
        <>
          <Etapas s={s} />
          {s.clasificacion && (
            <p className="motivo">
              <span className="sello sello-neutro">{s.clasificacion.con_ia ? "Identificado con IA" : "Identificado por reglas"}</span>
              {s.lente && (
                <span className="sello sello-lente" title={`Lente elegida por ${s.lente.motivo}`}>
                  <span aria-hidden>{s.lente.icono}</span> Lente {s.lente.nombre.toLowerCase()}
                </span>
              )}
              {s.clasificacion.motivo}
            </p>
          )}
          {s.aclaracion && <AclaracionVista a={s.aclaracion} onElegir={aclarar} deshabilitado={corriendo && s.aclaracion.bloquea} />}
          {s.error && <p className="aviso aviso-error">{s.error}</p>}
          {s.fuera && <section className="tarjeta"><p className="antetitulo">Fuera de alcance</p><p>{s.fuera}</p></section>}
          {!s.fuera && (
            <div className="rejilla">
              <div className="columna-principal">
                {(s.etapa >= 3 || s.respuesta) && <Simple r={s.respuesta} />}
                {s.proyectos && <ProyectosVista p={s.proyectos} onMarcar={marcar} />}
                {s.tablero && <TableroVista t={s.tablero} />}
                {s.promesa && <PromesaVista items={s.promesa} onMarcar={marcar} />}
                {s.acciones && <AccionesVista items={s.acciones} />}
                {s.ficha && <FichaVista ficha={s.ficha} />}
              </div>
              <aside className="columna-lateral">
                <Mapa lugar={s.lugar} ficha={s.ficha} proyectos={s.proyectos} marca={marca} ruido={(s.tablero?.tablero?.find(c => c.dimension === "ruido")?.extra?.sensores as SensorRuido[]) || undefined} />
                <Fuentes fuentes={s.fuentes} />
                {s.fin && (
                  <p className="nota">
                    Listo en {s.fin.segundos.toLocaleString("es-CL")} s · {s.fin.uso.busquedas} búsquedas web ·{" "}
                    {(s.fin.uso.entrada + s.fin.uso.salida).toLocaleString("es-CL")} tokens
                  </p>
                )}
              </aside>
            </div>
          )}
        </>
      )}
      <footer className="pie">
        Datos públicos: GeoIDE (MINVU), INE, Sernageomin, SEIA, SMA, SUBPESCA, MMA y OpenStreetMap. La prensa se marca
        como no oficial.
        Cada cita se verifica con código contra su fuente.
      </footer>
    </div>
  );
}
