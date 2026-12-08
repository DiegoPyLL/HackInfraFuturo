"""Simular un edificio en un punto: qué le cambia al barrio, con las cuentas a la vista.

    simular(lat, lon, pisos=20, viviendas=200)  → sombra el día con menos sol, gente que llega, traslados y plazas

Nada de esto es un dato oficial del proyecto: es una **simulación** (certeza ≈) con lo que la persona escribe (pisos,
viviendas y tamaño de la planta) y con cifras oficiales del lugar (manzanas del Censo 2024). Cada resultado dice de
dónde sale y qué supone. Lo que no se puede calcular con datos abiertos no se inventa: se dice.

Sombra (hif/zona/sol.py): el 21 de junio, cada 30 minutos mientras el sol está a más de 10° sobre el horizonte.
Se reparte una malla de puntos sobre el suelo; cada punto suma las horas que queda a la sombra del edificio nuevo.
Una persona «pierde sol» si vive en la parte de su manzana que queda a la sombra una hora o más ese día, suponiendo
que la gente se reparte parejo dentro de la manzana.
"""

from __future__ import annotations

import math
from datetime import date
from typing import Any

from hif.zona import cuadra, geo, sol

ALTURA_PISO_M = 2.7  # supuesto: de piso a piso en un edificio de viviendas; la persona puede escribir la altura real
PERSONAS_POR_HOGAR_PAIS = 2.8  # Censo 2024: 18.480.432 personas en 6.596.527 hogares
HORAS_MINIMAS = 1.0
CELDAS_MAXIMAS = 20_000

LIMITES = {"pisos": (1, 80), "viviendas": (0, 5000), "frente_m": (5, 300), "fondo_m": (5, 300), "altura_m": (2, 400)}


class EntradaInvalida(ValueError):
    pass


def _numero(cuerpo: dict[str, Any], clave: str, defecto: float | None) -> float | None:
    valor = cuerpo.get(clave)
    if valor in (None, ""):
        return defecto
    try:
        n = float(valor)
    except (TypeError, ValueError):
        raise EntradaInvalida(f"«{clave}» debe ser un número.") from None
    minimo, maximo = LIMITES[clave]
    if not math.isfinite(n) or not minimo <= n <= maximo:
        raise EntradaInvalida(f"«{clave}» debe estar entre {minimo} y {maximo}.")
    return n


def normalizar(cuerpo: Any) -> dict[str, Any]:
    """La entrada limpia, o `EntradaInvalida` con un mensaje para la persona."""
    if not isinstance(cuerpo, dict):
        raise EntradaInvalida("Se espera un objeto JSON con lat, lon, pisos y viviendas.")
    try:
        lat, lon, radio = cuadra.validar(cuerpo.get("lat"), cuerpo.get("lon"), cuerpo.get("radio"))
    except ValueError as exc:
        raise EntradaInvalida(str(exc)) from None
    pisos = int(_numero(cuerpo, "pisos", 20) or 20)
    altura = _numero(cuerpo, "altura_m", None)
    try:
        giro = float(cuerpo.get("giro") or 0) % 180
    except (TypeError, ValueError):
        giro = 0.0
    return {"lat": lat, "lon": lon, "radio_m": radio, "pisos": pisos,
            "altura_m": round(altura if altura is not None else pisos * ALTURA_PISO_M, 1),
            "altura_supuesta": altura is None, "viviendas": int(_numero(cuerpo, "viviendas", 200) or 0),
            "frente_m": _numero(cuerpo, "frente_m", 30.0), "fondo_m": _numero(cuerpo, "fondo_m", 30.0), "giro": giro}


_miles = cuadra._miles


def _frase(clave: str, texto: str, *, certeza: str = "aproximado", como: str = "", fuente: str = "", url: str = "") -> dict[str, str]:
    return {"clave": clave, "texto": texto, "certeza": certeza, "como": como, "fuente": fuente, "url": url}


# ---------- sombra ----------

