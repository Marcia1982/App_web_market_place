# Inventario de la capa cruda — Olist

- **Fecha:** 2026-12-02
- **Autor:** perfilador del proyecto (Entrega 1 de 7)
- **Base de datos:** `olist.duckdb` (raíz del proyecto), esquemas `crudo`, `limpio` y `estrella`
- **Script que la genera:** `pipeline/01_perfilar.py`
- **Origen:** los 8 CSV de `Insumos/`, leídos con un parser CSV real (`pandas.read_csv`,
  `dtype=str`, `keep_default_na=False`), sin recortar, sin deduplicar y sin corregir nada.

Todas las cifras de este informe se calcularon consultando `olist.duckdb` después de la
carga, no se tomaron de memoria ni de documentación previa.

### Nota sobre los nombres de las tablas

Esta entrega se ejecutó con los nombres de tabla indicados en la orden de trabajo:
`pedidos`, `items`, `pagos`, `resenas`, `clientes`, `productos`, `vendedores` y
`traduccion`. El plan de trabajo (§0.1) proponía `items_pedido` y `categorias` para dos de
ellas. La diferencia queda avisada aquí, como pide el plan:

| Tabla en `crudo` (esta entrega) | Nombre propuesto en el plan | Archivo de origen |
| --- | --- | --- |
| `items` | `items_pedido` | `olist_order_items_dataset.csv` |
| `traduccion` | `categorias` | `product_category_name_translation.csv` |

El limpiador debe leer `crudo.items` y `crudo.traduccion`, y puede usar los nombres en
español `limpio.items_pedido` y `limpio.categorias` sin ambigüedad.

---

## 1. Contenido cargado

### 1.1 Tablas, filas y columnas

| Tabla | Archivo de origen | Filas | Columnas |
| --- | --- | ---: | ---: |
| `pedidos` | `olist_orders_dataset.csv` | 99.441 | 8 |
| `items` | `olist_order_items_dataset.csv` | 112.650 | 7 |
| `pagos` | `olist_order_payments_dataset.csv` | 103.886 | 5 |
| `resenas` | `olist_order_reviews_dataset.csv` | 99.224 | 7 |
| `clientes` | `olist_customers_dataset.csv` | 99.441 | 5 |
| `productos` | `olist_products_dataset.csv` | 32.951 | 9 |
| `vendedores` | `olist_sellers_dataset.csv` | 3.095 | 4 |
| `traduccion` | `product_category_name_translation.csv` | 71 | 2 |
| **Total** | 8 archivos | **550.759** | **47** |

Las 8 tablas existen en `crudo`. `limpio` y `estrella` existen como esquemas vacíos
(0 tablas), listos para las etapas siguientes.

### 1.2 Cómo se cargó (y qué significa "tal como llega")

- **Todas las columnas son `VARCHAR`**: 47 de 47 columnas verificadas en
  `information_schema.columns`. Ninguna columna quedó numérica, booleana ni de fecha.
- **Nombres originales conservados**, incluidos los errores del origen
  `product_name_lenght` y `product_description_lenght`.
- **Campos vacíos conservados como cadena vacía `''`**, no como `NULL`. Por eso las
  tablas crudas no tienen `NULL` reales: los nulos del archivo se ven como `''`. Esto no
  corrige nada; solo deja explícita la representación que eligió la carga.
- **Sin deduplicar y sin recortar espacios.** Los espacios sobrantes en ciudades, por
  ejemplo, siguen ahí.
- **Comillas y saltos de línea respetados**: 3.852 reseñas tienen un salto de línea dentro
  de `review_comment_message` y se cargaron completas. El archivo
  `olist_order_reviews_dataset.csv` tiene 104.720 saltos de línea físicos, pero solo
  99.224 filas reales (5.495 saltos quedan dentro de campos entre comillas). Por eso
  ninguna cifra de este informe se obtuvo contando líneas.
- `Insumos/` no se modificó: el script solo lo lee.

---

## 2. Calidad por tabla

Se listan únicamente las columnas con algún campo vacío (`''`). Las columnas no
mencionadas tienen 0 vacíos.

### `pedidos` — 99.441 filas, 8 columnas

| Columna | Vacíos |
| --- | ---: |
| `order_approved_at` | 160 |
| `order_delivered_carrier_date` | 1.783 |
| `order_delivered_customer_date` | 2.965 |

`order_id` es único: 99.441 valores para 99.441 filas. `customer_id` es único también
(1 fila por pedido). Ningún pedido quedó sin cliente (0 huérfanos).

### `items` — 112.650 filas, 7 columnas

