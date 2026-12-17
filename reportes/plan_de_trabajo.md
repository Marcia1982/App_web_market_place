# Plan de trabajo del proyecto Olist

Preparado por: planificador del proyecto.
Fuentes leídas: `AGENTS.md` completo y los ocho archivos de `.opencode/agents/`
(`perfilador`, `limpiador`, `validador`, `modelador`, `planificador`, `arquitecto`,
`backend`, `frontend`).

Este documento solo planifica. No contiene código, SQL ni pseudocódigo de
implementación, y no modifica datos. Define qué recibe cada subagente, en qué
orden trabaja, qué entrega y cómo se comprueba que terminó, además de las
dependencias y los bloqueos entre etapas.

## Estado de entregas

| Entrega | Subagente | Estado |
| --- | --- | --- |
| 1. Perfilador | perfilador | **TERMINADA** — 2026-12-02 |
| 2. Limpiador | limpiador | **TERMINADA** — 2026-12-02 |
| 3. Validador | validador | **TERMINADA** — 2026-12-02 |
| 4. Modelador | modelador | **TERMINADA** — 2026-12-02 |
| 5. Arquitecto | arquitecto | **TERMINADA** — 2026-12-02 |
| 6. Backend | backend | pendiente |
| 7. Frontend | frontend | pendiente |
| 8. Publicación en Supabase | modelador | **TERMINADA** — 2026-12-09 |
| 9. Arquitectura del tablero | arquitecto | **TERMINADA** — 2026-12-09 |
| 10. Backend (tablero) | backend | **TERMINADA** — 2026-12-09 |
| 11. Frontend (tablero) | frontend | **TERMINADA** — 2026-12-09 |

### Entrega 1 — Perfilador: TERMINADA (2026-12-02)

- `pipeline/01_perfilar.py` creado y ejecutado **dos veces** con `uv run`; las dos
  terminaron con código de salida **0** y los mismos conteos.
- `olist.duckdb` creado con los esquemas `crudo`, `limpio` y `estrella`. En `crudo`
  hay 8 tablas, 47 columnas y 550.759 filas; las 47 columnas son `VARCHAR` y `limpio`
  y `estrella` quedaron vacíos.
- Conteos crudos: `pedidos` 99.441, `items` 112.650, `pagos` 103.886, `resenas`
  99.224, `clientes` 99.441, `productos` 32.951, `vendedores` 3.095, `traduccion` 71.
  Coinciden con los 8 conteos esperados de `AGENTS.md`.
- Hallazgos principales: 610 productos sin categoría (611 con algún vacío), 814 filas
  excedentes de `review_id` (789 identificadores repetidos, 547 pedidos con más de una
  reseña, 768 pedidos sin reseña), 775 pedidos sin ítems, 1 pedido sin pago, 2
  categorías sin traducción (13 productos), 166 despachos anteriores a la compra y 23
  entregas anteriores al despacho (190 pedidos en total), 18 ciudades de vendedores con
  barra, coma o dígitos (19 mal escritas en total), y 99.441 `customer_id` frente a
  96.096 `customer_unique_id`.
- Nombres de tabla usados: `items` y `traduccion` (la orden de trabajo pidió esos
  nombres en lugar de `items_pedido` y `categorias`); la diferencia está avisada en
  `reportes/inventario.md`, junto con las 12 decisiones pendientes del usuario.
- **Siguiente subagente: el limpiador**, que no debe aplicar ninguna limpieza sin
  decisión explícita del usuario sobre la lista de `reportes/inventario.md` §5.

### Entrega 2 — Limpiador: TERMINADA (2026-12-02)

- `pipeline/02_limpiar.py` creado y ejecutado **dos veces seguidas** con
  `uv run pipeline/02_limpiar.py`: las dos terminaron con código de salida **0**,
  la salida fue idéntica y `reportes/bitacora.md` quedó con el mismo contenido.
- El esquema `limpio` tiene las 8 tablas con **545.762 filas** en total:
  `pedidos` 99.441, `items_pedido` 112.650, `pagos` 99.440, `resenas` 98.673,
  `clientes` 99.441, `productos` 32.951, `vendedores` 3.095 y `categorias` 71.
  `crudo` quedó intacto (550.759 filas, los mismos 8 conteos del inventario) y
  `estrella` sigue vacío.
- Se aplicaron **exactamente las 7 decisiones aprobadas**: renombrado al español,
  conversión de tipos, `sin_categoria` + `categoria_ingles`, una reseña por
  pedido, un pago por pedido, normalización de ciudad/estado y
  `fecha_inconsistente`.
- Cifras principales: 610 productos con `sin_categoria`, 13 productos en las 2
  categorías sin traducción, 18 ciudades de vendedores cortadas (21 filas con
  ciudad final distinta), 189 pedidos marcados por fechas incoherentes
  (166 despacho anterior a la compra + 23 entrega anterior al despacho), y
  **0 filas borradas** de pedidos o de ítems.
- Reducciones de filas justificadas por las decisiones 4 y 5: `resenas`
  99.224 → 98.673 (−551) y `pagos` 103.886 → 99.440 (−4.446). Las sumas de
  `precio` (13.591.643,70), `flete` (2.256.599,44) y del valor pagado
  (16.008.872,12) cuadran al centavo entre `crudo` y `limpio`.
- Pendientes documentados sin corregir en `reportes/bitacora.md` §9: 775 pedidos
  sin ítems, 1 sin pago, 9 pagos ≤ 0, 768 sin reseña, 1 entrega sin despacho,
  1.359 despachos anteriores a la aprobación, 2 productos sin medidas, 1 ciudad
  que es solo un número y los nulos de fechas.
- **Aviso al validador:** las decisiones 4 y 5 cambian el grano que suponía el
  plan §3.1 para `resenas` (98.673 filas, una por pedido) y `pagos`
  (99.440 filas, una por pedido). Debe validar contra `reportes/bitacora.md`.
- **Siguiente subagente: el validador**, primera pasada sobre `crudo` y `limpio`,
  con el candado del botón Modelar en `reportes/reporte_validacion.md`.

### Entrega 3 — Validador (primera pasada): TERMINADA (2026-12-02)

- `pipeline/03_validar.py` creado y ejecutado **dos veces seguidas** con
  `uv run pipeline/03_validar.py`: las dos terminaron con código de salida **0** y
  `reportes/reporte_validacion.md` quedó byte a byte idéntico (SHA-256
  `4400587C…3F26233D` en ambas). El hash de `olist.duckdb` no cambió
  (`ECC6AE5D…2CBE3BEC` antes y después): el script abre la base en solo lectura y
  no modifica ninguna tabla.
- Se evaluaron **las 8 reglas de la orden de trabajo** y **las 8 están APROBADAS**:
  - Regla 1: `limpio.pedidos` 99.441 = `crudo.pedidos` 99.441, con 99.441
    `id_pedido` distintos y **0 repetidos**.
  - Regla 2: `limpio.items_pedido` 112.650 = `crudo.items` 112.650.
  - Regla 3: suma de `precio` **13.591.643,70** y de `flete` **2.256.599,44**,
    idénticas en `limpio.items_pedido` y en `crudo.items` (texto casteado a
    `DECIMAL(12,2)`); diferencia 0,00 en ambas.
  - Regla 4: suma de `total_pagado` (limpio) = suma de `payment_value` (crudo) =
    **16.008.872,12**, diferencia 0,00.
  - Regla 5: 0 `id_pedido` repetidos en `limpio.resenas` (98.673 = 98.673) y en
    `limpio.pagos` (99.440 = 99.440).
  - Regla 6: `calificacion` entre 1 y 5 con 0 nulas, 0 fuera de rango, 0 precios
    negativos y 0 fletes negativos.
  - Regla 7: 0 pedidos con `fecha_entrega` anterior a `fecha_compra` sobre 96.476
    comparables (2.965 pedidos sin fecha de entrega quedan en NULL y se cuentan).
  - Regla 8: 0 ítems huérfanos sobre 112.650 ítems (0 sin pedido, 0 sin producto,
    0 sin vendedor).
- **Nota de nombres:** la orden de trabajo habla de `limpio.items`; la tabla real
  del esquema `limpio` es **`limpio.items_pedido`** y así se validó (reglas 2, 3, 6
  y 8). Queda anotado también en el informe.
- El informe abre con el resumen que consume la app (8 reglas, 8 APROBADA,
  0 incumplidas) y el **candado del botón Modelar ABIERTO**. Cuando todas las reglas
  pasan, el archivo **no contiene la palabra `FALLIDA`** (0 ocurrencias), que es
  justo lo que usará el backend como candado. Si alguna fallara, el informe lista
  cuántas filas la incumplen y 5 ejemplos (probado sobre una copia de la base fuera
  del proyecto, sin tocar los datos reales).
