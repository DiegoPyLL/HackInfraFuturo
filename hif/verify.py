"""Verificación dura de citas (#7): ninguna cita llega a la persona (ni a la voz) sin pasar por aquí.

El LLM no decide si una cita es correcta. Para cada cita se comprueba, con código:
1. que su `fuente_id` exista en el registro de la consulta (solo se cita lo que se leyó);
2. que `texto_citado` esté en la fuente tras normalizar (tildes, mayúsculas, comillas, espacios), exacto o con una
   coincidencia palabra a palabra que solo tolera erratas leves (nunca en números, plazos ni negaciones);
3. que el texto esté dentro del artículo que dice la cita;
4. si el dominio no es oficial, la cita pasa pero queda marcada como fuente no oficial;
5. si la norma o el artículo está derogado, pasa con advertencia.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from hif.fuentes import Fuente, Parte, Registro, normalizar

PALABRAS_MINIMAS = 5
PALABRAS_MAXIMAS = 60
UMBRAL_DIFUSO = 0.9  # fracción de palabras idénticas; las distintas solo pueden ser erratas leves


@dataclass
class Resultado:
    cita: dict
    ok: bool
    motivo: str = ""
    articulo_real: str = ""
    advertencias: list[str] = field(default_factory=list)
    similitud: float = 0.0


def _clave_articulo(etiqueta: str) -> str:
    """"Artículo 14" / "art. 14" / "14" -> "14"; "Artículo 1 transitorio" -> "1 transitorio"; "Artículo único" -> "unico"."""
    t = normalizar(etiqueta)
    t = re.sub(r"^(articulo|art\.?)\s*", "", t)
    t = re.sub(r"[°.\-:]+", " ", t)
    t = re.sub(r"\(derogad[oa]\)", "", t)
    return " ".join(t.split())


def _mismo_articulo(dicho: str, real: str) -> bool:
    a, b = _clave_articulo(dicho), _clave_articulo(real)
    if not a or not b:
        return False
    return a == b or a.split()[0] == b.split()[0] and ("transitorio" in a) == ("transitorio" in b)


# Palabras que cambian el sentido de una norma: en ellas no se tolera ni una errata.
_SENSIBLES = re.compile(r"\d|^(no|ni|nunca|solo|sin|salvo|excepto|podra|podran|debera|deberan|prohib\w*|"
                        r"un|una|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|quince|veinte|"
                        r"treinta|cuarenta|cincuenta|sesenta|noventa|cien|ciento|mil|millon\w*|primer\w*|segund\w*|"
                        r"tercer\w*|habiles|corridos|dias|meses|anos|horas|utm|uf|pesos|multa\w*)$")


def _difuso(buscado: str, texto: str) -> float:
    """Mejor coincidencia palabra a palabra contra una ventana del mismo largo.

    Tolera erratas leves (letras de más o de menos) en pocas palabras, nunca en números, plazos, montos ni negaciones:
    "cuarenta días" no puede pasar por "veinte días". Devuelve la fracción de palabras idénticas, o 0 si no califica.
    """
    b, t = re.findall(r"[\w°]+", buscado), re.findall(r"[\w°]+", texto)
    n = len(b)
    if not n:
        return 0.0
    permitidas = max(1, n // 10)
    mejor = 0.0
    for i in range(0, len(t) - n + 1):
        ventana, distintas = t[i:i + n], 0
        for x, y in zip(b, ventana):
            if x == y:
                continue
            distintas += 1
            if (distintas > permitidas or _SENSIBLES.search(x) or _SENSIBLES.search(y)
                    or SequenceMatcher(None, x, y).ratio() < 0.75):
                break
        else:
            mejor = max(mejor, 1 - distintas / n)
    return mejor


def _ubicar(buscado: str, fuente: Fuente) -> tuple[Parte | None, float]:
    for parte in fuente.partes:
        if buscado in parte.norm:
            return parte, 1.0
    mejor, donde = 0.0, None
    for parte in fuente.partes:
        s = _difuso(buscado, parte.norm)
        if s > mejor:
            mejor, donde = s, parte
    return (donde, mejor) if mejor >= UMBRAL_DIFUSO else (None, mejor)


def verificar_cita(cita: dict, registro: Registro) -> Resultado:
    fuente = registro.get(str(cita.get("fuente_id", "")))
    if fuente is None:
        return Resultado(cita, False, "la fuente no se leyó en esta consulta")
    buscado = normalizar(cita.get("texto_citado", "")).strip(" .,;:")
    palabras = len(buscado.split())
    if not PALABRAS_MINIMAS <= palabras <= PALABRAS_MAXIMAS:
        return Resultado(cita, False, f"la cita debe tener entre {PALABRAS_MINIMAS} y {PALABRAS_MAXIMAS} palabras")
    parte, similitud = _ubicar(buscado, fuente)
    if parte is None:
        return Resultado(cita, False, "el texto citado no aparece en la fuente", similitud=similitud)
    dicho = str(cita.get("articulo", "")).strip()
    if dicho and parte.articulo not in ("", "Texto") and not _mismo_articulo(dicho, parte.articulo):
        return Resultado(cita, False, f"el texto está en {parte.articulo}, no en {dicho}",
                         articulo_real=parte.articulo, similitud=similitud)
    advertencias = []
    if not fuente.oficial:
        advertencias.append("fuente no oficial")
    if fuente.derogada:
        advertencias.append("la norma está derogada")
    elif parte.derogada:
        advertencias.append(f"{parte.articulo} está derogado")
    return Resultado(cita, True, articulo_real=parte.articulo, advertencias=advertencias, similitud=similitud)


def verificar(citas: list[dict], registro: Registro) -> list[Resultado]:
    return [verificar_cita(c if isinstance(c, dict) else {}, registro) for c in citas or []]
