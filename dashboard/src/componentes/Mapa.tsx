import "leaflet/dist/leaflet.css";
import L from "leaflet";
import { useEffect, useMemo, useState } from "react";
import { Circle, CircleMarker, GeoJSON, MapContainer, Marker, TileLayer, Tooltip, useMap } from "react-leaflet";
import type { CapaMapa, EstadoProyecto, FeatureMapa, Ficha, Lugar, Marca, Proyectos, Punto } from "../tipos";
import { COLOR_LUGAR, COLOR_PROTEGIDA, COLOR_RELAVE, ESTADO, fechaCorta } from "./comun";

type DatosGeo = NonNullable<Parameters<typeof L.geoJSON>[0]>;
type ObjetoGeo = Exclude<DatosGeo, unknown[]>;

// Los relaves llevan forma de rombo (codificación secundaria): su naranjo queda cerca del rojo de «sancionado».
const ROMBO = L.divIcon({ className: "rombo", html: `<span style="background:${COLOR_RELAVE}"></span>`, iconSize: [14, 14] });

// Servicios y emisiones cercanos de la ficha (hif/zona/peritaje.py): un color por tipo, con su leyenda.
const SERVICIOS: Record<string, { color: string; texto: string }> = {
  escuela: { color: "#6c5ce7", texto: "Colegios y jardines (MINEDUC)" },
  salud: { color: "#00a3a3", texto: "Salud: hospital, consultorio y urgencia (MINSAL)" },
  comisaria: { color: "#34495e", texto: "Carabineros" },
  emision: { color: "#8d6e63", texto: "Industrias que declaran emisiones (RETC)" },
};

function colorDe(p: FeatureMapa["properties"], capa?: string): string {
  if (p.color) return p.color;
  if (p.tipo === "area_protegida") return COLOR_PROTEGIDA;
  if (p.tipo === "caleta") return "#ffffff";
  return p.estado ? ESTADO[p.estado].color : capa ?? "#8a8f98";
}

function etiqueta(p: FeatureMapa["properties"]): string {
  const estado = p.estado ? ` · ${ESTADO[p.estado].texto}` : p.detalle ? ` · ${p.detalle}` : "";
  return `<strong>${p.nombre ?? ""}</strong>${estado}<br><small>${p.fuente}${p.fecha ? ` · ${fechaCorta(p.fecha)}` : ""}</small>`;
}

/** Encuadra: el radio de proyectos si hay; toda la comuna (las capas visibles) si el radio es 0; el lugar si no. */
function Encuadre({ lugar, proyectos, capas, puntos, todo }: {
  lugar: Lugar; proyectos?: Proyectos; capas: CapaMapa[]; puntos: Punto[]; todo: boolean;
}) {
  const mapa = useMap();
  useEffect(() => {
    let caja = L.latLng(lugar.lat, lugar.lon).toBounds(Math.max(lugar.radio_m, proyectos?.radio_m ?? 0) * 2.2);
    // Solo las capas que se abren prendidas: una oculta (las aerovías cruzan decenas de km) no aleja el mapa.
    const prendidas = capas.filter((c) => c.visible).flatMap((c) => c.geojson.features);
    if (proyectos && !proyectos.radio_m && prendidas.length) {
      const g = L.geoJSON({ type: "FeatureCollection", features: prendidas } as DatosGeo);
      if (g.getBounds().isValid()) caja = g.getBounds();
    }
    if (todo) puntos.forEach((p) => caja.extend(L.latLng(p.lat, p.lon)));
    mapa.fitBounds(caja, { padding: [16, 16] });
  }, [lugar, proyectos, capas, puntos, todo, mapa]);
  return null;
}

function IrA({ marca }: { marca?: Marca }) {
  const mapa = useMap();
  useEffect(() => {
    if (marca) mapa.flyTo([marca.lat, marca.lon], Math.max(mapa.getZoom(), 15), { duration: 0.6 });
  }, [marca, mapa]);
  return null;
}

