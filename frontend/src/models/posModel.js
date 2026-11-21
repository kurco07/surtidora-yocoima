// Datos del punto de venta que vienen del backend.

import { api } from "./api";

// Turno abierto del cajero (o null) y las cajas de sus sedes.
export function obtenerEstado() {
  return api("pos/estado");
}

export function abrirTurno({ caja, fondoUsd, fondoVes }) {
  return api("pos/turno", {
    metodo: "POST",
    datos: { caja, fondo_usd: fondoUsd || 0, fondo_ves: fondoVes || 0 },
  });
}

// Productos disponibles en la sede del turno, con precios y stock.
export function obtenerCatalogo() {
  return api("pos/catalogo");
}

export function buscarClientes(texto) {
  return api(`pos/clientes?q=${encodeURIComponent(texto)}`);
}

export function registrarVenta({ cliente, lineas, pagos, observaciones }) {
  return api("pos/ventas", {
    metodo: "POST",
    datos: {
      cliente: cliente?.id ?? null,
      lineas: lineas.map((l) => ({ producto: l.producto.id, cantidad: String(l.cantidad) })),
      pagos,
      observaciones: observaciones || null,
    },
  });
}

// Pedidos online con retiro en la sede: por cobrar al retirar o ya pagados.
export function listarPedidosRetiro() {
  return api("pos/pedidos-retiro");
}

// Pedido ya pagado en línea: solo se entrega (no pasa por la caja).
export function entregarPedido(id) {
  return api(`pos/pedidos-retiro/${id}/entregar`, { metodo: "POST" });
}

export function cobrarPedido(id, pagos) {
  return api(`pos/pedidos-retiro/${id}/cobrar`, { metodo: "POST", datos: { pagos } });
}
