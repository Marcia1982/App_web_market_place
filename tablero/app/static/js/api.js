/* Acceso a la API del tablero: fetch, lectura de JSON y errores en español. */
(function (global) {
  "use strict";

  var MENSAJE_BASE = "No se pudieron obtener los datos del tablero.";

  function mensajeDeError(cuerpo) {
    if (cuerpo && cuerpo.error && typeof cuerpo.error.mensaje === "string") {
      return cuerpo.error.mensaje;
    }
    return MENSAJE_BASE;
  }

  async function pedir(url) {
    var respuesta;
    try {
      respuesta = await fetch(url, {
        method: "GET",
        headers: { Accept: "application/json" },
        cache: "no-store"
      });
    } catch (error) {
      throw new Error("No se pudo conectar con el servidor del tablero.");
    }

    var cuerpo = null;
    try {
      cuerpo = await respuesta.json();
    } catch (error) {
      cuerpo = null;
    }

    if (!respuesta.ok) {
      throw new Error(mensajeDeError(cuerpo));
    }
    if (cuerpo === null) {
      throw new Error(MENSAJE_BASE);
    }
    return cuerpo;
  }

  var Api = {
    filtros: function () {
      return pedir("/api/filtros");
    },
    datos: function (anio, estado) {
      var parametros = new URLSearchParams();
      if (anio) parametros.set("anio", anio);
      if (estado) parametros.set("estado", estado);
      var consulta = parametros.toString();
      return pedir("/api/datos" + (consulta ? "?" + consulta : ""));
    }
  };

  global.Api = Api;
})(window);
