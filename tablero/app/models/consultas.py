"""Consultas del tablero analitico Olist (esquema ``estrella`` de Supabase).

Cada funcion corresponde a un bloque del contrato de ``reportes/arquitectura_tablero.md``
(seccion 6) y recibe ``anio`` y ``estado`` opcionales. Todo el SQL es ``SELECT`` /
``WITH`` parametrizado: los valores viajan como ``%s`` y nunca se concatenan.

Las consultas leen directamente de las tablas base del esquema estrella
(``hechos_ventas``, ``dim_*``). No se crean tablas resumen materiales ni se usa
cache en memoria: eso romperia la regla de "una conexion por peticion" y
"sin estado compartido" de la arquitectura y no funcionaria en Vercel
(serverless, sin estado entre invocaciones).

Reglas de negocio aplicadas (AGENTS.md y arquitectura):

- Ventas = ``sum(precio)``; el flete se informa aparte.
- Pedidos = ``id_pedido`` distintos; clientes = ``id_cliente_unico`` distintos.
- Las preguntas 4, 5 y 6 se calculan **por pedido**: primero se obtiene la lista de
  ``id_pedido`` distintos de ``hechos_ventas`` con los filtros y luego se une con
  ``dim_pedido`` (1:1). Nunca se une ``dim_pedido`` directo a los items.
- Entrega tardia y dias de entrega solo sobre pedidos con ``dias_entrega`` no nula.
"""

from __future__ import annotations

import logging
import time
from contextlib import nullcontext
from datetime import datetime, timezone
from typing import Any

from . import db

_log = logging.getLogger("tablero.consultas")

_MONEDA = "BRL"

_FROM_ITEM = """
    FROM estrella.hechos_ventas hv
    JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
"""


def _medir(nombre: str, funcion, *args, **kwargs):
    """Ejecuta una consulta de negocio y registra su tiempo en consola."""
    t0 = time.perf_counter()
    resultado = funcion(*args, **kwargs)
    ms = (time.perf_counter() - t0) * 1000
    _log.info("consulta %-20s: %7.1f ms", nombre, ms)
    return resultado


def _filtros_sql(anio: int | None, estado: str | None) -> tuple[str, list[Any]]:
    """Devuelve la clausula WHERE y sus parametros para consultas de items."""
    condiciones: list[str] = []
    parametros: list[Any] = []
    if anio is not None:
        condiciones.append("EXTRACT(YEAR FROM hv.fecha_compra) = %s")
        parametros.append(int(anio))
    if estado is not None:
        condiciones.append("dc.estado = %s")
        parametros.append(estado)
    clausula = ""
    if condiciones:
        clausula = " WHERE " + " AND ".join(condiciones)
    return clausula, parametros


def _pedidos_cte(
    anio: int | None,
    estado: str | None,
    con_fecha: bool = False,
) -> tuple[str, list[Any]]:
    """CTE con los pedidos distintos del filtro (base de las preguntas 4, 5 y 6).

    Con ``con_fecha`` conserva la fecha de compra del pedido (la minima de sus
    items, que es la misma para todo el pedido) para agrupar la entrega por mes.
    """
    clausula, parametros = _filtros_sql(anio, estado)
    if con_fecha:
        cuerpo = (
            " SELECT hv.id_pedido AS id_pedido,"
            " MIN(hv.fecha_compra) AS fecha_compra"
            f" {_FROM_ITEM}"
            f" {clausula}"
            " GROUP BY hv.id_pedido"
        )
    else:
        cuerpo = (
            " SELECT DISTINCT hv.id_pedido AS id_pedido"
            f" {_FROM_ITEM}"
            f" {clausula}"
        )
    return "WITH pedidos AS (" + cuerpo + " )", parametros


def _num(valor: Any, decimales: int = 2) -> float | None:
    """Convierte ``Decimal``/``None`` a numero JSON con redondeo fijo."""
    if valor is None:
        return None
    return round(float(valor), decimales)


def _ent(valor: Any) -> int:
    if valor is None:
        return 0
    return int(valor)


# ---------------------------------------------------------------------------
# Filtros disponibles
# ---------------------------------------------------------------------------

