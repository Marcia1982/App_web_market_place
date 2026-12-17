# Arquitectura del tablero analítico Olist

Preparado por: arquitecto del tablero.
Fecha: 2026-12-09.
Fuentes: `AGENTS.md` completo (la sección **"Tablero analítico Olist"** tiene
prioridad sobre "Aplicación del pipeline"), `reportes/plan_de_trabajo.md`,
`reportes/modelo_estrella.md`, `reportes/inventario.md` y la verificación del
esquema `estrella` en Supabase del 2026-12-09.

Este documento solo decide la organización del código y el contrato entre
backend y frontend. **No contiene lógica, SQL, plantillas ni estilos.** El
backend llena `models/` y `controllers/`; el frontend llena `views/templates/` y
`static/`.

---

## 1. Resumen

El tablero es una aplicación Flask con arquitectura MVC que responde 7 preguntas
de negocio leyendo **siempre** del esquema `estrella` de Supabase (PostgreSQL)
mediante `DATABASE_URL`. No lee `olist.duckdb`, no usa DuckDB ni pandas y no
lleva agentes de IA.

- **Modelo:** `app/models/db.py` (conexión y consulta de solo lectura) y
  `app/models/consultas.py` (una función por pregunta de negocio).
- **Controlador:** `app/controllers/vistas.py` (página HTML) y
  `app/controllers/api.py` (rutas JSON).
- **Vista:** `app/views/templates/` (HTML) y `app/static/` (CSS y JS).
- **Arranque local:** `iniciar_local.py` en `http://localhost:5000`.
- **Arranque en Vercel:** `api/index.py`, que importa `create_app` y expone la
  variable `app`.

La página se renderiza una vez y **todos los datos llegan por `fetch`** desde
`/api/datos`; los filtros se piden a `/api/filtros`. No hay estado compartido
entre peticiones ni conexiones globales.

---

## 2. Principios de diseño

1. **MVC estricto.** Ninguna ruta arma SQL ni formatea cifras; ninguna consulta
   conoce Flask; ninguna plantilla calcula indicadores.
2. **Una conexión por petición.** Se abre al entrar a la petición, se usa y se
   cierra en `finally`; nunca se guarda en una variable global ni en el módulo.
   En Vercel cada invocación es independiente y no hay estado en memoria.
3. **Solo lectura.** Únicamente `SELECT` (incluido `WITH ... SELECT`)
   parametrizado. Nunca se concatena texto del usuario en el SQL: los valores
   viajan como parámetros.
4. **Sin sentencias preparadas.** No se usa `PREPARE`, ni `cursor(prepare=True)`,
   ni caché de planes. El binding de parámetros de psycopg2 es sustitución
   segura en cliente, no una sentencia preparada en el servidor.
5. **Sin estado compartido.** El filtro vive en la URL (`?anio=&estado=`) y en el
   navegador. El backend no guarda "último filtro" ni cachea resultados entre
   peticiones.
6. **Contrato único.** `GET /api/datos` devuelve **todo** en un solo JSON:
   indicadores y las 7 preguntas. El frontend no llama una ruta por pregunta.
7. **Moneda y formato en la vista.** El backend entrega números JSON; el
   frontend los muestra en reales brasileños (`R$`), con punto de miles y coma
   decimal, y los porcentajes con coma decimal.
8. **Secretos fuera del código.** `DATABASE_URL` solo se lee del entorno; nunca
   se escribe en el repositorio, en los informes, en los logs ni en una
   respuesta HTTP.
9. **Despliegue autocontenido.** Solo se publica la carpeta `tablero/`; la raíz
   del proyecto en Vercel es esa carpeta.

---

## 3. Estructura de carpetas

### 3.1 Árbol exacto

```text
tablero/                          <- raíz del proyecto en Vercel
├── app/
│   ├── __init__.py               (vacío)  fábrica create_app
│   ├── models/
│   │   ├── __init__.py           (vacío)  marcador de paquete
│   │   ├── db.py                 (vacío)  conexión a Supabase
│   │   └── consultas.py          (vacío)  una función por pregunta
│   ├── controllers/
│   │   ├── __init__.py           (vacío)  marcador de paquete
│   │   ├── vistas.py             (vacío)  ruta HTML
│   │   └── api.py                (vacío)  rutas JSON
│   ├── views/
│   │   └── templates/            (carpeta vacía; la llena el frontend)
│   └── static/
│       ├── css/                  (carpeta vacía; la llena el frontend)
│       └── js/                   (carpeta vacía; la llena el frontend)
├── api/
│   └── index.py                  (vacío)  entrada de Vercel
├── iniciar_local.py              (vacío)  entrada local
├── requirements.txt              (3 líneas) dependencias de Vercel
└── vercel.json                   (JSON válido) configuración de Vercel
```

Creado por el arquitecto el 2026-12-09: **10 carpetas** (incluida `tablero/`),
**9 archivos vacíos de 0 bytes** y **2 archivos de configuración no vacíos**
justificados en §13 (`requirements.txt` y `vercel.json`).

`app/models/__init__.py` no figuraba en la lista de `AGENTS.md`, pero se crea
vacío porque `models` y `controllers` son paquetes Python y el backend los
importa como `app.models.db` y `app.controllers.api`.

### 3.2 Mapa de archivos y responsabilidad

