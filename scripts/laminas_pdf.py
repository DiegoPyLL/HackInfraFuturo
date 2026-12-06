"""Genera docs/pitch-laminas.pdf desde docs/pitch-laminas.html y revisa que ninguna lámina se desborde (#127).

    uv run --with playwright python scripts/laminas_pdf.py                       # revisa y escribe el PDF
    uv run --with playwright python scripts/laminas_pdf.py --capturas <carpeta>  # además, un PNG por lámina
    uv run --with playwright python scripts/laminas_pdf.py --solo-revisar        # no escribe el PDF

Usa el Edge instalado (no descarga navegadores). Necesita red para las fuentes de Google Fonts: sin ellas el PDF
sale con Arial. Cada página del PDF es una lámina de 1920×1080, con el marcador de bloques de la Fase 1.
Termina con código 1 si algún elemento se sale de su lámina.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
HTML = RAIZ / "docs" / "pitch-laminas.html"
PDF = RAIZ / "docs" / "pitch-laminas.pdf"
MARGEN = 40  # px que se dejan libres en el borde derecho e inferior de cada lámina

REVISAR = """(margen) => {
  const fuera = [];
  document.querySelectorAll('#deck > section').forEach((s, i) => {
    s.classList.add('activa');
    const caja = s.getBoundingClientRect();
    s.querySelectorAll('h1, h2, h3, p, li, div, span').forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.width === 0) return;
      if (r.bottom > caja.bottom - margen || r.right > caja.right - margen) {
        fuera.push(`lámina ${i + 1}: <${el.tagName.toLowerCase()} class="${el.className}"> llega a ` +
                   `x=${Math.round(r.right - caja.left)}, y=${Math.round(r.bottom - caja.top)}`);
      }
    });
    s.classList.remove('activa');
  });
  return fuera;
}"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--capturas", type=Path, help="carpeta donde guardar lamina-<n>.png")
    ap.add_argument("--pdf", type=Path, default=PDF, help=f"dónde escribir el PDF (por omisión, {PDF.relative_to(RAIZ)})")
    ap.add_argument("--solo-revisar", action="store_true", help="revisa los desbordes sin escribir el PDF")
    args = ap.parse_args()

    with sync_playwright() as p:
        nav = p.chromium.launch(channel="msedge", headless=True)
        pagina = nav.new_page(viewport={"width": 1920, "height": 1080})
        errores: list[str] = []
        pagina.on("pageerror", lambda e: errores.append(str(e)))
        pagina.goto(HTML.as_uri(), wait_until="networkidle")
        pagina.evaluate("document.fonts.ready")
        pagina.add_style_tag(content=".rise { animation: none !important; } #ayuda { display: none !important; }")

        fuera = pagina.evaluate(REVISAR, MARGEN)
        total = pagina.evaluate("document.querySelectorAll('#deck > section').length")
        for e in errores:
            print("Error de JavaScript:", e)
        print("\n".join(fuera) if fuera else f"{total} láminas, sin desbordes.")

        if args.capturas:
            args.capturas.mkdir(parents=True, exist_ok=True)
            for i in range(total):
                pagina.evaluate("(n) => mostrar(n)", i)
                pagina.wait_for_timeout(150)
                pagina.screenshot(path=str(args.capturas / f"lamina-{i + 1}.png"))
            print(f"{total} capturas en {args.capturas}")

        if not args.solo_revisar:
            pagina.emulate_media(media="print")
            pagina.pdf(path=str(args.pdf), width="1920px", height="1080px", print_background=True,
                       prefer_css_page_size=True)
            print(f"PDF: {args.pdf}")
        nav.close()

    return 1 if fuera or errores else 0


if __name__ == "__main__":
    sys.exit(main())
