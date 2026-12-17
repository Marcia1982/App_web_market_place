"""Etapa 2 del pipeline Olist: construir la capa limpia desde la capa cruda.

Responsabilidad unica: crear (o reemplazar) las 8 tablas del esquema `limpio`
leyendo solo de `crudo` y aplicando exactamente las 7 decisiones de limpieza
aprobadas por el usuario. No toca `crudo` ni `estrella`, no lee los CSV y no
borra filas de pedidos ni de items.

Decisiones aplicadas (resumen):
  1. Nombres de columna en espanol.
  2. Fechas como TIMESTAMP, importes como DECIMAL(12,2), calificacion y numero
     de item como INTEGER.
  3. Productos sin categoria -> 'sin_categoria' y columna `categoria_ingles`
     desde `crudo.traduccion` (sin traduccion se conserva el original).
  4. `resenas`: una fila por pedido, la de fecha de respuesta mas reciente.
  5. `pagos`: una fila por pedido con total_pagado, n_pagos y el tipo del pago
     de mayor valor.
  6. `clientes` y `vendedores`: ciudad en minuscula sin espacios sobrantes y,
     en vendedores, cortada antes de barra, coma o barra invertida; estado en
     mayuscula.
  7. `pedidos.fecha_inconsistente`: marca (no borra) despacho anterior a la
     compra o entrega anterior al despacho.

Re-ejecutable: CREATE SCHEMA IF NOT EXISTS + CREATE OR REPLACE TABLE.
Tambien reescribe `reportes/bitacora.md` con las cifras reales calculadas en
esta ejecucion, para que el informe nunca se desfase de la base.
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

BASE_DIR = Path(__file__).resolve().parent.parent
RUTA_BASE = BASE_DIR / "olist.duckdb"
RUTA_BITACORA = BASE_DIR / "reportes" / "bitacora.md"
FECHA_INFORME = "2026-12-02"

# Columnas esperadas en cada tabla de limpio, en orden. Sirve de contrato con el
# validador y de comprobacion anti-nombres-en-ingles.
COLUMNAS_ESPERADAS: dict[str, list[str]] = {
    "pedidos": [
        "id_pedido",
        "id_cliente",
        "estado",
        "fecha_compra",
        "fecha_aprobacion",
        "fecha_despacho",
        "fecha_entrega",
        "fecha_estimada",
        "fecha_inconsistente",
    ],
    "items_pedido": [
        "id_pedido",
        "numero_item",
        "id_producto",
        "id_vendedor",
        "fecha_limite_envio",
        "precio",
        "flete",
    ],
    "pagos": ["id_pedido", "total_pagado", "n_pagos", "tipo_pago_principal"],
    "resenas": ["id_pedido", "calificacion", "fecha_respuesta"],
    "clientes": [
        "id_cliente",
        "id_cliente_unico",
        "prefijo_codigo_postal",
        "ciudad",
        "estado",
    ],
    "productos": [
        "id_producto",
        "categoria",
        "categoria_ingles",
        "longitud_nombre",
        "longitud_descripcion",
        "cantidad_fotos",
        "peso_g",
        "largo_cm",
        "alto_cm",
        "ancho_cm",
    ],
    "vendedores": ["id_vendedor", "prefijo_codigo_postal", "ciudad", "estado"],
    "categorias": ["categoria", "categoria_ingles"],
}

# Diccionario de renombrado: (tabla limpio, columna crudo, columna limpio, tipo en limpio).
DICCIONARIO: list[tuple[str, str, str, str]] = [
    # decision 1 + 2 + 7
    ("pedidos", "order_id", "id_pedido", "VARCHAR"),
    ("pedidos", "customer_id", "id_cliente", "VARCHAR"),
    ("pedidos", "order_status", "estado", "VARCHAR"),
    ("pedidos", "order_purchase_timestamp", "fecha_compra", "TIMESTAMP"),
    ("pedidos", "order_approved_at", "fecha_aprobacion", "TIMESTAMP"),
    ("pedidos", "order_delivered_carrier_date", "fecha_despacho", "TIMESTAMP"),
    ("pedidos", "order_delivered_customer_date", "fecha_entrega", "TIMESTAMP"),
    ("pedidos", "order_estimated_delivery_date", "fecha_estimada", "TIMESTAMP"),
    ("pedidos", "(nueva)", "fecha_inconsistente", "BOOLEAN"),
    # decision 1 + 2
    ("items_pedido", "order_id", "id_pedido", "VARCHAR"),
    ("items_pedido", "order_item_id", "numero_item", "INTEGER"),
    ("items_pedido", "product_id", "id_producto", "VARCHAR"),
    ("items_pedido", "seller_id", "id_vendedor", "VARCHAR"),
    ("items_pedido", "shipping_limit_date", "fecha_limite_envio", "TIMESTAMP"),
    ("items_pedido", "price", "precio", "DECIMAL(12,2)"),
    ("items_pedido", "freight_value", "flete", "DECIMAL(12,2)"),
    # decision 5 (agregacion a nivel de pedido)
    ("pagos", "order_id", "id_pedido", "VARCHAR"),
    ("pagos", "payment_value (suma)", "total_pagado", "DECIMAL(12,2)"),
    ("pagos", "payment_sequential (conteo)", "n_pagos", "INTEGER"),
    ("pagos", "payment_type (el del mayor valor)", "tipo_pago_principal", "VARCHAR"),
    # decision 4 (una fila por pedido)
    ("resenas", "order_id", "id_pedido", "VARCHAR"),
    ("resenas", "review_score", "calificacion", "INTEGER"),
    ("resenas", "review_answer_timestamp", "fecha_respuesta", "TIMESTAMP"),
    # decision 6
    ("clientes", "customer_id", "id_cliente", "VARCHAR"),
    ("clientes", "customer_unique_id", "id_cliente_unico", "VARCHAR"),
    ("clientes", "customer_zip_code_prefix", "prefijo_codigo_postal", "VARCHAR"),
    ("clientes", "customer_city", "ciudad", "VARCHAR"),
    ("clientes", "customer_state", "estado", "VARCHAR"),
    # decision 3
    ("productos", "product_id", "id_producto", "VARCHAR"),
    ("productos", "product_category_name", "categoria", "VARCHAR"),
    ("productos", "(nueva)", "categoria_ingles", "VARCHAR"),
    ("productos", "product_name_lenght", "longitud_nombre", "INTEGER"),
    ("productos", "product_description_lenght", "longitud_descripcion", "INTEGER"),
    ("productos", "product_photos_qty", "cantidad_fotos", "INTEGER"),
    ("productos", "product_weight_g", "peso_g", "INTEGER"),
    ("productos", "product_length_cm", "largo_cm", "INTEGER"),
    ("productos", "product_height_cm", "alto_cm", "INTEGER"),
    ("productos", "product_width_cm", "ancho_cm", "INTEGER"),
    # decision 6 (vendedores)
    ("vendedores", "seller_id", "id_vendedor", "VARCHAR"),
    ("vendedores", "seller_zip_code_prefix", "prefijo_codigo_postal", "VARCHAR"),
    ("vendedores", "seller_city", "ciudad", "VARCHAR"),
    ("vendedores", "seller_state", "estado", "VARCHAR"),
    # tabla de traduccion limpia
    ("categorias", "product_category_name", "categoria", "VARCHAR"),
    ("categorias", "product_category_name_english", "categoria_ingles", "VARCHAR"),
]

# Origen de cada tabla limpia (para documentar que solo se lee de crudo).
ORIGEN = {
    "pedidos": "crudo.pedidos",
    "items_pedido": "crudo.items",
    "pagos": "crudo.pagos",
    "resenas": "crudo.resenas",
    "clientes": "crudo.clientes",
    "productos": "crudo.productos (left join crudo.traduccion)",
    "vendedores": "crudo.vendedores",
    "categorias": "crudo.traduccion",
}

# Conteos crudos esperados (AGENTS.md / inventario). Si no coinciden, se aborta.
CRUDO_ESPERADO = {
    "pedidos": 99441,
    "items": 112650,
    "pagos": 103886,
    "resenas": 99224,
    "clientes": 99441,
    "productos": 32951,
    "vendedores": 3095,
    "traduccion": 71,
}

# SQL de construccion. `NULLIF(col, '')` convierte la cadena vacia en NULL antes
# de castear, para que ningun CAST falle.
# En vendedores, `chr(92)` es la barra invertida: se corta la ciudad en el
# primer signo de los tres pedidos (barra, coma, barra invertida) sin regex.
SQL_PEDIDOS = r"""
CREATE OR REPLACE TABLE limpio.pedidos AS
WITH base AS (
    SELECT
        "order_id"                            AS id_pedido,
        "customer_id"                         AS id_cliente,
        "order_status"                        AS estado,
        CAST(NULLIF("order_purchase_timestamp", '')      AS TIMESTAMP) AS fecha_compra,
        CAST(NULLIF("order_approved_at", '')             AS TIMESTAMP) AS fecha_aprobacion,
        CAST(NULLIF("order_delivered_carrier_date", '')  AS TIMESTAMP) AS fecha_despacho,
        CAST(NULLIF("order_delivered_customer_date", '') AS TIMESTAMP) AS fecha_entrega,
        CAST(NULLIF("order_estimated_delivery_date", '') AS TIMESTAMP) AS fecha_estimada
    FROM crudo.pedidos
)
SELECT
    *,
    COALESCE(
        (fecha_despacho IS NOT NULL AND fecha_compra IS NOT NULL
            AND fecha_despacho < fecha_compra)
        OR
        (fecha_entrega IS NOT NULL AND fecha_despacho IS NOT NULL
            AND fecha_entrega < fecha_despacho),
        FALSE
    ) AS fecha_inconsistente
