"""Revisa si cambió la versión vigente de las leyes vigiladas (catálogo + VIGILANCIA_EXTRA).

    python scripts/vigilar_leyes.py                  # informe en la consola
    python scripts/vigilar_leyes.py --markdown x.md  # además escribe el informe en Markdown (lo usa el workflow)

Gasta 1 crédito de Croma por ley. Código de salida: 0 todo al día, 2 hay cambios o PDF desactualizados, 1 error.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from core import servicios, vigilancia  # noqa: E402
from core.ley_chile import url_bcn  # noqa: E402


def markdown(informe):
    lineas = [f"Revisión diaria de **{informe['revisadas']} leyes** en Ley Chile vía Croma.", ""]
    if informe["cambios"]:
        lineas += ["## Leyes que cambiaron", "", "| Ley | Versión anterior | Versión nueva | Respuestas borradas del caché |",
                   "|---|---|---|---|"]
        lineas += [f"| [Ley {c['ley']}]({url_bcn(c['norm_id'])}) | {c['antes']} | {c['ahora']} | {c['respuestas_borradas']} |"
                   for c in informe["cambios"]]
        lineas.append("")
    if informe["pdf_desactualizados"]:
        lineas += ["## PDF guardados que quedaron atrás", "",
                   "Hay que bajar la versión vigente desde Ley Chile y actualizar `data/documentos/catalogo.yaml`.", "",
                   "| Ley | Archivo | Versión del PDF | Versión vigente |", "|---|---|---|---|"]
        lineas += [f"| [Ley {p['ley']}]({url_bcn(p['norm_id'])}) | `{p['archivo']}` | {p['pdf']} | {p['vigente']} |"
                   for p in informe["pdf_desactualizados"]]
        lineas.append("")
    if informe["sin_cobertura"]:
        lineas += [f"Sin cobertura en Croma (no se pueden vigilar todavía): {', '.join('Ley ' + n for n in informe['sin_cobertura'])}.", ""]
    if informe["errores"]:
        lineas += ["Errores: " + "; ".join(f"Ley {e['ley']}: {e['error']}" for e in informe["errores"]), ""]
    if not (informe["cambios"] or informe["pdf_desactualizados"]):
        lineas.append("Todo al día.")
    return "\n".join(lineas)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--markdown", help="archivo donde escribir el informe en Markdown")
    args = p.parse_args()
    try:
        informe = vigilancia.revisar()
    except servicios.ServiceError as e:
        print(f"No se pudo vigilar: {e}")
        return 1
    texto = markdown(informe)
    print(texto)
    if args.markdown:
        Path(args.markdown).write_text(texto, encoding="utf-8")
    return 2 if informe["cambios"] or informe["pdf_desactualizados"] else 0


if __name__ == "__main__":
    sys.exit(main())
