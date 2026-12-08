"""Contraloría: los dictámenes sobre permisos, planes reguladores y obras, traídos con Croma y guardados en el almacén.

    TEMAS ─ buscar() ─▶ los dictámenes de cada tema (1 crédito de Croma por página de 20 resultados)
        por cada dictamen que no esté guardado, su texto completo (1 crédito)
        texto() ─▶ almacen.guardar()   texto, versiones y búsqueda (hif/almacen.py)

Un dictamen dice cómo debe aplicar la ley un organismo público: si una Dirección de Obras podía dar un permiso, si un
plan regulador se modificó bien, si corresponde una recepción definitiva. Es la respuesta oficial a muchas de las
preguntas de «Toma acción», y Croma ya lo tiene ordenado: no hay que leer ni limpiar una página web.

Qué se guarda de cada uno: número, fecha, materia, descriptores, las normas en que se basa, si genera o aplica
jurisprudencia, su estado (un dictamen puede quedar reconsiderado: al releerlo, el almacén lo muestra como cambio),
los dictámenes que cita y los que lo modificaron después, y el texto completo.

**Personas.** No se guardan el destinatario ni las iniciales de los abogados. Del texto se quitan los nombres que
vienen tras un tratamiento («don», «doña», «señor»), que es como los escribe la Contraloría, además de RUT, correos y
teléfonos. Un nombre escrito de otra forma puede quedar: por eso el almacén no se consulta en el sitio público.
"""
from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import Any

from hif import almacen, config
from hif.privacidad import ocultar_nombres

FUENTE = "Contraloría General de la República · dictámenes, vía Croma (https://www.contraloria.cl)"
BUSCAR = "/cl/contraloria-cl/dictamenes-search/v1"
DICTAMEN = "/cl/contraloria-cl/dictamen/v1"
URL = "https://www.contraloria.cl/pdfbuscador/dictamenes/{id}/html"
POR_PAGINA = 20
# Lo que la gente pregunta en «Toma acción» y en «Tu cuadra»: permisos, planes, obras y evaluación ambiental.
TEMAS = (
    "permiso de edificación", "plan regulador comunal", "dirección de obras municipales",
    "recepción definitiva de obras", "certificado de informaciones previas", "anteproyecto de edificación",
    "postergación de permisos", "evaluación de impacto ambiental", "bien nacional de uso público área verde",
    "ley general de urbanismo y construcciones",
)
CRITERIO = {"applies": "aplica jurisprudencia", "generates": "genera jurisprudencia"}
ESTADO = {"new": "nuevo", "applied": "aplicado", "reconsidered": "reconsiderado",
          "partially_reconsidered": "reconsiderado en parte", "clarified": "aclarado", "altered": "alterado",
          "confirmed": "confirmado", "complemented": "complementado", "reactivated": "reactivado"}
_LUGAR = re.compile(r"(?:comuna|[Mm]unicipalidad|[Mm]unicipio|[Aa]lcalde(?:sa)?) de ((?:[A-ZÁÉÍÓÚÑ][\wáéíóúñü']*|del|de|la|las|los)"
                    r"(?: (?:[A-ZÁÉÍÓÚÑ][\wáéíóúñü']*|del|de|la|las|los)){0,4})")


# ---------- del dictamen al texto que se guarda ----------

@lru_cache(maxsize=1)
def _comunas() -> frozenset[str]:
    """Las comunas que la app conoce: las carpetas de `data/lentes`."""
    carpeta = config.ROOT / "data" / "lentes"
    return frozenset(c.name for c in carpeta.iterdir() if c.is_dir()) if carpeta.is_dir() else frozenset()


