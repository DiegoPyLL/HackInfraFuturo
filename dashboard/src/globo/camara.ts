import {
  BoundingSphere, CameraEventType, Cartesian2, Cartesian3, HeadingPitchRange, KeyboardEventModifier, Math as CMath,
  Matrix4, PerspectiveFrustum, Transforms, type Viewer,
} from "cesium";
import { MOVIL } from "../hoja";

/** Más cerca de esto la cámara se mete en el suelo; más lejos, Chile ya cabe entero (#132). */
export const ZOOM_MINIMO = 120; // m
export const ZOOM_MAXIMO = 22_000_000; // m

const sinMovimiento = () => typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Duración de un vuelo, o 0 si la persona pidió menos movimiento en su sistema. */
export const duracion = (segundos: number) => (sinMovimiento() ? 0 : segundos);

/**
 * Controles tipo Google Maps (#132), en vez de los de Cesium por defecto:
 * - clic izquierdo y arrastrar mueve el mapa (con un dedo en pantalla táctil);
 * - clic derecho y arrastrar, la rueda apretada o Ctrl + arrastrar inclinan y giran (dos dedos en táctil);
 * - la rueda y el pellizco acercan. Sin zoom con clic derecho ni la vista libre de Shift + arrastrar.
 * Con poca inercia el mapa se detiene al soltar, el zoom queda entre ZOOM_MINIMO y ZOOM_MAXIMO y la inclinación
 * no pasa de 70° desde la vertical.
 */
export function configurarControles(v: Viewer) {
  const c = v.scene.screenSpaceCameraController;
  c.rotateEventTypes = CameraEventType.LEFT_DRAG;
  c.tiltEventTypes = [CameraEventType.RIGHT_DRAG, CameraEventType.MIDDLE_DRAG, CameraEventType.PINCH,
                      { eventType: CameraEventType.LEFT_DRAG, modifier: KeyboardEventModifier.CTRL }];
  c.zoomEventTypes = [CameraEventType.WHEEL, CameraEventType.PINCH];
  c.lookEventTypes = undefined;
  c.inertiaSpin = 0.5;
  c.inertiaTranslate = 0.5;
  c.inertiaZoom = 0.4;
  c.minimumZoomDistance = ZOOM_MINIMO;
  c.maximumZoomDistance = ZOOM_MAXIMO;
  // inclinar no llega al horizonte (ahí arrastrar se descontrola): como mucho 70° desde la vertical, o sea −20°
  c.maximumTiltAngle = CMath.toRadians(70);
  v.scene.canvas.addEventListener("contextmenu", (e) => e.preventDefault()); // inclinar con clic derecho sin menú
}

/** El punto del suelo en el centro de la pantalla (terreno, edificios 3D o el elipsoide). */
export function centro(v: Viewer): Cartesian3 | undefined {
  const lienzo = v.scene.canvas;
  const medio = new Cartesian2(lienzo.clientWidth / 2, lienzo.clientHeight / 2);
  const rayo = v.camera.getPickRay(medio);
  let p = rayo && v.scene.globe ? v.scene.globe.pick(rayo, v.scene) : undefined;
  if (!p && v.scene.pickPositionSupported) p = v.scene.pickPosition(medio);
  return p ?? v.camera.pickEllipsoid(medio) ?? undefined;
}

/** Gira o inclina la cámara alrededor del punto del centro, sin cambiar la distancia. */
export function orientar(v: Viewer, { heading, pitch }: { heading?: number; pitch?: number }) {
  const cam = v.camera;
  const c = centro(v);
  const h = heading ?? cam.heading, p = pitch ?? cam.pitch;
  if (!c) {
    cam.flyTo({ destination: cam.positionWC.clone(), orientation: { heading: h, pitch: p, roll: 0 }, duration: duracion(0.6) });
    return;
  }
  cam.flyToBoundingSphere(new BoundingSphere(c, 0),
                          { offset: new HeadingPitchRange(h, p, Cartesian3.distance(cam.positionWC, c)), duration: duracion(0.6) });
}

/** Acerca (factor < 1) o aleja (factor > 1) hacia el punto del centro, con un vuelo corto. */
export function acercar(v: Viewer, factor: number) {
  const cam = v.camera;
  const c = centro(v);
  if (!c) {
    const altura = cam.positionCartographic.height;
    if (factor < 1) cam.zoomIn(altura * (1 - factor));
    else cam.zoomOut(altura * (factor - 1));
    return;
  }
  const distancia = CMath.clamp(Cartesian3.distance(cam.positionWC, c) * factor, ZOOM_MINIMO, ZOOM_MAXIMO);
  cam.flyToBoundingSphere(new BoundingSphere(c, 0),
                          { offset: new HeadingPitchRange(cam.heading, cam.pitch, distancia), duration: duracion(0.35) });
}

/**
 * Ancho en píxeles que el panel del reporte tapa a la derecha del globo, o 0. Solo cuenta en escritorio: en el celular
 * el panel va abajo y deja ver el ancho completo.
 */
