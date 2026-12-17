# Publicación en Supabase — modelo estrella

- **Fecha de publicación:** 2026-12-09 19:21:56 (hora local)
- **Estado:** **PUBLICADA**
- **Base de origen:** `olist.duckdb`, abierta en modo solo lectura
- **Destino:** Supabase, esquema `estrella`
- **Conexión:** `sslmode=require`, en una transacción con confirmación al cerrar cada tabla; la cadena no se muestra en ningún momento

## Tabla comparativa

| Tabla | Filas en DuckDB | Filas en Supabase | Coincide |
| --- | ---: | ---: | :---: |
| `dim_cliente` | 99.441 | 99.441 | SÍ |
| `dim_producto` | 32.951 | 32.951 | SÍ |
| `dim_vendedor` | 3.095 | 3.095 | SÍ |
| `dim_fecha` | 774 | 774 | SÍ |
| `dim_pedido` | 99.441 | 99.441 | SÍ |
| `hechos_ventas` | 112.650 | 112.650 | SÍ |
| **Suma de `precio` (`hechos_ventas`)** | 13.591.643,70 | 13.591.643,70 | SÍ |

## Tiempos

| Tabla | Filas insertadas | Segundos |
| --- | ---: | ---: |
| `dim_cliente` | 99.441 | 5,45 |
| `dim_producto` | 32.951 | 1,86 |
| `dim_vendedor` | 3.095 | 0,50 |
| `dim_fecha` | 774 | 0,46 |
| `dim_pedido` | 99.441 | 7,83 |
| `hechos_ventas` | 112.650 | 14,29 |
| Llaves primarias e índices | — | 4,15 |
| **Total cargado** | **348.352** | **34,54** |
| **Duración total del script** | — | **36,49** |

## Estructura del esquema `estrella`

- Tablas, con los nombres de columna en español y en el mismo orden que DuckDB:
  - `dim_cliente`: `id_cliente` TEXT, `id_cliente_unico` TEXT, `ciudad` TEXT, `estado` TEXT
  - `dim_producto`: `id_producto` TEXT, `categoria` TEXT, `categoria_ingles` TEXT, `peso_g` INTEGER
  - `dim_vendedor`: `id_vendedor` TEXT, `ciudad` TEXT, `estado` TEXT
  - `dim_fecha`: `fecha` DATE, `anio` INTEGER, `trimestre` INTEGER, `mes` INTEGER, `dia` INTEGER, `dia_semana` INTEGER, `dia_semana_nombre` TEXT
  - `dim_pedido`: `id_pedido` TEXT, `estado` TEXT, `tipo_pago_principal` TEXT, `total_pagado` NUMERIC(12,2), `n_pagos` INTEGER, `calificacion` INTEGER, `dias_entrega` INTEGER, `entrega_tardia` BOOLEAN, `fecha_inconsistente` BOOLEAN
  - `hechos_ventas`: `id_pedido` TEXT, `numero_item` INTEGER, `id_cliente` TEXT, `id_producto` TEXT, `id_vendedor` TEXT, `fecha_compra` DATE, `precio` NUMERIC(12,2), `flete` NUMERIC(12,2), `total` NUMERIC(12,2)

- Llaves primarias:
  - `dim_cliente` (`id_cliente`)
  - `dim_producto` (`id_producto`)
  - `dim_vendedor` (`id_vendedor`)
  - `dim_fecha` (`fecha`)
  - `dim_pedido` (`id_pedido`)

- Índices en `hechos_ventas`: `ix_hechos_ventas_fecha_compra` (`fecha_compra`), `ix_hechos_ventas_id_pedido` (`id_pedido`), `ix_hechos_ventas_id_cliente` (`id_cliente`), `ix_hechos_ventas_id_producto` (`id_producto`), `ix_hechos_ventas_id_vendedor` (`id_vendedor`).
- Índice único adicional: `ux_hechos_ventas_pedido_item` sobre (`id_pedido`, `numero_item`), que refleja el grano documentado (un producto dentro de un pedido). `hechos_ventas` no lleva llave primaria propia.
- El esquema `public` no se crea, no se modifica y no se consulta.

## Notas

- El script es re-ejecutable: cada tabla se elimina (`DROP TABLE IF EXISTS`) y se vuelve a crear y cargar por completo.
- Inserción por lotes de 5.000 filas con `psycopg2.extras.execute_values`; los valores NaN/NaT se convierten en `NULL`.
- La comparación exige las mismas filas por tabla y la misma suma de `precio` con tolerancia de 0,01.
- Este informe no contiene la cadena de conexión ni la contraseña, y no se imprimió el contenido de `.env`.