def opciones(conn=None) -> tuple[list[int], list[str]]:
    """Anios con ventas y UF disponibles, en orden de presentacion."""
    filas_anios = db.consultar(
        """
        SELECT DISTINCT EXTRACT(YEAR FROM hv.fecha_compra)::integer AS anio
        FROM estrella.hechos_ventas hv
        ORDER BY anio
        """,
        conn=conn,
    )
    filas_estados = db.consultar(
        """
        SELECT DISTINCT dc.estado AS estado
        FROM estrella.dim_cliente dc
        WHERE dc.estado IS NOT NULL AND dc.estado <> ''
        ORDER BY dc.estado
        """,
        conn=conn,
    )
    anios = sorted({_ent(fila["anio"]) for fila in filas_anios})
    estados = [str(fila["estado"]) for fila in filas_estados]
    return anios, estados


def filtros(conn=None) -> dict[str, Any]:
    """Cuerpo de ``GET /api/filtros``."""
    anios, estados = opciones(conn=conn)
    return {"anios": anios, "estados": estados, "moneda": _MONEDA}


# ---------------------------------------------------------------------------
# Indicadores (pregunta 1, cabecera)
# ---------------------------------------------------------------------------

def indicadores(anio: int | None = None, estado: str | None = None, conn=None) -> dict[str, Any]:
    """Ventas, flete, pedidos, ticket, clientes, calificacion y tardanza."""
    clausula, parametros = _filtros_sql(anio, estado)

    base = db.consultar(
        f"""
        SELECT COALESCE(SUM(hv.precio), 0) AS ventas,
               COALESCE(SUM(hv.flete), 0) AS flete,
               COUNT(DISTINCT hv.id_pedido) AS pedidos
        {_FROM_ITEM}
        {clausula}
        """,
        parametros,
        conn=conn,
    )[0]

    # Clientes = id_cliente_unico distintos. Sin filtro de ano se cuenta la base
    # completa de dim_cliente (96.096, cifra de control); con ano se limita a los
    # clientes con compras de ese ano.
    condiciones_cliente: list[str] = []
    parametros_cliente: list[Any] = []
    if estado is not None:
        condiciones_cliente.append("dc.estado = %s")
        parametros_cliente.append(estado)
    if anio is not None:
        condiciones_cliente.append(
            "dc.id_cliente IN ("
            " SELECT hv.id_cliente FROM estrella.hechos_ventas hv"
            " WHERE EXTRACT(YEAR FROM hv.fecha_compra) = %s)"
        )
        parametros_cliente.append(int(anio))
    clausula_cliente = ""
    if condiciones_cliente:
        clausula_cliente = " WHERE " + " AND ".join(condiciones_cliente)

    clientes = db.consultar(
        f"""
        SELECT COUNT(DISTINCT dc.id_cliente_unico) AS clientes
        FROM estrella.dim_cliente dc
        {clausula_cliente}
        """,
        parametros_cliente,
        conn=conn,
    )[0]

    sql_pedidos, parametros_pedidos = _pedidos_cte(anio, estado)
    por_pedido = db.consultar(
        sql_pedidos
        + """
        SELECT COUNT(*) FILTER (WHERE dp.dias_entrega IS NOT NULL) AS pedidos_con_entrega,
               COUNT(*) FILTER (WHERE dp.dias_entrega IS NOT NULL AND dp.entrega_tardia) AS tardios,
               AVG(dp.calificacion) AS calificacion_promedio
        FROM pedidos p
        JOIN estrella.dim_pedido dp ON dp.id_pedido = p.id_pedido
        """,
        parametros_pedidos,
        conn=conn,
    )[0]

    ventas = _num(base["ventas"]) or 0.0
    pedidos = _ent(base["pedidos"])
    ticket = round(ventas / pedidos, 2) if pedidos else 0.0

    con_entrega = _ent(por_pedido["pedidos_con_entrega"])
    tardios = _ent(por_pedido["tardios"])
    tardanza = round(tardios * 100.0 / con_entrega, 2) if con_entrega else None

    return {
        "ventas": ventas,
        "flete": _num(base["flete"]) or 0.0,
        "pedidos": pedidos,
        "ticket_promedio": ticket,
        "clientes": _ent(clientes["clientes"]),
        "calificacion_promedio": _num(por_pedido["calificacion_promedio"]),
        "porcentaje_entrega_tardia": tardanza,
    }


# ---------------------------------------------------------------------------
# Pregunta 1 — ventas por mes
# ---------------------------------------------------------------------------

