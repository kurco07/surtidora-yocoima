// Órdenes de compra del panel: borrador → pendiente → aprobada → recibida.
// Solo el administrador aprueba; al recibir se crean los lotes.

import { api } from "./api";
import { hoyIso } from "./lotesModel";

export const FILTROS_COMPRAS = [
  { id: "todas", nombre: "Todas" },
  { id: "borrador", nombre: "Borrador" },
  { id: "pendiente", nombre: "Pendiente de aprobación" },
  { id: "aprobada", nombre: "Aprobada" },
  { id: "rechazada", nombre: "Rechazada" },
  { id: "recibida", nombre: "Recibida" },
  { id: "cancelada", nombre: "Cancelada" },
];

export const PASOS = ["borrador", "pendiente", "aprobada", "recibida"];

const TEXTOS_ACCION = {
  enviar: "Enviar a aprobación",
  aprobar: "✓ Aprobar orden",
  rechazar: "✕ Rechazar",
  cancelar: "Cancelar orden",
};

export function listarCompras({ estado, sede }) {
  const parametros = new URLSearchParams({ estado });
  if (sede) parametros.set("sede", sede);
  return api(`panel/compras?${parametros}`);
}

export function obtenerOrden(id) {
  return api(`panel/compras/${id}`);
}

export function buscarProductosCompra(texto, proveedor) {
  const parametros = new URLSearchParams({ q: texto });
  if (proveedor) parametros.set("proveedor", proveedor);
  return api(`panel/compras/productos?${parametros}`).then((r) => r.productos);
}

export function guardarOrden(id, formulario) {
  const datos = {
    proveedor: formulario.proveedor,
    sede: formulario.sede,
    nota: formulario.nota,
    lineas: formulario.lineas.map((l) => ({ producto: l.producto_id, cantidad: l.cantidad, costo_unitario: l.costo_unitario })),
  };
  return id
    ? api(`panel/compras/${id}`, { metodo: "PUT", datos })
    : api("panel/compras", { metodo: "POST", datos });
}

export function hacerAccion(id, accion, comentario) {
  return api(`panel/compras/${id}/accion`, { metodo: "POST", datos: { accion, comentario: comentario || null } });
}

export function recibirOrden(id, recepcion) {
  return api(`panel/compras/${id}/recibir`, { metodo: "POST", datos: recepcion });
}

export function textoAccion(accion) {
  return TEXTOS_ACCION[accion] ?? accion;
}

// --- Formulario de una orden --------------------------------------------------

export function ordenVacia(sedes) {
  return { proveedor: "", sede: sedes.length === 1 ? sedes[0].id : "", nota: "", lineas: [] };
}

export function ordenDesde(detalle) {
  return {
    proveedor: detalle.proveedor_id,
    sede: detalle.sede_id,
    nota: detalle.nota ?? "",
    lineas: detalle.lineas.map((l) => ({
      producto_id: l.producto_id,
      nombre: l.nombre,
      unidad: l.unidad,
      cantidad: l.cantidad,
      costo_unitario: l.costo_unitario,
    })),
  };
}

// Orden prellenada desde una sugerencia de reposición.
export function ordenDesdeSugerencia(sugerencia) {
  return {
    proveedor: sugerencia.proveedor_id ?? "",
    sede: sugerencia.sede_id,
    nota: "",
    lineas: [
      {
        producto_id: sugerencia.producto_id,
        nombre: sugerencia.producto,
        unidad: sugerencia.unidad,
        cantidad: sugerencia.cantidad,
        costo_unitario: sugerencia.costo_unitario ?? "",
      },
    ],
  };
}

export function agregarLinea(formulario, producto) {
  if (formulario.lineas.some((l) => l.producto_id === producto.id)) return formulario;
  const linea = {
    producto_id: producto.id,
    nombre: producto.nombre,
    unidad: producto.unidad,
    cantidad: "1",
    costo_unitario: producto.ultimo_costo ?? "",
  };
  return { ...formulario, lineas: [...formulario.lineas, linea] };
}

export function cambiarLinea(formulario, productoId, campo, valor) {
  return {
    ...formulario,
    lineas: formulario.lineas.map((l) => (l.producto_id === productoId ? { ...l, [campo]: valor } : l)),
  };
}

export function quitarLinea(formulario, productoId) {
  return { ...formulario, lineas: formulario.lineas.filter((l) => l.producto_id !== productoId) };
}

export function totalOrden(formulario) {
  return formulario.lineas.reduce((suma, l) => suma + (Number(l.cantidad) || 0) * (Number(l.costo_unitario) || 0), 0);
}

// --- Recepción --------------------------------------------------------------

// Lo pedido como punto de partida: se corrige si llegó otra cantidad.
export function recepcionDesde(detalle) {
  return {
    fecha_ingreso: hoyIso(),
    lineas: detalle.lineas.map((l) => ({
      detalle: l.id,
      nombre: l.nombre,
      unidad: l.unidad,
      pedida: l.cantidad,
      cantidad: l.cantidad,
      costo_unitario: l.costo_unitario,
      fecha_vencimiento: "",
      numero_lote: "",
    })),
  };
}
