"""Punto de entrada de Vercel: expone ``app`` para ``@vercel/python``."""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ_TABLERO = Path(__file__).resolve().parent.parent
if str(RAIZ_TABLERO) not in sys.path:
    sys.path.insert(0, str(RAIZ_TABLERO))

from app import create_app  # noqa: E402  (import despues de ajustar sys.path)

app = create_app()
