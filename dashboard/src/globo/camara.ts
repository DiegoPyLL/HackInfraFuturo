import {
  BoundingSphere, CameraEventType, Cartesian2, Cartesian3, HeadingPitchRange, KeyboardEventModifier, Math as CMath,
  type Viewer,
} from "cesium";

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
