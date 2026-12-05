"""Abre La Ley Clara con «Investiga tu caso» simulado: para ensayar la demo sin gastar IA ni créditos.

    python scripts/ensayar_investigar.py          # http://localhost:8598/investigar

El flujo (tests/flujo_simulado.py) hace una pregunta, "investiga" con pausas y entrega un resultado de ejemplo.
El secretario habla con la voz del navegador (elige «Voz del navegador» en el cuadro).
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PUERTO = 8598

if __name__ == "__main__":
    sys.path.insert(0, str(RAIZ / "tests"))
    sys.path.insert(0, str(RAIZ))
    import flujo_simulado
    from streamlit.web.cli import main

    boveda = flujo_simulado.instalar()
    print(f"Bóveda simulada en {boveda}. Abre http://localhost:{PUERTO}/investigar")
    sys.argv = ["streamlit", "run", str(RAIZ / "app.py"), "--server.headless", "true", "--server.port", str(PUERTO)]
    sys.exit(main())
