"""Etapa 3 del pipeline Olist: validacion de las reglas de negocio.

Lee olist.duckdb en modo SOLO LECTURA y escribe reportes/reporte_validacion.md.
No modifica ninguna tabla de los esquemas crudo, limpio ni estrella.

Re-ejecutable: el informe se reescribe completo y es identico entre ejecuciones
del mismo dia (no incluye horas ni duraciones). Termina con codigo de salida 0
aunque alguna regla resulte FALLIDA: el fallo se reporta, no se lanza.
"""

from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "olist.duckdb"
INFORME = RAIZ / "reportes" / "reporte_validacion.md"

SQL_REGLA_3_CRUDO = (
    "SELECT sum(CAST(price AS DECIMAL(12,2))), "
    "sum(CAST(freight_value AS DECIMAL(12,2))) FROM crudo.items"
)
SQL_REGLA_4_CRUDO = (
    "SELECT sum(CAST(payment_value AS DECIMAL(12,2))) FROM crudo.pagos"
)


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


def bloque_ejemplos(titulo: str, columnas: list[str], filas: list[tuple]) -> list[str]:
    lineas = [f"**Ejemplos de {titulo}:**", ""]
    lineas += tabla_md(columnas, [[c for c in fila] for fila in filas])
    lineas.append("")
    return lineas


# --------------------------------------------------------------------------
# Ejecucion de cada regla. Devuelve un diccionario con el veredicto.
# --------------------------------------------------------------------------
def regla(
    numero: int,
    titulo: str,
    alcance: str,
    esperado: str,
    obtenido: str,
    detalle: list[tuple[str, str]],
    fallos: int,
    ejemplos: list[list[str]] | None = None,
) -> dict:
    return {
        "numero": numero,
        "titulo": titulo,
        "alcance": alcance,
        "esperado": esperado,
        "obtenido": obtenido,
        "detalle": detalle,
        "fallos": fallos,
        "veredicto": "FALLIDA" if fallos > 0 else "APROBADA",
        "ejemplos": ejemplos or [],
    }