Sin campos vacíos en ninguna columna. La combinación `(order_id, order_item_id)` es única:
112.650 combinaciones para 112.650 filas. No hay ítems huérfanos: 0 con `order_id`
inexistente, 0 con `product_id` inexistente, 0 con `seller_id` inexistente.

Importes (convertidos solo para describir, la columna sigue siendo texto):

- Suma de `price`: **13.591.643,70**
- Suma de `freight_value`: **2.256.599,44**
- `price` mínimo 0,85 y máximo 6.735,00; 0 valores no numéricos y 0 valores ≤ 0.

### `pagos` — 103.886 filas, 5 columnas

Sin campos vacíos. `(order_id, payment_sequential)` es única: 103.886 combinaciones para
103.886 filas. 0 pagos huérfanos.

- Suma de `payment_value`: **16.008.872,12**
- 9 pagos con `payment_value` ≤ 0.
- Tipos de pago: `credit_card` 76.795, `boleto` 19.784, `voucher` 5.775,
  `debit_card` 1.529, `not_defined` 3.

### `resenas` — 99.224 filas, 7 columnas

| Columna | Vacíos |
| --- | ---: |
| `review_comment_title` | 87.656 |
| `review_comment_message` | 58.247 |

`review_score` solo toma valores 1 a 5 (0 fuera de rango). 56.518 reseñas no tienen ni
título ni mensaje. Ninguna reseña quedó sin pedido (0 huérfanas).

### `clientes` — 99.441 filas, 5 columnas

Sin campos vacíos. `customer_id` es único: 99.441 valores para 99.441 filas. 4.119
ciudades distintas; 1 de ellas contiene barra, coma o dígitos. 0 clientes sin pedido.

### `productos` — 32.951 filas, 9 columnas

| Columna | Vacíos |
| --- | ---: |
| `product_category_name` | 610 |
| `product_name_lenght` | 610 |
| `product_description_lenght` | 610 |
| `product_photos_qty` | 610 |
| `product_weight_g` | 2 |
| `product_length_cm` | 2 |
| `product_height_cm` | 2 |
| `product_width_cm` | 2 |

`product_id` es único: 32.951 valores para 32.951 filas. Las 610 filas coinciden: son los
mismos productos que no tienen categoría, nombre, descripción ni cantidad de fotos. A
ellos se suman 2 productos sin peso ni medidas, uno de los cuales ya estaba entre los 610;
el total de productos con algún campo vacío es **611**.

### `vendedores` — 3.095 filas, 4 columnas

Sin campos vacíos. `seller_id` es único: 3.095 valores para 3.095 filas.

### `traduccion` — 71 filas, 2 columnas

Sin campos vacíos. `product_category_name` es único: 71 valores para 71 filas. Las 71
categorías traducidas tienen al menos un producto en `productos`.

---

## 3. Hallazgos

Cada cifra se puede repetir con una consulta de conteo sobre `crudo`.

### 3.1 Productos sin categoría

- **610 productos** de 32.951 (1,85 %) tienen `product_category_name` vacío.
- Son los mismos 610 que tampoco tienen `product_name_lenght`,
  `product_description_lenght` ni `product_photos_qty`.
- **2 productos** no tienen peso, largo, alto ni ancho; uno de ellos también está entre
  los 610 sin categoría. Productos con algún campo vacío: **611**.
- `productos` tiene **73 categorías distintas** (sin contar el vacío).

### 3.2 `review_id` repetidos y pedidos con más de una reseña

- `resenas` tiene **99.224 filas** y **98.410 `review_id` distintos**: hay **814 filas
  excedentes** por identificador repetido.
- **789 `review_id` aparecen más de una vez**: 764 dos veces y 25 tres veces (máximo 3).
- **No son filas idénticas**: las 99.224 filas son distintas entre sí (99224 filas
  distintas al comparar las 7 columnas). Un mismo `review_id` puede venir con distinto
  `order_id`, distinto puntaje o distinto comentario; no es un duplicado exacto, es un
  identificador reutilizado.
- **547 pedidos tienen más de una reseña**: 543 con 2 y 4 con 3 (máximo 3).
- **768 pedidos no tienen ninguna reseña**.
- Total de pedidos con al menos una reseña: 98.673.

### 3.3 Pedidos sin ítems

- **775 pedidos** de 99.441 (0,78 %) no tienen ninguna fila en `items`.
  Equivale a 98.666 pedidos distintos en `items` frente a 99.441 en `pedidos`.
- Estado de esos 775 pedidos: `unavailable` 603, `canceled` 164, `created` 5,
  `invoiced` 2, `shipped` 1.
- Los 775 **sí tienen pago**: 775 de 775.

### 3.4 Pedidos sin pago

