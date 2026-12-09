// Espejo de hif/zona/tipos.py y de los eventos de hif/zona/investigar.py.

export type Certeza = "oficial" | "aproximado" | "sin_dato";
export type Capa = "norma" | "construccion" | "entorno" | "alertas";

export interface Punto {
  lat: number; lon: number; etiqueta: string; peso: number;
  tipo: "permiso" | "relave" | "proyecto" | "escuela" | "salud" | "comisaria" | "emision";
}

export interface Dato {
  clave: string; capa: Capa; etiqueta: string; valor: string; fuente: string; url: string; fecha: string;
  responsable: string; certeza: Certeza; advertencia: string; tema: string; puntos: Punto[];
  extra: Record<string, unknown>;
}

export interface Referencia { titulo: string; url: string; medio: string }
export interface Hecho { texto: string; fecha: string; tema: string; busqueda: "radar" | "pista"; referencias: Referencia[] }
export interface Tema { id: string; nombre: string; icono: string; activo: boolean; oficial: string[]; prensa: number; nota: string }

export interface Lugar {
  texto: string; lat: number; lon: number; comuna: string; region: string; region_nombre: string; nombre: string;
  alcance: "punto" | "sector" | "comuna"; radio_m: number;
}

export interface Ficha {
  lugar: Lugar; datos: Dato[]; hechos: Hecho[]; radar: Tema[]; errores: { id: string; nombre: string; detalle: string }[];
  foco: Capa[]; descartados?: { clave: string; etiqueta: string; motivo: string }[];
}

export interface Clasificacion {
  pregunta: string; tipo: string; perfil: string; lugar: string; horizonte: string; motivo: string;
  tipo_nombre: string; perfil_nombre: string; con_ia: boolean; lente: string;
}

// ---------- Lo que viene (#33): lentes y herramientas del agente ----------

export type LenteId = "ciudad" | "industria" | "mar";
export type EstadoProyecto = "aprobado" | "en_tramite" | "en_construccion" | "sancionado" | "fiscalizado";

export interface LenteInfo {
  lente: LenteId; nombre: string; icono: string; pregunta: string; motivo: string; precarga: string; precarga_comuna: string;
}

export interface Proyecto {
  id: string; tipo: string; nombre: string; titular: string; estado: EstadoProyecto; estado_fuente?: string;
  fecha: string; url: string; lat: number; lon: number; certeza: string; distancia_m?: number | null;
  inversion_mmusd?: number | null; superficie_ha?: number | null; tipologia?: string; procedimientos?: number;
  multa_uta?: number; fiscalizaciones?: number; fuente: string;
}

/** GeoJSON tal como lo arma hif/zona/herramientas.py (puntos y polígonos, con tipo, estado, fuente y fecha). */
export interface FeatureMapa {
  type: "Feature";
  geometry: { type: string; coordinates: unknown };
  properties: { id: string; nombre: string; tipo: string; estado: EstadoProyecto | null; fuente: string; fecha: string;
                url?: string; certeza?: string; titular?: string; detalle?: string; peso?: number;
                /** el punto del proyecto, cuando lo tiene (los polígonos no) */
                lat?: number; lon?: number;
                /** pinta solo este feature (temas de hif/zona/temas, #104) */
                color?: string };
}

export interface CapaMapa {
  id: string; titulo: string; tipo: string; fuente: string; url: string; responsable: string; fecha: string;
  certeza: Certeza; visible: boolean; nota: string; total: number;
  /** pinta la capa entera cuando sus features no traen estado ni color propio (temas de hif/zona/temas, #104) */
  color?: string;
  /** una imagen sobre el terreno en vez de features (luz nocturna, #105). Solo el globo la dibuja. */
  imagen?: ImagenCapa;
  /** qué significa cada color de la capa (operadores de SUBTEL, categorías de salud…): se muestra a la vista */
  leyenda?: { color: string; texto: string }[];
  leyenda_nota?: string;
  geojson: { type: "FeatureCollection"; features: FeatureMapa[] };
}

/** PNG (data URL) y su rectángulo en grados; `leyenda`: los pasos de su rampa de color, en `unidad`. */
export interface ImagenCapa {
  url: string; oeste: number; sur: number; este: number; norte: number;
  unidad: string; tope: number; leyenda: { valor: number; color: string }[];
}

export interface NoSabemos { dato: string; solicitud: string }