def ventas_por_mes(anio: int | None = None, estado: str | None = None, conn=None) -> list[dict[str, Any]]:
    clausula, parametros = _filtros_sql(anio, estado)
    filas = db.consultar(
        f"""
        SELECT df.anio AS anio,
               df.mes AS mes,
               COALESCE(SUM(hv.precio), 0) AS ventas,
               COALESCE(SUM(hv.flete), 0) AS flete,
               COUNT(DISTINCT hv.id_pedido) AS pedidos
        FROM estrella.hechos_ventas hv
        JOIN estrella.dim_fecha df ON df.fecha = hv.fecha_compra
        JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
        {clausula}
        GROUP BY df.anio, df.mes
        ORDER BY df.anio, df.mes
        """,
        parametros,
        conn=conn,
    )
    return [
        {
            "anio": _ent(fila["anio"]),
            "mes": _ent(fila["mes"]),
            "etiqueta": f"{_ent(fila['anio']):04d}-{_ent(fila['mes']):02d}",
            "ventas": _num(fila["ventas"]),
            "flete": _num(fila["flete"]),
            "pedidos": _ent(fila["pedidos"]),
        }
        for fila in filas
    ]


# ---------------------------------------------------------------------------
# Pregunta 2 — categorias (Pareto)
# ---------------------------------------------------------------------------

def categorias(anio: int | None = None, estado: str | None = None, conn=None) -> list[dict[str, Any]]:
    clausula, parametros = _filtros_sql(anio, estado)
    filas = db.consultar(
        f"""
        WITH base AS (
            SELECT dp.categoria AS categoria,
                   dp.categoria_ingles AS categoria_ingles,
                   SUM(hv.precio) AS ventas,
                   COUNT(DISTINCT hv.id_pedido) AS pedidos
            FROM estrella.hechos_ventas hv
            JOIN estrella.dim_producto dp ON dp.id_producto = hv.id_producto
            JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
            {clausula}
            GROUP BY dp.categoria, dp.categoria_ingles
        ),
        total AS (
            SELECT COALESCE(SUM(ventas), 0) AS total FROM base
        ),
        ranking AS (
            SELECT base.categoria,
                   base.categoria_ingles,
                   base.ventas,
                   base.pedidos,
                   CASE WHEN total.total > 0
                        THEN base.ventas * 100.0 / total.total
                        ELSE 0 END AS porcentaje,
                   CASE WHEN total.total > 0
                        THEN SUM(base.ventas) OVER (
                                 ORDER BY base.ventas DESC, base.categoria_ingles ASC
                                 ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                             ) * 100.0 / total.total
                        ELSE 0 END AS porcentaje_acumulado
            FROM base CROSS JOIN total
        )
        SELECT categoria, categoria_ingles, ventas, pedidos,
               porcentaje, porcentaje_acumulado
        FROM ranking
        ORDER BY ventas DESC, categoria_ingles ASC
        LIMIT 10
        """,
        parametros,
        conn=conn,
    )
    return [
        {
            "categoria": fila["categoria"],
            "categoria_ingles": fila["categoria_ingles"],
            "ventas": _num(fila["ventas"]),
            "pedidos": _ent(fila["pedidos"]),
            "porcentaje": _num(fila["porcentaje"]),
            "porcentaje_acumulado": _num(fila["porcentaje_acumulado"]),
        }
        for fila in filas
    ]


# ---------------------------------------------------------------------------
# Pregunta 3 — estados de los clientes
# ---------------------------------------------------------------------------

def estados(anio: int | None = None, estado: str | None = None, conn=None) -> list[dict[str, Any]]:
    clausula, parametros = _filtros_sql(anio, estado)
    filas = db.consultar(
        f"""
        SELECT dc.estado AS estado,
               COUNT(DISTINCT dc.id_cliente_unico) AS clientes,
               COUNT(DISTINCT hv.id_pedido) AS pedidos,
               COALESCE(SUM(hv.precio), 0) AS ventas,
               SUM(SUM(hv.precio)) OVER () AS total_ventas
        {_FROM_ITEM}
        {clausula}
        GROUP BY dc.estado
        ORDER BY ventas DESC, dc.estado ASC
        LIMIT 10
        """,
        parametros,
        conn=conn,
    )
    resultados = []
    for fila in filas:
        total = float(fila["total_ventas"] or 0)
        ventas = float(fila["ventas"] or 0)
        porcentaje = round(ventas * 100.0 / total, 2) if total else 0.0
        resultados.append(
            {
                "estado": fila["estado"],
                "clientes": _ent(fila["clientes"]),
                "pedidos": _ent(fila["pedidos"]),
                "ventas": _num(ventas),
                "porcentaje_ventas": porcentaje,
            }
        )
    return resultados


