"""Acceso de solo lectura al esquema estrella de Supabase.

Reglas que cumple este modulo:

- Una conexion por peticion, abierta al usarla y cerrada siempre en ``finally``.
- Solo ``SELECT`` / ``WITH`` parametrizado; el texto del usuario nunca se
  concatena al SQL.
- La cadena de conexion se lee de ``DATABASE_URL`` (entorno o ``.env`` de la raiz
  del repo) y nunca se imprime, se registra ni se devuelve.
"""

from __future__ import annotations

import os
import re
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Sequence

import psycopg2
from psycopg2.extras import RealDictCursor

# Entorno cargado una sola vez por proceso. No se conecta al importar el modulo.
_entorno_cargado = False

_ESQUEMA = "estrella"
_CONNECT_TIMEOUT = 10
_PREFIJOS_PERMITIDOS = ("SELECT", "WITH")
# Palabras de escritura que jamas deben aparecer en una consulta del tablero.
_PALABRAS_PROHIBIDAS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|MERGE|CALL|COPY)\b",
    re.IGNORECASE,
)


def _raiz_proyecto() -> Path:
    """Raiz del repositorio: tablero/app/models/db.py -> sube cuatro niveles."""
    return Path(__file__).resolve().parents[3]


def _cargar_entorno() -> None:
    """Carga el ``.env`` de la raiz del repo si existe, sin sobrescribir el entorno.

    En Vercel la variable llega por el entorno y este archivo no existe; en ese
    caso no se hace nada. Nunca se imprime el contenido del ``.env``.
    """
    global _entorno_cargado
    if _entorno_cargado:
        return
    try:
        from dotenv import load_dotenv

        candidatos = [
            _raiz_proyecto() / ".env",
            Path(__file__).resolve().parents[2] / ".env",
        ]
        for candidato in candidatos:
            if candidato.is_file():
                load_dotenv(candidato, override=False)
                break
    except Exception:  # pragma: no cover - dotenv opcional en algunos entornos
        pass
    _entorno_cargado = True


def _partes_url(url: str) -> dict[str, Any]:
    """Descompone ``DATABASE_URL`` a mano y tolera corchetes en la contrasena.

    El panel de Supabase muestra la contrasena entre corchetes
    (``...:[clave]@host...``) y psycopg2 interpreta los corchetes como una
    direccion IPv6. Aqui se quitan y se pasan parametros sueltos a psycopg2 en
    lugar de la URL cruda. La funcion no devuelve ni registra la cadena.
    """
    texto = url.strip()
    if "://" not in texto:
        raise ValueError("DATABASE_URL no tiene esquema")
    resto = texto.split("://", 1)[1]

    if "@" not in resto:
        raise ValueError("DATABASE_URL no tiene usuario y host")

    # La contrasena puede contener '@': se corta por la ultima aparicion.
    userinfo, hostparte = resto.rsplit("@", 1)

    # La base y los parametros van despues de la primera '/'.
    if "/" in hostparte:
        hostpuerto, resto_ruta = hostparte.split("/", 1)
        dbname = resto_ruta.split("?", 1)[0]
    else:  # pragma: no cover - formato inesperado
        hostpuerto, dbname = hostparte, "postgres"
    dbname = dbname.strip() or "postgres"

    if ":" in userinfo:
        usuario, contrasena = userinfo.split(":", 1)
    else:  # pragma: no cover - formato inesperado
        usuario, contrasena = userinfo, ""

    usuario = usuario.strip().strip("[]")
    contrasena = contrasena.strip().strip("[]")

    if ":" in hostpuerto:
        host, puerto = hostpuerto.rsplit(":", 1)
    else:  # pragma: no cover - formato inesperado
        host, puerto = hostpuerto, "5432"

    return {
        "host": host.strip().strip("[]"),
        "port": puerto.strip() or "5432",
        "dbname": dbname,
        "user": usuario,
        "password": contrasena,
    }


def _parametros_conexion() -> dict[str, Any]:
    _cargar_entorno()
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("Falta la variable de entorno DATABASE_URL")

    parametros = _partes_url(url)
    parametros["sslmode"] = "require"
    parametros["connect_timeout"] = _CONNECT_TIMEOUT
    parametros["application_name"] = "tablero_olist"
    return parametros


def abrir_conexion():
    """Abre una conexion nueva (una por peticion). El llamador debe cerrarla."""
    return psycopg2.connect(**_parametros_conexion())


@contextmanager
def conexion():
    """Context manager de una conexion de solo lectura.

    Se cierra siempre en ``finally``. No hay commit ni rollback: el tablero solo
    ejecuta ``SELECT``.
    """
    conn = abrir_conexion()
    try:
        yield conn
    finally:
        try:
            conn.close()
        except Exception:  # pragma: no cover - cierre defensivo
            pass


def _validar_sql(sql: str) -> str:
    limpio = (sql or "").lstrip()
    if not limpio:
        raise ValueError("SQL vacio")
    primera = limpio.split(None, 1)[0].upper()
    if primera not in _PREFIJOS_PERMITIDOS:
        raise ValueError("Solo se permiten consultas SELECT o WITH")
    # Un WITH puede envolver una escritura (CTE que borra/actualiza): se rechaza
    # cualquier palabra de escritura y las sentencias multiples.
    if ";" in limpio.rstrip().rstrip(";"):
        raise ValueError("Solo se permite una sentencia por consulta")
    if _PALABRAS_PROHIBIDAS.search(limpio):
        raise ValueError("La consulta contiene una operacion de escritura")
    return sql


def _ejecutar(conn, sql: str, parametros: Sequence[Any] | None) -> list[dict[str, Any]]:
    _validar_sql(sql)
    with conn.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(sql, tuple(parametros or ()))
        return [dict(fila) for fila in cursor.fetchall()]


def consultar(
    sql: str,
    parametros: Sequence[Any] | None = None,
    conn=None,
) -> list[dict[str, Any]]:
    """Ejecuta un ``SELECT`` parametrizado y devuelve filas como diccionarios.

    Si se pasa ``conn`` se reutiliza la conexion abierta por la peticion (una
    sola conexion para todo el JSON). Si no, se abre una conexion y se cierra al
    terminar.
    """
    if conn is not None:
        return _ejecutar(conn, sql, parametros)
    with conexion() as propia:
        return _ejecutar(propia, sql, parametros)


def consulta_escalar(
    sql: str,
    parametros: Sequence[Any] | None = None,
    conn=None,
):
    """Primer valor de la primera fila (utilidad para comprobaciones)."""
    filas = consultar(sql, parametros, conn=conn)
    if not filas:
        return None
    return next(iter(filas[0].values()))


def verificar_salud(conn=None) -> bool:
    """Comprobacion minima de solo lectura. No propaga el error original."""
    try:
        consultar(
            "SELECT 1 AS ok FROM estrella.dim_cliente LIMIT 1",
            None,
            conn=conn,
        )
        return True
    except Exception:
        return False
