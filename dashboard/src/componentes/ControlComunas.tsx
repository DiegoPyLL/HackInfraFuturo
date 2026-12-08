import { useEffect, useMemo, useRef, useState } from "react";
import { comunas as pedirComunas } from "../api";
import { centro, cuantas, type Delimitar, enlaceIndice, escalaDe, estilos, lectura, palabras, percentil, RANGOS, sinTildes, textoValor } from "../comunas";
import type { CapaComunas, ComunasMapa, FeatureComuna, IndicadorComunas, Marca, PropsComuna } from "../tipos";
import { fechaCorta, miles } from "./comun";

import { AsaHoja } from "./AsaHoja";

/** Dónde se compara: "" es la región de la comuna consultada, "todas" es todo Chile, o el código de una región ("05"). */
type Ambito = string;
/** Las regiones de norte a sur (el código no las ordena así: Arica es la 15 y Ñuble la 16). */
const NORTE_A_SUR = ["15", "01", "02", "03", "04", "05", "13", "06", "07", "16", "08", "09", "14", "10", "11", "12"];
/** El nombre oficial de tres regiones no cabe en el selector: ahí va el que usa la gente. */
const NOMBRE_CORTO: Record<string, string> = { "06": "O'Higgins", "11": "Aysén", "12": "Magallanes" };

/** Abrir la comparación ya armada: las comunas de la región de `comuna`, pintadas según `indicador`. `n` cambia en cada pedido. */
export interface PedidoComunas { comuna: string; indicador: string; n: number }

interface Props {
  /** Un caso de la portada pide una comparación concreta (componentes/Inicio.tsx). */
  pedido?: PedidoComunas;
  /** Comuna consultada: define la región por omisión y se marca con borde grueso. */
  comuna?: string;
  oscuro: boolean;
  abierto: boolean;
  onAbrir: (abierto: boolean) => void;
  onCapa: (capa: CapaComunas | null) => void;
  onIr: (m: Marca) => void;
}

/**
 * Comparar comunas (#128): pinta las comunas en el globo según un indicador del índice comparativo (percentil
 * nacional) y deja delimitar cuáles se ven: todas, las 5 mejores, las 5 peores o un rango de percentil.
 */
