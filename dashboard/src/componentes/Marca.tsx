/** El logo de «Lo que viene» (issue #165): el pin con el sol que asoma y el nombre. El mismo dibujo de
 *  scripts/marca.py; aquí el pin toma el color de acento de la app, así sigue el tema claro u oscuro. */
export function Simbolo({ tam = 28 }: { tam?: number }) {
  return (
    <svg className="simbolo" viewBox="0 0 64 64" width={tam} height={tam} aria-hidden="true">
      <path d="M32 62C26.5 54.5 10 40.5 10 27a22 22 0 0 1 44 0c0 13.5-16.5 27.5-22 35z" fill="var(--acento)" />
      <clipPath id="simbolo-ventana"><circle cx="32" cy="27" r="13.5" /></clipPath>
      <g clipPath="url(#simbolo-ventana)">
        <rect x="18" y="13" width="28" height="19.5" fill="#fff" />
        <circle cx="32" cy="32" r="7" fill="#f2a93b" />
        <rect x="18" y="32" width="28" height="10" fill="var(--acento)" />
      </g>
    </svg>
  );
}

export function Marca() {
  return (
    <p className="marca"><Simbolo /><span>Lo que viene</span></p>
  );
}
