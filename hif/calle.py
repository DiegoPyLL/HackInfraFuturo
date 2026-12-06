"""Capa Calle de «Lo que viene» (issue #38): reportes de vecinos por voz, en el mapa, junto al proyecto más cercano.

    audio ─(ElevenLabs STT)→ texto ─(se descarta el audio)
    texto ─(reglas por lente)→ tema + gravedad ─(ocultar_datos)→ texto anonimizado
    GPS | dirección (Nominatim) | proyecto elegido → lat/lon → proyecto más cercano (≤ RADIO_M)
                                                  → se guarda solo lat/lon redondeadas (~100 m en ciudad,
                                                    ~500 m en industria y mar)

Tres lentes con sus temas: ciudad (ruido, faena, vereda cerrada, falta de agua), industria (polvo, olor,
camiones) y mar (mortandad, basura de centros de cultivo, olor, marea roja). Los temas de obra pública
(faena, vereda cerrada) viven dentro de ciudad.

Privacidad (Ley 21.719): **nunca se guarda el audio** (se transcribe y se descarta), **nunca se guarda la
dirección** (solo lat/lon redondeadas: ~100 m en ciudad, ~500 m en industria y mar), la caché de geocodificación
vive solo en memoria, el texto se guarda sin RUT, correos, teléfonos ni nombres de personas (`hif.privacidad`) y
los reportes se borran solos a los `RETENCION_DIAS` (los de demostración no vencen). Ver `docs/PRIVACIDAD.md`.

La clasificación es por palabras clave, no con IA: gratis, instantánea, no inventa y muestra por qué
clasificó así (`motivo`). Los proyectos salen de `hif.zona.herramientas.buscar_proyectos` (motor del #33, precargas
de `data/lentes/`); solo se asocian los que tienen ubicación precisa (✔). Los reportes se ven en el mapa común como
una capa más (`capa_reportes`), con el mismo formato que las capas del motor.
Un reporte de vecino **no está verificado**: la herramienta `reportes_vecinos` lo dice siempre.
"""

from __future__ import annotations

import json
import re
import threading
import unicodedata
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any, Literal

from hif.config import ROOT
from hif.privacidad import ocultar_datos, ocultar_nombres
from hif.zona.recolectar import distancia_m

Lente = Literal["ciudad", "industria", "mar"]
LENTES: tuple[Lente, ...] = ("ciudad", "industria", "mar")

REPORTES = ROOT / "data" / "processed" / "reportes_vecinos.jsonl"
RADIO_M = 1000       # más lejos que esto, el reporte queda en el mapa pero sin proyecto asociado
DECIMALES = 3        # 0,001° ≈ 111 m de latitud (≈ 93 m de longitud en Santiago)
PASO_RURAL = 0.005   # fuera de la ciudad, ~500 m: con pocas casas, 100 m puede identificar una (issue #100)
RETENCION_DIAS = 90  # los reportes se borran solos después de este plazo (Ley 21.719, issue #100)
RADIO_ZONA_M = 25_000  # como hif.zona.lentes.RADIO_PRECARGA_M: el territorio precargado que le corresponde a un punto
MAX_TEXTO = 4000
AVISO = "Reportes de vecinos: no están verificados. Muestran lo que la gente cuenta, no un hecho comprobado."

# ---------- clasificación ----------

