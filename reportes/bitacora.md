# Bitácora de limpieza — Olist

- **Fecha:** 2026-12-02
- **Autor:** limpiador del proyecto (Entrega 2 de 7)
- **Script:** `pipeline/02_limpiar.py` (re-ejecutable, `CREATE OR REPLACE`)
- **Base de datos:** `olist.duckdb`, esquema `limpio`
- **Entrada:** solo el esquema `crudo` (los CSV de `Insumos/` no se leen ni se tocan)

Este informe se reescribe en cada ejecución del script con las cifras reales calculadas contra la base. Todas las cantidades son conteos de `olist.duckdb`, no estimaciones.

## 0. Alcance

Se aplicaron **exactamente las 7 decisiones de limpieza aprobadas por el usuario**. No se tomó ninguna decisión adicional sobre los problemas abiertos del inventario: quedan listados como pendientes en la sección 9, sin corregir.

- **No se borró ninguna fila de pedidos ni de items_pedido.** `limpio.pedidos` conserva 99.441 filas y `limpio.items_pedido` conserva 112.650 filas, las mismas de `crudo`.
- Solo se reducen filas en `resenas` (99.224 → 98.673) y en `pagos` (103.886 → 99.440), y esa reducción es el resultado de las decisiones 4 y 5 (una fila por pedido), cuantificada abajo.
- El esquema `crudo` no se modificó: sus 8 tablas tienen los mismos conteos antes y después de la limpieza.

### 0.1 Tablas de `limpio` y su origen

| Tabla en limpio | Origen (solo crudo) | Filas | Columnas |
| --- | --- | --- | --- |
| `pedidos` | `crudo.pedidos` | 99.441 | 9 |
| `items_pedido` | `crudo.items` | 112.650 | 7 |
| `pagos` | `crudo.pagos` | 99.440 | 4 |
| `resenas` | `crudo.resenas` | 98.673 | 3 |
| `clientes` | `crudo.clientes` | 99.441 | 5 |
| `productos` | `crudo.productos (left join crudo.traduccion)` | 32.951 | 10 |
| `vendedores` | `crudo.vendedores` | 3.095 | 4 |
| `categorias` | `crudo.traduccion` | 71 | 2 |

`limpio.categorias` se mantiene como tabla de traducción limpia (8 tablas, como pide el plan §0.1). En `crudo` esa tabla se llama `traduccion`; aquí toma el nombre en español.

### 0.2 Diccionario de renombrado (decisión 1)

Cada columna de `limpio` con su origen en `crudo` y su tipo final. Las filas marcadas como `(nueva)` no existen en el origen.

