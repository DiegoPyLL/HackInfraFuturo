import {
  Cartesian3, type Cesium3DTileset, Color, CustomShader, JulianDate, LightingModel, Math as CMath, Matrix3,
  ShadowMode, Simon1994PlanetaryPositions, Transforms, UniformType, type Viewer,
} from "cesium";
import { LIVIANO } from "../hoja";

/**
 * El aspecto del globo cuando el mapa es de Cesium (modo `ion`: relieve mundial, foto aérea y edificios de
 * OpenStreetMap). Los datos no cambian: solo cómo se iluminan y se dibujan.
 *
 * - **El sol de verdad.** La luz es la de la hora del computador y avanza sola, minuto a minuto: de mañana llega del
 *   noreste, de tarde del noroeste y de noche no hay. Lo que no cambia es que el mapa se pueda leer: el suelo y los
 *   edificios tienen un piso de claridad, así que al atardecer y de noche se ven más apagados y parejos, nunca negros.
 *   (Antes, con la luz física de Cesium, de tarde los techos salían gris oscuro y de noche casi negros.) La sombra
 *   de un edificio se calcula aparte, en «Tu cuadra», con su fecha y su hora.
 * - **Relieve sombreado.** El terreno recibe esa luz (por eso se piden sus normales): las laderas que le dan la
 *   espalda al sol se oscurecen un poco y la cordillera deja de verse plana. Con el sol bajo, el contraste se suaviza.
 * - **Sombras.** Los edificios proyectan su sombra sobre el suelo y sobre otros edificios, la de la hora que es (de
 *   noche no hay). Solo de cerca: desde lejos no se distinguen y dibujarlas cuesta (Intel UHD: de 56 a 46 cuadros/s).
 *   No es la sombra que estudia «Tu cuadra»: esa es la de un edificio nuevo en el día con menos sol del año.
 * - **Edificios de maqueta.** Un solo tono claro y cálido con el borde fino: los colores quedan para los datos (los
 *   pines, las capas, los pisos de «Tu cuadra»). Con la luz física de Cesium un edificio blanco no pasa de gris y sus
 *   muros en sombra quedan casi negros; por eso llevan un sombreado propio, de dibujo: techos claros, muros al sol un
 *   poco menos y muros en sombra un tono más abajo, nunca oscuros.
 * - **Nitidez.** Se dibuja a la resolución real de la pantalla (hasta 1,5×); sin eso, en un notebook con la pantalla
 *   al 125–150 % los bordes y las etiquetas se veían borrosos. En una pantalla normal (100 %), antialiasing.
 * - **En el celular, más barato.** Sin sombras proyectadas, a 1,25× de resolución en vez de 1,5× y con los edificios
 *   un poco menos finos: ahí importa más que el mapa se mueva fluido. El relieve y la foto no se achican (de cerca
 *   se notaba borroso) y los bordes se suavizan con FXAA.
 * - **Mar.** Con la máscara de agua del relieve, el mar deja de ser una foto oscura y quieta: tiene color y oleaje.
 */

/**
 * Cuánta claridad tiene el suelo, de 0 a 1 sobre la foto aérea. `ladera` es lo mínimo que recibe una ladera en sombra
 * con el sol alto; `plano`, lo que se le asegura al suelo plano mientras hay sol (a las 18:30 de un día de verano el
 * sol está a 25° y sin esto la ciudad entera bajaba a dos tercios); `noche`, todo el mapa cuando ya no hay sol.
 */
const SUELO = { ladera: 0.25, plano: 0.9, noche: 0.6 };
/** Entre la puesta de sol y estos grados bajo el horizonte, el mapa pasa de `plano` a `noche`. */
const CREPUSCULO = CMath.toRadians(8);

/** El piso de claridad del suelo según la altura del sol (radianes) sobre el lugar que se mira. */
export function pisoDeLuz(altura: number): number {
  if (altura >= 0) return Math.max(SUELO.ladera, SUELO.plano - Math.sin(altura));
  const t = CMath.clamp(1 + altura / CREPUSCULO, 0, 1);
  return SUELO.noche + (SUELO.plano - SUELO.noche) * t * t * (3 - 2 * t);
}

/** Blanco cálido: se separa de la foto aérea sin encandilar. */
const TONO_EDIFICIO = "#f2ede4";
const TONO_BORDE = Color.fromCssColorString("#6b6358").withAlpha(0.55);

/** Lo que se le pide al relieve mundial: las normales, para poder sombrearlo, y dónde hay agua. */
export const TERRENO = { requestVertexNormals: true, requestWaterMask: true } as const;

/** Sombras proyectadas: cuánta luz queda dentro de la sombra (0 = negra) y desde qué altura de la cámara se dibujan. */
const SOMBRA = { claridad: 0.38, alcance: 3000, alturaMaxima: 12_000 };

/** Más píxeles que esto por punto de pantalla no se notan y a una tarjeta gráfica integrada le cuestan caro. */
const ESCALA_MAXIMA = 1.5;
/** En un celular o una tableta, menos todavía. */
const ESCALA_LIVIANA = 1.25;

