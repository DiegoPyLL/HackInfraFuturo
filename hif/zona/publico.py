"""Modo público: la app desplegada en internet responde solo sobre lo precargado y no gasta créditos.

Se enciende con `ZONA_PUBLICO=1` en el entorno del servidor (docs/DESPLIEGUE.md). Con el modo encendido:

- solo se responde sobre las comunas precargadas (data/lentes/, o un punto a menos de 25 km de una);
- no se llama a ningún servicio pagado, aunque sus llaves estén en el entorno: ni la IA (la ficha sale sin la
  explicación «En simple»), ni Firecrawl, ni ElevenLabs. Las excepciones, opcionales y cada una con su tope diario:
  la IA que redacta con ZONA_PUBLICO_IA=1 (ZONA_IA_LLAMADAS_DIA; la búsqueda web de Mistral sigue apagada), las
  noticias de los diarios con ZONA_PUBLICO_NOTICIAS=1 (ZONA_NOTICIAS_TOPE_DIA) y la voz (AnIA y «Escuchar») con
  ZONA_PUBLICO_VOZ=1 (conversaciones y caracteres);
- no se guardan mensajes ni hallazgos de vecinos: en un sitio abierto serían escritura anónima sin moderación;
- los titulares que son personas naturales (cientos en las concesiones de SUBPESCA, la DGA o el SEIA) salen como
  «titular persona natural», con el mismo criterio que SNIFA (`hif.lentes.snifa.titular`, Ley 19.628 y 21.719);
- cada IP tiene un tope de consultas, para no cargar los servicios públicos que se consultan en vivo (OpenStreetMap,
  GeoIDE, INE, Sernageomin).

Sin la variable, todo sigue como en la demo local.
"""

from __future__ import annotations

import os
import threading
import time
from collections import deque
from typing import Any

from starlette.requests import Request

FUERA_DE_PRECARGAS = ("Este sitio responde solo sobre las comunas que ya tenemos cargadas: las 16 capitales "
                      "regionales, el Gran Santiago, Mejillones, Calbuco y Colina, entre otras. Escribe una de ellas "
                      "o una dirección dentro de una.")
SIN_GUARDAR = "En el sitio público no se guardan mensajes ni reportes de vecinos."
DEMASIADAS = "Hiciste muchas consultas seguidas. Espera unos minutos y vuelve a intentarlo."

VENTANA_S = 600  # 10 minutos


def activo() -> bool:
    return os.environ.get("ZONA_PUBLICO", "").strip().lower() in ("1", "true", "si", "sí")


def noticias() -> bool:
    """¿El sitio público busca noticias con Firecrawl? Solo con ZONA_PUBLICO_NOTICIAS=1 (docs/DESPLIEGUE.md): es lo
    único pagado que se puede encender, y con un tope diario de créditos (tope_noticias_dia)."""
    return activo() and os.environ.get("ZONA_PUBLICO_NOTICIAS", "").strip().lower() in ("1", "true", "si", "sí")


def voz() -> bool:
    """¿El sitio público tiene la voz de ElevenLabs (AnIA y «Escuchar»)? Solo con ZONA_PUBLICO_VOZ=1, y con topes
    diarios (tope_voz_sesiones, tope_voz_caracteres): al agotarse, la voz se apaga hasta el día siguiente."""
    return activo() and os.environ.get("ZONA_PUBLICO_VOZ", "").strip().lower() in ("1", "true", "si", "sí")


def ia() -> bool:
    """¿El sitio público redacta con IA (la respuesta «En simple»)? Solo con ZONA_PUBLICO_IA=1, y con un tope diario
    de llamadas (tope_ia_dia): al agotarse, la ficha sale sin explicación hasta el día siguiente. Sin la variable, la
    gente pedía «aprender a responder» preguntas que la ficha ya tenía, pero sin redactar (9-dic-2026)."""
    return activo() and os.environ.get("ZONA_PUBLICO_IA", "").strip().lower() in ("1", "true", "si", "sí")


