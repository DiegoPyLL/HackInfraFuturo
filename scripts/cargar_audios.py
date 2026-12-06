"""Carga en lote los audios de prueba de la capa Calle (issue #38): los 20 a 30 que graba el equipo para la demo.

    python scripts/cargar_audios.py audios/reportes.csv            # transcribe con ElevenLabs (gasta créditos)
    python scripts/cargar_audios.py audios/reportes.csv --sin-voz  # usa la columna `texto`; no llama a ElevenLabs
    python scripts/cargar_audios.py audios/reportes.csv --probar   # muestra la clasificación sin guardar nada
    python scripts/cargar_audios.py --borrar-demo                 # después de la demo: quita los reportes de demostración

Todos los reportes que carga este script quedan marcados como **de demostración** (`ejemplo: true`): el mapa y la
herramienta reportes_vecinos lo dicen. El guion listo para cargar sin grabar está en docs/demo/reportes-calle.csv
(ver docs/demo/reportes-calle.md). Las grabaciones van en audios/, que no se versiona.

El CSV (UTF-8, con encabezado) tiene una fila por reporte. Columnas:
    archivo     ruta del audio, relativa al CSV (opcional si hay `texto`)
    texto       transcripción ya hecha: si viene, no se llama a ElevenLabs (con --sin-voz es obligatoria)
    lat, lon    coordenadas (opcional)
    direccion   se geocodifica con Nominatim y se descarta (opcional)
    proyecto    id del proyecto (opcional)
    lente       ciudad, industria o mar (opcional; si no viene, la del proyecto o la que sugiera el texto)
Cada fila necesita audio o texto, y lat+lon, dirección o proyecto.
Igual que en la web: el audio no se guarda, la dirección tampoco y el texto se guarda anonimizado.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hif import calle  # noqa: E402


def _num(v: str | None) -> float | None:
    v = (v or "").strip().replace(",", ".")
    return float(v) if v else None


def borrar_demo() -> tuple[int, int]:
    """Quita del archivo de reportes los de demostración (`ejemplo: true`) y deja el resto. Devuelve (quitados, quedan)."""
    if not calle.REPORTES.exists():
        return 0, 0
    lineas = calle.REPORTES.read_text(encoding="utf-8").splitlines()
    quedan = []
    for linea in lineas:
        try:
            if json.loads(linea).get("ejemplo"):
                continue
        except ValueError:
            pass  # una línea dañada no es de demostración: se deja como está
        quedan.append(linea)
    calle.REPORTES.write_text("".join(x + "\n" for x in quedan), encoding="utf-8")
    return len(lineas) - len(quedan), len(quedan)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("csv", type=Path, nargs="?")
    p.add_argument("--sin-voz", action="store_true", help="no transcribir: usar la columna texto")
    p.add_argument("--probar", action="store_true", help="no guardar: solo mostrar el resultado")
    p.add_argument("--borrar-demo", action="store_true", help="quitar los reportes de demostración y salir")
    a = p.parse_args()
    if a.borrar_demo:
        quitados, quedan = borrar_demo()
        print(f"Se quitaron {quitados} reportes de demostración; quedan {quedan} en {calle.REPORTES}.")
        return 0
    if a.csv is None:
        p.error("falta el CSV (o usa --borrar-demo)")

    ok = fallas = 0
    with a.csv.open(encoding="utf-8-sig", newline="") as f:
        for n, fila in enumerate(csv.DictReader(f), start=2):
            texto = (fila.get("texto") or "").strip()
            archivo = (fila.get("archivo") or "").strip()
            audio, nombre = None, "audio.webm"
            if archivo:
                ruta = (a.csv.parent / archivo).resolve()
                if not ruta.is_file():
                    print(f"línea {n}: no existe {ruta}")
                    fallas += 1
                    continue
                audio, nombre = ruta.read_bytes(), ruta.name
            if a.sin_voz and not texto:
                print(f"línea {n}: --sin-voz necesita la columna texto")
                fallas += 1
                continue
            try:
                r = calle.procesar_reporte(
                    audio=audio, nombre_archivo=nombre, texto=texto or None,
                    lat=_num(fila.get("lat")), lon=_num(fila.get("lon")),
                    direccion=fila.get("direccion"), id_proyecto=(fila.get("proyecto") or "").strip() or None,
                    lente=(fila.get("lente") or "").strip() or None, guardar=not a.probar, ejemplo=True)
            except calle.ReporteInvalido as e:
                print(f"línea {n}: {e}")
                fallas += 1
                continue
            ok += 1
            p_ = r["proyecto"]
            cerca = f"{p_['nombre']} (~{p_['distancia_m']} m)" if p_ else "sin proyecto cercano"
            print(f"línea {n}: {r['lente']} · {r['tema_etiqueta']} · {r['gravedad']} · {cerca} · «{r['texto'][:70]}»")
    print(f"\n{ok} reportes {'revisados' if a.probar else 'guardados en ' + str(calle.REPORTES)}, {fallas} con error.")
    return 1 if fallas else 0


if __name__ == "__main__":
    raise SystemExit(main())