def sombra(e: dict[str, Any], manzanas: list[dict[str, Any]], anio: int | None = None) -> dict[str, Any]:
    """La sombra del edificio el día con menos sol: un polígono por cada media hora y a cuánta gente le quita sol."""
    lat, lon = e["lat"], e["lon"]
    dia = sol.solsticio_invierno(anio or date.today().year)
    plano = geo.Plano(lat, lon)
    planta = geo.rectangulo(e["frente_m"], e["fondo_m"], e["giro"])
    pasos = []
    for h in sol.horas(lat, lon, dia):
        poligono = sol.sombra(planta, e["altura_m"], float(h["elevacion"]), float(h["azimut"]))
        pasos.append({**h, "largo_m": round(sol.largo_sombra(e["altura_m"], float(h["elevacion"]))),
                      "metros": poligono, "caja": geo.caja(poligono)})
    if not pasos:
        return {"certeza": "sin_dato", "fecha": dia.isoformat(), "pasos": [], "personas": None, "area_m2": 0,
                "manzanas": {}, "motivo": "Ese día el sol no sube más de 10° en este lugar."}
    oeste, sur, este, norte = geo.caja(p for paso in pasos for p in paso["metros"])
    lado = max(5.0, math.sqrt((este - oeste) * (norte - sur) / CELDAS_MAXIMAS))
    hora_paso = sol.PASO_MINUTOS / 60
    horas: dict[tuple[int, int], float] = {}
    nx, ny = int((este - oeste) / lado) + 1, int((norte - sur) / lado) + 1
    for i in range(nx):
        x = oeste + (i + 0.5) * lado
        for j in range(ny):
            y = sur + (j + 0.5) * lado
            if geo.en_convexo(x, y, planta):
                continue  # debajo del edificio
            n = sum(1 for paso in pasos
                    if paso["caja"][0] <= x <= paso["caja"][2] and paso["caja"][1] <= y <= paso["caja"][3]
                    and geo.en_convexo(x, y, paso["metros"]))
            if n:
                horas[(i, j)] = n * hora_paso
    area = sum(1 for h in horas.values() if h >= HORAS_MINIMAS) * lado * lado
    personas = 0.0
    por_manzana: dict[str, dict[str, Any]] = {}
    con_gente = 0
    for m in manzanas:
        anillos = [[plano.a_metros(x, y) for x, y in a] for a in m["anillos"]]
        o, s, es, no = geo.caja(p for a in anillos for p in a)
        if es < oeste or o > este or no < sur or s > norte or not m.get("personas"):
            continue
        con_gente += 1
        total = a_la_sombra = 0
        for i in range(int((o - oeste) // lado), int((es - oeste) // lado) + 1):
            x = oeste + (i + 0.5) * lado
            for j in range(int((s - sur) // lado), int((no - sur) // lado) + 1):
                y = sur + (j + 0.5) * lado
                if sum(1 for a in anillos if geo.en_anillo(x, y, a)) % 2 == 0:
                    continue
                total += 1
                if horas.get((i, j), 0) >= HORAS_MINIMAS:
                    a_la_sombra += 1
        if total and a_la_sombra:
            parte = a_la_sombra / total
            personas += m["personas"] * parte
            por_manzana[m["id"]] = {"sombra": round(parte, 2), "pierden_sol": round(m["personas"] * parte)}
    mayor = max(pasos, key=lambda p: p["largo_m"])
    menor = min(pasos, key=lambda p: p["largo_m"])
    return {
        "certeza": "aproximado", "fecha": dia.isoformat(), "desde": pasos[0]["hora"], "hasta": pasos[-1]["hora"],
        "paso_min": sol.PASO_MINUTOS, "elevacion_minima": sol.ELEVACION_MINIMA, "malla_m": round(lado, 1),
        "area_m2": round(area), "personas": round(personas) if manzanas else None, "manzanas_con_gente": con_gente,
        "manzanas": por_manzana, "largo_mayor_m": mayor["largo_m"], "hora_mayor": mayor["hora"],
        "largo_menor_m": menor["largo_m"], "hora_menor": menor["hora"],
        "planta": [list(plano.a_grados(x, y)) for x, y in planta],
        "pasos": [{"hora": p["hora"], "elevacion": p["elevacion"], "azimut": p["azimut"], "largo_m": p["largo_m"],
                   "poligono": [[round(c, 6) for c in plano.a_grados(x, y)] for x, y in p["metros"]]} for p in pasos],
        "supuestos": ["Suelo plano y edificio de planta rectangular con techo plano.",
                      "No descuenta la sombra que ya dan los edificios que existen: es la sombra nueva como máximo.",
                      "La gente de cada manzana se reparte parejo dentro de ella.",
                      f"Se cuenta el sol de {pasos[0]['hora']} a {pasos[-1]['hora']} (a más de "
                      f"{_miles(sol.ELEVACION_MINIMA)}° sobre el horizonte), cada {sol.PASO_MINUTOS} minutos."],
        "fuente": "Posición del sol: fórmulas de la NOAA", "url": sol.URL_NOAA}


# ---------- la simulación completa ----------

def simular(cuerpo: Any, *, anio: int | None = None) -> dict[str, Any]:
    """`cuerpo`: lo que mandó la persona, o la entrada que ya pasó por `normalizar` (no se normaliza dos veces)."""
    ya = isinstance(cuerpo, dict) and "radio_m" in cuerpo and "altura_supuesta" in cuerpo
    e = cuerpo if ya else normalizar(cuerpo)
    lat, lon, radio = e["lat"], e["lon"], e["radio_m"]
    alcance = sol.largo_sombra(e["altura_m"], sol.ELEVACION_MINIMA) + math.hypot(e["frente_m"], e["fondo_m"])
    radio_manzanas = int(min(cuadra.RADIO_MAXIMO + 500, max(radio, alcance + 150)))
    try:
        todas = cuadra.manzanas(lat, lon, radio_manzanas)
        motivo = ""
    except cuadra.SinServicio as exc:
        todas, motivo = [], str(exc)
    cerca = [m for m in todas if cuadra.distancia_m(lat, lon, m["centro"][1], m["centro"][0]) <= radio]
    t = cuadra.sumar(cerca)
    hay_censo = bool(todas) and t["personas"] > 0
    s = sombra(e, todas, anio)
    frases: list[dict[str, str]] = []
    censo = cuadra.INE

    # --- sombra ---
    if s["pasos"]:
        alto = _miles(e["altura_m"], 0 if float(e["altura_m"]).is_integer() else 1)
        base = (f"El 21 de junio, el día con menos sol, un edificio de {alto} m da una sombra de "
                f"{_miles(s['largo_menor_m'])} m a las {s['hora_menor']} y de {_miles(s['largo_mayor_m'])} m a las {s['hora_mayor']}.")
        frases.append(_frase("sombra.largo", base, como="altura ÷ tangente de la elevación del sol", fuente=s["fuente"], url=s["url"]))
        if s["personas"] is None:
            frases.append(_frase("sombra.personas", "No pudimos contar a cuánta gente le quita sol: el servicio de manzanas "
                                 "del Censo 2024 no respondió.", certeza="sin_dato", fuente=censo["fuente"], url=censo["url"]))
        else:
            frases.append(_frase(
                "sombra.personas",
                f"Unas {_miles(s['personas'])} personas viven donde esa sombra dura una hora o más ese día "
                f"({_miles(s['area_m2'])} m² de suelo)." if s["personas"] else
                f"Esa sombra dura una hora o más sobre {_miles(s['area_m2'])} m² de suelo, donde el Censo 2024 no registra viviendas.",
                como="personas de cada manzana × la parte de la manzana que queda a la sombra 1 hora o más",
                fuente=f"{censo['fuente']} · {s['fuente']}", url=censo["url"]))

    # --- gente que llega ---
    por_hogar = t["personas"] / t["hogares"] if hay_censo and t["hogares"] else None
    nuevas = None
    if e["viviendas"]:
        tasa = por_hogar or PERSONAS_POR_HOGAR_PAIS
        nuevas = round(e["viviendas"] * tasa)
        origen = (f"{_miles(tasa, 1)} personas por hogar, el promedio de las manzanas a menos de {cuadra._distancia(radio)}"
                  if por_hogar else f"{_miles(tasa, 1)} personas por hogar, el promedio del país (aquí no hay manzanas con dato)")
        texto = f"{_miles(e['viviendas'])} viviendas traerían unas {_miles(nuevas)} personas."
        if hay_censo:
            texto += (f" Hoy viven {_miles(t['personas'])} a menos de {cuadra._distancia(radio)}: serían "
                      f"{_miles(100 * nuevas / t['personas'])} % más.")
        frases.append(_frase("gente", texto, como=f"viviendas × {origen}; supone que todas se ocupan",
                             fuente=censo["fuente"], url=censo["url"]))
        if hay_censo:
            escolares = t["escolares_6_13"] + t["escolares_14_17"]
            partes = [(round(nuevas * t["ninos_0_5"] / t["personas"]), "niños de 0 a 5 años"),
                      (round(nuevas * escolares / t["personas"]), "en edad escolar (6 a 17)"),
                      (round(nuevas * t["mayores_60"] / t["personas"]), "personas de 60 años o más")]
            frases.append(_frase("edades", "Si se parecen a quienes ya viven aquí, entre ellas habría unos "
                                 + ", ".join(f"{_miles(n)} {que}" for n, que in partes) + ".",
                                 como="personas nuevas × la proporción de cada edad en las manzanas del radio",
                                 fuente=censo["fuente"], url=censo["url"]))
            viajan = sum(t[k] for k, _ in cuadra.TRASLADOS)
            if viajan and t["ocupados"]:
                trabajan = nuevas * t["ocupados"] / t["personas"]
                modos = [(round(trabajan * t[k] / viajan), nombre) for k, nombre in cuadra.TRASLADOS if t[k]]
                modos.sort(key=lambda x: -x[0])
                frases.append(_frase(
                    "traslados", f"Unas {_miles(trabajan)} trabajarían. Si se mueven como sus vecinos: "
                    + ", ".join(f"{_miles(n)} en {nombre}" if nombre not in ("a pie",) else f"{_miles(n)} {nombre}"
                                for n, nombre in modos if n) + ".",
                    como="personas nuevas × proporción de ocupados × cómo van a trabajar los ocupados del radio",
                    fuente=censo["fuente"], url=censo["url"]))

    # --- plazas ---
    entorno = cuadra.servicios(lat, lon, radio, cuadra._precargas(cuadra.comunas_cerca(lat, lon, radio + 2000)),
                               t["personas"] if hay_censo else None)
    verde = entorno["verde_m2"]
    if verde is not None and hay_censo and nuevas:
        antes, despues = verde / t["personas"], verde / (t["personas"] + nuevas)
        frases.append(_frase("plazas", f"Las plazas y parques a menos de {cuadra._distancia(radio)} pasarían de "
                             f"{_miles(antes, 1)} a {_miles(despues, 1)} m² por persona.",
                             como="m² de plazas y parques ÷ personas que viven en el radio, antes y después",
                             fuente=f"OpenStreetMap · {censo['fuente']}"))
    from hif.zona import capacidad, norma
    no_sabemos: list[str] = []

    # --- consultorio: cuánta gente tiene inscrita el que atiende este punto ---
    _, territorio_salud = capacidad.dato_consultorio(lat, lon)
    aps = next((d for d in entorno["datos"] if d["clave"] == "salud.aps" and d["certeza"] != "sin_dato"), None)
    if territorio_salud and nuevas:
        frases.append(_frase(
            "salud", f"Este punto es territorio del {territorio_salud['nombre']}, que tiene "
            f"{_miles(territorio_salud['inscritos'])} personas inscritas. Si las {_miles(nuevas)} nuevas se inscribieran "
            f"ahí, serían {_miles(100 * nuevas / territorio_salud['inscritos'], 1).removesuffix(',0')} % más.",
            como="personas nuevas ÷ personas inscritas en el consultorio; supone que todas se inscriben ahí",
            fuente=capacidad.MINSAL["fuente"], url=capacidad.MINSAL["url"]))
    elif aps and nuevas:
        frases.append(_frase("salud", f"El consultorio más cercano ({aps['detalle'].split(' · ')[0]}) queda {aps['valor']}.",
                             certeza="oficial", como="distancia en línea recta", fuente=aps["fuente"], url=aps["url"]))
    if nuevas:
        no_sabemos.append("Cuántas personas más puede atender el consultorio: se publica cuántas tiene inscritas, no su "
                          "capacidad.")

    # --- colegios: vacantes ofrecidas cerca, frente a los escolares que llegarían ---
    _, oferta = capacidad.dato_colegios(lat, lon)
    if oferta and nuevas and hay_censo:
        llegan = round(nuevas * (t["escolares_6_13"] + t["escolares_14_17"]) / t["personas"])
        if oferta["total"]:
            frases.append(_frase(
                "colegios", f"Llegarían unos {_miles(llegan)} en edad escolar. Los {_miles(oferta['total'])} colegios con "
                f"aporte del Estado a menos de {cuadra._distancia(oferta['radio_m'])} ofrecieron "
                f"{_miles(oferta['vac_basica'] + oferta['vac_media'])} vacantes de básica y media para la admisión "
                f"{oferta['admision']}.",
                como="vacantes de 1° básico a 4° medio de la etapa regular, sumadas por colegio; no son los cupos que quedan hoy",
                fuente=oferta["fuente"]["fuente"], url=oferta["fuente"]["url"]))
        else:
            frases.append(_frase(
                "colegios", f"Llegarían unos {_miles(llegan)} en edad escolar y no hay colegios con aporte del Estado a "
                f"menos de {cuadra._distancia(oferta['radio_m'])}.", como="colegios del Sistema de Admisión Escolar en el radio",
                fuente=oferta["fuente"]["fuente"], url=oferta["fuente"]["url"]))

    # --- la altura que permite el plan, donde el MINVU la publica ---
    try:
        regla = norma.norma(lat, lon, 0)
    except cuadra.SinServicio:
        regla = None
        no_sabemos.append("La altura que permite el plan regulador: GeoIDE (MINVU) no respondió ahora.")
    if regla:
        zona = regla.get("zona") or {}
        tope = zona.get("altura_max_m")
        if tope:
            alto_txt = _miles(e["altura_m"], 0 if float(e["altura_m"]).is_integer() else 1)
            tope_txt = _miles(tope, 0 if float(tope).is_integer() else 1)
            diferencia = e["altura_m"] - tope
            frases.append(_frase(
                "norma", (f"El plan regulador permite hasta {tope_txt} m en esta zona ({zona.get('codigo')}). El edificio "
                          f"simulado mide {alto_txt} m: " + (f"la supera por {_miles(diferencia, 1).removesuffix(',0')} m."
                                                             if diferencia > 0 else "queda dentro de esa altura.")),
                como="altura del edificio simulado − altura máxima de la zona; la zona puede tener excepciones",
                fuente=regla["datos"][0]["fuente"], url=regla["datos"][0]["url"]))
        else:
            no_sabemos.append(regla["datos"][0]["detalle"] + " Se confirma con el Certificado de Informaciones Previas.")

    extra = {mid: v for mid, v in s["manzanas"].items()}
    return {
        "entrada": e, "certeza": "aproximado", "frases": frases,
        "sombra": {k: v for k, v in s.items() if k != "manzanas"},
        "gente": {"hoy": t["personas"] if hay_censo else None, "nuevas": nuevas, "personas_por_hogar": por_hogar,
                  "radio_m": radio},
        "manzanas": cuadra.capa_manzanas([m for m in todas if m["id"] in extra], extra),
        "norma": {"altura_max_m": ((regla or {}).get("zona") or {}).get("altura_max_m"),
                  "zona": ((regla or {}).get("zona") or {}).get("codigo", "")},
        "no_sabemos": [
            *no_sabemos,
            "La sombra que ya dan los edificios vecinos: la simulación no la descuenta.",
            *(["La población del lugar: el servicio de manzanas del Censo 2024 no respondió (" + motivo + ")."] if motivo else []),
        ],
        "aviso": "Simulación con lo que escribiste y con cifras del Censo 2024. No es un dato del proyecto ni reemplaza "
                 "su estudio de sombras o de impacto vial.",
    }
