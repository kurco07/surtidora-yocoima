import { useCobroController } from "@/controllers/cobroController";
import { MensajeError, Modal } from "@/views/compartido/componentes";
import { usd } from "@/views/compartido/formato";

import estilos from "./cobro.module.css";
import { Cuenta, CuentaPedido, FilaPago, FilaTasa, Resumen } from "./componentes";

// Cobro con métodos combinados y vuelto multimoneda (HU7). Con `pedido` (y
// `registrar`) cobra un pedido online que se paga al retirarlo.
export default function CobroView({
  lineas,
  tipo,
  cliente,
  totalCentavos,
  tasa,
  nota,
  pedido,
  registrar,
  onCerrar,
  onRegistrada,
}) {
  const cobro = useCobroController({ lineas, cliente, totalCentavos, tasa, nota, registrar, onRegistrada });

  return (
    <Modal
      antetitulo={pedido ? `Pedido online · ${pedido.cliente}` : `Nueva venta · ${cliente ? cliente.nombre : "Mostrador"}`}
      titulo={pedido ? `Cobrar pedido #${pedido.numero}` : "Cobrar venta"}
      onCerrar={onCerrar}
    >
      {pedido ? <CuentaPedido lineas={pedido.lineas} /> : <Cuenta lineas={lineas} tipo={tipo} />}

      <p className={estilos.seccion}>Pagos · precios {tipo}</p>
      <div className={estilos.pagos}>
        {cobro.pagos.map((pago) => (
          <FilaPago key={pago.clave} pago={pago} cobro={cobro} sePuedeQuitar={cobro.pagos.length > 1} />
        ))}
      </div>
      <button onClick={cobro.agregarPago} className={estilos.agregarPago}>
        + Agregar otro método de pago
      </button>

      <FilaTasa tasa={tasa} />
      <Resumen cobro={cobro} totalCentavos={totalCentavos} />

      <p className={estilos.consejo}>
        Verifica que el comprobante que muestra el cliente coincida con el monto y la tasa antes de confirmar.
      </p>

      <MensajeError>{cobro.error}</MensajeError>

      <div className={estilos.acciones}>
        <button onClick={onCerrar} className={estilos.cancelar}>
          Cancelar
        </button>
        <button onClick={cobro.confirmar} disabled={!cobro.puedeConfirmar} className={estilos.confirmar}>
          {cobro.enviando ? "Registrando…" : `✓ Confirmar cobro — ${usd(totalCentavos / 100)}`}
        </button>
      </div>
    </Modal>
  );
}
