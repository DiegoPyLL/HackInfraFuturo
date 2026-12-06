"""Redacta el borrador de solicitud de transparencia a Sernapesca para la lente «Mar» de Lo que viene (issue #36).

    python scripts/redactar_solicitud_sernapesca.py calbuco --area Caicaén
    python scripts/redactar_solicitud_sernapesca.py calbuco --centro -41.77,-73.13 --radio-km 3

Sernapesca no publica las INFA (informes ambientales del fondo marino) por centro, solo boletines regionales. Este
script arma la pregunta que falta: toma de data/lentes/<slug>/ los centros de salmónidos cercanos (al área protegida
`--area` o al punto `--centro`), con su código, titular y ubicación, y escribe una acción en acciones.json con el
formato `accion` del contrato de respuesta ({titulo, destinatario, borrador}) más pasos, plazos, base legal y advertencias.

Nunca envía nada: deja [TU NOMBRE] y [TU DIRECCIÓN] para que la persona los complete en el Portal de Transparencia.
La plantilla, los pasos y los plazos son los ya verificados en laleyclara/config/transparencia.yaml (un test
comprueba que sigan siendo iguales); los arts. 11 e), 13, 20 y 21 se verificaron el 5-dic-2026 en el PDF oficial
de la Ley 20.285 que está en laleyclara/data/documentos/.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

from precargar_areas_protegidas import distancia_km  # mismo directorio scripts/

RAIZ = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")

ID_ACCION = "transparencia-sernapesca-infa"
ORGANISMO = "Servicio Nacional de Pesca y Acuicultura (Sernapesca)"
LEY = "Ley N° 20.285, sobre Acceso a la Información Pública"
URL_LEY = "https://bcn.cl/gPKjtt"
PORTAL = {"texto": "Portal de Transparencia", "url": "https://www.portaltransparencia.cl"}
DESDE = 2015
EMPRESA = re.compile(r"\b(S\.?\s?A\.?|SPA|LTDA\.?|LIMITADA|E\.?I\.?R\.?L\.?|SOCIEDAD|CIA\.?|COMPA[ÑN][IÍ]A|"
                     r"COOPERATIVA|ASOCIACI[OÓ]N|SINDICATO|SIND\.|CORPORACI[OÓ]N|FUNDACI[OÓ]N|UNIVERSIDAD|INSTITUTO|"
                     r"COMUNIDAD|S\.?\s?C\.?|INC\.?)(?=\W|$)", re.IGNORECASE)
PERSONA = "titular persona natural"
AVISO_PERSONA = ("Algún centro tiene como titular a una persona natural: el borrador no la nombra, porque el código "
                 "del centro basta para identificarlo (Ley 19.628, modificada por la Ley 21.719).")

# Iguales a laleyclara/config/transparencia.yaml (verificados contra la Ley 20.285 y el CPLT).
PLANTILLA = """A: {organismo}

Yo, [TU NOMBRE], con domicilio en [TU DIRECCIÓN], en ejercicio del derecho de acceso a la información pública que establece la {ley}, solicito la siguiente información:

{solicitud}

Solicito recibir la información en formato electrónico.

