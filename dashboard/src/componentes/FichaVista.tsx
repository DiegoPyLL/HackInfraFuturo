import type { Capa, Dato, Ficha, Hecho, Tema } from "../tipos";

const CAPAS: Record<Capa, { titulo: string; bajada: string }> = {
  norma: { titulo: "Norma", bajada: "Qué permite el plan regulador en este lugar" },
  construccion: { titulo: "Construcción", bajada: "Qué se aprobó y qué viene" },
  entorno: { titulo: "Entorno", bajada: "Patrimonio y lo que rodea al lugar" },
  alertas: { titulo: "Alertas y riesgos", bajada: "Riesgos oficiales y problemas recientes" },
  ruido: { titulo: "Ruido", bajada: "Niveles de ruido ambiental (dBA) y sensores" },
};

const CERTEZA = {
  oficial: { icono: "✔", texto: "Oficial" },
  aproximado: { icono: "≈", texto: "Aproximado" },
  sin_dato: { icono: "?", texto: "Sin dato" },
} as const;

const ICONO_TEMA: Record<string, string> = {
  inundacion: "🌊", incendios: "🔥", industrial: "🏭", relaves: "⛏️", residuos: "🗑️", agua: "💧",
};

const miles = (n: unknown) => Number(n ?? 0).toLocaleString("es-CL");

function fechaCorta(iso: string): string {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return iso;
  return new Date(`${iso}T12:00:00`).toLocaleDateString("es-CL", { day: "numeric", month: "short", year: "numeric" });
}

function DatoVista({ d }: { d: Dato }) {
  const c = CERTEZA[d.certeza];
  return (
    <li className={`dato dato-${d.certeza}`}>
      <div className="dato-cabeza">
        <span className={`sello sello-${d.certeza}`}><span aria-hidden>{c.icono}</span> {c.texto}</span>
        <strong>{d.etiqueta}</strong>
      </div>
      <p>{d.valor}</p>
      <small className="dato-fuente">
        {d.url ? <a href={d.url} target="_blank" rel="noreferrer">{d.fuente}</a> : d.fuente}
        {d.fecha ? ` · ${d.fecha}` : ""}{d.responsable ? ` · Responsable: ${d.responsable}` : ""}
      </small>
      {d.advertencia && <small className="dato-advertencia">{d.advertencia}</small>}
    </li>
  );
}

function HechoVista({ h }: { h: Hecho }) {
  return (
    <li className="hecho">
      <div className="dato-cabeza">
        <span className="sello sello-prensa">Prensa · no oficial</span>
        {h.fecha && <time dateTime={h.fecha}>{fechaCorta(h.fecha)}</time>}
      </div>
      <p>{h.texto.replace(/^\d{1,2}\/\d{1,2}\/\d{4}:\s*/, "")}</p>
      <small className="dato-fuente">
        {h.referencias.map((r, i) => (
          <span key={r.url}>{i ? " · " : ""}<a href={r.url} target="_blank" rel="noreferrer" title={r.titulo}>{r.medio || r.titulo}</a></span>
        ))}
      </small>
    </li>
  );
}

function Indicadores({ datos }: { datos: Dato[] }) {
  const anos = datos.filter((d) => d.clave.startsWith("permisos_comuna.") && d.certeza !== "sin_dato");
  const radio = datos.find((d) => d.clave === "permisos_radio.total");
  const cercanos = radio?.puntos.length ?? 0;
  if (!anos.length) return null;
  return (
    <div className="indicadores" role="list">
      {anos.map((d) => (
        <div className="indicador" role="listitem" key={d.clave}>
          <span className="indicador-valor">{miles(d.extra.viviendas)}</span>
          <span className="indicador-etiqueta">unidades aprobadas en {String(d.extra.ano)}</span>
          <span className="indicador-detalle">{miles(d.extra.permisos)} permisos · hasta {String(d.extra.pisos_max)} pisos</span>
        </div>
      ))}
      <div className="indicador" role="listitem">
        <span className="indicador-valor">{miles(cercanos)}</span>
        <span className="indicador-etiqueta">permisos cerca del lugar</span>
        <span className="indicador-detalle">2022–2023, en el radio del mapa</span>
      </div>
    </div>
  );
}

function Radar({ temas }: { temas: Tema[] }) {
  const activos = temas.filter((t) => t.activo).length;
  return (
    <div className="radar">
      <p className="radar-titulo"><strong>Radar:</strong> {activos} de {temas.length} temas activos en tu zona</p>
      <ul className="radar-temas">
        {temas.map((t) => (
          <li key={t.id} className={t.activo ? "tema tema-activo" : "tema"}>
            <span className="tema-icono" aria-hidden>{ICONO_TEMA[t.id] ?? "•"}</span>
            <span className="tema-nombre">{t.nombre}</span>
            <span className="tema-estado">{t.activo ? "Activo" : "Sin señales"}</span>
            <small>{t.nota}</small>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function FichaVista({ ficha }: { ficha: Ficha }) {
  const orden = ficha.foco.length ? ficha.foco : (Object.keys(CAPAS) as Capa[]);
  const prensaAlertas = ficha.hechos.filter((h) => h.tema);
  const prensaObras = ficha.hechos.filter((h) => !h.tema);
  return (
    <div className="ficha">
      {orden.map((capa) => {
        const datos = ficha.datos.filter((d) => d.capa === capa);
        const hechos = capa === "alertas" ? prensaAlertas : capa === "construccion" ? prensaObras : [];
        if (!datos.length && !hechos.length && capa !== "alertas") return null;
        return (
          <section key={capa} className={`tarjeta capa capa-${capa}`}>
            <header>
              <h3>{CAPAS[capa].titulo}</h3>
              <p>{CAPAS[capa].bajada}</p>
            </header>
            {capa === "construccion" && <Indicadores datos={datos} />}
            {capa === "alertas" && <Radar temas={ficha.radar} />}
            <ul className="datos">{datos.map((d, i) => <DatoVista key={`${d.clave}-${i}`} d={d} />)}</ul>
            {!!hechos.length && (
              <>
                <p className="antetitulo">{capa === "alertas" ? "En la prensa (últimos meses)" : "Proyectos y noticias"}</p>
                <ul className="datos">{hechos.map((h) => <HechoVista key={h.texto} h={h} />)}</ul>
              </>
            )}
          </section>
        );
      })}
      {!!ficha.errores.length && (
        <p className="nota">No respondieron: {ficha.errores.map((e) => e.nombre).join(", ")}. La ficha muestra el resto.</p>
      )}
    </div>
  );
}
