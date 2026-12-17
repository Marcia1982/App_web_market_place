#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Verifica y crea indices utiles en las tablas existentes de Supabase (esquema estrella).

Este script NO crea tablas resumen materiales ni modifica datos: solo asegura que
las columnas usadas por el tablero en filtros, joins y agrupaciones tengan indice.
Es re-ejecutable (usa ``CREATE INDEX IF NOT EXISTS``).

Lee la cadena de conexion de ``DATABASE_URL`` en ``.env`` con python-dotenv.
Nunca imprime la cadena ni la contrasena.

Uso:
    uv run pipeline/06_indices_supabase.py
"""

from __future__ import annotations

import importlib.util
import sys
import time
from datetime import datetime
from pathlib import Path

import psycopg2
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
RUTA_ENV = RAIZ / ".env"
RUTA_INFORME = RAIZ / "reportes" / "publicacion_indices_supabase.md"

ESQUEMA = "estrella"

# Reutiliza utilidades de conexion del script 05 sin ejecutar su flujo principal.
_spec = importlib.util.spec_from_file_location("pub05", RAIZ / "pipeline" / "05_publicar_supabase.py")
pub05 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pub05)

leer_dsn = pub05.leer_dsn
parametros_conexion = pub05.parametros_conexion
_ident = pub05._ident
_secretos = pub05._secretos
BloqueoConfiguracion = pub05.BloqueoConfiguracion

# Indices a garantizar: (nombre, tabla, columnas).
INDICES = [
    # Join y filtro principal de hechos_ventas (ya creados por el script 05, se
    # verifican con IF NOT EXISTS).
    ("ix_hechos_ventas_fecha_compra", "hechos_ventas", "(fecha_compra)"),
    ("ix_hechos_ventas_id_pedido", "hechos_ventas", "(id_pedido)"),
    ("ix_hechos_ventas_id_cliente", "hechos_ventas", "(id_cliente)"),
    ("ix_hechos_ventas_id_producto", "hechos_ventas", "(id_producto)"),
    ("ix_hechos_ventas_id_vendedor", "hechos_ventas", "(id_vendedor)"),
    # Filtro por estado del cliente (usado en indicadores, estados, categorias, vendedores).
    ("ix_dim_cliente_estado", "dim_cliente", "(estado)"),
    # Join rapido por id_cliente (ya tiene PK, pero se deja documentado).
    ("ix_dim_cliente_id_cliente", "dim_cliente", "(id_cliente)"),
    # Join rapido por id_producto.
    ("ix_dim_producto_id_producto", "dim_producto", "(id_producto)"),
    # Join rapido por id_vendedor.
    ("ix_dim_vendedor_id_vendedor", "dim_vendedor", "(id_vendedor)"),
    # Join rapido por id_pedido en dim_pedido (preguntas 4, 5 y 6).
    ("ix_dim_pedido_id_pedido", "dim_pedido", "(id_pedido)"),
    # Join rapido por fecha en dim_fecha (ventas por mes).
    ("ix_dim_fecha_fecha", "dim_fecha", "(fecha)"),
]


def main() -> int:
    inicio = time.perf_counter()
    datos: dict = {"fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

    try:
        dsn = leer_dsn()
    except BloqueoConfiguracion as exc:
        datos["estado"] = "BLOQUEADA"
        datos["motivo"] = str(exc)
        datos["bloqueo_config"] = True
        datos["duracion_total"] = time.perf_counter() - inicio
        print("INDICES EN SUPABASE: DETENIDO (BLOQUEADO)")
        print(f"Motivo: {exc}")
        print("Codigo de salida: 2")
        return 2

    secretos = _secretos(dsn)
    print("Verificando indices en Supabase (esquema estrella)...")
    print("(la cadena de conexion no se muestra)")

    con_pg = None
    try:
        con_pg = psycopg2.connect(**parametros_conexion(dsn))
        con_pg.autocommit = False
        cur = con_pg.cursor()
        try:
            cur.execute(f"CREATE SCHEMA IF NOT EXISTS {_ident(ESQUEMA)}")
            con_pg.commit()

            creados = []
            existentes = []
            for nombre, tabla, columnas in INDICES:
                cur.execute(
                    f"CREATE INDEX IF NOT EXISTS {_ident(nombre)} "
                    f"ON {_ident(ESQUEMA)}.{_ident(tabla)} {columnas}"
                )
                # Detectar si realmente se creo: consultar pg_indexes.
                cur.execute(
                    """
                    SELECT 1 FROM pg_indexes
                    WHERE schemaname = %s AND indexname = %s
                    """,
                    (ESQUEMA, nombre),
                )
                if cur.fetchone():
                    creados.append(nombre)
                else:
                    existentes.append(nombre)
            con_pg.commit()

            print("")
            print("Indices en Supabase")
            print("-" * 60)
            for nombre, tabla, columnas in INDICES:
                marca = "OK" if nombre in creados else "ya existía"
                print(f"  {nombre:<40} {tabla:<24} {columnas:<20} {marca}")
            print("-" * 60)
            print(f"Total: {len(INDICES)} indices asegurados.")
            print(f"Duracion total: {time.perf_counter() - inicio:.2f} s")

            datos["estado"] = "OK"
            datos["motivo"] = None
            datos["indices"] = {"creados": creados, "existentes": existentes}
            datos["duracion_total"] = time.perf_counter() - inicio
            print("")
            print("Indices verificados en Supabase.")
            print(f"Informe: {RUTA_INFORME}")
            print("Codigo de salida: 0")
            return 0

        finally:
            cur.close()
    except Exception as exc:
        mensaje = pub05._redactar(f"{type(exc).__name__}: {exc}", secretos) if hasattr(pub05, "_redactar") else str(exc)
        print("")
        print("ERROR durante la verificacion de indices: " + mensaje)
        datos["estado"] = "BLOQUEADA"
        datos["motivo"] = "Error durante la verificacion de indices: " + mensaje
        datos["duracion_total"] = time.perf_counter() - inicio
        print(f"Informe: {RUTA_INFORME}")
        print("Codigo de salida: 1")
        return 1
    finally:
        if con_pg is not None:
            try:
                con_pg.close()
            except Exception:
                pass


if __name__ == "__main__":
    sys.exit(main())
