"""Rutas JSON del tablero: ``/api/filtros``, ``/api/datos`` y ``/salud``.

Este controlador solo lee y valida parametros, llama al modelo y mapea errores a
codigos HTTP. No arma SQL, no formatea moneda y no interpreta reglas de negocio.

Mantiene una sola conexion por peticion (abierta al entrar, cerrada en
``finally``) y no guarda estado entre peticiones.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

from ..models import consultas, db

bp = Blueprint("api", __name__)

_log = logging.getLogger(__name__)

_MENSAJE_ERROR_BASE = "No se pudieron obtener los datos del tablero."
_MENSAJE_SALUD = "No se pudo conectar con la base de datos."
_SOLO_ENTEROS = re.compile(r"^\d+$")


def _ahora_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _error(codigo: str, mensaje: str, campo: str | None = None, estado: int = 400):
    cuerpo: dict[str, object] = {"codigo": codigo, "mensaje": mensaje}
    if campo is not None:
        cuerpo["campo"] = campo
    return jsonify({"error": cuerpo}), estado


def _error_parametro(campo: str, mensaje: str):
    return _error("parametro_invalido", mensaje, campo=campo, estado=400)


def _validar_parametros(anios: list[int], estados: list[str]):
    """Valida ``anio`` y ``estado`` segun la arquitectura (§5.3).

    Devuelve ``(anio, estado, respuesta_error)``. Los parametros desconocidos se
    ignoran y los vacios significan "Todos".
    """
    valores_anio = request.args.getlist("anio")
    valores_estado = request.args.getlist("estado")

    if len(valores_anio) > 1:
        return None, None, _error_parametro(
            "anio", "El parametro 'anio' no puede repetirse."
        )
    if len(valores_estado) > 1:
        return None, None, _error_parametro(
            "estado", "El parametro 'estado' no puede repetirse."
        )

    anio = None
    if valores_anio:
        texto = valores_anio[0].strip()
        if texto:
            if not _SOLO_ENTEROS.fullmatch(texto):
                return None, None, _error_parametro(
                    "anio", _mensaje_anio(anios)
                )
            valor = int(texto)
            if valor not in anios:
                return None, None, _error_parametro(
                    "anio", _mensaje_anio(anios)
                )
            anio = valor

    estado = None
    if valores_estado:
        texto = valores_estado[0].strip().upper()
        if texto:
            if texto not in estados:
                return None, None, _error_parametro(
                    "estado",
                    "El estado debe ser una UF valida o estar vacio.",
                )
            estado = texto

    return anio, estado, None


def _mensaje_anio(anios: list[int]) -> str:
    lista = ", ".join(str(anio) for anio in anios) if anios else "2016, 2017, 2018"
    return f"El año debe ser {lista} o estar vacío."


@bp.get("/api/filtros")
def filtros():
    try:
        # Una sola conexion para toda la peticion de filtros.
        with db.conexion() as conn:
            cuerpo = consultas.filtros(conn=conn)
        return jsonify(cuerpo), 200
    except Exception:
        _log.exception("Fallo al leer los filtros del tablero")
        return _error("error_base_datos", _MENSAJE_ERROR_BASE, estado=500)


@bp.get("/api/datos")
def datos():
    try:
        # Una sola conexion para validar filtros y para todas las consultas.
        with db.conexion() as conn:
            anios, estados = consultas.opciones(conn=conn)
            anio, estado, respuesta_error = _validar_parametros(anios, estados)
            if respuesta_error is not None:
                return respuesta_error
            cuerpo = consultas.datos_tablero(anio, estado, conn=conn)
        return jsonify(cuerpo), 200
    except Exception:
        _log.exception("Fallo al obtener los datos del tablero")
        return _error("error_base_datos", _MENSAJE_ERROR_BASE, estado=500)


@bp.get("/salud")
def salud():
    if db.verificar_salud():
        return (
            jsonify(
                {
                    "ok": True,
                    "base_datos": "disponible",
                    "esquema": "estrella",
                    "verificado_en": _ahora_utc(),
                }
            ),
            200,
        )
    return (
        jsonify(
            {
                "ok": False,
                "base_datos": "no_disponible",
                "mensaje": _MENSAJE_SALUD,
            }
        ),
        503,
    )
