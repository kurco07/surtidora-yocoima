// Controlador del cobro: lista de pagos, vuelto y confirmación.

import { useState } from "react";

import {
  OPCIONES_VUELTO,
  conMetodo,
  hayVuelto,
  montoRestante,
  montoVuelto,
  pagoInicial,
  pagoNuevo,
  pagosParaEnviar,
  resumen,
} from "@/models/cobroModel";
import { registrarVenta } from "@/models/posModel";

// `registrar(pagos)` opcional: cobra otra cosa (ej. un pedido online que se
// paga al retirar) en lugar de registrar una venta nueva con `lineas`.
export function useCobroController({ lineas, cliente, totalCentavos, tasa, nota, registrar, onRegistrada }) {
  const tasaNum = tasa ? Number(tasa.tasa) : null;
  const [pagos, setPagos] = useState(() => [pagoInicial(totalCentavos)]);
  const [opcionVuelto, setOpcionVuelto] = useState(OPCIONES_VUELTO[0]);
  const [error, setError] = useState(null);
  const [enviando, setEnviando] = useState(false);

  const cuentas = resumen(pagos, totalCentavos, tasaNum);

  function cambiar(clave, cambios) {
    setPagos((lista) => lista.map((p) => (p.clave === clave ? { ...p, ...cambios } : p)));
  }

  async function confirmar() {
    setError(null);
    setEnviando(true);
    try {
      const pagosEnviar = pagosParaEnviar(pagos, cuentas.vueltoCentavos, opcionVuelto, tasaNum);
      const venta = registrar
        ? await registrar(pagosEnviar)
        : await registrarVenta({
            cliente,
            lineas: lineas.map((l) => ({ ...l, cantidad: Number(l.cantidad) })),
            pagos: pagosEnviar,
            observaciones: nota,
          });
      onRegistrada(venta);
    } catch (e) {
      setError(e.message);
      setEnviando(false);
    }
  }

  return {
    tasaNum,
    pagos,
    ...cuentas,
    hayVuelto: hayVuelto(cuentas.vueltoCentavos),
    montoVuelto: montoVuelto(cuentas.vueltoCentavos, opcionVuelto, tasaNum),
    opcionesVuelto: OPCIONES_VUELTO.filter((o) => o.moneda === "USD" || tasaNum),
    opcionVuelto,
    elegirVuelto: setOpcionVuelto,
    elegirMetodo: (pago, metodo) => cambiar(pago.clave, conMetodo(pago, metodo, tasaNum)),
    elegirMoneda: (pago, moneda) => cambiar(pago.clave, { moneda }),
    cambiarMonto: (pago, monto) => cambiar(pago.clave, { monto }),
    cambiarReferencia: (pago, referencia) => cambiar(pago.clave, { referencia }),
    completar: (pago) => cambiar(pago.clave, { monto: montoRestante(pago, pagos, totalCentavos, tasaNum) }),
    agregarPago: () => setPagos((lista) => [...lista, pagoNuevo(Boolean(tasaNum))]),
    quitarPago: (pago) => setPagos((lista) => lista.filter((p) => p.clave !== pago.clave)),
    error,
    enviando,
    puedeConfirmar: cuentas.completo && !enviando,
    confirmar,
  };
}