[TU NOMBRE]"""
PLAZOS = [
    "El organismo tiene un plazo máximo de 20 días hábiles para responder.",
    "Ese plazo puede extenderse de forma excepcional por 10 días hábiles más, y deben avisarte.",
    "Si no responden a tiempo o niegan la información, puedes reclamar ante el Consejo para la Transparencia "
    "dentro de 15 días desde que vence el plazo o desde que te notifican la negativa.",
]
PASOS = [
    "Revisa el borrador y ajústalo si hace falta. Lo que viene no envía nada.",
    "Entra al Portal de Transparencia y elige el organismo al que vas a preguntar.",
    "Completa tus datos de identificación directamente en el portal, no en esta app.",
    "Pega el texto de tu solicitud, envíala y guarda el número de ingreso que te entreguen.",
]
BASE_LEGAL = [
    {"norma": "Ley 20.285", "articulo": "12", "sobre": "qué debe contener la solicitud", "url": URL_LEY},
    {"norma": "Ley 20.285", "articulo": "13", "sobre": "derivación si el organismo no tiene la información", "url": URL_LEY},
    {"norma": "Ley 20.285", "articulo": "11, letra e)", "sobre": "principio de divisibilidad", "url": URL_LEY},
    {"norma": "Ley 20.285", "articulo": "14", "sobre": "plazo de 20 días hábiles, prorrogable por 10", "url": URL_LEY},
    {"norma": "Ley 20.285", "articulo": "20", "sobre": "oposición de terceros", "url": URL_LEY},
    {"norma": "Ley 20.285", "articulo": "24", "sobre": "reclamo ante el Consejo para la Transparencia", "url": URL_LEY},
]
ADVERTENCIAS = [
    "Las empresas pueden oponerse. Sernapesca debe avisarles dentro de 2 días hábiles y ellas tienen 3 días hábiles "
    "para oponerse por escrito. Si se oponen, Sernapesca no puede entregar esa parte salvo que el Consejo para la "
    "Transparencia resuelva lo contrario (Ley 20.285, art. 20).",
    "La solicitud va acotada a centros con su código y a años concretos, porque la ley permite negar los "
    "requerimientos de carácter genérico referidos a un elevado número de actos (art. 21, N° 1, letra c).",
    "Pide datos ambientales y sanitarios, no comerciales: la ley también permite reservar lo que afecte derechos "
    "de carácter comercial o económico (art. 21, N° 2).",
]
POR_QUE = ("Sernapesca no publica los resultados de las INFA por centro: solo boletines con porcentajes por región. "
           "Fuente: https://www.sernapesca.cl/noticias/sernapesca-publica-nuevo-boletin-ambiental-con-evaluacion-de-"
           "los-informes-ambientales-infas/")


def cargar(ruta: Path) -> list[dict]:
    return json.loads(ruta.read_text(encoding="utf-8"))["features"] if ruta.exists() else []


def centros_cercanos(concesiones: list[dict], geo: dict, radio_km: float) -> list[dict]:
    """Concesiones de salmónidos otorgadas cuyo punto representativo está a `radio_km` o menos de `geo`."""
    salida = []
    for f in concesiones:
        p = f["properties"]
        if not p.get("salmonidos") or p.get("estado_lente") != "otorgada" or p.get("lat") is None:
            continue
        d = distancia_km(p["lon"], p["lat"], geo)
        if d <= radio_km:
            salida.append({"codigo": str(p.get("N_CODIGOCENTRO") or "").split(".")[0], "titular": titular(p.get("TITULAR")),
                           "ubicacion": p.get("TOPONIMIO"), "comuna": p.get("COMUNA"), "distancia_km": round(d, 2),
                           "sma_sancionatorios": [s["expediente"] for s in p.get("sma_sancionatorios", [])]})
    return sorted(salida, key=lambda c: c["distancia_km"])


def titular(nombre: str | None) -> str:
    """Las empresas van con su razón social; a una persona natural no se la nombra (Ley 19.628 y 21.719)."""
    if not nombre:
        return "titular sin informar"
    return nombre if EMPRESA.search(nombre) else PERSONA


def referencia_area(area: dict, radio_km: float) -> str:
    resol = re.match(r"RE\s*N°\s*(\d+)\s*/\s*(\d{4})", area["atributos"].get("RESOLUCION") or "")
    if area["tipo"].startswith("Humedal urbano") and resol:
        return (f"a menos de {radio_km:g} km del humedal urbano {area['nombre']}, declarado por la Resolución Exenta "
                f"N° {resol[1]} de {resol[2]} del Ministerio del Medio Ambiente")
    return f"a menos de {radio_km:g} km del área protegida «{area['nombre']}» ({area['tipo']})"


CONECTORES = {"de", "del", "la", "las", "los", "el", "al", "y", "en", "a", "con", "por", "sur", "norte", "este",
              "oeste", "noreste", "noroeste", "sureste", "suroeste"}


def _titulo(texto: str) -> str:
    """«SUR DE PUNTA CAICAÉN, ISLA CALBUCO» ▶ «Sur de Punta Caicaén, Isla Calbuco» (el primer término va con mayúscula)."""
    palabras = texto.lower().split()
    return " ".join(w if i and w.strip(",") in CONECTORES else w.capitalize() for i, w in enumerate(palabras))


def redactar(centros: list[dict], referencia: str, desde: int = DESDE) -> str:
    lista = "\n".join(f"- Código de centro {c['codigo']}: {c['titular']}, {_titulo(c['ubicacion'] or 'sin ubicación')}."
                      for c in centros)
    comunas = sorted({_titulo(c["comuna"]) for c in centros if c.get("comuna")})
    donde = f"en la comuna de {comunas[0]}" if len(comunas) == 1 else "en las comunas de " + ", ".join(comunas)
    solicitud = f"""Respecto de los siguientes centros de cultivo de salmónidos, ubicados {donde}, {referencia}:

