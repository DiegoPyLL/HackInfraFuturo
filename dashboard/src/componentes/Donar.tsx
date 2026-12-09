import type { Salud } from "../tipos";

/**
 * «Ayúdanos a mantener Barrioscopio»: al final de la portada. Dice en qué se usa cada aporte. El enlace para donar
 * viene de la API (`/api/salud` · `donar`, variable BARRIOSCOPIO_DONAR_URL): se cambia sin volver a publicar el globo.
 * Sin enlace configurado, el apartado se muestra igual, sin el botón.
 */
export function Donar({ salud }: { salud?: Salud | null }) {
  const enlace = salud?.donar || "";
  return (
    <aside className="donar" aria-labelledby="titulo-donar">
      <h2 id="titulo-donar" className="donar-titulo">Ayúdanos a mantener Barrioscopio</h2>
      <p className="donar-texto">
        Barrioscopio es gratis y lo hacemos cuatro personas en nuestro tiempo libre. Mantenerlo en línea cuesta, y tu
        aporte va directo a eso:
      </p>
      <ul className="donar-lista">
        <li>
          <strong>Los servicios que usa la app.</strong> La voz de AnIA (ElevenLabs), la lectura de las noticias
          (Firecrawl) y el mapa 3D (Cesium) se pagan por uso.
        </li>
        <li>
          <strong>Los edificios de todo Chile en 3D.</strong> Queremos modelarlos con Google Maps, para que en cualquier
          comuna se vea la altura real de lo que hay y de lo que viene.
        </li>
        <li>
          <strong>Las herramientas con que lo programamos.</strong> Sí, también tenemos que pagar las cuentas de Claude.
        </li>
      </ul>
      {enlace
        ? <a className="donar-boton" href={enlace} target="_blank" rel="noreferrer">Donar</a>
        : <p className="nota">El enlace para donar estará disponible muy pronto.</p>}
    </aside>
  );
}
