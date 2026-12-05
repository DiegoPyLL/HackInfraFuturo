"""Vigilancia de leyes: detecta cuándo cambia la versión vigente de una ley (issue #13, integración 2).

Croma tiene monitores que avisan por correo, pero están en beta privada (`monitors_not_enabled`). Esto hace lo mismo
con lo que sí está abierto: una vez al día se pregunta a Ley Chile vía Croma la fecha de la versión vigente de cada ley
vigilada (1 crédito por ley) y se compara con la última vista.

Cuando una ley cambia:
- queda registrado en data/vigilancia/cambios.jsonl (qué ley, versión anterior y nueva, cuándo se detectó);
- se borran del caché de respuestas todas las respuestas de esa ley, así nadie recibe una respuesta de la versión vieja.

Además, para cada PDF guardado que indica su versión, avisa si la ley cambió después (hay que bajar el PDF nuevo).

Leyes vigiladas: las del catálogo (data/documentos/catalogo.yaml) más las de VIGILANCIA_EXTRA (números separados por
comas). Se corre con `python scripts/vigilar_leyes.py`, a mano o con el workflow diario de GitHub Actions.
"""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from core import cache_respuestas, contexto, documento, historial, metricas, servicios
from core.ley_chile import CROMA

def carpeta():
    return Path(os.getenv("VIGILANCIA_CARPETA") or Path(__file__).resolve().parents[1] / "data" / "vigilancia")


def _estado_archivo():
    return carpeta() / "estado.json"


def leer_estado():
    ruta = _estado_archivo()
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def _guardar_estado(estado):
    carpeta().mkdir(parents=True, exist_ok=True)
    _estado_archivo().write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")


def _registrar_cambio(cambio):
    carpeta().mkdir(parents=True, exist_ok=True)
    with (carpeta() / "cambios.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(cambio, ensure_ascii=False) + "\n")


def cambios_registrados():
    ruta = carpeta() / "cambios.jsonl"
    if not ruta.exists():
        return []
    return [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines() if linea.strip()]


def leyes_vigiladas():
    """{número: [documentos del catálogo de esa ley]}. VIGILANCIA_EXTRA agrega números sin documento."""
    leyes = {}
    for d in documento.listar():
        numero = contexto.numero_ley(d)
        if numero and not d.get("ficticio"):
            leyes.setdefault(numero, []).append(d)
    for numero in filter(None, (n.strip().replace(".", "") for n in os.getenv("VIGILANCIA_EXTRA", "").split(","))):
        leyes.setdefault(numero, [])
    return leyes


def _version_vigente(numero):
    """(norm_id, fecha de la versión vigente) según Ley Chile vía Croma, o (None, None) si Croma no tiene la ley."""
    with metricas.medir("croma", "vigilancia", creditos=1):
        rs = servicios.mcp.croma_laws_search("", per_page=1, type="ley", number=numero).get("results") or []
    return (rs[0].get("norm_id"), rs[0].get("current_version_date")) if rs else (None, None)


def revisar():
    """Revisa todas las leyes vigiladas. Devuelve un informe con cambios, PDF desactualizados, sin cobertura y errores."""
    if not servicios.disponible("croma"):
        raise servicios.ServiceError("croma", "sin llave de Croma: no se puede vigilar")
    estado, ahora = leer_estado(), datetime.now(timezone.utc).isoformat(timespec="seconds")
    informe = {"revisadas": 0, "cambios": [], "pdf_desactualizados": [], "sin_cobertura": [], "errores": []}
    for numero, docs in sorted(leyes_vigiladas().items()):
        try:
            norm_id, vigente = _version_vigente(numero)
        except servicios.ServiceError as e:
            informe["errores"].append({"ley": numero, "error": str(e)[:200]})
            continue
        informe["revisadas"] += 1
        if not vigente:
            informe["sin_cobertura"].append(numero)
            continue
        anterior = (estado.get(numero) or {}).get("vigente_desde")
        if anterior and vigente != anterior:
            borradas = sum(cache_respuestas.purgar_documento(a) for a in [d["archivo"] for d in docs] + [f"{CROMA}{norm_id}"])
            cambio = {"ley": numero, "norm_id": norm_id, "antes": anterior, "ahora": vigente, "detectado": ahora,
                      "respuestas_borradas": borradas}
            _registrar_cambio(cambio)
            informe["cambios"].append(cambio)
        for d in docs:
            fecha = historial.fecha_pdf(d)
            if fecha and vigente > fecha:
                informe["pdf_desactualizados"].append({"ley": numero, "archivo": d["archivo"], "pdf": fecha,
                                                       "vigente": vigente, "norm_id": norm_id})
        estado[numero] = {"norm_id": norm_id, "vigente_desde": vigente, "revisada": ahora}
        time.sleep(float(os.getenv("VIGILANCIA_PAUSA", "0.2")))  # sin apuro: es una revisión diaria
    _guardar_estado(estado)
    return informe
