import { useEffect, useMemo, useRef, useState } from "react";
import { clima as pedirClima, comunas as pedirComunas } from "../api";
import { escalaClima, estilosClima, type FiltroClima, nombreDia, rangosClima, SEMANA, textoClima, tituloRanking,
         topeUmbral, umbralInicial, valorClima } from "../clima";
import { centro, sinTildes } from "../comunas";
import type { CapaComunas, ClimaMapa, ComunasMapa, FeatureComuna, Marca } from "../tipos";
import { miles } from "./comun";
import { AsaHoja } from "./AsaHoja";

type Ambito = "todas" | "region";

interface Props {
  /** Comuna consultada: se marca con borde grueso y define la región si se elige «solo mi región». */
  comuna?: string;
  oscuro: boolean;
  abierto: boolean;
  onAbrir: (abierto: boolean) => void;
  onCapa: (capa: CapaComunas | null) => void;
  onIr: (m: Marca) => void;
}

/**
 * Clima (filtro del globo): pinta las comunas de todo Chile según el pronóstico de Open-Meteo para el día elegido
 * (o los próximos 7 días) y deja quedarse solo con las que pasan un umbral, por ejemplo «lluvia desde 50 %».
 */
export function ControlClima({ comuna, oscuro, abierto, onAbrir, onCapa, onIr }: Props) {
  const [activa, setActiva] = useState(false);
  const [ambito, setAmbito] = useState<Ambito>("todas");
  const [variableId, setVariableId] = useState("lluvia_prob");
  const [dia, setDia] = useState(0);
  const [filtro, setFiltro] = useState<FiltroClima>("todas");
  const [umbral, setUmbral] = useState(50);
  const [pronostico, setPronostico] = useState<ClimaMapa>();
  const [geo, setGeo] = useState<Record<string, ComunasMapa>>({});
  const [error, setError] = useState("");

  const claveGeo = ambito === "todas" ? "todas" : `comuna:${comuna ?? ""}`;
  const mapaGeo = geo[claveGeo];
  useEffect(() => {
    if (!activa) return;
    let vivo = true;
    setError("");
    if (!pronostico) pedirClima().then((m) => { if (vivo) setPronostico(m); }).catch((e: Error) => { if (vivo) setError(e.message); });
    if (!mapaGeo && (ambito === "todas" || comuna)) {
      pedirComunas(ambito === "todas" ? { region: "todas" } : { comuna: comuna! })
        .then((m) => { if (vivo) setGeo((g) => ({ ...g, [claveGeo]: m })); })
        .catch((e: Error) => { if (vivo) setError(e.message); });
    }
    return () => { vivo = false; };
  }, [activa, pronostico, mapaGeo, ambito, comuna, claveGeo]);

  // al cambiar de lugar, si se veía «solo la región», vuelve a todo Chile en vez de quedarse con la región vieja
  const comunaAnterior = useRef(comuna);
  useEffect(() => {
    if (comunaAnterior.current && comuna !== comunaAnterior.current) setAmbito("todas");
    comunaAnterior.current = comuna;
  }, [comuna]);

  const variable = pronostico?.variables.find((v) => v.id === variableId) ?? pronostico?.variables[0];
  const features = mapaGeo?.geojson.features;
  const resultado = useMemo(
    () => (pronostico?.disponible && variable && features ? estilosClima(features, pronostico, variable, dia, filtro, umbral, oscuro) : null),
    [pronostico, variable, features, dia, filtro, umbral, oscuro]);
  const propia = useMemo(() => {
    const k = sinTildes(comuna ?? "");
    return features?.find((f) => sinTildes(f.properties.comuna) === k)?.properties.cut ?? "";
  }, [features, comuna]);

  const capa = useMemo<CapaComunas | null>(() => (
    activa && pronostico && variable && features && resultado && mapaGeo?.indicadores[0]
      ? { features, estilo: resultado.estilo, propia, ambito: mapaGeo.region_nombre, dimensiones: [],
          palabras: { mejor: "más", peor: "menos" },
          indicador: { ...mapaGeo.indicadores[0], id: `clima:${variable.id}`, tipo: "indicador",
                       nombre: `${variable.nombre} · ${nombreDia(pronostico.fechas, dia)}`, unidad: variable.unidad,
                       fuente: pronostico.fuente, url: pronostico.url, fecha: pronostico.generado.slice(0, 16).replace("T", " "),
                       advertencia: pronostico.nota },
          clima: { mapa: pronostico, dia, variable } }
      : null), [activa, pronostico, variable, features, resultado, mapaGeo, propia, dia]);
  useEffect(() => { onCapa(capa); }, [capa, onCapa]);
  useEffect(() => () => onCapa(null), [onCapa]);

  const porCut = useMemo(() => new Map((features ?? []).map((f) => [f.properties.cut, f])), [features]);
  const ir = (cut: string, nombre: string) => {
    const f = porCut.get(cut) as FeatureComuna | undefined;
    if (f) onIr({ id: `comuna:${cut}`, nombre, ...centro(f) });
  };
  const elegirVariable = (id: string) => {
    setVariableId(id);
    const v = pronostico?.variables.find((x) => x.id === id);
    if (v) setUmbral(umbralInicial(v));
  };
  const tope = variable ? topeUmbral(variable) : { min: 0, max: 100, paso: 1 };
  const escala = variable ? escalaClima(variable, oscuro) : [];
  const tuya = propia && pronostico && variable ? pronostico.comunas[propia] : undefined;
  const cargando = activa && (!pronostico || !mapaGeo) && !error;

  return (
    <section className="control-capas control-comunas control-clima" aria-label="Clima por comuna">
      <button type="button" className={activa ? "control-capas-asa activa" : "control-capas-asa"} aria-expanded={abierto}
              aria-controls="lista-clima" onClick={() => { if (!abierto && !activa) setActiva(true); onAbrir(!abierto); }}>
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M7 16a4 4 0 0 1-.6-7.95A5.5 5.5 0 0 1 17 8a3.5 3.5 0 0 1 .5 7M8 19l-1 2M12 19l-1 2M16 19l-1 2"
                fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        Clima {activa && variable && pronostico && <small>{variable.nombre} · {nombreDia(pronostico.fechas, dia)}</small>}
      </button>
      {abierto && (
        <div id="lista-clima" className="control-capas-lista">
          <AsaHoja onCerrar={() => onAbrir(false)} />
          <label className="capa-interruptor">
            <input type="checkbox" checked={activa} onChange={() => setActiva(!activa)} />
            <span className="capa-texto">
              <span className="capa-titulo">Pintar el pronóstico en el globo</span>
              <small>Lluvia, temperatura, viento, nieve y UV en las comunas de Chile, hasta 7 días</small>
            </span>
          </label>
          {error && <p className="aviso aviso-error">No se pudo cargar el clima: {error}</p>}
          {cargando && <p className="nota">Cargando el pronóstico de las comunas…</p>}
          {pronostico && !pronostico.disponible && <p className="aviso">{pronostico.aviso || "No hay pronóstico disponible."}</p>}
          {pronostico?.disponible && pronostico.desactualizado && pronostico.aviso && <p className="aviso">{pronostico.aviso}</p>}
          {pronostico?.disponible && variable && resultado && (
            <>
              <label className="campo-comunas">
                <span>Qué ver</span>
                <span className="selector">
                <select value={variable.id} onChange={(e) => elegirVariable(e.target.value)}>
                  {pronostico.variables.map((v) => <option key={v.id} value={v.id}>{v.nombre}{v.unidad && v.unidad !== "%" ? ` (${v.unidad})` : ""}</option>)}
                </select>
                  <span className="selector-accion" aria-hidden>
                    Cambiar
                    <svg viewBox="0 0 24 24" width="14" height="14"><path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
                  </span>
                </span>
              </label>
              <div className="segmentos segmentos-dias" role="radiogroup" aria-label="Día del pronóstico">
                {[...pronostico.fechas.map((_, i) => i), SEMANA].map((i) => (
                  <button key={i} type="button" role="radio" aria-checked={dia === i}
                          className={dia === i ? "segmento activo" : "segmento"} onClick={() => setDia(i)}>
                    {i === SEMANA ? "7 días" : nombreDia(pronostico.fechas, i)}
                  </button>
                ))}
              </div>
              <div className="segmentos" role="radiogroup" aria-label="Ámbito">
                {([["todas", "Todo Chile"], ["region", "Mi región"]] as const).map(([id, texto]) => (
                  <button key={id} type="button" role="radio" aria-checked={ambito === id}
                          className={ambito === id ? "segmento activo" : "segmento"}
                          disabled={id === "region" && !comuna} onClick={() => setAmbito(id)}>{texto}</button>
                ))}
              </div>
              <div className="segmentos" role="radiogroup" aria-label="Filtrar las comunas">
                {([["todas", "Todas"], ["desde", "Desde…"], ["hasta", "Hasta…"]] as const).map(([id, texto]) => (
                  <button key={id} type="button" role="radio" aria-checked={filtro === id}
                          className={filtro === id ? "segmento activo" : "segmento"} onClick={() => setFiltro(id)}>{texto}</button>
                ))}
              </div>
              {filtro !== "todas" && (
                <div className="rango-comunas">
                  <label>Solo las comunas con {variable.nombre.toLowerCase()} {filtro === "desde" ? "desde" : "hasta"}{" "}
                    <strong>{textoClima(umbral, variable)}</strong>
                    <input type="range" min={tope.min} max={tope.max} step={tope.paso} value={umbral}
                           onChange={(e) => setUmbral(Number(e.target.value))} />
                  </label>
                  <small>{resultado.dentro} de {features?.length ?? 0} comunas</small>
                </div>
              )}
              <figure className="leyenda-comunas" aria-label={`Leyenda: ${variable.nombre}`}>
                <div className="leyenda-pasos">
                  {escala.map((c, i) => (
                    <span key={c} className="leyenda-paso">
                      <span className="leyenda-color" style={{ background: c }} aria-hidden />
                      <small>{rangosClima(variable)[i]}</small>
                    </span>
                  ))}
                  <span className="leyenda-paso">
                    <span className="leyenda-color leyenda-sin-dato" aria-hidden />
                    <small>sin dato</small>
                  </span>
                </div>
                <figcaption><span>{variable.nombre}{variable.unidad ? ` (${variable.unidad})` : ""}</span>
                  <span>{nombreDia(pronostico.fechas, dia)}</span></figcaption>
              </figure>
              {tuya && (
                <p className="nota clima-tuya">
                  <strong>{tuya.comuna}</strong>: {textoClima(valorClima(tuya, variable, dia), variable)}
                  {dia !== SEMANA && tuya.cielo[dia] ? ` · ${tuya.cielo[dia]}` : ""}
                </p>
              )}
              <div className="ranking-comunas">
                <div>
                  <h4>{tituloRanking(variable)}{ambito === "region" && mapaGeo ? ` en ${mapaGeo.region_nombre}` : " en Chile"}</h4>
                  <ol>
                    {resultado.orden.slice(0, 8).map((x) => (
                      <li key={x.cut}>
                        <button type="button" className="comuna-fila" onClick={() => ir(x.cut, x.comuna)}>
                          <span className="punto" style={{ background: resultado.estilo[x.cut]?.color ?? "transparent" }} aria-hidden />
                          <span className="comuna-nombre">{x.comuna}{x.cut === propia ? " · tu comuna" : ""}</span>
                          <span className="comuna-dato">{textoClima(x.valor, variable)}</span>
                        </button>
                      </li>
                    ))}
                  </ol>
                  {resultado.orden.length === 0 && <p className="nota">Ninguna comuna cumple el filtro.</p>}
                </div>
              </div>
              <small className="dato-fuente">
                <a href={pronostico.url} target="_blank" rel="noreferrer">{pronostico.fuente}</a> · {pronostico.licencia}
                {pronostico.generado && ` · actualizado ${new Date(pronostico.generado).toLocaleString("es-CL", { dateStyle: "short", timeStyle: "short" })}`}
                {" · "}{miles(Object.keys(pronostico.comunas).length)} comunas
              </small>
              <small className="dato-advertencia">{pronostico.nota} Para alertas oficiales, ver la Dirección Meteorológica
                de Chile y SENAPRED.</small>
            </>
          )}
        </div>
      )}
    </section>
  );
}
