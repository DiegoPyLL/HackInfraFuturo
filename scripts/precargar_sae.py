"""Precarga los cupos y las vacantes de cada colegio, del Sistema de Admisión Escolar (SAE) del MINEDUC.

    uv run python scripts/precargar_sae.py                    # baja el RAR más reciente de datosabiertos.mineduc.cl
    uv run python scripts/precargar_sae.py --desde SAE_2025.rar   # o un RAR ya descargado
    uv run python scripts/precargar_sae.py --sin-nombres      # sin bajar el Directorio Oficial (solo RBD)

Lee el archivo A1 («Oferta de establecimientos, etapa regular»): una fila por colegio y curso con sus cupos totales y
sus vacantes. Deja una fila por colegio en `data/comunas/sae.csv` (versionado: el sitio público lo lee sin red) y la
fuente en `data/comunas/sae.json`. Lo usa «Tu cuadra» (hif/zona/capacidad.py).

Ojo con lo que es: solo colegios que reciben aporte del Estado (municipales, de Servicios Locales, particulares
subvencionados y de administración delegada); los particulares pagados no están. Y son las vacantes que se ofrecieron
al empezar el proceso de admisión, no los cupos que quedan hoy.

Sin dependencias nuevas: el RAR se abre con bsdtar (el `tar` de Windows 10+ sirve), igual que precargar_nacional.py.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
import precargar_nacional as nacional  # noqa: E402  (reutiliza bajar(), el abridor de RAR y el Directorio Oficial)

PAGINA = "https://datosabiertos.mineduc.cl/sistema-de-admision-escolar-sae/"
DESTINO = RAIZ / "data" / "comunas"
CAMPOS = ("rbd", "nombre", "dependencia", "lat", "lon", "cupos", "vacantes", "vac_parvularia", "vac_basica", "vac_media")


def _abrir_a1(rar: Path) -> tuple[str, str]:
    """(texto del CSV A1, nombre del archivo dentro del RAR)."""
    abridor = nacional._abridor_rar()
    if not abridor:
        raise SystemExit("Falta bsdtar o unrar para abrir el RAR del MINEDUC.")
    herramienta, es_bsdtar = abridor
    with tempfile.TemporaryDirectory() as tmp:
        orden = [herramienta, "-xf", str(rar), "--include", "A1_*"] if es_bsdtar else [herramienta, "x", str(rar), "A1_*"]
        subprocess.run(orden, cwd=tmp, check=True, capture_output=True)
        csvs = sorted(Path(tmp).glob("A1_*.csv"))
        if not csvs:
            raise SystemExit("El RAR no trae el archivo A1 (oferta de establecimientos, etapa regular).")
        return csvs[0].read_text(encoding="latin-1"), csvs[0].name


def _numero(texto: str | None) -> float:
    try:
        return float(str(texto or "0").replace(",", "."))
    except ValueError:
        return 0.0


def resumir(texto: str) -> list[dict[str, object]]:
    """Una fila por colegio (RBD): cupos y vacantes sumados, y las vacantes por ciclo."""
    colegios: dict[str, dict[str, object]] = {}
    for r in csv.DictReader(io.StringIO(texto), delimiter=";"):
        rbd = (r.get("rbd") or "").strip()
        lat, lon = _numero(r.get("lat")), _numero(r.get("lon"))
        if not rbd or not lat or not lon:
            continue
        c = colegios.setdefault(rbd, {"rbd": rbd, "nombre": "", "dependencia": "", "lat": round(lat, 6), "lon": round(lon, 6),
                                      "cupos": 0, "vacantes": 0, "vac_parvularia": 0, "vac_basica": 0, "vac_media": 0})
        vacantes = int(_numero(r.get("vacantes")))
        c["cupos"] = int(c["cupos"]) + int(_numero(r.get("cupos_totales")))  # type: ignore[arg-type]
        c["vacantes"] = int(c["vacantes"]) + vacantes  # type: ignore[arg-type]
        nivel = int(_numero(r.get("cod_nivel")))  # −1 prekínder, 0 kínder, 1 a 8 básica, 9 a 12 media
        ciclo = "vac_parvularia" if nivel <= 0 else "vac_basica" if nivel <= 8 else "vac_media"
        c[ciclo] = int(c[ciclo]) + vacantes  # type: ignore[arg-type]
    return sorted(colegios.values(), key=lambda c: int(str(c["rbd"])))


def _nombres() -> dict[str, tuple[str, str]]:
    """{RBD: (nombre, dependencia)} del Directorio Oficial de Establecimientos del MINEDUC."""
    texto, _ = nacional._directorio_csv(None)
    salida = {}
    for r in csv.DictReader(io.StringIO(texto), delimiter=";"):
        if r.get("RBD"):
            salida[str(int(_numero(r["RBD"])))] = ((r.get("NOM_RBD") or "").strip().title(),
                                                   nacional.DEPENDENCIA.get(str(r.get("COD_DEPE2") or "").strip(), ""))
    return salida


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--desde", type=Path, help="RAR del SAE ya descargado")
    p.add_argument("--sin-nombres", action="store_true", help="no bajar el Directorio Oficial para los nombres")
    a = p.parse_args()
    if a.desde:
        rar, url = a.desde, a.desde.name
        texto, archivo = _abrir_a1(rar)
    else:
        pagina = nacional.bajar(PAGINA).decode("utf-8", "replace")
        rars = sorted(set(re.findall(r'href="([^"]+SAE[^"]+\.rar)"', pagina, re.I)),
                      key=lambda u: re.findall(r"(20\d\d)", u.rsplit("/", 1)[-1])[-1])
        url = rars[-1]
        with tempfile.TemporaryDirectory() as tmp:
            rar = Path(tmp) / "sae.rar"
            rar.write_bytes(nacional.bajar(url))
            texto, archivo = _abrir_a1(rar)
    filas = resumir(texto)
    if not a.sin_nombres:
        try:
            nombres = _nombres()
            for f in filas:
                f["nombre"], f["dependencia"] = nombres.get(str(f["rbd"]), ("", ""))
        except (SystemExit, Exception) as exc:  # noqa: BLE001  (sin nombres el archivo sirve igual)
            print(f"Sin nombres de colegios (no se pudo leer el Directorio Oficial: {exc})")
    anios = re.findall(r"(20\d\d)", archivo)
    DESTINO.mkdir(parents=True, exist_ok=True)
    with (DESTINO / "sae.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(filas)
    meta = {"fuente": f"MINEDUC · Sistema de Admisión Escolar, oferta de la etapa regular (admisión {anios[-1] if anios else ''})".strip(),
            "url": PAGINA, "archivo": archivo, "origen": str(url), "responsable": "Ministerio de Educación (MINEDUC)",
            "admision": anios[-1] if anios else "", "leido": date.today().isoformat(), "colegios": len(filas),
            "cupos": sum(int(f["cupos"]) for f in filas), "vacantes": sum(int(f["vacantes"]) for f in filas),
            "nota": "Solo colegios que reciben aporte del Estado. Vacantes ofrecidas al empezar el proceso de admisión, "
                    "no los cupos que quedan hoy."}
    (DESTINO / "sae.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(filas)} colegios · {meta['cupos']:,} cupos · {meta['vacantes']:,} vacantes ▶ {DESTINO / 'sae.csv'}")


if __name__ == "__main__":
    main()