export function ControlComunas({ comuna, pedido, oscuro, abierto, onAbrir, onCapa, onIr }: Props) {
  const [activa, setActiva] = useState(false);
  const [elegido, setAmbito] = useState<Ambito>("");
  // sin comuna consultada (el mapa abierto desde la portada) no hay «su región»: se parte por todo Chile
  const ambito: Ambito = elegido || (comuna ? "" : "todas");
  const [indicadorId, setIndicadorId] = useState("dim:seguridad");
  const [delimitar, setDelimitar] = useState<Delimitar>("todas");
  const [rango, setRango] = useState<[number, number]>([0, 100]);
  const [datos, setDatos] = useState<Record<string, ComunasMapa>>({});
  const [error, setError] = useState("");

  // Al cambiar de lugar (otra pestaña, otra consulta) el color de las comunas se apaga: era de la comparación anterior
  // y taparía el lugar nuevo. Cuando la comuna recién llega (antes no había), no se toca.
  const comunaAnterior = useRef(comuna);
  useEffect(() => {
    if (comunaAnterior.current && comuna !== comunaAnterior.current) { setActiva(false); setAmbito(""); }
    comunaAnterior.current = comuna;
  }, [comuna]);

  // Un pedido deja la comparación lista: la región de esa comuna, pintada con ese indicador y sin recortes
  useEffect(() => {
    if (!pedido) return;
    setAmbito("");
    setIndicadorId(pedido.indicador);
    setDelimitar("todas");
    setActiva(true);
  }, [pedido?.n]); // eslint-disable-line react-hooks/exhaustive-deps

  const clave = ambito === "" ? `comuna:${comuna ?? ""}` : ambito === "todas" ? "todas" : `region:${ambito}`;
  const mapa = datos[clave];
  useEffect(() => {
    if (!activa || mapa) return;
    let vivo = true;
    setError("");
    pedirComunas(ambito === "" ? { comuna: comuna! } : { region: ambito })
      .then((m) => { if (vivo) setDatos((d) => ({ ...d, [clave]: m })); })
      .catch((e: Error) => { if (vivo) setError(e.message); });
    return () => { vivo = false; };
  }, [activa, mapa, ambito, comuna, clave]);

  const indicador: IndicadorComunas | undefined = mapa?.indicadores.find((i) => i.id === indicadorId) ?? mapa?.indicadores[0];
  const resultado = useMemo(
    () => (mapa?.disponible && indicador ? estilos(mapa.geojson.features, indicador, delimitar, rango, oscuro) : null),
    [mapa, indicador, delimitar, rango, oscuro]);
  const propia = useMemo(() => {
    const k = sinTildes(comuna ?? "");
    return mapa?.geojson.features.find((f) => sinTildes(f.properties.comuna) === k)?.properties.cut ?? "";
  }, [mapa, comuna]);

  const capa = useMemo<CapaComunas | null>(() => (
    activa && mapa?.disponible && indicador && resultado
      ? { features: mapa.geojson.features, estilo: resultado.estilo, indicador, propia,
          ambito: mapa.region_nombre, palabras: palabras(indicador), contornos: mapa.contornos,
          dimensiones: mapa.indicadores.filter((i) => i.tipo === "dimension").map((i) => ({ clave: i.id.slice(4), nombre: i.nombre })) }
      : null), [activa, mapa, indicador, resultado, propia]);
  useEffect(() => { onCapa(capa); }, [capa, onCapa]);
  useEffect(() => () => onCapa(null), [onCapa]); // al salir (nueva consulta, reporte conjunto) el globo las saca

  const p = indicador ? palabras(indicador) : { mejor: "mejor ubicadas", peor: "peor ubicadas" };
  const grupos = useMemo(() => {
    const inds = mapa?.indicadores ?? [];
    return [["Resumen", inds.filter((i) => i.tipo === "total")], ["Por dimensión", inds.filter((i) => i.tipo === "dimension")],
            ["Por indicador", inds.filter((i) => i.tipo === "indicador" && i.grupo !== "precio")],
            ["Precio de la vivienda (no entra al índice)", inds.filter((i) => i.grupo === "precio")]] as const;
  }, [mapa]);
  const porCut = useMemo(() => new Map((mapa?.geojson.features ?? []).map((f) => [f.properties.cut, f])), [mapa]);
  const ir = (x: PropsComuna) => {
    const f = porCut.get(x.cut) as FeatureComuna | undefined;
    if (f) onIr({ id: `comuna:${x.cut}`, nombre: x.comuna, ...centro(f) });
  };
  const enRegion = ambito !== "todas" && mapa?.region_nombre ? ` de ${mapa.region_nombre}` : " del país";
  // la lista de regiones viene en cualquier respuesta; la de la comuna consultada va marcada como «tu región»
  const regiones = [...(mapa?.regiones ?? [])].sort((a, b) => NORTE_A_SUR.indexOf(a.cut_reg) - NORTE_A_SUR.indexOf(b.cut_reg));
  const regionPropia = datos[`comuna:${comuna ?? ""}`]?.region ?? "";
  const regionVista = ambito === "" ? mapa?.region ?? "" : ambito;
  const k = resultado ? cuantas(resultado.orden.length) : 0;
  const escala = escalaDe(indicador, oscuro);

  const fila = (x: PropsComuna) => (
    <li key={x.cut}>
      <button type="button" className="comuna-fila" onClick={() => ir(x)}>
        <span className="punto" style={{ background: resultado?.estilo[x.cut]?.color ?? "transparent" }} aria-hidden />
        <span className="comuna-nombre">{x.comuna}{x.cut === propia ? " · tu comuna" : ""}</span>
        <span className="comuna-dato">{indicador && textoValor(x, indicador)}</span>
        <small>p{miles(indicador ? percentil(x, indicador) : 0)}</small>
      </button>
    </li>
  );

  return (
    <section className="control-capas control-comunas" aria-label="Comparar comunas">
      <button type="button" className={activa ? "control-capas-asa activa" : "control-capas-asa"} aria-expanded={abierto}
              aria-controls="lista-comunas" onClick={() => { if (!abierto && !activa) setActiva(true); onAbrir(!abierto); }}>
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15M15 6v15" fill="none" stroke="currentColor" strokeWidth="1.8"
                strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        Comunas {activa && indicador && <small>{indicador.nombre.split(" (")[0]}</small>}
      </button>
      {abierto && (
        <div id="lista-comunas" className="control-capas-lista">
          <AsaHoja onCerrar={() => onAbrir(false)} />
          <label className="capa-interruptor">
            <input type="checkbox" checked={activa} onChange={() => setActiva(!activa)} />
            <span className="capa-texto">
              <span className="capa-titulo">Pintar las comunas en el globo</span>
              <small>Percentil frente a las comunas del país con dato: {lectura(indicador)}</small>
            </span>
          </label>
          {error && <p className="aviso aviso-error">No se pudieron cargar las comunas: {error}</p>}
          {activa && !mapa && !error && <p className="nota">Cargando las comunas…</p>}
          {mapa && !mapa.disponible && <p className="aviso">{mapa.motivo ?? "No hay comunas precargadas para este lugar."}</p>}
          {mapa?.disponible && indicador && resultado && (
            <>
              <label className="campo-comunas">
                <span>Qué comparar</span>
                {/* el selector se ve como un botón: en el celular pasaba por un campo de texto y no se notaba que se podía cambiar */}
                <span className="selector">
                <select value={indicador.id} onChange={(e) => setIndicadorId(e.target.value)}>
                  {grupos.map(([titulo, lista]) => lista.length > 0 && (
                    <optgroup key={titulo} label={titulo}>
                      {lista.map((i) => <option key={i.id} value={i.id}>{i.nombre}</option>)}
                    </optgroup>
                  ))}
                </select>
                  <span className="selector-accion" aria-hidden>
                    Cambiar
                    <svg viewBox="0 0 24 24" width="14" height="14"><path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
                  </span>
                </span>
              </label>
              <label className="campo-comunas">
                <span>Dónde</span>
                <span className="selector">
                  {/* cualquier región del país o todo Chile; elegir la de la comuna consultada vuelve a «su región» */}
                  <select value={regionVista} aria-label="Región que se compara"
                          onChange={(e) => setAmbito(comuna && e.target.value === regionPropia ? "" : e.target.value)}>
                    <option value="todas">Todo Chile</option>
                    <optgroup label="Regiones, de norte a sur">
                      {regiones.map((r) => (
                        <option key={r.cut_reg} value={r.cut_reg}>{NOMBRE_CORTO[r.cut_reg] ?? r.region}{r.cut_reg === regionPropia ? " · tu región" : ""}</option>
                      ))}
                    </optgroup>
                  </select>
                  <span className="selector-accion" aria-hidden>
                    Cambiar
                    <svg viewBox="0 0 24 24" width="14" height="14"><path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
                  </span>
                </span>
              </label>
              <div className="segmentos" role="radiogroup" aria-label="Delimitar las comunas">
                {([["todas", "Todas"], ["mejores", `${k} ${p.mejor}`], ["peores", `${k} ${p.peor}`],
                   ["rango", "Rango"]] as const).map(([id, texto]) => (
                  <button key={id} type="button" role="radio" aria-checked={delimitar === id}
                          className={delimitar === id ? "segmento activo" : "segmento"} onClick={() => setDelimitar(id)}>
                    {texto}
                  </button>
                ))}
              </div>
              {delimitar === "rango" && (
                <div className="rango-comunas">
                  <label>Desde el percentil <strong>{rango[0]}</strong>
                    <input type="range" min={0} max={100} step={5} value={rango[0]}
                           onChange={(e) => setRango([Math.min(Number(e.target.value), rango[1]), rango[1]])} />
                  </label>
                  <label>hasta el <strong>{rango[1]}</strong>
                    <input type="range" min={0} max={100} step={5} value={rango[1]}
                           onChange={(e) => setRango([rango[0], Math.max(Number(e.target.value), rango[0])])} />
                  </label>
                </div>
              )}
              <figure className="leyenda-comunas" aria-label="Leyenda: percentil nacional">
                <div className="leyenda-pasos">
                  {escala.map((c, i) => (
                    <span key={c} className="leyenda-paso">
                      <span className="leyenda-color" style={{ background: c }} aria-hidden />
                      <small>{RANGOS[i]}</small>
                    </span>
                  ))}
                  <span className="leyenda-paso">
                    <span className="leyenda-color leyenda-sin-dato" aria-hidden />
                    <small>sin dato</small>
                  </span>
                </div>
                <figcaption>
                  <span>← {p.peor} del país</span><span>{p.mejor} →</span>
                </figcaption>
              </figure>
              <div className="ranking-comunas">
                <div>
                  <h4>Las {k} {p.mejor}{enRegion}</h4>
                  <ol>{resultado.orden.slice(0, k).map(fila)}</ol>
                </div>
                <div>
                  <h4>Las {k} {p.peor}{enRegion}</h4>
                  <ol>{(k ? resultado.orden.slice(-k) : []).reverse().map(fila)}</ol>
                </div>
              </div>
              <small className="dato-fuente">
                {indicador.fuente}{indicador.fecha ? ` · ${fechaCorta(indicador.fecha)}` : ""}
                {resultado.sinDato.length > 0 && ` · ${resultado.sinDato.length} sin dato`}
                {indicador.tipo !== "indicador" && " · promedio de percentiles de sus indicadores (Censo 2024, CEAD, RETC, SINIM y MINSAL)"}
              </small>
              {indicador.advertencia && <small className="dato-advertencia">{indicador.advertencia}</small>}
              <a className="enlace-indice" href={enlaceIndice(comuna)} target="_blank" rel="noreferrer">
                ¿Cómo se calcula el puntaje? Cada paso, con datos reales →
              </a>
            </>
          )}
        </div>
      )}
    </section>
  );
}