| Archivo | Capa | Responsabilidad | No debe hacer |
| --- | --- | --- | --- |
| `tablero/app/__init__.py` | Aplicación | Definir `create_app()`: crear la app Flask, fijar `template_folder` y `static_folder` absolutos, registrar los blueprints de `controllers`, cargar `.env` si existe. | Consultar la base, armar SQL, llamar `app.run()` al importarse. |
| `tablero/app/models/db.py` | Modelo | Única puerta a Supabase: leer `DATABASE_URL`, abrir **una conexión por petición** con `sslmode=require`, ejecutar un `SELECT` parametrizado y devolver filas como diccionarios, cerrar siempre la conexión, verificar salud. | Conocer Flask fuera de `g`/`current_app`, decidir reglas de negocio, imprimir la cadena. |
| `tablero/app/models/consultas.py` | Modelo | Una función por bloque del contrato: filtros, indicadores, ventas por mes, categorías (Pareto), estados, pagos, entrega por mes, satisfacción y vendedores; más un orquestador que compone el JSON. | Formatear moneda, devolver HTML, leer parámetros HTTP. |
| `tablero/app/controllers/__init__.py` | Controlador | Marcador de paquete; puede exportar los blueprints para registrarlos. | Lógica de negocio. |
| `tablero/app/controllers/vistas.py` | Controlador | `GET /`: renderizar la plantilla `index.html` con el contexto mínimo. | Consultar la base, calcular indicadores. |
| `tablero/app/controllers/api.py` | Controlador | `GET /api/filtros`, `GET /api/datos` y `GET /salud`: leer y validar parámetros, llamar al modelo, mapear errores a códigos HTTP y `jsonify`. | Armar SQL, formatear R$, interpretar reglas de negocio. |
| `tablero/app/views/templates/` | Vista | `base.html` (esqueleto, metadatos, enlaces a CSS/JS) e `index.html` (filtros, indicadores, 7 secciones). | Consultar la base o calcular agregados. |
| `tablero/app/static/css/` | Vista | `estilos.css`: diseño sobrio, legible a 1366×768, sin dependencias de internet. | Contener lógica de datos. |
| `tablero/app/static/js/` | Vista | `tablero.js` (filtros, `fetch`, estados de carga y error, formato R$) y `graficos.js` (gráficos sin CDN). | Armar SQL o duplicar reglas de negocio. |
| `tablero/api/index.py` | Entrada | Añadir la raíz `tablero/` a `sys.path`, importar `create_app` y exponer `app = create_app()`. | Ejecutar un servidor local. |
| `tablero/iniciar_local.py` | Entrada | Leer `.env` de la raíz del repo y ejecutar `create_app()` en `127.0.0.1:5000`, sin recargador. | Contener lógica de negocio. |
| `tablero/requirements.txt` | Configuración | Dependencias que Vercel instala: `flask`, `psycopg2-binary`, `python-dotenv`, una por línea. | Incluir `duckdb`, `pandas` ni nada más. |
| `tablero/vercel.json` | Configuración | Declarar `api/index.py` como función `@vercel/python`, incluir `app/**` en el paquete y enrutar todas las peticiones a la función. | Declarar rutas que no existan. |

Los archivos de `views/templates/`, `static/css/` y `static/js/` **no se crean
desde la arquitectura**: los escribe el frontend. Nombres reservados:
`base.html`, `index.html`, `estilos.css`, `tablero.js` y `graficos.js`.

### 3.3 Blueprints y nombres de endpoint

| Blueprint | Archivo | Endpoints |
| --- | --- | --- |
| `vistas` (sin prefijo) | `controllers/vistas.py` | `vistas.index` → `/` |
| `api` (sin prefijo) | `controllers/api.py` | `api.filtros` → `/api/filtros`; `api.datos` → `/api/datos`; `api.salud` → `/salud` |

`app/__init__.py` configura las carpetas con rutas absolutas derivadas de
`__file__` (`template_folder="views/templates"`, `static_folder="static"`,
`static_url_path="/static"`) para que funcionen igual en local y en Vercel.

---

## 4. Entornos: local y Vercel

### 4.1 Local (Windows, `uv`)

- Comando: `uv run python tablero/iniciar_local.py` desde la raíz del repo.
- `iniciar_local.py` resuelve la raíz del repo con `Path(__file__).resolve().parent.parent`
  y carga `../.env` **antes** de crear la app; luego ejecuta en
  `http://localhost:5000` (`host=127.0.0.1`, `port=5000`, `debug=False`,
  `use_reloader=False` para no duplicar conexiones).
- `DATABASE_URL` vive en el `.env` de la **raíz del repo** (nunca dentro de
  `tablero/`). El archivo ya está en `.gitignore` y no se publica.
- Si se ejecuta desde dentro de `tablero/` (`uv run python iniciar_local.py`),
  igual funciona, porque las rutas se calculan desde `__file__` y no desde el
  directorio actual.
- `db.py` también intenta `../.env` (raíz del repo) al importarse, sin fallar si
  no existe: en Vercel la variable viene del entorno.

### 4.2 Vercel

- **Root Directory del proyecto en Vercel: `tablero`.** Todo lo necesario para
  publicar está dentro de esa carpeta; no se suben `Insumos/`,
  `olist.duckdb`, `pipeline/`, `app/` ni los informes.
- `vercel.json` usa el builder `@vercel/python` sobre `api/index.py`, incluye
  `app/**` en el paquete de la función y redirige `/(.*)` a esa función.
- `api/index.py`: inserta `Path(__file__).resolve().parent.parent` (la carpeta
  `tablero/`) en `sys.path`, importa `create_app` desde `app` y define
  `app = create_app()`. No llama a `app.run()`.
- `DATABASE_URL` se configura en **Vercel → Settings → Environment Variables**
  para Production, Preview y Development. No se sube `.env` ni se escribe la
  cadena en `vercel.json`, `requirements.txt` o el código.
- Dependencias: Vercel instala solo `requirements.txt` (Flask, psycopg2-binary,
  python-dotenv). No hay `pyproject.toml` dentro de `tablero/`.
- Las plantillas y los estáticos viajan dentro de `app/**` y Flask los sirve; no
  se usa la CDN de Vercel para `/static`.

### 4.3 Diferencias controladas

