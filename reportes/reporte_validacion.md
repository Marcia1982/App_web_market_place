# Reporte de validación — Olist

- **Fecha:** 2026-12-02
- **Autor:** validador del proyecto (Entrega 3 de 7)
- **Script:** `pipeline/03_validar.py` (re-ejecutable, solo lectura)
- **Base de datos:** `olist.duckdb`
- **Alcance:** primera pasada, antes de modelar. Se valida el esquema `limpio` contrastándolo con `crudo`. El esquema `estrella` no se valida todavía (aún no existe).
- **Garantía:** el script abre la base en modo solo lectura; ninguna tabla de `crudo`, `limpio` ni `estrella` se modifica.
- **Nota de nombres:** la orden de trabajo llama `limpio.items` a la tabla de ítems; en la base esa tabla se llama **`limpio.items_pedido`** (y su origen es `crudo.items`). Las reglas 2, 3, 6 y 8 se validan contra `limpio.items_pedido`.

## 0. Resumen para la aplicación

- **Reglas evaluadas:** 8
- **APROBADA:** 8
- **Incumplidas:** 0
- **Candado del botón Modelar:** **ABIERTO**
- **Motivo:** las 8 reglas se cumplen; el modelador puede empezar.

## 1. Tabla de veredictos

| # | Regla | Valor esperado | Valor obtenido | Veredicto |
| --- | --- | --- | --- | --- |
| 1 | `limpio.pedidos` conserva las filas de `crudo.pedidos` y su clave no se repite | 99.441 = 99.441 filas y 0 `id_pedido` repetidos | 99.441 filas en `limpio.pedidos`, 99.441 en `crudo.pedidos`, 99.441 `id_pedido` distintos, 0 repetidos | **APROBADA** |
| 2 | `limpio.items_pedido` conserva las filas de `crudo.items` | 112.650 = 112.650 filas | 112.650 filas en `limpio.items_pedido`, 112.650 en `crudo.items` | **APROBADA** |
| 3 | Las sumas de `precio` y `flete` de `limpio.items_pedido` igualan a las de `crudo.items` | precio 13.591.643,70 y flete 2.256.599,44 en ambas capas | precio 13.591.643,70 frente a 13.591.643,70; flete 2.256.599,44 frente a 2.256.599,44 | **APROBADA** |
| 4 | La suma de `total_pagado` de `limpio.pagos` iguala a la suma de `payment_value` de `crudo.pagos` | 16.008.872,12 en ambas capas | 16.008.872,12 en `limpio` frente a 16.008.872,12 en `crudo` | **APROBADA** |
| 5 | `id_pedido` es único en `limpio.resenas` y en `limpio.pagos` | 98.673 = 98.673 y 99.440 = 99.440, con 0 repetidos | `limpio.resenas`: 98.673 filas y 98.673 pedidos distintos (0 repetidos); `limpio.pagos`: 99.440 filas y 99.440 pedidos distintos (0 repetidos) | **APROBADA** |
| 6 | Calificaciones entre 1 y 5 y sin precios ni fletes negativos | 0 calificaciones fuera de 1..5 o nulas y 0 precios o fletes negativos o nulos | calificación entre 1 y 5 con 0 nulas; 0 fuera de rango; precios negativos o nulos: 0; fletes negativos o nulos: 0 | **APROBADA** |
| 7 | Ningún pedido tiene `fecha_entrega` anterior a `fecha_compra` | 0 pedidos con entrega anterior a la compra | 0 pedidos incumplen sobre 96.476 comparables (2.965 pedidos sin fecha de entrega quedan fuera de la comparación, en NULL) | **APROBADA** |
| 8 | Todo ítem encuentra su pedido, su producto y su vendedor en `limpio` | 0 ítems huérfanos en las tres relaciones | ítems sin pedido: 0; sin producto: 0; sin vendedor: 0, sobre 112.650 ítems | **APROBADA** |

## 2. Detalle por regla

### Regla 1 — `limpio.pedidos` conserva las filas de `crudo.pedidos` y su clave no se repite

- **Esquema y tablas:** `crudo.pedidos` → `limpio.pedidos`
- **Valor esperado:** 99.441 = 99.441 filas y 0 `id_pedido` repetidos
- **Valor obtenido:** 99.441 filas en `limpio.pedidos`, 99.441 en `crudo.pedidos`, 99.441 `id_pedido` distintos, 0 repetidos

