"""Arranque local del tablero en http://localhost:5000.

Uso: ``uv run python tablero/iniciar_local.py`` desde la raiz del repositorio.
Carga el ``.env`` de la raiz (nunca lo imprime) y arranca Flask sin recargador
para no duplicar conexiones.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ_TABLERO = Path(__file__).resolve().parent
RAIZ_REPO = RAIZ_TABLERO.parent

if str(RAIZ_TABLERO) not in sys.path:
    sys.path.insert(0, str(RAIZ_TABLERO))

try:
    from dotenv import load_dotenv

    load_dotenv(RAIZ_REPO / ".env", override=False)
except Exception:  # pragma: no cover - dotenv opcional
    pass

from app import create_app  # noqa: E402  (import despues de ajustar sys.path)

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
