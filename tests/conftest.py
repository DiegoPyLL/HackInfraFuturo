"""Fixtures compartidas de los tests."""
from __future__ import annotations

import pytest

# Las lentes de la demo con las que se escribieron los tests de «lejos de toda precarga» (Buin, Punta Arenas).
# Las capitales y el Gran Santiago agregan precargas cerca de esos lugares; esos tests las dejan fuera.
PRECARGAS_BASE = ("calbuco", "colina", "estacion-central", "mejillones")


@pytest.fixture
def solo_precargas_base(monkeypatch):
    from hif.zona import lentes
    todas = lentes.precargas()
    base = {s: p for s, p in todas.items() if s in PRECARGAS_BASE}
    monkeypatch.setattr(lentes, "precargas", lambda: base)
    return base


@pytest.fixture(autouse=True)
def almacen_de_prueba(tmp_path, monkeypatch):
    """Cada prueba escribe en su propio almacén (hif/almacen.py), nunca en data/almacen.sqlite."""
    monkeypatch.setenv("ALMACEN_DB", str(tmp_path / "almacen.sqlite"))
    # …y su propia bitácora de consultas (hif/consultas.py), nunca data/consultas.sqlite
    monkeypatch.setenv("CONSULTAS_DB", str(tmp_path / "consultas.sqlite"))
    monkeypatch.setenv("CONSULTAS_SAL", "sal-de-prueba")
    # …y sus propias llaves de la API (hif/llaves.py), nunca data/llaves.sqlite ni las del entorno
    monkeypatch.setenv("LLAVES_DB", str(tmp_path / "llaves.sqlite"))
    monkeypatch.setenv("API_LLAVES", "")
    monkeypatch.setenv("API_LLAVES_FIJAS", "")
    monkeypatch.setenv("MONITORES_CADA_H", "0")  # la app no sale a Firecrawl a traer los monitores (hif/monitores.py)
    # El respaldo de la IA (Gemini, hif/zona/llm.py): ninguna prueba lo usa sin pedirlo (sería salir a la red con la
    # llave del .env), y el aviso «Mistral está caído» de una prueba no pasa a la siguiente.
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    # Supabase (hif/services/supabase.py): ninguna prueba copia a la base real del .env. La que lo prueba pone las
    # suyas y reemplaza `insertar`.
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "")
    from hif.zona import llm, voz
    monkeypatch.setattr(llm, "_mistral_caido", "")
    # La voz pregunta el saldo de ElevenLabs (hif/zona/voz.py · con_saldo): ninguna prueba sale a la red por eso.
    monkeypatch.setattr(voz, "con_saldo", lambda: True)
