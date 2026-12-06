"""Lo que la persona declara mientras conversa con el agente del globo: hallazgos.

Una servidumbre en la escritura, una empresa que bota polvo, el aire que se pone malo de noche… El agente de
ElevenLabs (`hif/zona/voz.py`) llama a la herramienta `anotar_hallazgo` apenas la persona cuenta algo así, y cada
hallazgo vuelve como una tarjeta con **a quién acudir** y un **borrador** que la persona revisa y envía ella.

Un hallazgo es una declaración de la persona, **no un dato verificado**: la tarjeta lo dice siempre. El texto pasa
por `ocultar_datos` (RUT, correos, teléfonos) antes de mostrarse o guardarse. Solo se guarda si la persona lo pide,
como reporte de vecino anónimo de la capa Calle (`hif.calle.procesar_reporte`).
"""

from __future__ import annotations

from typing import Any

from hif.privacidad import ocultar_datos

AVISO = "Lo declaraste tú: no está verificado. Sirve para saber qué preguntar y a quién."
MAX_DESCRIPCION = 600
TRANSPARENCIA = "https://www.portaltransparencia.cl"

# tipo → etiqueta, ícono, a quién acudir, canal, url, borrador ({comuna}, {descripcion})
TIPOS: dict[str, dict[str, str]] = {
    "servidumbre": {
        "etiqueta": "Servidumbre en la propiedad", "icono": "📜",
        "titulo": "Pedir la copia de la inscripción con gravámenes y prohibiciones",
        "destinatario": "Conservador de Bienes Raíces de {comuna}", "canal": "Certificado del Conservador", "url": "",
        "borrador": ("Solicito copia de la inscripción de dominio con certificado de hipotecas, gravámenes, "
                     "prohibiciones e interdicciones del inmueble ubicado en [dirección], rol [rol], comuna de "
                     "{comuna}, incluyendo las servidumbres inscritas. Motivo: {descripcion}"),
    },
    "contaminacion": {
        "etiqueta": "Empresa que contamina", "icono": "🏭",
        "titulo": "Denunciar a la empresa ante la Superintendencia del Medio Ambiente",
        "destinatario": "Superintendencia del Medio Ambiente (SMA)", "canal": "Denuncia ciudadana",
        "url": "https://denuncia.sma.gob.cl",
        "borrador": ("Denuncio que la empresa [nombre], ubicada en [dirección o sector] de {comuna}, {descripcion}. "
                     "Lo he observado desde [fecha] en [horario]. Solicito que la SMA fiscalice si cumple su "
                     "Resolución de Calificación Ambiental y me informe del resultado."),
    },
    "aire": {
        "etiqueta": "Calidad del aire", "icono": "🌫️",
        "titulo": "Pedir los datos y el monitoreo del aire",
        "destinatario": "Seremi del Medio Ambiente de la región", "canal": "Solicitud de transparencia",
        "url": TRANSPARENCIA,
        "borrador": ("Solicito, conforme a la Ley 20.285, los registros de calidad del aire de las estaciones más "
                     "cercanas a {comuna} de los últimos 12 meses, y saber si existe un plan de monitoreo o de "
                     "descontaminación para la zona. Motivo: {descripcion}"),
    },
    "agua": {
        "etiqueta": "Agua", "icono": "💧",
        "titulo": "Preguntar por el agua: derechos, calidad o suministro",
        "destinatario": "Dirección General de Aguas (DGA) o Superintendencia de Servicios Sanitarios (SISS)",
        "canal": "Solicitud de transparencia", "url": TRANSPARENCIA,
        "borrador": ("Solicito, conforme a la Ley 20.285, información sobre [derechos de agua otorgados / calidad del "
                     "agua potable / cortes de suministro] en {comuna}. Motivo: {descripcion}"),
    },
    "obra": {
        "etiqueta": "Obra o permiso", "icono": "🏗️",
        "titulo": "Pedir el permiso de edificación de la obra",
        "destinatario": "Dirección de Obras Municipales de {comuna}", "canal": "Solicitud de transparencia",
        "url": TRANSPARENCIA,
        "borrador": ("Solicito, conforme a la Ley 20.285, copia del permiso de edificación y del anteproyecto de la "
                     "obra ubicada en [dirección], comuna de {comuna}, con su altura, destino y fecha de aprobación. "
                     "Motivo: {descripcion}"),
    },
    "riesgo": {
        "etiqueta": "Riesgo (inundación, quebrada, tsunami, volcán, relave, incendio)", "icono": "⚠️",
        "titulo": "Preguntar si el sector está en un área de riesgo",
        "destinatario": "Municipalidad de {comuna} (plan regulador y emergencias)", "canal": "Solicitud de transparencia",
        "url": TRANSPARENCIA,
        "borrador": ("Solicito, conforme a la Ley 20.285, saber si el sector de [dirección o sector], comuna de "
                     "{comuna}, está en un área de riesgo del plan regulador y qué medidas de mitigación existen. "
                     "Motivo: {descripcion}"),
    },
    "alcantarillado": {
        "etiqueta": "Alcantarillado o agua servida", "icono": "🚽",
        "titulo": "Preguntar por el alcantarillado del sector",
        "destinatario": "Superintendencia de Servicios Sanitarios (SISS)", "canal": "Reclamo o solicitud de transparencia",
        "url": "https://www.siss.gob.cl",
        "borrador": ("Solicito, conforme a la Ley 20.285, saber si el sector de [dirección o sector], comuna de "
                     "{comuna}, está dentro del territorio operacional de una empresa sanitaria y si tiene factibilidad "
                     "de alcantarillado, o qué sistema rural lo atiende. Motivo: {descripcion}"),
    },
    "ruido": {
        "etiqueta": "Ruido", "icono": "🔊",
        "titulo": "Denunciar ruido de una fuente fija",
        "destinatario": "Superintendencia del Medio Ambiente (SMA) o Municipalidad de {comuna}",
        "canal": "Denuncia ciudadana", "url": "https://denuncia.sma.gob.cl",
        "borrador": ("Denuncio ruido proveniente de [nombre o tipo de fuente: faena, local, industria], ubicada en "
                     "[dirección o sector] de {comuna}, que se escucha en [horario]. Solicito una medición conforme "
                     "al D.S. 38/2011. Motivo: {descripcion}"),
    },
    "luz": {
        "etiqueta": "Luz artificial de noche", "icono": "💡",
        "titulo": "Denunciar luz que incumple la norma lumínica",
        "destinatario": "Superintendencia del Medio Ambiente (SMA)", "canal": "Denuncia ciudadana",
        "url": "https://denuncia.sma.gob.cl",
        "borrador": ("Denuncio luminarias o avisos de [nombre o tipo: faena, empresa, letrero] en [dirección o sector] "
                     "de {comuna}, que emiten luz hacia el cielo o hacia las viviendas. Solicito que se fiscalice el "
                     "cumplimiento del D.S. 1/2022 del MMA (norma lumínica). Motivo: {descripcion}"),
    },
    "seguridad": {
        "etiqueta": "Seguridad", "icono": "🛡️",
        "titulo": "Pedir información de seguridad del sector",
        "destinatario": "Municipalidad de {comuna} (Dirección de Seguridad Pública) o Carabineros",
        "canal": "Solicitud de transparencia", "url": TRANSPARENCIA,
        "borrador": ("Solicito, conforme a la Ley 20.285, el plan comunal de seguridad pública de {comuna} y las "
                     "medidas previstas para el sector de [dirección o sector]. Motivo: {descripcion}"),
    },
    "otro": {
        "etiqueta": "Otro hallazgo", "icono": "📌",
        "titulo": "Preguntarle al municipio",
        "destinatario": "Municipalidad de {comuna}", "canal": "Solicitud de transparencia", "url": TRANSPARENCIA,
        "borrador": "Solicito, conforme a la Ley 20.285, información sobre lo siguiente en {comuna}: {descripcion}",
    },
}


def hallazgo(tipo: str, descripcion: str, comuna: str = "") -> dict[str, Any]:
    """La tarjeta de un hallazgo con su acción. Un tipo desconocido queda como «otro»."""
    t = tipo if tipo in TIPOS else "otro"
    d = TIPOS[t]
    texto = ocultar_datos(" ".join(str(descripcion or "").split()))[:MAX_DESCRIPCION]
    lugar = comuna.strip() or "[comuna]"
    relleno = {"comuna": lugar, "descripcion": texto or "[describe lo que encontraste]"}
    return {
        "tipo": t, "etiqueta": d["etiqueta"], "icono": d["icono"], "descripcion": texto, "aviso": AVISO,
        "lugar": comuna.strip(),
        "accion": {"titulo": d["titulo"], "destinatario": d["destinatario"].format(**relleno), "canal": d["canal"],
                   "url": d["url"], "borrador": d["borrador"].format(**relleno)},
    }