export function ambientar(v: Viewer): void {
  const { scene } = v;
  const { globe } = scene;
  const liviano = window.matchMedia(LIVIANO).matches;

  // el sol de verdad: el reloj del globo parte en la hora del computador y se pone al día cada minuto
  const reloj = window.setInterval(() => {
    if (v.isDestroyed()) { window.clearInterval(reloj); return; }
    v.clock.currentTime = JulianDate.now();
    scene.requestRender();
  }, 60_000);

  // el relieve recibe la luz: el suelo plano queda casi igual y solo se oscurecen las laderas que le dan la espalda al sol
  globe.enableLighting = true;
  globe.dynamicAtmosphereLightingFromSun = true;
  globe.lambertDiffuseMultiplier = 1.0;

  // los edificios proyectan sombra sobre el suelo y entre ellos; el relieve la recibe, pero no la proyecta
  const sombras = scene.shadowMap;
  sombras.softShadows = true;
  sombras.darkness = SOMBRA.claridad;
  sombras.maximumDistance = SOMBRA.alcance;
  globe.shadows = liviano ? ShadowMode.DISABLED : ShadowMode.RECEIVE_ONLY;
  // sin MSAA (cuesta la mitad de los cuadros a esta resolución), los bordes de los edificios se suavizan con FXAA
  if (liviano) scene.postProcessStages.fxaa.enabled = true;

  // ...y el piso de claridad sigue a la altura del sol sobre el lugar que mira la cámara
  const sol = new Cartesian3(), arriba = new Cartesian3(), giro = new Matrix3();
  let hora: JulianDate | undefined;
  scene.preRender.addEventListener(() => {
    const t = v.clock.currentTime;
    if (!hora || !JulianDate.equals(hora, t)) {
      hora = JulianDate.clone(t, hora);
      Simon1994PlanetaryPositions.computeSunPositionInEarthInertialFrame(t, sol);
      Matrix3.multiplyByVector(Transforms.computeTemeToPseudoFixedMatrix(t, giro), sol, sol);
      Cartesian3.normalize(sol, sol);
    }
    Cartesian3.normalize(v.camera.positionWC, arriba);
    const piso = pisoDeLuz(Math.asin(CMath.clamp(Cartesian3.dot(sol, arriba), -1, 1)));
    if (Math.abs(piso - globe.vertexShadowDarkness) > 0.004) globe.vertexShadowDarkness = piso;
    const cerca = !liviano && v.camera.positionCartographic.height < SOMBRA.alturaMaxima;
    if (sombras.enabled !== cerca) sombras.enabled = cerca;
  });

  // la foto, un poco más viva y más clara para compensar el sombreado
  const foto = v.imageryLayers.length ? v.imageryLayers.get(0) : undefined;
  if (foto) {
    foto.brightness = 1.08;
    foto.saturation = 1.18;
    foto.contrast = 1.04;
  }

  // lo lejano se va al color del aire: da profundidad al mirar hacia la cordillera
  scene.fog.visualDensityScalar = 0.28;

  // nitidez: más píxeles si la pantalla los tiene; si no, antialiasing. Las dos cosas a la vez dejan una tarjeta
  // integrada en la mitad de los cuadros por segundo (Intel UHD, 2160 × 1350: 27 con las dos, 62 solo con los píxeles).
  const dpr = window.devicePixelRatio || 1;
  const escala = Math.min(dpr, liviano ? ESCALA_LIVIANA : ESCALA_MAXIMA);
  v.useBrowserRecommendedResolution = false;
  v.resolutionScale = escala / dpr;
  scene.msaaSamples = escala >= 1.25 ? 1 : 4;
}

/**
 * Cuánta luz recibe una cara, de 0 a 1: una base pareja, el sol, un relleno desde el lado contrario (para que dos
 * muros en sombra no se vean iguales) y el cielo, que solo llega a lo que mira hacia arriba.
 */
const LUZ = { ambiente: 0.4, sol: 0.46, relleno: 0.14, cielo: 0.1 };

const SOMBREADO = `
  void fragmentMain(FragmentInput fsInput, inout czm_modelMaterial material) {
    vec3 n = normalize(fsInput.attributes.normalEC);
    vec3 arriba = normalize(czm_viewRotation * normalize(fsInput.attributes.positionWC));
    vec3 sol = czm_lightDirectionEC;
    vec3 relleno = -reflect(sol, arriba); // misma altura que el sol, desde el lado opuesto
    float luz = u_ambiente
      + u_sol * max(dot(n, sol), 0.0)
      + u_relleno * max(dot(n, relleno), 0.0)
      + u_cielo * max(dot(n, arriba), 0.0);
    material.diffuse = u_tono * min(luz, 1.0);
  }
`;

/** Los edificios de OpenStreetMap, vestidos de maqueta. */
export function vestirEdificios(t: Cesium3DTileset): void {
  const tono = Color.fromCssColorString(TONO_EDIFICIO);
  const lineal = (x: number) => Math.pow(x, 2.2); // el sombreado trabaja en luz lineal
  t.customShader = new CustomShader({
    lightingModel: LightingModel.UNLIT,
    uniforms: {
      u_tono: { type: UniformType.VEC3, value: new Cartesian3(lineal(tono.red), lineal(tono.green), lineal(tono.blue)) },
      u_ambiente: { type: UniformType.FLOAT, value: LUZ.ambiente },
      u_sol: { type: UniformType.FLOAT, value: LUZ.sol },
      u_relleno: { type: UniformType.FLOAT, value: LUZ.relleno },
      u_cielo: { type: UniformType.FLOAT, value: LUZ.cielo },
    },
    fragmentShaderText: SOMBREADO,
  });
  t.outlineColor = TONO_BORDE;
  if (window.matchMedia(LIVIANO).matches) t.maximumScreenSpaceError = 24; // 16 por defecto: menos geometría en el celular
}
