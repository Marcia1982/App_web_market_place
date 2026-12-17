# Arquitectura de la aplicación del pipeline Olist

- **Fecha:** 2026-12-02
- **Autor:** arquitecto del proyecto (Entrega 5 de 7)
- **Alcance:** define el mapa de archivos, el contrato de rutas de Flask, el modelo de
  ejecución de los scripts, la política de acceso a `olist.duckdb`, la regla del candado
  del botón Modelar y el manejo de errores. **No contiene lógica implementada, SQL ni
  plantillas**: eso corresponde al backend (Entrega 6) y al frontend (Entrega 7).
- **Fuente de verdad:** `AGENTS.md` (sección "Aplicación del pipeline") y
  `reportes/plan_de_trabajo.md` (§5, §6, §7).
- **Datos reales confirmados** (consultados en `olist.duckdb` el 2026-12-02):
  `crudo` 8 tablas / 550.759 filas, `limpio` 8 tablas / 545.762 filas,
  `estrella` 6 tablas / 348.352 filas, `estrella.hechos_ventas` 112.650 filas y
  suma de `precio` 13.591.643,70.

La aplicación es local, de un solo usuario, sin agentes de IA y sin servicios externos.
Solo opera el pipeline existente y muestra sus resultados.

---

## 1. Árbol de carpetas y archivos

### 1.1 Árbol previsto

```text
Nuevo_Proyecto_Market_Play/
├── iniciar_app.bat                 (raíz; lo crea el backend)
├── olist.duckdb                    (base existente; solo lectura desde la app)
├── pipeline/                       (intocable desde la app)
│   ├── 01_perfilar.py
│   ├── 02_limpiar.py
│   ├── 03_validar.py
│   └── 04_modelar.py
├── reportes/                       (informes en Markdown; solo lectura)
│   ├── inventario.md
│   ├── bitacora.md
│   ├── reporte_validacion.md
│   ├── modelo_estrella.md
│   └── arquitectura.md
└── app/
    ├── main.py
    ├── __init__.py
    ├── models/
    │   ├── __init__.py
    │   ├── config.py
    │   ├── estado.py
    │   ├── ejecutor.py
    │   ├── base_datos.py
    │   ├── informes.py
    │   └── candado.py
    ├── controllers/
    │   ├── __init__.py
    │   ├── vistas.py
    │   ├── api_estado.py
    │   ├── api_ejecucion.py
    │   ├── api_base_datos.py
    │   └── api_informes.py
    ├── views/
    │   └── templates/
    │       ├── base.html
    │       ├── index.html
    │       ├── informe.html
    │       └── parciales/
    │           ├── tarjeta_etapa.html
    │           ├── panel_base_datos.html
    │           ├── pestanas_informes.html
    │           └── aviso.html
    └── static/
        ├── css/
        │   └── estilos.css
        └── js/
            ├── api.js
            ├── formato.js
            └── app.js
```

**Creado por el arquitecto en esta entrega: solo las carpetas** `app/`, `app/models`,
`app/controllers`, `app/views`, `app/views/templates` y `app/static`, todas vacías.
Ningún archivo de la lista anterior existe todavía.

### 1.2 Responsabilidad por archivo