- **Siguiente subagente: el modelador.** No hay ninguna regla incumplida, así que
  el candado queda abierto; el modelador no está bloqueado y puede construir
  `estrella` desde `limpio`. Después vuelve el validador para la segunda pasada
  sobre `estrella` (reglas 3.2).

### Entrega 4 — Modelador: TERMINADA (2026-12-02)

- `pipeline/04_modelar.py` creado y ejecutado **dos veces seguidas** con
  `uv run pipeline/04_modelar.py`: las dos terminaron con código de salida **0**,
  la salida fue idéntica y `reportes/modelo_estrella.md` quedó igual
  (SHA-256 `990B4E5E…A2E5F0F`). El candado estaba abierto al empezar (informe de
  validación presente y sin `FALLIDA`).
- El esquema `estrella` tiene las **6 tablas con 348.352 filas** en total:
  `hechos_ventas` 112.650, `dim_pedido` 99.441, `dim_cliente` 99.441,
  `dim_producto` 32.951, `dim_vendedor` 3.095 y `dim_fecha` 774 (del 2016-09-04 al
  2018-10-17, sin huecos).
- **Grano de `hechos_ventas`:** un producto dentro de un pedido. Conserva
  exactamente las **112.650 filas** de `limpio.items_pedido` y las sumas cuadran al
  centavo: `precio` **13.591.643,70**, `flete` **2.256.599,44** y `total`
  (precio + flete) **15.848.243,14**. Ninguna unión aumentó filas.
- **Huérfanos en `hechos_ventas`: 0 en las 5 dimensiones** (cliente, producto,
  vendedor, fecha y pedido), 0 claves nulas y 0 claves repetidas en las cinco
  dimensiones. `dim_pedido` y `dim_cliente` tienen 99.441 filas, una por clave.
- Decisiones de agregación aplicadas: el único pedido sin pago queda con
  `n_pagos = 0`, `total_pagado = 0,00` y `tipo_pago_principal = 'sin_pago'`; los
  768 pedidos sin reseña quedan con `calificacion = NULL`; los 2.965 pedidos sin
  fecha de entrega quedan con `dias_entrega = NULL`; `entrega_tardia` es falso
  cuando falta alguna fecha y verdadero en **7.827** pedidos. `dia_semana` usa
  ISO-8601 (**1 = lunes … 7 = domingo**) más `dia_semana_nombre` en español.
- `crudo` (550.759 filas) y `limpio` (545.762 filas) quedaron intactos: mismos
  conteos y las mismas sumas de `precio` (13.591.643,70), `flete` (2.256.599,44) y
  valor pagado (16.008.872,12). El script solo lee de `limpio`.
- **Nota de nombres:** la orden de trabajo pidió la dimensión de calendario como
  `dim_fecha` y así se construyó; el plan §0.1 la llamaba `dim_tiempo`. También se
  agregó `dia_semana_nombre`, que no estaba en el plan, para que el tablero no
  traduzca el número.
- **Siguiente paso: la segunda pasada del validador sobre `estrella`** (plan §8.3,
  reglas 3.2). Después de esa validación sigue el **arquitecto (Entrega 5)**, que
  necesita `reportes/modelo_estrella.md` para el panel de base de datos y las dos
  cifras grandes.

### Entrega 5 — Arquitecto: TERMINADA (2026-12-02)

- `reportes/arquitectura.md` escrito y **6 carpetas vacías creadas**: `app`,
  `app/models`, `app/controllers`, `app/views`, `app/views/templates` y `app/static`.
  No se creó ningún archivo de lógica, plantilla ni estilo, y no se tocó `pipeline/`,
  `Insumos/` ni `olist.duckdb`.
- **Plan de archivos:** 15 archivos Python (`app/main.py`, `app/__init__.py`, 7 en
  `models` —`config`, `estado`, `ejecutor`, `base_datos`, `informes`, `candado` más el
  `__init__`— y 6 en `controllers` —`vistas`, `api_estado`, `api_ejecucion`,
  `api_base_datos`, `api_informes` más el `__init__`—), 7 plantillas (`base`, `index`,
  `informe` y 4 parciales), 4 estáticos (1 CSS y 3 JS) y `iniciar_app.bat` en la raíz.
- **Rutas definidas: 10** — 2 HTML (`/` y `/informes/<informe>`) y 8 JSON
  (`/api/salud`, `/api/estado`, `/api/candado`,
  `POST /api/etapas/<etapa>/ejecutar`, `POST /api/pipeline/ejecutar`,
  `/api/base-datos`, `/api/informes/<informe>` y `/api/informes/<informe>/html`).
  Todas con método, entrada, cuerpo JSON exacto y códigos de error (400/404/409/500).
- **Decisiones principales:** ejecución en proceso aparte con `sys.executable` y
  directorio raíz, hilo de trabajo + `202` inmediato + polling cada 1 s en ejecución
  (5 s en reposo); una sola ejecución a la vez (`409` si hay otra); estado en memoria
  por proceso (al reiniciar todo vuelve a "sin ejecutar"); DuckDB en solo lectura con
  una conexión por operación cerrada en `finally`, panel tolerante a base ausente o
  bloqueada; candado como booleano + motivo en español (`sin_informe` /
  `con_fallidas` / `abierto`), chequeado en `/api/candado`, en `POST` de Modelar y antes
  de la etapa 4 del pipeline; informes convertidos a HTML en el backend para que el
  navegador no interprete Markdown; arranque con `iniciar_app.bat` →
  `uv run python -m app.main` → `/api/salud` → navegador en `http://localhost:5000`.
- **Cifras de referencia fijadas para el panel:** `crudo` 550.759 filas (8 tablas),
  `limpio` 545.762 (8 tablas), `estrella` 348.352 (6 tablas),
  `hechos_ventas` 112.650 filas y suma de `precio` 13.591.643,70.
- **Siguiente subagente: el backend (Entrega 6)**, que crea `models`, `controllers`,
  `main.py` e `iniciar_app.bat` y agrega Flask con `uv add`. Después, **el frontend
  (Entrega 7)**, que construye plantillas y estilos contra este contrato.

---

## 0. Convenciones válidas para todo el proyecto

Reglas que ningún subagente puede saltarse:

- `Insumos/` es solo lectura. Los 8 CSV no se modifican, ni se mueven, ni se
  renombran.
- Un único archivo de base de datos: `olist.duckdb`, con los esquemas `crudo`,
  `limpio` y `estrella`. El esquema `crudo` no se modifica después de cargarlo.
- Etapas del pipeline, una por script, todas re-ejecutables: `pipeline/01_perfilar.py`,
  `pipeline/02_limpiar.py`, `pipeline/03_validar.py` y `pipeline/04_modelar.py`.
- Dependencias solo con `uv add`; ejecución solo con `uv run`. Nunca `pip`.
  El entorno ya declara `duckdb` y `pandas`; Flask lo agrega el backend.
- Informes en `reportes/`, en Markdown y en español.
- Nombres de tablas y columnas de `limpio` y `estrella`: español, minúsculas,
  sin tildes.
- Ninguna fila se borra sin quedar escrito en `reportes/bitacora.md` con tabla,
  columna, decisión, motivo y filas afectadas.
- El usuario no usa la terminal: cada subagente ejecuta `uv run` y muestra el
  resultado real en el chat, no lo describe de memoria.
- Quien ejecuta una etapa muestra salida, duración y código de salida.

### 0.1 Nombres de tablas acordados para este plan

El planificador fija los nombres para que los demás subagentes no improvisen
nombres distintos. El perfilador los confirma al cargar; si necesita cambiarlos,
debe dejarlo escrito en `reportes/inventario.md` y avisar antes de seguir.

| Esquema | Tablas |
| --- | --- |
| `crudo` | `pedidos`, `items_pedido`, `pagos`, `resenas`, `clientes`, `productos`, `vendedores`, `categorias` (las 8 tablas, una por CSV, con las columnas originales en inglés y todo como texto) |
| `limpio` | `pedidos`, `items_pedido`, `pagos`, `resenas`, `clientes`, `productos`, `vendedores`, `categorias` (columnas renombradas a español) |
| `estrella` | `hechos_ventas`, `dim_pedido`, `dim_cliente`, `dim_producto`, `dim_vendedor`, `dim_tiempo` |

Decisiones de modelado que el arquitecto y el frontend pueden dar por ciertas:

- Grano de `hechos_ventas`: un ítem de pedido (un producto dentro de un pedido),
  equivalente a una fila de `limpio.items_pedido`.
- Medidas aditivas de `hechos_ventas`: `precio` y `flete`.
- Datos de pedido que no son aditivos a nivel de ítem (valor total pagado,
  puntaje de reseña, estado, fechas) viven en `dim_pedido`, no repetidos en los
  hechos.
- Las dos cifras grandes de la aplicación son las filas de `estrella.hechos_ventas`
  y la suma de `precio` de esa misma tabla.
- Las reseñas y los pagos se agregan a nivel de pedido antes de entrar al modelo
  estrella, para que ninguna unión multiplique filas.

