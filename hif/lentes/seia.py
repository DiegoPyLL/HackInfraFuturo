"""SEIA (Servicio de Evaluación Ambiental): proyectos de una comuna desde el buscador público.

Receta del issue #42: GET a buscarProyecto.php para la cookie y luego POST (form) a
buscarProyectoResumenAction.php con `selectComuna=<id>`; `offset` es el número de página (desde 1).
La respuesta viene en ISO-8859-1 y no trae coordenadas: se ubican uniendo con la SMA por IdSea.
"""
from __future__ import annotations

import json
import time
from typing import Any

import httpx

from hif.http import USER_AGENT, ServiceError

FUENTE = "SEIA · buscador de proyectos (https://seia.sea.gob.cl/busqueda/buscarProyecto.php)"
BASE = "https://seia.sea.gob.cl/busqueda/"
URL_FICHA = "https://seia.sea.gob.cl/expediente/ficha/fichaPrincipal.php?id_expediente={id}"
CAMPOS_VACIOS = ("nombre", "titular", "folio", "selectRegion", "tipoPresentacion", "projectStatus",
                 "PresentacionMin", "PresentacionMax", "CalificaMin", "CalificaMax", "sectores_economicos",
                 "razoningreso", "id_tipoexpediente")
COMUNAS = {"mejillones": 1158, "estacion central": 1361, "calbuco": 1146, "quellon": 1014, "castro": 1324,
           "colina": 1079}


def _json(resp: httpx.Response) -> dict:
    texto = resp.content.decode("iso-8859-1")
    try:
        return json.loads(texto)
    except ValueError as exc:
        raise ServiceError("seia", f"HTTP {resp.status_code}, no es JSON (¿página de bloqueo?): {texto[:120]!r}",
                           resp.status_code) from exc


def offset_para(fila_inicial: int) -> int:
    """El buscador avanza 10 filas por unidad de `offset` (sin importar `limit`): offset = inicio/10 + 1."""
    return fila_inicial // 10 + 1


class PaginaMuyGrande(Exception):
    """El buscador cortó la conexión con una página grande: hay que pedir páginas más chicas."""


def _post(c: httpx.Client, form: dict, por_pagina: int, intentos: int = 3) -> dict:
    """POST al buscador con reintentos: a veces corta la conexión sin responder."""
    for i in range(intentos):
        try:
            return _json(c.post("buscarProyectoResumenAction.php", data=form))
        except (httpx.RemoteProtocolError, httpx.ReadTimeout, httpx.ConnectError):
            if i == intentos - 1:
                if por_pagina > 100:
                    raise PaginaMuyGrande from None
                raise
            time.sleep(2 * (i + 1))
    raise AssertionError("inalcanzable")


def descargar(comuna_id: int, por_pagina: int = 1000, pausa: float = 0.5) -> list[dict]:
    """Todos los registros crudos del buscador; si la página grande falla, reintenta con páginas de 100."""
    try:
        return _descargar(comuna_id, por_pagina, pausa)
    except PaginaMuyGrande:
        return _descargar(comuna_id, 100, pausa)


def _descargar(comuna_id: int, por_pagina: int, pausa: float) -> list[dict]:
    """Todos los registros crudos del buscador para la comuna (sin repetidos).

    `por_pagina` debe ser múltiplo de 10. Con 1000 casi toda comuna sale en una sola consulta.
    """
    assert por_pagina % 10 == 0
    with httpx.Client(base_url=BASE, headers={"User-Agent": USER_AGENT}, timeout=httpx.Timeout(180.0, connect=15.0),
                      follow_redirects=True) as c:
        c.get("buscarProyecto.php")
        registros: dict[str, dict] = {}
        inicio = 0
        while True:
            form = {k: "" for k in CAMPOS_VACIOS} | {
                "selectComuna": str(comuna_id), "tipoPresentacion": "AMBOS",
                "offset": str(offset_para(inicio)), "limit": str(por_pagina)}
            d = _post(c, form, por_pagina)
            filas = d.get("data") or []
            for f in filas:
                registros.setdefault(str(f.get("EXPEDIENTE_ID")), f)
            total = int(d.get("recordsTotal") or 0)
            inicio += por_pagina
            if not filas or len(registros) >= total or inicio >= total:
                return list(registros.values())
            time.sleep(pausa)


def leer_volcado(datos: Any) -> list[dict]:
    """Acepta la lista cruda de registros o un objeto {"data": [...]} (volcado del endpoint)."""
    return datos["data"] if isinstance(datos, dict) else datos


def _campo(fila: dict, *claves: str) -> Any:
    """Primer valor no vacío entre `claves`, sin importar mayúsculas."""
    bajas = {k.lower(): v for k, v in fila.items()}
    for k in claves:
        v = bajas.get(k.lower())
        if v not in (None, ""):
            return v
    return None


def normalizar(fila: dict) -> dict:
    """Registro del buscador → campos estables (y el crudo en `crudo`, por si cambian los nombres)."""
    eid = str(_campo(fila, "EXPEDIENTE_ID", "id_expediente", "expediente") or "").split(".")[0]
    inversion = _campo(fila, "INVERSION_MM_FORMAT")  # MMUS$ en formato chileno: "1.234,5000"
    try:
        inversion = round(float(str(inversion).replace(".", "").replace(",", ".")), 4) if inversion else None
    except ValueError:
        inversion = None
    return {
        "id": eid,
        "nombre": _campo(fila, "EXPEDIENTE_NOMBRE", "NOMBRE", "nombre_proyecto"),
        "presentacion": _campo(fila, "WORKFLOW_DESCRIPCION"),  # DIA / EIA
        "titular": _campo(fila, "TITULAR", "titular"),
        "inversion_mmusd": inversion,
        "fecha_presentacion": _campo(fila, "FECHA_PRESENTACION_FORMAT", "FECHA_PRESENTACION", "fecha"),
        "estado": _campo(fila, "ESTADO_PROYECTO", "ESTADO", "estado"),
        "tipologia": _campo(fila, "TIPO_PROYECTO"),
        "tipologia_descripcion": _campo(fila, "DESCRIPCION_TIPOLOGIA"),
        "razon_ingreso": _campo(fila, "RAZON_INGRESO"),
        "link": _campo(fila, "EXPEDIENTE_URL_FICHA", "EXPEDIENTE_URL_PPAL") or (URL_FICHA.format(id=eid) if eid else None),
        "crudo": fila,
    }
