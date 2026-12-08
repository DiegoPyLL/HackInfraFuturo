"""SEIA: la ficha y el expediente de cada proyecto, leídos con Firecrawl y guardados en el almacén.

    data/lentes/*/seia_proyectos.json ─ elegir() ─▶ los proyectos en trámite (o los de una comuna, o desde un año)
        por cada proyecto, dos páginas (1 crédito de Firecrawl cada una):
          · ficha        fichaPrincipal.php          qué es, dónde, cuánto invierte, su estado y cuándo cambió
          · expediente   expedientesEvaluacion.php   la lista de documentos: quién presentó qué y cuándo
        limpiar() ─▶ almacen.guardar()   texto, versiones y búsqueda (hif/almacen.py)

La precarga (hif/lentes/seia.py) trae una fila por proyecto desde el buscador. Aquí se guarda lo que esa fila no trae:
la descripción y la lista de documentos, que es lo que cambia mientras el proyecto se evalúa (un ICSARA, una adenda,
el aviso de participación ciudadana). Al volver a leer, el almacén dice qué líneas cambiaron.

Tres cuidados:

- **Las páginas se llenan solas después de abrirse** (la lista de documentos siempre; la ficha, a veces), y tardan
  distinto cada vez. No se espera un tiempo fijo: se espera a que aparezca el elemento que trae el contenido
  (`ESPERA`). Si aun así no traen lo suyo (documentos, o el estado del proyecto), se reintenta una vez con unos
  segundos más y, si siguen a medias, **no se guardan**: quedarían como versión y la lectura siguiente se vería como
  un cambio que no ocurrió.
- **La firma de la página no es contenido.** El expediente lleva un identificador y una hora de firma electrónica que
  no dependen de sus documentos: se quitan para que el texto solo cambie cuando cambia el expediente.
- **Personas.** No se guardan los datos de contacto del titular, su representante ni su consultor, ni el nombre de la
  persona encargada en el SEA. En la lista de documentos, quien remite o recibe queda con su nombre solo si es un
  organismo o una empresa; si no, como «persona natural» (Ley 21.719). Los nombres que vengan dentro del título de un
  documento no se pueden quitar de forma confiable: por eso el almacén no se consulta en el sitio público.
"""
from __future__ import annotations

import json
import re
import threading
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from hif import almacen
from hif.lentes import seia, snifa
from hif.privacidad import PERSONA_NATURAL, titular_publico

FUENTE = "SEIA · ficha y expediente de cada proyecto, leídos con Firecrawl (https://seia.sea.gob.cl)"
URL = {"ficha": seia.URL_FICHA,
       "expediente": "https://seia.sea.gob.cl/expediente/expedientesEvaluacion.php?modo=ficha&id_expediente={id}"}
PAGINAS = tuple(URL)
EN_TRAMITE = ("En Calificación", "En Admisión")
# El elemento de cada página que aparece cuando su contenido ya cargó (selector CSS).
ESPERA = {"ficha": ".sg-row-file-data", "expediente": "#tbldocumentos tbody tr"}
REINTENTO_MS = 8000  # lo que se espera de más en el segundo intento
TIMEOUT_MS = 90000
QUIEN = "persona natural"

_IMAGEN = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_VINCULO_VACIO = re.compile(r"\[\s*\]\([^)]*\)")
_VINCULO = re.compile(r"\[([^\]]+)\]\((\S+?)(?:\s+\"[^\"]*\")?\)")
_FECHA = re.compile(r"(\d{2})/(\d{2})/(\d{4})(?:\s+(\d{2}:\d{2}:\d{2}))?")
# Líneas de la página que no son del proyecto: menús, botones y la firma electrónica de la página.
_SOBRA = re.compile(
    r"^(Comparador de Proyectos \(\d+\)|Aún no seleccionas proyectos\.|Limpiar|Enviar selección|UbicaciónPlazos|Volver|"
    r"Restablecer filtrosBuscar|Desde|Hasta|Cerrar|IMPRIMIR|\* \* \*|Firmas Electrónicas:|Documento - \d{4}/.*|"
    r"- Firmado por:.*|El documento original está disponible.*|Estimado, los documentos con el ícono.*|"
    r"El significado de los demás símbolos.*|.*Usuario/a no registrado/a.*|.*docId=.*)$")