{lista}

Para cada uno de esos centros, desde el 1 de enero de {desde} hasta la fecha de esta solicitud:

1. Los resultados de sus Informes Ambientales (INFA): fecha de muestreo y condición (aeróbica o anaeróbica), con copia del informe o del acto que lo evaluó.
2. Las mortalidades informadas a Sernapesca, por año.
3. Los antimicrobianos y antiparasitarios utilizados, por ciclo productivo, con su principio activo y cantidad.
4. Las fiscalizaciones de Sernapesca a esos centros y su resultado, incluidas las denuncias o sanciones que hayan originado.

Si Sernapesca no tiene parte de esta información, pido que derive la solicitud al organismo que la tenga, conforme al artículo 13 de la Ley N° 20.285. Si alguna parte debe reservarse, pido que se entregue el resto, conforme al principio de divisibilidad (artículo 11, letra e). Cuando la información exista en planilla (CSV o Excel), pido recibirla en ese formato."""
    return PLANTILLA.format(organismo=ORGANISMO, ley=LEY, solicitud=solicitud)


def guardar_accion(carpeta: Path, accion: dict) -> Path:
    """Agrega o reemplaza la acción (por su id) en acciones.json, sin tocar las demás."""
    ruta = carpeta / "acciones.json"
    acciones = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else []
    acciones = [a for a in acciones if a.get("id") != accion["id"]] + [accion]
    ruta.write_text(json.dumps(acciones, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    grupo = ap.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--area", help="nombre de un área de areas_protegidas.geojson, por ejemplo Caicaén")
    grupo.add_argument("--centro", help="lat,lon")
    ap.add_argument("--radio-km", type=float, default=2.0)
    ap.add_argument("--desde", type=int, default=DESDE, help="primer año pedido")
    args = ap.parse_args()

    carpeta = RAIZ / "data" / "lentes" / args.slug
    concesiones = cargar(carpeta / "concesiones_acuicultura.geojson")
    if not concesiones:
        sys.exit(f"Falta {carpeta / 'concesiones_acuicultura.geojson'}: corre antes scripts/precargar_acuicultura.py")

    if args.area:
        areas = [f for f in cargar(carpeta / "areas_protegidas.geojson")
                 if f["properties"]["nombre"].casefold() == args.area.casefold()]
        if not areas:
            sys.exit(f"No hay un área llamada «{args.area}» en areas_protegidas.geojson")
        area = areas[0]["properties"]
        geo = areas[0]["geometry"]
        referencia = referencia_area(area, args.radio_km)
        lugar = (f"del humedal urbano {area['nombre']}" if area["tipo"].startswith("Humedal urbano")
                 else f"de «{area['nombre']}»")
        titulo = f"Pedir a Sernapesca el estado ambiental de las salmoneras cerca {lugar}"
    else:
        lat, lon = (float(v) for v in args.centro.split(","))
        geo = {"type": "Point", "coordinates": [lon, lat]}
        referencia = f"a menos de {args.radio_km:g} km de mi domicilio"
        titulo = "Pedir a Sernapesca el estado ambiental de las salmoneras cercanas"

    centros = centros_cercanos(concesiones, geo, args.radio_km)
    if not centros:
        sys.exit("No hay concesiones de salmónidos otorgadas en ese radio: no hay nada que pedir.")

    accion = {
        "id": ID_ACCION, "titulo": titulo, "destinatario": ORGANISMO,
        "borrador": redactar(centros, referencia, args.desde),
        "portal": PORTAL, "pasos": PASOS, "plazos": PLAZOS, "base_legal": BASE_LEGAL,
        "advertencias": ADVERTENCIAS + ([AVISO_PERSONA] if any(c["titular"] == PERSONA for c in centros) else []),
        "por_que": POR_QUE, "centros": centros, "certeza_dato_faltante": "?",
        "fuente_datos": "SUBPESCA (concesiones) y MMA (áreas protegidas), en data/lentes/" + args.slug,
        "generado": date.today().isoformat(),
    }
    ruta = guardar_accion(carpeta, accion)
    print(accion["borrador"])
    print(f"\n{len(centros)} centros · guardado en {ruta.relative_to(RAIZ)} (id {ID_ACCION})")


if __name__ == "__main__":
    main()