| Archivo | Responsabilidad (una sola) |
| --- | --- |
| `iniciar_app.bat` | Arranque operativo: se ubica en la raíz del proyecto, lanza la app con `uv run` y abre el navegador en `http://localhost:5000`. No contiene lógica de negocio. |
| `app/main.py` | Punto de entrada: crea la aplicación Flask, fija `template_folder="views/templates"` y `static_folder="static"`, registra los controladores y arranca en `127.0.0.1:5000`. |
| `app/__init__.py` | Marca `app` como paquete para que `uv run python -m app.main` funcione desde la raíz. Vacío. |
| `app/models/__init__.py` | Marca el paquete de modelos. Vacío. |
| `app/models/config.py` | Únicas rutas y constantes: raíz del proyecto, carpeta del pipeline, carpeta de informes, archivo DuckDB, host y puerto, catálogo de las 4 etapas (id, orden, etiqueta, script) y catálogo de los 3 informes (id, título, archivo). Ningún otro módulo escribe rutas literales. |
| `app/models/estado.py` | Estado de las etapas entre peticiones: diccionario en memoria con `estado`, hora de inicio, hora de fin, duración, código de salida y mensaje, más el estado de la ejecución global. Protegido con un candado de hilo; expone lectura y escritura atómicas y la marca de "hay ejecución activa". |
| `app/models/ejecutor.py` | Lanza un script del pipeline como proceso aparte con `sys.executable`, captura salida, error y código de salida, mide hora de inicio/fin y duración, y actualiza `estado.py`. También ejecuta la secuencia del pipeline completo con parada en el primer fallo y la verificación del candado antes de la etapa 4. |
| `app/models/base_datos.py` | Acceso de solo lectura a `olist.duckdb`: abre una conexión por operación de consulta, la cierra en `finally`, cuenta filas de las 22 tablas de los tres esquemas y calcula las dos cifras grandes. Devuelve diccionarios listos para JSON; nunca deja escapar una excepción de DuckDB. |
| `app/models/informes.py` | Lee los tres informes Markdown de `reportes/`, entrega metadatos (existe, título, fecha de modificación, tamaño) y el contenido, y produce el HTML del informe para las pestañas. También es el único lugar que conoce el nombre y la ruta de cada informe. |
| `app/models/candado.py` | Regla del candado del botón Modelar: consulta `informes.py`, decide si está abierto o cerrado y redacta el motivo en español. Devuelve un booleano más el motivo; nunca devuelve el Markdown al navegador para que este lo interprete. |
| `app/controllers/__init__.py` | Registro central: expone una función que recibe la app Flask y registra todos los blueprints de los controladores. |
| `app/controllers/vistas.py` | Rutas que devuelven HTML: la pantalla principal y la vista de un informe a pantalla completa. |
| `app/controllers/api_estado.py` | Rutas JSON de solo lectura del estado: salud del servidor, estado de las 4 etapas y candado. |
| `app/controllers/api_ejecucion.py` | Rutas JSON que inician trabajo: una etapa suelta y el pipeline completo. Valida la etapa, verifica que no haya otra ejecución y aplica el candado. |
| `app/controllers/api_base_datos.py` | Ruta JSON del panel "Estado de la base de datos". |
| `app/controllers/api_informes.py` | Rutas JSON de los informes: Markdown crudo, HTML ya convertido y metadatos. |
| `app/views/templates/base.html` | Esqueleto HTML común: `lang="es"`, codificación, hoja de estilos, bloque de contenido y carga de scripts. Sin dependencias de internet. |
| `app/views/templates/index.html` | Pantalla principal completa: cuatro botones en orden, botón de pipeline completo, tarjetas de estado, aviso del candado, panel de base de datos y tres pestañas. |
| `app/views/templates/informe.html` | Página de un informe a pantalla completa, con su título, fecha de modificación y contenido ya convertido a HTML. |
| `app/views/templates/parciales/tarjeta_etapa.html` | Bloque reutilizable de una etapa: número, etiqueta, botón, estado, hora y duración. |
| `app/views/templates/parciales/panel_base_datos.html` | Bloque del panel de base de datos: tres grupos por esquema y las dos cifras grandes. |
| `app/views/templates/parciales/pestanas_informes.html` | Bloque de las tres pestañas y su contenedor de contenido. |
| `app/views/templates/parciales/aviso.html` | Bloque de mensajes: error de base, candado cerrado, ejecución en curso o etapa con error. |
| `app/static/css/estilos.css` | Única hoja de estilos: tipografía del sistema, contraste, estados distinguibles sin depender solo del color y diseño legible en 1366×768. |
| `app/static/js/api.js` | Envoltorio de `fetch` contra las rutas del contrato: arma la URL, envía JSON, interpreta el código HTTP y devuelve el JSON o un error con mensaje en español. |
| `app/static/js/formato.js` | Formato de números, fechas y duraciones con `Intl` en español (`es-CO`): miles con punto, decimales con coma, hora local `HH:MM:SS`. |
| `app/static/js/app.js` | Orquesta la pantalla: hidrata el estado inicial, conecta los cinco botones, hace el polling, repinta estados, aplica el candado y cambia de pestaña. |

### 1.3 Reglas de frontera

- `models` no conoce Flask ni HTML; `controllers` no ejecuta procesos ni abre la base;
  `views` no contiene lógica de negocio ni interpreta Markdown.
- La app **nunca** escribe en `pipeline/`, en `Insumos/` ni en los informes.
- La app **nunca** abre `olist.duckdb` en modo escritura.
- El estado de ejecución vive en la memoria del proceso; no se guarda en archivos.

---

## 2. Catálogo de etapas e informes

### 2.1 Etapas (orden fijo de la pantalla)

| id | orden | etiqueta del botón | script | informe que produce |
| --- | --- | --- | --- | --- |
| `perfilar` | 1 | `1. Perfilar` | `pipeline/01_perfilar.py` | `reportes/inventario.md` |
| `limpiar` | 2 | `2. Limpiar` | `pipeline/02_limpiar.py` | `reportes/bitacora.md` |
| `validar` | 3 | `3. Validar` | `pipeline/03_validar.py` | `reportes/reporte_validacion.md` |
| `modelar` | 4 | `4. Modelar` | `pipeline/04_modelar.py` | `reportes/modelo_estrella.md` |

El botón de pipeline completo ejecuta esa misma lista en ese mismo orden.

### 2.2 Informes de las pestañas

| id | pestaña | archivo | cuándo no existe |
| --- | --- | --- | --- |
| `inventario` | Inventario | `reportes/inventario.md` | mensaje "Todavía no se ejecutó la etapa 1. Perfilar." |
| `bitacora` | Bitácora | `reportes/bitacora.md` | mensaje "Todavía no se ejecutó la etapa 2. Limpiar." |
| `validacion` | Reporte de validación | `reportes/reporte_validacion.md` | mensaje "Todavía no se ejecutó la etapa 3. Validar." |