def comuna_de(*textos: str) -> str:
    """La primera comuna que nombran la materia o el texto («Municipalidad de La Reina» ▸ `la-reina`); '' si ninguna."""
    from hif.zona import lentes
    conocidas = _comunas()
    for texto in textos:
        for m in _LUGAR.finditer(texto or ""):
            palabras = m.group(1).split()
            for n in range(len(palabras), 0, -1):  # «La Reina y otros» ▸ prueba «La Reina y», «La Reina»…
                if (slug := lentes.slug(" ".join(palabras[:n]))) in conocidas:
                    return slug
    return ""


def _citas(relacionados: Any) -> str:
    partes = []
    for r in relacionados if isinstance(relacionados, list) else []:
        if isinstance(r, dict) and r.get("number"):
            partes.append(" ".join(x for x in (str(r.get("action") or "").strip().lower(),
                                               f"{r['number']}/{r.get('year') or ''}".rstrip("/")) if x))
    return "; ".join(partes)


def texto(d: dict[str, Any]) -> str:
    """El dictamen como se guarda: una ficha corta y, debajo, el texto completo sin nombres de personas."""
    estados = [ESTADO.get(str(e), str(e)) for e in d.get("statuses") or []]
    cuerpo = d.get("content")
    cuerpo = str(cuerpo.get("text") or "") if isinstance(cuerpo, dict) else str(cuerpo or "")
    ficha = [
        ("Fecha", d.get("issued_date")),
        ("Materia", d.get("subject")),
        ("Descriptores", "; ".join(str(x) for x in d.get("descriptors") or [])),
        ("Normas en que se basa", d.get("legal_sources")),
        ("Criterio", CRITERIO.get(str(d.get("criterion")), d.get("criterion"))),
        ("Estado", ", ".join(estados)),
        ("Sobre otros dictámenes", _citas(d.get("related")) or d.get("action_text")),
        ("Lo modificaron después", _citas(d.get("referenced_by"))),
        ("Origen", d.get("origin")),
        ("Documento original", d.get("source_document_url") or d.get("document_url")),
    ]
    lineas = [f"# Dictamen {d.get('number')}/{d.get('year')} de la Contraloría General de la República", ""]
    lineas += [f"- {nombre}: {' '.join(str(valor).split())}" for nombre, valor in ficha if valor]
    return ocultar_nombres("\n".join(lineas) + "\n\n## Texto\n\n" + cuerpo.strip()).strip()


# ---------- buscar, leer y guardar ----------

def _llamar(ruta: str, cuerpo: dict[str, Any], intentos: int = 4) -> Any:
    """Croma con reintentos ante un 429 (límite por minuto) o un corte de red."""
    from hif.services import croma
    for n in range(intentos):
        try:
            return croma.call(ruta, cuerpo)
        except Exception as e:  # noqa: BLE001
            lento = getattr(e, "status", None) in (429, 502, 503, 504) or "Timeout" in type(e).__name__
            if not lento or n == intentos - 1:
                raise
            time.sleep(5 * (n + 1))
    raise AssertionError("inalcanzable")


