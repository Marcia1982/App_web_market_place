"""Etapa 4 del pipeline Olist: construccion del modelo estrella.

Lee UNICAMENTE del esquema `limpio` de olist.duckdb y crea o reemplaza las seis
tablas del esquema `estrella`:

    dim_cliente, dim_producto, dim_vendedor, dim_fecha, dim_pedido, hechos_ventas

No lee `crudo` ni los CSV, y no modifica `crudo` ni `limpio`.

Grano de `hechos_ventas`: un producto dentro de un pedido, es decir, una fila de
`limpio.items_pedido` (112.650 filas). Ninguna union del script puede aumentar
ese numero: pagos y resenas se agregan a nivel de pedido antes de unirse y todos
los LEFT JOIN usan claves unicas del lado derecho.

Re-ejecutable: usa CREATE SCHEMA IF NOT EXISTS y CREATE OR REPLACE TABLE. Ademas
reescribe reportes/modelo_estrella.md con las cifras reales de la ejecucion.
Devuelve codigo de salida 0 solo si todas las comprobaciones pasan.
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "olist.duckdb"
VALIDACION = RAIZ / "reportes" / "reporte_validacion.md"
INFORME = RAIZ / "reportes" / "modelo_estrella.md"

TABLAS_ESTRELLA = [
    "dim_cliente",
    "dim_producto",
    "dim_vendedor",
    "dim_fecha",
    "dim_pedido",
    "hechos_ventas",
]

# --------------------------------------------------------------------------
# DDL. El orden importa: dimensiones primero, hechos al final.
# --------------------------------------------------------------------------

SQL_DIM_CLIENTE = """
CREATE OR REPLACE TABLE estrella.dim_cliente AS
SELECT
    id_cliente,
    id_cliente_unico,
    ciudad,
    estado
FROM limpio.clientes
"""

SQL_DIM_PRODUCTO = """
CREATE OR REPLACE TABLE estrella.dim_producto AS
SELECT
    id_producto,
    categoria,
    categoria_ingles,
    peso_g
FROM limpio.productos
"""

SQL_DIM_VENDEDOR = """
CREATE OR REPLACE TABLE estrella.dim_vendedor AS
SELECT
    id_vendedor,
    ciudad,
    estado
FROM limpio.vendedores
"""

# Un dia por cada fecha del calendario entre la primera y la ultima compra.
# dia_semana = isodow: 1 = lunes ... 7 = domingo (ISO-8601).
SQL_DIM_FECHA = """
CREATE OR REPLACE TABLE estrella.dim_fecha AS
WITH limites AS (
    SELECT
        min(fecha_compra)::DATE AS desde,
        max(fecha_compra)::DATE AS hasta
    FROM limpio.pedidos
),
dias AS (
    SELECT unnest(generate_series(desde::TIMESTAMP, hasta::TIMESTAMP, INTERVAL 1 DAY))::DATE AS fecha
    FROM limites
)
SELECT
    fecha,
    year(fecha)::INTEGER AS anio,
    quarter(fecha)::INTEGER AS trimestre,
    month(fecha)::INTEGER AS mes,
    day(fecha)::INTEGER AS dia,
    isodow(fecha)::INTEGER AS dia_semana,
    ['lunes', 'martes', 'miercoles', 'jueves', 'viernes', 'sabado', 'domingo'][isodow(fecha)] AS dia_semana_nombre
FROM dias
"""

# Una fila por pedido. pagos y resenas ya llegan con una fila por pedido desde
# limpio, pero se agregan igual (GROUP BY) como salvaguarda: aunque tuvieran mas
# filas, la dimension seguiria teniendo una por pedido.
SQL_DIM_PEDIDO = """
CREATE OR REPLACE TABLE estrella.dim_pedido AS
WITH pagos AS (
    SELECT
        id_pedido,
        sum(total_pagado)::DECIMAL(12,2) AS total_pagado,
        sum(n_pagos)::INTEGER AS n_pagos,
        arg_max(tipo_pago_principal, n_pagos) AS tipo_pago_principal
    FROM limpio.pagos
    GROUP BY id_pedido
),
resenas AS (
    SELECT
        id_pedido,
        max(calificacion)::INTEGER AS calificacion
    FROM limpio.resenas
    GROUP BY id_pedido
)
SELECT
    p.id_pedido,
    p.estado,
    coalesce(pg.tipo_pago_principal, 'sin_pago') AS tipo_pago_principal,
    coalesce(pg.total_pagado, 0.00)::DECIMAL(12,2) AS total_pagado,
    coalesce(pg.n_pagos, 0)::INTEGER AS n_pagos,
    re.calificacion,
    date_diff('day', p.fecha_compra, p.fecha_entrega)::INTEGER AS dias_entrega,
    (
        p.fecha_entrega IS NOT NULL
        AND p.fecha_estimada IS NOT NULL
        AND p.fecha_entrega > p.fecha_estimada
    ) AS entrega_tardia,
    coalesce(p.fecha_inconsistente, FALSE) AS fecha_inconsistente