export interface Proyectos {
  lente: LenteId; precarga: string; lat: number; lon: number; radio_m: number; fecha: string;
  resumen: Record<string, number>; proyectos: Proyecto[]; total: number; capas: CapaMapa[]; no_sabemos: NoSabemos[];
}

export interface Solicitud { destinatario: string; canal: string; url: string; borrador: string }

export interface Celda {
  dimension: string; nombre: string; icono: string; indicador: string; valor: string; certeza: Certeza;
  estandar: string; fuente: string; url: string; fecha: string; responsable: string; nota: string;
  solicitud: Solicitud | null;
}

export interface Escenario {
  indicador: string; unidad: string; hoy: number | null; con_aprobados: number | null; con_en_tramite: number | null;
  estandar: string; fuente: string; url: string; fecha: string; certeza: Certeza; nota: string;
}

export interface Tablero { lente: LenteId; zona: string; precarga: string; tablero: Celda[]; escenarios: Escenario[] }

export interface Promesa {
  proyecto: string; unidad: string; id: string; categoria: string; lat: number; lon: number; url: string;
  compromiso_rca: { descripcion: string; url: string }[]; fiscalizaciones: number;
  sanciones: { expediente: string; estado: string; inicio: string; multa_uta: number | null; url: string; sancion: boolean }[];
  multa_total_uta: number; fuente: string; fecha: string;
}

/** Un documento del checklist del predio (hif/zona/lentes.py, documentos_predio). */
export interface DocumentoPredio { nombre: string; donde: string; para_que: string; url: string }

export interface AccionLente {
  titulo: string; canal: string; destinatario: string; url: string; borrador: string; documentos?: DocumentoPredio[];
}

export interface Aclaracion {
  campo: "lugar" | "perfil"; bloquea: boolean; pregunta: string; opciones: { valor: string; etiqueta: string }[];
}

export interface Marca { id: string; nombre: string; lat: number; lon: number; distancia?: number }

// ---------- Afectación (#45): fuentes de la pluma, viento y estaciones SINCA (hif/zona/afectacion.py) ----------

export type EscenarioId = "hoy" | "aprobado" | "en_tramite";

export interface FuenteAire {
  id: string; nombre: string; lat: number; lon: number; tipo_fuente: string; tipo_nombre: string; contaminante: string;
  altura_m: number; ascenso_m: number; color: string; fundamento: string; intensidad: Record<EscenarioId, number>;
  escenario: EscenarioId; inversion_mmusd: number; total_proyectos: number; certeza: Certeza; fuente: string;
  proyectos: { nombre: string; escenario: EscenarioId; url: string; fiscalizaciones: number }[];
}

export interface HoraViento { t: string; vel_ms: number; dir_grados: number }

export interface Viento {
  horas: HoraViento[]; ahora: number; fuente: string; url: string; fecha: string; certeza: Certeza; nota: string;
}

export interface ParametroAire {
  parametro: string; unidad: string; anio: string | null; promedio: number | null; norma_anual: number | null;
  decreto: string | null; desde: string; hasta: string; vigente: boolean; razon_norma: number | null;
}

export interface EstacionAire {
  nombre: string; propietario: string; lat: number; lon: number; en_comuna: boolean; activa: boolean;
  distancia_km: number | null; ubicacion: string; url: string; parametros: ParametroAire[];
}

export interface AireMedido {
  estaciones: EstacionAire[]; estaciones_en_comuna: number; medidos_hoy: string[];
  dejaron_de_medirse: { parametro: string; hasta: string }[]; advertencia: string; fuente: string; url: string;
  fecha: string; certeza: Certeza;
}

export interface Afectacion {
  lente: LenteId; precarga: string; lat: number; lon: number; radio_m: number; fecha: string;
  fuentes: FuenteAire[]; conteo: Record<EscenarioId, number>; sin_ubicacion: Record<EscenarioId, number>;
  viento: Viento | null; aire: AireMedido | null; nota: string;
}

export interface MapaConfig { proveedor: "google3d" | "ion" | "osm"; google_key: string | null; cesium_token: string | null }

export interface Fuente { id: string; nombre: string; estado: "en_curso" | "ok" | "sin_dato" | "error"; ms?: number; detalle?: string }

export interface Cita {
  fuente_id: string; articulo: string; titulo: string; texto_citado: string; url: string; oficial: boolean;
  fecha: string; advertencias: string[];
}