# lente → tema → (etiqueta, palabras clave). Se comparan sin tildes ni mayúsculas, al inicio de palabra.
TEMAS: dict[str, dict[str, tuple[str, tuple[str, ...]]]] = {
    "ciudad": {
        "ruido": ("Ruido", (
            "ruido", "bulla", "martill", "vibracion", "de noche", "madrugada", "taladr", "golpes",
        )),
        "faena": ("Faena de la obra", (
            "faena", "sin trabajadores", "no hay trabajadores", "nadie trabajando", "paralizad", "detenid",
            "abandonad", "obra parada", "no avanza", "no ha avanzado", "sin avance", "atrasad",
        )),
        "vereda_cerrada": ("Vereda o calle cerrada", (
            "vereda", "cerraron la calle", "calle cerrada", "cortaron la calle", "no se puede pasar",
            "no puedo pasar", "desvio", "bloquead", "taparon la entrada",
        )),
        "falta_agua": ("Falta de agua", (
            "sin agua", "falta de agua", "no hay agua", "no tenemos agua", "corte de agua", "cortaron el agua",
            "poca presion", "baja presion", "presion del agua",
        )),
    },
    "industria": {
        "polvo": ("Polvo", (
            "polvo", "polvillo", "material particulado", "hollin", "ceniza", "carbon", "tierra",
        )),
        "olor": ("Olor", ("olor", "hediond", "pestilen", "huele", "azufre", "gas ")),
        "camiones": ("Camiones", (
            "camion", "transito pesado", "trafico pesado", "tolva", "rampla", "maquinaria pesada",
        )),
    },
    "mar": {
        "mortandad": ("Mortandad", (
            "mortandad", "muert", "varad", "flotando", "aparecieron peces", "aparecieron salmones",
        )),
        "basura_cultivo": ("Basura de centros de cultivo", (
            "basura", "plumavit", "boya", "cabos", "redes", "jaula", "flotador", "desecho", "ensucia",
        )),
        "olor": ("Olor", ("olor", "hediond", "pestilen", "huele", "podrid")),
        "marea_roja": ("Marea roja", (
            "marea roja", "floracion", "algas", "veda", "toxina", "vpm", "mariscos", "agua roja", "agua cafe",
        )),
    },
}
SIN_TEMA = ("otro", "Otro")

# Sube la gravedad a «alta»: daño a personas o un evento masivo.
ALTA = ("accidente", "herid", "intoxic", "vomit", "hospital", "urgencia", "enferm", "ninos", "adulto mayor",
        "peligro", "miles", "masiv", "toneladas")
# Sube la gravedad a «media»: el problema dura o se repite.
MEDIA = ("semana", "meses", "mes ", "todos los dias", "cada dia", "hace tiempo", "otra vez", "de nuevo",
         "no puedo", "no se puede", "de noche", "madrugada")
# Temas que de por sí son al menos «media».
BASE_MEDIA = {"faena", "vereda_cerrada", "falta_agua", "mortandad", "marea_roja"}
# Temas graves: si quedan empatados o a una palabra clave del primero, ganan ellos.
# «salmones muertos y huele a podrido» es mortandad (con olor como tema secundario), no olor.
GRAVES = ("mortandad", "marea_roja", "falta_agua")
# En una mortandad, la cantidad la vuelve masiva: gravedad alta.
ALTA_EN_MORTANDAD = ("muchos", "muchas", "cientos", "montones", "harto", "hartos", "lleno", "llena")
GRAVEDADES = ("baja", "media", "alta")


def normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " " + re.sub(r"[^a-z0-9]+", " ", sin_tildes.lower()).strip() + " "


def _hallar(t: str, claves: tuple[str, ...]) -> list[str]:
    # " clave" al inicio de palabra: «herid» calza con «herido», pero «mes » no calza con «mesa».
    return [c for c in claves if f" {c}" in t]


def detectar_lente(texto: str) -> Lente:
    """La lente con más palabras clave en el texto; ciudad si empatan o no hay ninguna."""
    t = normalizar(texto)
    puntos = {lente: sum(len(_hallar(t, c)) for _, c in TEMAS[lente].values()) for lente in LENTES}
    mejor = max(LENTES, key=lambda le: (puntos[le], le == "ciudad"))
    return mejor if puntos[mejor] else "ciudad"