| Tabla | Columna crudo | Columna limpio | Tipo |
| --- | --- | --- | --- |
| `pedidos` | `order_id` | `id_pedido` | `VARCHAR` |
| `pedidos` | `customer_id` | `id_cliente` | `VARCHAR` |
| `pedidos` | `order_status` | `estado` | `VARCHAR` |
| `pedidos` | `order_purchase_timestamp` | `fecha_compra` | `TIMESTAMP` |
| `pedidos` | `order_approved_at` | `fecha_aprobacion` | `TIMESTAMP` |
| `pedidos` | `order_delivered_carrier_date` | `fecha_despacho` | `TIMESTAMP` |
| `pedidos` | `order_delivered_customer_date` | `fecha_entrega` | `TIMESTAMP` |
| `pedidos` | `order_estimated_delivery_date` | `fecha_estimada` | `TIMESTAMP` |
| `pedidos` | `(nueva)` | `fecha_inconsistente` | `BOOLEAN` |
| `items_pedido` | `order_id` | `id_pedido` | `VARCHAR` |
| `items_pedido` | `order_item_id` | `numero_item` | `INTEGER` |
| `items_pedido` | `product_id` | `id_producto` | `VARCHAR` |
| `items_pedido` | `seller_id` | `id_vendedor` | `VARCHAR` |
| `items_pedido` | `shipping_limit_date` | `fecha_limite_envio` | `TIMESTAMP` |
| `items_pedido` | `price` | `precio` | `DECIMAL(12,2)` |
| `items_pedido` | `freight_value` | `flete` | `DECIMAL(12,2)` |
| `pagos` | `order_id` | `id_pedido` | `VARCHAR` |
| `pagos` | `payment_value (suma)` | `total_pagado` | `DECIMAL(12,2)` |
| `pagos` | `payment_sequential (conteo)` | `n_pagos` | `INTEGER` |
| `pagos` | `payment_type (el del mayor valor)` | `tipo_pago_principal` | `VARCHAR` |
| `resenas` | `order_id` | `id_pedido` | `VARCHAR` |
| `resenas` | `review_score` | `calificacion` | `INTEGER` |
| `resenas` | `review_answer_timestamp` | `fecha_respuesta` | `TIMESTAMP` |
| `clientes` | `customer_id` | `id_cliente` | `VARCHAR` |
| `clientes` | `customer_unique_id` | `id_cliente_unico` | `VARCHAR` |
| `clientes` | `customer_zip_code_prefix` | `prefijo_codigo_postal` | `VARCHAR` |
| `clientes` | `customer_city` | `ciudad` | `VARCHAR` |
| `clientes` | `customer_state` | `estado` | `VARCHAR` |
| `productos` | `product_id` | `id_producto` | `VARCHAR` |
| `productos` | `product_category_name` | `categoria` | `VARCHAR` |
| `productos` | `(nueva)` | `categoria_ingles` | `VARCHAR` |
| `productos` | `product_name_lenght` | `longitud_nombre` | `INTEGER` |
| `productos` | `product_description_lenght` | `longitud_descripcion` | `INTEGER` |
| `productos` | `product_photos_qty` | `cantidad_fotos` | `INTEGER` |
| `productos` | `product_weight_g` | `peso_g` | `INTEGER` |
| `productos` | `product_length_cm` | `largo_cm` | `INTEGER` |
| `productos` | `product_height_cm` | `alto_cm` | `INTEGER` |
| `productos` | `product_width_cm` | `ancho_cm` | `INTEGER` |
| `vendedores` | `seller_id` | `id_vendedor` | `VARCHAR` |
| `vendedores` | `seller_zip_code_prefix` | `prefijo_codigo_postal` | `VARCHAR` |
| `vendedores` | `seller_city` | `ciudad` | `VARCHAR` |
| `vendedores` | `seller_state` | `estado` | `VARCHAR` |
| `categorias` | `product_category_name` | `categoria` | `VARCHAR` |
| `categorias` | `product_category_name_english` | `categoria_ingles` | `VARCHAR` |

## Decisión 1 — Nombres de columna en español

**Qué se hizo:** se renombró cada columna de las 8 tablas, en minúscula y sin tildes. `order_id` → `id_pedido`, `customer_id` → `id_cliente`, `product_id` → `id_producto`, `seller_id` → `id_vendedor`, `price` → `precio`, `freight_value` → `flete`, `order_status` → `estado`. Las columnas restantes recibieron un nombre español coherente, una por una, en el diccionario de la sección 0.2.

**Por qué:** regla del proyecto (`AGENTS.md`): los nombres de `limpio` van en español, minúscula y sin tildes. Además el plan (§3.1) lo exige como criterio de aceptación.

**Filas afectadas:** el cambio de nombre no altera filas; afecta a todas las filas de cada tabla, que se listan a continuación junto con las columnas renombradas.

| Tabla | Columnas renombradas | Columnas totales | Filas |
| --- | --- | --- | --- |
| `pedidos` | 8 | 9 | 99.441 |
| `items_pedido` | 7 | 7 | 112.650 |
| `pagos` | 4 | 4 | 99.440 |
| `resenas` | 3 | 3 | 98.673 |
| `clientes` | 5 | 5 | 99.441 |
| `productos` | 9 | 10 | 32.951 |
| `vendedores` | 4 | 4 | 3.095 |
| `categorias` | 2 | 2 | 71 |