Comprobaciones:

| Medida | Valor |
| --- | --- |
| Filas en `limpio.pedidos` | 99.441 |
| Filas en `crudo.pedidos` | 99.441 |
| `id_pedido` distintos | 99.441 |
| `id_pedido` repetidos (filas excedentes) | 0 |

- **Veredicto:** **APROBADA**

### Regla 2 — `limpio.items_pedido` conserva las filas de `crudo.items`

- **Esquema y tablas:** `crudo.items` → `limpio.items_pedido` (la tabla de items del esquema limpio se llama `items_pedido`, no `items`)
- **Valor esperado:** 112.650 = 112.650 filas
- **Valor obtenido:** 112.650 filas en `limpio.items_pedido`, 112.650 en `crudo.items`

Comprobaciones:

| Medida | Valor |
| --- | --- |
| Filas en `limpio.items_pedido` | 112.650 |
| Filas en `crudo.items` | 112.650 |
| Diferencia | 0 |

- **Veredicto:** **APROBADA**

### Regla 3 — Las sumas de `precio` y `flete` de `limpio.items_pedido` igualan a las de `crudo.items`

- **Esquema y tablas:** `crudo.items` (texto casteado a DECIMAL(12,2)) → `limpio.items_pedido`
- **Valor esperado:** precio 13.591.643,70 y flete 2.256.599,44 en ambas capas
- **Valor obtenido:** precio 13.591.643,70 frente a 13.591.643,70; flete 2.256.599,44 frente a 2.256.599,44

Comprobaciones:

| Medida | Valor |
| --- | --- |
| Suma de `precio` en `limpio.items_pedido` | 13.591.643,70 |
| Suma de `price` en `crudo.items` | 13.591.643,70 |
| Diferencia de precio | 0,00 |
| Suma de `flete` en `limpio.items_pedido` | 2.256.599,44 |
| Suma de `freight_value` en `crudo.items` | 2.256.599,44 |
| Diferencia de flete | 0,00 |

- **Veredicto:** **APROBADA**

### Regla 4 — La suma de `total_pagado` de `limpio.pagos` iguala a la suma de `payment_value` de `crudo.pagos`

- **Esquema y tablas:** `crudo.pagos` (texto casteado a DECIMAL(12,2)) → `limpio.pagos` (una fila por pedido, decisión 5 de `reportes/bitacora.md`)
- **Valor esperado:** 16.008.872,12 en ambas capas
- **Valor obtenido:** 16.008.872,12 en `limpio` frente a 16.008.872,12 en `crudo`

Comprobaciones:

| Medida | Valor |
| --- | --- |
| Suma de `total_pagado` en `limpio.pagos` | 16.008.872,12 |
| Suma de `payment_value` en `crudo.pagos` | 16.008.872,12 |
| Diferencia | 0,00 |

- **Veredicto:** **APROBADA**

### Regla 5 — `id_pedido` es único en `limpio.resenas` y en `limpio.pagos`

- **Esquema y tablas:** `limpio.resenas` y `limpio.pagos` (una fila por pedido, decisiones 4 y 5 de `reportes/bitacora.md`)
- **Valor esperado:** 98.673 = 98.673 y 99.440 = 99.440, con 0 repetidos
- **Valor obtenido:** `limpio.resenas`: 98.673 filas y 98.673 pedidos distintos (0 repetidos); `limpio.pagos`: 99.440 filas y 99.440 pedidos distintos (0 repetidos)

Comprobaciones:

| Medida | Valor |
| --- | --- |
| `limpio.resenas` filas | 98.673 |
| `limpio.resenas` `id_pedido` distintos | 98.673 |
| `limpio.pagos` filas | 99.440 |
| `limpio.pagos` `id_pedido` distintos | 99.440 |

- **Veredicto:** **APROBADA**

### Regla 6 — Calificaciones entre 1 y 5 y sin precios ni fletes negativos

- **Esquema y tablas:** `limpio.resenas.calificacion` y `limpio.items_pedido.precio` / `flete`
- **Valor esperado:** 0 calificaciones fuera de 1..5 o nulas y 0 precios o fletes negativos o nulos
- **Valor obtenido:** calificación entre 1 y 5 con 0 nulas; 0 fuera de rango; precios negativos o nulos: 0; fletes negativos o nulos: 0

