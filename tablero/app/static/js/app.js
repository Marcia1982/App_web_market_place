/* Tablero Olist: estado de filtros, carga de datos y render de gráficos. */
(function () {
  "use strict";

  var F = window.Formato;
  var Api = window.Api;

  var COLORES = {
    navy: "#22304C",
    terracota: "#B4552F",
    verde: "#2E7D5B",
    gris: "#5C6B85",
    grisClaro: "#98A2B3",
    borde: "#E3E6EC",
    rejilla: "#EDF0F4",
    blanco: "#FFFFFF"
  };

  var NOMBRES_PAGO = {
    credit_card: "Tarjeta de crédito",
    boleto: "Boleto bancario",
    voucher: "Bono",
    debit_card: "Tarjeta débito",
    sin_pago: "Sin pago",
    not_defined: "No definido"
  };

  var COLORES_PAGO = {
    credit_card: COLORES.navy,
    boleto: COLORES.gris,
    voucher: COLORES.terracota,
    debit_card: COLORES.verde,
    not_defined: COLORES.grisClaro,
    sin_pago: "#C9CFDA"
  };

  var estado = { anio: "", estado: "", datos: null, cargando: false };
  var graficos = {};
  var chartDisponible = typeof window.Chart !== "undefined";
  var peticionActual = 0;
  var refs = {};

  /* ---------- Utilidades de DOM ---------- */

  function $(id) {
    return document.getElementById(id);
  }

  function texto(id, valor) {
    var nodo = $(id);
    if (nodo) nodo.textContent = valor;
  }

  function opcion(valor, etiqueta) {
    var nodo = document.createElement("option");
    nodo.value = valor;
    nodo.textContent = etiqueta;
    return nodo;
  }

  function esNumero(valor) {
    return valor !== null && valor !== undefined && !Number.isNaN(Number(valor));
  }

  /* ---------- Arranque ---------- */

  function iniciar() {
    refs = {
      anio: $("filtro-anio"),
      estado: $("filtro-estado"),
      limpiar: $("btn-limpiar"),
      carga: $("estado-carga"),
      error: $("aviso-error"),
      cdn: $("aviso-cdn")
    };

    chartDisponible = typeof window.Chart !== "undefined";
    if (chartDisponible) {
      configurarChart();
    } else if (refs.cdn) {
      refs.cdn.hidden = false;
    }

    refs.anio.addEventListener("change", function () {
      estado.anio = refs.anio.value;
      cargarDatos();
    });

    refs.estado.addEventListener("change", function () {
      estado.estado = refs.estado.value;
      cargarDatos();
    });

    refs.limpiar.addEventListener("click", function () {
      refs.anio.value = "";
      refs.estado.value = "";
      estado.anio = "";
      estado.estado = "";
      cargarDatos();
    });

    cargarTodo();
  }

  function configurarChart() {
    var Chart = window.Chart;
    Chart.defaults.font.family = '"Segoe UI", system-ui, -apple-system, sans-serif';
    Chart.defaults.font.size = 11;
    Chart.defaults.color = COLORES.gris;
    Chart.defaults.borderColor = COLORES.rejilla;
    Chart.defaults.animation = { duration: 260 };
    Chart.defaults.plugins.tooltip.backgroundColor = COLORES.navy;
    Chart.defaults.plugins.tooltip.padding = 10;
    Chart.defaults.plugins.tooltip.cornerRadius = 6;
    Chart.defaults.plugins.tooltip.titleFont = { size: 12, weight: "600" };
    Chart.defaults.plugins.tooltip.bodyFont = { size: 12 };
    Chart.defaults.plugins.tooltip.displayColors = false;
  }

  /* ---------- Carga de datos ---------- */

  async function cargarTodo() {
    mostrarCarga(true);
    ocultarError();
    try {
      var opciones = await Api.filtros();
      llenarSelectores(opciones);
      aplicarFiltrosIniciales();
    } catch (error) {
      mostrarError(error.message);
      mostrarCarga(false);
      return;
    }
    await cargarDatos();
  }

  async function cargarDatos() {
    estado.cargando = true;
    var marca = ++peticionActual;
    mostrarCarga(true);
    bloquearFiltros(true);
    ocultarError();

    try {
      var datos = await Api.datos(estado.anio, estado.estado);
      if (marca !== peticionActual) return;
      estado.datos = datos;
      renderizar(datos);
      actualizarUrl();
    } catch (error) {
      if (marca !== peticionActual) return;
      mostrarError(error.message);
    } finally {
      if (marca === peticionActual) {
        estado.cargando = false;
        mostrarCarga(false);
        bloquearFiltros(false);
      }
    }
  }

  function llenarSelectores(opciones) {
    refs.anio.textContent = "";
    refs.anio.appendChild(opcion("", "Todos"));
    (opciones.anios || []).forEach(function (anio) {
      refs.anio.appendChild(opcion(String(anio), String(anio)));
    });

    refs.estado.textContent = "";
    refs.estado.appendChild(opcion("", "Todos"));
    (opciones.estados || []).forEach(function (uf) {
      refs.estado.appendChild(opcion(uf, uf));
    });
  }

  function aplicarFiltrosIniciales() {
    var parametros = new URLSearchParams(window.location.search);
    var anio = (parametros.get("anio") || "").trim();
    var uf = (parametros.get("estado") || "").trim().toUpperCase();

    if (anio && Array.prototype.some.call(refs.anio.options, function (o) { return o.value === anio; })) {
      refs.anio.value = anio;
    }
    if (uf && Array.prototype.some.call(refs.estado.options, function (o) { return o.value === uf; })) {
      refs.estado.value = uf;
    }

    estado.anio = refs.anio.value;
    estado.estado = refs.estado.value;
  }

  function actualizarUrl() {
    var parametros = new URLSearchParams();
    if (estado.anio) parametros.set("anio", estado.anio);
    if (estado.estado) parametros.set("estado", estado.estado);
    var consulta = parametros.toString();
    var url = consulta ? window.location.pathname + "?" + consulta : window.location.pathname;
    window.history.replaceState({}, "", url);
  }

  function mostrarCarga(activo) {
    if (!refs.carga) return;
    refs.carga.textContent = activo ? "Cargando datos..." : "";
  }

  function bloquearFiltros(bloqueado) {
    if (refs.anio) refs.anio.disabled = bloqueado;
    if (refs.estado) refs.estado.disabled = bloqueado;
    if (refs.limpiar) refs.limpiar.disabled = bloqueado;
  }

  function mostrarError(mensaje) {
    if (!refs.error) return;
    refs.error.textContent = mensaje;
    refs.error.hidden = false;
  }

  function ocultarError() {
    if (!refs.error) return;
    refs.error.textContent = "";
    refs.error.hidden = true;
  }

  /* ---------- Render general ---------- */

  function renderizar(datos) {
    renderIndicadores(datos.indicadores || {});
    renderVentas(datos);
    renderCategorias(datos);
    renderEstados(datos);
    renderPagos(datos);
    renderEntrega(datos);
    renderSatisfaccion(datos);
    renderVendedores(datos);
    texto("pie-fecha", "Fecha de la consulta: " + F.fechaHora(datos.generado_en));
  }

  function renderIndicadores(indicadores) {
    texto("kpi-ventas", F.moneda(indicadores.ventas));
    texto("kpi-flete", esNumero(indicadores.flete)
      ? "Flete informado aparte: " + F.moneda(indicadores.flete)
      : "Flete informado aparte");
    texto("kpi-pedidos", F.entero(indicadores.pedidos));
    texto("kpi-ticket", F.moneda(indicadores.ticket_promedio));
    texto("kpi-clientes", F.entero(indicadores.clientes));
    texto("kpi-calificacion", esNumero(indicadores.calificacion_promedio)
      ? F.decimal(indicadores.calificacion_promedio, 2)
      : "Sin datos");
    texto("kpi-tardias", esNumero(indicadores.porcentaje_entrega_tardia)
      ? F.porcentaje(indicadores.porcentaje_entrega_tardia)
      : "Sin datos");
  }

  /* ---------- Pregunta 1: ventas por mes ---------- */

  function renderVentas(datos) {
    var serie = Array.isArray(datos.ventas_por_mes) ? datos.ventas_por_mes : [];
    var contenedor = "contenedor-ventas";

    if (!serie.length) {
      destruir("ventas");
      alternarVacio(contenedor, true);
      texto("lectura-1", "No hay ventas registradas para el filtro seleccionado.");
      return;
    }

    alternarVacio(contenedor, false);

    crearGrafico("ventas", "grafico-ventas", {
      type: "line",
      data: {
        labels: serie.map(function (m) { return F.mes(m.etiqueta); }),
        datasets: [{
          label: "Ventas",
          data: serie.map(function (m) { return m.ventas; }),
          borderColor: COLORES.navy,
          backgroundColor: "rgba(34, 48, 76, 0.08)",
          borderWidth: 2,
          pointRadius: 2.5,
          pointHoverRadius: 4,
          tension: 0.25,
          fill: true
        }]
      },
      options: {
        scales: {
          x: {
            grid: { display: false },
            border: { display: false },
            ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 12 }
          },
          y: {
            beginAtZero: true,
            grid: { color: COLORES.rejilla },
            border: { display: false },
            ticks: { callback: function (v) { return F.monedaCorta(v); } }
          }
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: function (ctx) { return "Ventas: " + F.moneda(ctx.parsed.y); }
            }
          }
        }
      }
    });

    respaldo(contenedor, ["Mes", "Ventas", "Flete", "Pedidos"], serie.map(function (m) {
      return [F.mes(m.etiqueta), F.moneda(m.ventas), F.moneda(m.flete), F.entero(m.pedidos)];
    }));

    texto("lectura-1", lecturaVentas(datos, serie));
  }

  function lecturaVentas(datos, serie) {
    var total = datos.indicadores && esNumero(datos.indicadores.ventas) ? Number(datos.indicadores.ventas) : 0;
    var mayor = serie.reduce(function (a, b) { return b.ventas > a.ventas ? b : a; });
    var menor = serie.reduce(function (a, b) { return b.ventas < a.ventas ? b : a; });

    if (serie.length === 1) {
      return "El filtro tiene un solo mes con ventas: " + F.mes(mayor.etiqueta) +
        ", con " + F.moneda(mayor.ventas) + ".";
    }

    var cuota = total > 0 ? (mayor.ventas / total) * 100 : 0;
    return "El mejor mes fue " + F.mes(mayor.etiqueta) + " con " + F.moneda(mayor.ventas) +
      " (" + F.porcentaje(cuota, 1) + " de las ventas del filtro); el más bajo fue " +
      F.mes(menor.etiqueta) + ", con " + F.moneda(menor.ventas) + ".";
  }

  /* ---------- Pregunta 2: categorías (Pareto) ---------- */

  function etiquetaCategoria(categoria) {
    return F.humanizar(categoria.categoria_ingles || categoria.categoria);
  }

  function renderCategorias(datos) {
    var categorias = Array.isArray(datos.categorias) ? datos.categorias : [];
    var contenedor = "contenedor-categorias";

    if (!categorias.length) {
      destruir("categorias");
      alternarVacio(contenedor, true);
      texto("lectura-2", "No hay categorías con ventas en el filtro seleccionado.");
      return;
    }

    alternarVacio(contenedor, false);

    var etiquetas = categorias.map(etiquetaCategoria);
    var acumulado = categorias.map(function (c, i) {
      return { x: c.porcentaje_acumulado, y: etiquetas[i] };
    });

    crearGrafico("categorias", "grafico-categorias", {
      type: "bar",
      data: {
        labels: etiquetas,
        datasets: [
          {
            label: "Ventas",
            data: categorias.map(function (c) { return c.ventas; }),
            backgroundColor: COLORES.navy,
            hoverBackgroundColor: "#2C3E60",
            borderRadius: 3,
            maxBarThickness: 18,
            xAxisID: "xVentas"
          },
          {
            type: "line",
            label: "% acumulado",
            data: acumulado,
            borderColor: COLORES.terracota,
            backgroundColor: COLORES.terracota,
            borderWidth: 2,
            pointRadius: 3,
            pointHoverRadius: 5,
            tension: 0,
            xAxisID: "xAcum",
            yAxisID: "y"
          }
        ]
      },
      options: {
        indexAxis: "y",
        interaction: { mode: "nearest", axis: "y", intersect: false },
        scales: {
          y: {
            grid: { display: false },
            border: { display: false },
            ticks: { font: { size: 10.5 } }
          },
          xVentas: {
            position: "bottom",
            beginAtZero: true,
            grid: { color: COLORES.rejilla },
            border: { display: false },
            ticks: { callback: function (v) { return F.monedaCorta(v); } }
          },
          xAcum: {
            position: "top",
            beginAtZero: true,
            max: 100,
            grid: { display: false },
            border: { display: false },
            ticks: {
              color: COLORES.terracota,
              callback: function (v) { return F.porcentaje(v, 0); }
            }
          }
        },
        plugins: {
          legend: {
            display: true,
            position: "bottom",
            labels: { boxWidth: 10, boxHeight: 10, usePointStyle: true, pointStyle: "rectRounded", padding: 12 }
          },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                var item = categorias[ctx.dataIndex];
                if (!item) return "";
                if (ctx.dataset.type === "line") {
                  return "Acumulado: " + F.porcentaje(item.porcentaje_acumulado) +
                    " · categoría: " + F.porcentaje(item.porcentaje);
                }
                return "Ventas: " + F.moneda(item.ventas) + " · " + F.porcentaje(item.porcentaje) +
                  " · " + F.entero(item.pedidos) + " pedidos";
              }
            }
          }
        }
      }
    });

    respaldo(contenedor, ["Categoría", "Ventas", "% del total", "% acumulado"], categorias.map(function (c) {
      return [etiquetaCategoria(c), F.moneda(c.ventas), F.porcentaje(c.porcentaje), F.porcentaje(c.porcentaje_acumulado)];
    }));

    texto("lectura-2", lecturaCategorias(categorias));
  }

  function lecturaCategorias(categorias) {
    var primera = categorias[0];
    var ultima = categorias[categorias.length - 1];
    return "La categoría " + F.minusculaInicial(etiquetaCategoria(primera)) + " lidera con " +
      F.moneda(primera.ventas) + ", el " + F.porcentaje(primera.porcentaje) +
      " de las ventas. Las " + categorias.length + " categorías mostradas acumulan el " +
      F.porcentaje(ultima.porcentaje_acumulado) + ".";
  }

  /* ---------- Pregunta 3: estados ---------- */

  function renderEstados(datos) {
    var estados = Array.isArray(datos.estados) ? datos.estados : [];
    var contenedor = "contenedor-estados";

    if (!estados.length) {
      destruir("estados");
      alternarVacio(contenedor, true);
      texto("lectura-3", "No hay ventas por estado en el filtro seleccionado.");
      return;
    }

    alternarVacio(contenedor, false);

    crearGrafico("estados", "grafico-estados", {
      type: "bar",
      data: {
        labels: estados.map(function (e) { return e.estado; }),
        datasets: [{
          label: "Ventas",
          data: estados.map(function (e) { return e.ventas; }),
          backgroundColor: COLORES.navy,
          hoverBackgroundColor: "#2C3E60",
          borderRadius: 3,
          maxBarThickness: 34
        }]
      },
      options: {
        scales: {
          x: { grid: { display: false }, border: { display: false } },
          y: {
            beginAtZero: true,
            grid: { color: COLORES.rejilla },
            border: { display: false },
            ticks: { callback: function (v) { return F.monedaCorta(v); } }
          }
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                var item = estados[ctx.dataIndex];
                if (!item) return "";
                return [
                  "Ventas: " + F.moneda(item.ventas),
                  F.porcentaje(item.porcentaje_ventas) + " de las ventas",
                  F.entero(item.pedidos) + " pedidos · " + F.entero(item.clientes) + " clientes"
                ];
              }
            }
          }
        }
      }
    });

    respaldo(contenedor, ["Estado", "Ventas", "% de ventas", "Pedidos"], estados.map(function (e) {
      return [e.estado, F.moneda(e.ventas), F.porcentaje(e.porcentaje_ventas), F.entero(e.pedidos)];
    }));

    texto("lectura-3", lecturaEstados(estados));
  }

  function lecturaEstados(estados) {
    var primero = estados[0];
    var base = primero.estado + " concentra el " + F.porcentaje(primero.porcentaje_ventas) +
      " de las ventas, con " + F.moneda(primero.ventas) + " y " + F.entero(primero.pedidos) + " pedidos.";
    if (estados.length > 1) {
      var segundo = estados[1];
      base += " Le sigue " + segundo.estado + " con el " + F.porcentaje(segundo.porcentaje_ventas) + ".";
    }
    return base;
  }

  /* ---------- Pregunta 4: pagos ---------- */

  function nombrePago(tipo) {
    return NOMBRES_PAGO[tipo] || F.humanizar(tipo);
  }

  function renderPagos(datos) {
    var pagos = Array.isArray(datos.pagos) ? datos.pagos : [];
    var contenedor = "contenedor-pagos";

    if (!pagos.length) {
      destruir("pagos");
      alternarVacio(contenedor, true);
      texto("lectura-4", "No hay pedidos con pago en el filtro seleccionado.");
      return;
    }

    alternarVacio(contenedor, false);

    var colores = pagos.map(function (p) {
      return COLORES_PAGO[p.tipo] || COLORES.grisClaro;
    });

    crearGrafico("pagos", "grafico-pagos", {
      type: "doughnut",
      data: {
        labels: pagos.map(function (p) { return nombrePago(p.tipo); }),
        datasets: [{
          data: pagos.map(function (p) { return p.porcentaje; }),
          backgroundColor: colores,
          borderColor: COLORES.blanco,
          borderWidth: 2,
          hoverOffset: 4
        }]
      },
      options: {
        cutout: "62%",
        plugins: {
          legend: {
            display: true,
            position: "bottom",
            labels: {
              boxWidth: 9,
              boxHeight: 9,
              usePointStyle: true,
              pointStyle: "circle",
              padding: 10,
              color: COLORES.navy,
              font: { size: 11 },
              generateLabels: function (chart) {
                var conjunto = chart.data.datasets[0];
                return chart.data.labels.map(function (etiqueta, i) {
                  return {
                    text: etiqueta + " · " + F.porcentaje(conjunto.data[i], 1),
                    fillStyle: conjunto.backgroundColor[i],
                    strokeStyle: conjunto.backgroundColor[i],
                    lineWidth: 0,
                    pointStyle: "circle",
                    index: i
                  };
                });
              }
            }
          },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                var item = pagos[ctx.dataIndex];
                if (!item) return "";
                return nombrePago(item.tipo) + ": " + F.porcentaje(item.porcentaje) +
                  " (" + F.entero(item.pedidos) + " pedidos)";
              }
            }
          }
        }
      }
    });

    respaldo(contenedor, ["Tipo de pago", "Pedidos", "Porcentaje"], pagos.map(function (p) {
      return [nombrePago(p.tipo), F.entero(p.pedidos), F.porcentaje(p.porcentaje)];
    }));

    texto("lectura-4", lecturaPagos(pagos));
  }

  function lecturaPagos(pagos) {
    var primero = pagos[0];
    var textoBase = "El " + F.porcentaje(primero.porcentaje) + " de los pedidos se pagó con " +
      F.minusculaInicial(nombrePago(primero.tipo)) + " (" + F.entero(primero.pedidos) + " pedidos).";
    if (pagos.length > 1) {
      var segundo = pagos[1];
      textoBase += " Le sigue " + F.minusculaInicial(nombrePago(segundo.tipo)) +
        " con el " + F.porcentaje(segundo.porcentaje) + ".";
    }
    return textoBase;
  }

  /* ---------- Pregunta 5: entregas ---------- */

  function renderEntrega(datos) {
    var meses = Array.isArray(datos.entrega_por_mes) ? datos.entrega_por_mes : [];
    var contenedor = "contenedor-entrega";

    if (!meses.length) {
      destruir("entrega");
      alternarVacio(contenedor, true);
      texto("lectura-5", "No hay entregas comparables en el filtro seleccionado.");
      return;
    }

    alternarVacio(contenedor, false);

    crearGrafico("entrega", "grafico-entrega", {
      type: "bar",
      data: {
        labels: meses.map(function (m) { return F.mes(m.etiqueta); }),
        datasets: [
          {
            label: "Días promedio",
            data: meses.map(function (m) { return m.dias_promedio; }),
            backgroundColor: COLORES.navy,
            hoverBackgroundColor: "#2C3E60",
            borderRadius: 2,
            maxBarThickness: 18,
            yAxisID: "y",
            order: 2
          },
          {
            type: "line",
            label: "% de entregas tardías",
            data: meses.map(function (m) { return m.porcentaje_tardio; }),
            borderColor: COLORES.terracota,
            backgroundColor: COLORES.terracota,
            borderWidth: 2,
            pointRadius: 2.5,
            pointHoverRadius: 4,
            tension: 0.2,
            spanGaps: false,
            yAxisID: "y1",
            order: 1
          }
        ]
      },
      options: {
        interaction: { mode: "index", intersect: false },
        scales: {
          x: {
            grid: { display: false },
            border: { display: false },
            ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 10 }
          },
          y: {
            beginAtZero: true,
            position: "left",
            grid: { color: COLORES.rejilla },
            border: { display: false },
            title: { display: true, text: "Días", color: COLORES.gris, font: { size: 10.5 } },
            ticks: { callback: function (v) { return F.decimal(v, 0); } }
          },
          y1: {
            beginAtZero: true,
            max: 100,
            position: "right",
            grid: { display: false },
            border: { display: false },
            title: { display: true, text: "% tardíos", color: COLORES.terracota, font: { size: 10.5 } },
            ticks: {
              color: COLORES.terracota,
              callback: function (v) { return F.decimal(v, 0) + " %"; }
            }
          }
        },
        plugins: {
          legend: {
            display: true,
            position: "bottom",
            labels: { boxWidth: 10, boxHeight: 10, usePointStyle: true, pointStyle: "rectRounded", padding: 12 }
          },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                var item = meses[ctx.dataIndex];
                if (!item) return "";
                if (ctx.dataset.label.indexOf("%") === 0) {
                  return "Tardías: " + F.porcentaje(item.porcentaje_tardio);
                }
                return "Días promedio: " + F.decimal(item.dias_promedio, 2) +
                  " · " + F.entero(item.pedidos_con_entrega) + " pedidos con entrega";
              }
            }
          }
        }
      }
    });

    respaldo(contenedor, ["Mes", "Días promedio", "% tardíos", "Pedidos con entrega"], meses.map(function (m) {
      return [F.mes(m.etiqueta), F.decimal(m.dias_promedio, 2), F.porcentaje(m.porcentaje_tardio), F.entero(m.pedidos_con_entrega)];
    }));

    texto("lectura-5", lecturaEntrega(meses));
  }

  function lecturaEntrega(meses) {
    var comparables = meses.filter(function (m) {
      return esNumero(m.dias_promedio) && m.pedidos_con_entrega > 0;
    });

    if (!comparables.length) {
      return "No hay meses con días de entrega comparables en el filtro seleccionado.";
    }

    var acumuladoDias = 0;
    var acumuladoPedidos = 0;
    comparables.forEach(function (m) {
      acumuladoDias += Number(m.dias_promedio) * m.pedidos_con_entrega;
      acumuladoPedidos += Number(m.pedidos_con_entrega);
    });
    var promedio = acumuladoPedidos > 0 ? acumuladoDias / acumuladoPedidos : null;

    var conTardanza = comparables.filter(function (m) { return esNumero(m.porcentaje_tardio); });
    var peor = conTardanza.length ? conTardanza.reduce(function (a, b) {
      var volumenA = a.porcentaje_tardio * a.pedidos_con_entrega;
      var volumenB = b.porcentaje_tardio * b.pedidos_con_entrega;
      return volumenB > volumenA ? b : a;
    }) : null;

    var frase = "En promedio, la entrega tarda " + F.decimal(promedio, 2) + " días.";
    if (peor) {
      frase += " El mayor volumen de tardanzas está en " + F.mes(peor.etiqueta) +
        ", con el " + F.porcentaje(peor.porcentaje_tardio, 1) + " sobre " +
        F.entero(peor.pedidos_con_entrega) + " pedidos.";
    }
    return frase;
  }

  /* ---------- Pregunta 6: satisfacción ---------- */

  function renderSatisfaccion(datos) {
    var satisfaccion = datos.satisfaccion || {};
    var distribucion = Array.isArray(satisfaccion.distribucion) ? satisfaccion.distribucion : [];
    var contenedor = "contenedor-satisfaccion";

    if (!distribucion.length) {
      destruir("satisfaccion");
      alternarVacio(contenedor, true);
      texto("lectura-6", "No hay calificaciones en el filtro seleccionado.");
      texto("sat-a-tiempo", "Sin datos");
      texto("sat-tardia", "Sin datos");
      texto("sat-a-tiempo-pedidos", "");
      texto("sat-tardia-pedidos", "");
      return;
    }

    alternarVacio(contenedor, false);

    var colores = distribucion.map(function (d) {
      if (d.calificacion <= 2) return COLORES.terracota;
      if (d.calificacion === 3) return COLORES.grisClaro;
      return COLORES.verde;
    });

    crearGrafico("satisfaccion", "grafico-satisfaccion", {
      type: "bar",
      data: {
        labels: distribucion.map(function (d) { return String(d.calificacion); }),
        datasets: [{
          label: "Pedidos",
          data: distribucion.map(function (d) { return d.pedidos; }),
          backgroundColor: colores,
          borderRadius: 3,
          maxBarThickness: 42
        }]
      },
      options: {
        scales: {
          x: {
            grid: { display: false },
            border: { display: false },
            title: { display: true, text: "Calificación (estrellas)", color: COLORES.gris, font: { size: 10.5 } }
          },
          y: {
            beginAtZero: true,
            grid: { color: COLORES.rejilla },
            border: { display: false },
            ticks: { callback: function (v) { return F.entero(v); } }
          }
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                var item = distribucion[ctx.dataIndex];
                if (!item) return "";
                return F.entero(item.pedidos) + " pedidos · " + F.porcentaje(item.porcentaje);
              }
            }
          }
        }
      }
    });

    respaldo(contenedor, ["Calificación", "Pedidos", "Porcentaje"], distribucion.map(function (d) {
      return [String(d.calificacion), F.entero(d.pedidos), F.porcentaje(d.porcentaje)];
    }));

    texto("sat-a-tiempo", esNumero(satisfaccion.promedio_a_tiempo)
      ? F.decimal(satisfaccion.promedio_a_tiempo, 2)
      : "Sin datos");
    texto("sat-tardia", esNumero(satisfaccion.promedio_tardia)
      ? F.decimal(satisfaccion.promedio_tardia, 2)
      : "Sin datos");
    texto("sat-a-tiempo-pedidos", esNumero(satisfaccion.pedidos_a_tiempo)
      ? F.entero(satisfaccion.pedidos_a_tiempo) + " pedidos"
      : "");
    texto("sat-tardia-pedidos", esNumero(satisfaccion.pedidos_tardia)
      ? F.entero(satisfaccion.pedidos_tardia) + " pedidos"
      : "");

    texto("lectura-6", lecturaSatisfaccion(satisfaccion, distribucion));
  }

  function lecturaSatisfaccion(satisfaccion, distribucion) {
    var cinco = null;
    distribucion.forEach(function (d) {
      if (Number(d.calificacion) === 5) cinco = d;
    });

    var partes = [];
    if (cinco) {
      partes.push("El " + F.porcentaje(cinco.porcentaje) + " de los pedidos calificados recibió 5 estrellas");
    }
    if (esNumero(satisfaccion.promedio)) {
      partes.push("la calificación promedio es " + F.decimal(satisfaccion.promedio, 2));
    }

    var frase = partes.length ? partes.join(" y ") + "." : "No hay promedio general de calificaciones.";

    if (esNumero(satisfaccion.promedio_a_tiempo) && esNumero(satisfaccion.promedio_tardia)) {
      frase += " Con entrega a tiempo el promedio es " + F.decimal(satisfaccion.promedio_a_tiempo, 2) +
        " y con entrega tardía cae a " + F.decimal(satisfaccion.promedio_tardia, 2) + ".";
    }
    return frase;
  }

  /* ---------- Pregunta 7: vendedores ---------- */

  function renderVendedores(datos) {
    var vendedores = Array.isArray(datos.vendedores) ? datos.vendedores : [];
    var tabla = $("tabla-vendedores");
    if (!tabla) return;
    var cuerpo = tabla.querySelector("tbody");
    cuerpo.textContent = "";

    if (!vendedores.length) {
      var filaVacia = document.createElement("tr");
      var celdaVacia = document.createElement("td");
      celdaVacia.colSpan = 6;
      celdaVacia.className = "vacio-fila";
      celdaVacia.textContent = "Sin vendedores con ventas en el filtro seleccionado.";
      filaVacia.appendChild(celdaVacia);
      cuerpo.appendChild(filaVacia);
      texto("lectura-7", "No hay vendedores con ventas en el filtro seleccionado.");
      return;
    }

    vendedores.forEach(function (vendedor, indice) {
      var fila = document.createElement("tr");

      var posicion = document.createElement("td");
      posicion.className = "pos";
      posicion.textContent = String(indice + 1);
      fila.appendChild(posicion);

      var codigo = document.createElement("td");
      codigo.className = "codigo";
      codigo.textContent = String(vendedor.id_vendedor || "").slice(0, 8);
      codigo.title = String(vendedor.id_vendedor || "");
      fila.appendChild(codigo);

      var ciudad = document.createElement("td");
      ciudad.textContent = F.humanizar(vendedor.ciudad);
      ciudad.title = F.humanizar(vendedor.ciudad);
      fila.appendChild(ciudad);

      var estadoVendedor = document.createElement("td");
      estadoVendedor.textContent = vendedor.estado || "—";
      fila.appendChild(estadoVendedor);

      var ventas = document.createElement("td");
      ventas.className = "num";
      ventas.textContent = F.moneda(vendedor.ventas);
      fila.appendChild(ventas);

      var pedidos = document.createElement("td");
      pedidos.className = "num";
      pedidos.textContent = F.entero(vendedor.pedidos);
      fila.appendChild(pedidos);

      cuerpo.appendChild(fila);
    });

    texto("lectura-7", lecturaVendedores(vendedores));
  }

  function lecturaVendedores(vendedores) {
    var primero = vendedores[0];
    var codigo = String(primero.id_vendedor || "").slice(0, 8);
    var frase = "El vendedor " + codigo + " (" + F.humanizar(primero.ciudad) + ", " +
      (primero.estado || "—") + ") lidera con " + F.moneda(primero.ventas) +
      " en " + F.entero(primero.pedidos) + " pedidos.";
    if (vendedores.length > 1) {
      frase += " La tabla lista los " + vendedores.length + " vendedores con más ventas.";
    }
    return frase;
  }

  /* ---------- Gráficos y respaldos ---------- */

  function crearGrafico(clave, canvasId, configuracion) {
    if (!chartDisponible) return;
    var lienzo = $(canvasId);
    if (!lienzo) return;
    if (graficos[clave]) {
      graficos[clave].destroy();
      delete graficos[clave];
    }
    configuracion.options = configuracion.options || {};
    configuracion.options.responsive = true;
    configuracion.options.maintainAspectRatio = false;
    if (!configuracion.options.interaction && configuracion.type !== "doughnut") {
      configuracion.options.interaction = { mode: "index", intersect: false };
    }
    graficos[clave] = new window.Chart(lienzo, configuracion);
  }

  function destruir(clave) {
    if (graficos[clave]) {
      graficos[clave].destroy();
      delete graficos[clave];
    }
  }

  function alternarVacio(contenedorId, vacio) {
    var contenedor = $(contenedorId);
    if (!contenedor) return;
    var lienzo = contenedor.querySelector("canvas");
    var aviso = contenedor.querySelector(".vacio");
    if (!aviso) {
      aviso = document.createElement("p");
      aviso.className = "vacio";
      aviso.textContent = "Sin datos para el filtro seleccionado.";
      contenedor.appendChild(aviso);
    }
    if (lienzo) lienzo.hidden = vacio;
    aviso.hidden = !vacio;
  }

  function respaldo(contenedorId, cabeceras, filas) {
    if (chartDisponible) return;
    var contenedor = $(contenedorId);
    if (!contenedor) return;

    contenedor.classList.add("con-respaldo");

    var lienzo = contenedor.querySelector("canvas");
    if (lienzo) lienzo.hidden = true;

    var envoltura = contenedor.querySelector(".tabla-envoltura");
    if (!envoltura) {
      envoltura = document.createElement("div");
      envoltura.className = "tabla-envoltura";
      contenedor.appendChild(envoltura);
    }

    var tabla = envoltura.querySelector("table.respaldo");
    if (!tabla) {
      tabla = document.createElement("table");
      tabla.className = "tabla respaldo";
      var thead = document.createElement("thead");
      var fila = document.createElement("tr");
      cabeceras.forEach(function (cabecera, indice) {
        var th = document.createElement("th");
        th.scope = "col";
        th.textContent = cabecera;
        if (indice > 0) th.className = "num";
        fila.appendChild(th);
      });
      thead.appendChild(fila);
      tabla.appendChild(thead);
      tabla.appendChild(document.createElement("tbody"));
      envoltura.appendChild(tabla);
    }

    var cuerpo = tabla.querySelector("tbody");
    cuerpo.textContent = "";
    filas.forEach(function (valores) {
      var fila = document.createElement("tr");
      valores.forEach(function (valor, indice) {
        var celda = document.createElement("td");
        celda.textContent = valor;
        if (indice > 0) celda.className = "num";
        fila.appendChild(celda);
      });
      cuerpo.appendChild(fila);
    });
  }

  document.addEventListener("DOMContentLoaded", iniciar);
})();
