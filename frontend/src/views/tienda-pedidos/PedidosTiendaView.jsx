"use client";

import Link from "next/link";

import { usePedidosTiendaController } from "@/controllers/pedidosTiendaController";
import { urlComprobante } from "@/models/tiendaModel";
import { MensajeError } from "@/views/compartido/componentes";
import { bs, cantidad, usd } from "@/views/compartido/formato";
import { MarcoTienda } from "@/views/tienda-marco/componentes";

import estilos from "./tienda-pedidos.module.css";

const COLORES = {
  pendiente: estilos.chipPendiente,
  cancelada: estilos.chipCancelado,
  listo_despacho: estilos.chipListo,
  entregado: estilos.chipListo,
  completada: estilos.chipListo,
};

function fecha(valor) {
  return new Date(valor).toLocaleString("es-VE", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}

// "Mis pedidos" del cliente en la tienda online (HU16).
export default function PedidosTiendaView({ empresa }) {
  const p = usePedidosTiendaController(empresa);

  if (p.error) {
    return (
      <main className={estilos.pantalla}>
        <MensajeError>{p.error}</MensajeError>
      </main>
    );
  }
  if (p.cargando) return <p className={estilos.mensaje}>Cargando tus pedidos…</p>;

  return (
    <main className={estilos.pantalla}>
      <MarcoTienda
        empresa={empresa}
        nombre={p.tienda.empresa.nombre}
        cliente={p.cliente}
        activa="pedidos"
        onSalir={p.salir}
      />

      <div className={estilos.contenido}>
        {p.nuevo && (
          <div className={estilos.exito}>
            <b>¡Recibimos tu pedido #{p.nuevo.numero}!</b>
            <span>
              {p.nuevo.estado_texto === "Pagas al retirar"
                ? "Te avisaremos cuando esté listo para retirar; lo pagas en la caja."
                : "Estamos verificando tu pago. Aquí verás cuando lo confirmemos."}
            </span>
          </div>
        )}

        {p.pedidos.length === 0 && (
          <div className={estilos.vacio}>
            <p>Todavía no tienes pedidos.</p>
            <Link href={`/tienda/${empresa}`} className={estilos.boton}>
              Ver el catálogo
            </Link>
          </div>
        )}

        {p.pedidos.map((pedido) => (
          <article key={pedido.id} className={estilos.pedido}>
            <button type="button" onClick={() => p.abrir(pedido.id)} className={estilos.resumen}>
              <span>
                <b>Pedido #{pedido.numero}</b>
                <small>
                  {fecha(pedido.fecha)} · {pedido.items} {pedido.items === 1 ? "producto" : "productos"} ·{" "}
                  {pedido.tipo_entrega === "delivery" ? "Delivery" : `Retiro en ${pedido.sede}`}
                </small>
              </span>
              <span className={estilos.derecha}>
                <b>{usd(pedido.total)}</b>
                <span className={`${estilos.chip} ${COLORES[pedido.estado] ?? estilos.chipEnCurso}`}>
                  {pedido.estado_texto}
                </span>
              </span>
            </button>
            {p.elegido === pedido.id && <Detalle detalle={p.detalle} empresa={empresa} />}
          </article>
        ))}
      </div>
    </main>
  );
}

function Detalle({ detalle, empresa }) {
  if (!detalle) return <p className={estilos.cargandoDetalle}>Cargando…</p>;
  return (
    <div className={estilos.detalle}>
      {detalle.motivo_cancelacion && (
        <p className={estilos.motivo}>
          <b>Motivo:</b> {detalle.motivo_cancelacion}
        </p>
      )}
      {detalle.lineas.map((l, i) => (
        <div key={i} className={estilos.linea}>
          <span>
            {cantidad(l.cantidad)}
            {l.unidad === "uds" ? "×" : ` ${l.unidad}`} {l.nombre}
          </span>
          <span>{usd(l.subtotal)}</span>
        </div>
      ))}
      {Number(detalle.costo_envio) > 0 && (
        <div className={estilos.linea}>
          <span>Delivery</span>
          <span>{usd(detalle.costo_envio)}</span>
        </div>
      )}
      <div className={`${estilos.linea} ${estilos.total}`}>
        <span>Total</span>
        <span>{usd(detalle.total)}</span>
      </div>

      {detalle.direccion && (
        <p className={estilos.dato}>
          📍 {detalle.direccion.alias ? `${detalle.direccion.alias}: ` : ""}
          {detalle.direccion.direccion}
        </p>
      )}
      {detalle.pago && (
        <p className={estilos.dato}>
          💳 {detalle.pago.metodo} · {detalle.pago.moneda === "VES" ? bs(detalle.pago.monto) : usd(detalle.pago.monto)}
          {detalle.pago.referencia && ` · Ref. ${detalle.pago.referencia}`}
          {detalle.pago.tiene_comprobante && (
            <>
              {" · "}
              <a href={urlComprobante(empresa, detalle.id)} target="_blank" rel="noreferrer">
                Ver comprobante
              </a>
            </>
          )}
        </p>
      )}
      {detalle.pagar_al_retirar && <p className={estilos.dato}>💵 Pagas en efectivo en la caja al retirar.</p>}
      {detalle.observaciones && <p className={estilos.dato}>📝 Tu nota: {detalle.observaciones}</p>}
    </div>
  );
}