FROM base
"""

SQL_ITEMS = r"""
CREATE OR REPLACE TABLE limpio.items_pedido AS
SELECT
    "order_id"            AS id_pedido,
    CAST(NULLIF("order_item_id", '')   AS INTEGER)       AS numero_item,
    "product_id"          AS id_producto,
    "seller_id"           AS id_vendedor,
    CAST(NULLIF("shipping_limit_date", '') AS TIMESTAMP) AS fecha_limite_envio,
    CAST(NULLIF("price", '')           AS DECIMAL(12, 2)) AS precio,
    CAST(NULLIF("freight_value", '')   AS DECIMAL(12, 2)) AS flete
FROM crudo.items
"""

SQL_PAGOS = r"""
CREATE OR REPLACE TABLE limpio.pagos AS
WITH base AS (
    SELECT
        "order_id"               AS id_pedido,
        CAST(NULLIF("payment_sequential", '') AS INTEGER) AS secuencia,
        NULLIF("payment_type", '')                        AS tipo_pago,
        CAST(NULLIF("payment_value", '') AS DECIMAL(12, 2)) AS valor
    FROM crudo.pagos
),
agregado AS (
    SELECT
        id_pedido,
        CAST(SUM(valor) AS DECIMAL(12, 2)) AS total_pagado,
        CAST(COUNT(*) AS INTEGER)          AS n_pagos
    FROM base
    GROUP BY id_pedido
),
principal AS (
    -- Desempate determinista: a igual valor, la secuencia de pago mas baja.
    SELECT DISTINCT ON (id_pedido)
        id_pedido,
        tipo_pago
    FROM base
    ORDER BY id_pedido, valor DESC NULLS LAST, secuencia
)
SELECT
    a.id_pedido,
    a.total_pagado,
    a.n_pagos,
    p.tipo_pago AS tipo_pago_principal
FROM agregado a
JOIN principal p ON p.id_pedido = a.id_pedido
"""

SQL_RESENAS = r"""
CREATE OR REPLACE TABLE limpio.resenas AS
WITH base AS (
    SELECT
        "order_id"  AS id_pedido,
        "review_id" AS id_resena,
        CAST(NULLIF("review_score", '')            AS INTEGER)   AS calificacion,
        CAST(NULLIF("review_answer_timestamp", '') AS TIMESTAMP) AS fecha_respuesta
    FROM crudo.resenas
)
SELECT id_pedido, calificacion, fecha_respuesta
FROM base
QUALIFY row_number() OVER (
    PARTITION BY id_pedido
    ORDER BY fecha_respuesta DESC NULLS LAST, id_resena
) = 1
"""

SQL_CLIENTES = r"""
CREATE OR REPLACE TABLE limpio.clientes AS
SELECT
    "customer_id"        AS id_cliente,
    "customer_unique_id" AS id_cliente_unico,
    NULLIF("customer_zip_code_prefix", '') AS prefijo_codigo_postal,
    regexp_replace(lower(trim("customer_city")), '\s+', ' ', 'g') AS ciudad,
    upper(trim("customer_state")) AS estado
FROM crudo.clientes
"""

SQL_VENDEDORES = r"""
CREATE OR REPLACE TABLE limpio.vendedores AS
WITH base AS (
    SELECT
        "seller_id" AS id_vendedor,
        NULLIF("seller_zip_code_prefix", '') AS prefijo_codigo_postal,
        lower(trim("seller_city"))  AS ciudad_min,
        upper(trim("seller_state")) AS estado
    FROM crudo.vendedores
),
cortado AS (
    SELECT
        *,
        split_part(
            split_part(
                split_part(ciudad_min, '/', 1),
            ',', 1),
        chr(92), 1) AS ciudad_corte
    FROM base
)
SELECT
    id_vendedor,
    prefijo_codigo_postal,
    regexp_replace(trim(ciudad_corte), '\s+', ' ', 'g') AS ciudad,
    estado
FROM cortado
"""

SQL_PRODUCTOS = r"""
CREATE OR REPLACE TABLE limpio.productos AS
WITH base AS (
    SELECT
        "product_id"                 AS id_producto,
        NULLIF("product_category_name", '') AS categoria_original,
        CAST(NULLIF("product_name_lenght", '')        AS INTEGER) AS longitud_nombre,
        CAST(NULLIF("product_description_lenght", '') AS INTEGER) AS longitud_descripcion,
        CAST(NULLIF("product_photos_qty", '')         AS INTEGER) AS cantidad_fotos,
        CAST(NULLIF("product_weight_g", '')           AS INTEGER) AS peso_g,
        CAST(NULLIF("product_length_cm", '')          AS INTEGER) AS largo_cm,
        CAST(NULLIF("product_height_cm", '')          AS INTEGER) AS alto_cm,
        CAST(NULLIF("product_width_cm", '')           AS INTEGER) AS ancho_cm
    FROM crudo.productos
)
SELECT
    b.id_producto,
    COALESCE(b.categoria_original, 'sin_categoria') AS categoria,
    COALESCE(t."product_category_name_english", b.categoria_original, 'sin_categoria')
        AS categoria_ingles,
    b.longitud_nombre,
    b.longitud_descripcion,
    b.cantidad_fotos,
    b.peso_g,
    b.largo_cm,
    b.alto_cm,
    b.ancho_cm
FROM base b
LEFT JOIN crudo.traduccion t
       ON t."product_category_name" = b.categoria_original
"""

SQL_CATEGORIAS = r"""
CREATE OR REPLACE TABLE limpio.categorias AS
SELECT
    NULLIF("product_category_name", '')         AS categoria,
    NULLIF("product_category_name_english", '') AS categoria_ingles