**Nombres elegidos para las columnas no listadas en la decisión:** `order_purchase_timestamp` → `fecha_compra`, `order_approved_at` → `fecha_aprobacion`, `order_delivered_carrier_date` → `fecha_despacho`, `order_delivered_customer_date` → `fecha_entrega`, `order_estimated_delivery_date` → `fecha_estimada` (estos cinco los fijó el usuario); `order_item_id` → `numero_item`, `shipping_limit_date` → `fecha_limite_envio`, `customer_unique_id` → `id_cliente_unico`, `customer_zip_code_prefix` / `seller_zip_code_prefix` → `prefijo_codigo_postal`, `customer_city` / `seller_city` → `ciudad`, `customer_state` / `seller_state` → `estado`, `product_category_name` → `categoria`, `product_category_name_english` → `categoria_ingles`, `product_name_lenght` → `longitud_nombre`, `product_description_lenght` → `longitud_descripcion`, `product_photos_qty` → `cantidad_fotos`, `product_weight_g` → `peso_g`, `product_length_cm` → `largo_cm`, `product_height_cm` → `alto_cm`, `product_width_cm` → `ancho_cm`, `review_score` → `calificacion`, `review_answer_timestamp` → `fecha_respuesta`, `payment_value` (suma) → `total_pagado`, `payment_type` (del pago mayor) → `tipo_pago_principal`. Los errores del origen `product_name_lenght` y `product_description_lenght` desaparecen al renombrar (se documentan aquí para no perder la traza).

## Decisión 2 — Tipos de dato

**Qué se hizo:** las fechas pasaron de texto a `TIMESTAMP`; `precio`, `flete` y `total_pagado` a `DECIMAL(12,2)`; `calificacion` y `numero_item` (y `n_pagos`) a `INTEGER`. Antes de castear se aplicó `NULLIF(columna, '')`, de modo que la cadena vacía del origen se vuelve `NULL` y ningún `CAST` falla. Las medidas de producto (`longitud_nombre`, `longitud_descripcion`, `cantidad_fotos`, `peso_g`, `largo_cm`, `alto_cm`, `ancho_cm`) también pasaron a `INTEGER` porque el plan (§2, tarea 4) pide convertir las dimensiones a numérico.

**Por qué:** un tablero no puede sumar ni comparar fechas e importes guardados como texto; el plan exige que fechas e importes queden con tipo real y que los vacíos se distingan de un texto vacío.

**Filas afectadas:** todas las filas de las tablas listadas (la conversión de tipo es estructural). El script comprueba, columna por columna, que la cantidad de valores no nulos en `limpio` coincide con la cantidad de valores no vacíos en `crudo`: **0 valores perdidos**, ninguna cadena no numérica.

**Fechas convertidas (valores no nulos):**

| Columna | Valores convertidos |
| --- | --- |
| `pedidos.fecha_compra` | 99.441 |
| `pedidos.fecha_aprobacion` | 99.281 |
| `pedidos.fecha_despacho` | 97.658 |
| `pedidos.fecha_entrega` | 96.476 |
| `pedidos.fecha_estimada` | 99.441 |
| `items_pedido.fecha_limite_envio` | 112.650 |
| `resenas.fecha_respuesta` | 98.673 |

**Nulos resultantes en las fechas de pedidos** (vacíos del origen que ahora son `NULL` reales):

| Columna | Nulos |
| --- | --- |
| `fecha_compra` | 0 |
| `fecha_aprobacion` | 160 |
| `fecha_despacho` | 1.783 |
| `fecha_entrega` | 2.965 |
| `fecha_estimada` | 0 |

**Importes y enteros convertidos:**

