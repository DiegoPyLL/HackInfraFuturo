"""Tipos del agente investigador de zonas.

La ficha es una lista de `Dato`. Cada dato es una frase completa con su fuente, para que el modelo la cite literal y
`hif.verify` la compruebe igual que un artículo de ley: «807 viviendas» pasa y «870 viviendas» no.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from hif.fuentes import Fuente, Parte

TIPOS = ("que_viene", "que_se_puede_construir", "impacto_entorno", "legalidad_y_reclamo", "participacion",
         "riesgos_y_alertas", "patrimonio", "tramite", "general", "fuera_de_alcance")
PERFILES = ("busco_vivir", "vivo_aqui", "trabajo_aqui", "construyo", "municipio", "no_dice")
LENTES = ("ciudad", "industria", "mar")
CAPAS = ("norma", "construccion", "entorno", "alertas", "conectividad")
CERTEZAS = ("oficial", "aproximado", "sin_dato")


@dataclass
class FuenteFicha(Fuente):
    """Fuente armada con datos de la ficha. Es oficial según quién publica el dato, no según el dominio:
    el catastro de relaves de Sernageomin vive en arcgis.com y sigue siendo oficial; la prensa nunca lo es."""
    es_oficial: bool = False

    @property
    def oficial(self) -> bool:
        return self.es_oficial


@dataclass
class Lugar:
    texto: str
    lat: float | None = None
    lon: float | None = None
    comuna: str = ""
    region: str = ""  # código ISO, ej. "CL-RM"
    region_nombre: str = ""
    nombre: str = ""  # cómo lo llama OpenStreetMap
    alcance: str = "punto"  # punto (dirección), sector (localidad o barrio) o comuna
    # «Quilicura cerca del aeropuerto» (hif.zona.referencia): el radio que alcanza la referencia, su nombre en
    # OpenStreetMap y una frase que dice cómo se eligió el punto (la ficha y la explicación la muestran).
    radio: int = 0
    referencia: str = ""
    nota: str = ""

    @property
    def ubicado(self) -> bool:
        return self.lat is not None and self.lon is not None

    @property
    def radio_m(self) -> int:
        """Radio de búsqueda alrededor del lugar: una dirección mira la cuadra; un sector o una comuna, más; un lugar
        relativo, hasta su referencia."""
        return self.radio or {"punto": 500, "sector": 1500, "comuna": 1500}.get(self.alcance, 1000)


@dataclass
class Clasificacion:
    pregunta: str
    tipo: str = "general"
    perfil: str = "no_dice"
    lugar: str = ""
    horizonte: str = "hoy"  # hoy o futuro
    motivo: str = ""  # una frase: por qué ese tipo (se muestra en la etapa 1)
    lente: str = ""  # ciudad, industria o mar; "" si la pregunta no lo dice (se decide con el lugar)


@dataclass
class Dato:
    clave: str  # "plan_intercomunal.uso_suelo"
    capa: str  # norma, construccion, entorno, alertas, conectividad
    etiqueta: str  # "Uso de suelo"
    valor: str  # frase completa, citable
    fuente: str  # "GeoIDE MINVU · Plan Regulador Metropolitano de Santiago"
    url: str = ""
    fecha: str = ""
    responsable: str = ""
    certeza: str = "oficial"
    advertencia: str = ""
    tema: str = ""  # tema del radar, si es una alerta
    puntos: list[dict[str, Any]] = field(default_factory=list)  # para el mapa: {lat, lon, etiqueta, tipo, peso}
    extra: dict[str, Any] = field(default_factory=dict)  # datos para gráficos (ej. viviendas por año)

    @property
    def grupo(self) -> str:
        return self.clave.split(".")[0]


@dataclass
class Referencia:
    titulo: str
    url: str
    medio: str = ""


@dataclass
class Hecho:
    """Lo que encontró la búsqueda web: una línea con fecha y sus enlaces. Nunca es dato oficial."""
    texto: str
    fecha: str = ""  # ISO (aaaa-mm-dd) si la línea la trae
    tema: str = ""
    busqueda: str = ""  # qué búsqueda lo trajo: radar o pista
    referencias: list[Referencia] = field(default_factory=list)


@dataclass
class Tema:
    """Un tema del radar de problemas recientes."""
    id: str
    nombre: str
    icono: str
    activo: bool = False
    oficial: list[str] = field(default_factory=list)  # claves de datos oficiales en el radio
    prensa: int = 0  # hechos recientes (≤ 12 meses)
    nota: str = ""


@dataclass
class Ficha:
    lugar: Lugar
    datos: list[Dato] = field(default_factory=list)
    hechos: list[Hecho] = field(default_factory=list)
    radar: list[Tema] = field(default_factory=list)
    errores: list[dict[str, str]] = field(default_factory=list)  # fuentes que no respondieron

    def por_capa(self, capa: str) -> list[Dato]:
        return [d for d in self.datos if d.capa == capa]

    def fuentes(self) -> list[Fuente]:
        """Cada grupo de datos es una fuente citable, y cada hecho de la web también (marcado no oficial)."""
        grupos: dict[str, list[Dato]] = {}
        for d in self.datos:
            if d.certeza != "sin_dato":
                grupos.setdefault(d.grupo, []).append(d)
        salida: list[Fuente] = [
            FuenteFicha(f"ficha:{g}", ds[0].fuente, ds[0].url, [Parte(d.etiqueta, d.valor) for d in ds],
                        vigencia=ds[0].fecha, es_oficial=all(d.certeza == "oficial" for d in ds))
            for g, ds in grupos.items()]
        for i, h in enumerate(self.hechos, 1):
            ref = h.referencias[0] if h.referencias else Referencia("Búsqueda web", "")
            salida.append(FuenteFicha(f"web:{i}", ref.titulo, ref.url, [Parte("Prensa", h.texto)],
                                      vigencia=h.fecha, es_oficial=False))
        return salida

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Respuesta:
    """Etapa 4: lo mismo, en simple, con citas verificadas contra la ficha."""
    respuesta: str = ""
    puntos: list[dict[str, Any]] = field(default_factory=list)  # {texto, citas}
    no_sabemos: list[str] = field(default_factory=list)
    siguiente_paso: dict[str, str] = field(default_factory=dict)  # accion, destinatario, borrador
    advertencias: list[str] = field(default_factory=list)
    citas_descartadas: int = 0
    modelo: str = ""

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)