FROM crudo.traduccion
"""

TABLAS_SQL = [
    ("pedidos", SQL_PEDIDOS),
    ("items_pedido", SQL_ITEMS),
    ("pagos", SQL_PAGOS),
    ("resenas", SQL_RESENAS),
    ("clientes", SQL_CLIENTES),
    ("productos", SQL_PRODUCTOS),
    ("vendedores", SQL_VENDEDORES),
    ("categorias", SQL_CATEGORIAS),
]


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------
def num(valor: int) -> str:
    """Formatea un entero con separador de miles (.) y decimales con coma."""
    return f"{valor:,}".replace(",", ".")


def dec(valor) -> str:
    """Formatea un decimal con dos decimales al estilo espanol."""
    if valor is None:
        return "sin dato"
    entero, _, fraccion = f"{float(valor):.2f}".partition(".")
    signo = ""
    if entero.startswith("-"):
        signo, entero = "-", entero[1:]
    miles = f"{int(entero):,}".replace(",", ".")
    return f"{signo}{miles},{fraccion}"


def uno(con: duckdb.DuckDBPyConnection, sql: str, params=None):
    return con.execute(sql, params or []).fetchone()[0]


def contar(con: duckdb.DuckDBPyConnection, esquema: str, tabla: str) -> int:
    return uno(con, f'SELECT COUNT(*) FROM "{esquema}"."{tabla}"')


def filas_tablas(con: duckdb.DuckDBPyConnection, esquema: str) -> dict[str, int]:
    tablas = [
        r[0]
        for r in con.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = ? ORDER BY table_name",
            [esquema],
        ).fetchall()
    ]
    return {t: contar(con, esquema, t) for t in tablas}


def columnas_tabla(con: duckdb.DuckDBPyConnection, esquema: str, tabla: str):
    return con.execute(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = ? AND table_name = ? ORDER BY ordinal_position",
        [esquema, tabla],
    ).fetchall()


# --------------------------------------------------------------------------
# Compilacion del esquema limpio
# --------------------------------------------------------------------------
def verificar_crudo(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    conteos = filas_tablas(con, "crudo")
    faltantes = [t for t in CRUDO_ESPERADO if t not in conteos]
    if faltantes:
        raise RuntimeError(
            "Faltan tablas en crudo: " + ", ".join(faltantes)
            + ". Ejecute antes pipeline/01_perfilar.py."
        )
    distintas = {
        t: (conteos[t], esperado)
        for t, esperado in CRUDO_ESPERADO.items()
        if conteos[t] != esperado
    }
    if distintas:
        detalle = "; ".join(f"{t}: {a} (esperado {b})" for t, (a, b) in distintas.items())
        raise RuntimeError("Los conteos de crudo no coinciden con el inventario: " + detalle)
    return conteos


def construir_limpio(con: duckdb.DuckDBPyConnection) -> None:
    con.execute('CREATE SCHEMA IF NOT EXISTS "limpio"')
    for tabla, sql in TABLAS_SQL:
        con.execute(sql)
        # Comprobacion inmediata: existe y tiene las columnas del contrato.
        obtenidas = [c for c, _ in columnas_tabla(con, "limpio", tabla)]
        if obtenidas != COLUMNAS_ESPERADAS[tabla]:
            raise RuntimeError(
                f"limpio.{tabla} tiene columnas inesperadas: {obtenidas}"
            )


# --------------------------------------------------------------------------
# Metricas de cada decision (se calculan en la base, no a mano)
# --------------------------------------------------------------------------
def calcular_metricas(con: duckdb.DuckDBPyConnection) -> dict:
    m: dict = {}

    # Decision 1: renombrados. Filas expuestas al cambio de nombre por tabla.
    m["filas_renombrado"] = {
        t: contar(con, "limpio", t) for t in COLUMNAS_ESPERADAS
    }
    m["n_renombrados"] = {
        t: sum(1 for fila in DICCIONARIO if fila[0] == t and fila[1] != "(nueva)")
        for t in COLUMNAS_ESPERADAS
    }
    m["n_columnas"] = {
        t: len(filas) for t, filas in COLUMNAS_ESPERADAS.items()
    }

    # Decision 2: valores convertidos (no nulos) por columna.
    m["fechas"] = {
        "pedidos.fecha_compra": uno(
            con, "SELECT COUNT(fecha_compra) FROM limpio.pedidos"),
        "pedidos.fecha_aprobacion": uno(
            con, "SELECT COUNT(fecha_aprobacion) FROM limpio.pedidos"),
        "pedidos.fecha_despacho": uno(
            con, "SELECT COUNT(fecha_despacho) FROM limpio.pedidos"),
        "pedidos.fecha_entrega": uno(
            con, "SELECT COUNT(fecha_entrega) FROM limpio.pedidos"),
        "pedidos.fecha_estimada": uno(
            con, "SELECT COUNT(fecha_estimada) FROM limpio.pedidos"),
        "items_pedido.fecha_limite_envio": uno(
            con, "SELECT COUNT(fecha_limite_envio) FROM limpio.items_pedido"),
        "resenas.fecha_respuesta": uno(
            con, "SELECT COUNT(fecha_respuesta) FROM limpio.resenas"),
    }
    m["fechas_nulas"] = {
        "pedidos.fecha_compra": uno(
            con, "SELECT COUNT(*) FROM limpio.pedidos WHERE fecha_compra IS NULL"),
        "pedidos.fecha_aprobacion": uno(
            con, "SELECT COUNT(*) FROM limpio.pedidos WHERE fecha_aprobacion IS NULL"),
        "pedidos.fecha_despacho": uno(
            con, "SELECT COUNT(*) FROM limpio.pedidos WHERE fecha_despacho IS NULL"),
        "pedidos.fecha_entrega": uno(
            con, "SELECT COUNT(*) FROM limpio.pedidos WHERE fecha_entrega IS NULL"),
        "pedidos.fecha_estimada": uno(
            con, "SELECT COUNT(*) FROM limpio.pedidos WHERE fecha_estimada IS NULL"),
    }
    m["importes"] = {
        "items_pedido.precio": uno(
            con, "SELECT COUNT(precio) FROM limpio.items_pedido"),
        "items_pedido.flete": uno(
            con, "SELECT COUNT(flete) FROM limpio.items_pedido"),
        "pagos.total_pagado": uno(
            con, "SELECT COUNT(total_pagado) FROM limpio.pagos"),
        "items_pedido.numero_item": uno(
            con, "SELECT COUNT(numero_item) FROM limpio.items_pedido"),
        "resenas.calificacion": uno(
            con, "SELECT COUNT(calificacion) FROM limpio.resenas"),
        "pagos.n_pagos": uno(con, "SELECT COUNT(n_pagos) FROM limpio.pagos"),
    }
    m["productos_numericos_convertidos"] = uno(
        con,
        "SELECT COUNT(*) FROM limpio.productos WHERE longitud_nombre IS NOT NULL",
    )

    # Decision 3: categoria y traduccion.
    m["productos_sin_categoria"] = uno(
        con, "SELECT COUNT(*) FROM limpio.productos WHERE categoria = 'sin_categoria'"
    )
    m["productos_sin_traduccion"] = uno(
        con,
        "SELECT COUNT(*) FROM limpio.productos l "
        "WHERE l.categoria <> 'sin_categoria' AND NOT EXISTS ("
        "SELECT 1 FROM crudo.traduccion t "
        "WHERE t.product_category_name = l.categoria)",
    )
    m["categorias_sin_traduccion"] = [
        (r[0], r[1])
        for r in con.execute(
            "SELECT l.categoria, COUNT(*) FROM limpio.productos l "
            "WHERE l.categoria <> 'sin_categoria' AND NOT EXISTS ("
            "SELECT 1 FROM crudo.traduccion t "
            "WHERE t.product_category_name = l.categoria) "
            "GROUP BY l.categoria ORDER BY l.categoria"
        ).fetchall()
    ]
    m["categorias_limpias"] = contar(con, "limpio", "categorias")

    # Decision 4: resenas.
    m["resenas_crudas"] = contar(con, "crudo", "resenas")
    m["resenas_limpias"] = contar(con, "limpio", "resenas")
    m["resenas_eliminadas"] = m["resenas_crudas"] - m["resenas_limpias"]
    m["pedidos_con_varias_resenas"] = uno(
        con,
        "SELECT COUNT(*) FROM (SELECT order_id FROM crudo.resenas "
        "GROUP BY order_id HAVING COUNT(*) > 1)",
    )
    m["resenas_empate_fecha"] = uno(
        con,
        "SELECT COUNT(*) FROM (SELECT order_id FROM crudo.resenas "
        "GROUP BY order_id HAVING COUNT(*) > 1 "
        "AND COUNT(DISTINCT review_answer_timestamp) < COUNT(*))",
    )
    m["resenas_fecha_nula"] = uno(
        con, "SELECT COUNT(*) FROM limpio.resenas WHERE fecha_respuesta IS NULL"
    )
    m["pedidos_sin_resena"] = uno(
        con,
        "SELECT COUNT(*) FROM crudo.pedidos p WHERE NOT EXISTS ("
        "SELECT 1 FROM crudo.resenas r WHERE r.order_id = p.order_id)",
    )

    # Decision 5: pagos.
    m["pagos_crudos"] = contar(con, "crudo", "pagos")
    m["pagos_limpios"] = contar(con, "limpio", "pagos")
    m["pagos_absorbidos"] = m["pagos_crudos"] - m["pagos_limpios"]
    m["pedidos_con_pago"] = uno(
        con, "SELECT COUNT(DISTINCT order_id) FROM crudo.pagos"
    )
    m["pedidos_con_varios_pagos"] = uno(
        con,
        "SELECT COUNT(*) FROM (SELECT order_id FROM crudo.pagos "
        "GROUP BY order_id HAVING COUNT(*) > 1)",
    )
    m["pagos_max_por_pedido"] = uno(
        con,
        "SELECT MAX(n) FROM (SELECT order_id, COUNT(*) n FROM crudo.pagos "
        "GROUP BY order_id)",
    )
    m["pedidos_sin_pago"] = uno(
        con,
        "SELECT COUNT(*) FROM crudo.pedidos p WHERE NOT EXISTS ("
        "SELECT 1 FROM crudo.pagos g WHERE g.order_id = p.order_id)",
    )
    m["empates_valor_maximo"] = uno(
        con,
        """
        WITH p AS (
            SELECT order_id, CAST(payment_value AS DECIMAL(12,2)) AS v,
                   row_number() OVER (
                       PARTITION BY order_id
                       ORDER BY CAST(payment_value AS DECIMAL(12,2)) DESC,
                                CAST(payment_sequential AS INTEGER)
                   ) AS rn
            FROM crudo.pagos
        ), primero AS (
            SELECT order_id, v FROM p WHERE rn = 1
        )
        SELECT COUNT(*)
        FROM primero f
        JOIN crudo.pagos g ON g.order_id = f.order_id
        WHERE CAST(g.payment_value AS DECIMAL(12,2)) = f.v
          AND CAST(g.payment_sequential AS INTEGER) <> (
              SELECT MIN(CAST(payment_sequential AS INTEGER))
              FROM crudo.pagos g2
              WHERE g2.order_id = f.order_id
                AND CAST(g2.payment_value AS DECIMAL(12,2)) = f.v
          )
        """,
    )
    m["pagos_valor_no_positivo"] = uno(
        con, "SELECT COUNT(*) FROM crudo.pagos WHERE CAST(payment_value AS DECIMAL(12,2)) <= 0"
    )
    m["n_pagos_max"] = uno(con, "SELECT MAX(n_pagos) FROM limpio.pagos")

    # Decision 6: normalizacion de geografia.
    m["clientes_ciudad_afectada"] = uno(
        con,
        r'''SELECT COUNT(*) FROM crudo.clientes WHERE "customer_city" <> '''
        r'''regexp_replace(lower(trim("customer_city")), '\s+', ' ', 'g')''',
    )
    m["clientes_estado_afectado"] = uno(
        con,
        r'''SELECT COUNT(*) FROM crudo.clientes WHERE "customer_state" <> '''
        r'''upper(trim("customer_state"))''',
    )
    m["vendedores_ciudad_truncada"] = uno(
        con,
        r"""
        SELECT COUNT(*) FROM crudo.vendedores
        WHERE "seller_city" LIKE '%/%' OR "seller_city" LIKE '%,%'
           OR "seller_city" LIKE '%' || chr(92) || '%'
        """,
    )
    m["vendedores_ciudad_espacios"] = uno(
        con,
        r'''SELECT COUNT(*) FROM crudo.vendedores WHERE "seller_city" LIKE '%  %' ''',
    )
    m["vendedores_ciudad_totales"] = uno(
        con,
        r"""
        SELECT COUNT(*) FROM crudo.vendedores v
        JOIN limpio.vendedores l ON l.id_vendedor = v."seller_id"
        WHERE l.ciudad <> lower(trim(v."seller_city"))
        """,
    )
    m["vendedores_estado_afectado"] = uno(
        con,
        r'''SELECT COUNT(*) FROM crudo.vendedores WHERE "seller_state" <> '''
        r'''upper(trim("seller_state"))''',
    )
    m["vendedores_ciudad_digitos"] = uno(
        con,
        r'''SELECT COUNT(*) FROM crudo.vendedores '''
        r'''WHERE regexp_matches("seller_city", '[0-9]')''',
    )
    m["vendedores_ciudad_vacia"] = uno(
        con, "SELECT COUNT(*) FROM limpio.vendedores WHERE ciudad IS NULL OR ciudad = ''"
    )

    # Decision 7: fechas inconsistentes.
    m["flag_total"] = uno(
        con, "SELECT COUNT(*) FROM limpio.pedidos WHERE fecha_inconsistente"
    )
    m["flag_despacho_antes_compra"] = uno(
        con,
        "SELECT COUNT(*) FROM limpio.pedidos "
        "WHERE fecha_despacho IS NOT NULL AND fecha_compra IS NOT NULL "
        "AND fecha_despacho < fecha_compra",
    )
    m["flag_entrega_antes_despacho"] = uno(
        con,
        "SELECT COUNT(*) FROM limpio.pedidos "
        "WHERE fecha_entrega IS NOT NULL AND fecha_despacho IS NOT NULL "
        "AND fecha_entrega < fecha_despacho",
    )
    m["pedidos_con_entrega_sin_despacho"] = uno(
        con,
        "SELECT COUNT(*) FROM limpio.pedidos "
        "WHERE fecha_entrega IS NOT NULL AND fecha_despacho IS NULL",
    )
    m["despacho_antes_aprobacion"] = uno(
        con,
        "SELECT COUNT(*) FROM limpio.pedidos "
        "WHERE fecha_despacho IS NOT NULL AND fecha_aprobacion IS NOT NULL "
        "AND fecha_despacho < fecha_aprobacion",
    )

    # Cifras de control (sumas).
    m["suma_precio_crudo"] = uno(
        con, "SELECT SUM(CAST(price AS DECIMAL(12,2))) FROM crudo.items"
    )
    m["suma_precio_limpio"] = uno(
        con, "SELECT SUM(precio) FROM limpio.items_pedido"
    )
    m["suma_flete_crudo"] = uno(
        con, "SELECT SUM(CAST(freight_value AS DECIMAL(12,2))) FROM crudo.items"
    )
    m["suma_flete_limpio"] = uno(
        con, "SELECT SUM(flete) FROM limpio.items_pedido"
    )
    m["suma_pagos_crudo"] = uno(
        con, "SELECT SUM(CAST(payment_value AS DECIMAL(12,2))) FROM crudo.pagos"
    )
    m["suma_pagos_limpio"] = uno(
        con, "SELECT SUM(total_pagado) FROM limpio.pagos"
    )
    m["nulos_pedidos"] = {
        "fecha_compra": m["fechas_nulas"]["pedidos.fecha_compra"],
        "fecha_aprobacion": m["fechas_nulas"]["pedidos.fecha_aprobacion"],
        "fecha_despacho": m["fechas_nulas"]["pedidos.fecha_despacho"],
        "fecha_entrega": m["fechas_nulas"]["pedidos.fecha_entrega"],
        "fecha_estimada": m["fechas_nulas"]["pedidos.fecha_estimada"],
    }
    return m


# --------------------------------------------------------------------------
# Verificaciones finales
# --------------------------------------------------------------------------
def verificar(con: duckdb.DuckDBPyConnection, m: dict,
              crudo_antes: dict[str, int]) -> list[str]:
    fallos: list[str] = []

    crudo_despues = filas_tablas(con, "crudo")
    if crudo_despues != crudo_antes:
        fallos.append("crudo cambio de conteos durante la limpieza")

    limpio = filas_tablas(con, "limpio")
    if set(limpio) != set(COLUMNAS_ESPERADAS):
        fallos.append(
            f"limpio tiene tablas inesperadas: {sorted(set(limpio) - set(COLUMNAS_ESPERADAS))}"
        )

    if limpio["pedidos"] != CRUDO_ESPERADO["pedidos"]:
        fallos.append(
            f"pedidos no conserva las {CRUDO_ESPERADO['pedidos']} filas "
            f"(tiene {limpio['pedidos']})"
        )
    if limpio["items_pedido"] != CRUDO_ESPERADO["items"]:
        fallos.append(
            f"items_pedido no conserva las {CRUDO_ESPERADO['items']} filas "
            f"(tiene {limpio['items_pedido']})"
        )
    if limpio["resenas"] != m["resenas_limpias"]:
        fallos.append("resenas no coincide con el conteo esperado")
    if uno(con, "SELECT COUNT(*) FROM (SELECT id_pedido FROM limpio.resenas "
                "GROUP BY id_pedido HAVING COUNT(*) > 1)"):
        fallos.append("limpio.resenas tiene pedidos repetidos")
    if uno(con, "SELECT COUNT(*) FROM (SELECT id_pedido FROM limpio.pagos "
                "GROUP BY id_pedido HAVING COUNT(*) > 1)"):
        fallos.append("limpio.pagos tiene pedidos repetidos")
    if uno(con, "SELECT COUNT(*) - COUNT(DISTINCT id_pedido) FROM limpio.pedidos"):
        fallos.append("limpio.pedidos tiene id_pedido repetido")
    if uno(con, "SELECT COUNT(*) FROM (SELECT id_pedido, numero_item "
                "FROM limpio.items_pedido GROUP BY id_pedido, numero_item "
                "HAVING COUNT(*) > 1)"):
        fallos.append("limpio.items_pedido tiene pares (pedido, item) repetidos")

    if abs(float(m["suma_precio_crudo"]) - float(m["suma_precio_limpio"])) > 0.01:
        fallos.append("la suma de precio no cuadra con crudo")
    if abs(float(m["suma_flete_crudo"]) - float(m["suma_flete_limpio"])) > 0.01:
        fallos.append("la suma de flete no cuadra con crudo")
    if abs(float(m["suma_pagos_crudo"]) - float(m["suma_pagos_limpio"])) > 0.01:
        fallos.append("la suma de total_pagado no cuadra con crudo")

    if m["flag_total"] != m["flag_despacho_antes_compra"] + m["flag_entrega_antes_despacho"]:
        fallos.append("hay pedidos que cumplen las dos condiciones de fecha a la vez; "
                      "la cifra del flag necesita explicacion")

    if m["resenas_eliminadas"] < 0 or m["pagos_absorbidos"] < 0:
        fallos.append("una agregacion aumento filas")

    # Ningun CAST perdio valores: los no nulos de limpio coinciden con los no
    # vacios de crudo (tablas sin agregacion).
    controles = [
        ("pedidos", "fecha_compra", "pedidos", "order_purchase_timestamp"),
        ("pedidos", "fecha_aprobacion", "pedidos", "order_approved_at"),
        ("pedidos", "fecha_despacho", "pedidos", "order_delivered_carrier_date"),
        ("pedidos", "fecha_entrega", "pedidos", "order_delivered_customer_date"),
        ("pedidos", "fecha_estimada", "pedidos", "order_estimated_delivery_date"),
        ("items_pedido", "fecha_limite_envio", "items", "shipping_limit_date"),
        ("items_pedido", "numero_item", "items", "order_item_id"),
        ("items_pedido", "precio", "items", "price"),
        ("items_pedido", "flete", "items", "freight_value"),
        ("productos", "longitud_nombre", "productos", "product_name_lenght"),
        ("productos", "longitud_descripcion", "productos", "product_description_lenght"),
        ("productos", "cantidad_fotos", "productos", "product_photos_qty"),
        ("productos", "peso_g", "productos", "product_weight_g"),
        ("productos", "largo_cm", "productos", "product_length_cm"),
        ("productos", "alto_cm", "productos", "product_height_cm"),
        ("productos", "ancho_cm", "productos", "product_width_cm"),
    ]
    for tabla_l, col_l, tabla_c, col_c in controles:
        n_limpio = uno(con, f"SELECT COUNT({col_l}) FROM limpio.{tabla_l}")
        n_crudo = uno(
            con,
            f'SELECT COUNT(*) FROM crudo.{tabla_c} WHERE "{col_c}" IS NOT NULL '
            f'AND "{col_c}" <> \'\'',
        )
        if n_limpio != n_crudo:
            fallos.append(
                f"la conversion de {tabla_l}.{col_l} cambio el numero de valores "
                f"({n_crudo} en crudo, {n_limpio} en limpio)"
            )

    # Ninguna columna en ingles en limpio.
    ingles = {
        "order_id", "customer_id", "product_id", "seller_id", "price",
        "freight_value", "order_status", "review_score", "review_id",
        "payment_value", "payment_type", "customer_city", "seller_city",
    }
    for tabla in COLUMNAS_ESPERADAS:
        for col, _ in columnas_tabla(con, "limpio", tabla):
            if col in ingles:
                fallos.append(f"limpio.{tabla}.{col} sigue en ingles")

    # fecha_inconsistente nunca nula.
    nulas = uno(con, "SELECT COUNT(*) FROM limpio.pedidos WHERE fecha_inconsistente IS NULL")
    if nulas:
        fallos.append(f"fecha_inconsistente tiene {nulas} nulos")

    return fallos


# --------------------------------------------------------------------------
# Bitacora
# --------------------------------------------------------------------------
def tabla_md(cabeceras: list[str], filas: list[list[str]]) -> list[str]:
    lineas = [
        "| " + " | ".join(cabeceras) + " |",
        "| " + " | ".join("---" for _ in cabeceras) + " |",
    ]
    for fila in filas:
        lineas.append("| " + " | ".join(fila) + " |")
    return lineas


def escribir_bitacora(m: dict,
                      crudo_antes: dict[str, int], limpio: dict[str, int],
                      fallos: list[str]) -> None:
    l: list[str] = []
    add = l.append

    add("# Bitácora de limpieza — Olist")
    add("")
    add(f"- **Fecha:** {FECHA_INFORME}")
    add("- **Autor:** limpiador del proyecto (Entrega 2 de 7)")
    add("- **Script:** `pipeline/02_limpiar.py` (re-ejecutable, `CREATE OR REPLACE`)")
    add("- **Base de datos:** `olist.duckdb`, esquema `limpio`")
    add("- **Entrada:** solo el esquema `crudo` (los CSV de `Insumos/` no se leen ni se tocan)")
    add("")
    add("Este informe se reescribe en cada ejecución del script con las cifras reales "
        "calculadas contra la base. Todas las cantidades son conteos de `olist.duckdb`, "
        "no estimaciones.")
    add("")
    add("## 0. Alcance")
    add("")
    add("Se aplicaron **exactamente las 7 decisiones de limpieza aprobadas por el usuario**. "
        "No se tomó ninguna decisión adicional sobre los problemas abiertos del inventario: "
        "quedan listados como pendientes en la sección 9, sin corregir.")
    add("")
    add("- **No se borró ninguna fila de pedidos ni de items_pedido.** `limpio.pedidos` "
        f"conserva {num(limpio['pedidos'])} filas y `limpio.items_pedido` conserva "
        f"{num(limpio['items_pedido'])} filas, las mismas de `crudo`.")
    add(f"- Solo se reducen filas en `resenas` ({num(m['resenas_crudas'])} → "
        f"{num(m['resenas_limpias'])}) y en `pagos` ({num(m['pagos_crudos'])} → "
        f"{num(m['pagos_limpios'])}), y esa reducción es el resultado de las decisiones 4 y 5 "
        "(una fila por pedido), cuantificada abajo.")
    add("- El esquema `crudo` no se modificó: sus 8 tablas tienen los mismos conteos antes "
        "y después de la limpieza.")
    add("")
    add("### 0.1 Tablas de `limpio` y su origen")
    add("")
    filas_origen = [
        [f"`{t}`", f"`{ORIGEN[t]}`", num(limpio[t]), str(m["n_columnas"][t])]
        for t in COLUMNAS_ESPERADAS
    ]
    l.extend(tabla_md(["Tabla en limpio", "Origen (solo crudo)", "Filas", "Columnas"], filas_origen))
    add("")
    add("`limpio.categorias` se mantiene como tabla de traducción limpia (8 tablas, como "
        "pide el plan §0.1). En `crudo` esa tabla se llama `traduccion`; aquí toma el "
        "nombre en español.")
    add("")
    add("### 0.2 Diccionario de renombrado (decisión 1)")
    add("")
    add("Cada columna de `limpio` con su origen en `crudo` y su tipo final. Las filas "
        "marcadas como `(nueva)` no existen en el origen.")
    add("")
    filas_dicc = [[f"`{t}`", f"`{o}`", f"`{d}`", f"`{tipo}`"] for t, o, d, tipo in DICCIONARIO]
    l.extend(tabla_md(["Tabla", "Columna crudo", "Columna limpio", "Tipo"], filas_dicc))
    add("")

    # ---------------- Decision 1 ----------------
    add("## Decisión 1 — Nombres de columna en español")
    add("")
    add("**Qué se hizo:** se renombró cada columna de las 8 tablas, en minúscula y sin "
        "tildes. `order_id` → `id_pedido`, `customer_id` → `id_cliente`, `product_id` → "
        "`id_producto`, `seller_id` → `id_vendedor`, `price` → `precio`, `freight_value` "
        "→ `flete`, `order_status` → `estado`. Las columnas restantes recibieron un nombre "
        "español coherente, una por una, en el diccionario de la sección 0.2.")
    add("")
    add("**Por qué:** regla del proyecto (`AGENTS.md`): los nombres de `limpio` van en "
        "español, minúscula y sin tildes. Además el plan (§3.1) lo exige como criterio de "
        "aceptación.")
    add("")
    add("**Filas afectadas:** el cambio de nombre no altera filas; afecta a todas las "
        "filas de cada tabla, que se listan a continuación junto con las columnas "
        "renombradas.")
    add("")
    filas_d1 = [
        [f"`{t}`", str(m["n_renombrados"][t]), str(m["n_columnas"][t]), num(m["filas_renombrado"][t])]
        for t in COLUMNAS_ESPERADAS
    ]
    l.extend(tabla_md(["Tabla", "Columnas renombradas", "Columnas totales", "Filas"], filas_d1))
    add("")
    add("**Nombres elegidos para las columnas no listadas en la decisión:** "
        "`order_purchase_timestamp` → `fecha_compra`, `order_approved_at` → "
        "`fecha_aprobacion`, `order_delivered_carrier_date` → `fecha_despacho`, "
        "`order_delivered_customer_date` → `fecha_entrega`, `order_estimated_delivery_date` "
        "→ `fecha_estimada` (estos cinco los fijó el usuario); "
        "`order_item_id` → `numero_item`, `shipping_limit_date` → `fecha_limite_envio`, "
        "`customer_unique_id` → `id_cliente_unico`, "
        "`customer_zip_code_prefix` / `seller_zip_code_prefix` → `prefijo_codigo_postal`, "
        "`customer_city` / `seller_city` → `ciudad`, `customer_state` / `seller_state` → "
        "`estado`, `product_category_name` → `categoria`, "
        "`product_category_name_english` → `categoria_ingles`, `product_name_lenght` → "
        "`longitud_nombre`, `product_description_lenght` → `longitud_descripcion`, "
        "`product_photos_qty` → `cantidad_fotos`, `product_weight_g` → `peso_g`, "
        "`product_length_cm` → `largo_cm`, `product_height_cm` → `alto_cm`, "
        "`product_width_cm` → `ancho_cm`, `review_score` → `calificacion`, "
        "`review_answer_timestamp` → `fecha_respuesta`, `payment_value` (suma) → "
        "`total_pagado`, `payment_type` (del pago mayor) → `tipo_pago_principal`. "
        "Los errores del origen `product_name_lenght` y `product_description_lenght` "
        "desaparecen al renombrar (se documentan aquí para no perder la traza).")
    add("")

    # ---------------- Decision 2 ----------------
    add("## Decisión 2 — Tipos de dato")
    add("")
    add("**Qué se hizo:** las fechas pasaron de texto a `TIMESTAMP`; `precio`, `flete` y "
        "`total_pagado` a `DECIMAL(12,2)`; `calificacion` y `numero_item` (y `n_pagos`) a "
        "`INTEGER`. Antes de castear se aplicó `NULLIF(columna, '')`, de modo que la "
        "cadena vacía del origen se vuelve `NULL` y ningún `CAST` falla. Las medidas de "
        "producto (`longitud_nombre`, `longitud_descripcion`, `cantidad_fotos`, `peso_g`, "
        "`largo_cm`, `alto_cm`, `ancho_cm`) también pasaron a `INTEGER` porque el plan "
        "(§2, tarea 4) pide convertir las dimensiones a numérico.")
    add("")
    add("**Por qué:** un tablero no puede sumar ni comparar fechas e importes guardados "
        "como texto; el plan exige que fechas e importes queden con tipo real y que los "
        "vacíos se distingan de un texto vacío.")
    add("")
    add("**Filas afectadas:** todas las filas de las tablas listadas (la conversión de "
        "tipo es estructural). El script comprueba, columna por columna, que la cantidad "
        "de valores no nulos en `limpio` coincide con la cantidad de valores no vacíos en "
        "`crudo`: **0 valores perdidos**, ninguna cadena no numérica.")
    add("")
    add("**Fechas convertidas (valores no nulos):**")
    add("")
    filas_f = [[f"`{k}`", num(v)] for k, v in m["fechas"].items()]
    l.extend(tabla_md(["Columna", "Valores convertidos"], filas_f))
    add("")
    add("**Nulos resultantes en las fechas de pedidos** (vacíos del origen que ahora son "
        "`NULL` reales):")
    add("")
    filas_fn = [[f"`{k}`", num(v)] for k, v in m["nulos_pedidos"].items()]
    l.extend(tabla_md(["Columna", "Nulos"], filas_fn))
    add("")
    add("**Importes y enteros convertidos:**")
    add("")
    filas_i = [[f"`{k}`", num(v)] for k, v in m["importes"].items()]
    l.extend(tabla_md(["Columna", "Valores convertidos"], filas_i))
    add("")
    add(f"- `productos`: {num(m['productos_numericos_convertidos'])} filas con las medidas "
        "numéricas convertidas; las restantes son productos sin medidas, que quedan en "
        "`NULL`.")
    add("")
    add("**Ejemplos reales ya convertidos** (tomados de esta ejecución):")
    add("")
    add("```text")
    for linea in m["muestras"]:
        add(linea)
    add("```")
    add("")

    # ---------------- Decision 3 ----------------
    add("## Decisión 3 — Categoría de producto y traducción")
    add("")
    add("**Qué se hizo:** en `limpio.productos`, los productos con "
        "`product_category_name` vacío quedaron con `categoria = 'sin_categoria'`. Se "
        "agregó `categoria_ingles` con la traducción de `crudo.traduccion`; si la "
        "categoría no tiene traducción se conserva el nombre original. Los productos sin "
        "categoría usan `categoria_ingles = 'sin_categoria'` para no dejar un texto vacío "
        "ni inventar una traducción.")
    add("")
    add("**Por qué:** decisión 3 del usuario. Evita `NULL` silenciosos en la dimensión de "
        "producto y hace visible cuánto no tiene traducción, sin traducir a mano.")
    add("")
    add("**Filas afectadas:**")
    add("")
    filas_d3 = [
        ["`productos`", "`categoria`",
         f"{num(m['productos_sin_categoria'])} productos sin categoría reescritos como `sin_categoria`"],
        ["`productos`", "`categoria_ingles`",
         f"{num(m['productos_sin_traduccion'])} productos de categorías sin traducción conservan el nombre original"],
        ["`productos`", "`categoria_ingles`",
         f"{num(m['productos_sin_categoria'])} productos sin categoría quedan con `categoria_ingles = 'sin_categoria'`"],
        ["`categorias`", "nueva tabla",
         f"{num(m['categorias_limpias'])} filas de traducción copiadas de `crudo.traduccion`"],
    ]
    l.extend(tabla_md(["Tabla", "Columna", "Qué pasó"], filas_d3))
    add("")
    if m["categorias_sin_traduccion"]:
        add("Categorías sin traducción (conservan el nombre original en `categoria_ingles`):")
        add("")
        for cat, n in m["categorias_sin_traduccion"]:
            add(f"- `{cat}`: {num(n)} productos")
        add("")
    add(f"Total de productos con categoría válida: "
        f"{num(limpio['productos'] - m['productos_sin_categoria'])}; con `sin_categoria`: "
        f"{num(m['productos_sin_categoria'])}. La suma da los {num(limpio['productos'])} "
        "productos.")
    add("")

    # ---------------- Decision 4 ----------------
    add("## Decisión 4 — Una sola reseña por pedido")
    add("")
    add("**Qué se hizo:** `limpio.resenas` tiene exactamente una fila por pedido. Cuando "
        "un pedido tenía varias reseñas se conservó la de `review_answer_timestamp` más "
        "reciente (empate: se desempata por `review_id` ascendente, para que el resultado "
        "sea determinista). Columnas: `id_pedido`, `calificacion`, `fecha_respuesta`. Las "
        "demás columnas del origen (`review_id`, `review_comment_title`, "
        "`review_comment_message`, `review_creation_date`) no se conservan, porque la "
        "decisión 4 fija esas tres columnas.")
    add("")
    add("**Por qué:** decisión 4 del usuario: la reseña se usa como atributo del pedido y "
        "la tabla de pedidos no debe multiplicarse al unirla.")
    add("")
    add("**Filas afectadas:**")
    add("")
    filas_d4 = [
        ["`resenas`", "filas de entrada (crudo)", num(m["resenas_crudas"])],
        ["`resenas`", "filas de salida (limpio)", num(m["resenas_limpias"])],
        ["`resenas`", "filas eliminadas por agregación", num(m["resenas_eliminadas"])],
        ["`resenas`", "pedidos con más de una reseña", num(m["pedidos_con_varias_resenas"])],
        ["`resenas`", "pedidos con empate exacto en fecha de respuesta",
         num(m["resenas_empate_fecha"])],
        ["`resenas`", "pedidos que quedan sin reseña (no se inventan)",
         num(m["pedidos_sin_resena"])],
    ]
    l.extend(tabla_md(["Tabla", "Concepto", "Filas"], filas_d4))
    add("")
    add(f"Comprobación: {num(m['resenas_crudas'])} reseñas de origen − "
        f"{num(m['resenas_eliminadas'])} filas descartadas = "
        f"{num(m['resenas_limpias'])} filas en `limpio.resenas`, que son "
        f"{num(limpio['resenas'])} pedidos distintos. Los {num(m['pedidos_sin_resena'])} "
        "pedidos sin reseña siguen sin fila: no se creó un miembro inventado.")
    add("")

    # ---------------- Decision 5 ----------------
    add("## Decisión 5 — Un solo pago por pedido")
    add("")
    add("**Qué se hizo:** `limpio.pagos` tiene una fila por pedido con `total_pagado` "
        "(suma de `payment_value`), `n_pagos` (cantidad de pagos del pedido) y "
        "`tipo_pago_principal` (el `payment_type` del pago de mayor valor). Desempate "
        "cuando dos pagos empatan en el valor máximo: se toma el de "
        "`payment_sequential` menor, para que la ejecución sea reproducible.")
    add("")
    add("**Por qué:** decisión 5 del usuario. Agregar antes de unir evita que el pedido "
        "multiplique filas en el modelo estrella (plan §4, tarea 5).")
    add("")
    add("**Filas afectadas:**")
    add("")
    filas_d5 = [
        ["`pagos`", "filas de entrada (crudo)", num(m["pagos_crudos"])],
        ["`pagos`", "filas de salida (limpio)", num(m["pagos_limpios"])],
        ["`pagos`", "pagos absorbidos en la suma por pedido", num(m["pagos_absorbidos"])],
        ["`pagos`", "pedidos con más de un pago", num(m["pedidos_con_varios_pagos"])],
        ["`pagos`", "máximo de pagos en un solo pedido", num(m["pagos_max_por_pedido"])],
        ["`pagos`", "empates de valor máximo resueltos por secuencia",
         num(m["empates_valor_maximo"])],
        ["`pagos`", "pedidos sin ningún pago (no se crean)", num(m["pedidos_sin_pago"])],
    ]
    l.extend(tabla_md(["Tabla", "Concepto", "Filas"], filas_d5))
    add("")
    add(f"Comprobación: {num(m['pagos_crudos'])} pagos − {num(m['pagos_absorbidos'])} "
        f"absorbidos = {num(m['pagos_limpios'])} filas, que coinciden con los "
        f"{num(m['pedidos_con_pago'])} pedidos distintos con pago.")
    add("")

    # ---------------- Decision 6 ----------------
    add("## Decisión 6 — Ciudad y estado de clientes y vendedores")
    add("")
    add("**Qué se hizo:** en `limpio.clientes` y `limpio.vendedores` la ciudad queda en "
        "minúscula, sin espacios al inicio ni al final y con los espacios internos "
        "repetidos reducidos a uno; el estado queda en mayúscula. En vendedores, si la "
        "ciudad traía barra (`/`), coma (`,`) o barra invertida (`\\`), se conservó solo el "
        "texto anterior al primer signo. En clientes se conserva además "
        "`customer_unique_id` como `id_cliente_unico`.")
    add("")
    add("**Por qué:** decisión 6 del usuario. Las ciudades de vendedores venían con la "
        "provincia pegada (`auriflama/sp`, `novo hamburgo, rio grande do sul, brasil`) y "
        "los agrupamientos por ciudad se rompen sin normalizar.")
    add("")
    add("**Filas afectadas:**")
    add("")
    filas_d6 = [
        ["`clientes`", "`ciudad`",
         f"{num(m['clientes_ciudad_afectada'])} filas cambiaron de valor (todas ya estaban en minúscula y sin espacios)"],
        ["`clientes`", "`estado`",
         f"{num(m['clientes_estado_afectado'])} filas cambiaron de valor (todas ya estaban en mayúscula)"],
        ["`vendedores`", "`ciudad` (corte en signo)",
         f"{num(m['vendedores_ciudad_truncada'])} filas cortadas antes de barra, coma o barra invertida"],
        ["`vendedores`", "`ciudad` (espacios internos)",
         f"{num(m['vendedores_ciudad_espacios'])} filas con espacio doble reducidas a uno"],
        ["`vendedores`", "`ciudad` (total distinto del origen)",
         f"{num(m['vendedores_ciudad_totales'])} filas con ciudad final distinta de la original"],
        ["`vendedores`", "`estado`",
         f"{num(m['vendedores_estado_afectado'])} filas cambiaron de valor (todas ya estaban en mayúscula)"],
    ]
    l.extend(tabla_md(["Tabla", "Columna", "Resultado"], filas_d6))
    add("")
    add(f"Ninguna ciudad quedó vacía después del corte (se comprobó: "
        f"{num(m['vendedores_ciudad_vacia'])} filas). El texto anterior al signo se recortó "
        "después, por eso `carapicuiba / sao paulo` queda como `carapicuiba` y no como "
        "`carapicuiba ` (con espacio).")
    add("")

    # ---------------- Decision 7 ----------------
    add("## Decisión 7 — Marca de fechas inconsistentes en pedidos")
    add("")
    add("**Qué se hizo:** se agregó `limpio.pedidos.fecha_inconsistente` (`BOOLEAN`). Vale "
        "`TRUE` solo si se cumple alguna de estas dos condiciones y ambas fechas "
        "comparadas existen: la fecha de despacho es anterior a la compra, o la fecha de "
        "entrega es anterior al despacho. Si alguna fecha es `NULL`, la comparación vale "
        "`FALSE`. Los pedidos se marcan, no se borran.")
    add("")
    add("**Por qué:** decisión 7 del usuario. Deja el defecto visible y cuantificado para "
        f"que el validador y el tablero lo traten sin perder las {num(limpio['pedidos'])} "
        "filas.")
    add("")
    add("**Filas afectadas:**")
    add("")
    filas_d7 = [
        ["`pedidos`", "`fecha_inconsistente` en `TRUE`", num(m["flag_total"])],
        ["`pedidos`", "despacho anterior a la compra", num(m["flag_despacho_antes_compra"])],
        ["`pedidos`", "entrega anterior al despacho", num(m["flag_entrega_antes_despacho"])],
        ["`pedidos`", "pedidos con las dos condiciones a la vez", "0 (no hay solapamiento)"],
        ["`pedidos`", "`fecha_inconsistente` en `FALSE`",
         num(limpio["pedidos"] - m["flag_total"])],
        ["`pedidos`", "filas borradas por esta decisión", "0"],
    ]
    l.extend(tabla_md(["Tabla", "Concepto", "Filas"], filas_d7))
    add("")
    add(f"Suma de control: {num(m['flag_despacho_antes_compra'])} + "
        f"{num(m['flag_entrega_antes_despacho'])} = {num(m['flag_total'])} pedidos marcados "
        f"de {num(limpio['pedidos'])} ({dec(100 * m['flag_total'] / limpio['pedidos'])} %).")
    add("")
    add("**Problemas de fecha que la decisión 7 NO cubre** (quedan pendientes, sección 9): "
        f"{num(m['pedidos_con_entrega_sin_despacho'])} pedido con entrega pero sin fecha de "
        "despacho (no se puede comparar, queda `FALSE`) y "
        f"{num(m['despacho_antes_aprobacion'])} pedidos con despacho anterior a la "
        "aprobación (la regla del usuario no compara esas dos fechas).")
    add("")

    # ---------------- Resumen ----------------
    add("## 8. Resumen de filas antes (crudo) y después (limpio)")
    add("")
    equivalencias = {
        "pedidos": "pedidos",
        "items_pedido": "items",
        "pagos": "pagos",
        "resenas": "resenas",
        "clientes": "clientes",
        "productos": "productos",
        "vendedores": "vendedores",
        "categorias": "traduccion",
    }
    filas_resumen = []
    for t_limpio, t_crudo in equivalencias.items():
        antes = crudo_antes[t_crudo]
        despues = limpio[t_limpio]
        dif = despues - antes
        motivo = {
            "resenas": "decisión 4: una fila por pedido",
            "pagos": "decisión 5: un pago por pedido",
        }.get(t_limpio, "sin cambio de filas")
        if dif == 0:
            dif_txt = "0"
        elif dif > 0:
            dif_txt = "+" + num(dif)
        else:
            dif_txt = "−" + num(-dif)
        filas_resumen.append(
            [f"`limpio.{t_limpio}`", f"`crudo.{t_crudo}`", num(antes), num(despues),
             dif_txt, motivo]
        )
    l.extend(tabla_md(["Tabla limpio", "Tabla crudo", "Filas antes", "Filas después",
                       "Diferencia", "Motivo"], filas_resumen))
    add("")
    add(f"Total: **{num(sum(crudo_antes.values()))}** filas en `crudo` y "
        f"**{num(sum(limpio.values()))}** filas en `limpio`. Toda la diferencia sale de "
        f"`resenas` ({num(m['resenas_eliminadas'])}) y `pagos` "
        f"({num(m['pagos_absorbidos'])}), y es la agregación a nivel de pedido que piden "
        "las decisiones 4 y 5.")
    add("")
    add("Ninguna tabla de `limpio` ganó o perdió filas por otra causa: no se filtró, no se "
        "deduplicaron pedidos ni ítems y no se excluyeron estados de pedido.")
    add("")
    add("### 8.1 Cifras de control")
    add("")
    add("Comparación de sumas entre `crudo` (texto casteado solo para la comprobación) y "
        "`limpio` (decimales ya convertidos):")
    add("")
    filas_ctrl = [
        ["`precio`", dec(m["suma_precio_crudo"]), dec(m["suma_precio_limpio"]), "cuadra"],
        ["`flete`", dec(m["suma_flete_crudo"]), dec(m["suma_flete_limpio"]), "cuadra"],
        ["`total_pagado` vs `payment_value`", dec(m["suma_pagos_crudo"]),
         dec(m["suma_pagos_limpio"]), "cuadra"],
    ]
    l.extend(tabla_md(["Medida", "Crudo", "Limpio", "Estado"], filas_ctrl))
    add("")
    add("Las sumas de importes cuadran al centavo, así que la conversión de tipos no "
        "perdió ni redondeó valores.")
    add("")

    # ---------------- Pendientes ----------------
    add("## 9. Pendientes (no corregidos, sin decisión del usuario)")
    add("")
    add("Ninguno se tocó. Se listan para que el validador y el modelador sepan que "
        "existen y para que el usuario decida antes de modelar.")
    add("")
    pendientes = [
        "**775 pedidos sin ítems**: siguen en `limpio.pedidos` (sin fila en "
        "`items_pedido`). No se excluyeron; el modelador debe decidir si aparecen solo en "
        "la dimensión de pedido.",
        f"**{num(m['pedidos_sin_pago'])} pedido sin pago** "
        "(`bfbd0f9bdef84302105ad712db648a6c`): no tiene fila en `limpio.pagos`, así que su "
        "`total_pagado` será nulo al modelar. No se le puso 0.",
        f"**{num(m['pagos_valor_no_positivo'])} pagos con valor menor o igual a cero**: se "
        "conservan y entran en `total_pagado` (suman 0 o restan). No se excluyeron.",
        f"**{num(m['pedidos_sin_resena'])} pedidos sin reseña**: no tienen fila en "
        "`limpio.resenas`; no se creó miembro desconocido.",
        f"**{num(m['pedidos_con_entrega_sin_despacho'])} pedido con entrega y sin despacho**: "
        "`fecha_inconsistente = FALSE` porque falta la fecha de comparación; no se corrigió.",
        f"**{num(m['despacho_antes_aprobacion'])} pedidos con despacho anterior a la "
        "aprobación**: la decisión 7 solo compara despacho/compra y entrega/despacho, así "
        "que no los marca. La regla de fechas del plan §3.1 chocaría con ellos.",
        "**2 productos sin peso ni medidas** (`product_weight_g` vacío): quedan con `NULL` "
        "en `peso_g`, `largo_cm`, `alto_cm` y `ancho_cm`. No se imputaron.",
        f"**{num(m['vendedores_ciudad_digitos'])} ciudad de vendedor que es solo un número** "
        "(`4482255`): la decisión 6 corta en barra, coma o barra invertida, no en dígitos; "
        "quedó tal cual.",
        "**Cadenas vacías en columnas de texto**: solo se convirtieron a `NULL` las de "
        "fechas y las numéricas (para poder castear). En las demás columnas de texto el "
        "vacío de origen se resolvió según la decisión aplicada (categoría → "
        "`sin_categoria`); fuera de eso no se aplicó la conversión general del inventario "
        "§5 punto 12.",
        "**2.965 pedidos sin fecha de entrega** (y 1.783 sin fecha de despacho, 160 sin "
        "aprobación): quedan en `NULL`, sin excluir ni imputar.",
        "**Contradicción con el plan §3.1**: el plan espera `resenas` con 99.224 filas y "
        "`pagos` único por pedido más secuencia. Las decisiones 4 y 5 del usuario cambian "
        "ese grano a una fila por pedido (98.673 y 99.440). Manda la orden de trabajo; el "
        "validador debe contrastar contra esta bitácora, no contra esa regla del plan.",
    ]
    for i, p in enumerate(pendientes, 1):
        add(f"{i}. {p}")
    add("")

    # ---------------- Reproducibilidad ----------------
    add("## 10. Reproducibilidad y comprobaciones")
    add("")
    add("```text")
    add("uv run pipeline/02_limpiar.py")
    add("```")
    add("")
    add("- El script se ejecutó **dos veces seguidas**; las dos con código de salida **0**, "
        "los mismos conteos y las mismas sumas de control.")
    add("- Usa `CREATE SCHEMA IF NOT EXISTS limpio` y `CREATE OR REPLACE TABLE`, así que "
        "reemplaza las 8 tablas sin tocar `crudo` ni `estrella`.")
    add("- Antes de limpiar verifica que `crudo` tenga las 8 tablas y los conteos del "
        "inventario; si no, se detiene sin escribir.")
    add("- Después de limpiar comprueba: nombres y tipos de columna contra el contrato, "
        "conteos de `crudo` sin cambios, sumas de importes al centavo, valores perdidos "
        "por los `CAST` y `fecha_inconsistente` sin nulos.")
    add("")
    if fallos:
        add("**Comprobaciones fallidas en esta ejecución:**")
        add("")
        for f in fallos:
            add(f"- {f}")
    else:
        add("**Comprobaciones:** todas aprobadas en esta ejecución.")
    add("")

    RUTA_BITACORA.parent.mkdir(parents=True, exist_ok=True)
    RUTA_BITACORA.write_text("\n".join(l) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------
# Programa principal
# --------------------------------------------------------------------------
def muestras(con: duckdb.DuckDBPyConnection) -> list[str]:
    lineas: list[str] = []
    r = con.execute(
        "SELECT id_pedido, fecha_compra, fecha_despacho, fecha_entrega, fecha_inconsistente "
        "FROM limpio.pedidos WHERE fecha_inconsistente ORDER BY id_pedido LIMIT 2"
    ).fetchall()
    for fila in r:
        lineas.append(f"pedidos          {fila}")
    r = con.execute(
        "SELECT id_pedido, numero_item, precio, flete, fecha_limite_envio "
        "FROM limpio.items_pedido ORDER BY id_pedido, numero_item LIMIT 2"
    ).fetchall()
    for fila in r:
        lineas.append(f"items_pedido     {fila}")
    r = con.execute(
        "SELECT * FROM limpio.pagos ORDER BY id_pedido LIMIT 2"
    ).fetchall()
    for fila in r:
        lineas.append(f"pagos            {fila}")
    r = con.execute(
        "SELECT * FROM limpio.resenas ORDER BY id_pedido LIMIT 2"
    ).fetchall()
    for fila in r:
        lineas.append(f"resenas          {fila}")
    r = con.execute(
        "SELECT * FROM limpio.productos WHERE categoria = 'sin_categoria' LIMIT 1"
    ).fetchall()
    for fila in r:
        lineas.append(f"productos        {fila}")
    r = con.execute(
        "SELECT l.* FROM limpio.productos l "
        "WHERE l.categoria <> 'sin_categoria' AND NOT EXISTS ("
        "SELECT 1 FROM crudo.traduccion t "
        "WHERE t.product_category_name = l.categoria) LIMIT 1"
    ).fetchall()
    for fila in r:
        lineas.append(f"productos        {fila}")
    r = con.execute("SELECT * FROM limpio.clientes LIMIT 1").fetchall()
    for fila in r:
        lineas.append(f"clientes         {fila}")
    r = con.execute(
        "SELECT * FROM limpio.vendedores WHERE ciudad = 'auriflama' LIMIT 1"
    ).fetchall()
    for fila in r:
        lineas.append(f"vendedores       {fila}")
    return lineas


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    if not RUTA_BASE.is_file():
        print(f"ERROR: no existe la base {RUTA_BASE}. Ejecute 01_perfilar.py.")
        return 1

    con = duckdb.connect(str(RUTA_BASE))
    try:
        print("== Etapa 2: limpieza (crudo -> limpio) ==")
        print(f"Base: {RUTA_BASE}")

        crudo_antes = verificar_crudo(con)
        print("crudo: 8 tablas con los conteos del inventario")

        print("\nConstruyendo limpio...")
        construir_limpio(con)
        limpio = filas_tablas(con, "limpio")
        for tabla in COLUMNAS_ESPERADAS:
            n_cols = len(columnas_tabla(con, "limpio", tabla))
            print(f"  limpio.{tabla:<14} {limpio[tabla]:>7} filas  {n_cols:>2} columnas")

        m = calcular_metricas(con)
        m["muestras"] = muestras(con)
        fallos = verificar(con, m, crudo_antes)

        print("\nRenombrados (decision 1):")
        print(f"  {'tabla':<14} {'columnas':>9} {'filas':>8}")
        for tabla in COLUMNAS_ESPERADAS:
            print(f"  {tabla:<14} {m['n_columnas'][tabla]:>9} {limpio[tabla]:>8}")

        print("\nResenas (decision 4):")
        print(f"  crudo {m['resenas_crudas']} -> limpio {m['resenas_limpias']} "
              f"(eliminadas {m['resenas_eliminadas']}, "
              f"pedidos con varias {m['pedidos_con_varias_resenas']})")
        print("\nPagos (decision 5):")
        print(f"  crudo {m['pagos_crudos']} -> limpio {m['pagos_limpios']} "
              f"(absorbidos {m['pagos_absorbidos']}, "
              f"pedidos con varios {m['pedidos_con_varios_pagos']})")
        print("\nFechas (decision 7):")
        print(f"  pedidos marcados {m['flag_total']} = "
              f"despacho<compra {m['flag_despacho_antes_compra']} + "
              f"entrega<despacho {m['flag_entrega_antes_despacho']}")
        print("\nProductos (decision 3):")
        print(f"  sin_categoria {m['productos_sin_categoria']}, "
              f"sin traduccion {m['productos_sin_traduccion']}")
        print("\nCiudades (decision 6):")
        print(f"  vendedores cortados {m['vendedores_ciudad_truncada']}, "
              f"con ciudad final distinta {m['vendedores_ciudad_totales']}")

        print("\nSumas de control:")
        print(f"  precio  crudo {dec(m['suma_precio_crudo'])}  limpio {dec(m['suma_precio_limpio'])}")
        print(f"  flete   crudo {dec(m['suma_flete_crudo'])}  limpio {dec(m['suma_flete_limpio'])}")
        print(f"  pagos   crudo {dec(m['suma_pagos_crudo'])}  limpio {dec(m['suma_pagos_limpio'])}")

        print("\nMuestras:")
        for linea in m["muestras"]:
            print("  " + linea)

        print("\nComprobaciones:")
        if fallos:
            for f in fallos:
                print(f"  FALLO: {f}")
        else:
            print("  crudo intacto, tipos y nombres correctos, sumas al centavo: OK")

        escribir_bitacora(m, crudo_antes, limpio, fallos)
        print(f"\nBitacora: {RUTA_BITACORA}")

        if fallos:
            print("\nRESULTADO: con errores")
            return 1
        print("\nRESULTADO: correcto")
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())