# ---------------------------------------------------------------------------
# Pregunta 4 — como pagan los clientes (por pedido)
# ---------------------------------------------------------------------------

def pagos(anio: int | None = None, estado: str | None = None, conn=None) -> list[dict[str, Any]]:
    sql_pedidos, parametros = _pedidos_cte(anio, estado)
    filas = db.consultar(
        sql_pedidos
        + """
        , total AS (
            SELECT COUNT(*) AS total FROM pedidos
        )
        SELECT dp.tipo_pago_principal AS tipo,
               COUNT(*) AS pedidos,
               CASE WHEN t.total > 0
                    THEN COUNT(*) * 100.0 / t.total
                    ELSE 0 END AS porcentaje
        FROM pedidos p
        JOIN estrella.dim_pedido dp ON dp.id_pedido = p.id_pedido
        CROSS JOIN total t
        GROUP BY dp.tipo_pago_principal, t.total
        ORDER BY pedidos DESC, dp.tipo_pago_principal ASC
        """,
        parametros,
        conn=conn,
    )
    return [
        {
            "tipo": fila["tipo"],
            "pedidos": _ent(fila["pedidos"]),
            "porcentaje": _num(fila["porcentaje"]),
        }
        for fila in filas
    ]


# ---------------------------------------------------------------------------
# Pregunta 5 — entregas a tiempo (por pedido)
# ---------------------------------------------------------------------------

def entrega_por_mes(anio: int | None = None, estado: str | None = None, conn=None) -> list[dict[str, Any]]:
    sql_pedidos, parametros = _pedidos_cte(anio, estado, con_fecha=True)
    filas = db.consultar(
        sql_pedidos
        + """
        SELECT EXTRACT(YEAR FROM p.fecha_compra)::integer AS anio,
               EXTRACT(MONTH FROM p.fecha_compra)::integer AS mes,
               AVG(dp.dias_entrega) AS dias_promedio,
               COUNT(*) AS pedidos_con_entrega,
               CASE WHEN COUNT(*) > 0
                    THEN COUNT(*) FILTER (WHERE dp.entrega_tardia) * 100.0 / COUNT(*)
                    ELSE 0 END AS porcentaje_tardio
        FROM pedidos p
        JOIN estrella.dim_pedido dp ON dp.id_pedido = p.id_pedido
        WHERE dp.dias_entrega IS NOT NULL
        GROUP BY 1, 2
        ORDER BY 1, 2
        """,
        parametros,
        conn=conn,
    )
    return [
        {
            "anio": _ent(fila["anio"]),
            "mes": _ent(fila["mes"]),
            "etiqueta": f"{_ent(fila['anio']):04d}-{_ent(fila['mes']):02d}",
            "dias_promedio": _num(fila["dias_promedio"]),
            "porcentaje_tardio": _num(fila["porcentaje_tardio"]),
            "pedidos_con_entrega": _ent(fila["pedidos_con_entrega"]),
        }
        for fila in filas
    ]


# ---------------------------------------------------------------------------
# Pregunta 6 — satisfaccion y peso de la entrega tardia (por pedido)
# ---------------------------------------------------------------------------

def satisfaccion(anio: int | None = None, estado: str | None = None, conn=None) -> dict[str, Any]:
    sql_pedidos, parametros = _pedidos_cte(anio, estado)
    resumen = db.consultar(
        sql_pedidos
        + """
        SELECT COUNT(*) FILTER (WHERE dp.calificacion IS NOT NULL) AS pedidos_con_calificacion,
               AVG(dp.calificacion) AS promedio,
               AVG(dp.calificacion) FILTER (
                   WHERE dp.dias_entrega IS NOT NULL AND NOT dp.entrega_tardia
               ) AS promedio_a_tiempo,
               AVG(dp.calificacion) FILTER (
                   WHERE dp.dias_entrega IS NOT NULL AND dp.entrega_tardia
               ) AS promedio_tardia,
               COUNT(*) FILTER (
                   WHERE dp.dias_entrega IS NOT NULL AND NOT dp.entrega_tardia
               ) AS pedidos_a_tiempo,
               COUNT(*) FILTER (
                   WHERE dp.dias_entrega IS NOT NULL AND dp.entrega_tardia
               ) AS pedidos_tardia
        FROM pedidos p
        JOIN estrella.dim_pedido dp ON dp.id_pedido = p.id_pedido
        """,
        parametros,
        conn=conn,
    )[0]

    filas_dist = db.consultar(
        sql_pedidos
        + """
        SELECT dp.calificacion AS calificacion, COUNT(*) AS pedidos
        FROM pedidos p
        JOIN estrella.dim_pedido dp ON dp.id_pedido = p.id_pedido
        WHERE dp.calificacion IS NOT NULL
        GROUP BY dp.calificacion
        ORDER BY dp.calificacion
        """,
        parametros,
        conn=conn,
    )
    conteo = {_ent(fila["calificacion"]): _ent(fila["pedidos"]) for fila in filas_dist}
    total_con = _ent(resumen["pedidos_con_calificacion"])

    distribucion = []
    for nota in range(1, 6):
        pedidos_nota = conteo.get(nota, 0)
        porcentaje = round(pedidos_nota * 100.0 / total_con, 2) if total_con else 0.0
        distribucion.append(
            {"calificacion": nota, "pedidos": pedidos_nota, "porcentaje": porcentaje}
        )

    return {
        "distribucion": distribucion,
        "promedio": _num(resumen["promedio"]),
        "promedio_a_tiempo": _num(resumen["promedio_a_tiempo"]),
        "promedio_tardia": _num(resumen["promedio_tardia"]),
        "pedidos_con_calificacion": total_con,
        "pedidos_a_tiempo": _ent(resumen["pedidos_a_tiempo"]),
        "pedidos_tardia": _ent(resumen["pedidos_tardia"]),
    }


