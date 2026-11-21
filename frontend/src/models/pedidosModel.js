// Bandeja de pedidos del panel (HU17): pedidos online y de mostrador,
// aprobación del pago y avance de estado.

import { api } from "./api";

export const FILTROS_PEDIDOS = [
  { id: "todos", nombre: "Todos" },
  { id: "pendientes", nombre: "Pendientes" },
  { id: "aprobados", nombre: "Aprobados" },
  { id: "en_empaque", nombre: "En empaque" },
  { id: "listos", nombre: "Listos" },
  { id: "en_camino", nombre: "En camino" },
  { id: "entregados", nombre: "Entregados" },
  { id: "cancelados", nombre: "Cancelados" },
];

// `sede` = id de una sede, o null para todas las del usuario.
export function listarPedidos({ estado, sede }) {
  const parametros = new URLSearchParams({ estado });
  if (sede) parametros.set("sede", sede);
  return api(`panel/pedidos?${parametros}`);
}

export function obtenerPedido(id) {
  return api(`panel/pedidos/${id}`);
}

export function contarPendientes() {
  return api("panel/pedidos/pendientes");
}

export function hacerAccion(id, accion, motivo) {
  return api(`panel/pedidos/${id}/accion`, { metodo: "POST", datos: { accion, motivo: motivo ?? null } });
}

export function urlComprobante(id) {
  return `/api/panel/pedidos/${id}/comprobante`;
}

// Las que necesitan un motivo escrito (el cliente lo verá).
export function pideMotivo(accion) {
  return accion === "rechazar" || accion === "cancelar";
}

// Las que no se deshacen: se confirman antes.
export function confirmacion(accion, pedido) {
  if (accion === "aprobar") return `¿Confirmas que el pago del pedido #${pedido.numero} llegó completo? Se descontará el stock.`;
  if (accion === "confirmar") return `¿Confirmar el pedido #${pedido.numero}? Se descontará el stock; el cliente paga al retirar.`;
  if (accion === "entregado") return `¿Marcar el pedido #${pedido.numero} como entregado?`;
  return null;
}

// Grupo visual del estado (color del chip).
export function grupoEstado(estado) {
  if (estado === "pendiente") return "pendiente";
  if (estado === "cancelada") return "cancelado";
  if (estado === "entregado" || estado === "completada") return "entregado";
  return "en_curso";
}