_CORTE = {"ficha": "Información de Contacto", "expediente": "#### Simbología"}
# Organismos que opinan en una evaluación y que `titular_publico` no reconoce por su forma jurídica.
_ORGANISMO = re.compile(
    r"^\d+ destinatarios?$|,\s*Regi[oó]n\b|\b(seremi|subsecretar[ií]a|consejo|superintendencia|comisi[oó]n|oficina|"
    r"departamento|capitan[ií]a|gobernaci[oó]n|delegaci[oó]n|conadi|conaf|sag|sec|dga|doh|dop|sernageomin|sernapesca|"
    r"sernatur|subpesca|directemar|mop|minvu|cmn|sea|sma|mma|siss|sbap)\b", re.IGNORECASE)


# ---------- qué proyectos ----------

def proyectos(lentes: Path) -> list[dict[str, Any]]:
    """Los proyectos precargados, sin repetir. `comunas`: las carpetas de lente donde aparece cada uno."""
    vistos: dict[str, dict[str, Any]] = {}
    for archivo in sorted(lentes.glob("*/seia_proyectos.json")):
        try:
            filas = json.loads(archivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for p in filas if isinstance(filas, list) else []:
            i = str(p.get("id") or "")
            if i.isdigit():
                vistos.setdefault(i, {**p, "id": i, "comunas": []})["comunas"].append(archivo.parent.name)
    return list(vistos.values())


def _presentado(p: dict[str, Any]) -> str:
    """La fecha de presentación como aaaa-mm-dd ('' si no viene)."""
    m = _FECHA.search(str(p.get("fecha_presentacion") or ""))
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""


def elegir(todos: list[dict[str, Any]], *, estados: Iterable[str] = EN_TRAMITE, desde: int = 0,
           comunas: Iterable[str] = (), ids: Iterable[str] = ()) -> list[dict[str, Any]]:
    """Los que se van a leer, en orden de importancia: primero los que están en trámite (todavía se puede opinar),
    después los estudios (EIA) antes que las declaraciones (DIA), y lo más nuevo primero.

    Entra un proyecto si su estado está en `estados` o si se presentó desde el año `desde`. `comunas` acota a esas
    carpetas de lente. `ids` pide proyectos puntuales, estén o no en la precarga."""
    ids = [str(i) for i in ids]
    if ids:
        por_id = {p["id"]: p for p in todos}
        return [por_id.get(i, {"id": i, "nombre": "", "comunas": []}) for i in ids if i.isdigit()]
    estados, comunas = set(estados), set(comunas)
    elegidos = [p for p in todos
                if (p.get("estado") in estados or (desde and _presentado(p)[:4] >= str(desde)))
                and (not comunas or comunas & set(p["comunas"]))]
    # dos pasadas de un orden estable: lo más nuevo primero y, sobre eso, en trámite y EIA arriba
    elegidos.sort(key=_presentado, reverse=True)
    elegidos.sort(key=lambda p: (p.get("estado") not in EN_TRAMITE, p.get("presentacion") != "EIA"))
    return elegidos


# ---------- de la página al texto que se guarda ----------

def _quien(celda: str) -> str:
    """Quien remite o recibe un documento: su nombre si es organismo o empresa; si no, «persona natural»."""
    nombre = " ".join(celda.split())
    if not nombre or _ORGANISMO.search(nombre):
        return nombre
    return QUIEN if titular_publico(nombre) == PERSONA_NATURAL else nombre


def _celdas(linea: str) -> list[str] | None:
    """Las celdas de una fila de la lista de documentos (None si la línea no es una)."""
    if not linea.startswith("|"):
        return None
    celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
    return celdas if len(celdas) >= 7 and celdas[0].isdigit() else None


def limpiar(md: str, tipo: str) -> str:
    """El texto de la página sin menús, imágenes, firma ni datos de personas (ver el encabezado del módulo)."""
    corte = (md or "").find(_CORTE.get(tipo, "\0"))
    lineas: list[str] = []
    saltar = False
    for cruda in (md if corte < 0 else md[:corte]).splitlines():
        linea = _VINCULO_VACIO.sub("", _IMAGEN.sub("", cruda)).strip()
        if saltar:  # el valor que sigue a «Encargado/a»: el nombre de una persona
            saltar = not linea
            continue
        if linea == "Encargado/a":
            saltar = True
            continue
        if _SOBRA.match(linea):
            continue
        if (celdas := _celdas(linea)) is not None:
            celdas[4], celdas[5] = _quien(celdas[4]), _quien(celdas[5])
            linea = "| " + " | ".join(celdas[:7]) + " |"  # sin la columna de íconos
        lineas.append(linea)
    return "\n".join(lineas).strip()


def documentos(md: str) -> list[dict[str, Any]]:
    """La lista de documentos del expediente: número de fila, folio, nombre, enlace, quién lo remite y su fecha."""
    salida: list[dict[str, Any]] = []
    for linea in (md or "").splitlines():
        celdas = _celdas(linea.strip())
        if celdas is None:
            continue
        vinculo = _VINCULO.search(celdas[3])
        fecha = _FECHA.search(celdas[6])
        salida.append({
            "n": int(celdas[0]), "numero": celdas[1], "folio": celdas[2],
            "documento": (vinculo.group(1) if vinculo else _IMAGEN.sub("", celdas[3])).strip(),
            "url": vinculo.group(2) if vinculo else "",
            "de": _quien(celdas[4]), "para": _quien(celdas[5]),
            "fecha": f"{fecha.group(3)}-{fecha.group(2)}-{fecha.group(1)}" if fecha else "",
        })
    return salida


def _sirve(md: str, tipo: str) -> bool:
    """Si la página trajo lo que se espera de ella (y no un bloqueo o una lista que no alcanzó a cargar)."""
    return bool(documentos(md)) if tipo == "expediente" else "Estado Actual" in (md or "")


# ---------- leer y guardar ----------

def _reciente(url: str, dias: int) -> bool:
    if dias <= 0:
        return False
    p = almacen.pagina(url, con_texto=False)
    limite = (datetime.now(UTC) - timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return bool(p) and str(p.get("ultima") or "") >= limite


def pendientes(elegidos: list[dict[str, Any]], *, dias: int = 7,
               solo: Iterable[str] = PAGINAS) -> list[tuple[dict[str, Any], str, str]]:
    """(proyecto, tipo de página, url) de lo que falta leer: lo que no está en el almacén o se leyó hace más de `dias`."""
    return [(p, tipo, URL[tipo].format(id=p["id"])) for p in elegidos for tipo in solo
            if not _reciente(URL[tipo].format(id=p["id"]), dias)]


def leer(elegidos: list[dict[str, Any]], *, tope: int, dias: int = 7, solo: Iterable[str] = PAGINAS, hilos: int = 2,
         scrape: Callable[..., dict[str, Any]] | None = None, aviso: Callable[[str], None] = print) -> dict[str, int]:
    """Lee con Firecrawl las páginas pendientes y las guarda en el almacén. `tope`: cuántas lecturas se pueden pagar
    (1 crédito cada una, contando el reintento de una página que no cargó): al llegar ahí se detiene.

    Se puede cortar y volver a correr: lo ya leído en los últimos `dias` no se vuelve a pedir."""
    if scrape is None:
        from hif.services import firecrawl
        scrape = firecrawl.scrape
    cola = pendientes(elegidos, dias=dias, solo=solo)
    cuenta = {"por_leer": len(cola), "nuevas": 0, "cambios": 0, "iguales": 0, "fallidas": 0, "vacias": 0,
              "creditos": 0, "sin_cupo": 0}
    candado = threading.Lock()

    def pagar() -> bool:
        with candado:
            if cuenta["creditos"] >= tope:
                return False
            cuenta["creditos"] += 1
            return True

    def pedir(tipo: str, url: str, de_mas: int = 0) -> str:
        pasos: list[dict[str, Any]] = [{"type": "wait", "selector": ESPERA[tipo]}]
        if de_mas:
            pasos.append({"type": "wait", "milliseconds": de_mas})
        opciones: dict[str, Any] = {"timeout": TIMEOUT_MS, "maxAge": 0, "actions": pasos}
        with almacen.sin_capturar():  # se guarda aquí, ya limpia; no la página cruda
            datos = snifa._con_reintentos(lambda u: scrape(u, formats=("markdown",), **opciones), url)
        return str((datos or {}).get("markdown") or "")

    def una(tarea: tuple[dict[str, Any], str, str]) -> None:
        p, tipo, url = tarea
        if not pagar():
            with candado:
                cuenta["sin_cupo"] += 1
            return
        try:
            md = pedir(tipo, url)
            if not _sirve(md, tipo) and pagar():  # no alcanzó a cargar: una vez más, con unos segundos de más
                md = pedir(tipo, url, REINTENTO_MS)
        except Exception as e:  # noqa: BLE001  (una página que falla no detiene las demás)
            with candado:
                cuenta["fallidas"] += 1
            aviso(f"  falla   {tipo:10} {p['id']}: {str(e)[:160]}")
            return
        if not _sirve(md, tipo):
            with candado:
                cuenta["vacias"] += 1
            aviso(f"  vacía   {tipo:10} {p['id']}: no trajo {'documentos' if tipo == 'expediente' else 'el estado'}; no se guarda")
            return
        nombre = " ".join(str(p.get("nombre") or "").split())
        r = almacen.guardar(url, limpiar(md, tipo), fuente="seia", entidad=f"seia:{p['id']}",
                            comuna=(p.get("comunas") or [""])[0],
                            titulo=f"SEIA · {tipo} · {nombre or 'proyecto ' + p['id']}")
        clave = {"nueva": "nuevas", "cambio": "cambios", "base": "cambios"}.get(r["estado"], "iguales")
        with candado:
            cuenta[clave] += 1
            hechas = cuenta["nuevas"] + cuenta["cambios"] + cuenta["iguales"]
        aviso(f"  {r['estado']:7} {tipo:10} {p['id']} {nombre[:70]}  ({hechas} guardadas, {cuenta['creditos']} créditos)")

    with ThreadPoolExecutor(max_workers=max(1, hilos)) as grupo:
        list(grupo.map(una, cola))
    return cuenta


# ---------- lo guardado, listo para mostrar ----------

def _campo(texto: str, etiqueta: str) -> str:
    """El valor que sigue a una etiqueta de la ficha («Estado Actual» ▸ «En Calificación»)."""
    lineas = texto.splitlines()
    for n, linea in enumerate(lineas):
        if linea.strip() == etiqueta:
            for valor in lineas[n + 1:n + 4]:
                if valor.strip():
                    return " ".join(valor.strip().lstrip("#").split())
    return ""


def resumen(id_expediente: str, *, ultimos: int = 5, max_descripcion: int = 600) -> dict[str, Any]:
    """Lo que el almacén tiene de un proyecto, para la ficha del mapa: su estado, la inversión, de qué se trata, cuántos
    documentos tiene el expediente, los últimos y los que entraron desde la lectura anterior. Sin red y sin gasto.

    `disponible: false` con su `motivo` si el almacén no se puede consultar aquí (sitio público) o si el proyecto
    todavía no se ha leído (scripts/leer_seia.py)."""
    i = str(id_expediente or "").removeprefix("seia:").strip()
    if not i.isdigit():
        raise ValueError("Falta el id del proyecto en el SEIA (solo números).")
    if not almacen.consultable():
        return {"disponible": False, "id": i, "motivo": "El detalle de los expedientes no se consulta en el sitio público."}
    ficha = almacen.pagina(URL["ficha"].format(id=i), max_caracteres=almacen.MAX_TEXTO)
    exp = almacen.pagina(URL["expediente"].format(id=i), max_caracteres=almacen.MAX_TEXTO)
    if not ficha and not exp:
        return {"disponible": False, "id": i, "motivo": "Este proyecto todavía no se ha leído del SEIA."}
    salida: dict[str, Any] = {"disponible": True, "id": i, "url": URL["expediente"].format(id=i),
                              "fuente": "SEIA · expediente del proyecto, leído con Firecrawl", "certeza": "oficial",
                              "leido": max(str((p or {}).get("ultima") or "") for p in (ficha, exp))}
    if ficha:
        texto = ficha["texto"]
        descripcion = _campo(texto, "Descripción del Proyecto").replace("**", "")
        salida.update(estado=_campo(texto, "Estado Actual"), inversion=_campo(texto, "Monto de Inversión"),
                      presentacion=next((ln.split(":", 1)[1].strip() for ln in texto.splitlines()
                                         if ln.startswith("## Forma de Presentación:")), ""),
                      descripcion=descripcion[:max_descripcion].rsplit(" ", 1)[0] + "…"
                      if len(descripcion) > max_descripcion else descripcion)
    if exp:
        docs = documentos(exp["texto"])
        docs.sort(key=lambda d: (d["fecha"], d["n"]))
        # los avisos de «Notificación de documento» cuentan en el total, pero no dicen nada del proyecto
        de_fondo = [d for d in docs if not d["documento"].lower().startswith("notificación")] or docs
        salida["documentos"] = {"total": len(docs), "primero": docs[0]["fecha"] if docs else "",
                                "ultimos": [{k: d[k] for k in ("fecha", "documento", "de", "url")}
                                            for d in reversed(de_fondo[-ultimos:])]}
        if exp.get("versiones", 1) > 1 and (dif := almacen.diferencia(URL["expediente"].format(id=i))) and dif.get("de"):
            nuevos = documentos("\n".join(ln[1:] for ln in dif["cambios"] if ln.startswith("+")))
            salida["novedades"] = {"desde": dif["de"]["leido"][:10], "hasta": dif["a"]["leido"][:10],
                                   "documentos": [{k: d[k] for k in ("fecha", "documento", "de", "url")} for d in nuevos]}
    return salida