# ---------------------------------------------------------------------------
# Pregunta 7 — vendedores que mas venden
# ---------------------------------------------------------------------------

def vendedores(anio: int | None = None, estado: str | None = None, conn=None) -> list[dict[str, Any]]:
    clausula, parametros = _filtros_sql(anio, estado)
    filas = db.consultar(
        f"""
        SELECT hv.id_vendedor AS id_vendedor,
               dv.ciudad AS ciudad,
               dv.estado AS estado,
               COALESCE(SUM(hv.precio), 0) AS ventas,
               COUNT(DISTINCT hv.id_pedido) AS pedidos
        FROM estrella.hechos_ventas hv
        JOIN estrella.dim_vendedor dv ON dv.id_vendedor = hv.id_vendedor
        JOIN estrella.dim_cliente dc ON dc.id_cliente = hv.id_cliente
        {clausula}
        GROUP BY hv.id_vendedor, dv.ciudad, dv.estado
        ORDER BY ventas DESC, hv.id_vendedor ASC
        LIMIT 10
        """,
        parametros,
        conn=conn,
    )
    return [
        {
            "id_vendedor": fila["id_vendedor"],
            "ciudad": fila["ciudad"],
            "estado": fila["estado"],
            "ventas": _num(fila["ventas"]),
            "pedidos": _ent(fila["pedidos"]),
        }
        for fila in filas
    ]


# ---------------------------------------------------------------------------
# Orquestador del contrato JSON (11 llaves raiz)
# ---------------------------------------------------------------------------

def datos_tablero(
    anio: int | None = None,
    estado: str | None = None,
    conn=None,
) -> dict[str, Any]:
    """Compone el JSON completo de ``GET /api/datos`` (arquitectura §6).

    Si recibe una conexion abierta (la de la peticion) la reutiliza; si no, abre
    una sola conexion para todo el bloque y la cierra al terminar.
    """
    inicio_dt = datetime.now(timezone.utc)
    inicio = time.perf_counter()

    gestor = nullcontext(conn) if conn is not None else db.conexion()
    with gestor as activa:
        datos: dict[str, Any] = {
            "filtros": {"anio": anio, "estado": estado},
            "indicadores": _medir("indicadores", indicadores, anio, estado, conn=activa),
            "ventas_por_mes": _medir("ventas_por_mes", ventas_por_mes, anio, estado, conn=activa),
            "categorias": _medir("categorias", categorias, anio, estado, conn=activa),
            "estados": _medir("estados", estados, anio, estado, conn=activa),
            "pagos": _medir("pagos", pagos, anio, estado, conn=activa),
            "entrega_por_mes": _medir("entrega_por_mes", entrega_por_mes, anio, estado, conn=activa),
            "satisfaccion": _medir("satisfaccion", satisfaccion, anio, estado, conn=activa),
            "vendedores": _medir("vendedores", vendedores, anio, estado, conn=activa),
        }

    datos["generado_en"] = inicio_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    datos["tiempo_ms"] = int(round((time.perf_counter() - inicio) * 1000))
    _log.info("pagina completa: %7.1f ms (anio=%s estado=%s)", datos["tiempo_ms"], anio, estado)
    return datos