`reportes/modelo_estrella.md` **no** se muestra en la app (lo dice el plan §0.2).

### 2.3 Tablas del panel y orden de presentación

| Esquema | Tablas en el orden del panel |
| --- | --- |
| `crudo` | `pedidos`, `items`, `pagos`, `resenas`, `clientes`, `productos`, `vendedores`, `traduccion` |
| `limpio` | `pedidos`, `items_pedido`, `pagos`, `resenas`, `clientes`, `productos`, `vendedores`, `categorias` |
| `estrella` | `hechos_ventas`, `dim_pedido`, `dim_cliente`, `dim_producto`, `dim_vendedor`, `dim_fecha` |

Los nombres son los reales de la base (no los del plan §0.1: `crudo.items` y
`crudo.traduccion`, `estrella.dim_fecha`). Conteos de referencia:
550.759 / 545.762 / 348.352 filas.

---

## 3. Modelo de ejecución

### 3.1 Proceso aparte con el mismo intérprete

- Cada etapa se ejecuta como **un proceso nuevo**, nunca con `import` ni `exec`.
- Intérprete: el del proyecto, es decir `sys.executable` del proceso Flask, que bajo
  `uv run` apunta al Python del entorno del proyecto (`.venv`). Si `sys.executable`
  viniera vacío, se usa el primer `python` del `PATH`; nunca se usa `pip`.
- Directorio de trabajo: la raíz del proyecto, para que los scripts resuelvan
  `Insumos/`, `olist.duckdb` y `reportes/` igual que cuando se ejecutan a mano.
- No se modifican argumentos, variables ni archivos de `pipeline/`.
- Entorno del proceso hijo: copia del actual más `PYTHONIOENCODING=utf-8` y
  `PYTHONUNBUFFERED=1`, para que los acentos de los informes no rompan la captura.

### 3.2 Qué se captura

Por cada intento se registra:

| Dato | Contenido |
| --- | --- |
| `etapa` | id de la etapa (`perfilar`, `limpiar`, `validar`, `modelar`) |
| `iniciado_en` | hora local con zona, ISO-8601, antes de crear el proceso |
| `terminado_en` | hora local con zona, al terminar el proceso o al fallar el arranque |
| `duracion_ms` | milisegundos entre ambas horas |
| `codigo_salida` | código devuelto por el proceso; `null` si no llegó a arrancar o expiró |
| `salida` | texto capturado de la salida estándar (completo en memoria, recortado en la respuesta) |
| `error` | texto capturado del error estándar |
| `mensaje` | resumen corto en español para la tarjeta, derivado de lo anterior |

- La salida completa se conserva solo en memoria y solo de la última ejecución de cada
  etapa; en las respuestas JSON se envían las últimas 40 líneas de cada flujo.
- Éxito = código de salida 0. Cualquier otro código, un fallo de arranque o un tiempo
  agotado = `con_error`.
- Tiempo máximo por etapa: **15 minutos**. Al agotarse, el proceso se termina y la etapa
  queda `con_error` con el mensaje "La etapa superó el tiempo máximo de 15 minutos."
- Un script inexistente se detecta **antes** de crear el proceso: la etapa queda
  `con_error` con mensaje "No se encontró el script pipeline/0X_....py." y duración 0.

### 3.3 Asincronía y concurrencia

- `POST /api/etapas/<etapa>/ejecutar` y `POST /api/pipeline/ejecutar` **no esperan** al
  script: marcan la etapa como `en_ejecucion`, arrancan un hilo de trabajo y responden
  `202` de inmediato. Así la interfaz puede mostrar "en ejecución" mientras el proceso
  vive.
- **Solo una ejecución a la vez** en toda la aplicación. Motivo: los scripts escriben en
  la misma base y dos escrituras simultáneas la bloquearían. Si llega otra petición de
  ejecución mientras hay una activa, se responde `409` con el motivo.
- El pipeline completo ocupa el mismo candado global mientras corre.
- Un hilo de trabajo actualiza `estado.py` al empezar, al terminar y al fallar; esas
  escrituras son atómicas.
- Flask se inicia con `threaded=True` y **`use_reloader=False`**: el recargador
  automático duplicaría el proceso y perdería el estado en memoria.

### 3.4 Dónde vive el estado entre peticiones

- En un **único objeto de estado en memoria** dentro del proceso Flask
  (`app/models/estado.py`), protegido por un candado de hilo.
- Contenido: un registro por etapa (estado, `iniciado_en`, `terminado_en`,
  `duracion_ms`, `codigo_salida`, `mensaje`, últimas líneas de salida y error) y un
  registro global de la ejecución en curso (modo `etapa` o `pipeline`, etapa actual,
  hora de inicio, lista de etapas completadas).
