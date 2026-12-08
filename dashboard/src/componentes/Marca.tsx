/** El logo de Barrioscopio (issue #165): el rombo amarillo de las señales de la calle con un lente adentro, y el nombre.
 *  El mismo dibujo de scripts/marca.py. El amarillo y el negro del símbolo no cambian con el tema: el rombo se lee
 *  igual sobre claro y sobre oscuro. */
export function Simbolo({ tam = 30 }: { tam?: number }) {
  return (
    <svg className="simbolo" viewBox="0 0 64 64" width={tam} height={tam} aria-hidden="true">
      <rect x="10.5" y="10.5" width="43" height="43" rx="9" transform="rotate(45 32 32)" fill="#ffd60a" />
      <circle cx="32" cy="32" r="11.5" fill="none" stroke="#141414" strokeWidth="6" />
      <circle cx="32" cy="32" r="3.6" fill="#141414" />
    </svg>
  );
}

export function Marca() {
  return (
    <p className="marca"><Simbolo /><span>Barrioscopio</span></p>
  );
}
