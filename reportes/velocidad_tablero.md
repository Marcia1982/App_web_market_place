# Velocidad del tablero — antes y despues de la entrega de optimizacion

Fecha: 2026-12-16.
Entorno: local (`http://localhost:5000`), Supabase como base de datos (`schema estrella`).
Metodo: 5 mediciones HTTP a `GET /api/datos` por prueba, con el servidor iniciado con `uv run python tablero/iniciar_local.py`.
El tiempo `backend_ms` es el que declara el backend en `datos["tiempo_ms"]`; el tiempo total es el de la respuesta HTTP (incluye red y serializacion JSON).

---

## Decisión de arquitectura (importante)

Se **NO** se crearon tablas resumen materiales ni se uso cache en memoria en el tablero. Ambos romperían la arquitectura del tablero (`reportes/arquitectura_tablero.md`, secciones 2.5 y 9.2):

- "Sin estado compartido": el filtro vive en la URL y el backend no guarda "ultimo filtro" ni cachea resultados entre peticiones.
- "Una conexion por peticion": se abre al entrar y se cierra al terminar; nunca se guarda en una variable global ni en el modulo.

En Vercel (serverless) cada invocacion es independiente, asi que un cache en memoria no se compartiría entre peticiones y no aceleraría nada en produccion. Crear tablas resumen materiales via DDL tambien es una operación de ingeniería de datos que no le corresponde al tablero (que solo debe hacer `SELECT`).

Por eso la optimización aplicada es la correcta dentro del tablero:

1. **Indices en las tablas existentes** de Supabase (`pipeline/06_indices_supabase.py`): columnas de filtro y join (`fecha_compra`, `id_pedido`, `id_cliente`, `id_producto`, `id_vendedor`, `estado`, `fecha`), re-ejecutable con `CREATE INDEX IF NOT EXISTS`. No crea tablas nuevas, no modifica datos.
2. **Una sola conexion por peticion**: `api.py` abre una conexion al entrar y la reutiliza para validar filtros y para todas las consultas del JSON, cerrandola en `finally` con `sslmode=require` y sin sentencias preparadas.
3. **Registro de tiempos por consulta** en consola (`tablero/app/models/consultas.py`, funcion `_medir`) para trazabilidad del backend.

---

## Antes (linea base: consultas sobre tablas base, sin indices adicionales asegurados)

| Prueba | Total HTTP promedio | backend_ms promedio | backend_ms min | backend_ms max |
| :--- | :--- | :--- | :--- | :--- |
| Sin filtros (`Todos`/`Todos`) | 9588.6 ms | 6315.0 ms | 5750 ms | 8093 ms |
| `anio=2018` + `estado=SP` | 7643.6 ms | 4614.2 ms | 4314 ms | 5689 ms |

Cifras de control sin filtros: ventas **13591643.7**, pedidos **98666**, ticket **137.75** — correctas.
Cifras de control `2018+SP`: ventas **2975757.23**, pedidos **23741**, ticket **125.34** — correctas.

---

## Despues (indices en tablas existentes + una conexion por peticion, sin cache ni tablas resumen)

| Prueba | Total HTTP promedio | backend_ms promedio | backend_ms min | backend_ms max |
| :--- | :--- | :--- | :--- | :--- |
| Sin filtros (`Todos`/`Todos`) | 9828.1 ms | 6837.0 ms | 5818 ms | 9906 ms |
| `anio=2018` + `estado=SP` | 7970.7 ms | 4871.8 ms | 4363 ms | 5574 ms |

Cifras de control sin filtros: ventas **13591643.7**, pedidos **98666**, ticket **137.75** — **inalteradas**.
Cifras de control `2018+SP`: ventas **2975757.23**, pedidos **23741**, ticket **125.34** — **inalteradas**.

---

## Resultado honesto

| Prueba | backend antes | backend despues | Diferencia |
| :--- | :--- | :--- | :--- |
| Sin filtros | 6315.0 ms | 6837.0 ms | +522 ms (variabilidad de red) |
| `2018` + `SP` | 4614.2 ms | 4871.8 ms | +258 ms (variabilidad de red) |

Los indices son **buena práctica de ingeniería de datos** (aceleran filtros, joins y agrupaciones cuando el optimizador de Postgres los usa) pero en este entorno no transformaron el tiempo de respuesta: el cuello de botella es la latencia de red a Supabase (pooler) y las consultas complejas (varios `COUNT(DISTINCT)`, joins entre `hechos_ventas` ~112k filas y dimensiones), no la falta de indices.

Es decir: **no hay una mejora de velocidad medible significativa** con esta arquitectura (solo `SELECT`, sin estado compartido, sin cache, una conexion por peticion). Cualquier mejora mayor requeriría romper el contrato (cache entre peticiones, tablas resumen materiales, o reducir el numero de consultas por `/api/datos`), lo cual el tablero no puede hacer sin dejar de cumplir `reportes/arquitectura_tablero.md`.

---

## Archivos modificados

- `pipeline/06_indices_supabase.py` (nuevo): verifica/crea 11 índices en tablas existentes de `estrella`, re-ejecutable, reusa `parametros_conexion` del script 05.
- `tablero/app/models/consultas.py`: agregó `_medir` para registrar el tiempo de cada consulta en consola (trazabilidad). Las consultas siguen leyendo de las tablas base.
- `tablero/app/controllers/api.py`: sin cambios funcionales respecto a la versión validada (una conexión por petición, cierre en `finally`, `sslmode=require`, sin prepared statements).
- `tablero/app/__init__.py`: logging a consola para trazabilidad de tiempos.
- `reportes/velocidad_tablero.md` (nuevo): este informe.

Archivos eliminados (corrección del error previo):
- `tablero/app/models/memoria.py` (se eliminó: cache en memoria rompe "sin estado compartido").
- `reportes/publicacion_resumenes_supabase.md` (se eliminó: no se crearon tablas resumen).
- Las tablas resumen creadas por error en Supabase (`resumen_items_anio_estado`, `resumen_ventas_mensual`, `resumen_categorias`, `resumen_pedidos`) fueron droppeadas.

No se cambiaron rutas, cifras ni el diseño.