- **1 pedido** de 99.441 no tiene ningún pago:
  `bfbd0f9bdef84302105ad712db648a6c`, con estado `delivered`.
  Equivale a 99.440 pedidos distintos en `pagos` frente a 99.441 en `pedidos`.
- Ese pedido sí tiene ítems (no coincide con los 775 anteriores).

### 3.5 Categorías de producto sin traducción

- **2 categorías** presentes en `productos` no aparecen en `traduccion`:
  `portateis_cozinha_e_preparadores_de_alimentos` (10 productos) y `pc_gamer`
  (3 productos). Afectan a **13 productos** en total.
- Cuadre: 73 categorías distintas en `productos` = 71 traducidas + 2 sin traducción.
- Ninguna de las 71 categorías de `traduccion` queda sin productos.

### 3.6 Fechas incoherentes

- **166 pedidos** tienen `order_delivered_carrier_date` **anterior** a
  `order_purchase_timestamp`. La diferencia va de **24 segundos a 171,2 días** antes:
  5 casos de menos de 1 minuto, 116 entre 1 minuto y 1 hora, 43 entre 1 hora y 1 día y
  2 de más de 1 día.
- **23 pedidos** tienen `order_delivered_customer_date` **anterior** a
  `order_delivered_carrier_date`. La diferencia va de **23 minutos a 16,1 días** antes:
  2 casos entre 1 minuto y 1 hora, 5 entre 1 hora y 1 día y 16 de más de 1 día.
- **1 pedido** tiene fecha de entrega pero no fecha de despacho:
  `2aa91108853cecb43c84a5dc5b277475` (`delivered`, comprado 2017-09-29, entregado
  2017-11-20).
- En total, **190 pedidos** incumplen al menos una de las tres condiciones (no hay
  solapamiento entre los tres grupos).
- No hay ninguna fecha de compra, de límite de envío ni estimada que no se pueda
  interpretar como fecha y hora (0 valores no parseables).

### 3.7 Ciudades de vendedores mal escritas

