import { METODOS, metodoDisponible } from "@/models/cobroModel";
import { subtotalCentavos } from "@/models/dinero";
import { precioDe } from "@/models/ventaModel";
import { ICONOS_PAGO } from "@/views/compartido/componentes";
import { bs, cantidad, usd } from "@/views/compartido/formato";

import estilos from "./cobro.module.css";

// Lo que se está cobrando (maqueta: .item-list).
export function Cuenta({ lineas, tipo }) {
  return (
    <div className={estilos.cuenta}>
      {lineas.map((l) => (
        <div key={l.producto.id} className={estilos.itemCuenta}>
          <span>
            <b>{cantidad(l.cantidad)}×</b>
            {l.producto.nombre}
          </span>
          <span>{usd(subtotalCentavos(l.cantidad, precioDe(l.producto, tipo)) / 100)}</span>
        </div>
      ))}
    </div>
  );
}

// Las líneas de un pedido online (ya traen su subtotal).
export function CuentaPedido({ lineas }) {
  return (
    <div className={estilos.cuenta}>
      {lineas.map((l, i) => (
        <div key={i} className={estilos.itemCuenta}>
          <span>
            <b>{cantidad(l.cantidad)}×</b>
            {l.nombre}
          </span>
          <span>{usd(l.subtotal)}</span>
        </div>
      ))}
    </div>
  );
}

// Un pago: método, moneda, monto y referencia.
export function FilaPago({ pago, cobro, sePuedeQuitar }) {
  const metodo = METODOS.find((m) => m.id === pago.metodo);
  return (
    <div className={estilos.pago}>
      <div className={estilos.metodos}>
        {METODOS.map((m) => (
          <button
            key={m.id}
            disabled={!metodoDisponible(m, cobro.tasaNum)}
            onClick={() => cobro.elegirMetodo(pago, m)}
            title={m.nombre}
            className={`${estilos.metodo} ${pago.metodo === m.id ? estilos.metodoElegido : ""}`}
          >
            {ICONOS_PAGO[m.id]}
            {m.nombre}
          </button>
        ))}
      </div>

      <div className={estilos.filaMonto}>
        {metodo.monedas.length > 1 && (
          <div className={estilos.monedas}>
            {metodo.monedas.map((moneda) => (
              <button
                key={moneda}
                disabled={moneda === "VES" && !cobro.tasaNum}
                onClick={() => cobro.elegirMoneda(pago, moneda)}
                className={`${estilos.moneda} ${pago.moneda === moneda ? estilos.monedaElegida : ""}`}
              >
                {moneda === "USD" ? "$" : "Bs"}
              </button>
            ))}
          </div>
        )}
        <div className={estilos.monto}>
          <span>{pago.moneda === "USD" ? "$" : "Bs"}</span>
          <input
            type="number"
            min="0"
            step="0.01"
            inputMode="decimal"
            value={pago.monto}
            onChange={(e) => cobro.cambiarMonto(pago, e.target.value)}
          />
        </div>
        <button onClick={() => cobro.completar(pago)} className={estilos.enlace}>
          Resto
        </button>
        {sePuedeQuitar && (
          <button onClick={() => cobro.quitarPago(pago)} aria-label="Quitar pago" className={estilos.quitar}>
            ✕
          </button>
        )}
      </div>

      {pago.metodo !== "efectivo" && (
        <input
          value={pago.referencia}
          onChange={(e) => cobro.cambiarReferencia(pago, e.target.value)}
          placeholder="N.° de referencia / confirmación"
          className={estilos.referencia}
        />
      )}
    </div>
  );
}

export function FilaTasa({ tasa }) {
  return (
    <div className={estilos.tasa}>
      <span>Tasa aplicada</span>
      <span>{tasa ? `$1 = ${bs(tasa.tasa)} (${tasa.fuente})` : "Sin tasa: solo cobros en dólares"}</span>
    </div>
  );
}

// Total, pagado y lo que falta o el vuelto a entregar.
export function Resumen({ cobro, totalCentavos }) {
  const { tasaNum } = cobro;
  return (
    <div>
      <div className={estilos.fila}>
        <span>Total a cobrar</span>
        <b>{usd(totalCentavos / 100)}</b>
      </div>
      {tasaNum && (
        <div className={`${estilos.fila} ${estilos.filaSuave}`}>
          <span />
          <span>≈ {bs((totalCentavos / 100) * tasaNum)}</span>
        </div>
      )}
      <div className={estilos.fila}>
        <span>Pagado</span>
        <b>{usd(cobro.pagadoCentavos / 100)}</b>
      </div>

      {!cobro.completo && (
        <p className={estilos.falta}>
          Falta {usd(cobro.faltaCentavos / 100)}
          {tasaNum && ` (≈ ${bs((cobro.faltaCentavos / 100) * tasaNum)})`}
        </p>
      )}

      {cobro.hayVuelto && (
        <div className={estilos.vuelto}>
          <p className={estilos.vueltoTexto}>
            Vuelto: {cobro.opcionVuelto.moneda === "USD" ? usd(cobro.montoVuelto) : bs(cobro.montoVuelto)}
          </p>
          <div className={estilos.opcionesVuelto}>
            {cobro.opcionesVuelto.map((opcion) => (
              <button
                key={opcion.nombre}
                onClick={() => cobro.elegirVuelto(opcion)}
                className={`${estilos.opcionVuelto} ${
                  cobro.opcionVuelto === opcion ? estilos.opcionVueltoElegida : ""
                }`}
              >
                {opcion.nombre}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
