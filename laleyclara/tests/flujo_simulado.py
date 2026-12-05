"""Flujo de «Investiga tu caso» simulado: sin red, sin IA y sin créditos. Para pruebas y para ensayar la demo.

    python scripts/ensayar_investigar.py      # abre la app con este flujo, con pausas como si fuera real

Las respuestas citan un texto con forma real de la Dirección del Trabajo, pero es un EJEMPLO: no lo uses como fuente.
"""
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from core import servicios  # noqa: E402,F401  (agrega la raíz del repo al path: hif)
from hif.boveda import Boveda  # noqa: E402
from hif.flujo import Aclaracion, Caso, Entrega, Evento, Hallazgo, Narracion, Resultado  # noqa: E402

URL = "https://www.dt.gob.cl/portal/1628/w3-article-60000.html"
CITA = "puede reclamar ante la Inspección del Trabajo dentro del plazo de sesenta días hábiles"


class FlujoSimulado:
    def __init__(self, escuchas, raiz, pausa=0.0):
        self.escuchas, self.raiz, self.pausa, self.cliente = escuchas, raiz, pausa, None
        self.caso = Caso("Despido con licencia", "Trabajadora.", "La despidieron con licencia.", "Saber si es legal.",
                         preguntas=["¿Se puede despedir con licencia?", "¿Qué plazo hay para reclamar?"])

    def emitir(self, e):
        time.sleep(self.pausa)
        for f in self.escuchas:
            f(e)

    def aclarar(self, relato, respuestas=(), forzar=False):
        self.emitir(Evento("contexto", "inicio", "El agente de contexto está leyendo tu caso."))
        if not respuestas and not forzar:
            self.emitir(Evento("contexto", "preguntas", "Faltan datos",
                               voz="Te despidieron y quieres saber si es legal. Te dejé una pregunta en pantalla."))
            return Aclaracion("faltan_datos", "Te despidieron y quieres saber si es legal.",
                              [{"pregunta": "¿Tenías licencia médica?", "por_que": "Cambia la regla.",
                                "opciones": ["Sí", "No"]}], self.caso, ronda=1)
        self.emitir(Evento("contexto", "listo", "Caso definido",
                           voz="Ya tengo lo necesario: le paso tu caso al investigador."))
        return Aclaracion("listo", "Te despidieron con licencia médica.", caso=self.caso, ronda=2)

    def investigar(self, caso=None, *, investigacion="", nueva_pregunta=""):
        b = Boveda(self.raiz)
        inv = investigacion or b.crear_investigacion("Despido con licencia")
        cod = inv.rsplit("-", 1)[1]
        self.emitir(Evento("investigador", "busqueda", "Buscó «despido licencia médica Chile»: 6 resultados.", hito=True))
        self.emitir(Evento("investigador", "lectura", "Leyó Despido y licencia médica (oficial).", hito=True))
        b.guardar(f"{cod}-caso", "caso", "Despido con licencia", "Caso", investigacion=inv)
        b.guardar(f"{cod}-p1", "pregunta", "¿Se puede despedir con licencia?", "", [f"{cod}-caso"], inv)
        b.guardar(f"{cod}-p2", "pregunta", "¿Qué plazo hay para reclamar?", "", [f"{cod}-caso"], inv)
        b.guardar("fuente-12345678", "fuente", "Dirección del Trabajo", "Texto", datos={"url": URL, "oficial": True})
        b.guardar(f"{cod}-h1", "hallazgo", "Plazo para reclamar", f"> «{CITA}»", [f"{cod}-p2", "fuente-12345678"], inv)
        self.emitir(Evento("investigador", "hallazgo", "Hallazgo en dt.gob.cl", hito=True,
                           voz="El investigador encontró en la Dirección del Trabajo el plazo para reclamar."))
        self.emitir(Evento("revisor", "suficiente", "Revisión: suficiente.",
                           voz="Con lo que encontramos ya se puede responder tu duda. Ahora armamos el resultado."))
        h = Hallazgo(f"{cod}-h1", 2, CITA, f"web:{URL}", "fuente-12345678", "Dirección del Trabajo", URL, True)
        e = Entrega("Tienes 60 días hábiles para reclamar ante la Inspección del Trabajo.",
                    [{"texto": "Puedes reclamar en la Inspección del Trabajo.", "hallazgos": [h.id]}],
                    [{"texto": "Según la Dirección del Trabajo, reclama dentro de 60 días hábiles.", "hallazgos": [h.id]}],
                    ["¿Qué excepciones aplican?"], ["Revisa tu caso con orientación legal gratuita."],
                    [{"fuente_id": h.fuente_id, "nota": h.nota_fuente, "titulo": "Dirección del Trabajo", "url": URL,
                      "dominio": "dt.gob.cl", "oficial": True, "hallazgos": [h.id]}])
        self.emitir(Evento("entrega", "fin", "Listo", voz="Listo. " + e.respuesta_corta))
        return Resultado(inv, caso or self.caso, e, [h], {"suficiente": True}, {"busquedas": 1, "lecturas": 1},
                         segundos=4.0)


class SecretarioSimulado:
    """Dice tal cual los eventos con voz. `audio` simula la voz de ElevenLabs (bytes que el navegador no reproduce)."""

    def __init__(self, al_narrar, audio=None):
        self.al_narrar, self.audio = al_narrar, audio

    def escuchar(self, e):
        if e.voz:
            self.al_narrar(Narracion(e.voz, self.audio))

    def cerrar(self, espera=0):
        pass


def instalar(raiz=None, pausa=0.8):
    """Hace que modulos/investigar.py use el flujo simulado. Solo para ensayar o probar en un navegador."""
    import tempfile

    from modulos import investigar
    raiz = Path(raiz or tempfile.mkdtemp(prefix="boveda-simulada-"))
    investigar.disponible = lambda: True
    investigar.crear_flujo = lambda escuchas: FlujoSimulado(escuchas, raiz, pausa)
    investigar.crear_secretario = lambda flujo, al_narrar, natural: SecretarioSimulado(al_narrar)
    investigar.boveda = lambda: Boveda(raiz)
    return raiz
