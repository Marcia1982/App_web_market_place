"""Etapa 1 del pipeline Olist: perfilar y cargar la capa cruda.

Responsabilidad unica: crear (o reemplazar) olist.duckdb con los esquemas
crudo, limpio y estrella, y cargar los 8 CSV de Insumos en el esquema crudo
tal como llegan: todas las columnas como texto (VARCHAR), nombres de columna
originales en ingles, sin recortar, sin deduplicar y sin corregir nada.

No modifica Insumos (solo lectura). Se puede volver a ejecutar: usa
CREATE SCHEMA IF NOT EXISTS y CREATE OR REPLACE TABLE.
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
CARPETA_INSUMOS = BASE_DIR / "Insumos"
RUTA_BASE = BASE_DIR / "olist.duckdb"

ESQUEMAS = ("crudo", "limpio", "estrella")

# (tabla destino en crudo, archivo de Insumos, filas esperadas segun AGENTS.md)
TABLAS = (
    ("pedidos", "olist_orders_dataset.csv", 99441),
    ("items", "olist_order_items_dataset.csv", 112650),
    ("pagos", "olist_order_payments_dataset.csv", 103886),
    ("resenas", "olist_order_reviews_dataset.csv", 99224),
    ("clientes", "olist_customers_dataset.csv", 99441),
    ("productos", "olist_products_dataset.csv", 32951),
    ("vendedores", "olist_sellers_dataset.csv", 3095),
    ("traduccion", "product_category_name_translation.csv", 71),
)


def comillas(nombre: str) -> str:
    """Entrecomilla un identificador para SQL."""
    return '"' + nombre.replace('"', '""') + '"'


def leer_csv(ruta: Path) -> pd.DataFrame:
    """Lee un CSV completo como texto, sin interpretar nulos ni tipos."""
    return pd.read_csv(
        ruta,
        dtype=str,
        keep_default_na=False,
        na_filter=False,
        encoding="utf-8",
    )


def cargar_tabla(con: duckdb.DuckDBPyConnection, tabla: str, archivo: str) -> dict:
    ruta = CARPETA_INSUMOS / archivo
    if not ruta.is_file():
        raise FileNotFoundError(f"No existe el insumo requerido: {ruta}")

    df = leer_csv(ruta)

    # Todas las columnas a VARCHAR, conservando nombre y orden originales.
    proyeccion = ", ".join(
        f"CAST({comillas(col)} AS VARCHAR) AS {comillas(col)}" for col in df.columns
    )
    alias = f"tmp_{tabla}"
    con.register(alias, df)
    try:
        con.execute(
            f"CREATE OR REPLACE TABLE crudo.{comillas(tabla)} AS "
            f"SELECT {proyeccion} FROM {alias}"
        )
    finally:
        con.unregister(alias)

    # Verificacion real contra la base, no contra el DataFrame.
    filas = con.execute(f"SELECT COUNT(*) FROM crudo.{comillas(tabla)}").fetchone()[0]
    columnas = con.execute(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = 'crudo' AND table_name = ? "
        "ORDER BY ordinal_position",
        [tabla],
    ).fetchall()

    return {
        "tabla": tabla,
        "archivo": archivo,
        "filas_csv": len(df),
        "filas": filas,
        "columnas": len(columnas),
        "no_texto": [c for c, t in columnas if t != "VARCHAR"],
    }


def main() -> int:
    if not CARPETA_INSUMOS.is_dir():
        print(f"ERROR: no existe la carpeta de insumos: {CARPETA_INSUMOS}")
        return 1

    con = duckdb.connect(str(RUTA_BASE))
    try:
        for esquema in ESQUEMAS:
            con.execute(f"CREATE SCHEMA IF NOT EXISTS {comillas(esquema)}")

        resultados = []
        for tabla, archivo, esperadas in TABLAS:
            r = cargar_tabla(con, tabla, archivo)
            r["esperadas"] = esperadas
            resultados.append(r)

        print(f"Base de datos: {RUTA_BASE}")
        print(f"Esquemas: {', '.join(ESQUEMAS)}")
        print("")
        print(f"{'tabla':<12} {'archivo':<42} {'filas':>7} {'columnas':>8}  estado")
        print("-" * 90)
        for r in resultados:
            if r["filas"] == r["esperadas"] and not r["no_texto"]:
                estado = "OK"
            else:
                estado = "REVISAR"
            print(
                f"{r['tabla']:<12} {r['archivo']:<42} "
                f"{r['filas']:>7} {r['columnas']:>8}  {estado}"
            )

        print("")
        print("Comprobaciones:")
        print(f"- Filas distintas de lo esperado: "
              f"{sum(1 for r in resultados if r['filas'] != r['esperadas'])}")
        no_texto = [r["tabla"] for r in resultados if r["no_texto"]]
        print(f"- Tablas con columnas que no son VARCHAR: {no_texto or 'ninguna'}")

        tablas_crudo = con.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'crudo' ORDER BY table_name"
        ).fetchall()
        print(f"- Tablas en crudo ({len(tablas_crudo)}): "
              f"{', '.join(t[0] for t in tablas_crudo)}")
        for esquema in ("limpio", "estrella"):
            n = con.execute(
                "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = ?",
                [esquema],
            ).fetchone()[0]
            print(f"- Tablas en {esquema}: {n}")
    finally:
        con.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())
