# Tablero Analítico Olist

Tablero web profesional en Python con Flask y arquitectura MVC que responde **7 preguntas de negocio** sobre el marketplace brasileño Olist. Lee siempre del esquema `estrella` de **Supabase (PostgreSQL)** mediante `DATABASE_URL`, tanto en local como al publicar en Vercel. No lee `olist.duckdb` ni usa DuckDB ni pandas.

---

## ¿Qué resuelve el tablero

| # | Pregunta de negocio |
|---|---------------------|
| 1 | ¿Cuánto vendemos y cómo evolucionan las ventas mes a mes? |
| 2 | ¿Qué categorías concentran las ventas? (Pareto) |
| 3 | ¿En qué estados de Brasil están nuestros clientes? |
| 4 | ¿Cómo pagan los clientes? |
| 5 | ¿Entregamos a tiempo? |
| 6 | ¿Qué tan satisfechos quedan los clientes y cuánto pesa una entrega tardía? |
| 7 | ¿Quiénes son los vendedores que más venden? |

### Definiciones de negocio (obligatorias)
- **Ventas** = suma de `precio` de `estrella.hechos_ventas`. El flete se muestra aparte.
- **Pedidos** = cantidad de `id_pedido` distintos en `hechos_ventas`.
- **Ticket promedio** = ventas dividido entre pedidos.
- **Clientes** = cantidad de `id_cliente_unico` distintos.
- Las preguntas 4, 5 y 6 se calculan **por pedido**: primero se obtienen los `id_pedido` distintos de `hechos_ventas` (con los filtros aplicados) y luego se une con `dim_pedido` (1:1). Nunca se cuenta un pedido dos veces.
- Entrega tardía y días de entrega se calculan solo sobre pedidos que tienen `dias_entrega`.
- Moneda: reales brasileiros (R$). Números con punto para miles y coma para decimales.

### Filtros
- **Año de la compra:** Todos, 2016, 2017, 2018.
- **Estado del cliente:** Todos y cada UF de Brasil.
- Todos los indicadores y gráficos responden a los filtros.

---

## Estructura del repositorio

```
Nuevo_Proyecto_Market_Play/
├── Insumos/                  # Datos de entrada (solo lectura, 8 CSV de Olist). NO se sube a GitHub.
├── olist.duckdb              # Base DuckDB local (crudo, limpio, estrella). NO se sube a GitHub.
├── .env                      # Cadena de conexión a Supabase (DATABASE_URL). NO se sube a GitHub.
├── .gitignore                # Ignora .env, .venv/, __pycache__/, olist.duckdb, Insumos/.
├── README.md                 # Este archivo.
├── AGENTS.md                 # Reglas del proyecto y del tablero.
├── iniciar_tablero.bat       # Inicia el tablero en local con uv run y abre el navegador.
├── pipeline/                 # Scripts del pipeline de datos (01_perfilar ... 06_indices_supabase).
│   ├── 01_perfilar.py
│   ├── 02_limpiar.py
│   ├── 03_validar.py
│   ├── 04_modelar.py
│   ├── 05_publicar_supabase.py
│   └── 06_indices_supabase.py
├── reportes/                 # Informes en Markdown y español.
│   ├── inventario.md
│   ├── bitacora.md
│   ├── reporte_validacion.md
│   ├── publicacion_supabase.md
│   ├── arquitectura_tablero.md
│   ├── plan_de_trabajo.md
│   └── velocidad_tablero.md
└── tablero/                  # Tablero Flask MVC (publicar solo esta carpeta en Vercel).
    ├── api/
    │   └── index.py          # Punto de entrada de Vercel (expone `app = create_app()`).
    ├── app/
    │   ├── __init__.py       # Fábrica create_app con blueprints vistas y api.
    │   ├── controllers/
    │   │   ├── __init__.py
    │   │   ├── api.py        # Rutas: /api/filtros, /api/datos, /salud.
    │   │   └── vistas.py     # Ruta HTML: /.
    │   ├── models/
    │   │   ├── __init__.py
    │   │   ├── db.py         # Conexión de solo lectura a Supabase (sslmode=require).
    │   │   └── consultas.py  # Una función por pregunta de negocio.
    │   ├── views/
    │   │   └── templates/
    │   │       ├── base.html
    │   │       └── index.html
    │   └── static/
    │       ├── css/estilos.css
    │       ├── js/api.js
    │       ├── js/app.js
    │       └── js/formato.js
    ├── iniciar_local.py      # Arranque local en http://localhost:5000.
    ├── requirements.txt      # flask, psycopg2-binary, python-dotenv.
    └── vercel.json           # Configuración de Vercel (rewrites a /api/index).
```

