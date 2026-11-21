// Reglas del cobro (HU7): métodos combinados, conversión a bolívares y vuelto.

import { aCentavos } from "./dinero";

export const METODOS = [
  { id: "efectivo", nombre: "Efectivo", monedas: ["USD", "VES"] },
  { id: "pago_movil", nombre: "Pago móvil", monedas: ["VES"] },
  { id: "transferencia", nombre: "Transferencia", monedas: ["VES", "USD"] },
  { id: "zelle", nombre: "Zelle", monedas: ["USD"] },
  { id: "tarjeta", nombre: "Tarjeta", monedas: ["VES", "USD"] },
];

export const OPCIONES_VUELTO = [
  { metodo: "efectivo", moneda: "USD", nombre: "Efectivo $" },
  { metodo: "efectivo", moneda: "VES", nombre: "Efectivo Bs" },
  { metodo: "pago_movil", moneda: "VES", nombre: "Pago móvil Bs" },
];

// Tolerancia de un centavo por el redondeo de los bolívares (igual que el backend).
const TOLERANCIA_CENTAVOS = 1;

let siguienteClave = 1;

export function pagoInicial(totalCentavos) {
  return { clave: 0, metodo: "efectivo", moneda: "USD", monto: (totalCentavos / 100).toFixed(2), referencia: "" };
}

export function pagoNuevo(hayTasa) {
  return {
    clave: siguienteClave++,
    metodo: hayTasa ? "pago_movil" : "zelle",
    moneda: hayTasa ? "VES" : "USD",
    monto: "",
    referencia: "",
  };
}

// Sin tasa del día solo se aceptan dólares.
export function monedasDisponibles(metodo, tasa) {
  return metodo.monedas.filter((m) => m === "USD" || tasa);
}

export function metodoDisponible(metodo, tasa) {
  return monedasDisponibles(metodo, tasa).length > 0;
}

// Al cambiar de método se conserva la moneda si el nuevo método la acepta.
export function conMetodo(pago, metodo, tasa) {
  const monedas = monedasDisponibles(metodo, tasa);
  return { metodo: metodo.id, moneda: monedas.includes(pago.moneda) ? pago.moneda : monedas[0] };
}

// Equivalente en centavos de dólar de un pago, redondeado igual que el backend.
export function centavosUsd(pago, tasa) {
  if (pago.moneda === "USD") return aCentavos(pago.monto);
  return tasa ? Math.round((Number(pago.monto || 0) / tasa) * 100) : 0;
}

export function resumen(pagos, totalCentavos, tasa) {
  const pagado = pagos.reduce((suma, p) => suma + centavosUsd(p, tasa), 0);
  const diferencia = pagado - totalCentavos;
  const falta = Math.max(-diferencia, 0);
  return {
    pagadoCentavos: pagado,
    faltaCentavos: falta,
    vueltoCentavos: Math.max(diferencia, 0),
    completo: falta <= TOLERANCIA_CENTAVOS,
  };
}

// Monto a entregar de vuelto, en la moneda elegida.
export function montoVuelto(vueltoCentavos, opcion, tasa) {
  return opcion.moneda === "USD" ? vueltoCentavos / 100 : Math.round(vueltoCentavos * tasa) / 100;
}

// Monto que completa lo que falta, en la moneda del pago.
export function montoRestante(pago, pagos, totalCentavos, tasa) {
  const otros = pagos.filter((p) => p.clave !== pago.clave).reduce((s, p) => s + centavosUsd(p, tasa), 0);
  const resto = Math.max(totalCentavos - otros, 0);
  return (pago.moneda === "USD" ? resto / 100 : (resto * tasa) / 100).toFixed(2);
}

// Pagos como los espera el backend, con el vuelto como un pago más.
export function pagosParaEnviar(pagos, vueltoCentavos, opcionVuelto, tasa) {
  const lista = pagos
    .filter((p) => Number(p.monto) > 0)
    .map((p) => ({
      tipo: "cobro",
      metodo_pago: p.metodo,
      moneda: p.moneda,
      monto: Number(p.monto).toFixed(2),
      referencia: p.referencia || null,
    }));
  if (vueltoCentavos > TOLERANCIA_CENTAVOS) {
    lista.push({
      tipo: "vuelto",
      metodo_pago: opcionVuelto.metodo,
      moneda: opcionVuelto.moneda,
      monto: montoVuelto(vueltoCentavos, opcionVuelto, tasa).toFixed(2),
    });
  }
  return lista;
}

export function hayVuelto(vueltoCentavos) {
  return vueltoCentavos > TOLERANCIA_CENTAVOS;
}