### 0.2 Informes del proyecto

| Archivo | Autor | Uso |
| --- | --- | --- |
| `reportes/inventario.md` | perfilador | pestaña "Inventario" de la app |
| `reportes/bitacora.md` | limpiador | pestaña "Bitácora" de la app |
| `reportes/reporte_validacion.md` | validador | pestaña "Reporte de validación" y candado del botón Modelar |
| `reportes/modelo_estrella.md` | modelador | diccionario y reconciliación del modelo estrella; no se muestra en la app |
| `reportes/arquitectura.md` | arquitecto | contrato técnico para backend y frontend |
| `reportes/plan_de_trabajo.md` | planificador | este documento |

### 0.3 Nomenclatura de estados en la aplicación

La app debe distinguir tres estados finales por etapa, más un estado transitorio:

- `sin ejecutar`: nunca corrió en esta sesión de la app.
- `en ejecución`: transitorio mientras el proceso vive.
- `correcto`: el proceso terminó con código de salida 0.
- `con error`: terminó con código distinto de 0, o no pudo iniciarse.

Cada estado se muestra con color, texto e ícono, nunca solo con color.

---

## 1. Perfilador — TERMINADA el 2026-12-02

**Qué recibe**

- Los 8 CSV de `Insumos/`: `olist_orders_dataset.csv`, `olist_order_items_dataset.csv`,
  `olist_order_payments_dataset.csv`, `olist_order_reviews_dataset.csv`,
  `olist_customers_dataset.csv`, `olist_products_dataset.csv`,
  `olist_sellers_dataset.csv` y `product_category_name_translation.csv`.
- `AGENTS.md` como fuente de verdad de granos, claves y trampas conocidas.
- El entorno `uv` del proyecto (`pyproject.toml` ya tiene `duckdb` y `pandas`).
- Un repositorio sin `olist.duckdb`: esta etapa crea la base.

**Tareas en orden**

1. Leer los 8 CSV con un parser CSV real. No contar filas por líneas físicas:
   `olist_order_reviews_dataset.csv` tiene comentarios multilínea entre comillas y
   104.164 líneas físicas para 99.224 filas reales.
2. Crear `pipeline/01_perfilar.py` re-ejecutable, que cree o reemplace las 8 tablas
   del esquema `crudo` sin tocar nada más.
3. Cargar cada CSV tal como llega: todas las columnas como texto, sin recortar
   espacios, sin cambiar nulos, sin deduplicar y sin corregir categorías. La única
   decisión permitida es el nombre de la tabla.
4. Verificar los conteos reales contra las cifras esperadas de `AGENTS.md`:
   pedidos 99.441, clientes 99.441, ítems 112.650, pagos 103.886, reseñas 99.224,
   productos 32.951, vendedores 3.095 y categorías traducidas 71.
5. Inventariar cada tabla con cifras exactas: columnas y tipo detectado, nulos por
   columna, claves duplicadas, valores de estado, rangos de fechas, cobertura de
   cada relación del camino de unión y categorías sin traducción.
6. Registrar específicamente los hallazgos que condicionan las etapas siguientes:
   775 pedidos sin ítems, 1 pedido sin pago, 2.965 pedidos sin fecha de entrega,
   1.783 sin fecha de transportista, 160 sin fecha de aprobación, 610 productos sin
   categoría o dimensiones, 814 `review_id` duplicados, 768 pedidos sin reseña y las
   dos categorías ausentes de la traducción (`pc_gamer`,
   `portateis_cozinha_e_preparadores_de_alimentos`). Si encuentra algo distinto,
   manda la cifra real y explica la diferencia.
7. Escribir `reportes/inventario.md` en español, con resumen por archivo, calidad
   por tabla, cobertura de uniones, hallazgos y una lista explícita de "problemas
   que requieren decisión del usuario" (para que el limpiador no improvise).
8. Ejecutar dos veces `uv run pipeline/01_perfilar.py` y mostrar que la segunda
   ejecución no falla y deja los mismos conteos.

**Qué entrega**

- `pipeline/01_perfilar.py`.
- `olist.duckdb` con el esquema `crudo` y sus 8 tablas cargadas.
- `reportes/inventario.md` completo y en español.

**Cómo se comprueba que terminó**

- Los 8 conteos coinciden exactamente con los de `AGENTS.md` y con lo escrito en
  el informe; no se aceptan cifras aproximadas.
- Una consulta de conteo por tabla devuelve 8 tablas en `crudo` y ninguna en
  `limpio` ni en `estrella`.
- Las columnas de `crudo` son todas de texto y conservan los nombres originales en
  inglés (incluidos los errores `product_name_lenght` y
  `product_description_lenght`).
- Segunda ejecución de `01_perfilar.py` con código de salida 0 y conteos idénticos.
- `reportes/inventario.md` existe, está en español y cada afirmación numérica se
  puede repetir en la base.
- No hay archivos modificados dentro de `Insumos/`.

---

## 2. Limpiador — TERMINADA el 2026-12-02

**Qué recibe**

- El esquema `crudo` ya cargado y `reportes/inventario.md`.
- La lista de decisiones de limpieza aprobada por el usuario. El perfilador deja
  candidatas, pero el limpiador no aplica nada que el usuario no haya aprobado.
- Los 8 CSV, solo como referencia de tipos y valores (nunca como destino de
  escritura).

**Tareas en orden**

1. Leer `reportes/inventario.md` y contrastar cada problema con una decisión
   explícita del usuario: corregir, dejar como está o excluir.
2. Presentar al usuario la lista de decisiones pendientes antes de escribir el
   script. Si aparece un problema nuevo (por ejemplo, ítems huérfanos o fechas
   imposibles), reportarlo y preguntar; no decidir solo.
3. Crear `pipeline/02_limpiar.py` re-ejecutable, que construya o reemplace las 8
   tablas de `limpio` leyendo únicamente de `crudo`, con nombres de tabla y columna
   en español, minúsculas y sin tildes.
4. Aplicar las transformaciones aprobadas: renombrar columnas al español,
   convertir fechas a tipo fecha y hora, convertir importes y dimensiones a
   numérico, normalizar nulos cuando el usuario lo apruebe y deduplicar solo donde
   exista decisión escrita.
5. Mantener el grano original en `limpio`: `resenas` sigue siendo una fila por
   reseña (no por pedido) y `pagos` una fila por pago. La agregación a nivel de
   pedido es responsabilidad del modelador.
6. No borrar filas por iniciativa propia. Si el usuario aprueba exclusiones, cada
   una queda en la bitácora con tabla, columna, qué se hizo, por qué y cuántas
   filas afectó. Si no hay borrados, la bitácora lo declara expresamente.
7. Escribir `reportes/bitacora.md` en español, en orden cronológico de decisiones,
   con una entrada por decisión y un resumen final de filas por tabla antes y
   después.
8. Ejecutar dos veces `uv run pipeline/02_limpiar.py` y mostrar conteos y suma de
   importes estables.

**Qué entrega**

- `pipeline/02_limpiar.py`.
- Esquema `limpio` con 8 tablas pobladas.
- `reportes/bitacora.md` con todas las decisiones y sus conteos.

**Cómo se comprueba que terminó**

- Existen las 8 tablas de `limpio` con nombres en español, minúsculas y sin
  tildes; no queda ninguna columna con nombre en inglés.
- Fechas reconocidas como fecha y hora, importes y dimensiones como números; se
  muestran ejemplos reales de cada tipo convertido.
- Los conteos de `limpio` se reconcilian con `crudo` menos las exclusiones
  documentadas; cualquier diferencia está justificada línea por línea en la
  bitácora.
- `crudo` conserva exactamente los conteos del inventario (no se tocó).
- Segunda ejecución sin errores y con los mismos resultados.
- `reportes/bitacora.md` no tiene decisiones sin motivo ni cifra de filas
  afectadas.

---

## 3. Validador — primera pasada TERMINADA el 2026-12-02

**Qué recibe**

- El esquema `limpio` y `reportes/bitacora.md`.
- Las reglas de negocio aprobadas por el usuario. El planificador propone el
  conjunto base de la sección 3.1; el validador confirma con el usuario antes de
  escribir el informe y agrega las que falten.
- Más adelante, el esquema `estrella` y `reportes/modelo_estrella.md` para la
  segunda pasada.

**Tareas en orden**

1. Convertir cada regla acordada en una comprobación con veredicto
   `APROBADA` o `FALLIDA`, siempre acompañada de la cifra exacta que lo demuestra.
2. Crear `pipeline/03_validar.py` re-ejecutable, que solo lea y escriba
   `reportes/reporte_validacion.md`. No puede modificar `crudo`, `limpio` ni
   `estrella`.
3. Primera pasada, antes de modelar: validar `crudo` y `limpio` con las reglas
   3.1. Si alguna falla, informar al limpiador con tabla, columnas, cantidad de
   filas incumplidoras y 5 ejemplos concretos; no corregir.