| Tema | Local | Vercel |
| --- | --- | --- |
| Origen de `DATABASE_URL` | `.env` de la raíz del repo | Environment Variables |
| Servidor | `iniciar_local.py` + Flask | Función `api/index.py` |
| Estado en memoria | Ninguno | Ninguno |
| Conexión por petición | Sí | Sí (una por invocación) |

---

## 5. Rutas de Flask

| Método | Ruta | Endpoint | Entrada | Entrega | Códigos |
| --- | --- | --- | --- | --- | --- |
| GET | `/` | `vistas.index` | Nada | HTML `index.html` (sin datos) | 200 |
| GET | `/api/filtros` | `api.filtros` | Nada | JSON con años y estados disponibles | 200, 500 |
| GET | `/api/datos` | `api.datos` | `anio` y `estado` opcionales por query string | JSON único con indicadores y las 7 preguntas | 200, 400, 500 |
| GET | `/salud` | `api.salud` | Nada | JSON con el estado de la conexión | 200, 503 |

`/static/<ruta>` lo sirve Flask automáticamente; no se implementa a mano.

### 5.1 `GET /`

- Renderiza `index.html` con contexto mínimo: `titulo = "Tablero Olist"` y
  `moneda = "BRL"`. **No consulta la base**: si Supabase está caído, la página
  igual carga y el error se muestra al pedir los datos.
- El HTML incluye los filtros vacíos, las tarjetas de indicadores y las 7
  secciones; el JS pide `/api/filtros` y luego `/api/datos`.
- Si la plantilla no existe (etapa de frontend sin terminar), Flask devuelve su
  error 500 de plantilla; no se define una página de respaldo.

### 5.2 `GET /api/filtros`

Respuesta 200:

```json
{
  "anios": [2016, 2017, 2018],
  "estados": ["AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO"],
  "moneda": "BRL"
}
```

- `anios`: años distintos con ventas en `hechos_ventas.fecha_compra`, enteros,
  ascendentes.
- `estados`: UF distintas de `dim_cliente.estado`, orden alfabético.
- No incluye "Todos": el frontend agrega la opción con valor vacío.
- Si falla la base: 500 con el error genérico de §9.

### 5.3 `GET /api/datos`

Parámetros opcionales (query string):

| Parámetro | Tipo | Valores | Ausente/vacío | Inválido |
| --- | --- | --- | --- | --- |
| `anio` | entero | 2016, 2017, 2018 (los que devuelve `/api/filtros`) | significa "Todos" | **400** |
| `estado` | texto | UF de 2 letras de `dim_cliente.estado`, sin distinguir mayúsculas | significa "Todos" | **400** |

Reglas de validación (decididas, no negociables):

- Se recortan espacios y `estado` se pasa a mayúsculas antes de validar.
- `anio` debe ser un entero exacto dentro de la lista de años disponibles; se
  rechazan `2017.5`, `abc`, `2019` o `0`.
- `estado` debe existir en la lista de estados disponibles; se rechaza `XX` o
  `S`.
- Si un parámetro llega repetido (`?anio=2017&anio=2018`) → **400**.
- Parámetro desconocido (`?foo=1`) se **ignora** sin error.
- Cualquier 400 devuelve cuerpo JSON con `error.codigo = "parametro_invalido"`,
  el campo culpable y un mensaje en español; nunca detalles internos.

La respuesta 200 es el objeto completo de §6. Si falla la base → **500** con
mensaje genérico. Si no hay datos para el filtro, se devuelve 200 con ceros,
listas vacías o `null` según §6, nunca 404.

### 5.4 `GET /salud`

- 200: `{"ok": true, "base_datos": "disponible", "esquema": "estrella", "verificado_en": "2026-12-09T20:15:03Z"}`.
- 503: `{"ok": false, "base_datos": "no_disponible", "mensaje": "No se pudo conectar con la base de datos."}`.
- Comprueba con una consulta mínima de solo lectura (por ejemplo, contar una
  fila de una dimensión) y cierra la conexión.
- **Nunca** devuelve host, usuario, base, contraseña, `DATABASE_URL`, mensaje de
  psycopg2 ni traza.

---

## 6. Contrato del JSON de `/api/datos`

### 6.1 Convenciones

- Todas las llaves y valores están en español, minúsculas y sin tildes.
- Los importes son números JSON (no cadenas), redondeados a 2 decimales. El
  frontend aplica `R$` y el formato `1.234.567,89`.
- Los porcentajes son números entre 0 y 100 con 2 decimales; el frontend agrega
  `%`.
- Los promedios y días llevan 2 decimales.
- Los conteos son enteros.
- `anio` y `estado` en la respuesta son los filtros aplicados o `null` si es
  "Todos".
- Las listas respetan el orden descrito (ventas descendentes, meses
  ascendentes); el frontend no reordena salvo para mostrar.
- `null` solo aparece donde el contrato lo permite (promedios sin datos).
- Los colores, etiquetas y formatos no viajan en el JSON.

### 6.2 Ejemplo completo

Ejemplo **sin filtros** (`Todos` / `Todos`). Las cifras de `indicadores`
coinciden con la base publicada (ventas 13.591.643,70; flete 2.256.599,44;
98.666 pedidos con ítems); las listas largas están **recortadas a 2 o 3 filas**
para el documento y sus valores internos son **ilustrativos**, porque en la
respuesta real vienen completas (10 categorías, 10 estados, todas las formas de
pago, los 26 meses, 10 vendedores y las 5 calificaciones).