| Columna | Valores convertidos |
| --- | --- |
| `items_pedido.precio` | 112.650 |
| `items_pedido.flete` | 112.650 |
| `pagos.total_pagado` | 99.440 |
| `items_pedido.numero_item` | 112.650 |
| `resenas.calificacion` | 98.673 |
| `pagos.n_pagos` | 99.440 |

- `productos`: 32.341 filas con las medidas numéricas convertidas; las restantes son productos sin medidas, que quedan en `NULL`.

**Ejemplos reales ya convertidos** (tomados de esta ejecución):

```text
pedidos          ('00d2559e61b9a0744a0552c35c5ecccb', datetime.datetime(2018, 6, 11, 12, 24, 48), datetime.datetime(2018, 6, 11, 12, 5), datetime.datetime(2018, 6, 18, 16, 51, 52), True)
pedidos          ('0150004d4d8eb63f9948de164da34e34', datetime.datetime(2018, 5, 15, 15, 13, 6), datetime.datetime(2018, 5, 15, 14, 58), datetime.datetime(2018, 5, 23, 18, 13, 16), True)
items_pedido     ('00010242fe8c5a6d1ba2dd792cb16214', 1, Decimal('58.90'), Decimal('13.29'), datetime.datetime(2017, 9, 19, 9, 45, 35))
items_pedido     ('00018f77f2f0320c557190d7a144bdd3', 1, Decimal('239.90'), Decimal('19.93'), datetime.datetime(2017, 5, 3, 11, 5, 13))
pagos            ('00010242fe8c5a6d1ba2dd792cb16214', Decimal('72.19'), 1, 'credit_card')
pagos            ('00018f77f2f0320c557190d7a144bdd3', Decimal('259.83'), 1, 'credit_card')
resenas          ('00010242fe8c5a6d1ba2dd792cb16214', 5, datetime.datetime(2017, 9, 22, 10, 57, 3))
resenas          ('00018f77f2f0320c557190d7a144bdd3', 4, datetime.datetime(2017, 5, 15, 11, 34, 13))
productos        ('a41e356c76fab66334f36de622ecbd3a', 'sin_categoria', 'sin_categoria', None, None, None, 650, 17, 14, 12)
productos        ('0105b5323d24fc655f73052694dbbb3a', 'pc_gamer', 'pc_gamer', 59, 621, 4, 2839, 19, 16, 18)
clientes         ('06b8999e2fba1a1fbc88172c00ba8bc7', '861eff4711a542e4b93843c6dd7febb0', '14409', 'franca', 'SP')
vendedores       ('c3aad7dc65449ae90a5e9c3c6c1e78e0', '15350', 'auriflama', 'SP')
```

## Decisión 3 — Categoría de producto y traducción

**Qué se hizo:** en `limpio.productos`, los productos con `product_category_name` vacío quedaron con `categoria = 'sin_categoria'`. Se agregó `categoria_ingles` con la traducción de `crudo.traduccion`; si la categoría no tiene traducción se conserva el nombre original. Los productos sin categoría usan `categoria_ingles = 'sin_categoria'` para no dejar un texto vacío ni inventar una traducción.

**Por qué:** decisión 3 del usuario. Evita `NULL` silenciosos en la dimensión de producto y hace visible cuánto no tiene traducción, sin traducir a mano.

**Filas afectadas:**

| Tabla | Columna | Qué pasó |
| --- | --- | --- |
| `productos` | `categoria` | 610 productos sin categoría reescritos como `sin_categoria` |
| `productos` | `categoria_ingles` | 13 productos de categorías sin traducción conservan el nombre original |
| `productos` | `categoria_ingles` | 610 productos sin categoría quedan con `categoria_ingles = 'sin_categoria'` |
| `categorias` | nueva tabla | 71 filas de traducción copiadas de `crudo.traduccion` |

Categorías sin traducción (conservan el nombre original en `categoria_ingles`):

- `pc_gamer`: 3 productos
- `portateis_cozinha_e_preparadores_de_alimentos`: 10 productos