def traer(temas: Iterable[str] = TEMAS, *, tope: int, desde: str = "2018-01-01", paginas: int = 5, dias: int = 90,
          hilos: int = 4, llamar: Callable[[str, dict[str, Any]], Any] | None = None,
          aviso: Callable[[str], None] = print) -> dict[str, int]:
    """Busca cada tema y guarda en el almacén los dictámenes que falten. `tope`: créditos de Croma que se pueden gastar
    (1 por página de búsqueda y 1 por dictamen): al llegar ahí se detiene.

    Se puede cortar y volver a correr: un dictamen guardado en los últimos `dias` no se vuelve a pedir."""
    llamar = llamar or _llamar
    cuenta = {"busquedas": 0, "encontrados": 0, "ya_guardados": 0, "nuevos": 0, "cambios": 0, "iguales": 0,
              "fallidos": 0, "sin_texto": 0, "creditos": 0, "sin_cupo": 0}
    candado = threading.Lock()

    def pagar() -> bool:
        with candado:
            if cuenta["creditos"] >= tope:
                return False
            cuenta["creditos"] += 1
            return True

    def devolver() -> None:  # Croma no cobra una llamada que falla
        with candado:
            cuenta["creditos"] -= 1

    def pedir(f: dict[str, Any]) -> Any:
        """El dictamen por su id. Algunos ids antiguos llevan ceros delante y Croma los rechaza: ahí sirve su enlace."""
        try:
            return llamar(DICTAMEN, {"dictamen_id": f["id"]})
        except Exception as e:  # noqa: BLE001
            if "invalid_param" not in str(e) or not f.get("official_url"):
                raise
            return llamar(DICTAMEN, {"dictamen_id": f["official_url"]})

    # 1. Las búsquedas, una tras otra: dicen qué dictámenes hay (el mismo puede salir en dos temas).
    pendientes: dict[str, dict[str, Any]] = {}
    for tema in temas:
        for pagina in range(1, paginas + 1):
            if not pagar():
                break
            try:
                r = llamar(BUSCAR, {"query": tema, "from_date": desde, "page": pagina})
            except Exception as e:  # noqa: BLE001  (un tema que falla no detiene los demás)
                devolver()
                aviso(f"  falla   búsqueda «{tema}» página {pagina}: {str(e)[:160]}")
                break
            cuenta["busquedas"] += 1
            filas = [f for f in (r.get("results") or []) if isinstance(f, dict) and f.get("id")] if isinstance(r, dict) else []
            for f in filas:
                if f["id"] not in pendientes:
                    cuenta["encontrados"] += 1
                    pendientes[f["id"]] = {**f, "tema": tema}
            if pagina == 1:
                aviso(f"  «{tema}»: {r.get('total') if isinstance(r, dict) else '?'} dictámenes desde {desde}")
            if len(filas) < POR_PAGINA or pagina >= int((r or {}).get("total_pages") or 0):
                break

    # 2. El texto de los que faltan, varios a la vez.
    from hif.lentes.seia_expediente import _reciente
    faltan = [f for f in pendientes.values() if not _reciente(URL.format(id=f["id"]), dias)]
    cuenta["ya_guardados"] = len(pendientes) - len(faltan)

    def uno(f: dict[str, Any]) -> None:
        if not pagar():
            with candado:
                cuenta["sin_cupo"] += 1
            return
        try:
            r = pedir(f)
        except Exception as e:  # noqa: BLE001
            devolver()
            with candado:
                cuenta["fallidos"] += 1
            aviso(f"  falla   {f['id']}: {str(e)[:160]}")
            return
        d = r.get("dictamen") if isinstance(r, dict) else None
        cuerpo = (d or {}).get("content")
        if not isinstance(d, dict) or not (cuerpo.get("text") if isinstance(cuerpo, dict) else cuerpo):
            with candado:
                cuenta["sin_texto"] += 1
            aviso(f"  vacío   {f['id']}: Croma no trajo el texto; no se guarda")
            return
        materia = " ".join(str(d.get("subject") or "").split())
        g = almacen.guardar(URL.format(id=d.get("id") or f["id"]), texto(d), fuente="contraloria",
                            entidad=f"contraloria:{d.get('id') or f['id']}",
                            comuna=comuna_de(materia, str(cuerpo.get("text") if isinstance(cuerpo, dict) else cuerpo)[:3000]),
                            titulo=f"Contraloría · dictamen {d.get('number')}/{d.get('year')} · {materia}")
        clave = {"nueva": "nuevos", "cambio": "cambios", "base": "cambios"}.get(g["estado"], "iguales")
        with candado:
            cuenta[clave] += 1
            hechos = cuenta["nuevos"] + cuenta["cambios"] + cuenta["iguales"]
        if hechos % 25 == 0:
            aviso(f"  {hechos} dictámenes guardados ({cuenta['creditos']} créditos)")

    with ThreadPoolExecutor(max_workers=max(1, hilos)) as grupo:
        list(grupo.map(uno, faltan))
    return cuenta
