#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Crea tablas resumen en el esquema ``estrella`` de Supabase para acelerar el tablero.

Re-ejecutable: cada tabla resumen se elimina (``DROP TABLE IF EXISTS``), se vuelve
a crear y se carga por completo. Lee de ``olist.duckdb`` (solo lectura) y escribe
en Supabase con ``sslmode=require``. Nunca imprime la cadena de conexion.

Tablas resumen creadas (todas en ``estrella``):

- resumen_items_anio_estado   : ventas, flete y pedidos distintos por (anio, estado).
- resumen_ventas_mensual      : ventas, flete y pedidos distintos por (anio, mes, estado).
- resumen_categorias          : ventas y pedidos distintos por (anio, estado, categoria).
- resumen_pedidos             : una fila por pedido con anio, estado, tipo de pago,
                                dias de entrega, entrega tardia y calificacion.

Cada tabla lleva indice sobre las columnas de filtro (anio, estado) para que las
consultas del tablero no tengan que recorrer ``hechos_ventas`` completa.

Uso:
    uv run pipeline/06_resumenes_supabase.py
"""

from __future__ import annotations

import importlib.util
import sys
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import duckdb
import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import execute_values

RAIZ = Path(__file__).resolve().parent.parent
RUTA_BD = RAIZ / "olist.duckdb"
RUTA_ENV = RAIZ / ".env"
RUTA_INFORME = RAIZ / "reportes" / "publicacion_resumenes_supabase.md"

ESQUEMA = "estrella"
TAMANO_LOTE = 5000
TOLERANCIA_PRECIO = Decimal("0.01")

# ---------------------------------------------------------------------------
# Reutiliza utilidades del script 05 (conexion, identificadores, formato) sin
# ejecutar su flujo principal.
# ---------------------------------------------------------------------------

_spec = importlib.util.spec_from_file_location("pub05", RAIZ / "pipeline" / "05_publicar_supabase.py")
pub05 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pub05)

leer_dsn = pub05.leer_dsn
parametros_conexion = pub05.parametros_conexion
_ident = pub05._ident
_miles = pub05._miles
_decimal = pub05._decimal
_segundos = pub05._segundos
BloqueoConfiguracion = pub05.BloqueoConfiguracion

# ---------------------------------------------------------------------------
# Definicion de tablas resumen: (nombre, DDL, consulta origen en DuckDB).
# La consulta origen agrupa exactamente lo que necesita cada bloque del tablero.
# ---------------------------------------------------------------------------

RESUMENES = [
    (
        "resumen_items_anio_estado",
        f"""
        CREATE TABLE {_ident(ESQUEMA)}.{_ident("resumen_items_anio_estado")} (
            anio INTEGER,
            estado VARCHAR(2),
            ventas NUMERIC(12,2),
            flete NUMERIC(12,2),
            pedidos BIGINT
        )
        """,
        """
        SELECT EXTRACT(YEAR FROM hv.fecha_compra)::INTEGER AS anio,
               dc.estado AS estado,
               SUM(hv.precio) AS ventas,
               SUM(hv.flete) AS flete,
               COUNT(DISTINCT hv.id_pedido) AS pedidos
        FROM estrella.hechos_ventas hv
        JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
        GROUP BY 1, 2
        """,
    ),
    (
        "resumen_ventas_mensual",
        f"""
        CREATE TABLE {_ident(ESQUEMA)}.{_ident("resumen_ventas_mensual")} (
            anio INTEGER,
            mes INTEGER,
            estado VARCHAR(2),
            ventas NUMERIC(12,2),
            flete NUMERIC(12,2),
            pedidos BIGINT
        )
        """,
        """
        SELECT EXTRACT(YEAR FROM hv.fecha_compra)::INTEGER AS anio,
               EXTRACT(MONTH FROM hv.fecha_compra)::INTEGER AS mes,
               dc.estado AS estado,
               SUM(hv.precio) AS ventas,
               SUM(hv.flete) AS flete,
               COUNT(DISTINCT hv.id_pedido) AS pedidos
        FROM estrella.hechos_ventas hv
        JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
        GROUP BY 1, 2, 3
        """,
    ),
    (
        "resumen_categorias",
        f"""
        CREATE TABLE {_ident(ESQUEMA)}.{_ident("resumen_categorias")} (
            anio INTEGER,
            estado VARCHAR(2),
            categoria TEXT,
            categoria_ingles TEXT,
            ventas NUMERIC(12,2),
            pedidos BIGINT
        )
        """,
        """
        SELECT EXTRACT(YEAR FROM hv.fecha_compra)::INTEGER AS anio,
               dc.estado AS estado,
               dp.categoria AS categoria,
               dp.categoria_ingles AS categoria_ingles,
               SUM(hv.precio) AS ventas,
               COUNT(DISTINCT hv.id_pedido) AS pedidos
        FROM estrella.hechos_ventas hv
        JOIN estrella.dim_producto dp ON dp.id_producto = hv.id_producto
        JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
        GROUP BY 1, 2, 3, 4
        """,
    ),
    (
        "resumen_pedidos",
        f"""
        CREATE TABLE {_ident(ESQUEMA)}.{_ident("resumen_pedidos")} (
            id_pedido VARCHAR(32) PRIMARY KEY,
            anio INTEGER,
            estado VARCHAR(2),
            tipo_pago_principal TEXT,
            dias_entrega INTEGER,
            entrega_tardia BOOLEAN,
            calificacion INTEGER,
            fecha_compra TIMESTAMP
        )
        """,
        """
        SELECT hv.id_pedido AS id_pedido,
               EXTRACT(YEAR FROM MIN(hv.fecha_compra))::INTEGER AS anio,
               dc.estado AS estado,
               dp.tipo_pago_principal AS tipo_pago_principal,
               dp.dias_entrega AS dias_entrega,
               dp.entrega_tardia AS entrega_tardia,
               dp.calificacion AS calificacion,
               MIN(hv.fecha_compra) AS fecha_compra
        FROM estrella.hechos_ventas hv
        JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
        JOIN estrella.dim_pedido dp ON dp.id_pedido = hv.id_pedido
        GROUP BY hv.id_pedido, dc.estado, dp.tipo_pago_principal,
                 dp.dias_entrega, dp.entrega_tardia, dp.calificacion
        """,
    ),
]

# Indices adicionales sobre columnas de filtro (aparte de la PK de resumen_pedidos).
INDICES_ADICIONALES = [
    ("ix_resumen_items_anio_estado", "resumen_items_anio_estado", "(anio, estado)"),
    ("ix_resumen_ventas_mensual", "resumen_ventas_mensual", "(anio, mes, estado)"),
    ("ix_resumen_categorias", "resumen_categorias", "(anio, estado, categoria)"),
    ("ix_resumen_pedidos_anio_estado", "resumen_pedidos", "(anio, estado)"),
]


def _redactar(texto: str, secretos: list[str]) -> str:
    limpio = str(texto)
    for secreto in secretos:
        limpio = limpio.replace(secreto, "***")
    import re
    limpio = re.sub(r"postgres(?:ql)?://[^\s\"']+", "***", limpio)
    limpio = re.sub(r"(password\s*=\s*)[^\s;\"']+", r"\1***", limpio, flags=re.IGNORECASE)
    return limpio


def _a_nulo(valor):
    if valor is None:
        return None
    if isinstance(valor, float) and (valor != valor):  # NaN
        return None
    return valor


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
        print("PUBLICACION DE RESUMENES: DETENIDA (BLOQUEADA)")
        print(f"Motivo: {exc}")
        print("Codigo de salida: 2")
        return 2

    secretos = pub05._secretos(dsn)
    print("Creando tablas resumen en Supabase (esquema estrella)...")
    print("(la cadena de conexion no se muestra)")

    con_duck = None
    con_pg = None
    try:
        con_duck = duckdb.connect(str(RUTA_BD), read_only=True)
        con_pg = psycopg2.connect(**parametros_conexion(dsn))
        con_pg.autocommit = False

        cur = con_pg.cursor()
        try:
            cur.execute(f"CREATE SCHEMA IF NOT EXISTS {_ident(ESQUEMA)}")
            con_pg.commit()

            for nombre, ddl, _origen in RESUMENES:
                t_inicio = time.perf_counter()
                cur.execute(f"DROP TABLE IF EXISTS {_ident(ESQUEMA)}.{_ident(nombre)}")
                cur.execute(ddl)

                # Leer filas de origen desde DuckDB y cargar por lotes en Supabase.
                cur_duck = con_duck.cursor()
                try:
                    # Buscar la consulta origen de este resumen.
                    origen = next(o for n, _, o in RESUMENES if n == nombre)
                    cur_duck.execute(origen)
                    columnas_desc = [d[0] for d in cur_duck.description]
                    insertadas = 0
                    while True:
                        lote = cur_duck.fetchmany(TAMANO_LOTE)
                        if not lote:
                            break
                        filas_lote = [tuple(_a_nulo(v) for v in fila) for fila in lote]
                        lista_cols = ", ".join(_ident(c) for c in columnas_desc)
                        insert_sql = (
                            f"INSERT INTO {_ident(ESQUEMA)}.{_ident(nombre)} ({lista_cols}) VALUES %s"
                        )
                        execute_values(cur, insert_sql, filas_lote, page_size=TAMANO_LOTE)
                        insertadas += len(filas_lote)
                finally:
                    cur_duck.close()

                con_pg.commit()
                segundos = time.perf_counter() - t_inicio
                print(
                    f"    {ESQUEMA}.{nombre} cargada: {_miles(insertadas)} filas en "
                    f"{_segundos(segundos)} s"
                )
                datos[nombre] = {"filas": insertadas, "segundos": segundos}

            print("Creando indices de filtro...")
            t_indices = time.perf_counter()
            for nombre_idx, tabla, cols in INDICES_ADICIONALES:
                cur.execute(
                    f"CREATE INDEX {_ident(nombre_idx)} "
                    f"ON {_ident(ESQUEMA)}.{_ident(tabla)} {cols}"
                )
            con_pg.commit()
            datos["segundos_indices"] = time.perf_counter() - t_indices
            print(f"    Indices creados en {_segundos(datos['segundos_indices'])} s")
        finally:
            cur.close()

        # Verificacion: contar filas en cada tabla resumen de Supabase.
        print("Verificando filas cargadas en Supabase...")
        filas_sup: dict[str, int] = {}
        with con_pg.cursor() as cur_verif:
            for nombre, _, _ in RESUMENES:
                cur_verif.execute(
                    f"SELECT count(*) FROM {_ident(ESQUEMA)}.{_ident(nombre)}"
                )
                filas_sup[nombre] = cur_verif.fetchone()[0]
        con_pg.rollback()

        print("")
        print("Verificacion de resumenes en Supabase")
        print("-" * 60)
        total_filas = 0
        for nombre, _, _ in RESUMENES:
            print(f"  {nombre:<32} {_miles(filas_sup[nombre]):>10} filas")
            total_filas += filas_sup[nombre]
        print("-" * 60)
        print(f"  {'total':<32} {_miles(total_filas):>10} filas")
        print(f"Duracion total: {_segundos(time.perf_counter() - inicio)} s")

        datos["estado"] = "PUBLICADA"
        datos["motivo"] = None
        datos["filas_sup"] = filas_sup
        datos["duracion_total"] = time.perf_counter() - inicio
        print("")
        print("Tablas resumen creadas y verificadas en Supabase.")
        print(f"Informe: {RUTA_INFORME}")
        print("Codigo de salida: 0")
        return 0

    except Exception as exc:
        mensaje = _redactar(f"{type(exc).__name__}: {exc}", secretos)
        print("")
        print("ERROR durante la creacion de resumenes: " + mensaje)
        datos["estado"] = "BLOQUEADA"
        datos["motivo"] = "Error durante la creacion de resumenes: " + mensaje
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
        if con_duck is not None:
            con_duck.close()


if __name__ == "__main__":
    sys.exit(main())