export interface Respuesta {
  disponible: boolean; motivo?: string; respuesta?: string; puntos?: { texto: string; citas: Cita[] }[];
  no_sabemos?: string[]; siguiente_paso?: { accion: string; destinatario: string; borrador: string };
  advertencias?: string[]; citas_descartadas?: number; reintento?: boolean; modelo?: string;
  /** Sin respuesta escrita: la frase de una noticia que responde la pregunta, copiada tal cual (hif/zona/noticias.py). */
  prensa?: Prensa;
}

/** Una respuesta desde la prensa: la frase textual de la noticia, comprobada contra la página. No es dato oficial. */
export interface Prensa { frase: string; medio: string; url: string; titulo: string; fecha: string; fuente: string }

export interface Uso { entrada: number; salida: number; busquedas: number; llamadas: string[] }

export type Evento =
  | { evento: "etapa"; etapa: 1 | 2 | 3 | 4; titulo: string }
  | ({ evento: "clasificacion" } & Clasificacion)
  | ({ evento: "lugar" } & Lugar)
  | ({ evento: "fuente" } & Fuente)
  | ({ evento: "ficha" } & Ficha)
  | ({ evento: "respuesta" } & Respuesta)
  | ({ evento: "lente" } & LenteInfo)
  | ({ evento: "proyectos" } & Proyectos)
  | ({ evento: "afectacion" } & Afectacion)
  | ({ evento: "tablero" } & Tablero)
  | { evento: "promesa"; lente: LenteId; items: Promesa[] }
  | { evento: "acciones"; lente: LenteId; items: AccionLente[] }
  | ({ evento: "aclaracion" } & Aclaracion)
  | { evento: "fuera_de_alcance"; mensaje: string }
  | { evento: "error"; mensaje: string }
  | { evento: "fin"; segundos: number; uso: Uso }
  /** No viene del motor: es el id de la consulta en la bitácora (cabecera X-Solicitud-Id), para «¿Te sirvió?». */
  | { evento: "consulta"; id: string };

export interface Salud {
  ok: boolean; ia: boolean; firecrawl: boolean; globo?: MapaConfig["proveedor"]; modelo: string; modelo_rapido: string;
  /** Hay agente de ElevenLabs (llave + ELEVENLABS_AGENT_ID) y se puede leer en voz alta (solo llave). */
  voz?: boolean; narrar?: boolean;
  /** El enlace para donar (BARRIOSCOPIO_DONAR_URL), o vacío. */
  donar?: string;
  /** El reporte se lee solo al terminar. En el sitio público no: «Escuchar» suena cuando la persona lo toca. */
  narrar_solo?: boolean;
  /** AnIA: el nombre y el saludo con que abre la conversación (hif/zona/voz.py). */
  agente?: { nombre: string; saludo: string };
  perfiles: Record<string, string>; ejemplos: Consulta[];
  lentes: Record<LenteId, { nombre: string; icono: string; pregunta: string }>;
  precargas: Record<string, { slug: string; comuna: string; lente: LenteId; generado: string; centroide?: [number, number] }>;
  estados: Record<EstadoProyecto, string>;
}

export interface Consulta {
  lugar: string; pregunta: string; perfil: string; lente?: string;
  /** De dónde salió (queda en la bitácora de consultas): escrita en pantalla, pedida a AnIA o desde un enlace. */
  origen?: "pantalla" | "agente" | "enlace";
}

// ---------- Agente de ElevenLabs (hif/zona/voz.py) y hallazgos que declara la persona (hif/zona/hallazgos.py) ----------

export interface Hallazgo {
  tipo: string; etiqueta: string; icono: string; descripcion: string; aviso: string; lugar: string;
  accion: { titulo: string; destinatario: string; canal: string; url: string; borrador: string };
  guardado?: string; error_guardar?: string;
}

export interface Frase { tono: "calma" | "serio" | "cercano" | "enfasis"; texto: string }

/** Comunas comparadas (#128): GET /api/comunas, con el índice comparativo de hif/zona/indice.py. */
export interface IndicadorComunas {
  id: string; tipo: "total" | "dimension" | "indicador"; nombre: string; unidad: string; fuente: string; url: string;
  fecha: string; dimension?: string; sentido?: number; advertencia?: string;
  /** «precio»: precio de la vivienda (hif/zona/precios.py), eje aparte que no entra al puntaje del índice */
  grupo?: "precio";
  /** «secuencial»: el percentil no es mejor ni peor (más alto = más cara), se pinta con una sola rampa */
  escala?: "divergente" | "secuencial";
}