4. Entregar el informe con el candado en estado correcto: si no hay ninguna regla
   `FALLIDA`, el modelador queda habilitado; si hay al menos una, queda bloqueado.
5. Segunda pasada, después de modelar: agregar la sección de `estrella` con las
   reglas 3.2 y volver a evaluar las reglas de `limpio` para confirmar que el
   modelado no cambió nada.
6. Cada regla debe indicar a qué esquema y tabla aplica, el valor esperado, el
   valor obtenido y el veredicto. Si la regla depende de una decisión del usuario,
   citar la entrada de `reportes/bitacora.md`.
7. Ejecutar `uv run pipeline/03_validar.py` al final de cada pasada y mostrar el
   resumen (cuántas APROBADAS, cuántas FALLIDAS).

**Qué entrega**

- `pipeline/03_validar.py`.
- `reportes/reporte_validacion.md` con todas las reglas y veredictos, en español.

**Cómo se comprueba que terminó**

- Cada regla acordada aparece una sola vez, con veredicto y cifra; no hay reglas
  sin número ni veredictos sin evidencia.
- Toda regla `FALLIDA` muestra cuántas filas la incumplen y 5 ejemplos.
- El informe empieza con un resumen legible por la app: total de reglas, cuántas
  aprobadas, cuántas fallidas y el estado del candado de modelado.
- Ninguna tabla del proyecto cambió después de la validación (los conteos siguen
  iguales).
- La palabra `FALLIDA` se puede buscar en el archivo y su ausencia o presencia
  coincide con lo que el backend usará como candado.

### 3.1 Reglas base de `crudo` y `limpio`

- Las 8 tablas de `crudo` existen con los conteos exactos del inventario.
- `crudo` sigue intacto: mismos conteos, columnas y nombres que al cargarse.
- `limpio` tiene 8 tablas y nombres de tabla y columna en español, minúsculas y
  sin tildes.
- `pedidos.pedido_id` es único (99.441) y cada pedido enlaza con un cliente
  existente; la relación se hace por identificador de cliente del pedido, no por
  el identificador de persona.
- `items_pedido` es único por pedido más número de ítem (112.650 filas).
- `pagos` es único por pedido más secuencial de pago (103.886 filas).
- `precio` y `flete` no son nulos ni negativos.
- Las fechas son coherentes: compra no posterior a aprobación, aprobación no
  posterior a entrega al transportista, transportista no posterior a entrega al
  cliente. Los nulos permitidos se cuentan y se justifican con la bitácora.
- La cobertura declarada coincide con lo documentado: pedidos sin ítems, pedidos
  sin pago, pedidos sin fecha de entrega, pedidos sin reseña, productos sin
  categoría y categorías sin traducción.
- `resenas` conserva 99.224 filas y una fila por reseña; los 814 identificadores
  repetidos están documentados y no se presentan como error nuevo.

### 3.2 Reglas base de `estrella`

- Las 6 tablas de `estrella` existen y solo se construyeron desde `limpio`.
- `hechos_ventas` tiene una fila por ítem de pedido, igual al conteo de
  `limpio.items_pedido` menos exclusiones documentadas.
- La suma de `precio` de `hechos_ventas` coincide con la de `limpio.items_pedido`
  (tolerancia de un centavo por redondeo) y la suma de `flete` también.
- `dim_pedido` tiene una fila por pedido y `dim_cliente` una fila por
  identificador de cliente: ninguna dimensión duplica filas de hechos.
- Todas las claves de hechos existen en su dimensión; si se usa un miembro
  "desconocido", está documentado y es único.
- Los agregados de pedido (valor pagado, reseña) no se repiten en los hechos de
  forma que inflen sumas.

---

## 4. Modelador — TERMINADA el 2026-12-02

**Qué recibe**

- El esquema `limpio` completo y estable.
- `reportes/reporte_validacion.md` **sin ninguna regla `FALLIDA`**. Es un requisito
  duro: sin ese estado, el modelador no empieza.
- `reportes/bitacora.md`, para conocer exclusiones y decisiones que afectan los
  conteos esperados.
- El grano acordado en este plan: un ítem de pedido.

**Tareas en orden**

1. Verificar el candado: abrir `reportes/reporte_validacion.md` y confirmar que no
   contiene `FALLIDA` y que existe. Si no se cumple, detenerse e informar qué regla
   lo bloquea.
2. Crear `pipeline/04_modelar.py` re-ejecutable, que construya o reemplace el
   esquema `estrella` leyendo únicamente de `limpio`.
3. Construir `hechos_ventas` al grano de ítem de pedido, con las claves hacia
   `dim_pedido`, `dim_cliente`, `dim_producto`, `dim_vendedor` y `dim_tiempo`, y las
   medidas `precio` y `flete`.
4. Construir `dim_pedido` con una fila por pedido: estado, fechas, valor total
   pagado (suma de pagos del pedido) y puntaje de reseña agregado. Construir
   `dim_cliente`, `dim_producto` (con categoría traducida y categoría original),
   `dim_vendedor` y `dim_tiempo` (una fila por fecha relevante del calendario).
5. Agregar reseñas y pagos a nivel de pedido **antes** de unirlos. Nunca unir la
   tabla de reseñas o de pagos directamente a los ítems: multiplicaría filas.
   Toda unión debe conservar el número de filas de ítems.
6. Resolver las categorías sin traducción con un valor explícito y documentado
   (por ejemplo, conservar el nombre original y marcar la categoría como sin
   traducción), sin inventar traducciones.
7. Escribir `reportes/modelo_estrella.md` en español con: grano, diccionario de
   las 6 tablas y sus columnas, decisiones de agregación, conteo de filas por
   tabla, suma de `precio` y `flete`, y la comparación contra `limpio`.
8. Ejecutar dos veces `uv run pipeline/04_modelar.py` y mostrar que los conteos y
   las sumas no cambian.

**Qué entrega**

- `pipeline/04_modelar.py`.
- Esquema `estrella` con `hechos_ventas` y sus 5 dimensiones.
- `reportes/modelo_estrella.md` con diccionario y reconciliación.

**Cómo se comprueba que terminó**

- El candado estaba abierto al iniciar (informe existe y sin `FALLIDA`).
- Filas de `hechos_ventas` iguales a las de `limpio.items_pedido` menos las
  exclusiones documentadas, y suma de `precio` y `flete` iguales a las de `limpio`
  con tolerancia de un centavo.
- Una fila por pedido en `dim_pedido` y una por cliente en `dim_cliente`; ninguna
  clave de dimensión repetida.
- Cero claves huérfanas entre hechos y dimensiones (o miembro desconocido único y
  documentado).
- `reportes/modelo_estrella.md` permite al arquitecto listar tablas y columnas sin
  abrir la base.
- Segunda ejecución sin errores y con resultados idénticos.
- `crudo` y `limpio` no cambiaron.

---

## 5. Arquitecto

**Qué recibe**

- `AGENTS.md`, sección "Aplicación del pipeline".
- `reportes/modelo_estrella.md` (tablas, columnas y medidas reales para el panel de
  base de datos y las dos cifras grandes) y `reportes/plan_de_trabajo.md`.
- Los nombres reales de los informes y de los scripts del pipeline.
- Un repositorio sin carpeta `app/`: esta etapa crea la estructura vacía.

**Tareas en orden**

1. Crear las carpetas vacías `app/models`, `app/controllers`,
   `app/views/templates` y `app/static`. No crear archivos de lógica ni páginas.
2. Decidir y documentar la responsabilidad de cada archivo previsto:
   `app/main.py`, los módulos de `app/models`, los módulos de `app/controllers`,
   las plantillas de `app/views/templates` y los estilos de `app/static`.
3. Definir el contrato de rutas de Flask, con método, ruta, propósito, datos que
   recibe y datos exactos que entrega a la vista o como respuesta. Como mínimo debe
   cubrir: pantalla principal; ejecución de cada una de las cuatro etapas;
   ejecución del pipeline completo; consulta del estado de cada etapa (estado,
   hora de la última ejecución y duración); consulta del panel de base de datos
   (filas por tabla en `crudo`, `limpio` y `estrella`, más filas de
   `hechos_ventas` y suma de `precio`); lectura de los tres informes; y consulta
   del candado del botón Modelar con su motivo.
4. Definir cómo se ejecuta cada script: proceso aparte con el mismo intérprete del
   proyecto, sin bloquear la lectura de la base, capturando código de salida,
   salida y error, con hora de inicio, hora de fin y duración. Definir dónde se
   guarda el estado de las ejecuciones entre peticiones y si `iniciar_app.bat`
   forma parte del arranque.
5. Definir la política de acceso a `olist.duckdb`: conexión en modo solo lectura,
   cierre después de cada consulta, y qué pasa si la base no existe o está
   bloqueada por un script en ejecución.
