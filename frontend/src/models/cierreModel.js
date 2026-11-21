// Cierre de turno y arqueo multimoneda (HU12).

import { api } from "./api";
import { aCentavos } from "./dinero";

// Resumen del turno abierto: ventas y lo esperado por método de pago y moneda.
export function obtenerCierre() {
  return api("pos/cierre");
}

// `contados` = { "efectivo:USD": "28.50", ... }. Devuelve el reporte final.
export function cerrarCaja(lineas, contados, observaciones) {
  return api("pos/cierre", {
    metodo: "POST",
    datos: {
      conteos: lineas.map((l) => ({ metodo_pago: l.metodo_pago, moneda: l.moneda, monto: contados[l.clave] })),
      observaciones,
    },
  });
}

// Lo que se cuenta a mano: el efectivo. El resto se verifica en el banco o el punto.
export function esEfectivo(linea) {
  return linea.metodo_pago === "efectivo";
}

// Contado − esperado en centavos, o null si aún no se escribió.
export function diferenciaCentavos(linea, contado) {
  if (contado === undefined || contado === "") return null;
  return aCentavos(contado) - aCentavos(linea.esperado);
}

export function faltanConteos(lineas, contados) {
  return lineas.some((l) => contados[l.clave] === undefined || contados[l.clave] === "");
}

// Hay descuadre si alguna línea contada no coincide con lo esperado.
export function hayDescuadre(lineas, contados) {
  return lineas.some((l) => {
    const diferencia = diferenciaCentavos(l, contados[l.clave]);
    return diferencia !== null && diferencia !== 0;
  });
}
