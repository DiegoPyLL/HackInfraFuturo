# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools", "uharfbuzz", "pillow", "playwright"]
# ///
"""La marca de «Lo que viene»: logo, símbolo, favicon e imagen para compartir (issue #165).

    uv run scripts/marca.py

El símbolo es un pin de mapa con una ventana donde asoma el sol sobre el horizonte: lo que viene a un lugar. Usa los
colores de la app (dashboard/src/estilos.css) y la letra Geist Bold, que se convierte a trazos para que el logo se vea
igual en GitHub, donde no está la fuente. Escribe:

    docs/marca/logo.svg, logo-oscuro.svg   símbolo y nombre, para fondo claro y oscuro (el README elige según el tema)
    docs/marca/simbolo.svg                 solo el pin
    docs/marca/compartir.png               1280 x 640, la vista previa al compartir el enlace
    dashboard/public/favicon.svg, favicon.ico, apple-touch-icon.png, icono-192.png, icono-512.png, compartir.png

Los PNG se dibujan desde los mismos SVG con Edge (Playwright, channel="msedge"), sin bajar un navegador.
"""

from __future__ import annotations

import io
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
FUENTES = RAIZ / "dashboard" / "src" / "fuentes"
MARCA = RAIZ / "docs" / "marca"
PUBLICO = RAIZ / "dashboard" / "public"

# Colores de dashboard/src/estilos.css
CLARO = {"pin": "#116492", "texto": "#0a1929", "texto2": "#50627a", "cielo": "#ffffff"}
OSCURO = {"pin": "#38a9e8", "texto": "#eef3f8", "texto2": "#9db0c4", "cielo": "#ffffff"}
SOL = "#f2a93b"

NOMBRE = "Lo que viene"
LEMA = "Qué viene a tu barrio, con datos oficiales"


def simbolo(c: dict[str, str], x: float = 0, y: float = 0, alto: float = 64) -> str:
    """El pin en una caja de 64 x 64, escalado a `alto` y puesto en (x, y)."""
    s = alto / 64
    return f"""<g transform="translate({x:g} {y:g}) scale({s:g})">
  <path d="M32 62C26.5 54.5 10 40.5 10 27a22 22 0 0 1 44 0c0 13.5-16.5 27.5-22 35z" fill="{c['pin']}"/>
  <clipPath id="ventana"><circle cx="32" cy="27" r="13.5"/></clipPath>
  <g clip-path="url(#ventana)">
    <rect x="18" y="13" width="28" height="19.5" fill="{c['cielo']}"/>
    <circle cx="32" cy="32" r="7" fill="{SOL}"/>
    <rect x="18" y="32" width="28" height="10" fill="{c['pin']}"/>
  </g>
</g>"""


def texto_a_trazo(texto: str, archivo: str, tam: float, x: float, base: float) -> tuple[str, float]:
    """El texto como un <path>, con el espaciado de la fuente (HarfBuzz). Devuelve el trazo y el ancho."""
    ruta = FUENTES / archivo
    cara = hb.Face(ruta.read_bytes())
    fuente = hb.Font(cara)
    buf = hb.Buffer()
    buf.add_str(texto)
    buf.guess_segment_properties()
    hb.shape(fuente, buf, {"kern": True, "liga": True})
    tt = TTFont(ruta)
    glifos = tt.getGlyphSet()
    orden = tt.getGlyphOrder()
    escala = tam / tt["head"].unitsPerEm
    pen = SVGPathPen(glifos)
    cursor = 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        nombre = orden[info.codepoint]
        t = TransformPen(pen, (escala, 0, 0, -escala, x + (cursor + pos.x_offset) * escala, base - pos.y_offset * escala))
        glifos[nombre].draw(t)
        cursor += pos.x_advance
    return pen.getCommands(), cursor * escala


def logo(c: dict[str, str]) -> str:
    trazo, ancho = texto_a_trazo(NOMBRE, "Geist-Bold.otf", 44, 78, 50)
    lema, ancho_lema = texto_a_trazo(LEMA, "Geist-Regular.otf", 15, 80, 74)
    w = 78 + max(ancho, ancho_lema) + 4
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} 84" width="{w:.0f}" height="84" role="img" aria-label="{NOMBRE}">
<title>{NOMBRE}</title>
{simbolo(c, 0, 8, 68)}
<path d="{trazo}" fill="{c['texto']}"/>
<path d="{lema}" fill="{c['texto2']}"/>
</svg>
"""


def solo_simbolo(c: dict[str, str]) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64" role="img" aria-label="{NOMBRE}">
<title>{NOMBRE}</title>
{simbolo(c)}
</svg>
"""