---

## Instalación y ejecución en local

Requisitos: tener instalado [uv](https://github.com/astral-sh/uv).

1. Clonar el repositorio:
   ```bash
   git clone https://github.com/Marcia1982/App_web_market_place.git
   cd App_web_market_place
   ```

2. Crear el archivo `.env` en la **raíz del repositorio** con la variable de conexión a Supabase (no se sube a GitHub):
   ```
   DATABASE_URL=postgresql://usuario:contraseña@host:puerto/base
   ```
   Nunca compartas este archivo. El tablero lo lee con `python-dotenv`.

3. Instalar dependencias del tablero (solo con `uv`, nunca `pip`):
   ```bash
   uv add flask psycopg2-binary python-dotenv
   ```

4. Iniciar el tablero:
   ```bash
   uv run python tablero/iniciar_local.py
   ```
   O bien, en Windows, hacer doble clic en `iniciar_tablero.bat`.

5. Abrir el navegador en: **http://localhost:5000**

El servidor de Flask corre en modo producción (`debug=False`, sin recargador) para no duplicar conexiones a Supabase.

---

## Despliegue en Vercel

Publicar **solo la carpeta `tablero/`** como raíz del proyecto en Vercel.

1. Conectar el repositorio de GitHub en Vercel.
2. Configurar **Root Directory** = `tablero`.
3. Agregar la variable de entorno `DATABASE_URL` en **Settings → Environment Variables** (Production, Preview y Development).
4. Desplegar. Vercel usará `@vercel/python` sobre `tablero/api/index.py`, que expone la variable `app`.

El archivo `tablero/vercel.json` redirige todas las peticiones a `/api/index`:
```json
{
  "rewrites": [
    { "source": "/(.*)", "destination": "/api/index" }
  ]
}
```

---

## Endpoints de la API

Todos devuelven JSON. Los parámetros viajan por query string; nunca se concatena texto del usuario al SQL.

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/` | Renderiza la página HTML del tablero (sin datos incrustados). |
| `GET` | `/api/filtros` | Devuelve años disponibles y estados (UF) de los clientes. |
| `GET` | `/api/datos?anio=2018&estado=SP` | Devuelve todo el JSON del tablero: indicadores y las 7 preguntas. |
| `GET` | `/salud` | Comprueba que la conexión a Supabase funciona (200 si está disponible, 503 si no). |

### Respuesta de `/api/datos` (contrato)
Devuelve 11 llaves raíz: `filtros`, `indicadores`, `ventas_por_mes`, `categorias`, `estados`, `pagos`, `entrega_por_mes`, `satisfaccion`, `vendedores`, `generado_en`, `tiempo_ms`.

Las consultas son **solo lectura** (`SELECT` / `WITH`), parametrizadas con `%s`, una conexión por petición, cerrada siempre al terminar. No se usan sentencias preparadas.

---

## Modelo de datos (esquema `estrella` en Supabase)

El tablero lee de las tablas que ya existen en Supabase, no crea tablas resumen materiales ni modifica datos.

| Tabla | Uso en el tablero |
|-------|-------------------|
| `hechos_ventas` | Ventas, flete, pedidos, categorías, estados, vendedores, serie mensual (grano de ítem). |
| `dim_cliente` | Filtro por estado del cliente y conteo de clientes únicos. |
| `dim_producto` | Categorías (Pareto). |
| `dim_vendedor` | Vendedores que más venden. |
| `dim_fecha` | Serie mensual de ventas (año, mes). |
| `dim_pedido` | Preguntas 4, 5 y 6 (por pedido): tipo de pago, días de entrega, entrega tardía, calificación. |

### Reglas de cálculo clave
- `hechos_ventas` tiene grano de **ítem** (112.650 filas para 98.666 pedidos). Las preguntas 4, 5 y 6 primero obtienen los `id_pedido` distintos y luego se unen 1:1 con `dim_pedido`, evitando duplicar pedidos.
- `dim_cliente` se une 1:1 con `hechos_ventas` por `id_cliente`, por lo que el filtro de estado **no multiplica** filas de hechos.
- 768 pedidos no tienen reseña y 2.965 no tienen `dias_entrega`; no se imputan ceros.

---

## Cifras de control (verificadas)

| Métrica | Valor |
|---------|-------|
| Ventas totales (suma de `precio`) | R$ 13.591.643,70 |
| Flete total | R$ 2.256.599,44 |
| Pedidos (distintos con ítems) | 98.666 |
| Clientes únicos (`id_cliente_unico`) | 96.096 |
| Ticket promedio | R$ 137,75 |
| Mes de mayor venta | 2017-11 → R$ 1.010.271,37 |
| Primera categoría | `beleza_saude` (health_beauty) → R$ 1.258.681,34 |
| Primer estado | SP → R$ 5.202.955,05 (38,28 %) |
| Pedidos con tarjeta de crédito | 75,49 % |
| Calificación promedio | 4,10 |
| Entregas tardías | 8,11 % (sobre pedidos con `dias_entrega`) |
| Días promedio de entrega | 12,50 |

Ventas con filtro `anio=2018`: **R$ 7.386.050,80** (53.775 pedidos).

---

## Reglas del proyecto

- `Insumos/` es **solo lectura**: nunca se modifica.
- Los scripts van en `pipeline/` y los informes en `reportes/`.
- Las librerías se instalan **solo con `uv add`**; los scripts se ejecutan con **`uv run`**. Nunca se usa `pip`.
- Los nombres de tablas y columnas de los esquemas limpio y estrella van en **español, minúsculas y sin tildes**.
- Nunca se borran filas sin dejarlo escrito en `reportes/bitacora.md`.
- Cada script de `pipeline` es re-ejecutable sin fallar (`CREATE OR REPLACE`).
- Los informes se guardan en `reportes/` en formato Markdown y en español.

### Secretos y conexión a Supabase
- La cadena de conexión está en `.env` (variable `DATABASE_URL`). **Nunca** se escribe en el código, los reportes ni el chat.
- `.env`, `olist.duckdb` e `Insumos/` **nunca se suben a GitHub** (están en `.gitignore`).
- Toda conexión a Supabase usa `sslmode=require`, se abre para la consulta y se cierra al terminar.

---

## Reportes

La carpeta `reportes/` contiene los informes generados en Markdown y español:
- `inventario.md` — conteos y hallazgos de los CSV de entrada.
- `bitacora.md` — registro de filas borradas o transformadas en la limpieza.
- `reporte_validacion.md` — reglas de negocio validadas sobre las capas limpio y estrella.
- `publicacion_supabase.md` — estado de la publicación del modelo estrella en Supabase.
- `arquitectura_tablero.md` — contrato JSON, rutas y diccionario de datos del tablero.
- `plan_de_trabajo.md` — estado de las 11 entregas del proyecto.
- `velocidad_tablero.md` — medición de tiempos antes y después de la optimización.

---

## Licencia y créditos

Proyecto desarrollado como parte del módulo de Técnico en IA Empresarial, Universidad Fundepos. Los datos provienen del dataset público Olist (Brazilian E-Commerce Public Dataset by Olist).