```json
{
  "filtros": {
    "anio": null,
    "estado": null
  },
  "indicadores": {
    "ventas": 13591643.70,
    "flete": 2256599.44,
    "pedidos": 98666,
    "ticket_promedio": 137.75,
    "clientes": 96096,
    "calificacion_promedio": 4.09,
    "porcentaje_entrega_tardia": 8.11
  },
  "ventas_por_mes": [
    {
      "anio": 2017,
      "mes": 1,
      "etiqueta": "2017-01",
      "ventas": 1051234.56,
      "flete": 176543.21,
      "pedidos": 7800
    },
    {
      "anio": 2017,
      "mes": 2,
      "etiqueta": "2017-02",
      "ventas": 942110.30,
      "flete": 158002.44,
      "pedidos": 7012
    }
  ],
  "categorias": [
    {
      "categoria": "cama_mesa_banho",
      "categoria_ingles": "bed_bath_table",
      "ventas": 1712345.67,
      "pedidos": 12450,
      "porcentaje": 12.60,
      "porcentaje_acumulado": 12.60
    },
    {
      "categoria": "beleza_saude",
      "categoria_ingles": "health_beauty",
      "ventas": 1587654.32,
      "pedidos": 11980,
      "porcentaje": 11.68,
      "porcentaje_acumulado": 24.28
    },
    {
      "categoria": "esporte_lazer",
      "categoria_ingles": "sports_leisure",
      "ventas": 1420011.10,
      "pedidos": 11010,
      "porcentaje": 10.45,
      "porcentaje_acumulado": 34.73
    }
  ],
  "estados": [
    {
      "estado": "SP",
      "clientes": 41234,
      "pedidos": 42110,
      "ventas": 4876543.21,
      "porcentaje_ventas": 35.88
    },
    {
      "estado": "RJ",
      "clientes": 12876,
      "pedidos": 13002,
      "ventas": 1701234.56,
      "porcentaje_ventas": 12.52
    },
    {
      "estado": "MG",
      "clientes": 11543,
      "pedidos": 11688,
      "ventas": 1512345.67,
      "porcentaje_ventas": 11.13
    }
  ],
  "pagos": [
    {
      "tipo": "credit_card",
      "pedidos": 72940,
      "porcentaje": 73.93
    },
    {
      "tipo": "boleto",
      "pedidos": 18789,
      "porcentaje": 19.04
    },
    {
      "tipo": "voucher",
      "pedidos": 5342,
      "porcentaje": 5.41
    },
    {
      "tipo": "debit_card",
      "pedidos": 1508,
      "porcentaje": 1.53
    },
    {
      "tipo": "not_defined",
      "pedidos": 86,
      "porcentaje": 0.09
    },
    {
      "tipo": "sin_pago",
      "pedidos": 1,
      "porcentaje": 0.00
    }
  ],
  "entrega_por_mes": [
    {
      "anio": 2017,
      "mes": 1,
      "etiqueta": "2017-01",
      "dias_promedio": 12.45,
      "porcentaje_tardio": 7.93,
      "pedidos_con_entrega": 7640
    },
    {
      "anio": 2017,
      "mes": 2,
      "etiqueta": "2017-02",
      "dias_promedio": 13.02,
      "porcentaje_tardio": 9.41,
      "pedidos_con_entrega": 6900
    }
  ],
  "satisfaccion": {
    "distribucion": [
      {"calificacion": 1, "pedidos": 11250, "porcentaje": 11.49},
      {"calificacion": 2, "pedidos": 3170, "porcentaje": 3.24},
      {"calificacion": 3, "pedidos": 8030, "porcentaje": 8.20},
      {"calificacion": 4, "pedidos": 18880, "porcentaje": 19.29},
      {"calificacion": 5, "pedidos": 56568, "porcentaje": 57.78}
    ],
    "promedio": 4.09,
    "promedio_a_tiempo": 4.15,
    "promedio_tardia": 2.61,
    "pedidos_con_calificacion": 97898,
    "pedidos_a_tiempo": 87900,
    "pedidos_tardia": 7650
  },
  "vendedores": [
    {
      "id_vendedor": "1f50f920c3a1d4e5f6a7b8c9d0e1f2a3",
      "ciudad": "sao paulo",
      "estado": "SP",
      "ventas": 58012.34,
      "pedidos": 230
    },
    {
      "id_vendedor": "2b61a830d4b2e5f6a7b8c9d0e1f2a3b4",
      "ciudad": "curitiba",
      "estado": "PR",
      "ventas": 41230.10,
      "pedidos": 187
    }
  ],
  "generado_en": "2026-12-09T20:15:03Z",
  "tiempo_ms": 412
}
```

### 6.3 Tipos por bloque

| Llave | Tipo | Detalle |
| --- | --- | --- |
| `filtros.anio` | `integer \| null` | 2016/2017/2018 o `null` = Todos |
| `filtros.estado` | `string(2) \| null` | UF o `null` = Todos |
| `indicadores.ventas` | `number` | Suma de `hechos_ventas.precio`, 2 decimales |
| `indicadores.flete` | `number` | Suma de `hechos_ventas.flete`, 2 decimales |
| `indicadores.pedidos` | `integer` | `id_pedido` distintos en hechos filtrados |
| `indicadores.ticket_promedio` | `number` | ventas / pedidos; 0.00 si pedidos = 0 |
| `indicadores.clientes` | `integer` | `id_cliente_unico` distintos vía `dim_cliente` |
| `indicadores.calificacion_promedio` | `number \| null` | Promedio de `dim_pedido.calificacion` no nula |
| `indicadores.porcentaje_entrega_tardia` | `number \| null` | Tardíos / pedidos con `dias_entrega` × 100 |
| `ventas_por_mes[]` | `array<objeto>` | `anio` int, `mes` int 1–12, `etiqueta` string `AAAA-MM`, `ventas` number, `flete` number, `pedidos` int |
| `categorias[]` | `array<objeto>` | `categoria` string, `categoria_ingles` string, `ventas` number, `pedidos` int, `porcentaje` number, `porcentaje_acumulado` number; máximo 10, orden ventas desc |
| `estados[]` | `array<objeto>` | `estado` string, `clientes` int, `pedidos` int, `ventas` number, `porcentaje_ventas` number; máximo 10, orden ventas desc |
| `pagos[]` | `array<objeto>` | `tipo` string, `pedidos` int, `porcentaje` number; orden pedidos desc, incluye `sin_pago` |
| `entrega_por_mes[]` | `array<objeto>` | `anio` int, `mes` int, `etiqueta` string, `dias_promedio` number, `porcentaje_tardio` number, `pedidos_con_entrega` int; meses ascendentes |
| `satisfaccion.distribucion[]` | `array<objeto>` | 5 elementos fijos, `calificacion` 1–5 asc, `pedidos` int, `porcentaje` number |
| `satisfaccion.promedio` | `number \| null` | Promedio general de calificaciones |
| `satisfaccion.promedio_a_tiempo` | `number \| null` | Promedio con `entrega_tardia = false` y `dias_entrega` no nula |
| `satisfaccion.promedio_tardia` | `number \| null` | Promedio con `entrega_tardia = true` |
| `satisfaccion.pedidos_con_calificacion` | `integer` | Pedidos filtrados con calificación no nula |
| `satisfaccion.pedidos_a_tiempo` | `integer` | Con `dias_entrega` no nula y `entrega_tardia = false` |
| `satisfaccion.pedidos_tardia` | `integer` | Con `dias_entrega` no nula y `entrega_tardia = true` |
| `vendedores[]` | `array<objeto>` | `id_vendedor` string, `ciudad` string, `estado` string, `ventas` number, `pedidos` int; máximo 10, orden ventas desc |
| `generado_en` | `string` | ISO 8601 UTC de la respuesta |
| `tiempo_ms` | `integer` | Milisegundos que tardó el backend en armar el JSON |