export interface PropsComuna {
  cut: string; comuna: string; cut_reg: string; region: string; poblacion: number | null;
  valores: Record<string, number | null>; percentiles: Record<string, number | null>;
  dimensiones: Record<string, number>; puntaje: number | null; lugar: number | null; de: number | null;
  /** percentil nacional del puntaje total y de cada dimensión (los puntajes se amontonan cerca de 50) */
  rangos: Record<string, number>; areas_verdes_dudoso: boolean;
}

export interface FeatureComuna {
  type: "Feature"; properties: PropsComuna;
  geometry: { type: "Polygon"; coordinates: number[][][] } | { type: "MultiPolygon"; coordinates: number[][][][] };
}

export interface ComunasMapa {
  disponible: boolean; motivo?: string; region: string; region_nombre: string;
  regiones: { cut_reg: string; region: string }[]; indicadores: IndicadorComunas[]; generado: string; nota: string;
  limites: { fuente?: string; url?: string }; geojson: { type: "FeatureCollection"; features: FeatureComuna[] };
  /** El borde exterior de la región, como anillos [[lon, lat], …] (data/comunas/contornos.json). Vacío en todo Chile. */
  contornos?: number[][][];
}

/** Cómo pintar una comuna: color de su clase (null = sin dato), si queda dentro del filtro y su lugar en el ámbito. */
export interface EstiloComuna {
  color: string | null; dentro: boolean; etiqueta: boolean; percentil: number | null; valor: string;
  puesto: number | null; de: number;
}

/** Lo que el globo recibe para pintar las comunas. `propia`: CUT de la comuna consultada (borde grueso). */
export interface CapaComunas {
  features: FeatureComuna[]; estilo: Record<string, EstiloComuna>; indicador: IndicadorComunas; propia: string;
  ambito: string; palabras: { mejor: string; peor: string }; dimensiones: { clave: string; nombre: string }[];
  /** La línea gruesa que encierra la región que se compara. */
  contornos?: number[][][];
  /** Si viene, la capa es el clima (botón «Clima»): la ficha muestra el pronóstico de la comuna y no percentiles. */
  clima?: { mapa: ClimaMapa; dia: number; variable: VariableClima };
}

/** Una variable del pronóstico que se puede pintar (hif/zona/clima.py): cortes de sus 5 clases y su escala. */
export interface VariableClima {
  id: string; nombre: string; unidad: string; cortes: number[];
  escala: "lluvia" | "temperatura" | "viento" | "nieve" | "uv";
}

/** Pronóstico de 7 días por comuna (GET /api/clima). Cada variable es una lista por día; null = sin dato. */
export interface ClimaComuna {
  comuna: string; lat: number; lon: number; origen: string; cielo: (string | null)[];
  [variable: string]: (number | null)[] | (string | null)[] | string | number;
}

export interface ClimaMapa {
  disponible: boolean; generado: string; fechas: string[]; desactualizado: boolean; aviso: string;
  variables: VariableClima[]; fuente: string; url: string; licencia: string; nota: string;
  comunas: Record<string, ClimaComuna>;
}


// ---------- «Tu cuadra» (hif/zona/cuadra.py, simular.py y edificios.py) ----------

export interface DatoCuadra {
  clave: string; etiqueta: string; valor: string; detalle: string; certeza: Certeza; fuente: string; url: string;
  fecha: string; nota: string;
}

export interface ProyectoCuadra {
  id: string; nombre: string; titular: string; estado: EstadoProyecto; fecha: string; url: string; lat: number; lon: number;
  fuente: string; distancia_m: number;
}

export interface GeoManzanas {
  type: "FeatureCollection";
  features: {
    type: "Feature";
    geometry: { type: "MultiPolygon"; coordinates: number[][][][] };
    /** `sombra` (parte de la manzana, 0 a 1) y `pierden_sol` solo vienen en una simulación. */
    properties: { id: string; personas: number | null; viviendas: number | null; sombra?: number; pierden_sol?: number };
  }[];
}

export interface Cuadra {
  punto: { lat: number; lon: number }; radio_m: number;
  comuna: { cut: string; comuna: string; region: string } | null;
  poblacion: { certeza: Certeza; totales: Record<string, number> | null; motivo: string };
  datos: DatoCuadra[];
  proyectos: { total: number; por_estado: Record<string, number>; lista: ProyectoCuadra[]; fecha: string };
  puntos: { lat: number; lon: number; tipo: string; nombre: string }[];
  manzanas: GeoManzanas; aviso: string;
}