function anchoTapado(v: Viewer): number {
  const lienzo = v.scene.canvas.getBoundingClientRect();
  const panel = document.querySelector(".panel-contenido:not([hidden])")?.getBoundingClientRect();
  if (!panel || panel.width === 0 || panel.left < lienzo.left + lienzo.width / 2 || panel.height < lienzo.height / 2) return 0;
  return Math.max(0, lienzo.right - panel.left);
}

/** Lo que ocupan arriba, en el celular, la barra de la consulta y la fila de botones (px). */
const ARRIBA_MOVIL = 110;

/**
 * Alto en píxeles que la hoja de resultados le quita al mapa en el celular, descontado lo que ya ocupan arriba la barra
 * y los botones; 0 en escritorio, con la hoja cerrada o a pantalla completa (ahí no queda mapa que encuadrar).
 */
function altoTapado(v: Viewer): number {
  if (!window.matchMedia(MOVIL).matches) return 0;
  const lienzo = v.scene.canvas.getBoundingClientRect();
  const hoja = document.querySelector(".panel")?.getBoundingClientRect();
  if (!hoja) return 0;
  const abajo = Math.max(0, lienzo.bottom - hoja.top);
  return abajo > lienzo.height * 0.7 ? 0 : Math.max(0, abajo - ARRIBA_MOVIL);
}

/**
 * Hacia dónde tiene que mirar la cámara para que `centro` quede al medio del mapa que se ve. En el celular la hoja de
 * resultados tapa la mitad de abajo: mirando justo al lugar, quedaba en el borde de la hoja. El punto de mira se corre
 * hacia quien mira (sobre el suelo) y el lugar sube en la pantalla. En escritorio devuelve el mismo centro.
 */
export function centroVisible(v: Viewer, centro: Cartesian3, heading: number, pitch: number, rango: number): Cartesian3 {
  const alto = v.scene.canvas.clientHeight, tapado = altoTapado(v);
  const f = v.camera.frustum;
  if (!tapado || !alto || !(f instanceof PerspectiveFrustum) || !f.fovy) return centro;
  const altoMundo = 2 * rango * Math.tan(f.fovy / 2);
  // con la cámara muy tendida el corrimiento se dispararía: se calcula como si mirara al menos 20° hacia abajo
  const corrimiento = ((tapado / 2 / alto) * altoMundo) / Math.max(Math.sin(Math.abs(pitch)), 0.34);
  const haciaAtras = new Cartesian3(-Math.sin(heading) * corrimiento, -Math.cos(heading) * corrimiento, 0);
  const enu = Transforms.eastNorthUpToFixedFrame(centro);
  return Cartesian3.add(centro, Matrix4.multiplyByPointAsVector(enu, haciaAtras, new Cartesian3()), new Cartesian3());
}

/**
 * Vuela para que la esfera quepa en la parte del globo que se ve, a la izquierda del panel del reporte. Sin esto,
 * la esfera se centra en todo el ancho y lo que queda a la derecha cae bajo el panel (el lugar de Colina, #146).
 * La distancia crece en la proporción del ancho tapado, y el centro de la vista se corre a la derecha la mitad de
 * ese ancho, para que la esfera quede al medio de lo visible.
 */
export function volarAEsfera(v: Viewer, esfera: BoundingSphere, heading: number, pitch: number, rango: number,
                             segundos: number) {
  const ancho = v.scene.canvas.clientWidth;
  const tapado = anchoTapado(v);
  const fraccion = ancho > 0 && tapado < ancho * 0.6 ? (ancho - tapado) / ancho : 1;
  const distancia = rango / fraccion;
  let centroVista = esfera.center;
  const f = v.camera.frustum;
  if (fraccion < 1 && f instanceof PerspectiveFrustum && f.fov) {
    // horizontal: Cesium usa `fov` como el ángulo del lado más largo
    const anchoMundo = 2 * distancia * Math.tan(f.fov / 2) * (ancho >= v.scene.canvas.clientHeight ? 1 : (f.aspectRatio ?? 1));
    const corrimiento = (tapado / 2 / ancho) * anchoMundo;
    // la derecha de la pantalla, en el plano del suelo (este y norte locales), para este rumbo
    const derecha = new Cartesian3(Math.cos(heading) * corrimiento, -Math.sin(heading) * corrimiento, 0);
    const enu = Transforms.eastNorthUpToFixedFrame(esfera.center);
    centroVista = Cartesian3.add(esfera.center, Matrix4.multiplyByPointAsVector(enu, derecha, new Cartesian3()), new Cartesian3());
  }
  v.camera.flyToBoundingSphere(new BoundingSphere(centroVisible(v, centroVista, heading, pitch, distancia), esfera.radius), {
    offset: new HeadingPitchRange(heading, pitch, distancia), duration: duracion(segundos),
  });
}
