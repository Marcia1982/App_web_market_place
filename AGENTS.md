# AGENTS.md

## Idioma

Responde siempre en español, aunque el código, los datos y este archivo estén en
inglés.

## What this repo is

Raw dataset only: the Olist Brazilian e-commerce CSVs in `Insumos/`. There is no
application code, package manifest, build, lint, test, or CI, and the folder is
**not a git repo**. Do not invent `npm`/`make`/`pytest` commands or assume a
stack — create analysis code where the task asks for it.

All files are OneDrive cloud placeholders (reparse points): the first read of a
file may be slow while it downloads, and reads fail offline.

## Data

`Insumos/*.csv` (all comma-separated, UTF-8, ASCII-only text, naive local
timestamps `YYYY-MM-DD HH:MM:SS`):

| File | Rows | Grain / key |
| --- | --- | --- |
| `olist_customers_dataset.csv` | 99,441 | 1 row per `customer_id` (order-scoped); `customer_unique_id` identifies the person |
| `olist_orders_dataset.csv` | 99,441 | 1 row per `order_id`, unique; has `customer_id` |
| `olist_order_items_dataset.csv` | 112,650 | 1 row per order line item; `(order_id, order_item_id)` unique |
| `olist_order_payments_dataset.csv` | 103,886 | 1 row per payment; `(order_id, payment_sequential)` |
| `olist_order_reviews_dataset.csv` | 99,224 | reviews, not orders — `review_id` and `order_id` are **not** unique |
| `olist_products_dataset.csv` | 32,951 | 1 row per `product_id` |
| `olist_sellers_dataset.csv` | 3,095 | 1 row per `seller_id` |
| `product_category_name_translation.csv` | 71 | Portuguese → English category names |

Join path: `orders.customer_id → customers.customer_id` (1:1, not
`customer_unique_id`), `orders.order_id → order_items/payments/reviews`,
`order_items.product_id → products`, `order_items.seller_id → sellers`,
`products.product_category_name → translation.product_category_name`.

## Gotchas that break naive analysis

- `olist_order_reviews_dataset.csv` contains quoted multi-line comments, so its
  physical line count (104,720; 104,164 non-empty) is **not** its row count
  (99,224). Never count rows with `wc -l`/`Get-Content`; use a real CSV parser.
- Quoting is inconsistent: orders, reviews, and products quote every field;
  the other files do not. A strict hand-rolled splitter will fail.
- Product columns are misspelled in the source: `product_name_lenght`,
  `product_description_lenght`.
- No geolocation file ships here — only zip-code prefixes, no lat/lng.
- Reviews: 814 duplicate `review_id`s, up to several reviews per order; 768
  orders have none. Aggregate before joining to avoid row fan-out.
- Coverage gaps: 775 orders have no line items, 1 order has no payment,
  2,965 orders lack `order_delivered_customer_date` (plus 1,783 missing
  carrier date, 160 missing `order_approved_at`), 610 products have null
  category/dimensions, and 2 product categories (`pc_gamer`,
  `portateis_cozinha_e_preparadores_de_alimentos`) are absent from the
  translation table.
- `price`/`freight_value` are per line item, not per order; sum before
  comparing with `payment_value`.
- Purchase dates span 2016-09-04 to 2018-10-17; the tail (2016 and late 2018)
  is very sparse, so unfiltered time series look misleading. Order statuses
  include non-delivered states (`canceled`, `unavailable`, `shipped`, …).

## Working here

- Put generated scripts/outputs outside `Insumos/`; treat it as read-only input.
- `pandas.read_csv` with defaults handles quoting correctly; parse timestamps
  explicitly (`pd.to_datetime`) since they arrive as strings.

## Reglas del proyecto

Los datos de entrada están en la carpeta Insumos y nunca se modifican. Los scripts van en la carpeta pipeline y los informes en la carpeta reportes. Las librerías se instalan solo con uv add y los scripts se ejecutan con uv run. Nunca se usa pip.

# Proyecto: pipeline de datos Olist
Objetivo: convertir los 8 archivos CSV de la carpeta Insumos (marketplace brasileño Olist) en un modelo estrella confiable para un tablero.
Reglas generales:
- La base de datos es un solo archivo DuckDB llamado olist.duckdb, con tres esquemas: crudo, limpio y estrella.
- El esquema crudo nunca se modifica después de cargarlo.
- Cada etapa es un script de Python en la carpeta pipeline: 01_perfilar.py, 02_limpiar.py, 03_validar.py y 04_modelar.py. Cada script se puede volver a ejecutar sin fallar (usa CREATE OR REPLACE).
- Los informes se guardan en la carpeta reportes, en formato Markdown y en español.
- Los nombres de tablas y columnas de los esquemas limpio y estrella van en español, en minúscula y sin tildes.
- Nunca se borran filas sin dejarlo escrito en reportes/bitacora.md.
- Ejecute usted mismo los scripts con uv run y muestre el resultado en el chat. El usuario no usa la terminal.
- Las librerías se instalan solo con uv add. Nunca se usa pip.

