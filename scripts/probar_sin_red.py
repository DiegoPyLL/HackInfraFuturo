"""Prueba la demo SIN internet (#72): abre el Edge instalado con Playwright, bloquea todo lo que no sea el servidor
local y saca tres capturas: la portada en Calbuco, una respuesta de Calbuco y el cambio a Mejillones.

    uv run python -m chatbot.servidor --demo --puerto 8090        # en otra terminal
    uv run --with playwright python scripts/probar_sin_red.py http://localhost:8090 <carpeta-de-capturas>

Imprime qué dominios quedaron bloqueados (deben ser solo las teselas de OpenStreetMap), los errores de JavaScript
(debe ser ninguno) y cuántos mapas, etiquetas del mapa base y lienzos hay en la página. Usa tiempo real: las capturas
de Edge sin ventana con --virtual-time-budget no repintan bien el mapa después de una respuesta.
"""
import sys
from playwright.sync_api import sync_playwright

base, salida = sys.argv[1], sys.argv[2]
pregunta = "Vivo en Calbuco, cerca de las salmoneras. ¿Qué proyectos hay cerca de mi casa?"
with sync_playwright() as p:
    nav = p.chromium.launch(channel="msedge", headless=True)
    pag = nav.new_page(viewport={"width": 1440, "height": 900})
    bloqueadas = []
    def filtrar(ruta):
        if ruta.request.url.startswith(base):
            ruta.continue_()
        else:
            bloqueadas.append(ruta.request.url.split("/")[2]); ruta.abort("internetdisconnected")
    pag.route("**/*", filtrar)
    errores = []
    pag.on("pageerror", lambda e: errores.append(str(e)))
    pag.goto(f"{base}/?lente=calbuco"); pag.wait_for_timeout(4000)
    pag.screenshot(path=f"{salida}/pw-portada.png")
    pag.fill("#pregunta-portada", pregunta); pag.keyboard.press("Enter")
    pag.wait_for_selector(".ver-en-mapa", timeout=30000); pag.wait_for_timeout(4000)
    pag.screenshot(path=f"{salida}/pw-respuesta.png")
    pag.click(".lente-boton[data-lente=mejillones]"); pag.wait_for_timeout(4000)
    pag.screenshot(path=f"{salida}/pw-mejillones.png")
    n = pag.evaluate("() => ({contenedores: document.querySelectorAll('.leaflet-container').length, "
                     "etiquetas: document.querySelectorAll('.mapa-base-etiqueta').length, "
                     "canvas: document.querySelectorAll('.leaflet-base-pane canvas').length})")
    print("bloqueadas:", sorted(set(bloqueadas)), "| errores JS:", errores, "| DOM:", n)
    nav.close()