def tope_ia_dia() -> int:
    """Llamadas a la IA al día en el sitio público (ZONA_IA_LLAMADAS_DIA, 300: una pregunta usa dos o tres, una para
    entenderla y una o dos para explicarla; con Gemini 2.5 Flash es menos de un dólar al día)."""
    return _entero("ZONA_IA_LLAMADAS_DIA", 300)


def _entero(variable: str, defecto: int) -> int:
    try:
        return max(0, int(os.environ.get(variable, str(defecto))))
    except ValueError:
        return defecto


def tope_voz_sesiones() -> int:
    """Conversaciones con AnIA que se pueden abrir al día en el sitio público (ZONA_VOZ_SESIONES_DIA, 40)."""
    return _entero("ZONA_VOZ_SESIONES_DIA", 40)


def tope_voz_caracteres() -> int:
    """Caracteres que «Escuchar» puede leer al día en el sitio público (ZONA_VOZ_CARACTERES_DIA, 3000: dos o tres
    reportes; el plan gratis de ElevenLabs trae 10.000 al mes)."""
    return _entero("ZONA_VOZ_CARACTERES_DIA", 3000)


def tope_noticias_dia() -> int:
    """Créditos de Firecrawl que las noticias pueden gastar al día en el sitio público (ZONA_NOTICIAS_TOPE_DIA, 200 por
    defecto: unas 20 a 30 preguntas nuevas; lo repetido en una hora sale de la caché y no gasta)."""
    try:
        return max(0, int(os.environ.get("ZONA_NOTICIAS_TOPE_DIA", "200")))
    except ValueError:
        return 200


def tope_por_ip() -> int:
    """Consultas por IP cada 10 minutos (ZONA_TOPE_IP, 20 por defecto)."""
    try:
        return max(1, int(os.environ.get("ZONA_TOPE_IP", "20")))
    except ValueError:
        return 20


_consultas: dict[str, deque[float]] = {}
_candado = threading.Lock()


def ip(request: Request) -> str:
    """La IP de quien consulta. Detrás de Vercel y del servidor llega en X-Forwarded-For: la primera es la de la
    persona (se puede falsear, pero alcanza para frenar un abuso casual)."""
    reenviada = request.headers.get("x-forwarded-for", "")
    if reenviada.split(",")[0].strip():
        return reenviada.split(",")[0].strip()
    return request.client.host if request.client else "?"


def permitir(clave: str, ahora: float | None = None, veces: int = 1) -> bool:
    """¿Le queda cupo a esta IP? Si le queda, cuenta la consulta. `veces` multiplica el tope (consultas baratas)."""
    ahora = time.monotonic() if ahora is None else ahora
    with _candado:
        cola = _consultas.setdefault(clave, deque())
        while cola and ahora - cola[0] > VENTANA_S:
            cola.popleft()
        if len(cola) >= tope_por_ip() * max(1, veces):
            return False
        cola.append(ahora)
        if len(_consultas) > 10_000:  # que la tabla no crezca sin fin
            for k in [k for k, c in _consultas.items() if not c or ahora - c[-1] > VENTANA_S]:
                del _consultas[k]
        return True


def limitado(request: Request, grupo: str = "", veces: int = 1) -> bool:
    """True si hay que rechazar la consulta (solo en modo público). Con `grupo`, la cuenta va aparte de la de las
    preguntas: explorar «Tu cuadra» (datos abiertos, sin gasto) no le quita a nadie su cupo de preguntas."""
    if request.scope.get("hif.llave"):  # quien trae llave de la API tiene su propio tope diario (hif/llaves.py)
        return False
    return activo() and not permitir(f"{grupo}:{ip(request)}" if grupo else ip(request), veces=veces)


CAMPOS_TITULAR = ("titular", "TITULAR")


def anonimizar(valor: Any) -> Any:
    """Copia de la respuesta con cada campo `titular` que no es empresa ni organismo cambiado por «titular persona
    natural». Recorre diccionarios y listas a cualquier profundidad."""
    from hif.lentes.snifa import titular
    if isinstance(valor, dict):
        return {k: titular(v) if k in CAMPOS_TITULAR and isinstance(v, str) else anonimizar(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [anonimizar(v) for v in valor]
    return valor


def reiniciar() -> None:
    with _candado:
        _consultas.clear()