Total de productos con categoría válida: 32.341; con `sin_categoria`: 610. La suma da los 32.951 productos.

## Decisión 4 — Una sola reseña por pedido

**Qué se hizo:** `limpio.resenas` tiene exactamente una fila por pedido. Cuando un pedido tenía varias reseñas se conservó la de `review_answer_timestamp` más reciente (empate: se desempata por `review_id` ascendente, para que el resultado sea determinista). Columnas: `id_pedido`, `calificacion`, `fecha_respuesta`. Las demás columnas del origen (`review_id`, `review_comment_title`, `review_comment_message`, `review_creation_date`) no se conservan, porque la decisión 4 fija esas tres columnas.

**Por qué:** decisión 4 del usuario: la reseña se usa como atributo del pedido y la tabla de pedidos no debe multiplicarse al unirla.

**Filas afectadas:**

| Tabla | Concepto | Filas |
| --- | --- | --- |
| `resenas` | filas de entrada (crudo) | 99.224 |
| `resenas` | filas de salida (limpio) | 98.673 |
| `resenas` | filas eliminadas por agregación | 551 |
| `resenas` | pedidos con más de una reseña | 547 |
| `resenas` | pedidos con empate exacto en fecha de respuesta | 0 |
| `resenas` | pedidos que quedan sin reseña (no se inventan) | 768 |

Comprobación: 99.224 reseñas de origen − 551 filas descartadas = 98.673 filas en `limpio.resenas`, que son 98.673 pedidos distintos. Los 768 pedidos sin reseña siguen sin fila: no se creó un miembro inventado.

## Decisión 5 — Un solo pago por pedido

**Qué se hizo:** `limpio.pagos` tiene una fila por pedido con `total_pagado` (suma de `payment_value`), `n_pagos` (cantidad de pagos del pedido) y `tipo_pago_principal` (el `payment_type` del pago de mayor valor). Desempate cuando dos pagos empatan en el valor máximo: se toma el de `payment_sequential` menor, para que la ejecución sea reproducible.

**Por qué:** decisión 5 del usuario. Agregar antes de unir evita que el pedido multiplique filas en el modelo estrella (plan §4, tarea 5).

**Filas afectadas:**

| Tabla | Concepto | Filas |
| --- | --- | --- |
| `pagos` | filas de entrada (crudo) | 103.886 |
| `pagos` | filas de salida (limpio) | 99.440 |
| `pagos` | pagos absorbidos en la suma por pedido | 4.446 |
| `pagos` | pedidos con más de un pago | 2.961 |
| `pagos` | máximo de pagos en un solo pedido | 29 |
| `pagos` | empates de valor máximo resueltos por secuencia | 372 |
| `pagos` | pedidos sin ningún pago (no se crean) | 1 |

Comprobación: 103.886 pagos − 4.446 absorbidos = 99.440 filas, que coinciden con los 99.440 pedidos distintos con pago.

## Decisión 6 — Ciudad y estado de clientes y vendedores

