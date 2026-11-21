import { usePedidosRetiroController } from "@/controllers/pedidosRetiroController";
import CobroView from "@/views/cobro/CobroView";
import { MensajeError, Modal } from "@/views/compartido/componentes";
import { bs, haceCuanto, usd } from "@/views/compartido/formato";

import estilos from "./pos-pedidos.module.css";

// Pedidos online con retiro en tienda (HU17): cuando el cliente llega, el
// cajero cobra los que se pagan al retirar (entra a su turno) o entrega los
// que ya se pagaron en línea.
export default function PedidosRetiroView({ tasa, onCerrar, onCambio }) {
  const p = usePedidosRetiroController(onCambio);

  if (p.cobrando) {
    return (
      <CobroView
        pedido={p.cobrando}
        tipo={p.cobrando.tipo_cliente}
        totalCentavos={p.totalCentavos}
        tasa={tasa}
        registrar={p.registrar}
        onCerrar={p.cerrarCobro}
        onRegistrada={p.alCobrar}
      />
    );
  }

  return (
    <Modal antetitulo="Tienda online · retiro en tienda" titulo="Pedidos por retirar" onCerrar={onCerrar}>
      {p.cobrado && (
        <div className={estilos.cobrado}>
          ✓ Pedido #{p.cobrado.numero} de {p.cobrado.cliente} cobrado ({usd(p.cobrado.total)}).
          {p.cobrado.vueltos.map((v, i) => (
            <span key={i}>
              {" "}
              Vuelto: <b>{v.moneda === "VES" ? bs(v.monto) : usd(v.monto)}</b> ({v.metodo_pago}).
            </span>
          ))}
        </div>
      )}
      {p.entregado && (
        <div className={estilos.cobrado}>
          ✓ Pedido #{p.entregado.numero} entregado a {p.entregado.cliente}.
        </div>
      )}
      <MensajeError>{p.error ?? p.errorAccion}</MensajeError>
      {p.cargando && <p className={estilos.vacio}>Cargando…</p>}
      {p.pedidos?.length === 0 && <p className={estilos.vacio}>No hay pedidos para retirar en esta sede.</p>}

      <div className={estilos.lista}>
        {p.pedidos?.map((pedido) => (
          <article key={pedido.id} className={`${estilos.pedido} ${pedido.listo ? "" : estilos.enPreparacion}`}>
            <div className={estilos.arriba}>
              <span>
                <b>
                  #{pedido.numero} · {pedido.cliente}
                </b>
                <small>
                  {pedido.telefono ? `${pedido.telefono} · ` : ""}
                  {haceCuanto(pedido.fecha)}
                </small>
              </span>
              <span className={estilos.derecha}>
                <b className={estilos.total}>{usd(pedido.total)}</b>
                <span className={pedido.pagado ? estilos.pagado : estilos.porCobrar}>
                  {pedido.pagado ? "Ya pagado en línea" : "Cobrar al retirar"}
                </span>
              </span>
            </div>
            <p className={estilos.lineas}>
              {pedido.lineas.map((l) => `${l.cantidad}× ${l.nombre}`).join(" · ")}
            </p>
            {pedido.listo && pedido.pagado && (
              <button onClick={() => p.entregar(pedido)} className={estilos.entregar}>
                Entregar al cliente ✓
              </button>
            )}
            {pedido.listo && !pedido.pagado && (
              <button onClick={() => p.abrirCobro(pedido)} className={estilos.cobrar}>
                Cobrar y entregar →
              </button>
            )}
            {!pedido.listo && (
              <p className={estilos.estado}>{pedido.estado}: todavía lo están preparando.</p>
            )}
          </article>
        ))}
      </div>
    </Modal>
  );
}
