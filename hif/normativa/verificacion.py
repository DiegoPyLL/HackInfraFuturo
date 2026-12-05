"""verify_citation: comprueba sin IA si una cita está literal en el artículo oficial y, si no, entrega el pasaje correcto.

Usa el verificador de siempre (hif/verify.py: tildes, mayúsculas y espacios no importan; erratas leves sí, pero nunca
en números, plazos ni negaciones). Lo nuevo es qué pasa cuando falla: en vez de solo "no calza", se busca en toda la
norma el pasaje oficial más parecido y se devuelve con su artículo, para que el agente se corrija solo.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

from hif.fuentes import Fuente, Parte, Registro, normalizar
from hif.normativa import fuentes
from hif.verify import verificar_cita

MIN_SIMILITUD_SUGERENCIA = 0.6


def _fuente(norma: fuentes.Norma) -> Fuente:
    partes = [Parte(a.articulo, a.texto, derogada=a.derogado) for a in norma.articulos]
    return Fuente(f"{norma.origen}:{norma.norm_id}", norma.nombre, norma.url, partes, derogada=norma.derogada,
                  vigencia=norma.version_fecha or "")


def pasaje_cercano(norma: fuentes.Norma, cita: str, preferir: str = "") -> dict | None:
    """El pasaje oficial más parecido a `cita` (mismo largo en palabras), con su artículo y la similitud (0 a 1).
    Si `preferir` nombra un artículo, se busca primero ahí; si ahí no hay nada razonable, en toda la norma."""
    buscado = normalizar(cita).split()
    n = len(buscado)
    if not n:
        return None
    objetivo = " ".join(buscado)

    def mejor_en(articulos):
        mejor = None
        for a in articulos:
            palabras = a.texto.split()
            norm = [normalizar(p) for p in palabras]
            paso = max(1, n // 4)
            for i in range(0, max(1, len(palabras) - n + 1), paso):
                ventana = " ".join(norm[i:i + n])
                s = SequenceMatcher(None, objetivo, ventana).ratio()
                if not mejor or s > mejor["similitud"]:
                    mejor = {"articulo": a.articulo, "pasaje": " ".join(palabras[i:i + n]), "similitud": round(s, 3)}
        return mejor

    candidato = None
    if preferir:
        art = fuentes.articulo(norma, preferir)
        candidato = mejor_en([art]) if art else None
    if not candidato or candidato["similitud"] < 0.7:
        global_ = mejor_en(norma.articulos)
        if global_ and (not candidato or global_["similitud"] > candidato["similitud"]):
            candidato = global_
    return candidato if candidato and candidato["similitud"] >= MIN_SIMILITUD_SUGERENCIA else None


def verificar(ley: str, articulo: str, texto_citado: str) -> dict[str, Any]:
    norma = fuentes.resolver(ley)
    if norma is None:
        return {"ok": False, "reason": f"No encontramos la norma {ley!r}. Búscala con chile_law_search.",
                "motivo": f"No encontramos la norma {ley!r}."}
    registro = Registro()
    fuente = registro.agregar(_fuente(norma))
    r = verificar_cita({"fuente_id": fuente.fuente_id, "articulo": articulo, "texto_citado": texto_citado}, registro)
    salida: dict[str, Any] = {
        "ok": r.ok, "motivo": r.motivo or ("La cita está literal en el texto oficial." if r.ok else ""),
        "article_found": r.articulo_real or None, "law": norma.nombre, "norm_id": norma.norm_id,
        "official_url": norma.url, "source": norma.origen, "version_date": norma.version_fecha,
        "read_date": norma.leido, "warnings": list(norma.advertencias) + list(r.advertencias),
    }
    art = fuentes.articulo(norma, r.articulo_real or articulo)
    if r.ok and art is not None:
        relacionados = fuentes.transitorios_relacionados(norma, art)
        if relacionados:
            salida["related_transitory_provisions"] = relacionados
            salida["warnings"].append(
                f"{art.articulo} fue modificado por {', '.join(dict.fromkeys(x['ley'] for x in relacionados))}, "
                "cuyos artículos transitorios regulan cuándo y cómo se aplica: revísalos antes de afirmar qué rige hoy.")
    if not r.ok:
        sugerencia = pasaje_cercano(norma, texto_citado, preferir=articulo)
        if sugerencia:
            salida["closest_official_passage"] = sugerencia
            salida["motivo"] += (f". El pasaje oficial más parecido está en {sugerencia['articulo']}: "
                                 f"«{sugerencia['pasaje']}»")
    salida["reason"] = salida["motivo"]
    return salida


def resumen_motivo(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip()
