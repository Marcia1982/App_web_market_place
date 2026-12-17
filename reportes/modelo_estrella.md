# Modelo estrella del pipeline Olist

Generado por `pipeline/04_modelar.py`. Todas las cifras de este informe se miden en la base `olist.duckdb` en la misma ejecucion que crea las tablas, leyendo solo del esquema `limpio`.

## 1. Grano

- `estrella.hechos_ventas`: **un producto dentro de un pedido**, es decir, una fila de `limpio.items_pedido`. Tiene **112.650 filas**, exactamente las mismas que la tabla de origen.
- `estrella.dim_pedido`: un pedido. `estrella.dim_cliente`: un `id_cliente` (no una persona: `id_cliente_unico` se repite). `estrella.dim_producto`: un producto. `estrella.dim_vendedor`: un vendedor. `estrella.dim_fecha`: un dia del calendario.
- Las medidas aditivas (`precio`, `flete`, `total`) viven solo en los hechos. Los datos no aditivos a nivel de item (valor pagado, resena, estado, fechas del pedido) viven solo en `dim_pedido`, para que no se inflen al sumar.

## 2. Diccionario de tablas y columnas

### dim_cliente — un cliente por id_cliente (99.441 filas)

| Columna | Tipo | Descripcion |
| --- | --- | --- |
| `id_cliente` | VARCHAR | Clave del cliente segun el pedido (una por pedido en el origen). Clave de la dimension. |
| `id_cliente_unico` | VARCHAR | Identificador de la persona; puede repetirse entre pedidos distintos. |
| `ciudad` | VARCHAR | Ciudad del cliente, normalizada en la capa limpia. |
| `estado` | VARCHAR | Estado (UF) del cliente. |

### dim_producto — un producto por id_producto (32.951 filas)

| Columna | Tipo | Descripcion |
| --- | --- | --- |
| `id_producto` | VARCHAR | Clave del producto. Clave de la dimension. |
| `categoria` | VARCHAR | Categoria original en portugues; `sin_categoria` cuando falta. |
| `categoria_ingles` | VARCHAR | Categoria traducida al ingles; conserva el portugues si no hay traduccion. |
| `peso_g` | INTEGER | Peso del producto en gramos (NULL en 2 productos sin medidas). |

### dim_vendedor — un vendedor por id_vendedor (3.095 filas)

| Columna | Tipo | Descripcion |
| --- | --- | --- |
| `id_vendedor` | VARCHAR | Clave del vendedor. Clave de la dimension. |
| `ciudad` | VARCHAR | Ciudad del vendedor, normalizada en la capa limpia. |
| `estado` | VARCHAR | Estado (UF) del vendedor. |

### dim_fecha — un dia del calendario entre la primera y la ultima compra

| Columna | Tipo | Descripcion |
| --- | --- | --- |
| `fecha` | DATE | Dia del calendario. Clave de la dimension. |
| `anio` | INTEGER | Anio de la fecha. |
| `trimestre` | INTEGER | Trimestre del anio (1 a 4). |
| `mes` | INTEGER | Mes del anio (1 a 12). |
| `dia` | INTEGER | Dia del mes (1 a 31). |
| `dia_semana` | INTEGER | Dia de la semana ISO: 1 = lunes ... 7 = domingo. |
| `dia_semana_nombre` | VARCHAR | Nombre del dia de la semana en espanol, sin tildes. |

### dim_pedido — un pedido por id_pedido (99.441 filas)

| Columna | Tipo | Descripcion |
| --- | --- | --- |
| `id_pedido` | VARCHAR | Clave del pedido. Clave de la dimension. |
| `estado` | VARCHAR | Estado del pedido (delivered, shipped, canceled, ...). |
| `tipo_pago_principal` | VARCHAR | Tipo de pago dominante del pedido; `sin_pago` si el pedido no tiene pagos. |
| `total_pagado` | DECIMAL(12,2) | Suma de los pagos del pedido; 0,00 si el pedido no tiene pagos. |
| `n_pagos` | INTEGER | Cantidad de pagos del pedido; 0 si el pedido no tiene pagos. |
| `calificacion` | INTEGER | Calificacion de la resena (1 a 5); NULL si el pedido no tiene resena. |
| `dias_entrega` | INTEGER | Dias entre compra y entrega al cliente; NULL si no hay fecha de entrega. |
| `entrega_tardia` | BOOLEAN | Verdadero si la entrega fue posterior a la fecha estimada; falso si falta alguna fecha. |
| `fecha_inconsistente` | BOOLEAN | Marca heredada de limpio: despacho o entrega anteriores a la compra. |