def validar(con: duckdb.DuckDBPyConnection) -> list[dict]:
    reglas: list[dict] = []

    # ---------------- Regla 1 ----------------
    n_limpio = con.execute("SELECT count(*) FROM limpio.pedidos").fetchone()[0]
    n_crudo = con.execute("SELECT count(*) FROM crudo.pedidos").fetchone()[0]
    n_distintos = con.execute(
        "SELECT count(DISTINCT id_pedido) FROM limpio.pedidos"
    ).fetchone()[0]
    repetidos = n_limpio - n_distintos
    fallos = 0
    if n_limpio != n_crudo:
        fallos += abs(n_limpio - n_crudo)
    fallos += repetidos
    ejemplos = []
    if repetidos:
        filas = con.execute(
            "SELECT id_pedido, count(*) AS repeticiones FROM limpio.pedidos "
            "GROUP BY 1 HAVING count(*) > 1 ORDER BY repeticiones DESC, id_pedido LIMIT 5"
        ).fetchall()
        ejemplos.append(
            bloque_ejemplos(
                "id_pedido repetido en limpio.pedidos",
                ["id_pedido", "repeticiones"],
                filas,
            )
        )
    reglas.append(
        regla(
            1,
            "`limpio.pedidos` conserva las filas de `crudo.pedidos` y su clave no se repite",
            "`crudo.pedidos` → `limpio.pedidos`",
            "99.441 = 99.441 filas y 0 `id_pedido` repetidos",
            f"{entero(n_limpio)} filas en `limpio.pedidos`, "
            f"{entero(n_crudo)} en `crudo.pedidos`, "
            f"{entero(n_distintos)} `id_pedido` distintos, {entero(repetidos)} repetidos",
            [
                ("Filas en `limpio.pedidos`", entero(n_limpio)),
                ("Filas en `crudo.pedidos`", entero(n_crudo)),
                ("`id_pedido` distintos", entero(n_distintos)),
                ("`id_pedido` repetidos (filas excedentes)", entero(repetidos)),
            ],
            fallos,
            ejemplos,
        )
    )

    # ---------------- Regla 2 ----------------
    n_items_limpio = con.execute("SELECT count(*) FROM limpio.items_pedido").fetchone()[0]
    n_items_crudo = con.execute("SELECT count(*) FROM crudo.items").fetchone()[0]
    fallos = abs(n_items_limpio - n_items_crudo)
    reglas.append(
        regla(
            2,
            "`limpio.items_pedido` conserva las filas de `crudo.items`",
            "`crudo.items` → `limpio.items_pedido` (la tabla de items del esquema "
            "limpio se llama `items_pedido`, no `items`)",
            "112.650 = 112.650 filas",
            f"{entero(n_items_limpio)} filas en `limpio.items_pedido`, "
            f"{entero(n_items_crudo)} en `crudo.items`",
            [
                ("Filas en `limpio.items_pedido`", entero(n_items_limpio)),
                ("Filas en `crudo.items`", entero(n_items_crudo)),
                ("Diferencia", entero(n_items_limpio - n_items_crudo)),
            ],
            fallos,
        )
    )

    # ---------------- Regla 3 ----------------
    s_precio_limpio, s_flete_limpio = con.execute(
        "SELECT sum(precio), sum(flete) FROM limpio.items_pedido"
    ).fetchone()
    s_precio_crudo, s_flete_crudo = con.execute(SQL_REGLA_3_CRUDO).fetchone()
    fallos = 0
    if s_precio_limpio != s_precio_crudo:
        fallos += 1
    if s_flete_limpio != s_flete_crudo:
        fallos += 1
    ejemplos = []
    if fallos:
        ejemplos.append(
            bloque_ejemplos(
                "las 5 líneas de mayor precio (referencia del desvío agregado)",
                ["id_pedido", "numero_item", "precio", "flete"],
                con.execute(
                    "SELECT id_pedido, numero_item, precio, flete FROM limpio.items_pedido "
                    "ORDER BY precio DESC, id_pedido, numero_item LIMIT 5"
                ).fetchall(),
            )
        )
    reglas.append(
        regla(
            3,
            "Las sumas de `precio` y `flete` de `limpio.items_pedido` igualan a las de `crudo.items`",
            "`crudo.items` (texto casteado a DECIMAL(12,2)) → `limpio.items_pedido`",
            "precio 13.591.643,70 y flete 2.256.599,44 en ambas capas",
            f"precio {decimal(s_precio_limpio)} frente a {decimal(s_precio_crudo)}; "
            f"flete {decimal(s_flete_limpio)} frente a {decimal(s_flete_crudo)}",
            [
                ("Suma de `precio` en `limpio.items_pedido`", decimal(s_precio_limpio)),
                ("Suma de `price` en `crudo.items`", decimal(s_precio_crudo)),
                ("Diferencia de precio", decimal(s_precio_limpio - s_precio_crudo)),
                ("Suma de `flete` en `limpio.items_pedido`", decimal(s_flete_limpio)),
                ("Suma de `freight_value` en `crudo.items`", decimal(s_flete_crudo)),
                ("Diferencia de flete", decimal(s_flete_limpio - s_flete_crudo)),
            ],
            fallos,
            ejemplos,
        )
    )

    # ---------------- Regla 4 ----------------
    s_pagado_limpio = con.execute(
        "SELECT sum(total_pagado) FROM limpio.pagos"
    ).fetchone()[0]
    s_pagado_crudo = con.execute(SQL_REGLA_4_CRUDO).fetchone()[0]
    fallos = 1 if s_pagado_limpio != s_pagado_crudo else 0
    ejemplos = []
    if fallos:
        ejemplos.append(
            bloque_ejemplos(
                "los 5 pagos de mayor valor (referencia del desvío agregado)",
                ["id_pedido", "total_pagado", "n_pagos", "tipo_pago_principal"],
                con.execute(
                    "SELECT id_pedido, total_pagado, n_pagos, tipo_pago_principal "
                    "FROM limpio.pagos ORDER BY total_pagado DESC, id_pedido LIMIT 5"
                ).fetchall(),
            )
        )
    reglas.append(
        regla(
            4,
            "La suma de `total_pagado` de `limpio.pagos` iguala a la suma de `payment_value` de `crudo.pagos`",
            "`crudo.pagos` (texto casteado a DECIMAL(12,2)) → `limpio.pagos` "
            "(una fila por pedido, decisión 5 de `reportes/bitacora.md`)",
            "16.008.872,12 en ambas capas",
            f"{decimal(s_pagado_limpio)} en `limpio` frente a "
            f"{decimal(s_pagado_crudo)} en `crudo`",
            [
                ("Suma de `total_pagado` en `limpio.pagos`", decimal(s_pagado_limpio)),
                ("Suma de `payment_value` en `crudo.pagos`", decimal(s_pagado_crudo)),
                ("Diferencia", decimal(s_pagado_limpio - s_pagado_crudo)),
            ],
            fallos,
            ejemplos,
        )
    )

    # ---------------- Regla 5 ----------------
    n_res = con.execute("SELECT count(*) FROM limpio.resenas").fetchone()[0]
    d_res = con.execute("SELECT count(DISTINCT id_pedido) FROM limpio.resenas").fetchone()[0]
    n_pag = con.execute("SELECT count(*) FROM limpio.pagos").fetchone()[0]
    d_pag = con.execute("SELECT count(DISTINCT id_pedido) FROM limpio.pagos").fetchone()[0]
    rep_res = n_res - d_res
    rep_pag = n_pag - d_pag
    fallos = rep_res + rep_pag
    ejemplos = []
    if rep_res:
        ejemplos.append(
            bloque_ejemplos(
                "id_pedido repetido en limpio.resenas",
                ["id_pedido", "repeticiones"],
                con.execute(
                    "SELECT id_pedido, count(*) AS repeticiones FROM limpio.resenas "
                    "GROUP BY 1 HAVING count(*) > 1 ORDER BY repeticiones DESC, id_pedido LIMIT 5"
                ).fetchall(),
            )
        )
    if rep_pag:
        ejemplos.append(
            bloque_ejemplos(
                "id_pedido repetido en limpio.pagos",
                ["id_pedido", "repeticiones"],
                con.execute(
                    "SELECT id_pedido, count(*) AS repeticiones FROM limpio.pagos "
                    "GROUP BY 1 HAVING count(*) > 1 ORDER BY repeticiones DESC, id_pedido LIMIT 5"
                ).fetchall(),
            )
        )
    reglas.append(
        regla(
            5,
            "`id_pedido` es único en `limpio.resenas` y en `limpio.pagos`",
            "`limpio.resenas` y `limpio.pagos` (una fila por pedido, decisiones 4 y 5 "
            "de `reportes/bitacora.md`)",
            "98.673 = 98.673 y 99.440 = 99.440, con 0 repetidos",
            f"`limpio.resenas`: {entero(n_res)} filas y {entero(d_res)} pedidos distintos "
            f"({entero(rep_res)} repetidos); `limpio.pagos`: {entero(n_pag)} filas y "
            f"{entero(d_pag)} pedidos distintos ({entero(rep_pag)} repetidos)",
            [
                ("`limpio.resenas` filas", entero(n_res)),
                ("`limpio.resenas` `id_pedido` distintos", entero(d_res)),
                ("`limpio.pagos` filas", entero(n_pag)),
                ("`limpio.pagos` `id_pedido` distintos", entero(d_pag)),
            ],
            fallos,
            ejemplos,
        )
    )

    # ---------------- Regla 6 ----------------
    cal_min, cal_max, cal_nulas = con.execute(
        "SELECT min(calificacion), max(calificacion), "
        "count(*) FILTER (WHERE calificacion IS NULL) FROM limpio.resenas"
    ).fetchone()
    cal_malas = con.execute(
        "SELECT count(*) FROM limpio.resenas "
        "WHERE calificacion IS NULL OR calificacion < 1 OR calificacion > 5"
    ).fetchone()[0]
    precio_mal = con.execute(
        "SELECT count(*) FROM limpio.items_pedido WHERE precio IS NULL OR precio < 0"
    ).fetchone()[0]
    flete_mal = con.execute(
        "SELECT count(*) FROM limpio.items_pedido WHERE flete IS NULL OR flete < 0"
    ).fetchone()[0]
    fallos = cal_malas + precio_mal + flete_mal
    ejemplos = []
    if cal_malas:
        ejemplos.append(
            bloque_ejemplos(
                "calificación fuera de 1 a 5 o nula",
                ["id_pedido", "calificacion", "fecha_respuesta"],
                con.execute(
                    "SELECT id_pedido, calificacion, fecha_respuesta FROM limpio.resenas "
                    "WHERE calificacion IS NULL OR calificacion < 1 OR calificacion > 5 "
                    "ORDER BY id_pedido LIMIT 5"
                ).fetchall(),
            )
        )
    if precio_mal:
        ejemplos.append(
            bloque_ejemplos(
                "precio negativo o nulo",
                ["id_pedido", "numero_item", "precio", "flete"],
                con.execute(
                    "SELECT id_pedido, numero_item, precio, flete FROM limpio.items_pedido "
                    "WHERE precio IS NULL OR precio < 0 ORDER BY id_pedido, numero_item LIMIT 5"
                ).fetchall(),
            )
        )
    if flete_mal:
        ejemplos.append(
            bloque_ejemplos(
                "flete negativo o nulo",
                ["id_pedido", "numero_item", "precio", "flete"],
                con.execute(
                    "SELECT id_pedido, numero_item, precio, flete FROM limpio.items_pedido "
                    "WHERE flete IS NULL OR flete < 0 ORDER BY id_pedido, numero_item LIMIT 5"
                ).fetchall(),
            )
        )
    reglas.append(
        regla(
            6,
            "Calificaciones entre 1 y 5 y sin precios ni fletes negativos",
            "`limpio.resenas.calificacion` y `limpio.items_pedido.precio` / `flete`",
            "0 calificaciones fuera de 1..5 o nulas y 0 precios o fletes negativos o nulos",
            f"calificación entre {entero(cal_min)} y {entero(cal_max)} con "
            f"{entero(cal_nulas)} nulas; {entero(cal_malas)} fuera de rango; "
            f"precios negativos o nulos: {entero(precio_mal)}; "
            f"fletes negativos o nulos: {entero(flete_mal)}",
            [
                ("Calificación mínima", entero(cal_min)),
                ("Calificación máxima", entero(cal_max)),
                ("Calificaciones nulas", entero(cal_nulas)),
                ("Calificaciones fuera de 1..5", entero(cal_malas)),
                ("Precios negativos o nulos", entero(precio_mal)),
                ("Fletes negativos o nulos", entero(flete_mal)),
            ],
            fallos,
            ejemplos,
        )
    )

    # ---------------- Regla 7 ----------------
    n_entrega_antes = con.execute(
        "SELECT count(*) FROM limpio.pedidos WHERE fecha_entrega < fecha_compra"
    ).fetchone()[0]
    n_comparables = con.execute(
        "SELECT count(*) FROM limpio.pedidos "
        "WHERE fecha_entrega IS NOT NULL AND fecha_compra IS NOT NULL"
    ).fetchone()[0]
    n_sin_entrega = con.execute(
        "SELECT count(*) FROM limpio.pedidos WHERE fecha_entrega IS NULL"
    ).fetchone()[0]
    ejemplos = []
    if n_entrega_antes:
        ejemplos.append(
            bloque_ejemplos(
                "pedidos con fecha_entrega anterior a fecha_compra",
                ["id_pedido", "fecha_compra", "fecha_entrega", "dias_de_diferencia"],
                con.execute(
                    "SELECT id_pedido, fecha_compra, fecha_entrega, "
                    "date_diff('day', fecha_compra, fecha_entrega) AS dias "
                    "FROM limpio.pedidos WHERE fecha_entrega < fecha_compra "
                    "ORDER BY dias, id_pedido LIMIT 5"
                ).fetchall(),
            )
        )
    reglas.append(
        regla(
            7,
            "Ningún pedido tiene `fecha_entrega` anterior a `fecha_compra`",
            "`limpio.pedidos.fecha_compra` y `fecha_entrega`",
            "0 pedidos con entrega anterior a la compra",
            f"{entero(n_entrega_antes)} pedidos incumplen sobre {entero(n_comparables)} "
            f"comparables ({entero(n_sin_entrega)} pedidos sin fecha de entrega quedan fuera "
            "de la comparación, en NULL)",
            [
                ("Pedidos comparables (ambas fechas no nulas)", entero(n_comparables)),
                ("Pedidos sin `fecha_entrega`", entero(n_sin_entrega)),
                ("Pedidos con entrega anterior a la compra", entero(n_entrega_antes)),
            ],
            n_entrega_antes,
            ejemplos,
        )
    )

    # ---------------- Regla 8 ----------------
    huerf_pedido = con.execute(
        "SELECT count(*) FROM limpio.items_pedido i "
        "ANTI JOIN limpio.pedidos p ON i.id_pedido = p.id_pedido"
    ).fetchone()[0]
    huerf_producto = con.execute(
        "SELECT count(*) FROM limpio.items_pedido i "
        "ANTI JOIN limpio.productos p ON i.id_producto = p.id_producto"
    ).fetchone()[0]
    huerf_vendedor = con.execute(
        "SELECT count(*) FROM limpio.items_pedido i "
        "ANTI JOIN limpio.vendedores v ON i.id_vendedor = v.id_vendedor"
    ).fetchone()[0]
    fallos = huerf_pedido + huerf_producto + huerf_vendedor
    ejemplos = []
    if huerf_pedido:
        ejemplos.append(
            bloque_ejemplos(
                "ítems sin pedido en `limpio.pedidos`",
                ["id_pedido", "numero_item", "id_producto", "id_vendedor"],
                con.execute(
                    "SELECT i.id_pedido, i.numero_item, i.id_producto, i.id_vendedor "
                    "FROM limpio.items_pedido i ANTI JOIN limpio.pedidos p "
                    "ON i.id_pedido = p.id_pedido ORDER BY i.id_pedido, i.numero_item LIMIT 5"
                ).fetchall(),
            )
        )
    if huerf_producto:
        ejemplos.append(
            bloque_ejemplos(
                "ítems sin producto en `limpio.productos`",
                ["id_pedido", "numero_item", "id_producto", "id_vendedor"],
                con.execute(
                    "SELECT i.id_pedido, i.numero_item, i.id_producto, i.id_vendedor "
                    "FROM limpio.items_pedido i ANTI JOIN limpio.productos p "
                    "ON i.id_producto = p.id_producto ORDER BY i.id_pedido, i.numero_item LIMIT 5"
                ).fetchall(),
            )
        )
    if huerf_vendedor:
        ejemplos.append(
            bloque_ejemplos(
                "ítems sin vendedor en `limpio.vendedores`",
                ["id_pedido", "numero_item", "id_producto", "id_vendedor"],
                con.execute(
                    "SELECT i.id_pedido, i.numero_item, i.id_producto, i.id_vendedor "
                    "FROM limpio.items_pedido i ANTI JOIN limpio.vendedores v "
                    "ON i.id_vendedor = v.id_vendedor ORDER BY i.id_pedido, i.numero_item LIMIT 5"
                ).fetchall(),
            )
        )
    reglas.append(
        regla(
            8,
            "Todo ítem encuentra su pedido, su producto y su vendedor en `limpio`",
            "`limpio.items_pedido` contra `limpio.pedidos`, `limpio.productos` y `limpio.vendedores`",
            "0 ítems huérfanos en las tres relaciones",
            f"ítems sin pedido: {entero(huerf_pedido)}; sin producto: "
            f"{entero(huerf_producto)}; sin vendedor: {entero(huerf_vendedor)}, "
            f"sobre {entero(n_items_limpio)} ítems",
            [
                ("Ítems sin pedido", entero(huerf_pedido)),
                ("Ítems sin producto", entero(huerf_producto)),
                ("Ítems sin vendedor", entero(huerf_vendedor)),
            ],
            fallos,
            ejemplos,
        )
    )

    return reglas