6. Definir la regla del candado: el botón Modelar se habilita solo si
   `reportes/reporte_validacion.md` existe y no contiene ninguna regla `FALLIDA`;
   indicar qué dato exacto expone el backend para que el frontend no tenga que
   interpretar el Markdown.
7. Definir el manejo de errores visible: mensaje corto en español, estado
   `con error`, conservación de la hora y duración del intento.
8. Escribir `reportes/arquitectura.md` en español, sin lógica implementada.

**Qué entrega**

- Carpetas vacías `app/models`, `app/controllers`, `app/views/templates`,
  `app/static`.
- `reportes/arquitectura.md` con mapa de archivos, contrato de rutas, formato de
  datos por ruta, política de ejecución y de base de datos, candado y manejo de
  errores.

**Cómo se comprueba que terminó**

- Las cuatro carpetas existen y están vacías; no hay archivos de lógica ni
  plantillas creadas por el arquitecto.
- `reportes/arquitectura.md` cubre, uno por uno, los seis puntos de la pantalla
  principal de `AGENTS.md`: cuatro botones en orden, botón de pipeline completo con
  parada en fallo, estado/hora/duración por etapa, candado de Modelar, panel de
  base de datos con las dos cifras grandes, y tres pestañas de informes.
- Cada ruta del contrato tiene nombre, método, datos de entrada y datos de salida
  concretos; el frontend puede construir la pantalla sin adivinar.
- Se especifica el proceso aparte, el modo solo lectura y el cierre de conexión.
- El documento no contiene código, SQL ni plantillas; solo decisiones.

---

## 6. Backend

**Qué recibe**

- `reportes/arquitectura.md` aprobado por el usuario. Sin ese archivo no empieza.
- Las carpetas vacías de `app/` creadas por el arquitecto.
- `olist.duckdb` con los tres esquemas ya construidos, los cuatro scripts del
  pipeline y los informes existentes.
- Libertad para agregar Flask con `uv add flask`; prohibido usar `pip`.

**Tareas en orden**

1. Leer `reportes/arquitectura.md` y confirmar que el contrato de rutas está
   completo. Si falta algo, devolver la pregunta al arquitecto antes de programar.
2. Agregar Flask con `uv add flask` y verificar que `pyproject.toml` y `uv.lock`
   quedan actualizados.
3. Implementar en `app/models` la ejecución de scripts como proceso aparte: mismo
   intérprete del proyecto, captura de salida, error, código de salida, hora y
   duración, sin modificar los scripts de `pipeline/`.
4. Implementar en `app/models` el acceso de solo lectura a `olist.duckdb`: una
   conexión por consulta, cierre inmediato, conteos por tabla de los tres esquemas
   y las dos cifras grandes. Manejar base inexistente o bloqueada con error
   legible.
5. Implementar en `app/models` la lectura de los informes (`inventario.md`,
   `bitacora.md`, `reporte_validacion.md`) y el cálculo del candado: existe el
   informe y no contiene `FALLIDA`, entregando un valor booleano y un motivo en
   español.
6. Implementar el estado de las etapas (sin ejecutar, en ejecución, correcto, con
   error) con hora y duración, incluyendo la ejecución del pipeline completo en
   orden con parada en el primer fallo.
7. Implementar los controladores de Flask según el contrato y `app/main.py` para
   iniciar en `http://localhost:5000`.
8. Crear `iniciar_app.bat` en la raíz del proyecto: lanza la app con `uv run` y
   abre el navegador. Es un archivo operativo, no lógica de negocio.
9. Probar cada ruta con la app en marcha y mostrar en el chat código de respuesta
   y datos devueltos, incluidos los casos de error y el candado cerrado.
10. Confirmar que no se modificó nada en `pipeline/` ni en `app/views/templates`.

**Qué entrega**

- `app/models` con la lógica de ejecución, base de datos, informes y estado.
- `app/controllers` con las rutas del contrato.
- `app/main.py`.
- `iniciar_app.bat` en la raíz.
- `pyproject.toml` y `uv.lock` con Flask.

**Cómo se comprueba que terminó**

- `iniciar_app.bat` abre la aplicación en `http://localhost:5000` sin pasos
  manuales adicionales.
- Cada ruta del contrato responde y entrega exactamente los datos prometidos;
  se muestran las pruebas de todas.
- Ejecutar una etapa desde la app produce un resultado real del script, con estado,
  hora y duración; un fallo forzado se muestra como `con error` y detiene el
  pipeline completo.
- El candado se prueba en tres escenarios: sin informe (cerrado), con informe sin
  `FALLIDA` (abierto) y con informe con `FALLIDA` (cerrado con motivo).
- El panel devuelve los conteos de las 8 tablas de `crudo`, las 8 de `limpio` y las
  6 de `estrella`, más filas de `hechos_ventas` y suma de `precio`.
- La base se abre en solo lectura y las conexiones se cierran; se demuestra con
  consultas repetidas y con el intento de escritura rechazado.
- `pipeline/` y las plantillas no tienen cambios atribuibles al backend.

---

## 7. Frontend

**Qué recibe**

- `reportes/arquitectura.md`, en particular la tabla del contrato de rutas y el
  formato de datos que cada ruta entrega.
- Las carpetas `app/views/templates` y `app/static` creadas por el arquitecto.
- Las rutas del backend ya disponibles para probar con datos reales. Puede maquetar
  antes con datos de ejemplo, pero la entrega se valida contra el backend real.

**Tareas en orden**

1. Leer el contrato de rutas y listar, por pantalla, qué dato entrega cada ruta.
   No inventar rutas ni campos que el arquitecto no haya definido.
2. Construir la plantilla base con el diseño sobrio en español, legible en un
   portátil de 1366×768, con jerarquía clara y sin depender de internet.
3. Construir la pantalla principal con los cuatro botones en orden:
   "1. Perfilar", "2. Limpiar", "3. Validar" y "4. Modelar", más el botón
   "Ejecutar pipeline completo".
4. Construir la tarjeta de estado de cada etapa con estado, hora de la última
   ejecución y duración; usar color, texto e ícono para `sin ejecutar`,
   `en ejecución`, `correcto` y `con error`.
5. Mostrar el botón "4. Modelar" deshabilitado cuando el backend indique candado
   cerrado, con un texto que explique el motivo (informe ausente o regla fallida).
   No interpretar el Markdown en el navegador: usar el dato del backend.
6. Construir el panel "Estado de la base de datos" con las filas de cada tabla de
   `crudo`, `limpio` y `estrella`, agrupadas por esquema, y las dos cifras grandes:
   filas de `hechos_ventas` y suma de `precio`, con formato de miles legible.
7. Construir las tres pestañas "Inventario", "Bitácora" y "Reporte de validación",
   que muestran el contenido de los informes sin romper tablas ni listas.
8. Escribir los estilos en `app/static`: tipografía del sistema, contraste
   suficiente, estados distinguibles sin depender solo del color y diseño
   adaptable a pantalla de portátil.
9. Probar la pantalla contra el backend con los cuatro estados, el candado cerrado
   y abierto, los tres informes y el panel con la base real; mostrar capturas o
   descripción verificable de cada caso.

**Qué entrega**

- Plantillas en `app/views/templates`.
- Estilos en `app/static`.
- Pantalla principal completa con botones, estados, candado, panel de base de datos
  y tres pestañas.

**Cómo se comprueba que terminó**

- La pantalla carga en `http://localhost:5000` con el backend en marcha y sin
  errores en consola.
- Los cuatro botones aparecen en el orden pedido y el botón de pipeline completo
  está separado y visible.
- Cada botón muestra estado, hora y duración; se demuestran los cuatro estados,
  incluido `con error`.
- El botón Modelar se ve deshabilitado y con motivo cuando corresponde, y
  habilitado solo con el candado abierto.
- El panel muestra las tablas de los tres esquemas y las dos cifras grandes con
  valores que coinciden con la base.
- Las tres pestañas abren el informe correcto y se leen bien.
- Ningún archivo de `app/models`, `app/controllers` ni `pipeline/` fue modificado
  por el frontend; la pantalla solo consume los datos de las rutas acordadas.
- La revisión visual a 1366×768 no tiene desbordes ni texto cortado.

---

## 8. Dependencias y condiciones de bloqueo

### 8.1 Cadena principal del pipeline