Notas del contrato:

- `porcentaje_entrega_tardia` usa como denominador los pedidos **con
  `dias_entrega`**, no todos los pedidos (regla de `AGENTS.md`). Por eso
  `indicadores.pedidos` puede ser mayor que ese denominador.
- `calificacion_promedio` y los promedios de satisfacción son `null` si no hay
  calificaciones en el filtro; el frontend muestra "Sin datos".
- `entrega_por_mes[].dias_promedio` y `porcentaje_tardio` pueden ser `null` si
  un mes no tiene pedidos comparables; el frontend deja un hueco, no un cero.
- Las listas vacías son válidas (filtro sin datos): `[]` y los conteos en 0.
- `pagos` siempre incluye `sin_pago` si existe el pedido sin pago en el filtro;
  su tipo no se traduce en el backend.

---

## 7. Diccionario de datos por pregunta

Filtros comunes a **todos** los bloques:

- **Año:** `hechos_ventas.fecha_compra` (o `dim_fecha.anio` unido 1:1 por
  `dim_fecha.fecha = hechos_ventas.fecha_compra`). `null` = sin filtro.
- **Estado del cliente:** `dim_cliente.estado`, uniendo `hechos_ventas.id_cliente`
  con `dim_cliente.id_cliente`. La unión es 1:1 (clave única de la dimensión), así
  que **no multiplica filas de hechos**. `null` = sin filtro.
- Los filtros se aplican **antes** de agregar, en todos los bloques.

### 7.1 Pregunta 1 — ventas y evolución mensual

| Uso | Tablas | Columnas | Agregación |
| --- | --- | --- | --- |
| Indicadores base | `hechos_ventas` (+ `dim_cliente` si hay estado) | `precio`, `flete`, `id_pedido`, `fecha_compra` | `sum(precio)`, `sum(flete)`, `count(distinct id_pedido)` |
| Ticket | El resultado anterior | — | ventas / pedidos (0.00 si pedidos = 0) |
| Clientes | `hechos_ventas` + `dim_cliente` | `dim_cliente.id_cliente_unico` | `count(distinct id_cliente_unico)` |
| Serie mensual | `hechos_ventas` + `dim_fecha` (+ `dim_cliente`) | `dim_fecha.anio`, `dim_fecha.mes`, `precio`, `flete`, `id_pedido` | Agrupar por año y mes; `sum(precio)`, `sum(flete)`, `count(distinct id_pedido)` |

- La serie se ordena por año y mes ascendentes y **solo incluye meses con
  ventas**; no se rellenan meses vacíos.
- 2016 y fines de 2018 son escasos: el frontend debe mostrarlo, no ocultarlo.
- `pedidos` del indicador y la suma de la serie no tienen por qué coincidir mes a
  mes con nada externo; el total sí es el mismo conjunto filtrado.

### 7.2 Pregunta 2 — categorías (Pareto)

| Tablas | Columnas | Agregación |
| --- | --- | --- |
| `hechos_ventas` + `dim_producto` (+ `dim_cliente` si hay estado) | `dim_producto.categoria`, `dim_producto.categoria_ingles`, `precio`, `id_pedido` | Agrupar por `categoria` y `categoria_ingles`; `sum(precio)`, `count(distinct id_pedido)` |

- Se ordena por ventas descendentes sobre **todas** las categorías.
- Se devuelven las **10 primeras**.
- `porcentaje` = ventas de la categoría / ventas totales del filtro × 100.
- `porcentaje_acumulado` se calcula sobre el ranking completo y se recorta a 10
  (ver §8.1).
- `sin_categoria` es una categoría válida y participa del ranking.

### 7.3 Pregunta 3 — estados de los clientes

| Tablas | Columnas | Agregación |
| --- | --- | --- |
| `hechos_ventas` + `dim_cliente` | `dim_cliente.estado`, `dim_cliente.id_cliente_unico`, `precio`, `id_pedido` | Agrupar por `estado`; `sum(precio)`, `count(distinct id_pedido)`, `count(distinct id_cliente_unico)` |

- Orden por ventas descendentes; se devuelven los **10 primeros**.
- `porcentaje_ventas` = ventas del estado / ventas totales del filtro × 100.
- El filtro de estado, si se aplica, deja un solo estado en la lista.

