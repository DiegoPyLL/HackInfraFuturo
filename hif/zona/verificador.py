"""El verificador del agente (hif/zona/agente.py): nada sale sin calzar con lo que el agente leyó.

El modelo no decide si lo que afirma es cierto. Entrega su respuesta como una lista de **hallazgos**, cada uno con las
lecturas en que se apoya (`fuentes`: los ids `f1`, `f2`… de los resultados de herramientas de esta misma
investigación), y este módulo revisa cada uno **con código**:

1. que cite al menos una lectura, y que todas existan y no sean un error (solo se afirma lo que se leyó);
2. que **cada cifra** del texto esté en esas lecturas (un monto, una fecha, un id, un porcentaje: tal cual, con otro
   separador de miles o redondeada a los decimales con que se escribe);
3. que la **cita** literal, si trae una, esté en esas lecturas (sin tildes ni mayúsculas ni signos de formato);
4. que cada **enlace** esté en esas lecturas;
5. que la **certeza** no supere la que declara la fuente (un reporte vecinal nunca sale como «oficial»).

El resumen se revisa igual, contra las lecturas de los hallazgos que pasaron.

Lo que **no** revisa: el razonamiento. Si el modelo junta dos datos ciertos en una conclusión que no se sigue, esto no
lo ve. Tampoco los números chicos escritos en palabras («tres proyectos»). Por eso el prompt pide afirmar poco y
citar, y la respuesta siempre muestra en qué lectura se apoya cada hallazgo.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from hif.fuentes import normalizar

CERTEZAS = ("oficial", "aproximado", "sin_confirmar")  # de más a menos
PALABRAS_MIN_CITA = 3
_NUMERO = re.compile(r"(?<![\w])\d+(?:[.,]\d+)*")  # no los de «PM2,5», «CO2» ni «f3»: son nombres, no cifras
_DIGITOS = re.compile(r"\d+")
_URL = re.compile(r"https?://[^\s<>\"'\\)\]]+")
_FORMATO = re.compile(r"[|*_#>`]")


def _candidatos(token: str) -> set[float]:
    """Los valores que puede significar un número escrito: «1.234» es 1234 o 1,234; «12,5» es 12,5; «1.200,50»."""
    partes = re.split(r"[.,]", token)
    if len(partes) == 1:
        return {float(partes[0])}
    salida: set[float] = set()
    if all(len(p) == 3 for p in partes[1:]):
        salida.add(float("".join(partes)))  # todos son separadores de miles
    salida.add(float("".join(partes[:-1]) + "." + partes[-1]))  # el último es el decimal
    return salida


def _decimales(token: str) -> int:
    return len(re.split(r"[.,]", token)[-1]) if re.search(r"[.,]", token) else 0


def _plano(texto: str) -> str:
    """El texto de una lectura sin los escapes de JSON (`\\n`, `\\"`, `\\/`): como lo copiaría una persona."""
    return texto.replace("\\n", " ").replace("\\t", " ").replace("\\/", "/").replace("\\", "")


def _para_citar(texto: str) -> str:
    return " ".join(normalizar(_FORMATO.sub(" ", texto)).split())


@dataclass
class Lectura:
    """Un resultado de herramienta que vio el modelo. `texto` es exactamente lo que vio."""
    id: str
    herramienta: str
    argumentos: dict[str, Any]
    texto: str
    certeza: str = ""
    error: bool = False
    _valores: set[float] | None = field(default=None, repr=False)
    _norma: str | None = field(default=None, repr=False)

    @property
    def plano(self) -> str:
        return _plano(self.texto)

    @property
    def valores(self) -> set[float]:
        if self._valores is None:
            plano = self.plano
            self._valores = {float(d) for d in _DIGITOS.findall(plano)}
            for t in _NUMERO.findall(plano):
                self._valores |= _candidatos(t)
        return self._valores

    @property
    def norma(self) -> str:
        if self._norma is None:
            self._norma = _para_citar(self.plano)
        return self._norma


class Lecturas:
    """El registro de lo leído en una investigación. Los ids (`f1`, `f2`…) son los que el modelo cita."""

    def __init__(self) -> None:
        self.todas: dict[str, Lectura] = {}

    def agregar(self, herramienta: str, argumentos: dict[str, Any], texto: str, *, certeza: str = "",
                error: bool = False) -> Lectura:
        lectura = Lectura(f"f{len(self.todas) + 1}", herramienta, argumentos, texto, certeza, error)
        self.todas[lectura.id] = lectura
        return lectura

    def get(self, id_: str) -> Lectura | None:
        return self.todas.get(str(id_).strip().lower())


@dataclass
class Juicio:
    hallazgo: dict[str, Any]
    ok: bool
    motivos: list[str]
    certeza: str = ""
    cifras: int = 0


@dataclass
class Revision:
    juicios: list[Juicio]
    resumen_ok: bool
    resumen_motivos: list[str]

    @property
    def ok(self) -> bool:
        return self.resumen_ok and all(j.ok for j in self.juicios)

    @property
    def cifras(self) -> int:
        return sum(j.cifras for j in self.juicios)

    def detalle(self) -> str:
        """Lo que se le devuelve al modelo para que corrija."""
        lineas = [f"- Hallazgo {i}: «{str(j.hallazgo.get('texto', ''))[:120]}»: " + "; ".join(j.motivos)
                  for i, j in enumerate(self.juicios, 1) if not j.ok]
        if not self.resumen_ok:
            lineas.append("- Resumen: " + "; ".join(self.resumen_motivos))
        return "\n".join(lineas)


def _cifras(texto: str, lecturas: list[Lectura], permitidos: set[float]) -> tuple[int, list[str]]:
    """Cuántas cifras trae el texto y cuáles no están en las lecturas."""
    tokens = _NUMERO.findall(texto)
    sobran: list[str] = []
    for token in tokens:
        candidatos, k = _candidatos(token), _decimales(token)
        if candidatos & permitidos:
            continue
        calza = False
        for lectura in lecturas:
            valores = lectura.valores
            if candidatos & valores or any(round(v, k) in candidatos for v in valores if v != int(v)):
                calza = True
                break
        if not calza:
            sobran.append(token)
    return len(tokens), sobran


def _enlaces(texto: str, lecturas: list[Lectura]) -> list[str]:
    faltan = []
    for url in _URL.findall(texto):
        url = url.rstrip(".,;:")
        if not any(url in lectura.plano for lectura in lecturas):
            faltan.append(url)
    return faltan


def _tope(certezas: list[str]) -> str:
    """La peor certeza de una lista (la que manda)."""
    conocidas = [c for c in certezas if c in CERTEZAS]
    return max(conocidas, key=CERTEZAS.index) if conocidas else ""


def juzgar(hallazgo: dict[str, Any], lecturas: Lecturas, permitidos: set[float]) -> Juicio:
    texto = str(hallazgo.get("texto") or "").strip()
    if not texto:
        return Juicio(hallazgo, False, ["no trae texto"])
    ids = [str(i) for i in hallazgo.get("fuentes") or [] if str(i).strip()]
    if not ids:
        return Juicio(hallazgo, False, ["no cita ninguna lectura (fuentes está vacío)"])
    citadas, motivos = [], []
    for i in ids:
        lectura = lecturas.get(i)
        if lectura is None:
            motivos.append(f"{i} no es una lectura de esta investigación")
        elif lectura.error:
            motivos.append(f"{i} fue un error de la herramienta, no un dato")
        else:
            citadas.append(lectura)
    if motivos:
        return Juicio(hallazgo, False, motivos)
    cifras, sobran = _cifras(texto, citadas, permitidos)
    if sobran:
        motivos.append(f"estas cifras no están en {', '.join(ids)}: {', '.join(sobran)}")
    if faltan := _enlaces(texto, citadas):
        motivos.append(f"estos enlaces no están en {', '.join(ids)}: {', '.join(faltan)}")
    cita = str(hallazgo.get("cita") or "").strip()
    if cita:
        buscada = _para_citar(cita).strip(" .,;:")
        if len(buscada.split()) < PALABRAS_MIN_CITA:
            motivos.append(f"la cita debe tener al menos {PALABRAS_MIN_CITA} palabras")
        elif not any(buscada in lectura.norma for lectura in citadas):
            motivos.append(f"la cita no aparece literal en {', '.join(ids)}")
    dicha = str(hallazgo.get("certeza") or "")
    certeza = _tope([dicha if dicha in CERTEZAS else "sin_confirmar", *[lectura.certeza for lectura in citadas]])
    return Juicio(hallazgo, not motivos, motivos, certeza, cifras)


def _permitidos(texto: str) -> set[float]:
    salida: set[float] = set()
    for token in _NUMERO.findall(texto):
        salida |= _candidatos(token)
    return salida


def fuera(texto: str, lecturas: list[Lectura], permitido: str = "") -> list[str]:
    """Las cifras y los enlaces de un texto suelto que no están en ninguna de las lecturas."""
    return _cifras(texto, lecturas, _permitidos(permitido))[1] + _enlaces(texto, lecturas)


def revisar(respuesta: dict[str, Any], lecturas: Lecturas, permitido: str = "") -> Revision:
    """Revisa la respuesta del modelo. `permitido`: texto cuyas cifras se aceptan sin fuente (el encargo de la persona
    y la fecha de hoy: «en los últimos 5 años» no tiene que salir de una lectura)."""
    permitidos = _permitidos(permitido)
    hallazgos = [h for h in respuesta.get("hallazgos") or [] if isinstance(h, dict)]
    juicios = [juzgar(h, lecturas, permitidos) for h in hallazgos]
    apoyo = {i: lectura for j in juicios if j.ok for i in j.hallazgo.get("fuentes") or []
             if (lectura := lecturas.get(i)) is not None}
    resumen = str(respuesta.get("resumen") or "").strip()
    motivos: list[str] = []
    if not resumen:
        motivos.append("falta el resumen")
    else:
        _, sobran = _cifras(resumen, list(apoyo.values()), permitidos)
        if sobran:
            motivos.append("estas cifras no están en las lecturas de los hallazgos: " + ", ".join(sobran))
        if faltan := _enlaces(resumen, list(apoyo.values())):
            motivos.append("estos enlaces no están en las lecturas de los hallazgos: " + ", ".join(faltan))
    return Revision(juicios, not motivos, motivos)
