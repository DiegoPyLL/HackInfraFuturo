import { lazy, Suspense, useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";
import { investigar, mapaConfig, salud as pedirSalud } from "./api";
import { AccionesVista, AclaracionVista } from "./componentes/Acciones";
import { Buscador } from "./componentes/Buscador";
import { ControlAfectacion } from "./componentes/ControlAfectacion";
import { Etapas, Fuentes } from "./componentes/Etapas";
import { FichaVista } from "./componentes/FichaVista";
import { Mapa } from "./componentes/Mapa";
import { PromesaVista, ProyectosVista } from "./componentes/Proyectos";
import { Simple } from "./componentes/Simple";
import { TableroVista } from "./componentes/Tablero";
import { INICIAL, reducir } from "./estado";
import type { Consulta, EscenarioId, MapaConfig, Marca, Salud, SensorRuido } from "./tipos";

// CesiumJS pesa ~3 MB: el globo se carga aparte, después de la primera pantalla.
const Globo = lazy(() => import("./globo/Globo"));

const NOMBRE_GLOBO: Record<MapaConfig["proveedor"], string> = {
  google3d: "Google 3D", ion: "Cesium ion · terreno y edificios OSM", osm: "OpenStreetMap",
};

export function App() {
  const [s, despachar] = useReducer(reducir, INICIAL);
  const [salud, setSalud] = useState<Salud>();
  const [sinApi, setSinApi] = useState(false);
  const [config, setConfig] = useState<MapaConfig>();
  const [modo, setModo] = useState<MapaConfig["proveedor"]>();
  const [sinGlobo, setSinGlobo] = useState("");
  const [panel, setPanel] = useState(true);
  const control = useRef<AbortController | null>(null);
  const ultima = useRef<Consulta | null>(null);
  const [marca, setMarca] = useState<Marca>();
  const [forzar, setForzar] = useState<Partial<Consulta> & { n: number }>();
  const [escenario, setEscenario] = useState<EscenarioId>("hoy");
  const [hora, setHora] = useState(0);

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
  const verEstaciones = useCallback((estacion: string) => {
    if (!s.lugar) return;
    setEscenario("hoy");
    const coords = { lat: s.lugar.lat, lon: s.lugar.lon };
    despachar({ tipo: "evento", e: { evento: "etapa", etapa: 1, titulo: "Ver estaciones" } });
  }, [s.lugar]);

  // ?lugar=Buin&pregunta=…&perfil=vivo_aqui&lente=mar abre la conversación con esa pregunta (enlaces para la demo).
  const [inicial] = useState<Consulta>(() => {
    const q = new URLSearchParams(window.location.search);
    return { lugar: q.get("lugar") ?? "", pregunta: q.get("pregunta") ?? "", perfil: q.get("perfil") ?? "",
             lente: q.get("lente") ?? "" };
  });

  return (
    <div className="app-globo">
      <div className="globo">
        {config && !sinGlobo && (
          <Suspense fallback={<div className="globo-cargando">Cargando el globo…</div>}>
            <Globo config={config} lugar={s.lugar} proyectos={s.proyectos} afectacion={s.afectacion}
                   escenario={escenario} hora={hora} marca={marca} precargas={precargas} onPrecarga={elegirPrecarga}
                   onModo={setModo} onFallo={setSinGlobo} />
          </Suspense>
        )}
        {sinGlobo && (
          <div className="globo-respaldo">
            <p className="aviso">El globo 3D no pudo abrir ({sinGlobo}). Queda el mapa plano.</p>
            <Mapa lugar={s.lugar} ficha={s.ficha} proyectos={s.proyectos} marca={marca} ruido={(s.tablero?.tablero?.find(c => c.dimension === "ruido")?.extra?.sensores as SensorRuido[]) || undefined} />
          </div>
        )}
      </div>

      <header className="barra-superior">
        <div className="barra-titulo">
          <p className="marca">Agente investigador de zonas</p>
          <h1>¿Qué pasa en tu zona?</h1>
        </div>
        <Buscador salud={salud} corriendo={corriendo} onBuscar={buscar} inicial={inicial} forzar={forzar} />
        <div className="barra-estado">
          <span className={salud?.ia ? "estado-ia estado-ia-ok" : "estado-ia"}>
            {sinApi ? "API apagada" : salud ? (salud.ia ? `IA: ${salud.modelo}` : "Sin IA: solo ficha") : "Conectando…"}
          </span>
          {modo && <span className="estado-ia">Globo: {NOMBRE_GLOBO[modo]}</span>}
        </div>
      </header>

      {sinApi && (
        <p className="aviso aviso-flotante">
          No hay conexión con la API local. Corre <code>pnpm dev</code> en <code>dashboard/</code> (levanta la API y la web).
        </p>
      )}

      {s.fase === "inicio" && !sinApi && (
        <p className="pista-inicio tarjeta">
          Toca una zona naranja del globo o escribe un lugar arriba. En Mejillones verás de dónde sale lo que se respira.
        </p>
      )}

      {s.fase !== "inicio" && (
        <aside className={panel ? "panel abierto" : "panel"} aria-label="Lo que encontramos">
          <button type="button" className="panel-asa" onClick={() => setPanel(!panel)} aria-expanded={panel}>
            {panel ? "Ocultar ›" : "‹ Detalle"}
          </button>
          {panel && (
            <div className="panel-contenido">
              <Etapas s={s} />
              {s.clasificacion && (
                <p className="motivo">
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
                    {s.tablero && <TableroVista t={s.tablero} onAire={s.afectacion?.aire ? verEstaciones : undefined} />}
                    {s.proyectos && <ProyectosVista p={s.proyectos} onMarcar={marcar} />}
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
            </div>
          )}
        </aside>
      )}

      {hayPluma && s.afectacion && (
        <ControlAfectacion a={s.afectacion} escenario={escenario} onEscenario={setEscenario} hora={hora} onHora={setHora}
                           fondoOscuro={modo !== "osm"} />
      )}
    </div>
  );
}