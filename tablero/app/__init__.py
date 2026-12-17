"""Fabrica de la aplicacion Flask del tablero analitico Olist."""

from __future__ import annotations

import logging
from flask import Flask, jsonify, request

# Logs a consola para trazabilidad de tiempos de consulta (entrega de velocidad).
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

def create_app(
    template_folder: str = "views/templates",
    static_folder: str = "static",
) -> Flask:
    """Crea la app MVC con los blueprints ``vistas`` y ``api``.

    Las carpetas de plantillas y estaticos se resuelven a partir de la carpeta de
    este paquete (``tablero/app``), por lo que funciona igual en local y en
    Vercel, sin depender del directorio de trabajo.
    """
    app = Flask(
        __name__,
        template_folder=template_folder,
        static_folder=static_folder,
        static_url_path="/static",
    )

    # JSON legible en espanol y sin reordenar las llaves del contrato.
    app.json.sort_keys = False
    app.json.ensure_ascii = False

    # Los valores del tablero llegan redondeados desde el modelo.
    app.config["JSON_AS_ASCII"] = False

    from .controllers.api import bp as api_bp
    from .controllers.vistas import bp as vistas_bp

    app.register_blueprint(vistas_bp)
    app.register_blueprint(api_bp)

    @app.errorhandler(404)
    def no_encontrado(_error):
        if request.path.startswith("/api/"):
            return (
                jsonify(
                    {
                        "error": {
                            "codigo": "no_encontrado",
                            "mensaje": "Ruta no encontrada.",
                        }
                    }
                ),
                404,
            )
        return "Ruta no encontrada.", 404

    return app