### 7.4 Pregunta 4 — cómo pagan los clientes

| Tablas | Columnas | Agregación |
| --- | --- | --- |
| Subconsulta de pedidos + `dim_pedido` | `id_pedido` distintos, `dim_pedido.tipo_pago_principal` | Agrupar por tipo; `count(*)` de pedidos |

- **Se calcula por pedido**: primero se obtienen los `id_pedido` distintos de
  `hechos_ventas` con los filtros (incluido el estado vía `dim_cliente`) y luego
  se une con `dim_pedido` por `id_pedido` (1:1). Nunca se une `dim_pedido`
  directo a los ítems.
- `porcentaje` = pedidos del tipo / total de pedidos del filtro × 100 (ver §8.2).
- Los tipos se muestran tal como están en la base: `credit_card`, `boleto`,
  `voucher`, `debit_card`, `not_defined`, `sin_pago`.

### 7.5 Pregunta 5 — entregas a tiempo

| Uso | Tablas | Columnas | Agregación |
| --- | --- | --- | --- |
| Indicador de tardanza | Subconsulta de pedidos + `dim_pedido` | `dias_entrega`, `entrega_tardia` | `count(*)` donde `entrega_tardia`; dividir entre pedidos con `dias_entrega` |
| Serie mensual | Subconsulta con `fecha_compra` + `dim_pedido` | `fecha_compra`, `dias_entrega`, `entrega_tardia` | Agrupar por año/mes de compra; `avg(dias_entrega)`, porcentaje de tardíos, `count(*)` con `dias_entrega` |

- **Solo pedidos con `dias_entrega` no nula.** `entrega_tardia` es falso cuando
  faltan fechas; usarlo sin restringir a `dias_entrega` no nula contaría como "a
  tiempo" pedidos sin dato. Prohibido.
- El mes es el de **compra**, no el de entrega (`dim_pedido` no guarda
  `fecha_compra`; la subconsulta de pedidos conserva la fecha de compra del
  pedido).
- `porcentaje_tardio` = tardíos / pedidos con `dias_entrega` del mes × 100.

### 7.6 Pregunta 6 — satisfacción y peso de la entrega tardía

| Uso | Tablas | Columnas | Agregación |
| --- | --- | --- | --- |
| Distribución | Subconsulta de pedidos + `dim_pedido` | `calificacion` | `count(*)` por 1, 2, 3, 4 y 5; porcentaje sobre pedidos con calificación |
| Promedio | Igual | `calificacion` | `avg(calificacion)` |
| A tiempo vs tardía | Igual, restringido a `dias_entrega` no nula | `calificacion`, `entrega_tardia`, `dias_entrega` | `avg(calificacion)` con `entrega_tardia` falso y verdadero, y conteos |

- La distribución siempre trae 5 filas (1 a 5), con 0 si no hay pedidos de esa
  calificación; los porcentajes se calculan sobre pedidos con calificación, no
  sobre todos.
- `promedio_a_tiempo` y `promedio_tardia` solo comparan pedidos con
  `dias_entrega` no nula y `calificacion` no nula.
- Los 768 pedidos sin reseña quedan fuera; no se imputa 0.

### 7.7 Pregunta 7 — vendedores que más venden

| Tablas | Columnas | Agregación |
| --- | --- | --- |
| `hechos_ventas` + `dim_vendedor` (+ `dim_cliente` si hay estado) | `id_vendedor`, `dim_vendedor.ciudad`, `dim_vendedor.estado`, `precio`, `id_pedido` | Agrupar por vendedor; `sum(precio)`, `count(distinct id_pedido)` |

- Orden por ventas descendentes; se devuelven los **10 primeros**.
- `ciudad` y `estado` son los del vendedor (no los del cliente).
- Un vendedor puede aparecer con el mismo `id_vendedor` en varios pedidos; no se
  duplica porque se agrupa.

### 7.8 Resumen de tablas usadas

| Bloque | Tablas | Une por |
| --- | --- | --- |
| `indicadores` | `hechos_ventas`, `dim_cliente` | `id_cliente` |
| `ventas_por_mes` | `hechos_ventas`, `dim_fecha`, `dim_cliente` | `fecha_compra = fecha`, `id_cliente` |
| `categorias` | `hechos_ventas`, `dim_producto`, `dim_cliente` | `id_producto`, `id_cliente` |
| `estados` | `hechos_ventas`, `dim_cliente` | `id_cliente` |
| `pagos` | pedidos distintos de `hechos_ventas`, `dim_pedido`, `dim_cliente` | `id_pedido` |
| `entrega_por_mes` | pedidos distintos de `hechos_ventas`, `dim_pedido`, `dim_cliente` | `id_pedido` |
| `satisfaccion` | pedidos distintos de `hechos_ventas`, `dim_pedido`, `dim_cliente` | `id_pedido` |
| `vendedores` | `hechos_ventas`, `dim_vendedor`, `dim_cliente` | `id_vendedor`, `id_cliente` |

---

## 8. Cálculos especiales

### 8.1 Porcentaje acumulado de Pareto

1. Se agrupan todas las categorías por `categoria` + `categoria_ingles` y se
   calcula su venta.
2. Se ordenan de mayor a menor venta (desempate alfabético por
   `categoria_ingles` para que el resultado sea estable).
3. `porcentaje` de cada una = su venta / venta total del filtro × 100.
4. `porcentaje_acumulado` = suma corrida de los porcentajes **en el orden
   anterior**, calculada sobre el ranking completo, no solo sobre las 10 que se
   devuelven.
5. Se recortan las 10 primeras; el acumulado de la décima es el que se muestra.
6. Los porcentajes se redondean a 2 decimales al final; el acumulado se calcula
   con los valores sin redondear y se redondea al entregar, para que la suma
   mostrada no se desvíe.
