# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools", "brotli", "uharfbuzz", "pillow", "playwright"]
# ///
"""La marca de Barrioscopio: logo, símbolo, favicon, íconos e imagen para compartir (issue #165).

    uv run scripts/marca.py

El símbolo es el rombo amarillo de las señales de la calle, el que dice «atención», con un lente adentro: mira de cerca
lo que pasa en tu barrio. Amarillo de señal #FFD60A y negro #141414; letra Bricolage Grotesque (licencia OFL), que se
convierte a trazos para que el logo se vea igual en GitHub, donde no está la fuente. Escribe:

    docs/marca/logo.svg, logo-oscuro.svg   símbolo y nombre, para fondo claro y oscuro (el README elige según el tema)
    docs/marca/simbolo.svg                 solo el rombo
    docs/marca/compartir.png               1280 x 640, la vista previa al compartir el enlace
    dashboard/public/favicon.svg, favicon.ico, apple-touch-icon.png, icono-192.png, icono-512.png, compartir.png
    dashboard/index.html                   el logo de la pantalla de carga, entre las marcas «carga:logo»

Los PNG se dibujan desde los mismos SVG con Edge (Playwright, channel="msedge"), sin bajar un navegador.
"""

from __future__ import annotations

import io
import re
from functools import cache
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
FUENTE = RAIZ / "dashboard" / "src" / "fuentes" / "BricolageGrotesque.woff2"
MARCA = RAIZ / "docs" / "marca"
PUBLICO = RAIZ / "dashboard" / "public"

# Los mismos de dashboard/src/estilos.css
AMARILLO = "#ffd60a"
NEGRO = "#141414"
CLARO = {"texto": NEGRO, "texto2": "#5f5f5a"}
OSCURO = {"texto": "#f4f4ef", "texto2": "#a9a99f"}

NOMBRE = "Barrioscopio"
LEMA = "Tu barrio, visto de cerca"


def simbolo(x: float = 0, y: float = 0, alto: float = 64) -> str:
    """El rombo con el lente en una caja de 64 x 64, escalado a `alto` y puesto en (x, y)."""
    s = alto / 64
    return f"""<g transform="translate({x:g} {y:g}) scale({s:g})">
  <rect x="10.5" y="10.5" width="43" height="43" rx="9" transform="rotate(45 32 32)" fill="{AMARILLO}"/>
  <circle cx="32" cy="32" r="11.5" fill="none" stroke="{NEGRO}" stroke-width="6"/>
  <circle cx="32" cy="32" r="3.6" fill="{NEGRO}"/>
</g>"""


@cache
def _fuente(peso: int, optico: int) -> tuple[bytes, TTFont]:
    """La fuente variable fijada en un peso y un tamaño óptico, como bytes (para HarfBuzz) y abierta (para los trazos)."""
    fija = instancer.instantiateVariableFont(TTFont(FUENTE), {"wght": peso, "opsz": optico})
    fija.flavor = None
    datos = io.BytesIO()
    fija.save(datos)
    return datos.getvalue(), TTFont(io.BytesIO(datos.getvalue()))


def texto_a_trazo(texto: str, peso: int, tam: float, x: float, base: float, apretar: float = 0) -> tuple[str, float]:
    """El texto como un <path>, con el espaciado de la fuente (HarfBuzz). `apretar` es el letter-spacing en em.
    Devuelve el trazo y el ancho."""
    datos, tt = _fuente(peso, max(12, min(96, round(tam))))
    fuente = hb.Font(hb.Face(datos))
    buf = hb.Buffer()
    buf.add_str(texto)
    buf.guess_segment_properties()
    hb.shape(fuente, buf, {"kern": True, "liga": True})
    glifos = tt.getGlyphSet()
    orden = tt.getGlyphOrder()
    em = tt["head"].unitsPerEm
    escala = tam / em
    pen = SVGPathPen(glifos)
    cursor = 0.0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        t = TransformPen(pen, (escala, 0, 0, -escala, x + (cursor + pos.x_offset) * escala, base - pos.y_offset * escala))
        glifos[orden[info.codepoint]].draw(t)
        cursor += pos.x_advance + apretar * em
    return pen.getCommands(), (cursor - apretar * em) * escala


def logo(c: dict[str, str]) -> str:
    trazo, ancho = texto_a_trazo(NOMBRE, 800, 50, 80, 50, -0.04)
    lema, ancho_lema = texto_a_trazo(LEMA, 400, 15.5, 82, 75)
    w = 80 + max(ancho, ancho_lema) + 4
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} 88" width="{w:.0f}" height="88" role="img" aria-label="{NOMBRE}">
<title>{NOMBRE}</title>
{simbolo(0, 8, 72)}
<path d="{trazo}" fill="{c['texto']}"/>
<path d="{lema}" fill="{c['texto2']}"/>
</svg>
"""


def solo_simbolo() -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64" role="img" aria-label="{NOMBRE}">
<title>{NOMBRE}</title>
{simbolo()}
</svg>
"""