export function Mapa({ lugar, ficha, proyectos, marca }: {
  lugar?: Lugar; ficha?: Ficha; proyectos?: Proyectos; marca?: Marca;
}) {
  const capas = useMemo(() => proyectos?.capas ?? [], [proyectos]);
  const [apagadas, setApagadas] = useState<Record<string, boolean>>({});
  useEffect(() => setApagadas(Object.fromEntries(capas.map((c) => [c.id, !c.visible]))), [capas]);
  const visibles = useMemo(() => capas.filter((c) => !apagadas[c.id] && c.total), [capas, apagadas]);
  // Los permisos ya vienen como capa: de la ficha solo quedan los relaves y los proyectos sueltos.
  const puntos = useMemo(() => (ficha?.datos ?? []).flatMap((d) => d.puntos).filter((p) => p.tipo === "relave"), [ficha]);
  const servicios = useMemo(() => (ficha?.datos ?? []).flatMap((d) => d.puntos).filter((p) => p.tipo in SERVICIOS), [ficha]);
  const tiposServicio = [...new Set(servicios.map((p) => p.tipo))];
  const [todo, setTodo] = useState(false);
  if (!lugar) {
    return <div className="tarjeta mapa mapa-vacio"><p>El mapa aparece apenas ubicamos el lugar.</p></div>;
  }
  const estados = new Set<EstadoProyecto>(visibles.flatMap((c) => c.geojson.features.map((f) => f.properties.estado))
    .filter((e): e is EstadoProyecto => !!e));
  return (
    <section className="tarjeta mapa">
      <MapContainer center={[lugar.lat, lugar.lon]} zoom={13} scrollWheelZoom={false} className="mapa-lienzo">
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                   url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <Encuadre lugar={lugar} proyectos={proyectos} capas={capas} puntos={puntos} todo={todo} />
        <IrA marca={marca} />
        {lugar.alcance !== "comuna" && (
          <Circle center={[lugar.lat, lugar.lon]} radius={lugar.radio_m}
                  pathOptions={{ color: COLOR_LUGAR, weight: 2, dashArray: "6 6", fillOpacity: 0.04 }} />
        )}
        {!!proyectos?.radio_m && proyectos.radio_m > lugar.radio_m && (
          <Circle center={[lugar.lat, lugar.lon]} radius={proyectos.radio_m}
                  pathOptions={{ color: COLOR_LUGAR, weight: 1, dashArray: "2 6", fill: false }} />
        )}
        {visibles.map((c) => (
          <GeoJSON key={c.id} data={c.geojson as unknown as ObjetoGeo}
                   style={(f) => {
                     const p = (f as unknown as FeatureMapa).properties;
                     const color = colorDe(p, c.color);
                     const aerovia = p.tipo === "aerovia"; // corredor en altura: punteado
                     return { color, weight: aerovia ? 2 : 1.5, dashArray: aerovia ? "6 6" : undefined,
                              fillColor: color,
                              fillOpacity: p.tipo === "area_protegida" || p.tipo === "zona_drones" ? 0.18 : 0.45 };
                   }}
                   pointToLayer={(f, latlng) => {
                     const p = (f as unknown as FeatureMapa).properties;
                     const hueco = p.tipo === "caleta";
                     return L.circleMarker(latlng, {
                       radius: p.tipo === "permiso" ? Math.min(12, 4 + Math.sqrt(p.peso || 1)) : hueco ? 5 : 6,
                       color: hueco ? COLOR_LUGAR : "#ffffff", weight: hueco ? 1.5 : 2,
                       fillColor: colorDe(p, c.color), fillOpacity: hueco ? 1 : 0.92,
                     });
                   }}
                   onEachFeature={(f, capa) => capa.bindTooltip(etiqueta((f as unknown as FeatureMapa).properties))} />
        ))}
        {puntos.map((p, i) => (
          <Marker key={i} position={[p.lat, p.lon]} icon={ROMBO}><Tooltip>Relave: {p.etiqueta}</Tooltip></Marker>
        ))}
        {servicios.map((p, i) => (
          <CircleMarker key={`s${i}`} center={[p.lat, p.lon]} radius={p.tipo === "emision" ? 5 : 6}
                        pathOptions={{ color: "#ffffff", weight: 1.5, fillColor: SERVICIOS[p.tipo].color, fillOpacity: 0.9 }}>
            <Tooltip>{p.etiqueta}</Tooltip>
          </CircleMarker>
        ))}
        <CircleMarker center={[lugar.lat, lugar.lon]} radius={8}
                      pathOptions={{ color: "#ffffff", weight: 3, fillColor: COLOR_LUGAR, fillOpacity: 1 }}>
          <Tooltip direction="top" offset={[0, -8]}>{lugar.nombre}</Tooltip>
        </CircleMarker>
        {marca && (
          <CircleMarker key={marca.id} center={[marca.lat, marca.lon]} radius={14}
                        pathOptions={{ color: COLOR_LUGAR, weight: 3, fill: false }}>
            <Tooltip permanent direction="top" offset={[0, -12]}>{marca.nombre}</Tooltip>
          </CircleMarker>
        )}
      </MapContainer>
      <div className="leyenda">
        <ul aria-label="Leyenda del mapa">
          <li><span className="punto" style={{ background: COLOR_LUGAR }} />{lugar.nombre} · comuna de {lugar.comuna}</li>
          {[...estados].map((e) => (
            <li key={e}><span className="punto" style={{ background: ESTADO[e].color }} />{ESTADO[e].texto}</li>
          ))}
          {tiposServicio.map((tipo) => (
            <li key={tipo}><span className="punto" style={{ background: SERVICIOS[tipo].color }} />{SERVICIOS[tipo].texto}</li>
          ))}
          {puntos.length > 0 && (
            <li>
              <span className="rombo-leyenda" style={{ background: COLOR_RELAVE }} />Depósitos de relaves (Sernageomin)
              <button type="button" className="enlace" onClick={() => setTodo(!todo)}>{todo ? "Volver al lugar" : "Ver todo"}</button>
            </li>
          )}
        </ul>
        {capas.length > 0 && (
          <fieldset className="capas-control">
            <legend>Capas</legend>
            {capas.filter((c) => c.total).map((c) => (
              <label key={c.id}>
                <input type="checkbox" checked={!apagadas[c.id]}
                       onChange={() => setApagadas({ ...apagadas, [c.id]: !apagadas[c.id] })} />
                {c.titulo} <small>({c.total.toLocaleString("es-CL")} · {c.fuente}{c.fecha ? `, ${fechaCorta(c.fecha)}` : ""})</small>
              </label>
            ))}
          </fieldset>
        )}
      </div>
    </section>
  );
}
