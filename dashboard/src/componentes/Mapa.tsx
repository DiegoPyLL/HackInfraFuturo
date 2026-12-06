import "leaflet/dist/leaflet.css";
import L from "leaflet";
import { useEffect, useMemo, useState } from "react";
import { Circle, CircleMarker, GeoJSON, MapContainer, Marker, TileLayer, Tooltip, useMap } from "react-leaflet";
import type { CapaMapa, EstadoProyecto, FeatureMapa, Ficha, Lugar, Marca, Proyectos, Punto, SensorRuido } from "../tipos";
import { COLOR_LUGAR, COLOR_PROTEGIDA, COLOR_RELAVE, ESTADO, fechaCorta, colorRuido } from "./comun";

type DatosGeo = NonNullable<Parameters<typeof L.geoJSON>[0]>;
type ObjetoGeo = Exclude<DatosGeo, unknown[]>;

// Los relaves llevan forma de rombo (codificación secundaria): su naranjo queda cerca del rojo de «sancionado».
const ROMBO = L.divIcon({ className: "rombo", html: `<span style="background:${COLOR_RELAVE}"></span>`, iconSize: [14, 14] });

/** Icono de sensor de ruido: círculo con onda sonora */
const ICONO_RUIDO = (color: string) => L.divIcon({
  className: "icono-ruido",
  html: `<svg viewBox="0 0 24 24" width="24" height="24"><circle cx="12" cy="12" r="9" fill="${color}" fill-opacity="0.9"/><path d="M12 5v14M7 10h10M7 14h10" stroke="white" stroke-width="2" stroke-linecap="round"/></svg>`,
  iconSize: [24, 24], iconAnchor: [12, 12]
});

function colorDe(p: FeatureMapa["properties"]): string {
  if (p.tipo === "area_protegida") return COLOR_PROTEGIDA;
  if (p.tipo === "caleta") return "#ffffff";
  return p.estado ? ESTADO[p.estado].color : "#8a8f98";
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
    if (proyectos && !proyectos.radio_m && capas.length) {
      const g = L.geoJSON({ type: "FeatureCollection", features: capas.flatMap((c) => c.geojson.features) } as DatosGeo);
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

export function Mapa({ lugar, ficha, proyectos, marca, ruido }: {
  lugar?: Lugar; ficha?: Ficha; proyectos?: Proyectos; marca?: Marca; ruido?: SensorRuido[];
}) {
  const capas = useMemo(() => proyectos?.capas ?? [], [proyectos]);
  const [apagadas, setApagadas] = useState<Record<string, boolean>>({});
  useEffect(() => setApagadas(Object.fromEntries(capas.map((c) => [c.id, !c.visible]))), [capas]);
  const visibles = useMemo(() => capas.filter((c) => !apagadas[c.id] && c.total), [capas, apagadas]);
  // Los permisos ya vienen como capa: de la ficha solo quedan los relaves y los proyectos sueltos.
  const puntos = useMemo(() => (ficha?.datos ?? []).flatMap((d) => d.puntos).filter((p) => p.tipo === "relave"), [ficha]);
  // Sensores de ruido: vienen como prop (desde tablero). Los de la ficha son Punto (no SensorRuido).
  const sensoresRuido = useMemo((): SensorRuido[] => ruido || [], [ruido]);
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
                     const color = colorDe(p);
                     return { color, weight: 1.5, fillColor: color, fillOpacity: p.tipo === "area_protegida" ? 0.18 : 0.45 };
                   }}
                   pointToLayer={(f, latlng) => {
                     const p = (f as unknown as FeatureMapa).properties;
                     const hueco = p.tipo === "caleta";
                     return L.circleMarker(latlng, {
                       radius: p.tipo === "permiso" ? Math.min(12, 4 + Math.sqrt(p.peso || 1)) : hueco ? 5 : 6,
                       color: hueco ? COLOR_LUGAR : "#ffffff", weight: hueco ? 1.5 : 2,
                       fillColor: colorDe(p), fillOpacity: hueco ? 1 : 0.92,
                     });
                   }}
                   onEachFeature={(f, capa) => capa.bindTooltip(etiqueta((f as unknown as FeatureMapa).properties))} />
        ))}
        {puntos.map((p, i) => (
          <Marker key={i} position={[p.lat, p.lon]} icon={ROMBO}>
            <Tooltip>Relave: {p.etiqueta}</Tooltip>
          </Marker>
        ))}
        {sensoresRuido.map((s, i) => (
          <Marker key={`ruido-${i}`} position={[s.lat, s.lon]} icon={ICONO_RUIDO(colorRuido(s.dBA_dia))}>
            <Tooltip>
              <strong>Sensor de ruido</strong><br />
              Día: {s.dBA_dia} dBA · Noche: {s.dBA_noche} dBA<br />
              <small>{s.tipo} · {s.fuente} · {s.ultima_lectura}</small>
            </Tooltip>
          </Marker>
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
          {puntos.length > 0 && (
            <li>
              <span className="rombo-leyenda" style={{ background: COLOR_RELAVE }} />Depósitos de relaves (Sernageomin)
              <button type="button" className="enlace" onClick={() => setTodo(!todo)}>{todo ? "Volver al lugar" : "Ver todo"}</button>
            </li>
          )}
          {sensoresRuido.length > 0 && (
            <li>
              <span className="punto" style={{ background: "linear-gradient(90deg, #00b853, #f9c700, #f47230, #dc3c3d)" }} />
              {" "}
              Sensores de ruido ({sensoresRuido.length}) — Verde &lt;55 · Amarillo 55–65 · Naranja 65–75 · Rojo &gt;75 dBA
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