- Al arrancar la app todas las etapas están en `sin_ejecutar`. Reiniciar la aplicación
  borra el estado, tal como define el plan §0.3 ("nunca corrió en esta sesión de la
  app"). No hay persistencia en disco ni base de datos de estado.

### 3.5 Polling de la interfaz

- La página hace **una** petición inicial a `/` que ya trae el estado (ver §6.2).
- Mientras `ejecucion_activa` sea `true`, consulta `GET /api/estado` **cada 1 segundo**.
- En reposo consulta **cada 5 segundos** (mantiene frescas la hora, el candado y el
  panel si el usuario ejecuta el pipeline desde otra ventana).
- Cuando una etapa pasa de `en_ejecucion` a `correcto` o `con_error`, además de
  repintar el estado, refresca `GET /api/base-datos` y `GET /api/candado` una sola vez.
- Al terminar el pipeline completo hace un último refresco de estado, panel y candado.
- Ningún `fetch` se dispara mientras otro del mismo recurso está pendiente (evita
  carreras y parpadeo).

### 3.6 Pipeline completo

1. Toma el candado global; si ya hay algo corriendo, `409`.
2. Ejecuta `perfilar`.
3. Si el código de salida no es 0, **se detiene**: no ejecuta las etapas siguientes y
   deja constancia en el registro global (`detenido_en`, `motivo`).
4. Repite el patrón con `limpiar` y `validar`.
5. Antes de `modelar`, vuelve a evaluar el candado con `candado.py`. Si está cerrado,
   no lanza el script: deja `modelar` en `con_error` con el motivo del candado y se
   detiene. Si está abierto, ejecuta `modelar` y cierra la secuencia.
6. Al terminar libera el candado global. Un fallo nunca deja el candado tomado.

---

## 4. Política de acceso a DuckDB

- Ruta única: `olist.duckdb` en la raíz del proyecto, definida solo en `config.py`.
- **Siempre solo lectura**: la conexión se abre con la bandera de solo lectura. La app
  no crea, no reemplaza, no adjunta y no escribe nada.
- **Una conexión por operación de consulta** (una petición HTTP = una operación): se
  abre al entrar al modelo y se cierra con `close()` en un bloque `finally`, antes de
  responder. No se reutiliza ni se guarda una conexión global, ni se comparte entre
  hilos.
- El panel de base de datos es **una sola operación** aunque cuente 22 tablas: una
  conexión, todas las lecturas y cierre inmediato. Así se evita abrir y cerrar 22 veces
  el archivo.
- Se prohíben dentro de la app: `CREATE`, `INSERT`, `UPDATE`, `DELETE`, `DROP`,
  `ATTACH`, `COPY` y cualquier PRAGMA que modifique el archivo.

### 4.1 Base inexistente

Si `olist.duckdb` no existe, el panel no es un error fatal: responde `200` con
`disponible: false`, `error: "No se encontró olist.duckdb. Ejecute la etapa 1. Perfilar."`
y `esquemas: []`. La pantalla muestra el aviso y deja el resto de la app operativa.

### 4.2 Base bloqueada por un script en ejecución

DuckDB permite un solo escritor y bloquea lecturas mientras `02_limpiar.py` o
`04_modelar.py` escriben. Política:

1. Se intenta la lectura.
2. Si falla por bloqueo, se reintenta **una vez** tras 250 ms.
3. Si vuelve a fallar, se responde `200` con `disponible: false` y
   `error: "La base está en uso por un script del pipeline. Se actualizará al terminar."`
   más `esquema_afectado` si se conoce.
4. La interfaz conserva los últimos valores buenos y los marca como "desactualizados";
   no borra el panel. Al terminar la ejecución se refresca automáticamente.
5. Si la base existe pero una tabla concreta no, esa tabla se entrega con
   `existe: false` y `filas: null`; el resto del panel sigue funcionando.

Ningún error de DuckDB se propaga como traza: todos se convierten en el campo `error`
con texto corto en español.

---

## 5. Regla del candado del botón Modelar

- Único insumo: `reportes/reporte_validacion.md`.
- **Cerrado** si el archivo no existe.
- **Cerrado** si el archivo contiene la palabra `FALLIDA` como palabra completa
  (comparación exacta en mayúsculas, tal como la escribe el validador; se cuenta cada
  ocurrencia).
- **Abierto** solo si existe y no contiene ninguna ocurrencia.
- El backend entrega **siempre** un booleano y un motivo en español. El frontend
  **no lee el Markdown** ni busca la palabra: solo usa `candado.habilitado`.

| Situación | `habilitado` | `codigo` | `motivo` |
| --- | --- | --- | --- |
| No existe el informe | `false` | `sin_informe` | "No existe reportes/reporte_validacion.md. Ejecute la etapa 3. Validar." |
| Existe con 1 o más `FALLIDA` | `false` | `con_fallidas` | "El reporte de validación tiene N regla(s) con veredicto FALLIDA. Corrija la limpieza y vuelva a ejecutar 3. Validar." |
| Existe sin `FALLIDA` | `true` | `abierto` | "El reporte de validación no tiene reglas FALLIDA." |

El candado se aplica en **tres puntos**, siempre con la misma función:

1. `GET /api/candado` y el campo `candado` de `GET /api/estado` (para pintar el botón).
2. `POST /api/etapas/modelar/ejecutar`: si está cerrado, `409` con el motivo y no se
   crea ningún proceso.
3. `POST /api/pipeline/ejecutar`: se evalúa justo antes de la etapa 4 (después de
   `validar`, que acaba de reescribir el informe) y detiene la secuencia con el motivo.

El candado se evalúa contra el archivo en disco en cada petición; no se cachea, porque
`03_validar.py` puede reescribirlo en cualquier momento.

---

## 6. Contrato de rutas de Flask

Servidor: `127.0.0.1:5000`. Todas las respuestas JSON usan `application/json; charset=utf-8`
y fechas ISO-8601 con zona (`2026-12-02T18:04:12-03:00`). Las rutas `/api/...` nunca
devuelven HTML, ni siquiera en errores.

### 6.1 Resumen

| # | Método | Ruta | Propósito | Entrada | Éxito | Errores previstos |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | GET | `/` | Pantalla principal | — | `200` HTML `index.html` | `500` HTML mínimo |
| 2 | GET | `/informes/<informe>` | Informe a pantalla completa | `informe` ∈ `inventario`/`bitacora`/`validacion` | `200` HTML `informe.html` | `404` HTML |
| 3 | GET | `/api/salud` | Comprobar que el servidor responde (lo usa `iniciar_app.bat`) | — | `200` JSON | — |
| 4 | GET | `/api/estado` | Estado de las 4 etapas, ejecución global y candado | — | `200` JSON | — |
| 5 | GET | `/api/candado` | Candado del botón Modelar con motivo | — | `200` JSON | — |
| 6 | POST | `/api/etapas/<etapa>/ejecutar` | Lanzar una etapa | `etapa` en la ruta | `202` JSON | `400`, `409` |
| 7 | POST | `/api/pipeline/ejecutar` | Lanzar las 4 etapas en orden | — | `202` JSON | `409` |
| 8 | GET | `/api/base-datos` | Panel de base de datos y dos cifras grandes | — | `200` JSON | `200` con `disponible:false` |
| 9 | GET | `/api/informes/<informe>` | Informe en Markdown + metadatos | `informe` en la ruta | `200` JSON | `404` |
| 10 | GET | `/api/informes/<informe>/html` | Informe ya convertido a HTML | `informe` en la ruta | `200` JSON | `404` |

Ninguna ruta recibe cuerpo JSON salvo que se indique; las dos rutas `POST` van sin
cuerpo (la etapa viaja en la URL).

### 6.2 `GET /` — pantalla principal

Renderiza `index.html` con **una sola** variable `bootstrap`, que ya contiene todo lo
necesario para pintar la pantalla sin esperar al primer `fetch`:

```json
{
  "generado_en": "2026-12-02T18:04:12-03:00",
  "version": "1.0",
  "estado": { "...": "mismo objeto que GET /api/estado" },
  "base_datos": { "...": "mismo objeto que GET /api/base-datos" },
  "informes": [
    { "id": "inventario", "titulo": "Inventario", "existe": true,
      "modificado_en": "2026-12-02T17:40:03-03:00", "tamano_bytes": 48211 },
    { "id": "bitacora", "titulo": "Bitácora", "existe": true,
      "modificado_en": "2026-12-02T17:44:20-03:00", "tamano_bytes": 19904 },
    { "id": "validacion", "titulo": "Reporte de validación", "existe": true,
      "modificado_en": "2026-12-02T17:47:55-03:00", "tamano_bytes": 15322 }
  ]
}
```

La plantilla inserta `bootstrap` como JSON en un `<script type="application/json">`;
el frontend lo lee y no vuelve a pedir estado hasta que el usuario actúe.

### 6.3 `GET /api/estado`

```json
{
  "actualizado_en": "2026-12-02T18:04:12-03:00",
  "ejecucion_activa": false,
  "ejecucion_global": {
    "en_curso": false,
    "modo": null,
    "etapa_actual": null,
    "iniciado_en": null,
    "etapas_completadas": [],
    "detenido_en": null,
    "motivo": null
  },
  "etapas": [
    {
      "id": "perfilar",
      "orden": 1,
      "nombre": "1. Perfilar",
      "script": "pipeline/01_perfilar.py",
      "estado": "correcto",
      "estado_texto": "Correcto",
      "iniciado_en": "2026-12-02T17:38:02-03:00",
      "terminado_en": "2026-12-02T17:39:14-03:00",
      "duracion_ms": 72000,
      "duracion_texto": "1 min 12 s",
      "codigo_salida": 0,
      "mensaje": "La etapa terminó correctamente.",
      "habilitado": true,
      "motivo_deshabilitado": null,
      "puede_ejecutar": true,
      "salida_ultimas_lineas": ["...", "..."],
      "error_ultimas_lineas": []
    }
  ],
  "candado": { "...": "mismo objeto que GET /api/candado" }
}
```

Reglas del objeto:

- `estado` ∈ `sin_ejecutar` | `en_ejecucion` | `correcto` | `con_error`;
  `estado_texto` ∈ "Sin ejecutar" | "En ejecución" | "Correcto" | "Con error".
- En `sin_ejecutar`, `iniciado_en`, `terminado_en`, `duracion_ms`, `duracion_texto` y
  `codigo_salida` son `null` y `mensaje` es `"Todavía no se ejecutó en esta sesión."`.
- `habilitado` es `false` solo para `modelar` con el candado cerrado;
  `motivo_deshabilitado` lleva el texto del candado. El resto siempre `true`.
- `puede_ejecutar` es `false` cuando hay cualquier ejecución activa (el botón se ve
  deshabilitado pero conserva su estado).
- Las cuatro etapas aparecen siempre, en orden 1..4, aunque nunca hayan corrido.
- `duracion_texto` lo calcula el backend en español ("8,4 s", "1 min 12 s") para que
  no haya dos formatos distintos.

### 6.4 `GET /api/candado`

```json
{
  "habilitado": false,
  "codigo": "con_fallidas",
  "motivo": "El reporte de validación tiene 1 regla(s) con veredicto FALLIDA. Corrija la limpieza y vuelva a ejecutar 3. Validar.",
  "reporte_existe": true,
  "reporte_archivo": "reportes/reporte_validacion.md",
  "ocurrencias_fallida": 1,
  "evaluado_en": "2026-12-02T18:04:12-03:00"
}
```

### 6.5 `POST /api/etapas/<etapa>/ejecutar`

Entrada: `etapa` en la ruta, uno de `perfilar`, `limpiar`, `validar`, `modelar`.

`202 Accepted`:

```json
{
  "aceptado": true,
  "etapa": "limpiar",
  "modo": "etapa",
  "estado": "en_ejecucion",
  "iniciado_en": "2026-12-02T18:05:00-03:00",
  "mensaje": "Etapa 2. Limpiar iniciada."
}
```

`400 Bad Request` (etapa desconocida):

```json
{
  "aceptado": false,
  "codigo": "etapa_desconocida",
  "motivo": "La etapa 'xyz' no existe. Valores válidos: perfilar, limpiar, validar, modelar."
}
```

`409 Conflict` (ya hay una ejecución):

```json
{
  "aceptado": false,
  "codigo": "ocupado",
  "motivo": "Ya hay una ejecución en curso: etapa 2. Limpiar, iniciada a las 18:05:00.",
  "etapa_en_curso": "limpiar"
}
```

`409 Conflict` (candado cerrado, solo para `modelar`):

```json
{
  "aceptado": false,
  "codigo": "candado_cerrado",
  "motivo": "El botón 4. Modelar está bloqueado: no existe reportes/reporte_validacion.md. Ejecute la etapa 3. Validar.",
  "candado": { "...": "objeto de GET /api/candado" }
}
```

El frontend, ante `202`, cambia el botón a "En ejecución" y empieza el polling; ante
`409`, muestra `motivo` en el aviso y no cambia el estado de la etapa.

### 6.6 `POST /api/pipeline/ejecutar`

`202 Accepted`:

```json
{
  "aceptado": true,
  "modo": "pipeline",
  "etapas": ["perfilar", "limpiar", "validar", "modelar"],
  "iniciado_en": "2026-12-02T18:10:00-03:00",
  "estado": "en_ejecucion",
  "mensaje": "Pipeline completo iniciado: 4 etapas en orden."
}
```

`409 Conflict`: mismo cuerpo que §6.5 con `codigo: "ocupado"`.

Si una etapa falla o el candado se cierra antes de modelar, no hay respuesta especial:
el resultado se ve en el polling, en `ejecucion_global.detenido_en` y `motivo`, y en la
tarjeta de la etapa con `con_error`.

### 6.7 `GET /api/base-datos`

```json
{
  "disponible": true,
  "base": "olist.duckdb",
  "consultado_en": "2026-12-02T18:04:12-03:00",
  "error": null,
  "esquemas": [
    {
      "nombre": "crudo",
      "total_filas": 550759,
      "tablas": [
        { "tabla": "pedidos", "existe": true, "filas": 99441 },
        { "tabla": "items", "existe": true, "filas": 112650 }
      ]
    },
    {
      "nombre": "limpio",
      "total_filas": 545762,
      "tablas": [
        { "tabla": "pedidos", "existe": true, "filas": 99441 },
        { "tabla": "items_pedido", "existe": true, "filas": 112650 }
      ]
    },
    {
      "nombre": "estrella",
      "total_filas": 348352,
      "tablas": [
        { "tabla": "hechos_ventas", "existe": true, "filas": 112650 },
        { "tabla": "dim_pedido", "existe": true, "filas": 99441 }
      ]
    }
  ],
  "cifras_grandes": {
    "filas_hechos_ventas": 112650,
    "filas_hechos_ventas_texto": "112.650",
    "suma_precio": 13591643.70,
    "suma_precio_texto": "13.591.643,70",
    "moneda": "BRL"
  }
}
```

- `esquemas` siempre trae los tres, en el orden `crudo`, `limpio`, `estrella`, y todas
  las tablas de §2.3, aunque estén vacías o no existan.
- `filas` es entero o `null` cuando `existe` es `false`.
- `total_filas` suma solo las tablas existentes; `null` si ninguna existe.
- Si `disponible` es `false`: `esquemas: []`, `cifras_grandes: null` y `error` con el
  motivo de §4.1 o §4.2.
- `suma_precio` viaja como número con dos decimales y `suma_precio_texto` ya formateado
  en español; el frontend usa el texto y nunca reformatea.
- Los valores exactos de referencia son los del encabezado de este documento.

### 6.8 `GET /api/informes/<informe>`

`informe` ∈ `inventario`, `bitacora`, `validacion`.

```json
{
  "id": "inventario",
  "titulo": "Inventario",
  "archivo": "reportes/inventario.md",
  "existe": true,
  "modificado_en": "2026-12-02T17:40:03-03:00",
  "tamano_bytes": 48211,
  "motivo": null,
  "contenido_markdown": "# Inventario de la capa cruda — Olist\n\n..."
}
```

Si no existe, `200` con `existe: false`, `contenido_markdown: ""` y `motivo` con el
texto de §2.2. Si el id no está en el catálogo: `404`
`{"error": "informe_desconocido", "motivo": "El informe 'x' no existe. Valores válidos: inventario, bitacora, validacion."}`.

### 6.9 `GET /api/informes/<informe>/html`

```json
{
  "id": "validacion",
  "titulo": "Reporte de validación",
  "existe": true,
  "modificado_en": "2026-12-02T17:47:55-03:00",
  "contenido_html": "<h1>Reporte de validación — Olist</h1><table>...</table>",
  "motivo": null,
  "error_conversion": null
}
```

- El HTML se genera en `models/informes.py`, es un fragmento (sin `<html>`, `<head>` ni
  `<body>`) y conserva encabezados, tablas, listas y bloques de código del Markdown.
- Es la ruta que consume la pestaña: **el navegador no convierte Markdown**.
- Si la conversión fallara, `contenido_html` lleva el texto escapado dentro de
  `<pre>` y `error_conversion` explica el motivo.
- `404` igual que §6.8 para un id desconocido.

### 6.10 `GET /informes/<informe>` — vista completa

Renderiza `informe.html` con: `id`, `titulo`, `archivo`, `existe`, `modificado_en`,
`contenido_html`, `motivo`. Reutiliza exactamente los datos de §6.9. Un id desconocido
devuelve `404` con una página mínima en español y un enlace de vuelta a `/`.

### 6.11 `GET /api/salud`

```json
{
  "estado": "ok",
  "hora": "2026-12-02T18:00:00-03:00",
  "version": "1.0",
  "base_disponible": true,
  "ejecucion_activa": false
}
```

Sin abrir procesos: solo comprueba que el archivo de la base existe. Lo usa
`iniciar_app.bat` para no abrir el navegador antes de que el servidor escuche.

---

## 7. Mapeo de la pantalla principal a los datos

| Elemento de `AGENTS.md` | Dato del contrato | Ruta |
| --- | --- | --- |
| Cuatro botones en orden 1→4 | `estado.etapas[].id`, `orden`, `nombre` | `GET /` o `/api/estado` |
| Un botón ejecuta su script | `POST` con el `id` de la etapa | §6.5 |
| Botón "Ejecutar pipeline completo" | `POST` sin cuerpo | §6.6 |
| Estado por etapa | `etapas[].estado`, `estado_texto` | §6.3 |
| Hora de la última ejecución | `etapas[].terminado_en` (o `iniciado_en` si falló al arrancar) | §6.3 |
| Duración | `etapas[].duracion_ms` y `duracion_texto` | §6.3 |
| Candado de Modelar | `candado.habilitado` + `candado.motivo` | §6.4 |
| Panel de base de datos | `esquemas[]` con `tabla` y `filas` | §6.7 |
| Filas de `hechos_ventas` | `cifras_grandes.filas_hechos_ventas(_texto)` | §6.7 |
| Suma de `precio` | `cifras_grandes.suma_precio(_texto)` | §6.7 |
| Pestañas Inventario / Bitácora / Validación | `GET /api/informes/<id>/html` | §6.9 |

Detalles que el frontend no debe inventar:

- Orden y etiquetas de los botones salen de `etapas[]`; no se escriben a mano.
- "Sin ejecutar" no muestra hora ni duración: pinta `—`.
- Los cuatro estados usan color **y** texto **y** ícono (✓ correcto, ✕ con error,
  ⟳ en ejecución, ○ sin ejecutar). Nunca solo color.
- El botón Modelar se deshabilita con `!candado.habilitado || !puede_ejecutar` y el
  motivo se muestra junto al botón y en el aviso.
- El panel no se refresca durante una ejecución en curso; se refresca al terminar.
- Formato: `es-CO` (miles con punto, decimales con coma) para cifras y
  `HH:MM:SS` para horas. Los campos `*_texto` ya vienen formateados y tienen prioridad.

---

## 8. Manejo de errores visible

| Caso | HTTP | Qué ve el usuario |
| --- | --- | --- |
| Etapa con código de salida ≠ 0 | `200` en el polling | Tarjeta `con error`, hora y duración del intento, `mensaje` corto y un bloque plegable con las últimas líneas de `error`. |
| Script inexistente | `200` en el polling | Tarjeta `con error`, "No se encontró el script pipeline/0X_....py.", duración 0. |
| Script que supera 15 min | `200` en el polling | Tarjeta `con error`, "La etapa superó el tiempo máximo de 15 minutos." |
| Ya hay una ejecución | `409` | Aviso con el motivo; no se altera ninguna tarjeta. |
| Candado cerrado | `409` | Botón Modelar deshabilitado y aviso con el motivo. |
| Base inexistente | `200` con `disponible:false` | Panel con el aviso y sin cifras. |
| Base bloqueada | `200` con `disponible:false` | Panel con "desactualizado" y el aviso; se refresca solo al terminar. |
| Informe ausente | `200` con `existe:false` | Pestaña con el mensaje de §2.2. |
| Informe desconocido | `404` | Página mínima con enlace a `/`. |
| Fallo inesperado del servidor | `500` | JSON `{"error":"interno","motivo":"..."}` en `/api/...`; página mínima en HTML. |

Reglas comunes:

- Todo mensaje va en español, en una línea, sin trazas ni rutas absolutas del sistema.
- La hora y la duración del intento **se conservan** aunque el intento falle.
- El servidor registra en el log de Flask el inicio, el fin, el código de salida y la
  duración de cada etapa; la salida completa no se escribe en disco.
- Un error nunca deja el candado global tomado: el hilo de trabajo libera siempre en
  `finally`.

---

## 9. Arranque con `iniciar_app.bat`

Reglas del archivo (lo escribe el backend):

1. `@echo off` y `cd /d "%~dp0"` para ubicarse en la raíz del proyecto, sea cual sea la
   carpeta desde la que se haga doble clic.
2. Comprobar que existe `app\main.py`; si no, mostrar un mensaje corto en español y
   terminar.
3. Abrir el navegador en `http://localhost:5000` **después** de que el servidor
   responda: se consulta `/api/salud` en un bucle corto (máximo ~15 s) y solo entonces
   se abre el navegador; si no responde, se avisa por consola.
4. Ejecutar `uv run python -m app.main` en **primer plano**, para que la consola
   muestre los mensajes del servidor y cerrarla detenga la aplicación. Nada de `pip`.
5. No instalar dependencias: se supone que `uv sync` / `uv add flask` ya se ejecutó.

`app/main.py` arranca en `127.0.0.1:5000` con `debug=False`, `use_reloader=False` y
`threaded=True`. Si el puerto 5000 está ocupado, se muestra en consola un mensaje claro
y la app termina sin abrir una segunda instancia.

---

## 10. Límites de responsabilidad y criterios de aceptación

**Backend (Entrega 6)** crea, como mínimo: `app/main.py`, `app/__init__.py`, los siete
archivos de `models`, los seis de `controllers`, `iniciar_app.bat` y agrega Flask con
`uv add flask` (y, si lo necesita para §6.9, un conversor de Markdown también con
`uv add`). No toca `app/views/templates` ni `app/static`, ni `pipeline/`, ni `Insumos/`.

**Frontend (Entrega 7)** crea: `base.html`, `index.html`, `informe.html`, los cuatro
parciales, `estilos.css`, `api.js`, `formato.js` y `app.js`. No toca `models`,
`controllers`, `main.py`, `iniciar_app.bat` ni `pipeline/`.

Se considera cumplida la arquitectura cuando:

- Las seis carpetas de `app/` existen y están vacías.
- Cada archivo del árbol tiene una única responsabilidad declarada.
- Las diez rutas tienen método, entrada, salida y errores definidos, y cubren los seis
  puntos de la pantalla principal.
- El candado se entrega como booleano + motivo, sin que el navegador lea Markdown.
- La ejecución es por proceso aparte con el intérprete del proyecto, con estado,
  hora y duración, y una sola ejecución a la vez.
- La base se abre solo en lectura, con una conexión por operación cerrada antes de
  responder, y con salida legible si falta o está bloqueada.
- El arranque es `iniciar_app.bat` → `uv run python -m app.main` → navegador en
  `http://localhost:5000`.

### 10.1 Decisiones abiertas (para el usuario, no bloquean al backend)

1. El refresco de las pestañas se hace al cambiar de pestaña (no hay auto-recarga de
   informes mientras se leen).
2. `reportes/modelo_estrella.md` no se expone en la app, tal como fija el plan §0.2.
3. La vista `/informes/<informe>` existe para abrir un informe en pestaña nueva; si el
   usuario prefiere no tenerla, se elimina sin afectar el resto del contrato.
