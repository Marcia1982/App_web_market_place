#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Publica el modelo estrella de olist.duckdb en el esquema estrella de Supabase.

Uso:
    uv run pipeline/05_publicar_supabase.py

- Lee la cadena de conexion de la variable DATABASE_URL del archivo .env del
  proyecto con python-dotenv.
- Nunca imprime, escribe ni registra la cadena de conexion ni la contrasena.
- Si DATABASE_URL no existe, esta vacia o conserva el marcador
  PEGUE_AQUI_SU_CADENA, se detiene con codigo de salida 2 y deja el motivo en
  reportes/publicacion_supabase.md, sin tocar la base local ni Supabase.
- Es re-ejecutable: DROP + CREATE + recarga completa de las 6 tablas.
"""

from __future__ import annotations

import math
import os
import re
import sys
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit

import duckdb
import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import execute_values

RAIZ = Path(__file__).resolve().parent.parent
RUTA_BD = RAIZ / "olist.duckdb"
RUTA_ENV = RAIZ / ".env"
RUTA_INFORME = RAIZ / "reportes" / "publicacion_supabase.md"

ESQUEMA = "estrella"
MARCADOR = "PEGUE_AQUI_SU_CADENA"
TAMANO_LOTE = 5000
TOLERANCIA_PRECIO = Decimal("0.01")

TABLAS = [
    "dim_cliente",
    "dim_producto",
    "dim_vendedor",
    "dim_fecha",
    "dim_pedido",
    "hechos_ventas",
]

COLUMNA_PRECIO = "precio"
TABLA_HECHOS = "hechos_ventas"

LLAVES_PRIMARIAS = {
    "dim_cliente": "id_cliente",
    "dim_producto": "id_producto",
    "dim_vendedor": "id_vendedor",
    "dim_fecha": "fecha",
    "dim_pedido": "id_pedido",
}

INDICES_HECHOS = [
    ("ix_hechos_ventas_fecha_compra", "fecha_compra"),
    ("ix_hechos_ventas_id_pedido", "id_pedido"),
    ("ix_hechos_ventas_id_cliente", "id_cliente"),
    ("ix_hechos_ventas_id_producto", "id_producto"),
    ("ix_hechos_ventas_id_vendedor", "id_vendedor"),
]

# Indice unico adicional documentado en el informe: el grano declarado es un
# producto dentro de un pedido y (id_pedido, numero_item) lo identifica.
INDICE_UNICO_HECHOS = ("ux_hechos_ventas_pedido_item", ("id_pedido", "numero_item"))

PATRON_URI = re.compile(r"postgres(?:ql)?://[^\s\"']+")
PATRON_CLAVE = re.compile(r"(password\s*=\s*)[^\s;\"']+", re.IGNORECASE)


class BloqueoConfiguracion(Exception):
    """Falta o es invalida la configuracion de conexion (sin exponer su valor)."""


# ---------------------------------------------------------------------------
# Utilidades de formato
# ---------------------------------------------------------------------------

def _miles(valor) -> str:
    return f"{int(valor):,}".replace(",", ".")


def _decimal(valor) -> str:
    texto = f"{Decimal(str(valor)):,.2f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def _segundos(valor) -> str:
    return f"{valor:.2f}".replace(".", ",")


def _ident(nombre: str) -> str:
    return '"' + str(nombre).replace('"', '""') + '"'


def _reconfigurar_salida() -> None:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


# ---------------------------------------------------------------------------
# Seguridad: nunca exponer la cadena ni la contrasena
# ---------------------------------------------------------------------------

def _partes_url(dsn: str) -> dict:
    """Separa una URL de conexion sin usar urlsplit.

    urlsplit falla cuando la contrasena viene entre corchetes, que es como la
    muestra el panel de Supabase. Se parsea a mano para tolerar ese formato.
    """
    texto = dsn.strip()
    resto, _, consulta = texto.split("://", 1)[1].partition("?")
    credenciales, _, host_parte = resto.rpartition("@")
    host_parte, _, base = host_parte.partition("/")
    usuario, _, contrasena = credenciales.partition(":")
    host, _, puerto = host_parte.partition(":")
    if contrasena.startswith("[") and contrasena.endswith("]"):
        contrasena = contrasena[1:-1]
    return {
        "usuario": unquote(usuario),
        "contrasena": unquote(contrasena),
        "host": host.strip("[]"),
        "puerto": puerto,
        "base": base or "postgres",
        "consulta": consulta,
    }


def _secretos(dsn: str) -> list[str]:
    secretos = [dsn]
    try:
        if "://" in dsn:
            partes = _partes_url(dsn)
            secretos.append(partes["contrasena"])
            if partes["contrasena"]:
                secretos.append(f"[{partes['contrasena']}]")
    except (ValueError, IndexError):
        pass
    return [s for s in secretos if s and len(s) >= 4]


def _redactar(texto, secretos: list[str]) -> str:
    limpio = str(texto)
    for secreto in secretos:
        limpio = limpio.replace(secreto, "***")
    limpio = PATRON_URI.sub("***", limpio)
    limpio = PATRON_CLAVE.sub(r"\1***", limpio)
    return limpio


# ---------------------------------------------------------------------------
# Paso 1: leer y validar DATABASE_URL sin mostrar su valor
# ---------------------------------------------------------------------------

def leer_dsn() -> str:
    if not RUTA_ENV.exists():
        raise BloqueoConfiguracion(
            "No existe el archivo .env en la raiz del proyecto: falta crear .env "
            "con la variable DATABASE_URL."
        )

    load_dotenv(dotenv_path=RUTA_ENV, override=True)
    valor = (os.getenv("DATABASE_URL") or "").strip()

    if not valor:
        raise BloqueoConfiguracion(
            "La variable DATABASE_URL no existe o esta vacia en .env: falta pegar "
            "la cadena de conexion de Supabase."
        )
    if MARCADOR in valor.upper():
        raise BloqueoConfiguracion(
            "DATABASE_URL todavia contiene el marcador PEGUE_AQUI_SU_CADENA: falta "
            "pegar la cadena de conexion real de Supabase en .env."
        )
    return valor


def parametros_conexion(dsn: str) -> dict:
    """Convierte DATABASE_URL en parametros para psycopg2, con sslmode=require.

    No imprime ni devuelve la cadena: solo el diccionario de conexion. Tolera
    corchetes alrededor de la contrasena, como los muestra Supabase.
    """
    texto = dsn.strip()
    if not texto.lower().startswith(("postgres://", "postgresql://")):
        # Formato clave=valor de libpq: se le agrega sslmode si falta.
        if "sslmode=" in texto.lower():
            return {"dsn": texto}
        return {"dsn": f"{texto} sslmode=require"}

    partes = _partes_url(texto)
    parametros = {
        "host": partes["host"] or "localhost",
        "user": partes["usuario"],
        "password": partes["contrasena"],
        "dbname": partes["base"],
        "sslmode": "require",
        "connect_timeout": 20,
    }
    if partes["puerto"]:
        parametros["port"] = int(partes["puerto"])
    for clave, valor in parse_qsl(partes["consulta"], keep_blank_values=True):
        if clave.lower() in {"sslmode", "host", "port", "user", "password", "dbname"}:
            continue
        parametros[clave] = valor
    return parametros


# ---------------------------------------------------------------------------
# Lectura de DuckDB
# ---------------------------------------------------------------------------

def tipo_postgres(columna: str, tipo_duckdb: str) -> str:
    if columna in {"precio", "flete", "total", "total_pagado"}:
        return "NUMERIC(12,2)"
    base = tipo_duckdb.upper()
    if base.startswith(("DECIMAL", "NUMERIC")):
        return "NUMERIC(12,2)"
    if base in {"VARCHAR", "TEXT", "STRING", "CHAR"}:
        return "TEXT"
    if base in {"INTEGER", "INT", "INT32"}:
        return "INTEGER"
    if base in {"BIGINT", "INT64", "HUGEINT"}:
        return "BIGINT"
    if base in {"SMALLINT", "INT16"}:
        return "SMALLINT"
    if base.startswith("TIMESTAMP"):
        return "TIMESTAMP"
    if base == "DATE":
        return "DATE"
    if base == "BOOLEAN":
        return "BOOLEAN"
    if base in {"DOUBLE", "FLOAT", "REAL"}:
        return "DOUBLE PRECISION"
    raise ValueError(f"Tipo DuckDB sin equivalencia PostgreSQL: {tipo_duckdb} ({columna})")


def leer_columnas_duckdb(con) -> dict[str, list[tuple[str, str]]]:
    filas = con.execute(
        """
        SELECT table_name, column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = ?
        ORDER BY table_name, ordinal_position
        """,
        [ESQUEMA],
    ).fetchall()
    columnas: dict[str, list[tuple[str, str]]] = {}
    for tabla, columna, tipo in filas:
        columnas.setdefault(tabla, []).append((columna, tipo_postgres(columna, tipo)))
    return columnas


def contar_duckdb(con) -> tuple[dict[str, int], Decimal]:
    filas = {}
    for tabla in TABLAS:
        filas[tabla] = con.execute(
            f"SELECT count(*) FROM {_ident(ESQUEMA)}.{_ident(tabla)}"
        ).fetchone()[0]
    suma = con.execute(
        f"SELECT COALESCE(SUM({_ident(COLUMNA_PRECIO)}), 0) "
        f"FROM {_ident(ESQUEMA)}.{_ident(TABLA_HECHOS)}"
    ).fetchone()[0]
    return filas, Decimal(str(suma))


def a_nulo(valor):
    if valor is None:
        return None
    if isinstance(valor, float) and math.isnan(valor):
        return None
    try:
        if valor != valor:  # NaN de float, NaT de pandas
            return None
    except Exception:
        pass
    return valor


# ---------------------------------------------------------------------------
# Publicacion
# ---------------------------------------------------------------------------

def ddl_crear_tabla(tabla: str, columnas: list[tuple[str, str]]) -> str:
    cuerpo = ",\n    ".join(f"{_ident(col)} {tipo}" for col, tipo in columnas)
    return f"CREATE TABLE {_ident(ESQUEMA)}.{_ident(tabla)} (\n    {cuerpo}\n)"


def publicar(dsn: str, datos: dict) -> list[str]:
    if not RUTA_BD.exists():
        raise FileNotFoundError(f"No existe la base local {RUTA_BD.name}.")

    con_duck = duckdb.connect(str(RUTA_BD), read_only=True)
    con_pg = None
    try:
        columnas = leer_columnas_duckdb(con_duck)
        datos["columnas"] = columnas
        faltantes = [t for t in TABLAS if t not in columnas]
        if faltantes:
            raise RuntimeError(
                "Faltan tablas en el esquema estrella de DuckDB: " + ", ".join(faltantes)
            )

        filas_duck, suma_duck = contar_duckdb(con_duck)
        datos["filas_duck"] = filas_duck
        datos["suma_duck"] = suma_duck

        print("Conectando a Supabase (sslmode=require, la cadena no se muestra)...")
        con_pg = psycopg2.connect(**parametros_conexion(dsn))
        con_pg.autocommit = False
        print("Conexion establecida. Creando el esquema estrella si no existe...")

        cur = con_pg.cursor()
        try:
            cur.execute(f"CREATE SCHEMA IF NOT EXISTS {_ident(ESQUEMA)}")
            con_pg.commit()

            datos["tiempos"] = {}
            for indice, tabla in enumerate(TABLAS, start=1):
                t_inicio = time.perf_counter()
                total = filas_duck[tabla]
                print(f"[{indice}/{len(TABLAS)}] {ESQUEMA}.{tabla}: {_miles(total)} filas...")

                cur.execute(f"DROP TABLE IF EXISTS {_ident(ESQUEMA)}.{_ident(tabla)}")
                cur.execute(ddl_crear_tabla(tabla, columnas[tabla]))

                nombres = [col for col, _ in columnas[tabla]]
                lista_cols = ", ".join(_ident(c) for c in nombres)
                select_sql = (
                    f"SELECT {lista_cols} FROM {_ident(ESQUEMA)}.{_ident(tabla)}"
                )
                insert_sql = (
                    f"INSERT INTO {_ident(ESQUEMA)}.{_ident(tabla)} ({lista_cols}) VALUES %s"
                )

                cur_duck = con_duck.cursor()
                insertadas = 0
                try:
                    cur_duck.execute(select_sql)
                    while True:
                        lote = cur_duck.fetchmany(TAMANO_LOTE)
                        if not lote:
                            break
                        filas_lote = [
                            tuple(a_nulo(valor) for valor in fila) for fila in lote
                        ]
                        execute_values(
                            cur, insert_sql, filas_lote, page_size=TAMANO_LOTE
                        )
                        insertadas += len(filas_lote)
                        print(
                            f"    {tabla}: {_miles(insertadas)} / {_miles(total)} filas insertadas"
                        )
                finally:
                    cur_duck.close()

                con_pg.commit()
                segundos = time.perf_counter() - t_inicio
                datos["tiempos"][tabla] = {
                    "filas": insertadas,
                    "segundos": segundos,
                }
                print(
                    f"    {ESQUEMA}.{tabla} cargada: {_miles(insertadas)} filas en "
                    f"{_segundos(segundos)} s"
                )

            print("Creando llaves primarias e indices...")
            t_restricciones = time.perf_counter()
            for tabla, columna in LLAVES_PRIMARIAS.items():
                cur.execute(
                    f"ALTER TABLE {_ident(ESQUEMA)}.{_ident(tabla)} "
                    f"ADD CONSTRAINT {_ident('pk_' + tabla)} "
                    f"PRIMARY KEY ({_ident(columna)})"
                )
            for nombre, columna in INDICES_HECHOS:
                cur.execute(
                    f"CREATE INDEX {_ident(nombre)} "
                    f"ON {_ident(ESQUEMA)}.{_ident(TABLA_HECHOS)} ({_ident(columna)})"
                )
            nombre_unico, columnas_unicas = INDICE_UNICO_HECHOS
            cur.execute(
                f"CREATE UNIQUE INDEX {_ident(nombre_unico)} "
                f"ON {_ident(ESQUEMA)}.{_ident(TABLA_HECHOS)} "
                f"({', '.join(_ident(c) for c in columnas_unicas)})"
            )
            con_pg.commit()
            datos["segundos_restricciones"] = time.perf_counter() - t_restricciones
            print(
                "    Restricciones e indices creados en "
                f"{_segundos(datos['segundos_restricciones'])} s"
            )
        finally:
            cur.close()

        # Comparacion final DuckDB contra Supabase
        print("Comparando filas y suma de precio contra DuckDB...")
        filas_sup: dict[str, int] = {}
        with con_pg.cursor() as cur_verif:
            for tabla in TABLAS:
                cur_verif.execute(
                    f"SELECT count(*) FROM {_ident(ESQUEMA)}.{_ident(tabla)}"
                )
                filas_sup[tabla] = cur_verif.fetchone()[0]
            cur_verif.execute(
                f"SELECT COALESCE(SUM({_ident(COLUMNA_PRECIO)}), 0) "
                f"FROM {_ident(ESQUEMA)}.{_ident(TABLA_HECHOS)}"
            )
            suma_sup = Decimal(str(cur_verif.fetchone()[0]))
        con_pg.rollback()

        datos["filas_sup"] = filas_sup
        datos["suma_sup"] = suma_sup

        diferencias: list[str] = []
        for tabla in TABLAS:
            if filas_duck[tabla] != filas_sup[tabla]:
                diferencias.append(
                    f"{tabla}: DuckDB {_miles(filas_duck[tabla])} vs Supabase "
                    f"{_miles(filas_sup[tabla])}"
                )
        if abs(suma_duck - suma_sup) > TOLERANCIA_PRECIO:
            diferencias.append(
                f"suma de precio: DuckDB {_decimal(suma_duck)} vs Supabase "
                f"{_decimal(suma_sup)}"
            )
        return diferencias
    finally:
        if con_pg is not None:
            try:
                con_pg.close()
            except Exception:
                pass
        con_duck.close()


# ---------------------------------------------------------------------------
# Informe
# ---------------------------------------------------------------------------

def _tabla_comparativa(datos: dict) -> list[str]:
    filas_duck = datos.get("filas_duck") or {}
    filas_sup = datos.get("filas_sup") or {}
    lineas = [
        "| Tabla | Filas en DuckDB | Filas en Supabase | Coincide |",
        "| --- | ---: | ---: | :---: |",
    ]
    for tabla in TABLAS:
        a = filas_duck.get(tabla)
        b = filas_sup.get(tabla)
        if a is None and b is None:
            lineas.append(f"| `{tabla}` | — | — | — |")
        else:
            coincide = "SÍ" if (a is not None and b is not None and a == b) else "NO"
            valor_a = _miles(a) if a is not None else "—"
            valor_b = _miles(b) if b is not None else "—"
            lineas.append(f"| `{tabla}` | {valor_a} | {valor_b} | {coincide} |")

    suma_duck = datos.get("suma_duck")
    suma_sup = datos.get("suma_sup")
    if suma_duck is None and suma_sup is None:
        lineas.append("| **Suma de `precio` (`hechos_ventas`)** | — | — | — |")
    else:
        coincide = "—"
        if suma_duck is not None and suma_sup is not None:
            diferencia = abs(Decimal(str(suma_duck)) - Decimal(str(suma_sup)))
            coincide = "SÍ" if diferencia <= TOLERANCIA_PRECIO else "NO"
        valor_a = _decimal(suma_duck) if suma_duck is not None else "—"
        valor_b = _decimal(suma_sup) if suma_sup is not None else "—"
        lineas.append(
            f"| **Suma de `precio` (`hechos_ventas`)** | {valor_a} | {valor_b} | {coincide} |"
        )
    return lineas


def _tabla_tiempos(datos: dict) -> list[str]:
    tiempos = datos.get("tiempos") or {}
    duracion_total = datos.get("duracion_total")
    if not tiempos:
        return ["_Sin datos: la publicación no llegó a ejecutarse._"]

    lineas = [
        "| Tabla | Filas insertadas | Segundos |",
        "| --- | ---: | ---: |",
    ]
    total_filas = 0
    total_segundos = 0.0
    for tabla in TABLAS:
        info = tiempos.get(tabla)
        if not info:
            lineas.append(f"| `{tabla}` | — | — |")
            continue
        total_filas += info["filas"]
        total_segundos += info["segundos"]
        lineas.append(
            f"| `{tabla}` | {_miles(info['filas'])} | {_segundos(info['segundos'])} |"
        )
    extra = datos.get("segundos_restricciones")
    if extra is not None:
        total_segundos += extra
        lineas.append(
            f"| Llaves primarias e índices | — | {_segundos(extra)} |"
        )
    lineas.append(
        f"| **Total cargado** | **{_miles(total_filas)}** | **{_segundos(total_segundos)}** |"
    )
    if duracion_total is not None:
        lineas.append(
            f"| **Duración total del script** | — | **{_segundos(duracion_total)}** |"
        )
    return lineas


def escribir_informe(datos: dict) -> None:
    estado = datos.get("estado", "BLOQUEADA")
    publicada = estado == "PUBLICADA"
    lineas: list[str] = []

    lineas.append("# Publicación en Supabase — modelo estrella")
    lineas.append("")
    etiqueta_fecha = "Fecha de publicación" if publicada else "Fecha del intento"
    lineas.append(f"- **{etiqueta_fecha}:** {datos.get('fecha', '—')} (hora local)")
    lineas.append(f"- **Estado:** **{estado}**")
    lineas.append("- **Base de origen:** `olist.duckdb`, abierta en modo solo lectura")
    lineas.append("- **Destino:** Supabase, esquema `estrella`")
    lineas.append(
        "- **Conexión:** `sslmode=require`, en una transacción con confirmación "
        "al cerrar cada tabla; la cadena no se muestra en ningún momento"
    )
    lineas.append("")

    motivo = datos.get("motivo")
    if estado != "PUBLICADA" and motivo:
        lineas.append("## Motivo del bloqueo")
        lineas.append("")
        lineas.append(f"{motivo}")
        lineas.append("")

    if datos.get("bloqueo_config"):
        lineas.append("## Falta pegar DATABASE_URL en `.env`")
        lineas.append("")
        lineas.append(
            "La publicación está bloqueada porque **falta pegar la cadena de conexión "
            "en `.env`** (variable `DATABASE_URL`). No se ejecutó ninguna escritura en "
            "Supabase ni se modificó `olist.duckdb`."
        )
        lineas.append("")
        lineas.append("Para publicar:")
        lineas.append("")
        lineas.append("1. Abra el archivo `.env` del proyecto.")
        lineas.append(
            "2. Reemplace `PEGUE_AQUI_SU_CADENA` por la cadena de conexión real de "
            "Supabase en `DATABASE_URL` (si no trae `sslmode=require`, el script lo agrega)."
        )
        lineas.append("3. Ejecute `uv run pipeline/05_publicar_supabase.py`.")
        lineas.append("")

    lineas.append("## Tabla comparativa")
    lineas.append("")
    if datos.get("filas_duck") or datos.get("filas_sup"):
        lineas.extend(_tabla_comparativa(datos))
    else:
        lineas.extend(
            [
                "| Tabla | Filas en DuckDB | Filas en Supabase | Coincide |",
                "| --- | ---: | ---: | :---: |",
            ]
            + [f"| `{tabla}` | — | — | — |" for tabla in TABLAS]
            + ["| **Suma de `precio` (`hechos_ventas`)** | — | — | — |"]
        )
    lineas.append("")

    lineas.append("## Tiempos")
    lineas.append("")
    lineas.extend(_tabla_tiempos(datos))
    lineas.append("")

    lineas.append("## Estructura del esquema `estrella`")
    lineas.append("")
    columnas_por_tabla = datos.get("columnas") or {}
    if columnas_por_tabla:
        lineas.append(
            "- Tablas, con los nombres de columna en español y en el mismo orden que DuckDB:"
        )
        for tabla in TABLAS:
            detalle = ", ".join(
                f"`{c}` {t}" for c, t in columnas_por_tabla.get(tabla, [])
            )
            lineas.append(f"  - `{tabla}`: {detalle}")
    else:
        lineas.append(
            "- No se listan las columnas porque la publicación no se ejecutó en este "
            "intento; se leerán de `olist.duckdb` en la próxima ejecución."
        )
    lineas.append("")
    lineas.append("- Llaves primarias:")
    for tabla, columna in LLAVES_PRIMARIAS.items():
        lineas.append(f"  - `{tabla}` (`{columna}`)")
    lineas.append("")
    lineas.append(
        "- Índices en `hechos_ventas`: "
        + ", ".join(f"`{n}` (`{c}`)" for n, c in INDICES_HECHOS)
        + "."
    )
    nombre_unico, columnas_unicas = INDICE_UNICO_HECHOS
    lineas.append(
        f"- Índice único adicional: `{nombre_unico}` sobre "
        f"({', '.join(f'`{c}`' for c in columnas_unicas)}), que refleja el grano "
        "documentado (un producto dentro de un pedido). `hechos_ventas` no lleva "
        "llave primaria propia."
    )
    lineas.append(
        "- El esquema `public` no se crea, no se modifica y no se consulta."
    )
    lineas.append("")

    lineas.append("## Notas")
    lineas.append("")
    lineas.append(
        "- El script es re-ejecutable: cada tabla se elimina (`DROP TABLE IF EXISTS`) "
        "y se vuelve a crear y cargar por completo."
    )
    lineas.append(
        "- Inserción por lotes de 5.000 filas con `psycopg2.extras.execute_values`; "
        "los valores NaN/NaT se convierten en `NULL`."
    )
    lineas.append(
        "- La comparación exige las mismas filas por tabla y la misma suma de "
        "`precio` con tolerancia de 0,01."
    )
    lineas.append(
        "- Este informe no contiene la cadena de conexión ni la contraseña, y no se "
        "imprimió el contenido de `.env`."
    )
    lineas.append("")

    RUTA_INFORME.parent.mkdir(parents=True, exist_ok=True)
    RUTA_INFORME.write_text("\n".join(lineas) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Flujo principal
# ---------------------------------------------------------------------------

def _mensaje_bloqueo(motivo: str) -> None:
    print("")
    print("=" * 64)
    print("PUBLICACION EN SUPABASE: DETENIDA (BLOQUEADA)")
    print("=" * 64)
    print(f"Motivo: {motivo}")
    print("")
    print("No se muestra ni se mostrara el contenido de .env.")
    print("")
    print("Que hacer:")
    print("  1. Abra el archivo .env del proyecto.")
    print("  2. Reemplace PEGUE_AQUI_SU_CADENA por la cadena real de Supabase")
    print("     en DATABASE_URL (sslmode=require se agrega solo si falta).")
    print("  3. Ejecute: uv run pipeline/05_publicar_supabase.py")
    print("")
    print("No se modifico nada: ni olist.duckdb (solo lectura) ni Supabase.")
    print("Informe: reportes/publicacion_supabase.md")
    print("=" * 64)


def main() -> int:
    inicio = time.perf_counter()
    datos: dict = {"fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

    try:
        dsn = leer_dsn()
    except BloqueoConfiguracion as exc:
        motivo = str(exc)
        datos["estado"] = "BLOQUEADA"
        datos["motivo"] = motivo
        datos["bloqueo_config"] = True
        datos["duracion_total"] = time.perf_counter() - inicio
        escribir_informe(datos)
        _mensaje_bloqueo(motivo)
        print("Codigo de salida: 2")
        return 2

    secretos = _secretos(dsn)
    print("Publicando el modelo estrella en Supabase (esquema estrella)...")
    try:
        diferencias = publicar(dsn, datos)
    except Exception as exc:
        mensaje = _redactar(f"{type(exc).__name__}: {exc}", secretos)
        print("")
        print("ERROR durante la publicacion: " + mensaje)
        print("No se puede dar la publicacion por completada.")
        datos["estado"] = "BLOQUEADA"
        datos["motivo"] = "Error durante la publicacion: " + mensaje
        datos["duracion_total"] = time.perf_counter() - inicio
        escribir_informe(datos)
        print(f"Informe: {RUTA_INFORME}")
        print("Codigo de salida: 1")
        return 1

    datos["duracion_total"] = time.perf_counter() - inicio

    print("")
    print("Comparacion DuckDB vs Supabase")
    print("-" * 64)
    filas_duck = datos["filas_duck"]
    filas_sup = datos["filas_sup"]
    for tabla in TABLAS:
        coincide = "SI" if filas_duck[tabla] == filas_sup[tabla] else "NO"
        print(
            f"  {tabla:<16} DuckDB {_miles(filas_duck[tabla]):>9}  "
            f"Supabase {_miles(filas_sup[tabla]):>9}  {coincide}"
        )
    suma_duck = datos["suma_duck"]
    suma_sup = datos["suma_sup"]
    print(
        f"  {'suma precio':<16} DuckDB {_decimal(suma_duck):>9}  "
        f"Supabase {_decimal(suma_sup):>9}  "
        f"{'SI' if abs(suma_duck - suma_sup) <= TOLERANCIA_PRECIO else 'NO'}"
    )
    print("-" * 64)
    print(f"Duracion total: {_segundos(datos['duracion_total'])} s")

    if diferencias:
        datos["estado"] = "BLOQUEADA"
        datos["motivo"] = (
            "La carga terminó pero la comparación DuckDB-Supabase no coincide: "
            + "; ".join(diferencias)
            + ". No se da la publicación por válida."
        )
        escribir_informe(datos)
        print("")
        print("LA COMPARACION NO COINCIDE. Revise reportes/publicacion_supabase.md.")
        print("Codigo de salida: 1")
        return 1

    datos["estado"] = "PUBLICADA"
    datos["motivo"] = None
    escribir_informe(datos)
    print("")
    print("Modelo estrella publicado y verificado en Supabase.")
    print(f"Informe: {RUTA_INFORME}")
    print("Codigo de salida: 0")
    return 0


if __name__ == "__main__":
    _reconfigurar_salida()
    sys.exit(main())
