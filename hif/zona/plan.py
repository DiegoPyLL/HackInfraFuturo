"""Qué hace el agente según el tipo de consulta: qué buscar en la web además del radar y qué mostrar primero.

La ficha automática (planes, permisos, patrimonio, riesgo y relaves) se arma siempre completa, para todos los
perfiles: una sola verdad, distintas lecturas. El tipo decide la búsqueda extra, el orden de las tarjetas y en qué
se concentra la explicación en simple.
"""

from __future__ import annotations

NOMBRES = {
    "que_viene": "Qué se va a construir",
    "que_se_puede_construir": "Qué se puede construir",
    "impacto_entorno": "Impacto en el entorno",
    "legalidad_y_reclamo": "Legalidad y reclamos",
    "participacion": "Participación ciudadana",
    "riesgos_y_alertas": "Riesgos y alertas",
    "patrimonio": "Patrimonio",
    "tramite": "Trámites",
    "general": "Panorama general",
    "fuera_de_alcance": "Fuera de alcance",
}

PERFILES = {
    "busco_vivir": "Busco dónde vivir",
    "vivo_aqui": "Vivo aquí",
    "trabajo_aqui": "Trabajo aquí",
    "construyo": "Construyo o invierto",
    "municipio": "Trabajo en el municipio",
    "no_dice": "Sin perfil",
}

# Orden de las tarjetas de la ficha.
FOCO = {
    "que_viene": ("construccion", "norma", "alertas", "entorno"),
    "que_se_puede_construir": ("norma", "construccion", "entorno", "alertas"),
    "impacto_entorno": ("construccion", "entorno", "norma", "alertas"),
    "riesgos_y_alertas": ("alertas", "norma", "entorno", "construccion"),
    "patrimonio": ("entorno", "norma", "construccion", "alertas"),
}
FOCO_GENERAL = ("norma", "construccion", "alertas", "entorno")

# Búsqueda web extra según el tipo ({lugar}, {comuna}, {region}, {ano}).
PISTAS = {
    "que_viene": ("Busca qué se va a construir en {lugar} (comuna de {comuna}, {region}, Chile): proyectos "
                  "inmobiliarios o de infraestructura en evaluación ambiental (SEIA), obras públicas anunciadas y el "
                  "estado del plan regulador comunal de {comuna} (actualización, consulta pública, aprobación). "
                  "Prioriza fuentes oficiales (sea.gob.cl, municipalidad, MINVU, MOP, Diario Oficial) y noticias de "
                  "{ano_anterior} y {ano}. Lista hasta 6 hechos, los más recientes primero."),
    "que_se_puede_construir": ("Busca el estado del plan regulador comunal de {comuna} ({region}, Chile) y "
                               "cambios recientes en la altura o densidad permitida en {lugar}: modificaciones, "
                               "congelamientos de permisos o seccionales de {ano_anterior} y {ano}. Lista hasta 6 hechos."),
    "impacto_entorno": ("Busca proyectos de {ano_anterior} y {ano} en {lugar} (comuna de {comuna}, Chile) que "
                        "afecten el entorno: edificios en altura, estudios de impacto vial (IMIV), nuevas vías, "
                        "estaciones o cierres de áreas verdes. Lista hasta 6 hechos."),
    "legalidad_y_reclamo": ("Busca en {comuna} ({region}, Chile) reclamos, dictámenes de Contraloría, fallos o "
                            "paralizaciones de permisos de edificación o loteos de {ano_anterior} y {ano}. "
                            "Lista hasta 6 hechos."),
    "participacion": ("Busca el calendario de participación ciudadana del plan regulador comunal de {comuna} "
                      "({region}, Chile): imagen objetivo, consulta pública, audiencias o anteproyecto, de "
                      "{ano_anterior} y {ano}. Lista hasta 6 hechos con sus fechas."),
    "patrimonio": ("Busca declaratorias de monumentos nacionales, zonas típicas o inmuebles de conservación "
                   "histórica en trámite en {comuna} ({region}, Chile), de {ano_anterior} y {ano}. Lista hasta 6 hechos."),
    "tramite": ("Busca cómo se piden en la Dirección de Obras de {comuna} ({region}, Chile) el certificado de "
                "informaciones previas (CIP) y los permisos de edificación: requisitos, costos y plazos publicados "
                "por la municipalidad. Lista hasta 6 hechos."),
}
PISTA_GENERAL = PISTAS["que_viene"]


# Lo que cada perfil quiere ver después de la respuesta a su pregunta (misma ficha, otro orden).
FOCO_PERFIL = {
    "busco_vivir": ("alertas", "entorno", "construccion", "norma"),
    "vivo_aqui": ("construccion", "alertas", "entorno", "norma"),
    "trabajo_aqui": ("construccion", "alertas", "entorno", "norma"),
    "construyo": ("norma", "construccion", "alertas", "entorno"),
    "municipio": ("alertas", "construccion", "norma", "entorno"),
}


def foco(tipo: str, perfil: str = "") -> tuple[str, ...]:
    """Primero la tarjeta que responde la pregunta (según el tipo); después, el orden del perfil."""
    base = FOCO.get(tipo, FOCO_GENERAL)
    if perfil not in FOCO_PERFIL:
        return base
    return (base[0], *[c for c in FOCO_PERFIL[perfil] if c != base[0]])


def pista(tipo: str, **lugar: str) -> str | None:
    """Instrucción de la búsqueda extra, o None si el tipo no la necesita (el radar ya cubre los riesgos)."""
    if tipo in ("fuera_de_alcance", "riesgos_y_alertas"):
        return None
    return PISTAS.get(tipo, PISTA_GENERAL).format(**lugar)