def favicon() -> str:
    """El rombo ocupando toda la caja, con el lente un poco más grueso para que se lea a 16 px."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<rect x="8" y="8" width="48" height="48" rx="10" transform="rotate(45 32 32)" fill="{AMARILLO}"/>
<circle cx="32" cy="32" r="12" fill="none" stroke="{NEGRO}" stroke-width="7.5"/>
<circle cx="32" cy="32" r="4.2" fill="{NEGRO}"/>
</svg>
"""


def icono_app() -> str:
    """Ícono de pantalla de inicio: el rombo sobre negro, a sangre (iOS y Android recortan las esquinas)."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<rect width="64" height="64" fill="{NEGRO}"/>
{simbolo(9.6, 9.6, 44.8)}
</svg>
"""


def compartir() -> str:
    """1280 x 640: la tarjeta que se ve al pegar el enlace en un chat o una red social."""
    trazo, _ = texto_a_trazo(NOMBRE, 800, 112, 360, 300, -0.04)
    linea1, _ = texto_a_trazo("¿Qué proyectos vienen cerca de mi casa", 400, 38, 364, 382)
    linea2, _ = texto_a_trazo("y cómo cambia mi calidad de vida?", 400, 38, 364, 432)
    pie, _ = texto_a_trazo("345 comunas de Chile · SEIA · SMA · Censo 2024 · cada dato con su fuente", 400, 24, 364, 520)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 640" width="1280" height="640">
<rect width="1280" height="640" fill="{NEGRO}"/>
<rect x="0" y="616" width="1280" height="24" fill="{AMARILLO}"/>
{simbolo(70, 172, 270)}
<path d="{trazo}" fill="#ffffff"/>
<path d="{linea1}" fill="{OSCURO['texto']}"/>
<path d="{linea2}" fill="{OSCURO['texto']}"/>
<path d="{pie}" fill="{OSCURO['texto2']}"/>
</svg>
"""


def logo_de_carga() -> str:
    """El logo de la pantalla de carga (dashboard/index.html): va escrito dentro de la página para que se vea al
    instante, antes de que lleguen la letra y el código. El nombre es un trazo, con un decimal para que pese poco.
    Las medidas del rombo y del ojo (en index.html, como porcentajes) son las mismas de `simbolo()`."""
    trazo, ancho = texto_a_trazo(NOMBRE, 800, 40, 0, 32, -0.04)
    trazo = re.sub(r"-?\d+\.\d+", lambda m: f"{float(m.group()):.1f}".rstrip("0").rstrip("."), trazo)
    # El símbolo va armado con cajas, no con un SVG: así el navegador mueve el ojo en un hilo aparte (solo cambia
    # `transform`) y la animación no se entrecorta mientras el hilo principal está ocupado cargando el mapa.
    return f"""<div class="carga-marca" aria-hidden="true">
          <div class="carga-rombo"></div>
          <div class="carga-ojo"><div class="carga-iris"><div class="carga-pupila"></div></div></div>
        </div>
        <svg class="carga-nombre" viewBox="0 0 {ancho:.0f} 42" width="{ancho:.0f}" height="42" role="img" aria-label="{NOMBRE}">
          <path d="{trazo}" fill="#fff"/>
        </svg>"""


def escribir_carga() -> None:
    """Pone el logo en dashboard/index.html, entre <!-- carga:logo --> y <!-- /carga:logo -->."""
    ruta = RAIZ / "dashboard" / "index.html"
    pagina = ruta.read_text(encoding="utf-8")
    sangria = "\n        "
    nueva, cuantas = re.subn(r"(<!-- carga:logo -->).*?(<!-- /carga:logo -->)",
                             lambda m: m.group(1) + sangria + logo_de_carga() + sangria + m.group(2), pagina, flags=re.S)
    if cuantas == 1 and nueva != pagina:
        ruta.write_text(nueva, encoding="utf-8", newline="\n")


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
    (MARCA / "simbolo.svg").write_text(solo_simbolo(), encoding="utf-8")
    ico = favicon()
    (PUBLICO / "favicon.svg").write_text(ico, encoding="utf-8")

    tarjeta = png(compartir(), 1280, 640)
    (MARCA / "compartir.png").write_bytes(tarjeta)
    (PUBLICO / "compartir.png").write_bytes(tarjeta)
    app = icono_app()
    (PUBLICO / "apple-touch-icon.png").write_bytes(png(app, 180, 180, NEGRO))
    (PUBLICO / "icono-192.png").write_bytes(png(app, 192, 192, NEGRO))
    (PUBLICO / "icono-512.png").write_bytes(png(app, 512, 512, NEGRO))
    grande = Image.open(io.BytesIO(png(ico, 256, 256)))
    grande.save(PUBLICO / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    escribir_carga()
    print("Marca escrita en docs/marca/ y dashboard/public/")


if __name__ == "__main__":
    main()