def clasificar(texto: str, lente: Lente) -> dict[str, Any]:
    """Tema (el con más palabras clave dentro de la lente), temas secundarios y gravedad, con el porqué."""
    t = normalizar(texto)
    temas = TEMAS[lente]
    puntajes = {tema: _hallar(t, claves) for tema, (_, claves) in temas.items()}
    hallados = sorted((k for k, v in puntajes.items() if v), key=lambda k: -len(puntajes[k]))
    if hallados:
        maximo = len(puntajes[hallados[0]])
        grave = next((g for g in GRAVES if g in hallados and len(puntajes[g]) >= maximo - 1), None)
        if grave:
            hallados.remove(grave)
            hallados.insert(0, grave)
    tema = hallados[0] if hallados else SIN_TEMA[0]
    alta, media = _hallar(t, ALTA), _hallar(t, MEDIA)
    if tema == "mortandad":
        alta += _hallar(t, ALTA_EN_MORTANDAD)
    if alta:
        gravedad, motivo_g = "alta", alta
    elif media or tema in BASE_MEDIA:
        gravedad, motivo_g = "media", media
    else:
        gravedad, motivo_g = "baja", []
    return {
        "lente": lente,
        "tema": tema,
        "tema_etiqueta": temas[tema][0] if tema in temas else SIN_TEMA[1],
        "otros_temas": hallados[1:],
        "gravedad": gravedad,
        "motivo": sorted({c.strip() for c in puntajes.get(tema, []) + motivo_g}),
    }


# ---------- geocodificación (Nominatim de hif.services; caché solo en memoria) ----------

_geo_lock = threading.Lock()
_geo_cache: dict[str, dict[str, float] | None] = {}


def geocodificar(direccion: str) -> dict[str, float] | None:
    """`{lat, lon}` de una dirección en Chile, o None. La caché vive en memoria: nunca se escribe a disco.

    Usa `hif.services.nominatim`, que respeta el límite de 1 consulta por segundo junto con el buscador del mapa.
    """
    clave = normalizar(direccion).strip()
    if not clave:
        return None
    with _geo_lock:
        if clave in _geo_cache:
            return _geo_cache[clave]
    from hif.services import nominatim

    lugares = nominatim.geocodificar(direccion, limite=1)
    hallado = {"lat": lugares[0].lat, "lon": lugares[0].lon} if lugares else None
    with _geo_lock:
        _geo_cache[clave] = hallado
    return hallado


# ---------- transcripción ----------

def transcribir_elevenlabs(audio: bytes, nombre_archivo: str) -> str:
    from hif.services import elevenlabs

    return str(elevenlabs.stt(audio, filename=nombre_archivo).get("text", "")).strip()


# ---------- proyectos (motor del #33) ----------

def _precargas() -> list[dict[str, Any]]:
    from hif.zona import lentes
    return [p for p in lentes.precargas().values() if p.get("centroide")]


def _del_motor(precarga: dict[str, Any], lat: float, lon: float, radio_m: float | None) -> list[dict[str, Any]]:
    """Proyectos del motor con ubicación precisa (✔), con la lente de su precarga y la distancia al punto."""
    from hif.zona import herramientas

    r = herramientas.buscar_proyectos(precarga["lente"], lat, lon, int(radio_m or 0), comuna=precarga["comuna"],
                                      permisos=[], max_lista=1_000_000)  # permisos=[]: sin consulta en vivo al INE
    salida = []
    for p in r["proyectos"]:
        if p.get("certeza") == "✔" and p.get("lat") is not None and p.get("lon") is not None and p.get("nombre"):
            salida.append({**p, "lente": precarga["lente"], "comuna": precarga["comuna"],
                           "estado_texto": herramientas.ESTADOS.get(p.get("estado"), p.get("estado") or ""),
                           "distancia_m": round(distancia_m(lat, lon, p["lat"], p["lon"]))})
    return salida


def proyectos_cercanos(lat: float, lon: float, radio_m: float | None = RADIO_M,
                       lente: Lente | None = None) -> list[dict[str, Any]]:
    """Proyectos ✔ de la precarga más cercana al punto (a menos de 25 km), del más cercano al más lejano."""
    from hif.zona import lentes

    pc = lentes.precarga_para(lat=lat, lon=lon)
    if not pc or (lente is not None and pc["lente"] != lente):
        return []
    return sorted(_del_motor(pc, lat, lon, radio_m), key=lambda p: p["distancia_m"])