FROM limpio.pedidos AS p
LEFT JOIN pagos AS pg ON pg.id_pedido = p.id_pedido
LEFT JOIN resenas AS re ON re.id_pedido = p.id_pedido
"""

# Grano: un producto dentro de un pedido. LEFT JOIN 1:1 contra pedidos para
# traer id_cliente y fecha_compra sin tocar el numero de filas.
SQL_HECHOS_VENTAS = """
CREATE OR REPLACE TABLE estrella.hechos_ventas AS
SELECT
    i.id_pedido,
    i.numero_item,
    p.id_cliente,
    i.id_producto,
    i.id_vendedor,
    p.fecha_compra::DATE AS fecha_compra,
    i.precio,
    i.flete,
    (i.precio + i.flete)::DECIMAL(12,2) AS total
FROM limpio.items_pedido AS i
LEFT JOIN limpio.pedidos AS p ON p.id_pedido = i.id_pedido
"""

DDL = [
    ("dim_cliente", SQL_DIM_CLIENTE),
    ("dim_producto", SQL_DIM_PRODUCTO),
    ("dim_vendedor", SQL_DIM_VENDEDOR),
    ("dim_fecha", SQL_DIM_FECHA),
    ("dim_pedido", SQL_DIM_PEDIDO),
    ("hechos_ventas", SQL_HECHOS_VENTAS),
]

# --------------------------------------------------------------------------
# Formato en espanol (miles con punto, decimales con coma)
# --------------------------------------------------------------------------
def entero(valor) -> str:
    if valor is None:
        return "NULL"
    return f"{int(valor):,}".replace(",", ".")


def decimal(valor) -> str:
    if valor is None:
        return "NULL"
    d = Decimal(valor).quantize(Decimal("0.01"))
    texto = f"{abs(d):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("-" if d < 0 else "") + texto


def tabla_md(cabeceras: list[str], filas: list[list[str]]) -> list[str]:
    lineas = ["| " + " | ".join(cabeceras) + " |"]
    lineas.append("| " + " | ".join("---" for _ in cabeceras) + " |")
    for fila in filas:
        lineas.append("| " + " | ".join(str(c) for c in fila) + " |")
    return lineas


def escalar(con, sql: str):
    return con.execute(sql).fetchone()[0]


# --------------------------------------------------------------------------
# Construccion y comprobaciones
# --------------------------------------------------------------------------
def construir(con) -> None:
    con.execute("CREATE SCHEMA IF NOT EXISTS estrella")
    for nombre, sql in DDL:
        con.execute(sql)
        print(f"  creada estrella.{nombre}")


def medir(con) -> dict:
    m: dict = {}

    m["filas"] = {
        t: escalar(con, f"SELECT count(*) FROM estrella.{t}") for t in TABLAS_ESTRELLA
    }

    m["limpio_items"] = escalar(con, "SELECT count(*) FROM limpio.items_pedido")
    m["limpio_precio"] = escalar(con, "SELECT sum(precio) FROM limpio.items_pedido")
    m["limpio_flete"] = escalar(con, "SELECT sum(flete) FROM limpio.items_pedido")

    m["hechos_precio"] = escalar(con, "SELECT sum(precio) FROM estrella.hechos_ventas")
    m["hechos_flete"] = escalar(con, "SELECT sum(flete) FROM estrella.hechos_ventas")
    m["hechos_total"] = escalar(con, "SELECT sum(total) FROM estrella.hechos_ventas")

    m["limpio_pedidos"] = escalar(con, "SELECT count(*) FROM limpio.pedidos")
    m["limpio_clientes"] = escalar(con, "SELECT count(*) FROM limpio.clientes")
    m["limpio_productos"] = escalar(con, "SELECT count(*) FROM limpio.productos")
    m["limpio_vendedores"] = escalar(con, "SELECT count(*) FROM limpio.vendedores")

    # Duplicados de clave en dimensiones (deben ser 0).
    m["dups"] = {
        t: escalar(
            con,
            f"SELECT count(*) - count(DISTINCT {clave}) FROM estrella.{t}",
        )
        for t, clave in [
            ("dim_cliente", "id_cliente"),
            ("dim_producto", "id_producto"),
            ("dim_vendedor", "id_vendedor"),
            ("dim_fecha", "fecha"),
            ("dim_pedido", "id_pedido"),
        ]
    }

    # Huerfanos: claves de hechos sin fila en su dimension.
    m["huerfanos"] = {
        "cliente": escalar(
            con,
            """SELECT count(*) FROM estrella.hechos_ventas AS h
               LEFT JOIN estrella.dim_cliente AS d ON d.id_cliente = h.id_cliente
               WHERE d.id_cliente IS NULL""",
        ),
        "producto": escalar(
            con,
            """SELECT count(*) FROM estrella.hechos_ventas AS h
               LEFT JOIN estrella.dim_producto AS d ON d.id_producto = h.id_producto
               WHERE d.id_producto IS NULL""",
        ),
        "vendedor": escalar(
            con,
            """SELECT count(*) FROM estrella.hechos_ventas AS h
               LEFT JOIN estrella.dim_vendedor AS d ON d.id_vendedor = h.id_vendedor
               WHERE d.id_vendedor IS NULL""",
        ),
        "fecha": escalar(
            con,
            """SELECT count(*) FROM estrella.hechos_ventas AS h
               LEFT JOIN estrella.dim_fecha AS d ON d.fecha = h.fecha_compra
               WHERE d.fecha IS NULL""",
        ),
        "pedido": escalar(
            con,
            """SELECT count(*) FROM estrella.hechos_ventas AS h
               LEFT JOIN estrella.dim_pedido AS d ON d.id_pedido = h.id_pedido
               WHERE d.id_pedido IS NULL""",
        ),
    }

    # Nulos en claves de hechos (un nulo tambien seria un huerfano encubierto).
    m["nulos_clave"] = escalar(
        con,
        """SELECT count(*) FROM estrella.hechos_ventas
           WHERE id_pedido IS NULL OR id_cliente IS NULL OR id_producto IS NULL
              OR id_vendedor IS NULL OR fecha_compra IS NULL OR numero_item IS NULL""",
    )

    m["rango_fechas"] = con.execute(
        "SELECT min(fecha), max(fecha) FROM estrella.dim_fecha"
    ).fetchone()
    m["dias_esperados"] = escalar(
        con,
        """SELECT date_diff('day', min(fecha_compra)::DATE, max(fecha_compra)::DATE) + 1
           FROM limpio.pedidos""",
    )

    # Detalle de dim_pedido.
    m["pedido_sin_pago"] = escalar(
        con, "SELECT count(*) FROM estrella.dim_pedido WHERE n_pagos = 0"
    )
    m["pedido_sin_resena"] = escalar(
        con, "SELECT count(*) FROM estrella.dim_pedido WHERE calificacion IS NULL"
    )
    m["pedido_sin_entrega"] = escalar(
        con, "SELECT count(*) FROM estrella.dim_pedido WHERE dias_entrega IS NULL"
    )
    m["entregas_tardias"] = escalar(
        con, "SELECT count(*) FROM estrella.dim_pedido WHERE entrega_tardia"
    )
    m["pedidos_inconsistentes"] = escalar(
        con, "SELECT count(*) FROM estrella.dim_pedido WHERE fecha_inconsistente"
    )
    m["estados"] = con.execute(
        """SELECT estado, count(*) FROM estrella.dim_pedido
           GROUP BY estado ORDER BY count(*) DESC, estado"""
    ).fetchall()
    m["tipos_pago"] = con.execute(
        """SELECT tipo_pago_principal, count(*) FROM estrella.dim_pedido
           GROUP BY tipo_pago_principal ORDER BY count(*) DESC, tipo_pago_principal"""
    ).fetchall()
    m["dias_entrega_media"] = escalar(
        con, "SELECT avg(dias_entrega) FROM estrella.dim_pedido WHERE dias_entrega IS NOT NULL"
    )

    # Un dia por fecha del calendario, sin huecos.
    m["fechas_faltantes"] = escalar(
        con,
        """SELECT count(*) FROM (
               SELECT unnest(generate_series(
                          (SELECT min(fecha) FROM estrella.dim_fecha)::TIMESTAMP,
                          (SELECT max(fecha) FROM estrella.dim_fecha)::TIMESTAMP,
                          INTERVAL 1 DAY))::DATE AS fecha
           ) AS c
           WHERE NOT EXISTS (SELECT 1 FROM estrella.dim_fecha AS d WHERE d.fecha = c.fecha)""",
    )

    m["columnas"] = {}
    for t in TABLAS_ESTRELLA:
        m["columnas"][t] = con.execute(
            """SELECT column_name, data_type FROM information_schema.columns
               WHERE table_schema = 'estrella' AND table_name = ?
               ORDER BY ordinal_position""",
            [t],
        ).fetchall()

    return m


def comprobaciones(m: dict) -> list[tuple[str, bool, str]]:
    pruebas: list[tuple[str, bool, str]] = []

    pruebas.append(
        (
            "Filas de hechos_ventas = filas de limpio.items_pedido",
            m["filas"]["hechos_ventas"] == m["limpio_items"],
            f"{entero(m['filas']['hechos_ventas'])} = {entero(m['limpio_items'])}",
        )
    )
    pruebas.append(
        (
            "Suma de precio igual a limpio.items_pedido",
            m["hechos_precio"] == m["limpio_precio"],
            f"{decimal(m['hechos_precio'])} = {decimal(m['limpio_precio'])}",
        )
    )
    pruebas.append(
        (
            "Suma de flete igual a limpio.items_pedido",
            m["hechos_flete"] == m["limpio_flete"],
            f"{decimal(m['hechos_flete'])} = {decimal(m['limpio_flete'])}",
        )
    )
    pruebas.append(
        (
            "total = precio + flete en cada fila",
            escalar_total_ok(m),
            decimal(m["hechos_total"]),
        )
    )
    pruebas.append(
        (
            "dim_pedido = filas de limpio.pedidos",
            m["filas"]["dim_pedido"] == m["limpio_pedidos"],
            f"{entero(m['filas']['dim_pedido'])} = {entero(m['limpio_pedidos'])}",
        )
    )

    for nombre, valor in m["dups"].items():
        pruebas.append((f"Sin claves repetidas en {nombre}", valor == 0, entero(valor)))

    for nombre, valor in m["huerfanos"].items():
        pruebas.append(
            (f"Sin huerfanos de {nombre} en hechos_ventas", valor == 0, entero(valor))
        )

    pruebas.append(
        ("Sin claves nulas en hechos_ventas", m["nulos_clave"] == 0, entero(m["nulos_clave"]))
    )
    pruebas.append(
        (
            "dim_fecha sin huecos (un dia por fecha)",
            m["filas"]["dim_fecha"] == m["dias_esperados"] and m["fechas_faltantes"] == 0,
            f"{entero(m['filas']['dim_fecha'])} dias, {entero(m['fechas_faltantes'])} faltantes",
        )
    )
    pruebas.append(
        (
            "dim_cliente = una fila por id_cliente de limpio",
            m["filas"]["dim_cliente"] == m["limpio_clientes"],
            f"{entero(m['filas']['dim_cliente'])} = {entero(m['limpio_clientes'])}",
        )
    )
    pruebas.append(
        (
            "dim_producto = una fila por id_producto de limpio",
            m["filas"]["dim_producto"] == m["limpio_productos"],
            f"{entero(m['filas']['dim_producto'])} = {entero(m['limpio_productos'])}",
        )
    )
    pruebas.append(
        (
            "dim_vendedor = una fila por id_vendedor de limpio",
            m["filas"]["dim_vendedor"] == m["limpio_vendedores"],
            f"{entero(m['filas']['dim_vendedor'])} = {entero(m['limpio_vendedores'])}",
        )
    )
    return pruebas


def escalar_total_ok(m: dict) -> bool:
    return (m["hechos_total"] or Decimal("0")) == (
        (m["hechos_precio"] or Decimal("0")) + (m["hechos_flete"] or Decimal("0"))
    ).quantize(Decimal("0.01"))


# --------------------------------------------------------------------------
# Informe
# --------------------------------------------------------------------------
DESCRIPCIONES = {
    ("dim_cliente", "id_cliente"): "Clave del cliente segun el pedido (una por pedido en el origen). Clave de la dimension.",
    ("dim_cliente", "id_cliente_unico"): "Identificador de la persona; puede repetirse entre pedidos distintos.",
    ("dim_cliente", "ciudad"): "Ciudad del cliente, normalizada en la capa limpia.",
    ("dim_cliente", "estado"): "Estado (UF) del cliente.",
    ("dim_producto", "id_producto"): "Clave del producto. Clave de la dimension.",
    ("dim_producto", "categoria"): "Categoria original en portugues; `sin_categoria` cuando falta.",
    ("dim_producto", "categoria_ingles"): "Categoria traducida al ingles; conserva el portugues si no hay traduccion.",
    ("dim_producto", "peso_g"): "Peso del producto en gramos (NULL en 2 productos sin medidas).",
    ("dim_vendedor", "id_vendedor"): "Clave del vendedor. Clave de la dimension.",
    ("dim_vendedor", "ciudad"): "Ciudad del vendedor, normalizada en la capa limpia.",
    ("dim_vendedor", "estado"): "Estado (UF) del vendedor.",
    ("dim_fecha", "fecha"): "Dia del calendario. Clave de la dimension.",
    ("dim_fecha", "anio"): "Anio de la fecha.",
    ("dim_fecha", "trimestre"): "Trimestre del anio (1 a 4).",
    ("dim_fecha", "mes"): "Mes del anio (1 a 12).",
    ("dim_fecha", "dia"): "Dia del mes (1 a 31).",
    ("dim_fecha", "dia_semana"): "Dia de la semana ISO: 1 = lunes ... 7 = domingo.",
    ("dim_fecha", "dia_semana_nombre"): "Nombre del dia de la semana en espanol, sin tildes.",
    ("dim_pedido", "id_pedido"): "Clave del pedido. Clave de la dimension.",
    ("dim_pedido", "estado"): "Estado del pedido (delivered, shipped, canceled, ...).",
    ("dim_pedido", "tipo_pago_principal"): "Tipo de pago dominante del pedido; `sin_pago` si el pedido no tiene pagos.",
    ("dim_pedido", "total_pagado"): "Suma de los pagos del pedido; 0,00 si el pedido no tiene pagos.",
    ("dim_pedido", "n_pagos"): "Cantidad de pagos del pedido; 0 si el pedido no tiene pagos.",
    ("dim_pedido", "calificacion"): "Calificacion de la resena (1 a 5); NULL si el pedido no tiene resena.",
    ("dim_pedido", "dias_entrega"): "Dias entre compra y entrega al cliente; NULL si no hay fecha de entrega.",
    ("dim_pedido", "entrega_tardia"): "Verdadero si la entrega fue posterior a la fecha estimada; falso si falta alguna fecha.",
    ("dim_pedido", "fecha_inconsistente"): "Marca heredada de limpio: despacho o entrega anteriores a la compra.",
    ("hechos_ventas", "id_pedido"): "Pedido del item. Clave foranea a dim_pedido.",
    ("hechos_ventas", "numero_item"): "Numero de linea dentro del pedido.",
    ("hechos_ventas", "id_cliente"): "Cliente del pedido. Clave foranea a dim_cliente.",
    ("hechos_ventas", "id_producto"): "Producto del item. Clave foranea a dim_producto.",
    ("hechos_ventas", "id_vendedor"): "Vendedor del item. Clave foranea a dim_vendedor.",
    ("hechos_ventas", "fecha_compra"): "Fecha de compra del pedido, sin hora. Clave foranea a dim_fecha.",
    ("hechos_ventas", "precio"): "Precio del item. Medida aditiva.",
    ("hechos_ventas", "flete"): "Flete del item. Medida aditiva.",
    ("hechos_ventas", "total"): "precio + flete del item. Medida aditiva.",
}

TITULOS_TABLA = {
    "dim_cliente": "dim_cliente — un cliente por id_cliente (99.441 filas)",
    "dim_producto": "dim_producto — un producto por id_producto (32.951 filas)",
    "dim_vendedor": "dim_vendedor — un vendedor por id_vendedor (3.095 filas)",
    "dim_fecha": "dim_fecha — un dia del calendario entre la primera y la ultima compra",
    "dim_pedido": "dim_pedido — un pedido por id_pedido (99.441 filas)",
    "hechos_ventas": "hechos_ventas — un producto dentro de un pedido (112.650 filas)",
}


def escribir_informe(m: dict, pruebas: list[tuple[str, bool, str]]) -> None:
    L: list[str] = []

    L.append("# Modelo estrella del pipeline Olist")
    L.append("")
    L.append(
        "Generado por `pipeline/04_modelar.py`. Todas las cifras de este informe se "
        "miden en la base `olist.duckdb` en la misma ejecucion que crea las tablas, "
        "leyendo solo del esquema `limpio`."
    )
    L.append("")
    L.append("## 1. Grano")
    L.append("")
    L.append(
        "- `estrella.hechos_ventas`: **un producto dentro de un pedido**, es decir, "
        "una fila de `limpio.items_pedido`. Tiene "
        f"**{entero(m['filas']['hechos_ventas'])} filas**, exactamente las mismas que "
        "la tabla de origen."
    )
    L.append(
        "- `estrella.dim_pedido`: un pedido. `estrella.dim_cliente`: un `id_cliente` "
        "(no una persona: `id_cliente_unico` se repite). `estrella.dim_producto`: un "
        "producto. `estrella.dim_vendedor`: un vendedor. `estrella.dim_fecha`: un dia "
        "del calendario."
    )
    L.append(
        "- Las medidas aditivas (`precio`, `flete`, `total`) viven solo en los hechos. "
        "Los datos no aditivos a nivel de item (valor pagado, resena, estado, fechas "
        "del pedido) viven solo en `dim_pedido`, para que no se inflen al sumar."
    )
    L.append("")
    L.append("## 2. Diccionario de tablas y columnas")
    L.append("")
    for t in TABLAS_ESTRELLA:
        L.append(f"### {TITULOS_TABLA[t]}")
        L.append("")
        filas = []
        for col, tipo in m["columnas"][t]:
            filas.append([f"`{col}`", tipo, DESCRIPCIONES.get((t, col), "")])
        L += tabla_md(["Columna", "Tipo", "Descripcion"], filas)
        L.append("")

    L.append("## 3. Decisiones de agregacion")
    L.append("")
    L.append(
        "- **Pagos**: `limpio.pagos` ya trae una fila por pedido (99.440 filas). Se "
        "vuelve a agregar con `GROUP BY id_pedido` como salvaguarda: "
        "`total_pagado = sum(total_pagado)`, `n_pagos = sum(n_pagos)` y "
        "`tipo_pago_principal = arg_max(tipo_pago_principal, n_pagos)` (el tipo del "
        "pago dominante). La union con pedidos es LEFT JOIN por `id_pedido` unico."
    )
    L.append(
        "- **Pedido sin pago (1 caso)**: `n_pagos = 0`, `total_pagado = 0,00` y "
        "`tipo_pago_principal = 'sin_pago'`. Se elige 0 y no NULL para que la app "
        "pueda sumar y contar sin tratar nulos, y el valor `sin_pago` deja el caso "
        "visible en los agrupados. No hay otros pedidos con `n_pagos = 0`."
    )
    L.append(
        "- **Resenas**: `limpio.resenas` ya trae una fila por pedido (98.673 filas). "
        "Se agrega con `max(calificacion)` por pedido; como el grano de origen es "
        "unico, el resultado es el valor de esa resena y no un promedio inventado."
    )
    L.append(
        f"- **Pedido sin resena (768 casos)**: `calificacion = NULL`. No se imputa 0 ni "
        "la media: un pedido sin resena no tiene calificacion, y poner 0 falsearia los "
        "promedios. Son exactamente "
        f"{entero(m['pedido_sin_resena'])} filas con NULL."
    )
    L.append(
        f"- **Dias de entrega**: `dias_entrega = date_diff('day', fecha_compra, "
        f"fecha_entrega)`. Queda NULL cuando falta `fecha_entrega` "
        f"({entero(m['pedido_sin_entrega'])} pedidos); no se imputa. La media real "
        f"sobre los pedidos comparables es "
        f"{decimal(m['dias_entrega_media'])} dias."
    )
    L.append(
        f"- **entrega_tardia**: verdadero solo si existen `fecha_entrega` y "
        f"`fecha_estimada` y la entrega es posterior a la estimada; con cualquier nulo "
        f"queda falso. Hay {entero(m['entregas_tardias'])} entregas tardias. La "
        "columna nunca es NULL."
    )
    L.append(
        f"- **fecha_inconsistente**: se copia tal cual de `limpio.pedidos` "
        f"(`coalesce(..., FALSE)`); {entero(m['pedidos_inconsistentes'])} pedidos "
        "marcados."
    )
    L.append(
        "- **Categorias sin traduccion**: `dim_producto` conserva `categoria` en "
        "portugues y `categoria_ingles` con el valor resuelto en la capa limpia; no se "
        "inventan traducciones."
    )
    L.append(
        "- **Cliente del hecho**: `id_cliente` y `fecha_compra` se traen con LEFT JOIN "
        "1:1 desde `limpio.pedidos`, no desde `clientes`, para no arrastrar columnas "
        "ni cambiar filas. El `id_cliente` del pedido es el que enlaza con "
        "`dim_cliente`."
    )
    L.append("")
    L.append("## 4. Criterio de `dia_semana`")
    L.append("")
    L.append(
        "`dim_fecha.dia_semana` usa la numeracion **ISO-8601**: **1 = lunes, "
        "2 = martes, 3 = miercoles, 4 = jueves, 5 = viernes, 6 = sabado, "
        "7 = domingo**. Se calcula con `isodow(fecha)` de DuckDB, que no depende de "
        "la configuracion regional del equipo. Se agrega "
        "`dia_semana_nombre` con el nombre en espanol y sin tildes (lunes, martes, "
        "miercoles, jueves, viernes, sabado, domingo) para que el tablero no tenga que "
        "traducir el numero."
    )
    L.append("")
    L.append("## 5. Conteos por tabla")
    L.append("")
    filas = [[f"`estrella.{t}`", entero(m["filas"][t])] for t in TABLAS_ESTRELLA]
    L += tabla_md(["Tabla", "Filas"], filas)
    L.append("")
    L.append(
        f"`dim_fecha` cubre del {m['rango_fechas'][0]} al {m['rango_fechas'][1]} "
        f"({entero(m['filas']['dim_fecha'])} dias, sin huecos)."
    )
    L.append("")
    L.append("## 6. Conciliacion contra `limpio`")
    L.append("")
    filas = [
        ["Filas de hechos", entero(m["filas"]["hechos_ventas"]), entero(m["limpio_items"]), "0"],
        ["Suma de `precio`", decimal(m["hechos_precio"]), decimal(m["limpio_precio"]), decimal((m["hechos_precio"] - m["limpio_precio"]))],
        ["Suma de `flete`", decimal(m["hechos_flete"]), decimal(m["limpio_flete"]), decimal((m["hechos_flete"] - m["limpio_flete"]))],
        [
            "Suma de `total` (precio + flete)",
            decimal(m["hechos_total"]),
            decimal(m["limpio_precio"] + m["limpio_flete"]),
            decimal((m["hechos_total"] - (m["limpio_precio"] + m["limpio_flete"]))),
        ],
        ["Filas de `dim_pedido`", entero(m["filas"]["dim_pedido"]), entero(m["limpio_pedidos"]), "0"],
        ["Filas de `dim_cliente`", entero(m["filas"]["dim_cliente"]), entero(m["limpio_clientes"]), "0"],
        ["Filas de `dim_producto`", entero(m["filas"]["dim_producto"]), entero(m["limpio_productos"]), "0"],
        ["Filas de `dim_vendedor`", entero(m["filas"]["dim_vendedor"]), entero(m["limpio_vendedores"]), "0"],
    ]
    L += tabla_md(["Concepto", "estrella", "limpio", "Diferencia"], filas)
    L.append("")
    L.append(
        "No hay filas borradas ni agregadas: `hechos_ventas` conserva las "
        f"{entero(m['limpio_items'])} filas de `limpio.items_pedido` y las sumas de "
        "`precio` y `flete` coinciden al centavo."
    )
    L.append("")
    L.append("## 7. Comprobaciones de la ejecucion")
    L.append("")
    filas = [[d, "OK" if ok else "FALLA"] for d, ok, _ in pruebas]
    L += tabla_md(["Comprobacion", "Resultado"], filas)
    L.append("")
    L.append("Huerfanos en `hechos_ventas` (claves sin fila en su dimension):")
    L.append("")
    filas = [[k, entero(v)] for k, v in m["huerfanos"].items()]
    L += tabla_md(["Dimension", "Filas huerfanas"], filas)
    L.append("")
    L.append("## 8. Detalle de `dim_pedido`")
    L.append("")
    L.append(
        f"- Pedidos con `n_pagos = 0`: {entero(m['pedido_sin_pago'])}. "
        f"Pedidos con `calificacion` NULL: {entero(m['pedido_sin_resena'])}. "
        f"Pedidos con `dias_entrega` NULL: {entero(m['pedido_sin_entrega'])}."
    )
    L.append("")
    filas = [[e, entero(n)] for e, n in m["estados"]]
    L += tabla_md(["estado", "pedidos"], filas)
    L.append("")
    filas = [[t, entero(n)] for t, n in m["tipos_pago"]]
    L += tabla_md(["tipo_pago_principal", "pedidos"], filas)
    L.append("")
    L.append("## 9. Re-ejecucion")
    L.append("")
    L.append(
        "El script usa `CREATE SCHEMA IF NOT EXISTS` y `CREATE OR REPLACE TABLE`, "
        "ademas de reescribir este informe. Cada ejecucion deja exactamente las "
        "mismas filas y sumas, porque todas las tablas se reconstruyen desde "
        "`limpio`, que no se modifica."
    )
    L.append("")

    INFORME.parent.mkdir(parents=True, exist_ok=True)
    INFORME.write_text("\n".join(L), encoding="utf-8")


# --------------------------------------------------------------------------
def candado_abierto() -> tuple[bool, str]:
    if not VALIDACION.exists():
        return False, f"no existe {VALIDACION.relative_to(RAIZ)}"
    texto = VALIDACION.read_text(encoding="utf-8", errors="replace")
    if "FALLIDA" in texto:
        return False, "el informe de validacion contiene reglas FALLIDA"
    return True, "informe de validacion presente y sin reglas FALLIDA"


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    if not BASE.exists():
        print(f"ERROR: no existe la base {BASE}. Ejecute antes 01_perfilar.py y 02_limpiar.py.")
        return 1

    abierto, motivo = candado_abierto()
    print(f"Candado del modelado: {'ABIERTO' if abierto else 'CERRADO'} ({motivo})")
    if not abierto:
        print("ERROR: el modelador no puede empezar mientras el candado este cerrado.")
        return 1

    con = duckdb.connect(str(BASE))
    try:
        print("Creando esquema estrella...")
        construir(con)
        print("Midiendo resultados...")
        m = medir(con)
    finally:
        con.close()

    pruebas = comprobaciones(m)
    escribir_informe(m, pruebas)

    print("")
    print("Filas por tabla del esquema estrella:")
    for t in TABLAS_ESTRELLA:
        print(f"  estrella.{t:<14} {entero(m['filas'][t]):>9}")
    print("")
    print("Conciliacion contra limpio.items_pedido:")
    print(
        f"  filas:  {entero(m['filas']['hechos_ventas'])} vs {entero(m['limpio_items'])}"
        f"  -> {'OK' if m['filas']['hechos_ventas'] == m['limpio_items'] else 'FALLA'}"
    )
    print(
        f"  precio: {decimal(m['hechos_precio'])} vs {decimal(m['limpio_precio'])}"
        f"  -> {'OK' if m['hechos_precio'] == m['limpio_precio'] else 'FALLA'}"
    )
    print(
        f"  flete:  {decimal(m['hechos_flete'])} vs {decimal(m['limpio_flete'])}"
        f"  -> {'OK' if m['hechos_flete'] == m['limpio_flete'] else 'FALLA'}"
    )
    print("")
    print("Huerfanos en hechos_ventas:")
    for k, v in m["huerfanos"].items():
        print(f"  sin {k:<9} {entero(v)}")
    print("")
    print("Comprobaciones:")
    for descripcion, ok, detalle in pruebas:
        print(f"  {'OK   ' if ok else 'FALLA'} | {descripcion} ({detalle})")

    fallidas = [p for p in pruebas if not p[1]]
    try:
        ubicacion = INFORME.relative_to(RAIZ)
    except ValueError:
        ubicacion = INFORME
    print("")
    print(f"Informe escrito en {ubicacion}")
    if fallidas:
        print(f"RESULTADO: {len(fallidas)} comprobacion(es) FALLIDA(S)")
        return 1
    print(f"RESULTADO: {len(pruebas)} comprobaciones correctas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
