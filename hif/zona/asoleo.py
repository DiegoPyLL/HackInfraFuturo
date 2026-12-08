"""«¿Va a haber sol en mi casa a las 12?»: el cielo y el sol a una hora, en un punto. Sin IA.

Antes esa pregunta caía en «general»: el motor salía a revisar el plan regulador y los permisos y el reporte no decía
nada del sol. Aquí se reconoce (`detectar`), se consulta el pronóstico por hora de Open-Meteo en la dirección exacta y
se calcula dónde estará el sol con `hif.zona.sol` (fórmulas de la NOAA). La respuesta se arma con código
(`respuesta`): no pasa por el modelo y sale igual en el modo público.

El veredicto sale de los minutos de sol directo que el pronóstico da para esa hora (`sunshine_duration`), no solo del
porcentaje de nubes: un cielo «98 % cubierto» de nubes altas y delgadas deja pasar el sol.

Además se revisa si algo le tapa el sol a ese punto (`hif.zona.obstaculos`): la sombra de los edificios vecinos, con
el mismo método del estudio de sombras de «Tu cuadra», y el relieve hacia donde está el sol.

Lo que **no** ve: los árboles (no hay un mapa público con su altura) y los edificios que OpenStreetMap no tiene o no
les conoce la altura. Por eso esa parte sale como aproximada.

Open-Meteo: gratis y sin llave para uso no comercial, datos CC BY 4.0 (igual que `hif.zona.clima`).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import httpx

from hif.zona import obstaculos, sol
from hif.zona.tipos import Dato, Lugar

URL = "https://api.open-meteo.com/v1/forecast"
NOMBRE = "Sol y nubes a esa hora (pronóstico de Open-Meteo y posición del sol)"
FUENTE = "Open-Meteo (pronóstico por hora) · posición del sol con las fórmulas de la NOAA"
URL_FUENTE = "https://open-meteo.com/"
RESPONSABLE = "Open-Meteo (modelos ECMWF, GFS, ICON y otros)"
DIAS = 7
VARIABLES = ("sunshine_duration", "cloud_cover", "is_day", "uv_index", "temperature_2m", "precipitation_probability")
SIN_SOMBRA = ("La sombra de los vecinos y del relieve es aproximada: usa las alturas de OpenStreetMap (o estimadas), "
              "suelo plano y el punto donde quedó ubicada la dirección. No cuenta los árboles.")
NO_SABEMOS = ("Si un árbol le da sombra a esa hora: no hay un mapa público con la altura de los árboles. Tampoco entran "
              "los edificios que OpenStreetMap no tiene dibujados o no les conoce la altura.")
URL_OSM = "https://www.openstreetmap.org/copyright"

_SEMANA = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
          "noviembre", "diciembre")
_RUMBOS = ("el norte", "el noreste", "el este", "el sureste", "el sur", "el suroeste", "el oeste", "el noroeste")

# la pregunta habla del sol o del cielo…
_SOL = re.compile(r"\b(sol|soleado|asoleado|solcito|despejado|nublado|nubes|nubosidad)\b")
# …y de si lo habrá (no de cuánto sol quita un edificio: eso es «Tu cuadra»)
_PRONOSTICO = re.compile(r"va a haber|va a estar|va a salir|habra|hay sol|hara sol|estara|sale el sol|saldra|"
                         r"pronostico|\bclima\b|\btiempo\b")
_HORA = re.compile(r"\b(\d{1,2})(?:[:.](\d{2}))?(?:\s*(a\.?\s?m\b\.?|p\.?\s?m\b\.?|hrs?\b|horas\b))?"
                   r"(?:\s+de la (manana|tarde|noche|madrugada))?")


@dataclass(frozen=True)
class Pedido:
    """Lo que la persona pidió saber: a qué hora (u horas) y qué día."""
    horas: tuple[int, ...]   # 0–23. Vacío: no dijo hora (se responde por el día). Dos: «12 am» puede ser mediodía
    dia: int | None = None   # 0 hoy, 1 mañana…; None: la próxima vez que sea esa hora
    supuesto: str = ""       # cómo se leyó una hora ambigua, para decirlo


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


def _horas(t: str) -> tuple[list[int], str]:
    if "mediodia" in t:
        return [12], ""
    if "medianoche" in t:
        return [0], ""
    for m in _HORA.finditer(t):
        h, minutos, sufijo, franja = int(m.group(1)), m.group(2), (m.group(3) or "").replace(".", "").replace(" ", ""), m.group(4)
        antes = t[max(0, m.start() - 5):m.start()]
        # un número suelto no es una hora («Manuel Barrios 4479», «2 pisos»): tiene que venir como hora
        if not (re.search(r"\blas? $", antes) or sufijo or minutos or franja) or h > 24:
            continue
        if sufijo == "pm":
            return [h % 12 + 12], ""
        if sufijo == "am":
            if h == 12:  # en el uso diario, «12 am» se dice tanto por la medianoche como por el mediodía
                return [0, 12], "«12 am» es la medianoche; por si quisiste decir el mediodía, van las dos horas."
            return [h % 12], ""
        if franja in ("tarde", "noche"):
            return [(h % 12 + 12) % 24 if not (franja == "noche" and h == 12) else 0], ""
        if franja in ("manana", "madrugada"):
            return [h % 24], ""
        if 1 <= h <= 6 and not sufijo:  # «a las 3», hablando del sol: de la tarde
            return [h + 12], f"Tomamos «las {h}» como las {h} de la tarde."
        return [h % 24], ""
    return [], ""


def _dia(t: str, hoy: datetime) -> int | None:
    if "pasado manana" in t:
        return 2
    if re.search(r"(?<!de la )(?<!en la )(?<!por la )\bmanana\b", t):  # «mañana», no «de la mañana»
        return 1
    if re.search(r"\bhoy\b", t):
        return 0
    for i, nombre in enumerate(_SEMANA):
        if re.search(rf"\b{_sin_tildes(nombre)}\b", t):
            return (i - hoy.weekday()) % 7
    return None


def detectar(pregunta: str, ahora: datetime | None = None) -> Pedido | None:
    """El pedido, si la pregunta es por el sol o el cielo a una hora o un día; None si es otra cosa."""
    t = _sin_tildes(pregunta)
    if not _SOL.search(t):
        return None
    horas, supuesto = _horas(t)
    if not horas and not _PRONOSTICO.search(t):
        return None
    return Pedido(tuple(horas), _dia(t, ahora or datetime.now(sol.ZONA_CHILE)), supuesto)


def _momento(hora: int, dia: int | None, ahora: datetime) -> datetime:
    base = ahora.replace(hour=hora, minute=0, second=0, microsecond=0)
    if dia is None:  # la próxima vez que sea esa hora
        return base if base > ahora - timedelta(minutes=30) else base + timedelta(days=1)
    return base + timedelta(days=dia)


def _cuando(m: datetime, ahora: datetime) -> str:
    dias = (m.date() - ahora.date()).days
    nombre = "hoy" if dias == 0 else "mañana" if dias == 1 else "el"
    return f"{nombre} {_SEMANA[m.weekday()]} {m.day} de {_MESES[m.month - 1]}"


def _num(x: float, decimales: int = 0) -> str:
    return f"{x:.{decimales}f}".replace(".", ",")


def _uv(x: float) -> str:
    nivel = "bajo" if x < 3 else "moderado" if x < 6 else "alto" if x < 8 else "muy alto" if x < 11 else "extremo"
    return f"índice UV {_num(x)} ({nivel})"


def pronostico(lat: float, lon: float) -> dict[str, Any]:
    """El pronóstico por hora de Open-Meteo para el punto, a 7 días, en hora de Chile."""
    r = httpx.get(URL, timeout=15, params={
        "latitude": lat, "longitude": lon, "hourly": ",".join(VARIABLES), "daily": "sunrise,sunset,sunshine_duration",
        "timezone": "America/Santiago", "forecast_days": DIAS})
    r.raise_for_status()
    return r.json()


def _frase(m: datetime, ahora: datetime, donde: str, lat: float, lon: float, p: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """La frase que responde por una hora y los números que la sostienen."""
    hora = f"{m:%H:%M}"
    elevacion, azimut = sol.posicion(lat, lon, m)
    dia = m.date().isoformat()
    salida, puesta = "", ""
    if dia in p["daily"]["time"]:
        j = p["daily"]["time"].index(dia)
        salida, puesta = p["daily"]["sunrise"][j][11:16], p["daily"]["sunset"][j][11:16]
    datos: dict[str, Any] = {"hora": m.isoformat(), "elevacion": round(elevacion, 1), "azimut": round(azimut),
                             "sale": salida, "se_pone": puesta}
    if elevacion <= 0:
        luz = f" Ese día el sol sale a las {salida} y se pone a las {puesta}." if salida else ""
        return f"No: a las {hora} de {_cuando(m, ahora)} es de noche en {donde}, no hay sol.{luz}", {**datos, "sol": "noche"}
    clave = f"{dia}T{m:%H}:00"
    if clave not in p["hourly"]["time"]:
        return (f"A las {hora} de {_cuando(m, ahora)} el sol estará a {_num(elevacion)}° de altura en {donde}, pero el "
                f"pronóstico de nubes solo llega a {DIAS} días."), {**datos, "sol": "sin_pronostico"}
    i = p["hourly"]["time"].index(clave)
    nubes = p["hourly"]["cloud_cover"][i]
    datos |= {"nubes_pct": nubes, "uv": p["hourly"]["uv_index"][i], "temperatura": p["hourly"]["temperature_2m"][i],
              "lluvia_pct": p["hourly"]["precipitation_probability"][i]}
    rumbo = _RUMBOS[round(azimut / 45) % 8]
    cielo = f"con el sol a {_num(elevacion)}° de altura hacia {rumbo}"
    lugar = f"a las {hora} de {_cuando(m, ahora)} en {donde}"
    if nubes is None:
        return f"El sol estará sobre el horizonte {lugar}, {cielo}; no hay pronóstico de nubes para esa hora.", {**datos, "sol": "sin_pronostico"}
    segundos = (p["hourly"].get("sunshine_duration") or [None] * (i + 1))[i]
    # minutos de sol directo en esa hora; si el pronóstico no los trae, se estiman con las nubes
    minutos = round(segundos / 60) if segundos is not None else round(60 * (1 - nubes / 100))
    datos["minutos_de_sol"] = minutos
    # mucho sol con el cielo «cubierto»: son nubes que lo dejan pasar, y se dice así para que no parezca un error
    nubosidad = f"aunque con nubes que lo dejan pasar ({_num(nubes)} % del cielo)" if minutos >= 45 and nubes >= 60         else f"y {_num(nubes)} % de nubes"
    medida = f"{minutos} de los 60 minutos de esa hora con sol directo {nubosidad}"
    if minutos >= 45:
        return f"Sí: se espera sol {lugar}. El pronóstico da {medida}, {cielo}.", {**datos, "sol": "si"}
    if minutos >= 20:
        return f"Sol entre nubes {lugar}: el pronóstico da {medida}, {cielo}.", {**datos, "sol": "parcial"}
    if minutos >= 5:
        return f"Poco sol {lugar}: el pronóstico da solo {medida}, {cielo}.", {**datos, "sol": "poco"}
    return (f"Probablemente no {lugar}: el pronóstico no da sol directo a esa hora ({_num(nubes)} % de nubes), aunque es "
            f"de día."), {**datos, "sol": "no"}


def datos(lugar: Lugar, pedido: Pedido, ahora: datetime | None = None) -> list[Dato]:
    """Los datos de la ficha: una frase por hora pedida y el resumen de ese día. Cada uno con su fuente."""
    if lugar.lat is None or lugar.lon is None:
        return []
    ahora = ahora or datetime.now(sol.ZONA_CHILE)
    p = pronostico(lugar.lat, lugar.lon)
    donde = lugar.texto or lugar.nombre or lugar.comuna
    hoy = ahora.date().isoformat()
    comun = {"fuente": FUENTE, "url": URL_FUENTE, "fecha": hoy, "responsable": RESPONSABLE, "certeza": "aproximado"}
    horas = pedido.horas or (12,)  # sin hora: el mediodía de ese día, y el resumen del día dice el resto
    aprox = {**comun, "fuente": obstaculos.FUENTE, "url": URL_OSM, "responsable": "OpenStreetMap · Copernicus · NOAA"}
    vecinos: tuple[list, int] | None = None
    salida: list[Dato] = []
    for h in horas:
        m = _momento(h, pedido.dia, ahora)
        frase, numeros = _frase(m, ahora, donde, lugar.lat, lugar.lon, p)
        tapa: dict[str, Any] | None = None
        if numeros["sol"] in ("si", "parcial", "poco"):  # hay sol en el cielo: ¿le llega a ese punto?
            try:
                vecinos = vecinos if vecinos is not None else obstaculos.vecinos(lugar.lat, lugar.lon)
                tapa = obstaculos.revisar(lugar.lat, lugar.lon, m, vecinos)
            except Exception:  # noqa: BLE001  (sin obstáculos se responde igual por el cielo)
                tapa = None
        if tapa and tapa["tapa"] in ("edificio", "relieve"):
            numeros = {**numeros, "sol": "tapado", "obstaculo": tapa}
            frase = f"{frase.replace('Sí: se espera sol', 'En el cielo habrá sol', 1)} {obstaculos.frase(tapa)}"
        salida.append(Dato(f"sol.hora_{h:02d}", "entorno", f"¿Habrá sol a las {m:%H:%M}?", frase, **comun,
                           advertencia=SIN_SOMBRA if numeros["sol"] != "noche" else "", extra={"sol": numeros}))
        if tapa and tapa["tapa"] not in ("edificio", "relieve"):
            salida.append(Dato(f"sol.obstaculos_{h:02d}", "entorno", f"¿Algo le tapa el sol a las {m:%H:%M}?",
                               obstaculos.frase(tapa), **aprox, extra={"obstaculos": tapa}))
        if numeros.get("uv") is not None and numeros["sol"] not in ("noche", "sin_pronostico"):
            salida.append(Dato(f"sol.detalle_{h:02d}", "entorno", f"A las {m:%H:%M}",
                               f"A las {m:%H:%M} se esperan {_num(numeros['temperatura'])} °C, {_uv(numeros['uv'])} y "
                               f"{_num(numeros['lluvia_pct'] or 0)} % de probabilidad de lluvia.", **comun))
    m = _momento(horas[-1], pedido.dia, ahora)
    dia = m.date().isoformat()
    if dia in p["daily"]["time"]:
        j = p["daily"]["time"].index(dia)
        horas_sol = (p["daily"]["sunshine_duration"][j] or 0) / 3600
        salida.append(Dato("sol.dia", "entorno", "Horas de sol ese día",
                           f"{_cuando(m, ahora).capitalize()} el sol sale a las {p['daily']['sunrise'][j][11:16]} y se pone a "
                           f"las {p['daily']['sunset'][j][11:16]}; se pronostican {_num(horas_sol, 1)} horas de sol.",
                           **comun))
        try:  # y en ese punto, descontando a los vecinos y el relieve
            vecinos = vecinos if vecinos is not None else obstaculos.vecinos(lugar.lat, lugar.lon)
            d = obstaculos.del_dia(lugar.lat, lugar.lon, m.date(), p["daily"]["sunrise"][j][11:16],
                                   p["daily"]["sunset"][j][11:16], vecinos)
        except Exception:  # noqa: BLE001
            d = None
        if d and d["desde"]:
            quita = (f"los edificios vecinos le quitan unas {_num(d['horas_edificios'], 1)} horas"
                     if d["horas_edificios"] else "los edificios vecinos con altura conocida no le quitan sol")
            salida.append(Dato("sol.directo_dia", "entorno", "Sol directo en ese punto",
                               f"≈ Con cielo despejado, ese punto puede recibir sol directo unas {_num(d['horas_directo'], 1)} "
                               f"horas ese día, entre las {d['desde']} y las {d['hasta']}: {quita}, y el relieve y el sol "
                               f"bajo del amanecer y el atardecer, unas {_num(d['horas_relieve'], 1)}.",
                               **aprox, advertencia=SIN_SOMBRA, extra={"dia": d}))
    return salida


def respuesta(datos_ficha: list[Dato], pedido: Pedido) -> dict[str, Any] | None:
    """La respuesta de la etapa 4, armada con los datos del sol (cada punto cita el suyo). None si no hay."""
    propios = [d for d in datos_ficha if d.clave.startswith("sol.")]
    principales = [d for d in propios if d.clave.startswith("sol.hora_")]
    if not principales:
        return None

    def punto(d: Dato) -> dict[str, Any]:
        return {"texto": d.valor, "citas": [{"fuente_id": "ficha:sol", "articulo": d.etiqueta, "titulo": d.fuente,
                                             "texto_citado": d.valor, "url": d.url, "oficial": False, "fecha": d.fecha,
                                             "advertencias": [d.advertencia] if d.advertencia else []}]}

    titular = principales[0].valor
    if len(principales) > 1:  # «12 am»: la medianoche y, por si acaso, el mediodía
        titular = f"{principales[0].valor.split('.')[0]}. Si quisiste decir el mediodía: {principales[1].valor}"
    return {"disponible": True, "respuesta": titular, "puntos": [punto(d) for d in propios],
            "no_sabemos": [NO_SABEMOS], "siguiente_paso": {"accion": "", "destinatario": "", "borrador": ""},
            "advertencias": [pedido.supuesto] if pedido.supuesto else [], "citas_descartadas": 0, "reintento": False,
            "modelo": "sin IA: pronóstico y cálculo"}