| Etapa | Depende de | Condición de bloqueo |
| --- | --- | --- |
| Perfilador | `Insumos/`, `AGENTS.md`, entorno `uv` | Ninguna. Es la primera etapa. |
| Limpiador | `reportes/inventario.md` y esquema `crudo` cargado | No empieza sin inventario completo y sin decisiones de limpieza aprobadas por el usuario. |
| Validador (pasada 1) | Esquema `limpio` y `reportes/bitacora.md` | No empieza si el limpiador no entregó las 8 tablas de `limpio` o si la bitácora tiene decisiones sin cifra. |
| Modelador | `reportes/reporte_validacion.md` y `limpio` estable | **Bloqueo duro:** el informe debe existir y no contener ninguna regla `FALLIDA`. Si hay una, vuelve al limpiador con el detalle de las filas incumplidoras. |
| Validador (pasada 2) | Esquema `estrella` y `reportes/modelo_estrella.md` | No empieza hasta que el modelador entregue las 6 tablas y la reconciliación. |
| Arquitecto | `reportes/modelo_estrella.md` | No empieza sin la lista real de tablas y columnas de `estrella`, necesaria para el panel y las dos cifras grandes. Puede leer antes `AGENTS.md` y este plan, pero no escribe el contrato hasta confirmar el modelo. |
| Backend | `reportes/arquitectura.md` | **Bloqueo duro:** no programa sin arquitectura aprobada ni sin las carpetas de `app/`. |
| Frontend | `reportes/arquitectura.md` (contrato de rutas) | No construye la pantalla sin el contrato de rutas y el formato de datos por ruta. Puede maquetar en paralelo al backend, pero no entrega hasta probar contra las rutas reales. |

### 8.2 Dependencias cruzadas que deben respetarse

- El limpiador nunca lee `estrella`; el modelador nunca lee `crudo`. Cada capa
  consume solo la anterior.
- El arquitecto depende del modelador para nombrar tablas y medidas; el backend
  depende del arquitecto; el frontend depende del arquitecto y, para la prueba
  final, del backend.
- El candado del botón Modelar es el mismo concepto que el bloqueo del modelador:
  informe de validación existente y sin `FALLIDA`. Backend y frontend no deben
  implementar reglas distintas.
- Si la validación de `estrella` deja una regla `FALLIDA`, el candado de la app se
  cierra por diseño. La corrección se hace ejecutando la etapa desde el chat con
  `uv run` hasta que el informe vuelva a estar limpio; no se relaja la regla para
  destrabar la interfaz.
- Cualquier cambio en `limpio` después de modelar obliga a repetir `03_validar.py`,
  `04_modelar.py` y la validación de `estrella`, en ese orden.
- Ningún subagente modifica archivos de otra responsabilidad: pipeline para
  perfilador, limpiador, validador y modelador; documentación de arquitectura para
  el arquitecto; lógica para el backend; presentación para el frontend.

### 8.3 Orden de ejecución recomendado

1. Perfilador.
2. Revisión del inventario y definición de decisiones de limpieza con el usuario.
3. Limpiador.
4. Validador, primera pasada.
5. Si hay `FALLIDA`, corregir con el limpiador y repetir 3 y 4.
6. Modelador.
7. Validador, segunda pasada sobre `estrella`.
8. Si hay `FALLIDA` en `estrella`, corregir con el modelador y repetir 6 y 7.
9. Arquitecto.
10. Backend y frontend (backend primero en los modelos y rutas; frontend en
    paralelo sobre el contrato, integración al final).
11. Prueba integral de la app y del pipeline completo.

---

## 9. Diagrama de orden y dependencias

```text
                         Insumos/ (8 CSV, solo lectura)
                                     |
                                     v
                     +-------------------------------+
                     | 1. PERFILADOR                 |
                     | crudo + inventario.md         |
                     +-------------------------------+
                                     |
              inventario.md + decisiones del usuario
                                     |
                                     v
                     +-------------------------------+
                     | 2. LIMPIADOR                  |
                     | limpio + bitacora.md          |
                     +-------------------------------+
                                     |
                                     v
                     +-------------------------------+
                     | 3. VALIDADOR (pasada 1)       |
                     | reporte_validacion.md         |
                     +-------------------------------+
                          |                       |
                    hay FALLIDA             sin FALLIDA
                          |                       |
                          v                       v
                 vuelve al LIMPIADOR   +-------------------------------+
                 (corregir y repetir)  | 4. MODELADOR                  |
                                       | estrella + modelo_estrella.md |
                                       +-------------------------------+
                                                       |
                                                       v
                                       +-------------------------------+
                                       | 3. VALIDADOR (pasada 2)       |
                                       | estrella validada             |
                                       +-------------------------------+
                                                       |
                                  modelo_estrella.md (tablas y medidas)
                                                       |
                                                       v
                                       +-------------------------------+
                                       | 5. ARQUITECTO                 |
                                       | arquitectura.md + carpetas    |
                                       +-------------------------------+
                                              |                 |
                                    contrato de rutas    contrato de rutas
                                              |                 |
                                              v                 v
                              +---------------------+   +---------------------+
                              | 6. BACKEND          |   | 7. FRONTEND         |
                              | models/controllers  |-->| templates/static    |
                              | main.py, .bat       |   | pantalla principal  |
                              +---------------------+   +---------------------+
                                              |                 |
                                              +--------+--------+
                                                       |
                                                       v
                                     +-----------------------------------+
                                     | PRUEBA INTEGRAL                   |
                                     | iniciar_app.bat -> localhost:5000 |
                                     | 4 botones + candado + panel +     |
                                     | 3 pestañas + pipeline completo    |
                                     +-----------------------------------+
```

Lectura del diagrama: las flechas verticales son dependencias duras; las
horizontales indican trabajo en paralelo posible; el regreso del validador al
limpiador es el único ciclo permitido y siempre termina en una nueva validación.

---

## 10. Criterios de aceptación globales

El proyecto se considera terminado cuando, en una sola pasada verificable:

- Los 8 CSV de `Insumos/` siguen intactos.
- `olist.duckdb` contiene `crudo`, `limpio` y `estrella` con los conteos
  reconciliados y documentados.
- Los cuatro scripts se ejecutan dos veces seguidas sin fallar y con resultados
  estables.
- `reportes/inventario.md`, `reportes/bitacora.md`,
  `reportes/reporte_validacion.md`, `reportes/modelo_estrella.md` y
  `reportes/arquitectura.md` existen, están en español y son coherentes entre sí.
- `reportes/reporte_validacion.md` no tiene reglas `FALLIDA` al cierre.
- `iniciar_app.bat` abre `http://localhost:5000` y la pantalla permite ejecutar
  cada etapa, el pipeline completo con parada en fallo, ver estado, hora y
  duración, consultar el panel de base de datos con las dos cifras grandes y leer
  los tres informes.
- El botón Modelar respeta el candado en los tres escenarios probados.
- Ningún subagente invadió la responsabilidad de otro.

---

## 11. Publicación en Supabase — TERMINADA (2026-12-09)

**Estado: TERMINADA.** El modelo estrella quedó publicado y verificado en el
esquema `estrella` de Supabase. Publicado el **2026-12-09 a las 19:21:56** (hora
local) con `uv run pipeline/05_publicar_supabase.py`, que leyó `DATABASE_URL` de
`.env` con python-dotenv y nunca mostró la cadena.

| Tabla | Filas en DuckDB | Filas en Supabase | Coincide |
| --- | ---: | ---: | :---: |
| `dim_cliente` | 99.441 | 99.441 | SÍ |
| `dim_producto` | 32.951 | 32.951 | SÍ |
| `dim_vendedor` | 3.095 | 3.095 | SÍ |
| `dim_fecha` | 774 | 774 | SÍ |
| `dim_pedido` | 99.441 | 99.441 | SÍ |
| `hechos_ventas` | 112.650 | 112.650 | SÍ |
| **Suma de `precio`** | 13.591.643,70 | 13.591.643,70 | SÍ |

- **Total publicado:** 348.352 filas; suma de `flete` 2.256.599,44 y de `total`
  15.848.243,14, idénticas a DuckDB.
- **Tiempos:** primera ejecución 59,26 s (carga 55,36 s); segunda 36,49 s.
- **Estructura:** tipos PostgreSQL equivalentes (TEXT, NUMERIC(12,2), INTEGER,
  DATE, BOOLEAN), 5 llaves primarias (una por dimensión), 5 índices en
  `hechos_ventas` sobre `fecha_compra`, `id_pedido`, `id_cliente`, `id_producto`
  e `id_vendedor`, más el índice único `ux_hechos_ventas_pedido_item` sobre
  (`id_pedido`, `numero_item`). `hechos_ventas` no lleva llave primaria propia.
- **Esquema `public`:** intacto, con 0 tablas creadas o modificadas.
- **Re-ejecutable:** se ejecutó **dos veces**; ambas terminaron con código de
  salida **0**, los mismos conteos y la misma suma de `precio`. Cada corrida
  hace DROP + CREATE + recarga por lotes de 5.000 con `execute_values`.
- **Incidencia resuelta:** la cadena pegada traía la contraseña entre corchetes
  (`...:[contraseña]@host...`), formato de ejemplo del panel de Supabase. Python
  interpretaba los corchetes como dirección IPv6 y fallaba antes de conectar. Se
  normalizó `.env` (sin mostrar el valor) y el script ahora separa la URL a mano,
  tolera corchetes y conecta con parámetros, con `sslmode=require`.
