import { lazy, Suspense, useCallback, useEffect, useMemo, useReducer, useRef, useState, type ReactNode } from "react";
import { investigar, mapaConfig, salud as pedirSalud } from "./api";
import { AccionesVista, AclaracionVista } from "./componentes/Acciones";
import { BarraConsulta } from "./componentes/BarraConsulta";
import { ControlAfectacion } from "./componentes/ControlAfectacion";
import { FichaVista } from "./componentes/FichaVista";
import { Inicio } from "./componentes/Inicio";
import { Mapa } from "./componentes/Mapa";
import { PromesaVista, ProyectosVista } from "./componentes/Proyectos";
import { Desplegable, Recorrido } from "./componentes/Recorrido";
import { Simple } from "./componentes/Simple";
import { TableroVista } from "./componentes/Tablero";
import { INICIAL, reducir } from "./estado";
import type { Consulta, EscenarioId, MapaConfig, Marca, Salud } from "./tipos";

// CesiumJS pesa ~3 MB: el globo se carga aparte, después de la primera pantalla.
const Globo = lazy(() => import("./globo/Globo"));

/** Una sección de detalle, cerrada hasta que la persona la abre. */
function Pliegue({ titulo, resumen, children }: { titulo: string; resumen?: string; children: ReactNode }) {
  const [abierto, setAbierto] = useState(false);
  return (
    <section className="pliegue">
      <button type="button" className="pliegue-cabeza" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
        <span className="pliegue-titulo">{titulo}</span>
        {resumen && <span className="pliegue-resumen">{resumen}</span>}
        <svg className="pliegue-flecha" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
      <Desplegable abierto={abierto}><div className="pliegue-cuerpo">{children}</div></Desplegable>
    </section>
  );
}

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
  const [escenario, setEscenario] = useState<EscenarioId>("hoy");
  const [hora, setHora] = useState(0);

  // ?lugar=Buin&pregunta=…&perfil=vivo_aqui&lente=mar abre la consulta ya escrita y la corre (enlaces para la demo).
  const [inicial] = useState<Consulta>(() => {
    const q = new URLSearchParams(window.location.search);
    return { lugar: q.get("lugar") ?? "", pregunta: q.get("pregunta") ?? "", perfil: q.get("perfil") ?? "",
             lente: q.get("lente") ?? "" };
  });
  // Con ?lugar=…&pregunta=… (el botón del chat) se salta la portada: la consulta ya viene escrita.
  const [consulta, setConsulta] = useState<Consulta | null>(() => (inicial.lugar && inicial.pregunta ? inicial : null));
  // Lo que precarga la portada: la URL la primera vez; vacío después de «Nueva consulta».
  const [semilla, setSemilla] = useState<Consulta>(inicial);

  useEffect(() => {
    pedirSalud().then(setSalud).catch(() => setSinApi(true));
    mapaConfig().then(setConfig).catch(() => setConfig({ proveedor: "osm", google_key: null, cesium_token: null }));
  }, []);

  const buscar = async (consulta: Consulta) => {
    ultima.current = consulta;
    setConsulta(consulta);
    setPanel(true);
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

  // Cada afectación nueva parte en «hoy» y en la hora actual del viento.
  useEffect(() => {
    setEscenario("hoy");
    setHora(s.afectacion?.viento?.ahora ?? 0);
  }, [s.afectacion]);

  const corriendo = s.fase === "corriendo";
  const enInicio = !consulta;

  const nuevaConsulta = () => {
    control.current?.abort();
    ultima.current = null;
    setConsulta(null);
    setSemilla({ lugar: "", pregunta: "", perfil: consulta?.perfil ?? "", lente: "" });
    setMarca(undefined);
    if (window.location.search) window.history.replaceState(null, "", window.location.pathname);
    despachar({ tipo: "reiniciar" });
  };

  const aclarar = (valor: string) => {
    if (!s.aclaracion || !ultima.current) return;
    const cambio = { [s.aclaracion.campo]: valor };
    void buscar({ ...ultima.current, ...cambio });
  };
  const marcar = useCallback((m: Marca) => setMarca({ ...m, id: `${m.id}:${Date.now()}` }), []);

  const precargas = useMemo(() => Object.values(salud?.precargas ?? {}), [salud]);
  const elegirPrecarga = useCallback((slug: string) => {
    const p = salud?.precargas[slug];
    const ejemplo = salud?.ejemplos.find((x) => x.lugar.toLowerCase() === p?.comuna.toLowerCase());
    if (!p) return;
    const consulta = ejemplo ?? { lugar: p.comuna, pregunta: salud!.lentes[p.lente].pregunta, perfil: "vivo_aqui", lente: p.lente };
    void buscar(consulta);
  }, [salud]); // eslint-disable-line react-hooks/exhaustive-deps

  const verEstaciones = () => {
    const es = s.afectacion?.aire?.estaciones ?? [];
    if (!es.length) return;
    marcar({ id: "sinca", nombre: "Estaciones SINCA", lat: es.reduce((a, e) => a + e.lat, 0) / es.length,
             lon: es.reduce((a, e) => a + e.lon, 0) / es.length, distancia: 9000 });
  };

  const hayPluma = !!s.afectacion?.fuentes.length;

  const perfilNombre = consulta?.perfil ? salud?.perfiles[consulta.perfil] : undefined;
  const fuentesListas = Object.values(s.fuentes).length;

  return (
    <div className={enInicio ? "app-globo en-inicio" : "app-globo"}>
      <div className="globo">
        {config && !sinGlobo && (
          <Suspense fallback={<div className="globo-cargando">Cargando el globo…</div>}>
            <Globo config={config} lugar={s.lugar} proyectos={s.proyectos} afectacion={s.afectacion}
                   escenario={escenario} hora={hora} marca={marca} precargas={precargas} onPrecarga={elegirPrecarga}
                   onModo={setModo} onFallo={setSinGlobo} inactivo={enInicio} />
          </Suspense>
        )}
        {sinGlobo && (
          <div className="globo-respaldo">
            <p className="aviso">El globo 3D no pudo abrir ({sinGlobo}). Queda el mapa plano.</p>
            <Mapa lugar={s.lugar} ficha={s.ficha} proyectos={s.proyectos} marca={marca} />
          </div>
        )}
        <div className="globo-velo" aria-hidden />
      </div>

      {enInicio ? (
        <main className="capa-inicio">
          <Inicio salud={salud} sinApi={sinApi} inicial={semilla} onBuscar={buscar} />
        </main>
      ) : (
        <>
          <BarraConsulta consulta={consulta} lugar={s.lugar?.nombre} perfil={s.clasificacion?.perfil_nombre ?? perfilNombre}
                         onNueva={nuevaConsulta} />

          <aside className={panel ? "panel abierto" : "panel"} aria-label="Lo que encontramos">
            <button type="button" className="panel-asa" onClick={() => setPanel(!panel)} aria-expanded={panel}
                    aria-label={panel ? "Ocultar el panel" : "Mostrar el panel"}>
              <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
                <path d={panel ? "M9 6l6 6-6 6" : "M15 6l-6 6 6 6"} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              {!panel && <span>Resultados</span>}
            </button>
            <div className="panel-contenido" hidden={!panel}>
              {sinApi && <p className="aviso">No hay conexión con la API. Corre <code>pnpm dev</code> en <code>dashboard/</code>.</p>}
              <Recorrido s={s} aclaracion={s.aclaracion &&
                <AclaracionVista a={s.aclaracion} onElegir={aclarar} deshabilitado={corriendo && s.aclaracion.bloquea} />} />
              {s.error && <p className="aviso aviso-error">{s.error}</p>}
              {s.fuera && <section className="tarjeta"><p className="antetitulo">Fuera de alcance</p><p>{s.fuera}</p></section>}
              {!s.fuera && (
                <>
                  {(s.etapa >= 3 || s.respuesta) && <Simple r={s.respuesta} />}
                  {s.acciones && <AccionesVista items={s.acciones} />}
                  {(s.tablero || s.proyectos || s.promesa?.length || s.ficha) && (
                    <div className="pliegues">
                      {s.tablero && (
                        <Pliegue titulo="Calidad de vida"
                                 resumen={`${s.tablero.tablero.filter((c) => c.certeza !== "sin_dato").length} de ${s.tablero.tablero.length} con dato`}>
                          <TableroVista t={s.tablero} onAire={s.afectacion?.aire ? verEstaciones : undefined} />
                        </Pliegue>
                      )}
                      {s.proyectos && (
                        <Pliegue titulo="Proyectos cerca" resumen={`${s.proyectos.total.toLocaleString("es-CL")}`}>
                          <ProyectosVista p={s.proyectos} onMarcar={marcar} />
                        </Pliegue>
                      )}
                      {!!s.promesa?.length && (
                        <Pliegue titulo="Lo que prometieron" resumen={`${s.promesa.length} empresas`}>
                          <PromesaVista items={s.promesa} onMarcar={marcar} />
                        </Pliegue>
                      )}
                      {s.ficha && (
                        <Pliegue titulo="Ficha completa" resumen={`${s.ficha.datos.length} datos · ${fuentesListas} fuentes`}>
                          <FichaVista ficha={s.ficha} />
                        </Pliegue>
                      )}
                    </div>
                  )}
                </>
              )}
            </div>
          </aside>
        </>
      )}

      {!enInicio && hayPluma && s.afectacion && (
        <ControlAfectacion a={s.afectacion} escenario={escenario} onEscenario={setEscenario} hora={hora} onHora={setHora}
                           fondoOscuro={modo !== "osm"} />
      )}
    </div>
  );
}