### hechos_ventas — un producto dentro de un pedido (112.650 filas)

| Columna | Tipo | Descripcion |
| --- | --- | --- |
| `id_pedido` | VARCHAR | Pedido del item. Clave foranea a dim_pedido. |
| `numero_item` | INTEGER | Numero de linea dentro del pedido. |
| `id_cliente` | VARCHAR | Cliente del pedido. Clave foranea a dim_cliente. |
| `id_producto` | VARCHAR | Producto del item. Clave foranea a dim_producto. |
| `id_vendedor` | VARCHAR | Vendedor del item. Clave foranea a dim_vendedor. |
| `fecha_compra` | DATE | Fecha de compra del pedido, sin hora. Clave foranea a dim_fecha. |
| `precio` | DECIMAL(12,2) | Precio del item. Medida aditiva. |
| `flete` | DECIMAL(12,2) | Flete del item. Medida aditiva. |
| `total` | DECIMAL(12,2) | precio + flete del item. Medida aditiva. |

## 3. Decisiones de agregacion

- **Pagos**: `limpio.pagos` ya trae una fila por pedido (99.440 filas). Se vuelve a agregar con `GROUP BY id_pedido` como salvaguarda: `total_pagado = sum(total_pagado)`, `n_pagos = sum(n_pagos)` y `tipo_pago_principal = arg_max(tipo_pago_principal, n_pagos)` (el tipo del pago dominante). La union con pedidos es LEFT JOIN por `id_pedido` unico.
- **Pedido sin pago (1 caso)**: `n_pagos = 0`, `total_pagado = 0,00` y `tipo_pago_principal = 'sin_pago'`. Se elige 0 y no NULL para que la app pueda sumar y contar sin tratar nulos, y el valor `sin_pago` deja el caso visible en los agrupados. No hay otros pedidos con `n_pagos = 0`.
- **Resenas**: `limpio.resenas` ya trae una fila por pedido (98.673 filas). Se agrega con `max(calificacion)` por pedido; como el grano de origen es unico, el resultado es el valor de esa resena y no un promedio inventado.
- **Pedido sin resena (768 casos)**: `calificacion = NULL`. No se imputa 0 ni la media: un pedido sin resena no tiene calificacion, y poner 0 falsearia los promedios. Son exactamente 768 filas con NULL.
- **Dias de entrega**: `dias_entrega = date_diff('day', fecha_compra, fecha_entrega)`. Queda NULL cuando falta `fecha_entrega` (2.965 pedidos); no se imputa. La media real sobre los pedidos comparables es 12,50 dias.
- **entrega_tardia**: verdadero solo si existen `fecha_entrega` y `fecha_estimada` y la entrega es posterior a la estimada; con cualquier nulo queda falso. Hay 7.827 entregas tardias. La columna nunca es NULL.
- **fecha_inconsistente**: se copia tal cual de `limpio.pedidos` (`coalesce(..., FALSE)`); 189 pedidos marcados.
- **Categorias sin traduccion**: `dim_producto` conserva `categoria` en portugues y `categoria_ingles` con el valor resuelto en la capa limpia; no se inventan traducciones.
- **Cliente del hecho**: `id_cliente` y `fecha_compra` se traen con LEFT JOIN 1:1 desde `limpio.pedidos`, no desde `clientes`, para no arrastrar columnas ni cambiar filas. El `id_cliente` del pedido es el que enlaza con `dim_cliente`.

## 4. Criterio de `dia_semana`

`dim_fecha.dia_semana` usa la numeracion **ISO-8601**: **1 = lunes, 2 = martes, 3 = miercoles, 4 = jueves, 5 = viernes, 6 = sabado, 7 = domingo**. Se calcula con `isodow(fecha)` de DuckDB, que no depende de la configuracion regional del equipo. Se agrega `dia_semana_nombre` con el nombre en espanol y sin tildes (lunes, martes, miercoles, jueves, viernes, sabado, domingo) para que el tablero no tenga que traducir el numero.

