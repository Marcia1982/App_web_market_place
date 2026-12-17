/* Formato de números, moneda y fechas en es-CO para el tablero Olist. */
(function (global) {
  "use strict";

  var MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sep", "oct", "nov", "dic"];

  var nfEntero = new Intl.NumberFormat("es-CO", {
    maximumFractionDigits: 0
  });

  var nfDecimal2 = new Intl.NumberFormat("es-CO", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
  });

  var nfDecimal1 = new Intl.NumberFormat("es-CO", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1
  });

  var nfFecha = new Intl.DateTimeFormat("es-CO", {
    day: "numeric",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit"
  });

  function vacio(valor) {
    return valor === null || valor === undefined || Number.isNaN(Number(valor));
  }

  function entero(valor) {
    if (vacio(valor)) return "—";
    return nfEntero.format(Number(valor));
  }

  function decimal(valor, decimales) {
    if (vacio(valor)) return "—";
    var n = Number(valor);
    if (decimales === 1) return nfDecimal1.format(n);
    if (decimales === 0) return nfEntero.format(n);
    return nfDecimal2.format(n);
  }

  function moneda(valor) {
    if (vacio(valor)) return "—";
    return "R$ " + nfDecimal2.format(Number(valor));
  }

  function monedaCorta(valor) {
    if (vacio(valor)) return "—";
    var n = Number(valor);
    var absoluto = Math.abs(n);
    if (absoluto >= 1000000) return "R$ " + nfDecimal1.format(n / 1000000) + " mi";
    if (absoluto >= 1000) return "R$ " + nfEntero.format(n / 1000) + " mil";
    return moneda(n);
  }

  function porcentaje(valor, decimales) {
    if (vacio(valor)) return "—";
    if (decimales === 1) return nfDecimal1.format(Number(valor)) + " %";
    if (decimales === 0) return nfEntero.format(Number(valor)) + " %";
    return nfDecimal2.format(Number(valor)) + " %";
  }

  function mes(etiqueta) {
    if (!etiqueta) return "—";
    var partes = String(etiqueta).split("-");
    if (partes.length < 2) return String(etiqueta);
    var indice = parseInt(partes[1], 10) - 1;
    if (indice < 0 || indice > 11) return String(etiqueta);
    return MESES_CORTOS[indice] + " " + partes[0];
  }

  function fechaHora(iso) {
    if (!iso) return "—";
    var fecha = new Date(iso);
    if (isNaN(fecha.getTime())) return "—";
    return nfFecha.format(fecha);
  }

  function humanizar(texto) {
    if (!texto) return "Sin dato";
    var limpio = String(texto).replace(/_/g, " ").trim();
    if (!limpio) return "Sin dato";
    return limpio.charAt(0).toUpperCase() + limpio.slice(1).toLowerCase();
  }

  function minusculaInicial(texto) {
    if (!texto) return "";
    return texto.charAt(0).toLowerCase() + texto.slice(1);
  }

  global.Formato = {
    entero: entero,
    decimal: decimal,
    moneda: moneda,
    monedaCorta: monedaCorta,
    porcentaje: porcentaje,
    mes: mes,
    fechaHora: fechaHora,
    humanizar: humanizar,
    minusculaInicial: minusculaInicial
  };
})(window);