# Aplicación del pipeline
Una aplicación web local en Python con Flask y arquitectura MVC para operar el pipeline con botones. No lleva agentes de IA adentro: solo ejecuta los scripts de la carpeta pipeline y muestra resultados.
Estructura dentro de la carpeta app: models (lógica), controllers (rutas de Flask), views/templates (páginas HTML), static (estilos) y main.py (inicia en http://localhost:5000).
Pantalla principal:
1. Cuatro botones en orden: "1. Perfilar", "2. Limpiar", "3. Validar" y "4. Modelar". Cada uno ejecuta su script de la carpeta pipeline.
2. Un botón "Ejecutar pipeline completo" que corre las cuatro etapas en orden y se detiene si una falla.
3. Al lado de cada botón: estado (sin ejecutar, correcto o con error), hora de la última ejecución y duración.
4. El botón "4. Modelar" queda deshabilitado mientras reportes/reporte_validacion.md no exista o contenga alguna regla FALLIDA.
5. Un panel "Estado de la base de datos" con las filas de cada tabla de los esquemas crudo, limpio y estrella, y dos cifras grandes: filas de hechos_ventas y suma de precio.
6. Tres pestañas para leer los informes: Inventario, Bitácora y Reporte de validación.
Reglas de la aplicación:
- Cada script se ejecuta como un proceso aparte, con el mismo Python del proyecto.
- La aplicación consulta olist.duckdb en modo solo lectura y cierra la conexión después de cada consulta.
- Flask se instala con uv add. La aplicación se inicia con el archivo iniciar_app.bat, que usa uv run y abre el navegador.

# Secretos y conexión a Supabase
- La cadena de conexión a la base de datos de Supabase está en el archivo .env, en la variable DATABASE_URL. Se lee con python-dotenv.
- Nunca escriba la cadena ni la contraseña dentro del código, de los reportes ni del chat. Nunca muestre el contenido de .env.
- El archivo .env, el archivo olist.duckdb y la carpeta Insumos nunca se suben a GitHub.
- Toda conexión a Supabase usa sslmode=require, se abre para la consulta y se cierra al terminar.

# Tablero analítico Olist
Un tablero web profesional en Python con Flask y arquitectura MVC que responde 7 preguntas de negocio sobre el marketplace Olist. No lleva agentes de IA adentro. Lee siempre del esquema estrella de Supabase (PostgreSQL) usando DATABASE_URL, tanto en local como publicado en Vercel. No lee olist.duckdb.

Las 7 preguntas de negocio:
1. ¿Cuánto vendemos y cómo evolucionan las ventas mes a mes?
2. ¿Qué categorías concentran las ventas? (Pareto)
3. ¿En qué estados de Brasil están nuestros clientes?
4. ¿Cómo pagan los clientes?
5. ¿Entregamos a tiempo?
6. ¿Qué tan satisfechos quedan los clientes y cuánto pesa una entrega tardía?
7. ¿Quiénes son los vendedores que más venden?

Definiciones de negocio (obligatorias):
- Ventas = suma de precio de estrella.hechos_ventas. El flete se muestra aparte.
- Pedidos = cantidad de id_pedido distintos en hechos_ventas.
- Ticket promedio = ventas dividido entre pedidos.
- Clientes = cantidad de id_cliente_unico distintos.
- Las preguntas 4, 5 y 6 se calculan por pedido, no por producto: primero se obtiene la lista de pedidos distintos de hechos_ventas (con los filtros aplicados) y luego se une con dim_pedido. Nunca se cuenta un pedido dos veces.
- Entrega tardía y días de entrega se calculan solo sobre pedidos que tienen dias_entrega.
- Moneda: reales brasileños (R$). Números con punto para miles y coma para decimales.

Filtros del tablero: año de la compra (Todos, 2016, 2017, 2018) y estado del cliente (Todos y cada estado). Todos los indicadores y gráficos responden a los filtros.

Estructura (todo dentro de la carpeta tablero, para publicarla sola en Vercel):
tablero/app/__init__.py            crea la aplicación Flask (función create_app)
tablero/app/models/db.py           conexión a Supabase
tablero/app/models/consultas.py    una función por pregunta de negocio
tablero/app/controllers/           rutas de Flask
tablero/app/views/templates/       páginas HTML
tablero/app/static/css y js        estilos y gráficos
tablero/api/index.py               punto de entrada para Vercel
tablero/vercel.json                configuración de Vercel
tablero/requirements.txt           librerías para Vercel
tablero/iniciar_local.py           inicia el tablero en http://localhost:5000

Reglas del tablero:
- Solo consultas de lectura (SELECT) con parámetros. Nunca se arma SQL pegando texto del usuario.
- Una conexión por petición, con sslmode=require, que se cierra al terminar. Sin sentencias preparadas.
- Las librerías se instalan con uv add. En tablero/requirements.txt van solo las que el tablero necesita en Vercel: flask, psycopg2-binary y python-dotenv. Nunca duckdb ni pandas.
- En local el tablero se inicia con uv run. Nunca se usa pip.