## 5. Conteos por tabla

| Tabla | Filas |
| --- | --- |
| `estrella.dim_cliente` | 99.441 |
| `estrella.dim_producto` | 32.951 |
| `estrella.dim_vendedor` | 3.095 |
| `estrella.dim_fecha` | 774 |
| `estrella.dim_pedido` | 99.441 |
| `estrella.hechos_ventas` | 112.650 |

`dim_fecha` cubre del 2016-09-04 al 2018-10-17 (774 dias, sin huecos).

## 6. Conciliacion contra `limpio`

| Concepto | estrella | limpio | Diferencia |
| --- | --- | --- | --- |
| Filas de hechos | 112.650 | 112.650 | 0 |
| Suma de `precio` | 13.591.643,70 | 13.591.643,70 | 0,00 |
| Suma de `flete` | 2.256.599,44 | 2.256.599,44 | 0,00 |
| Suma de `total` (precio + flete) | 15.848.243,14 | 15.848.243,14 | 0,00 |
| Filas de `dim_pedido` | 99.441 | 99.441 | 0 |
| Filas de `dim_cliente` | 99.441 | 99.441 | 0 |
| Filas de `dim_producto` | 32.951 | 32.951 | 0 |
| Filas de `dim_vendedor` | 3.095 | 3.095 | 0 |

No hay filas borradas ni agregadas: `hechos_ventas` conserva las 112.650 filas de `limpio.items_pedido` y las sumas de `precio` y `flete` coinciden al centavo.

## 7. Comprobaciones de la ejecucion

| Comprobacion | Resultado |
| --- | --- |
| Filas de hechos_ventas = filas de limpio.items_pedido | OK |
| Suma de precio igual a limpio.items_pedido | OK |
| Suma de flete igual a limpio.items_pedido | OK |
| total = precio + flete en cada fila | OK |
| dim_pedido = filas de limpio.pedidos | OK |
| Sin claves repetidas en dim_cliente | OK |
| Sin claves repetidas en dim_producto | OK |
| Sin claves repetidas en dim_vendedor | OK |
| Sin claves repetidas en dim_fecha | OK |
| Sin claves repetidas en dim_pedido | OK |
| Sin huerfanos de cliente en hechos_ventas | OK |
| Sin huerfanos de producto en hechos_ventas | OK |
| Sin huerfanos de vendedor en hechos_ventas | OK |
| Sin huerfanos de fecha en hechos_ventas | OK |
| Sin huerfanos de pedido en hechos_ventas | OK |
| Sin claves nulas en hechos_ventas | OK |
| dim_fecha sin huecos (un dia por fecha) | OK |
| dim_cliente = una fila por id_cliente de limpio | OK |
| dim_producto = una fila por id_producto de limpio | OK |
| dim_vendedor = una fila por id_vendedor de limpio | OK |

Huerfanos en `hechos_ventas` (claves sin fila en su dimension):

| Dimension | Filas huerfanas |
| --- | --- |
| cliente | 0 |
| producto | 0 |
| vendedor | 0 |
| fecha | 0 |
| pedido | 0 |

## 8. Detalle de `dim_pedido`

- Pedidos con `n_pagos = 0`: 1. Pedidos con `calificacion` NULL: 768. Pedidos con `dias_entrega` NULL: 2.965.

| estado | pedidos |
| --- | --- |
| delivered | 96.478 |
| shipped | 1.107 |
| canceled | 625 |
| unavailable | 609 |
| invoiced | 314 |
| processing | 301 |
| created | 5 |
| approved | 2 |

| tipo_pago_principal | pedidos |
| --- | --- |
| credit_card | 74.975 |
| boleto | 19.784 |
| voucher | 3.151 |
| debit_card | 1.527 |
| not_defined | 3 |
| sin_pago | 1 |

## 9. Re-ejecucion

El script usa `CREATE SCHEMA IF NOT EXISTS` y `CREATE OR REPLACE TABLE`, ademas de reescribir este informe. Cada ejecucion deja exactamente las mismas filas y sumas, porque todas las tablas se reconstruyen desde `limpio`, que no se modifica.
