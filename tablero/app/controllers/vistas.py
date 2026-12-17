"""Ruta HTML del tablero. No consulta la base de datos."""

from __future__ import annotations

from flask import Blueprint, render_template
from jinja2 import TemplateNotFound

bp = Blueprint("vistas", __name__)

# Mientras el frontend no entregue ``index.html``, la ruta responde un HTML
# minimo para poder probar el backend. Cuando la plantilla exista, esta rama deja
# de ejecutarse.
_HTML_TEMPORAL = """<!doctype html>
<html lang="es">
<head><meta charset="utf-8"><title>Tablero Olist</title></head>
<body>
<h1>Tablero Olist</h1>
<p>La pagina del tablero aun no tiene plantilla. El backend JSON ya esta disponible en <code>/api/datos</code> y el estado en <code>/salud</code>.</p>
</body>
</html>"""


@bp.get("/")
def index():
    try:
        return render_template("index.html", titulo="Tablero Olist", moneda="BRL")
    except TemplateNotFound:
        return (
            _HTML_TEMPORAL,
            200,
            {"Content-Type": "text/html; charset=utf-8"},
        )