def proyecto_por_id(id_proyecto: str) -> dict[str, Any] | None:
    for pc in _precargas():
        for p in _del_motor(pc, *pc["centroide"], None):
            if p["id"] == str(id_proyecto):
                return p
    return None


# ---------- reportes ----------

class ReporteInvalido(ValueError):
    """El reporte no trae lo mínimo (texto o audio, y una ubicación)."""


_escritura = threading.Lock()


def _ref(p: dict[str, Any], lat: float, lon: float, rural: bool = False) -> dict[str, Any]:
    d = distancia_m(lat, lon, p["lat"], p["lon"])
    paso = 500 if rural else 100  # con la misma precisión que la ubicación: si no, la distancia la delata
    return {"id": p["id"], "nombre": p["nombre"], "lente": p["lente"],
            "distancia_m": int(round(d / paso) * paso), "ejemplo": bool(p.get("ejemplo"))}


def procesar_reporte(
    *,
    audio: bytes | None = None,
    nombre_archivo: str = "audio.webm",
    texto: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    direccion: str | None = None,
    id_proyecto: str | None = None,
    lente: Lente | None = None,
    cercanos: Callable[..., list[dict[str, Any]]] = proyectos_cercanos,
    por_id: Callable[[str], dict[str, Any] | None] = proyecto_por_id,
    transcribir: Callable[[bytes, str], str] = transcribir_elevenlabs,
    geocodificador: Callable[[str], dict[str, float] | None] = geocodificar,
    guardar: bool = True,
    ejemplo: bool = False,
) -> dict[str, Any]:
    """Arma (y guarda) un reporte. Si viene `texto`, no se transcribe (sirve para la demo sin llaves).

    Ubicación, en orden de preferencia: lat/lon (GPS) → dirección → el proyecto elegido.
    Lente: la indicada → la del proyecto asociado → la que sugieren las palabras del texto.
    El audio y la dirección se usan y se descartan: no salen de esta función.
    """
    if lente is not None and lente not in LENTES:
        raise ReporteInvalido("La lente debe ser ciudad, industria o mar.")
    texto = (texto or "").strip()
    if not texto:
        if not audio:
            raise ReporteInvalido("Graba un audio o escribe lo que pasa.")
        texto = transcribir(audio, nombre_archivo)
        if not texto:
            raise ReporteInvalido("No se entendió el audio. Intenta grabarlo de nuevo, más cerca del micrófono.")
    del audio  # se transcribe y se descarta: nunca se guarda
    texto = texto[:MAX_TEXTO]

    elegido = None
    if id_proyecto:
        elegido = por_id(str(id_proyecto))
        if elegido is None:
            raise ReporteInvalido("No encontramos ese proyecto.")
    fuente = None
    if lat is not None and lon is not None:
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ReporteInvalido("La ubicación no es válida.")
        fuente = "gps"
    elif direccion and direccion.strip():
        g = geocodificador(direccion.strip())
        if g:
            lat, lon, fuente = g["lat"], g["lon"], "direccion"
        elif elegido is None:
            raise ReporteInvalido("No encontramos esa dirección. Prueba con calle, número y comuna.")
    if fuente is None:
        if elegido is None:
            raise ReporteInvalido("Indica dónde es: usa tu ubicación, escribe una dirección o elige el proyecto.")
        lat, lon, fuente = elegido["lat"], elegido["lon"], "proyecto"
    del direccion  # solo sirvió para ubicar: nunca se guarda

    if elegido is None:
        cerca = cercanos(lat, lon, RADIO_M, lente)
        elegido = cerca[0] if cerca else None
    lente_final: Lente = lente or (elegido["lente"] if elegido else detectar_lente(texto))
    rural = es_rural(lat, lon, lente_final)
    proyecto = _ref(elegido, lat, lon, rural) if elegido else None

    reporte = {
        "id": uuid.uuid4().hex[:12],
        "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **clasificar(texto, lente_final),  # se clasifica con el texto original…
        "texto": ocultar_nombres(ocultar_datos(texto)),  # …y se guarda sin RUT, correos, teléfonos ni nombres
        **dict(zip(("lat", "lon"), redondear(lat, lon, rural))),
        "precision_m": 500 if rural else 100,
        "ubicacion": fuente,
        "proyecto": proyecto,
        "verificado": False,
        "ejemplo": ejemplo,
    }
    if guardar:
        purgar_vencidos()  # cada vez que se guarda uno nuevo, se borran los vencidos
        with _escritura:
            REPORTES.parent.mkdir(parents=True, exist_ok=True)
            with REPORTES.open("a", encoding="utf-8") as f:
                f.write(json.dumps(reporte, ensure_ascii=False) + "\n")
    return reporte


