"""Casos policiales del CEAD y límite comunal de cada lente, para la capa «seguridad» del globo (#108).

    uv run python scripts/precargar_seguridad.py                     # las cuatro lentes
    uv run python scripts/precargar_seguridad.py estacion-central

Escribe data/lentes/<slug>/seguridad.json con:

- `cead`: tasa de casos policiales por 100 mil habitantes de la comuna, su región y el país, año por año (los
  últimos cinco años completos). Casos policiales = denuncias + detenciones en flagrancia de Carabineros y la PDI,
  todas las familias delictuales. Es la consulta del formulario «Estadísticas delictuales» del CEAD y la misma
  medida de `delitos_comunas.csv` (scripts/precargar_nacional.py, que la celda del tablero lee): el globo y el
  tablero dicen el mismo número. Una consulta por año, con pausa entre ellas.
- `limite`: el polígono de la comuna, de la División Político-Administrativa oficial (SUBDERE, IGM e INE, grupo DPA
  de IDE Chile) que sirve la IDE del MOP. Simplificado a unos 30 m para que el archivo quede chico.

Solo agregados por comuna: nada de puntos de delitos.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))

import precargar_nacional as nacional  # noqa: E402  (mismo directorio: la consulta al CEAD es la de la celda)
from precargar_acuicultura import geometria  # noqa: E402  (ArcGIS ▶ GeoJSON con anillos Esri)

from hif.lentes.capitales import PRECARGAS  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
HOY = date.today().isoformat()

# slug ▶ (código único territorial de la comuna, nombre como lo escribe el CEAD)
LENTES = {"estacion-central": ("13106", "Estación Central"), "mejillones": ("02102", "Mejillones"),
          "calbuco": ("10102", "Calbuco"), "colina": ("13301", "Colina")}
# Capitales regionales y Gran Santiago (hif/lentes/capitales.py): se piden por nombre, no corren por defecto.
CUT_Y_NOMBRE = LENTES | {s: (c["cut"], c["comuna"]) for s, c in PRECARGAS.items()}
ANOS = 5
DPA = "https://rest-sit.mop.gob.cl/arcgis/rest/services/INTEROP/SERVICIO_DPA/MapServer/1"
SIMPLIFICAR = 0.0003  # grados (~30 m)
ADVERTENCIA = ("Son casos policiales: denuncias y detenciones en flagrancia. Lo que no se denuncia no aparece, así que "
               "una tasa más baja no prueba que haya menos delitos.")


def limite(cut: str) -> tuple[dict, dict]:
    """(geometría GeoJSON, atributos) de la comuna en la DPA oficial."""
    r = httpx.get(f"{DPA}/query", headers=nacional.UA, timeout=120, params={
        "where": f"CUT_COM='{cut}'", "outFields": "CUT_REG,CUT_COM,COMUNA,PROVINCIA,REGION", "returnGeometry": "true",
        "outSR": "4326", "maxAllowableOffset": SIMPLIFICAR, "geometryPrecision": 5, "f": "json"})
    r.raise_for_status()
    features = r.json().get("features") or []
    if not features:
        raise SystemExit(f"La DPA no trae la comuna {cut}")
    g, _, _ = geometria(features[0]["geometry"])
    return g, features[0]["attributes"]


def serie(cut: str, nombre: str, ultimo: int) -> list[dict]:
    """Tasa de casos policiales de la comuna, su región y el país, de `ultimo - ANOS + 1` a `ultimo`."""
    salida = []
    for ano in range(ultimo - ANOS + 1, ultimo + 1):
        clave = str(int(cut))  # el CEAD escribe 2102, no 02102
        t = nacional._cead([(clave, nombre)], list(nacional.FAMILIAS), ano)
        if clave not in t:
            raise SystemExit(f"El CEAD no devolvió {nombre} en {ano}")
        salida.append({"ano": ano, "comuna": t[clave], "region": t.get("region"), "pais": t.get("pais")})
        print(f"  CEAD {nombre} {ano}: {t[clave]} (región {t.get('region')}, país {t.get('pais')})", flush=True)
        time.sleep(1)
    return salida


def precargar(slug: str, ultimo: int) -> Path:
    cut, nombre = CUT_Y_NOMBRE[slug]
    g, a = limite(cut)
    datos = {
        "comuna": nombre, "cut": cut, "region": a.get("REGION"), "advertencia": ADVERTENCIA,
        "cead": {
            "fuente": "CEAD · Estadísticas delictuales, casos policiales", "url": nacional.CEAD_PAGINA,
            "responsable": "Centro de Estudios y Análisis del Delito (CEAD), Subsecretaría de Prevención del Delito",
            "medida": "Tasa de casos policiales por 100 mil habitantes, todas las familias delictuales",
            "corte": f"{ultimo}-12-31", "consultado": HOY, "certeza": "oficial",
            "serie": serie(cut, nombre, ultimo)},
        "limite": {
            "fuente": "División Político-Administrativa 2018 · comunas (SUBDERE, IGM e INE, vía IDE Chile)",
            "url": DPA, "responsable": "Subsecretaría de Desarrollo Regional y Administrativo (SUBDERE)",
            "consultado": HOY, "certeza": "oficial", "simplificado_m": round(SIMPLIFICAR * 111000),
            "geometry": g},
    }
    ruta = RAIZ / "data" / "lentes" / slug / "seguridad.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"✔ {ruta.relative_to(RAIZ)} ({ruta.stat().st_size // 1024} KB)")
    return ruta


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("lentes", nargs="*", default=list(LENTES), help=", ".join(LENTES))
    p.add_argument("--ultimo", type=int, default=date.today().year - 1,
                   help="último año completo del CEAD (por omisión, el año pasado)")
    a = p.parse_args()
    for slug in a.lentes:
        precargar(slug, a.ultimo)


if __name__ == "__main__":
    main()