def favicon() -> str:
    """El símbolo, que cambia de color con el tema del sistema. Un poco más grueso que el pin del logo."""
    claro, oscuro = CLARO["pin"], OSCURO["pin"]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="2 0 60 64">
<style>.pin{{fill:{claro}}}@media (prefers-color-scheme:dark){{.pin{{fill:{oscuro}}}}}</style>
<path class="pin" d="M32 63C26 55 8 41 8 27a24 24 0 0 1 48 0c0 14-18 28-24 36z"/>
<clipPath id="v"><circle cx="32" cy="27" r="14"/></clipPath>
<g clip-path="url(#v)">
  <rect x="17" y="12" width="30" height="20.5" fill="#fff"/>
  <circle cx="32" cy="32" r="7.5" fill="{SOL}"/>
  <rect class="pin" x="17" y="32" width="30" height="11"/>
</g>
</svg>
"""


def compartir() -> str:
    """1280 x 640: la tarjeta que se ve al pegar el enlace en un chat o una red social."""
    c = CLARO
    trazo, _ = texto_a_trazo(NOMBRE, "Geist-Bold.otf", 96, 330, 300)
    linea1, _ = texto_a_trazo("¿Qué proyectos vienen cerca de mi casa", "Geist-Regular.otf", 38, 334, 380)
    linea2, _ = texto_a_trazo("y cómo cambia mi calidad de vida?", "Geist-Regular.otf", 38, 334, 430)
    pie, _ = texto_a_trazo("345 comunas de Chile · SEIA · SMA · Censo 2024 · cada dato con su fuente",
                           "Geist-Regular.otf", 24, 334, 520)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 640" width="1280" height="640">
<rect width="1280" height="640" fill="#f6f9fc"/>
<rect x="0" y="600" width="1280" height="40" fill="{c['pin']}"/>
{simbolo(c, 90, 170, 220)}
<path d="{trazo}" fill="{c['texto']}"/>
<path d="{linea1}" fill="{c['texto']}"/>
<path d="{linea2}" fill="{c['texto']}"/>
<path d="{pie}" fill="{c['texto2']}"/>
</svg>
"""


def png(svg: str, ancho: int, alto: int, fondo: str = "transparent") -> bytes:
    from playwright.sync_api import sync_playwright

    html = f"<html><body style='margin:0;background:{fondo}'>{svg.replace('<svg ', f'<svg style=\"display:block;width:{ancho}px;height:{alto}px\" ', 1)}</body></html>"
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="msedge", headless=True)
        pag = nav.new_page(viewport={"width": ancho, "height": alto}, device_scale_factor=1)
        pag.set_content(html)
        datos = pag.screenshot(omit_background=fondo == "transparent")
        nav.close()
    return datos


def main() -> None:
    MARCA.mkdir(parents=True, exist_ok=True)
    (MARCA / "logo.svg").write_text(logo(CLARO), encoding="utf-8")
    (MARCA / "logo-oscuro.svg").write_text(logo(OSCURO), encoding="utf-8")
    (MARCA / "simbolo.svg").write_text(solo_simbolo(CLARO), encoding="utf-8")
    ico = favicon()
    (PUBLICO / "favicon.svg").write_text(ico, encoding="utf-8")

    tarjeta = png(compartir(), 1280, 640)
    (MARCA / "compartir.png").write_bytes(tarjeta)
    (PUBLICO / "compartir.png").write_bytes(tarjeta)
    # Los íconos de pantalla de inicio van sobre blanco: iOS y Android ponen negro detrás de lo transparente.
    sobre_blanco = ico.replace('viewBox="2 0 60 64"', 'viewBox="-6 -4 76 72"')
    (PUBLICO / "apple-touch-icon.png").write_bytes(png(sobre_blanco, 180, 180, "#ffffff"))
    (PUBLICO / "icono-192.png").write_bytes(png(sobre_blanco, 192, 192, "#ffffff"))
    (PUBLICO / "icono-512.png").write_bytes(png(sobre_blanco, 512, 512, "#ffffff"))
    grande = Image.open(io.BytesIO(png(ico, 256, 256)))
    grande.save(PUBLICO / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    print("Marca escrita en docs/marca/ y dashboard/public/")


if __name__ == "__main__":
    main()