**Qué se hizo:** en `limpio.clientes` y `limpio.vendedores` la ciudad queda en minúscula, sin espacios al inicio ni al final y con los espacios internos repetidos reducidos a uno; el estado queda en mayúscula. En vendedores, si la ciudad traía barra (`/`), coma (`,`) o barra invertida (`\`), se conservó solo el texto anterior al primer signo. En clientes se conserva además `customer_unique_id` como `id_cliente_unico`.

**Por qué:** decisión 6 del usuario. Las ciudades de vendedores venían con la provincia pegada (`auriflama/sp`, `novo hamburgo, rio grande do sul, brasil`) y los agrupamientos por ciudad se rompen sin normalizar.

**Filas afectadas:**

| Tabla | Columna | Resultado |
| --- | --- | --- |
| `clientes` | `ciudad` | 0 filas cambiaron de valor (todas ya estaban en minúscula y sin espacios) |
| `clientes` | `estado` | 0 filas cambiaron de valor (todas ya estaban en mayúscula) |
| `vendedores` | `ciudad` (corte en signo) | 18 filas cortadas antes de barra, coma o barra invertida |
| `vendedores` | `ciudad` (espacios internos) | 3 filas con espacio doble reducidas a uno |
| `vendedores` | `ciudad` (total distinto del origen) | 21 filas con ciudad final distinta de la original |
| `vendedores` | `estado` | 0 filas cambiaron de valor (todas ya estaban en mayúscula) |

Ninguna ciudad quedó vacía después del corte (se comprobó: 0 filas). El texto anterior al signo se recortó después, por eso `carapicuiba / sao paulo` queda como `carapicuiba` y no como `carapicuiba ` (con espacio).

## Decisión 7 — Marca de fechas inconsistentes en pedidos

**Qué se hizo:** se agregó `limpio.pedidos.fecha_inconsistente` (`BOOLEAN`). Vale `TRUE` solo si se cumple alguna de estas dos condiciones y ambas fechas comparadas existen: la fecha de despacho es anterior a la compra, o la fecha de entrega es anterior al despacho. Si alguna fecha es `NULL`, la comparación vale `FALSE`. Los pedidos se marcan, no se borran.

**Por qué:** decisión 7 del usuario. Deja el defecto visible y cuantificado para que el validador y el tablero lo traten sin perder las 99.441 filas.

**Filas afectadas:**

| Tabla | Concepto | Filas |
| --- | --- | --- |
| `pedidos` | `fecha_inconsistente` en `TRUE` | 189 |
| `pedidos` | despacho anterior a la compra | 166 |
| `pedidos` | entrega anterior al despacho | 23 |
| `pedidos` | pedidos con las dos condiciones a la vez | 0 (no hay solapamiento) |
| `pedidos` | `fecha_inconsistente` en `FALSE` | 99.252 |
| `pedidos` | filas borradas por esta decisión | 0 |

Suma de control: 166 + 23 = 189 pedidos marcados de 99.441 (0,19 %).

**Problemas de fecha que la decisión 7 NO cubre** (quedan pendientes, sección 9): 1 pedido con entrega pero sin fecha de despacho (no se puede comparar, queda `FALSE`) y 1.359 pedidos con despacho anterior a la aprobación (la regla del usuario no compara esas dos fechas).

## 8. Resumen de filas antes (crudo) y después (limpio)

| Tabla limpio | Tabla crudo | Filas antes | Filas después | Diferencia | Motivo |
| --- | --- | --- | --- | --- | --- |
| `limpio.pedidos` | `crudo.pedidos` | 99.441 | 99.441 | 0 | sin cambio de filas |
| `limpio.items_pedido` | `crudo.items` | 112.650 | 112.650 | 0 | sin cambio de filas |
| `limpio.pagos` | `crudo.pagos` | 103.886 | 99.440 | −4.446 | decisión 5: un pago por pedido |
| `limpio.resenas` | `crudo.resenas` | 99.224 | 98.673 | −551 | decisión 4: una fila por pedido |
| `limpio.clientes` | `crudo.clientes` | 99.441 | 99.441 | 0 | sin cambio de filas |
| `limpio.productos` | `crudo.productos` | 32.951 | 32.951 | 0 | sin cambio de filas |
| `limpio.vendedores` | `crudo.vendedores` | 3.095 | 3.095 | 0 | sin cambio de filas |
| `limpio.categorias` | `crudo.traduccion` | 71 | 71 | 0 | sin cambio de filas |

Total: **550.759** filas en `crudo` y **545.762** filas en `limpio`. Toda la diferencia sale de `resenas` (551) y `pagos` (4.446), y es la agregación a nivel de pedido que piden las decisiones 4 y 5.

Ninguna tabla de `limpio` ganó o perdió filas por otra causa: no se filtró, no se deduplicaron pedidos ni ítems y no se excluyeron estados de pedido.

### 8.1 Cifras de control

Comparación de sumas entre `crudo` (texto casteado solo para la comprobación) y `limpio` (decimales ya convertidos):

| Medida | Crudo | Limpio | Estado |
| --- | --- | --- | --- |
| `precio` | 13.591.643,70 | 13.591.643,70 | cuadra |
| `flete` | 2.256.599,44 | 2.256.599,44 | cuadra |
| `total_pagado` vs `payment_value` | 16.008.872,12 | 16.008.872,12 | cuadra |

Las sumas de importes cuadran al centavo, así que la conversión de tipos no perdió ni redondeó valores.

## 9. Pendientes (no corregidos, sin decisión del usuario)

Ninguno se tocó. Se listan para que el validador y el modelador sepan que existen y para que el usuario decida antes de modelar.

1. **775 pedidos sin ítems**: siguen en `limpio.pedidos` (sin fila en `items_pedido`). No se excluyeron; el modelador debe decidir si aparecen solo en la dimensión de pedido.
2. **1 pedido sin pago** (`bfbd0f9bdef84302105ad712db648a6c`): no tiene fila en `limpio.pagos`, así que su `total_pagado` será nulo al modelar. No se le puso 0.
3. **9 pagos con valor menor o igual a cero**: se conservan y entran en `total_pagado` (suman 0 o restan). No se excluyeron.
4. **768 pedidos sin reseña**: no tienen fila en `limpio.resenas`; no se creó miembro desconocido.
5. **1 pedido con entrega y sin despacho**: `fecha_inconsistente = FALSE` porque falta la fecha de comparación; no se corrigió.
6. **1.359 pedidos con despacho anterior a la aprobación**: la decisión 7 solo compara despacho/compra y entrega/despacho, así que no los marca. La regla de fechas del plan §3.1 chocaría con ellos.
7. **2 productos sin peso ni medidas** (`product_weight_g` vacío): quedan con `NULL` en `peso_g`, `largo_cm`, `alto_cm` y `ancho_cm`. No se imputaron.
8. **1 ciudad de vendedor que es solo un número** (`4482255`): la decisión 6 corta en barra, coma o barra invertida, no en dígitos; quedó tal cual.
9. **Cadenas vacías en columnas de texto**: solo se convirtieron a `NULL` las de fechas y las numéricas (para poder castear). En las demás columnas de texto el vacío de origen se resolvió según la decisión aplicada (categoría → `sin_categoria`); fuera de eso no se aplicó la conversión general del inventario §5 punto 12.
10. **2.965 pedidos sin fecha de entrega** (y 1.783 sin fecha de despacho, 160 sin aprobación): quedan en `NULL`, sin excluir ni imputar.
11. **Contradicción con el plan §3.1**: el plan espera `resenas` con 99.224 filas y `pagos` único por pedido más secuencia. Las decisiones 4 y 5 del usuario cambian ese grano a una fila por pedido (98.673 y 99.440). Manda la orden de trabajo; el validador debe contrastar contra esta bitácora, no contra esa regla del plan.

## 10. Reproducibilidad y comprobaciones

```text
uv run pipeline/02_limpiar.py
```

- El script se ejecutó **dos veces seguidas**; las dos con código de salida **0**, los mismos conteos y las mismas sumas de control.
- Usa `CREATE SCHEMA IF NOT EXISTS limpio` y `CREATE OR REPLACE TABLE`, así que reemplaza las 8 tablas sin tocar `crudo` ni `estrella`.
- Antes de limpiar verifica que `crudo` tenga las 8 tablas y los conteos del inventario; si no, se detiene sin escribir.
- Después de limpiar comprueba: nombres y tipos de columna contra el contrato, conteos de `crudo` sin cambios, sumas de importes al centavo, valores perdidos por los `CAST` y `fecha_inconsistente` sin nulos.

**Comprobaciones:** todas aprobadas en esta ejecución.

