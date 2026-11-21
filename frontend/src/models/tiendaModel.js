// Tienda online para clientes: cuenta y catálogo (HU14), carrito y pedidos
// con comprobante de pago (HU15, HU16).
// La empresa va en la URL (`empresa` = su slug, ej. "surtidora-yocoima").

import { api } from "./api";

// Nombre de la tienda, sus sedes (con la tasa del día) y el cliente conectado (o null).
export function obtenerTienda(empresa) {
  return api(`tienda/${empresa}`);
}

// Productos de la sede con el precio que le toca al cliente (detal o mayorista).
export function obtenerCatalogo(empresa, sede) {
  return api(`tienda/${empresa}/catalogo?sede=${sede}`);
}

export function entrarTienda(empresa, email, clave) {
  return api(`tienda/${empresa}/entrar`, { metodo: "POST", datos: { email, clave } });
}

export function registrarse(empresa, formulario) {
  return api(`tienda/${empresa}/registro`, { metodo: "POST", datos: formulario });
}

export function salirTienda(empresa) {
  return api(`tienda/${empresa}/salir`, { metodo: "POST" });
}

// --- Sede elegida: se recuerda en este navegador (si se puede) ------------

function claveSede(empresa) {
  return `tienda-sede-${empresa}`;
}

export function sedeGuardada(empresa) {
  try {
    return window.localStorage.getItem(claveSede(empresa));
  } catch {
    return null;
  }
}

export function guardarSede(empresa, sede) {
  try {
    window.localStorage.setItem(claveSede(empresa), sede);
  } catch {
    // Sin almacenamiento (modo privado): se vuelve a elegir la próxima vez.
  }
}

// --- Catálogo ---------------------------------------------------------------

export function tienePresentaciones(producto) {
  return producto.presentaciones.length > 0;
}

// Opciones al "Elegir presentación": las bolsas armadas y, si se vende
// suelto con precio, el producto a granel (precio por kg o litro).
export function opcionesDe(producto) {
  const opciones = producto.presentaciones.filter((p) => p.precio !== null);
  if (producto.precio !== null) opciones.push({ ...producto, aGranel: producto.tipo_venta === "fraccionado" });
  return opciones;
}

export function precioDesde(producto) {
  const precios = opcionesDe(producto).map((o) => Number(o.precio));
  return precios.length ? Math.min(...precios) : null;
}

export function porUnidad(producto) {
  return producto.tipo_venta === "fraccionado" ? `/${producto.unidad}` : "";
}

// Texto bajo el nombre: marca y cómo se vende.
export function descripcion(producto) {
  const partes = [];
  if (producto.marca) partes.push(producto.marca);
  if (producto.contenido) partes.push(producto.contenido);
  else if (producto.tipo_venta === "fraccionado") partes.push(`se vende por ${producto.unidad}`);
  return partes.join(" · ");
}

export function filtrar(productos, categoria, texto) {
  const buscado = texto.trim().toLowerCase();
  return productos.filter(
    (p) =>
      (!categoria || p.categoria_id === categoria) &&
      (!buscado ||
        p.nombre.toLowerCase().includes(buscado) ||
        (p.marca ?? "").toLowerCase().includes(buscado) ||
        p.presentaciones.some((x) => x.nombre.toLowerCase().includes(buscado))),
  );
}

// --- Carrito (HU15) -----------------------------------------------------------

export function obtenerCarrito(empresa, sede) {
  return api(`tienda/${empresa}/carrito?sede=${sede}`);
}

export function agregarAlCarrito(empresa, sede, producto, cantidad) {
  return api(`tienda/${empresa}/carrito`, {
    metodo: "POST",
    datos: { sede, producto, cantidad: String(cantidad) },
  });
}

export function cambiarCantidad(empresa, sede, producto, cantidad) {
  return api(`tienda/${empresa}/carrito/${producto}`, {
    metodo: "PUT",
    datos: { sede, cantidad: String(cantidad) },
  });
}

export function quitarDelCarrito(empresa, sede, producto) {
  return api(`tienda/${empresa}/carrito/${producto}?sede=${sede}`, { metodo: "DELETE" });
}

// Paso del selector de cantidad: a granel de 0,25 en 0,25 (kg o l); por unidad, de 1 en 1.
export function pasoDe(producto) {
  return producto.tipo_venta === "fraccionado" ? 0.25 : 1;
}

export function sumarPaso(cantidad, paso, signo) {
  return Math.max(paso, Math.round((Number(cantidad) + signo * paso) * 1000) / 1000);
}

// --- Checkout y pedidos (HU16) ------------------------------------------------

export function agregarDireccion(empresa, direccion) {
  return api(`tienda/${empresa}/direcciones`, { metodo: "POST", datos: direccion });
}

// Métodos que se ofrecen según la entrega: el efectivo solo al retirar en tienda.
export function metodosPara(carrito, entrega) {
  return carrito.metodos.filter((m) => !m.al_retirar || entrega === "retiro_tienda");
}

export function totalDelPedido(carrito, entrega) {
  const envio = entrega === "delivery" ? Number(carrito.entrega.costo_delivery) : 0;
  return { envio, total: Number(carrito.subtotal) + envio };
}

// Cuánto transferir en la moneda del método (pago móvil y transferencia en bolívares).
export function montoAPagar(total, metodo, tasa) {
  if (metodo?.moneda === "VES" && tasa) return { moneda: "VES", monto: total * Number(tasa.tasa) };
  return { moneda: "USD", monto: total };
}

export function necesitaComprobante(metodo) {
  return Boolean(metodo) && !metodo.al_retirar;
}

export function crearPedido(empresa, { sede, entrega, direccion, metodo, referencia, observaciones, archivo }) {
  const datos = new FormData();
  datos.append("sede", sede);
  datos.append("tipo_entrega", entrega);
  if (entrega === "delivery" && direccion) datos.append("direccion", direccion);
  datos.append("metodo_pago", metodo);
  if (referencia) datos.append("referencia", referencia);
  if (observaciones) datos.append("observaciones", observaciones);
  if (archivo) datos.append("comprobante", archivo);
  return api(`tienda/${empresa}/pedidos`, { metodo: "POST", datos });
}

export function misPedidos(empresa) {
  return api(`tienda/${empresa}/pedidos`);
}

export function obtenerPedido(empresa, id) {
  return api(`tienda/${empresa}/pedidos/${id}`);
}

export function urlComprobante(empresa, id) {
  return `/api/tienda/${empresa}/pedidos/${id}/comprobante`;
}

export const MAXIMO_COMPROBANTE = 5 * 1024 * 1024;
