// Reglas de la venta actual: precios según el cliente, líneas y totales.

import { subtotalCentavos } from "./dinero";

// El precio mayorista solo aplica a clientes registrados como mayoristas.
export function tipoDeCliente(cliente) {
  return cliente?.tipo === "Mayorista" ? "mayorista" : "detal";
}

export function precioDe(producto, tipo) {
  return tipo === "mayorista" ? producto.precio_mayorista : producto.precio_detal;
}

// "Desde $X" de una tarjeta: el menor precio entre el producto y sus presentaciones.
export function precioDesde(producto, tipo) {
  const precios = [producto, ...producto.presentaciones]
    .map((p) => precioDe(p, tipo))
    .filter((p) => p !== null)
    .map(Number);
  return precios.length ? Math.min(...precios) : null;
}

export function tienePresentaciones(producto) {
  return producto.presentaciones.length > 0;
}

export function esFraccionado(producto) {
  return producto.tipo_venta === "fraccionado";
}

export function unidadCorta(producto) {
  return esFraccionado(producto) ? producto.unidad : "u";
}

export function descripcion(producto) {
  if (esFraccionado(producto)) {
    const n = producto.presentaciones.length;
    return `Se vende por ${producto.unidad}${n ? ` · ${n} presentacion${n === 1 ? "" : "es"}` : ""}`;
  }
  return (
    [producto.contenido && `Contenido ${producto.contenido}`, producto.marca].filter(Boolean).join(" · ") ||
    producto.subcategoria
  );
}

// Productos del catálogo que coinciden con la búsqueda y la categoría.
export function filtrarCatalogo(productos, texto, categoriaId) {
  const buscado = texto.trim().toLowerCase();
  return productos.filter((p) => {
    if (categoriaId && p.categoria_id !== categoriaId) return false;
    if (!buscado) return true;
    return [p, ...p.presentaciones].some((x) =>
      [x.nombre, x.marca, x.subcategoria].some((campo) => campo?.toLowerCase().includes(buscado)),
    );
  });
}

// --- Líneas de la venta: [{ producto, cantidad }] -------------------------

export function agregarLinea(lineas, producto, cantidad = 1) {
  const existente = lineas.find((l) => l.producto.id === producto.id);
  const total = Math.min(Number(existente?.cantidad ?? 0) + cantidad, Number(producto.stock));
  if (existente) {
    return lineas.map((l) => (l.producto.id === producto.id ? { ...l, cantidad: total } : l));
  }
  return [...lineas, { producto, cantidad: total }];
}

// `valor` es un número (botones + y −) o el texto de un campo decimal mientras
// se escribe ("0," o ""), que se guarda tal cual hasta que sea un número.
export function cambiarCantidad(lineas, productoId, valor) {
  return lineas
    .map((l) => {
      if (l.producto.id !== productoId) return l;
      if (typeof valor === "string") return { ...l, cantidad: valor };
      return { ...l, cantidad: Math.min(valor, Number(l.producto.stock)) };
    })
    .filter((l) => typeof l.cantidad === "string" || l.cantidad > 0);
}

export function quitarLinea(lineas, productoId) {
  return lineas.filter((l) => l.producto.id !== productoId);
}

export function totalCentavos(lineas, tipo) {
  return lineas.reduce((suma, l) => {
    const precio = precioDe(l.producto, tipo);
    return precio === null ? suma : suma + subtotalCentavos(l.cantidad || 0, precio);
  }, 0);
}

export function hayLineasSinPrecio(lineas, tipo) {
  return lineas.some((l) => precioDe(l.producto, tipo) === null);
}

export function hayCantidadesInvalidas(lineas) {
  return lineas.some((l) => !(Number(l.cantidad) > 0));
}

export function sePuedeCobrar(lineas, tipo) {
  return (
    lineas.length > 0 &&
    !hayLineasSinPrecio(lineas, tipo) &&
    !hayCantidadesInvalidas(lineas) &&
    totalCentavos(lineas, tipo) > 0
  );
}