- **Verificación independiente:** conexión aparte en solo lectura confirmó
  conteos, sumas, PKs, índices, tipos y los NULL esperados (768 `calificacion`,
  2.965 `dias_entrega`).
- La cadena de conexión y la contraseña no se imprimieron, no se escribieron en
  ningún archivo y no aparecen en este plan ni en el informe.

---

### Entrega 9 — Arquitectura del tablero: TERMINADA (2026-12-09)

- `reportes/arquitectura_tablero.md` escrito en español con: principios, mapa de
  archivos (modelo/vista/controlador), rutas de Flask, contrato JSON completo,
  diccionario de datos por pregunta, cálculos de Pareto y de pagos, regla de las
  preguntas 4/5/6 sin duplicar pedidos, seguridad, errores y despliegue.
- **Carpeta `tablero/` creada** con **10 carpetas**: `tablero/`, `app/`,
  `models/`, `controllers/`, `views/`, `views/templates/`, `static/`,
  `static/css/`, `static/js/` y `api/`.
- **9 archivos de código vacíos (0 bytes):** `app/__init__.py`,
  `app/models/__init__.py`, `app/models/db.py`, `app/models/consultas.py`,
  `app/controllers/__init__.py`, `app/controllers/vistas.py`,
  `app/controllers/api.py`, `api/index.py` e `iniciar_local.py`.
- **2 archivos de configuración no vacíos**, justificados en el informe:
  `requirements.txt` (solo `flask`, `psycopg2-binary` y `python-dotenv`) y
  `vercel.json` (builder `@vercel/python`, `includeFiles: ["app/**"]` y ruta
  `/(.*)` a `api/index.py`; JSON validado).
- **4 rutas definidas:** `GET /` (página), `GET /api/filtros` (años y estados),
  `GET /api/datos` (indicadores + 7 preguntas en un JSON, con `anio` y `estado`
  opcionales) y `GET /salud` (200/503 sin exponer la cadena).
- **Contrato de `/api/datos`:** 11 llaves raíz (`filtros`, `indicadores`,
  `ventas_por_mes`, `categorias`, `estados`, `pagos`, `entrega_por_mes`,
  `satisfaccion`, `vendedores`, `generado_en`, `tiempo_ms`), con 7 indicadores
  exactos (ventas, flete, pedidos, ticket_promedio, clientes,
  calificacion_promedio, porcentaje_entrega_tardia); ejemplo coherente con
  13.591.643,70 de ventas, 2.256.599,44 de flete, 98.666 pedidos con ítems y
  96.096 clientes únicos.
- **Decisiones fijadas:** una conexión por petición con `sslmode=require` y
  cierre en `finally`; solo `SELECT`/`WITH` parametrizado, sin sentencias
  preparadas; sin estado compartido; página renderizada y datos por `fetch`;
  parámetro inválido → **400**, falla de base → **500** genérico, `/salud` →
  **200/503**.
- **Entornos:** local con `uv run python tablero/iniciar_local.py` en
  `http://localhost:5000` y `DATABASE_URL` en el `.env` de la raíz del repo;
  Vercel con **Root Directory = `tablero`**, `api/index.py` expone
  `app = create_app()` y `DATABASE_URL` en Environment Variables.
- No se tocó `app/`, `pipeline/`, `Insumos/` ni `olist.duckdb`, y no se escribió
  lógica, plantilla, CSS ni JS con contenido.
- **Siguiente subagente: el backend (tablero)**, que implementa `models/`,
  `controllers/`, `api/index.py` e `iniciar_local.py`; **después el frontend
  (tablero)**, que construye plantillas y estilos contra este contrato.

---

### Entrega 10 — Backend del tablero: TERMINADA (2026-12-09)

- **Archivos escritos** (solo backend, sin tocar plantillas, CSS, JS, `pipeline/`,
  `app/`, `Insumos/` ni `olist.duckdb`):
  - `tablero/app/models/db.py`: conexión con `psycopg2` que lee `DATABASE_URL`
    (entorno o `.env` de la raíz con python-dotenv), parsea la cadena a mano
    tolerando corchetes en la contraseña y pasa parámetros sueltos con
    `sslmode=require` y `connect_timeout=10`. Context manager `conexion()` con
    cierre en `finally`, consulta única con guardia que solo admite
    `SELECT`/`WITH` (rechaza escrituras y sentencias múltiples) y
    `verificar_salud()`. Nunca imprime ni devuelve la cadena.
  - `tablero/app/models/consultas.py`: una función por bloque del contrato
    (`opciones`, `filtros`, `indicadores`, `ventas_por_mes`, `categorias`,
    `estados`, `pagos`, `entrega_por_mes`, `satisfaccion`, `vendedores`) más el
    orquestador `datos_tablero()`. SQL 100 % parametrizado; las preguntas 4, 5 y
    6 se calculan por pedido (subconsulta de `id_pedido` distintos de
    `hechos_ventas` con filtros y luego unión 1:1 con `dim_pedido`).
  - `tablero/app/controllers/api.py`: blueprints `api` con `/api/filtros`,
    `/api/datos` y `/salud`; un solo `SELECT` de opciones y una sola conexión por
    petición. Valida `anio` entero exacto dentro de 2016–2018 y `estado` UF
    existente (sin distinguir mayúsculas), rechaza parámetros repetidos e ignora
    desconocidos. Errores: **400** `parametro_invalido` con `campo`,
    **500** `error_base_datos` genérico y **503** en `/salud`, sin detalles
    internos ni cadena.
  - `tablero/app/controllers/vistas.py`: `GET /` renderiza `index.html`; mientras
    el frontend no entregue la plantilla responde un HTML mínimo temporal (200).
  - `tablero/app/__init__.py`: `create_app(template_folder="views/templates",
    static_folder="static")` con rutas resueltas desde el paquete, blueprints y
    404 JSON para `/api/*`.
  - `tablero/api/index.py`: añade `tablero/` a `sys.path` y expone
    `app = create_app()` para Vercel.
  - `tablero/iniciar_local.py`: carga el `.env` de la raíz y arranca en
    `http://localhost:5000` (`127.0.0.1:5000`, `debug=False`,
    `use_reloader=False`).
- **Pruebas reales** con `uv run python tablero/iniciar_local.py` en el puerto
  5000 y llamadas HTTP:
  - `/salud` → **200** `{"ok": true, "base_datos": "disponible",
    "esquema": "estrella", ...}`.
  - `/api/datos` sin filtros → **200** con las 11 llaves raíz y los 7
    indicadores. Totales: ventas **13.591.643,70**, flete **2.256.599,44**,
    pedidos **98.666**, ticket **137,75**, clientes **96.096**,
    calificación **4,10** y entrega tardía **8,11 %**. La suma de `pagos` da
    98.666 pedidos exactos (sin duplicar) y los días de entrega ponderados por
    `pedidos_con_entrega` dan **12,50** sobre 96.476 pedidos.
  - `/api/datos?anio=2018` → **200** ventas **7.386.050,80** (coincide con la
    cifra de control de 2018).
  - `/api/datos?anio=2019`, `?estado=XX`, `?anio=abc`, `?anio=2017.5` y
    `?anio=2017&anio=2018` → **400** `parametro_invalido`; `?foo=1` → **200**
    (ignorado).
  - Con `DATABASE_URL` inválida se comprobó **503** en `/salud` y **500**
    genérico en `/api/*`, sin cadena ni traza en la respuesta. El guardia
    rechaza `DELETE`, `UPDATE` y CTE que escriben.
  - `pg_stat_activity` mostró **0** conexiones con `application_name =
    'tablero_olist'` antes y después de las peticiones: cada petición cierra su
    conexión.
  - Ninguna respuesta contiene `postgresql://`, `postgres://`, `sslmode` ni el
    host; `tablero/requirements.txt` sigue con solo `flask`, `psycopg2-binary` y
    `python-dotenv`.
- **Siguiente subagente: el frontend (tablero)**, que construye `base.html`,
  `index.html`, `estilos.css`, `tablero.js` y `graficos.js` contra el contrato de
  `reportes/arquitectura_tablero.md` §6, sin tocar `models/`, `controllers/` ni
  `pipeline/`.

---

### Entrega 11 — Frontend del tablero: TERMINADA (2026-12-09)