# --------------------------------------------------------------------------
# Inventario de tablas leido al final (para demostrar que nada cambio)
# --------------------------------------------------------------------------
def conteos_esquemas(con: duckdb.DuckDBPyConnection) -> list[list[str]]:
    filas = []
    for esquema in ("crudo", "limpio", "estrella"):
        tablas = con.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = ? ORDER BY table_name",
            [esquema],
        ).fetchall()
        if not tablas:
            filas.append([f"`{esquema}`", "(sin tablas)", "—"])
            continue
        for (tabla,) in tablas:
            n = con.execute(
                f'SELECT count(*) FROM "{esquema}"."{tabla}"'
            ).fetchone()[0]
            filas.append([f"`{esquema}`", f"`{tabla}`", entero(n)])
    return filas


def escribir_informe(reglas: list[dict], conteos: list[list[str]]) -> None:
    total = len(reglas)
    aprobadas = sum(1 for r in reglas if r["veredicto"] == "APROBADA")
    incumplidas = total - aprobadas
    candado = "ABIERTO" if incumplidas == 0 else "CERRADO"

    lineas: list[str] = []
    lineas.append("# Reporte de validación — Olist")
    lineas.append("")
    lineas.append(f"- **Fecha:** {date.today().isoformat()}")
    lineas.append("- **Autor:** validador del proyecto (Entrega 3 de 7)")
    lineas.append("- **Script:** `pipeline/03_validar.py` (re-ejecutable, solo lectura)")
    lineas.append("- **Base de datos:** `olist.duckdb`")
    lineas.append(
        "- **Alcance:** primera pasada, antes de modelar. Se valida el esquema "
        "`limpio` contrastándolo con `crudo`. El esquema `estrella` no se valida "
        "todavía (aún no existe)."
    )
    lineas.append(
        "- **Garantía:** el script abre la base en modo solo lectura; ninguna tabla "
        "de `crudo`, `limpio` ni `estrella` se modifica."
    )
    lineas.append(
        "- **Nota de nombres:** la orden de trabajo llama `limpio.items` a la tabla "
        "de ítems; en la base esa tabla se llama **`limpio.items_pedido`** (y su "
        "origen es `crudo.items`). Las reglas 2, 3, 6 y 8 se validan contra "
        "`limpio.items_pedido`."
    )
    lineas.append("")

    lineas.append("## 0. Resumen para la aplicación")
    lineas.append("")
    lineas.append(f"- **Reglas evaluadas:** {total}")
    lineas.append(f"- **APROBADA:** {aprobadas}")
    if incumplidas:
        lineas.append(f"- **FALLIDA:** {incumplidas}")
    else:
        lineas.append("- **Incumplidas:** 0")
    lineas.append(f"- **Candado del botón Modelar:** **{candado}**")
    if incumplidas == 0:
        lineas.append(
            "- **Motivo:** las 8 reglas se cumplen; el modelador puede empezar."
        )
    else:
        lineas.append(
            "- **Motivo:** hay al menos una regla FALLIDA; el modelador queda "
            "bloqueado y la corrección vuelve al limpiador. No se relaja la regla."
        )
    lineas.append("")

    lineas.append("## 1. Tabla de veredictos")
    lineas.append("")
    filas = []
    for r in reglas:
        filas.append(
            [str(r["numero"]), r["titulo"], r["esperado"], r["obtenido"], f"**{r['veredicto']}**"]
        )
    lineas += tabla_md(
        ["#", "Regla", "Valor esperado", "Valor obtenido", "Veredicto"], filas
    )
    lineas.append("")

    lineas.append("## 2. Detalle por regla")
    lineas.append("")
    for r in reglas:
        lineas.append(f"### Regla {r['numero']} — {r['titulo']}")
        lineas.append("")
        lineas.append(f"- **Esquema y tablas:** {r['alcance']}")
        lineas.append(f"- **Valor esperado:** {r['esperado']}")
        lineas.append(f"- **Valor obtenido:** {r['obtenido']}")
        lineas.append("")
        lineas.append("Comprobaciones:")
        lineas.append("")
        lineas += tabla_md(["Medida", "Valor"], [[k, v] for k, v in r["detalle"]])
        lineas.append("")
        if r["veredicto"] == "FALLIDA":
            lineas.append(
                f"- **Filas que incumplen la regla:** {entero(r['fallos'])}"
            )
            lineas.append("")
            for bloque in r["ejemplos"]:
                lineas += bloque
        lineas.append(f"- **Veredicto:** **{r['veredicto']}**")
        lineas.append("")

    lineas.append("## 3. Estado de las tablas después de validar")
    lineas.append("")
    lineas.append(
        "Conteos leídos al terminar la validación. La validación no escribe en la "
        "base, así que deben coincidir con los de `reportes/inventario.md` y "
        "`reportes/bitacora.md`."
    )
    lineas.append("")
    lineas += tabla_md(["Esquema", "Tabla", "Filas"], conteos)
    lineas.append("")

    lineas.append("## 4. Notas y decisiones citadas")
    lineas.append("")
    lineas.append(
        "- Regla 1: el grano de `limpio.pedidos` es una fila por pedido, sin "
        "exclusiones; se conservan los 99.441 pedidos."
    )
    lineas.append(
        "- Reglas 4 y 5: la bitácora (`reportes/bitacora.md`, decisiones 4 y 5) "
        "fija una fila por pedido en `resenas` (98.673) y en `pagos` (99.440). Esas "
        "agregaciones explican la diferencia de filas frente a `crudo` y no son un "
        "defecto: la suma de `total_pagado` cuadra al centavo con "
        "`payment_value` de `crudo.pagos`."
    )
    lineas.append(
        "- Regla 6: `precio` y `flete` además se comprueban como no nulos, para que "
        "ninguna medida del modelo estrella pierda importe."
    )
    lineas.append(
        "- Regla 7: se comparan solo pedidos con ambas fechas no nulas. Los 2.965 "
        "pedidos sin `fecha_entrega` quedan fuera de la comparación y se cuentan en "
        "el detalle; los 189 pedidos marcados con `fecha_inconsistente = TRUE` en la "
        "bitácora lo están por despacho anterior a la compra o por entrega anterior "
        "al despacho, no por entrega anterior a la compra, que es lo que exige esta "
        "regla."
    )
    lineas.append(
        "- Regla 8: los 775 pedidos sin ítems no incumplen esta regla, porque la "
        "comprobación va de ítem a dimensión (ningún ítem queda huérfano), no al "
        "revés."
    )
    lineas.append("")

    INFORME.parent.mkdir(parents=True, exist_ok=True)
    INFORME.write_text("\n".join(lineas), encoding="utf-8")


def main() -> int:
    if not BASE.exists():
        print(f"ERROR: no existe la base {BASE}. Ejecute antes 01_perfilar.py y 02_limpiar.py.")
        return 1

    con = duckdb.connect(str(BASE), read_only=True)
    try:
        reglas = validar(con)
        conteos = conteos_esquemas(con)
    finally:
        con.close()

    escribir_informe(reglas, conteos)

    aprobadas = sum(1 for r in reglas if r["veredicto"] == "APROBADA")
    incumplidas = len(reglas) - aprobadas
    print(f"Validacion de {len(reglas)} reglas sobre el esquema limpio:")
    for r in reglas:
        print(f"  Regla {r['numero']}: {r['veredicto']:<8} | {r['obtenido']}")
    print(f"APROBADAS: {aprobadas}  INCUMPLIDAS: {incumplidas}")
    print(f"Candado del boton Modelar: {'ABIERTO' if incumplidas == 0 else 'CERRADO'}")
    try:
        ubicacion = INFORME.relative_to(RAIZ)
    except ValueError:
        ubicacion = INFORME
    print(f"Informe escrito en {ubicacion}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