Comprobaciones:

| Medida | Valor |
| --- | --- |
| Calificación mínima | 1 |
| Calificación máxima | 5 |
| Calificaciones nulas | 0 |
| Calificaciones fuera de 1..5 | 0 |
| Precios negativos o nulos | 0 |
| Fletes negativos o nulos | 0 |

- **Veredicto:** **APROBADA**

### Regla 7 — Ningún pedido tiene `fecha_entrega` anterior a `fecha_compra`

- **Esquema y tablas:** `limpio.pedidos.fecha_compra` y `fecha_entrega`
- **Valor esperado:** 0 pedidos con entrega anterior a la compra
- **Valor obtenido:** 0 pedidos incumplen sobre 96.476 comparables (2.965 pedidos sin fecha de entrega quedan fuera de la comparación, en NULL)

Comprobaciones:

| Medida | Valor |
| --- | --- |
| Pedidos comparables (ambas fechas no nulas) | 96.476 |
| Pedidos sin `fecha_entrega` | 2.965 |
| Pedidos con entrega anterior a la compra | 0 |

- **Veredicto:** **APROBADA**

### Regla 8 — Todo ítem encuentra su pedido, su producto y su vendedor en `limpio`

- **Esquema y tablas:** `limpio.items_pedido` contra `limpio.pedidos`, `limpio.productos` y `limpio.vendedores`
- **Valor esperado:** 0 ítems huérfanos en las tres relaciones
- **Valor obtenido:** ítems sin pedido: 0; sin producto: 0; sin vendedor: 0, sobre 112.650 ítems

Comprobaciones:

| Medida | Valor |
| --- | --- |
| Ítems sin pedido | 0 |
| Ítems sin producto | 0 |
| Ítems sin vendedor | 0 |

- **Veredicto:** **APROBADA**

## 3. Estado de las tablas después de validar

Conteos leídos al terminar la validación. La validación no escribe en la base, así que deben coincidir con los de `reportes/inventario.md` y `reportes/bitacora.md`.

| Esquema | Tabla | Filas |
| --- | --- | --- |
| `crudo` | `clientes` | 99.441 |
| `crudo` | `items` | 112.650 |
| `crudo` | `pagos` | 103.886 |
| `crudo` | `pedidos` | 99.441 |
| `crudo` | `productos` | 32.951 |
| `crudo` | `resenas` | 99.224 |
| `crudo` | `traduccion` | 71 |
| `crudo` | `vendedores` | 3.095 |
| `limpio` | `categorias` | 71 |
| `limpio` | `clientes` | 99.441 |
| `limpio` | `items_pedido` | 112.650 |
| `limpio` | `pagos` | 99.440 |
| `limpio` | `pedidos` | 99.441 |
| `limpio` | `productos` | 32.951 |
| `limpio` | `resenas` | 98.673 |
| `limpio` | `vendedores` | 3.095 |
| `estrella` | (sin tablas) | — |

## 4. Notas y decisiones citadas

- Regla 1: el grano de `limpio.pedidos` es una fila por pedido, sin exclusiones; se conservan los 99.441 pedidos.
- Reglas 4 y 5: la bitácora (`reportes/bitacora.md`, decisiones 4 y 5) fija una fila por pedido en `resenas` (98.673) y en `pagos` (99.440). Esas agregaciones explican la diferencia de filas frente a `crudo` y no son un defecto: la suma de `total_pagado` cuadra al centavo con `payment_value` de `crudo.pagos`.
- Regla 6: `precio` y `flete` además se comprueban como no nulos, para que ninguna medida del modelo estrella pierda importe.
- Regla 7: se comparan solo pedidos con ambas fechas no nulas. Los 2.965 pedidos sin `fecha_entrega` quedan fuera de la comparación y se cuentan en el detalle; los 189 pedidos marcados con `fecha_inconsistente = TRUE` en la bitácora lo están por despacho anterior a la compra o por entrega anterior al despacho, no por entrega anterior a la compra, que es lo que exige esta regla.
- Regla 8: los 775 pedidos sin ítems no incumplen esta regla, porque la comprobación va de ítem a dimensión (ningún ítem queda huérfano), no al revés.