7. La suma de los porcentajes de las 10 primeras puede ser menor que 100; es
   correcto (Pareto: pocas categorías concentran la venta).

### 8.2 Porcentaje de pagos sobre pedidos

1. Denominador: **todos** los pedidos distintos del filtro (una fila por
   `id_pedido`), incluido el pedido sin pago (`sin_pago`) y los de tipo
   `not_defined`.
2. Numerador: pedidos cuyo `dim_pedido.tipo_pago_principal` es el tipo de la
   fila.
3. `porcentaje` = numerador / denominador × 100, redondeado a 2 decimales.
4. La suma de todos los porcentajes debe dar 100,00 (tolerancia de redondeo
   0,01). Nunca se divide entre la cantidad de pagos ni entre los ítems.

### 8.3 Preguntas 4, 5 y 6 sin duplicar pedidos

`hechos_ventas` tiene grano de **ítem** (112.650 filas para 98.666 pedidos). Si
se uniera directo con `dim_pedido`, cada pedido se repetiría una vez por ítem y
los conteos, promedios y porcentajes quedarían inflados. Por eso:

1. Primero se obtiene una lista de **pedidos distintos** desde
   `hechos_ventas` con los filtros aplicados (año y estado del cliente), una
   fila por `id_pedido`; si se necesita el mes, se conserva la fecha de compra
   del pedido.
2. Después se une esa lista con `dim_pedido` por `id_pedido` (1:1).
3. Recién entonces se agrupa y se calcula.

Esta regla aplica a `pagos`, `entrega_por_mes`, `satisfaccion` y al indicador
`porcentaje_entrega_tardia`. No aplica a ventas, flete, categorías, estados ni
vendedores, que sí se calculan sobre los ítems.

### 8.4 Otras definiciones fijas

- **Ventas** = suma de `hechos_ventas.precio`. El flete se informa aparte con
  `sum(flete)`. Nunca se suman juntos para "ventas".
- **Pedidos** = `id_pedido` distintos. No se usa `count(*)` de hechos.
- **Ticket promedio** = ventas / pedidos, con 2 decimales; si pedidos = 0, 0.00.
- **Clientes** = `id_cliente_unico` distintos (personas), no `id_cliente`.
- **Entrega tardía** = `dim_pedido.entrega_tardia` verdadero, solo sobre
  `dias_entrega` no nula.
- **Días de entrega** = promedio de `dim_pedido.dias_entrega` no nula.
- **Calificación** = `dim_pedido.calificacion` (1 a 5), sin imputar.
- **Moneda:** reales brasileños; el backend entrega números y el frontend
  formatea `R$ 1.234.567,89`.

---

## 9. Acceso a datos, seguridad y errores

### 9.1 `db.py`

- Lee `DATABASE_URL` del entorno; en local intenta además el `.env` de la raíz
  del repo con python-dotenv (`load_dotenv`, sin sobrescribir lo que ya exista).
- Abre **una conexión por petición** con `sslmode=require` y
  `connect_timeout=10`. La conexión se guarda en `flask.g` y se cierra en el
  `teardown_appcontext`; también se cierra en `finally` dentro de cada consulta.
- No hay conexión global, ni pool propio, ni conexión al importar el módulo.
- Devuelve filas como diccionarios (`RealDictCursor` o equivalente) y convierte
  `Decimal` a número al armar el JSON (redondeo a 2 decimales en el modelo).
- Expone una función de consulta única que rechaza cualquier sentencia que no
  empiece por `SELECT` o `WITH`; los valores siempre van como parámetros
  (`%s`), nunca interpolados.
- Expone una verificación de salud que ejecuta una consulta mínima y no
  propaga el error original.

### 9.2 Prohibiciones