def _zona_rural(lat: float, lon: float, zonas: list[tuple[float, float, str]]) -> bool:
    cerca = [(distancia_m(lat, lon, la, lo), lente) for la, lo, lente in zonas]
    cerca = [x for x in cerca if x[0] <= RADIO_ZONA_M]
    return bool(cerca) and min(cerca)[1] != "ciudad"


def _zonas() -> list[tuple[float, float, str]]:
    """Centro y lente de cada territorio precargado (`data/lentes/`): Calbuco es mar aunque el reporte diga ciudad."""
    try:
        from hif.zona import lentes
        return [(*p["centroide"][:2], p["lente"]) for p in lentes.precargas().values() if p.get("centroide")]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def es_rural(lat: float, lon: float, lente: str | None, zonas: list[tuple[float, float, str]] | None = None) -> bool:
    """Industria o mar, por la lente del reporte o por el territorio precargado más cercano (a menos de 25 km)."""
    return lente != "ciudad" or _zona_rural(lat, lon, _zonas() if zonas is None else zonas)


def redondear(lat: float, lon: float, rural: bool) -> tuple[float, float]:
    """Ubicación aproximada: ~100 m en la ciudad y ~500 m en industria y mar, donde hay menos casas."""
    if not rural:
        return round(lat, DECIMALES), round(lon, DECIMALES)
    return round(round(lat / PASO_RURAL) * PASO_RURAL, 4), round(round(lon / PASO_RURAL) * PASO_RURAL, 4)


def _fecha(valor: Any) -> datetime | None:
    try:
        fecha = datetime.fromisoformat(str(valor))
    except ValueError:
        return None
    return fecha if fecha.tzinfo else fecha.replace(tzinfo=timezone.utc)  # sin zona horaria: se toma como UTC


def vencido(reporte: Any, hoy: datetime | None = None) -> bool:
    """Un reporte de demostración no vence; uno real, a los RETENCION_DIAS. Sin fecha legible, no se conserva."""
    if not isinstance(reporte, dict):
        return True
    if reporte.get("ejemplo") is True:
        return False
    fecha = _fecha(reporte.get("fecha"))
    return fecha is None or ((hoy or datetime.now(timezone.utc)) - fecha).days > RETENCION_DIAS


def purgar_vencidos(hoy: datetime | None = None) -> int:
    """Borra del archivo los reportes vencidos y las líneas ilegibles. Devuelve cuántas líneas borró.

    Corre cada vez que se guarda o se lista un reporte. Escribe en un archivo temporal y lo reemplaza de una vez,
    así un corte a mitad de camino no deja el archivo a medias.
    """
    with _escritura:
        try:
            lineas = REPORTES.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return 0
        quedan = []
        for linea in lineas:
            try:
                if not vencido(json.loads(linea), hoy):
                    quedan.append(linea)
            except ValueError:
                continue
        if len(quedan) != len(lineas):
            temporal = REPORTES.with_name(REPORTES.name + ".tmp")
            temporal.write_text("".join(linea + "\n" for linea in quedan), encoding="utf-8")
            temporal.replace(REPORTES)
    return len(lineas) - len(quedan)