export interface EdificiosCuadra {
  total: number; con_altura: number; altura_piso_m: number;
  mas_alto: { nombre: string; pisos: number | null; altura_m: number; distancia_m: number } | null;
  tramos: { hasta: number; texto: string }[];
  geojson: {
    features: {
      geometry: { type: "Polygon"; coordinates: number[][][] };
      properties: { id: string; nombre: string; pisos: number | null; altura_m: number | null; origen_altura: string; uso: string };
    }[];
  };
  fuente: string; url: string; licencia: string; nota: string;
}

export interface PasoSombra { hora: string; elevacion: number; azimut: number; largo_m: number; poligono: [number, number][] }

export interface EntradaSimulacion { lat: number; lon: number; radio?: number; pisos: number; viviendas: number; frente_m: number; fondo_m: number }

export interface Simulacion {
  entrada: { lat: number; lon: number; radio_m: number; pisos: number; altura_m: number; altura_supuesta: boolean;
             viviendas: number; frente_m: number; fondo_m: number; giro: number };
  frases: { clave: string; texto: string; certeza: Certeza; como: string; fuente: string; url: string }[];
  sombra: { certeza: Certeza; fecha: string; desde?: string; hasta?: string; area_m2: number; personas: number | null;
            planta?: [number, number][]; pasos: PasoSombra[]; supuestos?: string[]; fuente?: string; url?: string;
            motivo?: string };
  gente: { hoy: number | null; nuevas: number | null; personas_por_hogar: number | null; radio_m: number };
  manzanas: GeoManzanas; no_sabemos: string[]; aviso: string;
}

/** Un documento del expediente de un proyecto en el SEIA. `de`: quien lo remite («persona natural» si no es organismo). */
export interface DocumentoSeia { fecha: string; documento: string; de: string; url: string }

/** Lo que el almacén tiene del expediente de un proyecto del SEIA (hif/lentes/seia_expediente.py · `resumen`). */
export interface ExpedienteSeia {
  disponible: boolean; id: string; motivo?: string;
  url?: string; fuente?: string; certeza?: Certeza; leido?: string;
  estado?: string; inversion?: string; presentacion?: string; descripcion?: string;
  documentos?: { total: number; primero: string; ultimos: DocumentoSeia[] };
  /** los documentos que entraron entre las dos últimas lecturas */
  novedades?: { desde: string; hasta: string; documentos: DocumentoSeia[] };
}

/** Altura que permite el plan regulador (hif/zona/norma.py): oficial donde el MINVU la publica; si no, zona y decreto. */
export interface NormaCuadra {
  certeza: Certeza;
  zona: { codigo: string; nombre: string; altura_max_m: number | null } | null;
  decreto: { tipo: string; numero: string; publicado: string; url: string } | null;
  datos: DatoCuadra[];
  zonas: {
    type: "FeatureCollection";
    features: { geometry: { type: "MultiPolygon"; coordinates: number[][][][] };
                properties: { zona: string; nombre: string; altura_max_m: number } }[];
  } | null;
  aviso: string;
}

/** Altura estimada desde satélite y año en que aparece cada edificio (hif/zona/alturas.py). Siempre ≈. */
export interface AlturaEstimada { altura_m: number | null; pisos: number | null; desde: number | null; cambio: "" | "nuevo" | "crecio" }
export interface AlturasCuadra {
  disponible: boolean; anio?: number; anios?: [number, number]; total?: number; con_estimacion?: number; nuevos?: number;
  estimadas: Record<string, AlturaEstimada>; fuente: string; licencia: string; url: string; nota: string;
}

/** De los datos a la acción en un punto (hif/zona/interpretar.py): señales, pasos con borrador y explicación. */
export interface SenalCuadra {
  clave: string; gravedad: "alta" | "media" | "info"; titulo: string; texto: string; certeza: Certeza; fuente: string; url: string;
}
export interface InterpretacionCuadra {
  comuna: string; radio_m: number;
  interpretacion: { texto: string; con_ia: boolean; motivo: string };
  senales: SenalCuadra[];
  plan: { pasos: import("./actuar").Paso[]; aviso: string };
  /** Cuántos de los pasos salen de una señal; los que siguen son generales (reunión, OIRS). */
  con_accion: number; aviso: string;
}