- `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `CREATE`,
  `GRANT` o cualquier escritura.
- Concatenar `anio`, `estado` u otro texto de la URL al SQL.
- Devolver `DATABASE_URL`, usuario, host, contraseña, el mensaje de psycopg2 o
  la traza al navegador.
- Usar DuckDB, pandas o leer `olist.duckdb` desde el tablero.
- Cachear resultados o mantener estado entre peticiones.

### 9.3 Códigos y cuerpos de error

| Caso | Ruta | Código | Cuerpo |
| --- | --- | --- | --- |
| Parámetro inválido | `/api/datos` | 400 | `{"error": {"codigo": "parametro_invalido", "campo": "anio", "mensaje": "El año debe ser 2016, 2017, 2018 o estar vacío."}}` |
| Falla la base | `/api/datos` | 500 | `{"error": {"codigo": "error_base_datos", "mensaje": "No se pudieron obtener los datos del tablero."}}` |
| Falla la base | `/api/filtros` | 500 | El mismo cuerpo genérico |
| Base disponible | `/salud` | 200 | `{"ok": true, "base_datos": "disponible", "esquema": "estrella", "verificado_en": "..."}` |
| Base no disponible | `/salud` | 503 | `{"ok": false, "base_datos": "no_disponible", "mensaje": "No se pudo conectar con la base de datos."}` |
| Ruta API inexistente | `/api/*` | 404 | `{"error": {"codigo": "no_encontrado", "mensaje": "Ruta no encontrada."}}` |

- El detalle real del error se registra solo en el servidor (log), nunca en la
  respuesta.
- Un 500 de `/api/datos` no rompe la página: el JS muestra el mensaje y conserva
  los filtros.
- Los 400 no se registran como error del servidor.

---

## 10. Consumo desde el frontend

1. `GET /` devuelve el HTML; no hay datos incrustados salvo el título.
2. Al cargar, `tablero.js` hace `fetch('/api/filtros')`, llena los dos
   selectores con "Todos" + años + estados y dispara la primera carga de datos.
3. `fetch('/api/datos?anio=...&estado=...')` (parámetros omitidos cuando es
   "Todos") trae el JSON completo; se guarda en memoria del navegador y se
   pintan indicadores, tablas y gráficos.
4. Al cambiar un filtro se repite solo el paso 3, mostrando un estado de carga y
   deshabilitando los selectores mientras llega la respuesta.
5. Formato: `Intl.NumberFormat('pt-BR', {style: 'currency', currency: 'BRL'})`
   para R$ y `Intl.NumberFormat('pt-BR', {minimumFractionDigits: 2})` para
   porcentajes y promedios. Los conteos con separador de miles.
6. Gráficos **sin internet**: SVG/CSS propios o una librería copiada a
   `static/js/`. Prohibido un CDN.
7. Accesibilidad y layout: legible a 1366×768, sin depender solo del color,
   tablas con encabezados y estados de error visibles en español.

La vista no recalcula agregados: si un porcentaje viene del backend, se muestra
tal cual. La única aritmética permitida en el navegador es de formato (redondeo
visual, separadores) y de presentación (anchos de barra).

---

## 11. Responsabilidades y límites entre subagentes

| Subagente | Puede escribir | No puede tocar |
| --- | --- | --- |
| Backend | `app/__init__.py`, `app/models/*`, `app/controllers/*`, `api/index.py`, `iniciar_local.py` | plantillas, CSS, JS, `pipeline/`, `Insumos/`, `olist.duckdb` |
| Frontend | `app/views/templates/*`, `app/static/*` | `models/`, `controllers/`, `pipeline/`, `Insumos/`, `olist.duckdb` |
| Arquitecto | este informe y las carpetas/archivos vacíos | lógica, plantillas, estilos, datos |

El backend no cambia el contrato sin actualizar este documento y avisar al
frontend. El frontend no inventa llaves ni rutas: si falta un dato, se pide al
arquitecto.

---

## 12. Criterios de aceptación del tablero

- `tablero/` existe con la estructura de §3.1 y solo se publica esa carpeta.
- `GET /` carga en `http://localhost:5000` con el backend en marcha.
- `GET /api/filtros` devuelve los años 2016–2018 y las UF reales.
- `GET /api/datos` sin filtros devuelve las 7 preguntas y los 7 indicadores, con
  ventas totales 13.591.643,70 y 98.666 pedidos.
- `GET /api/datos?anio=2017&estado=SP` devuelve el mismo contrato, filtrado y
  coherente (los pedidos de pagos, entrega y satisfacción no se duplican).
- `GET /salud` responde 200 con la base disponible y 503 si se corta la
  conexión, sin exponer la cadena.
- Un parámetro inválido devuelve 400; una caída de base devuelve 500 genérico.
- Ninguna petición deja conexiones abiertas; no hay estado compartido.
- La app no importa `duckdb` ni `pandas`; `requirements.txt` tiene solo las 3
  dependencias acordadas.

---

## 13. Excepciones de archivos no vacíos

Todos los archivos de código, plantilla y estilo quedan en 0 bytes, salvo dos
que deben existir con contenido para que el despliegue sea válido:

1. **`tablero/requirements.txt`** — exactamente tres líneas:
   `flask`, `psycopg2-binary` y `python-dotenv`. Sin versiones fijas, sin
   `duckdb`, sin `pandas` y sin nada más. Vercel lo usa para instalar el
   entorno de la función.
2. **`tablero/vercel.json`** — configuración mínima válida de Vercel para
   Flask: `version: 2`, builder `@vercel/python` sobre `api/index.py`,
   `includeFiles: ["app/**"]` para que plantillas y estáticos viajen con la
   función, y `routes` que envía `/(.*)` a `api/index.py`. No contiene secretos
   ni rutas inexistentes.

Se validó que `vercel.json` es JSON sintácticamente correcto y que los 9
archivos `.py` restantes pesan 0 bytes.

---

## 14. Cifras de referencia (verificadas el 2026-12-09)

| Tabla | Filas |
| --- | ---: |
| `estrella.dim_cliente` | 99.441 |
| `estrella.dim_producto` | 32.951 |
| `estrella.dim_vendedor` | 3.095 |
| `estrella.dim_fecha` | 774 |
| `estrella.dim_pedido` | 99.441 |
| `estrella.hechos_ventas` | 112.650 |
| Suma de `precio` | 13.591.643,70 |
| Suma de `flete` | 2.256.599,44 |
| Pedidos con ítems | 98.666 (99.441 − 775) |
| Clientes únicos (`id_cliente_unico`) | 96.096 |
| Entregas tardías | 7.827 |
| Pedidos sin calificación | 768 |
| Pedidos sin `dias_entrega` | 2.965 |

Estas cifras sirven para conciliar las pruebas del backend y del frontend. El
ejemplo de §6 usa los totales reales y marca como ilustrativas las filas
recortadas de las listas. La cifra de clientes únicos del modelo es **96.096**
(`reportes/inventario.md`); cualquier valor cercano a 96.941 que aparezca en un
borrador es una estimación y no debe usarse en las pruebas.

---

## 15. Pendientes explícitos para backend y frontend

**Backend**

- Crear la app con `create_app()` y registrar los blueprints de §3.3.
- Implementar `db.py` con una conexión por petición y cierre garantizado.
- Implementar las funciones de `consultas.py` con los filtros y las reglas de
  §7 y §8; devolver el JSON de §6 sin formatear moneda.
- Implementar los 400/500/503 de §9.3 y el guardia de solo `SELECT`.
- Probar el contrato completo en local y contra Supabase.

**Frontend**

- Construir `base.html`, `index.html`, `estilos.css`, `tablero.js` y
  `graficos.js` contra §6 y §10.
- Mostrar los 7 indicadores, la serie mensual, el Pareto, el mapa/tabla de
  estados, los pagos, la entrega por mes, la satisfacción y los vendedores.
- Formatear R$ y porcentajes; manejar carga, error y filtros sin datos.
- No usar CDN ni recalcular agregados.