**18 de 3.095 vendedores** (0,58 %) tienen en `seller_city` una barra (`/`), una coma o
dígitos. Hay **1 caso adicional** con barra invertida (`\`), así que en total son **19
ciudades mal escritas**. Los 10 ejemplos pedidos:

| `seller_id` | `seller_city` | `seller_state` |
| --- | --- | --- |
| `ceb7b4fb9401cd378de7886317ad1b47` | `4482255` | RJ |
| `c3aad7dc65449ae90a5e9c3c6c1e78e0` | `auriflama/sp` | SP |
| `fe9d9cf8631285d5982c6e2cf27fb114` | `barbacena/ minas gerais` | MG |
| `a1bea7061f61f6fdd9a85a6325ba1033` | `carapicuiba / sao paulo` | SP |
| `7994b065a7ffb14e71c6312cf87b9de2` | `cariacica / es` | ES |
| `7f5e4d5efad7e44b91115dd1decb65f3` | `jacarei / sao paulo` | SP |
| `89dda63a3c907c468ec88c310ed91213` | `maua/sao paulo` | SP |
| `720e6cf846ea7572cbb66b743fb91e6c` | `mogi das cruzes / sp` | SP |
| `723a46b89fd5c3ed78ccdf039e33ac63` | `novo hamburgo, rio grande do sul, brasil` | RS |
| `6025c79c035c3d772133b8b8238463b2` | `pinhais/pr` | PR |

Las 8 filas restantes con el mismo patrón son: `rio de janeiro, rio de janeiro, brasil`,
`santo andre/sao paulo`, `sbc/sp`, `sao sebastiao da grama/sp`, `sao paulo / sao paulo`,
`ribeirao preto / sao paulo`, `sp / sp` y `rio de janeiro / rio de janeiro` (una fila cada
una). Aparte, 1 vendedor tiene `rio de janeiro \rio de janeiro` (barra invertida), que
también está mal escrito pero no cumple el patrón de barra, coma o dígitos.

### 3.8 Clientes: personas frente a identificadores de pedido

- **99.441 `customer_id` distintos** (uno por pedido) frente a **96.096
  `customer_unique_id` distintos** (la persona).
- La diferencia es de 3.345 identificadores de pedido de más.
- **2.997 personas** tienen más de un `customer_id`; el máximo es 17 identificadores para
  una misma persona.
- Por eso la unión `pedidos.customer_id = clientes.customer_id` es 1:1 y no multiplica
  filas; usar `customer_unique_id` en esa unión sí duplicaría.

---

## 4. Otras observaciones (sin corregir)

- **Estados de pedido:** `delivered` 96.478, `shipped` 1.107, `canceled` 625,
  `unavailable` 609, `invoiced` 314, `processing` 301, `created` 5, `approved` 2.
- **Rango de compras:** de `2016-09-04 21:15:19` a `2018-10-17 17:30:18`. Las colas de
  2016 y de finales de 2018 son muy dispersas.
- **1.359 pedidos** tienen fecha de despacho anterior a la de aprobación, aunque el
  despacho sea posterior a la compra. Muchas fechas de despacho vienen con hora
  `00:00:00`, así que puede ser un artefacto de precisión del origen; conviene decidirlo
  junto con las fechas de §3.6.
- **Integridad referencial del camino de unión:** 0 ítems huérfanos, 0 pagos huérfanos,
  0 reseñas huérfanas, 0 pedidos sin cliente y 0 clientes sin pedido.
- **El total pagado no cuadra con la suma de ítems** (16.008.872,12 frente a
  13.591.643,70 + 2.256.599,44 = 15.848.243,14). Es esperable: hay 775 pedidos sin ítems
  que sí tienen pago, y son granos distintos. No se debe comparar sin agregar antes.
- **`payment_type = 'not_defined'`** aparece 3 veces.
- **`review_score`** se distribuye así: 1 → 11.424, 2 → 3.151, 3 → 8.179, 4 → 19.142,
  5 → 57.328.

---

## 5. Problemas que requieren decisión del usuario

Ninguno se corrigió. El limpiador no debe decidirlos solo.

1. **610 productos sin categoría y 2 sin peso/medidas** (611 con algún vacío): ¿se
   conservan con categoría vacía, se marcan como "sin categoría" o "desconocida", o se
   excluyen del modelo?
2. **13 productos en 2 categorías sin traducción** (`portateis_cozinha_e_preparadores_de_alimentos`,
   `pc_gamer`): ¿se conserva el nombre original, se marca "sin traducción" o se traduce a
   mano?
3. **775 pedidos sin ítems** (603 `unavailable`, 164 `canceled`, …): ¿se excluyen de los
   hechos, se mantienen solo en la dimensión de pedido, o se excluyen por completo?
4. **1 pedido sin pago** (`bfbd0f9bdef84302105ad712db648a6c`): ¿se deja con valor pagado
   nulo/0 o se excluye?
5. **9 pagos con valor ≤ 0**: ¿se conservan, se tratan como ajuste/devolución o se
   excluyen? Afecta la suma de valor pagado.
6. **814 filas excedentes de `review_id` y 547 pedidos con más de una reseña**: ¿qué
   reseña pasa a la dimensión de pedido (la última por `review_answer_timestamp`, el
   promedio o la de peor puntaje)?
7. **768 pedidos sin reseña**: ¿puntaje nulo o miembro "desconocido" en la dimensión?
8. **166 despachos anteriores a la compra y 23 entregas anteriores al despacho** (hasta
   171 y 16 días): ¿se corrigen, se anulan esas fechas o se dejan y se documentan como
   error del origen? De esto depende la regla de fechas del validador.
9. **1 pedido con entrega sin fecha de despacho**: mismo tratamiento que el punto
   anterior.
10. **2.965 pedidos sin fecha de entrega** (más 1.783 sin fecha de transportista y 160 sin
    fecha de aprobación): ¿se excluyen de las métricas de entrega o se informan como "sin
    dato"?
11. **19 ciudades de vendedores mal escritas** (18 con barra, coma o dígitos y 1 con barra
    invertida; una es solo `4482255`): ¿se normalizan, se dejan tal cual o se descartan?
    Tampoco hay geolocalización en este proyecto, solo prefijos de código postal.
12. **Vacíos como `''` y no `NULL`**: ¿el limpiador convierte la cadena vacía a `NULL`
    para diferenciar "sin dato" de "texto vacío"? Si no lo hace, los filtros
    `IS NULL` no encontrarán nada.

---

## 6. Reproducibilidad

```
uv run pipeline/01_perfilar.py
```

- Se ejecutó **dos veces seguidas**: las dos terminaron con código de salida **0** y
  dejaron las mismas 8 tablas con los mismos 8 conteos (99.441 / 112.650 / 103.886 /
  99.224 / 99.441 / 32.951 / 3.095 / 71).
- El script usa `CREATE SCHEMA IF NOT EXISTS` y `CREATE OR REPLACE TABLE`, así que
  reemplaza las tablas de `crudo` sin tocar `limpio` ni `estrella`.
- La comprobación de columnas se hace contra `information_schema`, no contra el
  DataFrame: 47 de 47 columnas son `VARCHAR` y las 8 tablas están en `crudo`.