def listar_reportes() -> list[dict[str, Any]]:
    """Todos los reportes guardados, del más nuevo al más antiguo. Ignora líneas corruptas."""
    purgar_vencidos()
    if not REPORTES.exists():
        return []
    salida, zonas = [], _zonas()
    for linea in REPORTES.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(linea)
            # Se vuelve a redondear al leer: los reportes guardados antes del #100 tienen ~100 m también en el campo.
            rural = es_rural(r["lat"], r["lon"], r.get("lente"), zonas)
            r["lat"], r["lon"] = redondear(r["lat"], r["lon"], rural)
            r["precision_m"] = 500 if rural else 100
        except (ValueError, TypeError, KeyError):
            continue
        salida.append(r)
    return sorted(salida, key=lambda r: str(r.get("fecha", "")), reverse=True)


def reportes_vecinos(lat: float | None = None, lon: float | None = None, radio_m: float = RADIO_M,
                     lente: Lente | None = None, id_proyecto: str | None = None) -> dict[str, Any]:
    """Herramienta `reportes_vecinos`: reportes cerca de un punto o de un proyecto, con su resumen.

    Filtros (todos opcionales y combinables): un punto y un radio, una lente, un proyecto.
    """
    rs = listar_reportes()
    if lente:
        rs = [r for r in rs if r.get("lente") == lente]
    if id_proyecto:
        rs = [r for r in rs if (r.get("proyecto") or {}).get("id") == str(id_proyecto)]
    if lat is not None and lon is not None:
        rs = [r for r in rs if distancia_m(lat, lon, r["lat"], r["lon"]) <= radio_m]
    por_tema: dict[str, int] = {}
    por_gravedad = {g: 0 for g in GRAVEDADES}
    for r in rs:
        por_tema[r["tema_etiqueta"]] = por_tema.get(r["tema_etiqueta"], 0) + 1
        por_gravedad[r["gravedad"]] = por_gravedad.get(r["gravedad"], 0) + 1
    return {
        "aviso": AVISO,
        "total": len(rs),
        "por_tema": dict(sorted(por_tema.items(), key=lambda kv: -kv[1])),
        "por_gravedad": por_gravedad,
        "ultimo": rs[0]["fecha"] if rs else None,
        "reportes": rs,
    }



# ---------- capa del mapa común (mismo formato que las capas de hif.zona.herramientas) ----------

FUENTE_CAPA = {"fuente": "Reportes de vecinos · capa Calle", "url": "", "responsable": "Vecinos (reporte ciudadano)"}
ESTADO_REPORTE = "Reporte ciudadano, no verificado"


def capa_reportes(rv: dict[str, Any]) -> dict[str, Any]:
    """`reportes_vecinos(...)` como capa GeoJSON del mapa: {id, titulo, tipo, fuente, …, geojson}.

    `estado` va en null porque los estados del contrato son de proyectos (aprobado, en trámite…): la marca de
    «reporte ciudadano, no verificado» va en `detalle` y `verificacion`, que el mapa muestra en el tooltip.
    """
    feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
              "properties": {"id": f"reporte:{r['id']}", "nombre": r["tema_etiqueta"], "tipo": "reporte_vecino",
                             "estado": None, "verificacion": ESTADO_REPORTE,
                             "detalle": f"{ESTADO_REPORTE} · gravedad {r['gravedad']}",
                             "gravedad": r["gravedad"], "lente": r.get("lente"), "texto": r["texto"],
                             "proyecto": (r.get("proyecto") or {}).get("id"), "fuente": FUENTE_CAPA["fuente"],
                             "fecha": (r.get("fecha") or "")[:10], "certeza": "≈", "lat": r["lat"], "lon": r["lon"]}}
             for r in rv.get("reportes") or []]
    return {"id": "reportes_vecinos", "titulo": "Reportes de vecinos (no verificados)", "tipo": "reporte_vecino",
            **FUENTE_CAPA, "fecha": (rv.get("ultimo") or "")[:10], "certeza": "aproximado", "visible": True,
            "nota": f"{rv.get('aviso') or AVISO} Ubicación aproximada (~100 m en ciudad, ~500 m fuera de ella).", "total": len(feats),
            "geojson": {"type": "FeatureCollection", "features": feats}}