- **Archivos creados** (solo `app/views/templates/` y `app/static/`; no se tocó
  ningún modelo, controlador, `pipeline/`, la carpeta `app/` del pipeline,
  `Insumos/` ni `olist.duckdb`):
  - `tablero/app/views/templates/base.html`: esqueleto HTML en español, metadatos,
    favicon local en data URI, hoja de estilos y los tres JS con `defer`, más
    Chart.js desde `https://cdn.jsdelivr.net/npm/chart.js`.
  - `tablero/app/views/templates/index.html`: encabezado, barra de filtros,
    seis indicadores, las siete tarjetas de preguntas con sus `canvas`, la tabla
    de vendedores, las frases de lectura y el pie con la fuente de datos.
  - `tablero/app/static/css/estilos.css`: diseño sobrio (fondo `#F6F7F9`,
    tarjetas blancas con borde y esquinas redondeadas), paleta azul marino
    `#22304C`, terracota `#B4552F`, verde `#2E7D5B` y gris `#5C6B85`, sin
    degradados, sombras fuertes ni emojis; rejilla de dos columnas en portátil,
    una en celular y la pregunta 1 a todo el ancho.
  - `tablero/app/static/js/formato.js`: formato es-CO (punto de miles, coma
    decimal), moneda `R$`, porcentajes, meses en español, fechas y humanización
    de categorías y ciudades.
  - `tablero/app/static/js/api.js`: `fetch` a `/api/filtros` y `/api/datos`,
    lectura de JSON y mensajes de error en español; los parámetros vacíos no se
    envían.
  - `tablero/app/static/js/app.js`: estado de filtros, carga inicial, render de
    los indicadores, los seis gráficos, la tabla y las siete frases calculadas
    con los datos, destrucción de instancias de Chart.js antes de cada
    actualización, sincronización de los filtros con la URL, aviso de carga,
    aviso de error con `aria-live` y tablas de respaldo si el CDN no carga.
- **Qué se ve**: título "Tablero Olist · Marketplace", subtítulo "Ventas,
  entregas y satisfacción · 2016 a 2018" y la fuente "Modelo estrella en
  Supabase"; filtros de año y de estado del cliente con "Todos" y botón "Limpiar
  filtros"; seis indicadores (Ventas con el flete aparte, Pedidos, Ticket
  promedio, Clientes, Calificación promedio y Entregas tardías) con cifra de
  28 px y nombre debajo; las siete preguntas con línea mensual, Pareto de diez
  categorías, barras por estado, anillo de pagos, días y tardanza por mes,
  distribución de calificaciones con los promedios a tiempo y tardío, y tabla de
  los diez vendedores; una frase de lectura bajo cada gráfico y el pie
  "Universidad Fundepos · Técnico en IA Empresarial · Módulo 4" con la fecha de
  `generado_en`.
- **Pruebas reales** con `uv run python tablero/iniciar_local.py` y un navegador
  Chrome sin interfaz controlado con Playwright (la librería se ejecutó con
  `uv run --with playwright`, sin agregarla al proyecto):
  - `GET /` → **200**; `estilos.css`, `formato.js`, `api.js` y `app.js` → **200**;
    Chart.js cargó desde el CDN (`typeof Chart === "function"`).
  - Se ven **6 indicadores** y **7 tarjetas**; se crean **6 gráficos** y la
    instancia total se mantiene en **6** después de cambiar filtros (no se
    acumulan).
  - Sin filtros: ventas **R$ 13.591.643,70**, pedidos **98.666**, ticket
    **R$ 137,75**, clientes **96.096**, calificación **4,10** y tardías
    **8,11 %**; la frase 3 dice "SP concentra el 38,28 % de las ventas…".
  - Año **2018**: ventas **R$ 7.386.050,80**, pedidos **53.775**, frase 1 "El
    mejor mes fue abr 2018…". Año **2018 + SP**: ventas **R$ 2.975.757,23**,
    pedidos **23.741**, frase 3 "SP concentra el 100,00 %…". **Limpiar filtros**
    devuelve los totales generales; todo ocurre sin recargar la página y la URL
    acompaña los filtros (`?anio=2018&estado=SP`).
  - Consola sin mensajes en la carga normal y sin respuestas 4xx/5xx.
  - Error forzado en `/api/datos` (500 genérico interceptado): se ve el aviso
    "No se pudieron obtener los datos del tablero." arriba, las 7 tarjetas y los
    6 indicadores siguen en pie con los últimos datos y la página se recupera al
    limpiar filtros. `/api/datos?anio=2019` responde **400** desde el navegador.
  - CDN de Chart.js bloqueado a propósito: se muestra el aviso y **6 tablas de
    respaldo** con los mismos datos, las siete frases y la tabla de vendedores
    siguen funcionando; no hay solapamientos.
  - Revisión visual a 1366×768 y a 390×844 sin desbordes ni texto cortado.
- **Revisión independiente del agente principal** en el navegador de OpenCode
  (912 px de ancho): 0 errores de consola, 6 gráficos y las 7 tarjetas. Detectó y
  corrigió dos detalles: (1) "Limpiar filtros" se ignoraba si se pulsaba mientras
  la petición seguía en curso y dejaba los desplegables vacíos con datos
  filtrados; ahora el botón se deshabilita junto con los selectores y la nueva
  petición siempre se ejecuta. (2) la tabla de vendedores recortaba la columna
  Ventas en anchos estrechos; ahora usa `table-layout: fixed`, ciudad con elipsis
  y `title`, y cabe sin desbordar. Verificado: 2018 → R$ 7.386.050,80; 2018+SP →
  R$ 2.975.757,23; Limpiar → R$ 13.591.643,70, con selects, URL y cifras
  siempre coherentes, incluida la pulsación rápida durante la carga.
- **Siguiente paso:** no hay subagente pendiente en el plan; queda la prueba
  integral del tablero publicado en Vercel con la variable `DATABASE_URL`.

---

### Entrega 12 — Arranque con doble clic y comprobación del tablero: TERMINADA (2026-12-09)

- **Archivo creado:** `iniciar_tablero.bat` en la raíz del proyecto. Hace
  `cd` a la carpeta del `.bat`, comprueba primero `http://localhost:5000/salud`
  y, si el tablero ya está arriba, solo abre el navegador (no duplica el
  servidor). Si no responde, lanza `uv run python tablero\iniciar_local.py` en
  una ventana propia titulada "Tablero Olist", espera hasta 60 s a que `/salud`
  conteste y, cuando está listo, abre `http://localhost:5000`. Nunca usa `pip`
  ni `python` del sistema.
- **Defectos encontrados y corregidos en la revisión:**
  1. El `.bat` original esperaba con `Invoke-WebRequest` desde PowerShell y
     agotaba el tiempo aunque el servidor ya respondía 200; se sustituyó por
     `curl.exe` (incluido en Windows), que responde en ~1 s.
  2. La pausa entre reintentos usaba `timeout /t 1`, que falla cuando la entrada
     está redirigida ("no es compatible la redirección de entradas"); se cambió
     por `ping -n 2 127.0.0.1`.
- **Comprobaciones con el servidor levantado desde el propio `.bat`:**
  - `GET /salud` → **200** `{"ok":true,"base_datos":"disponible","esquema":"estrella"}`.
  - Página principal: **6 indicadores** con cifras, **7 tarjetas** con las
    preguntas, **7 frases** de lectura calculadas, **6 gráficos** y tabla de
    **10 vendedores**; **0 errores** de consola.
  - Año **2018 + estado SP** desde los desplegables: cambian los **6
    indicadores** (ventas R$ 13.591.643,70 → R$ 2.975.757,23; pedidos 98.666 →
    23.741; ticket R$ 137,75 → R$ 125,34; clientes 96.096 → 23.184;
    calificación 4,10 → 4,20; tardías 8,11 % → 6,82 %), los **6 gráficos**, las
    **7 frases** y la tabla, sin recargar la página.
  - Una sola instancia escuchando en el puerto 5000 tras ejecutar el `.bat` dos
    veces seguidas.
- **Estado:** el tablero queda corriendo en `http://localhost:5000`.

---

### Entrega 13 — Mejoras de responsividad móvil del tablero: TERMINADA (2026-12-16)

- **Ajuste:** en pantallas de celular (≤ 680 px) todo el tablero se muestra en una sola columna: indicadores apilados, tarjetas de preguntas una tras otra y la media satisfacción reorganizada. Anteriormente los indicadores se mostraban en dos columnas hasta 420 px, lo que podía quedar ajustado en celulares medios.
- **Ajuste:** ningún texto sale de su tarjeta en celular. Se añadieron `overflow-wrap: anywhere` y `word-break: break-all` a las cifras, y la tabla de vendedores dejó de usar anchos de columna fijos en celular para que las cifras se ajusten con scroll horizontal contenido dentro de la tarjeta (no desbordan). Ciudad con `title` para leer el nombre completo al pasar el ratón.
- **Archivo modificado:** `tablero/app/static/css/estilos.css` (sección `@media (max-width: 680px)`). No se tocaron rutas, modelos, controladores ni plantillas HTML.
- **Comprobaciones:**
  - `GET /salud` → 200; `/` → 200 con 6 indicadores, 7 tarjetas, 7 frases y 6 gráficos.
  - Año 2018 + estado SP: cambian los 6 indicadores, los 6 gráficos, las 7 frases y la tabla sin recargar.
  - 0 errores de consola en carga normal.
  - Simulación de celular 390×844: todo en una columna, sin desbordes ni texto cortado fuera de las tarjetas.
- **Estado:** el tablero queda corriendo en `http://localhost:5000`.
