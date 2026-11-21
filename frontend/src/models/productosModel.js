// Catálogo de productos del panel: datos del backend y reglas del formulario.

import { api } from "./api";

export const UNIDADES_FRACCIONADAS = [
  { id: "kg", nombre: "Kilogramo (kg)" },
  { id: "g", nombre: "Gramo (g)" },
  { id: "l", nombre: "Litro (l)" },
  { id: "ml", nombre: "Mililitro (ml)" },
];

// Unidad del contenido de un envase o presentación (ej. lata de 397 g, docena = 12 unidad).
export const UNIDADES_CONTENIDO = [
  { id: "g", nombre: "g" },
  { id: "kg", nombre: "kg" },
  { id: "ml", nombre: "ml" },
  { id: "l", nombre: "l" },
  { id: "unidad", nombre: "unidades" },
];

export function listarProductos({ texto, categoria }) {
  const parametros = new URLSearchParams();
  if (texto) parametros.set("q", texto);
  if (categoria) parametros.set("categoria", categoria);
  return api(`panel/productos?${parametros}`);
}

export function obtenerProducto(id) {
  return api(`panel/productos/${id}`);
}

export function guardarProducto(id, formulario) {
  const datos = datosParaEnviar(formulario);
  return id
    ? api(`panel/productos/${id}`, { metodo: "PUT", datos })
    : api("panel/productos", { metodo: "POST", datos });
}

export function eliminarProducto(id) {
  return api(`panel/productos/${id}`, { metodo: "DELETE" });
}

// --- Formulario ---------------------------------------------------------------

// Producto nuevo: activo, por unidad y disponible en todas las sedes.
export function formularioVacio(sedes) {
  return {
    nombre: "",
    categoria: "",
    marca: "",
    descripcion: "",
    codigo_barras: "",
    fraccionado: false,
    unidad_medida: "kg",
    producto_base: "",
    contenido_neto: "",
    unidad_contenido: "",
    stock_minimo: "0",
    precio_detal: "",
    precio_mayorista: "",
    sedes: sedes.map((s) => s.id),
    activo: true,
  };
}

export function formularioDesde(detalle) {
  return {
    nombre: detalle.nombre,
    categoria: detalle.categoria,
    marca: detalle.marca ?? "",
    descripcion: detalle.descripcion ?? "",
    codigo_barras: detalle.codigo_barras ?? "",
    fraccionado: detalle.fraccionado,
    unidad_medida: detalle.fraccionado ? detalle.unidad_medida : "kg",
    producto_base: detalle.producto_base ?? "",
    contenido_neto: detalle.contenido_neto ?? "",
    unidad_contenido: detalle.unidad_contenido ?? "",
    stock_minimo: detalle.stock_minimo,
    precio_detal: detalle.precio_detal ?? "",
    precio_mayorista: detalle.precio_mayorista ?? "",
    sedes: detalle.sedes.filter((s) => s.disponible).map((s) => s.id),
    activo: detalle.activo,
  };
}

// Una presentación (sale de un producto a granel) siempre se vende por unidad.
export function esPresentacion(formulario) {
  return Boolean(formulario.producto_base);
}

export function datosParaEnviar(formulario) {
  const fraccionado = formulario.fraccionado && !esPresentacion(formulario);
  return {
    ...formulario,
    fraccionado,
    marca: formulario.marca || null,
    producto_base: fraccionado ? null : formulario.producto_base || null,
    contenido_neto: fraccionado ? null : formulario.contenido_neto || null,
    unidad_contenido: fraccionado ? null : formulario.unidad_contenido || null,
  };
}

// Al activar "venta fraccionada" deja de ser presentación y no lleva contenido.
export function cambiarCampo(formulario, campo, valor) {
  const nuevo = { ...formulario, [campo]: valor };
  if (campo === "fraccionado" && valor) {
    nuevo.producto_base = "";
    nuevo.contenido_neto = "";
    nuevo.unidad_contenido = "";
  }
  return nuevo;
}

export function alternarSede(formulario, sedeId) {
  const sedes = formulario.sedes.includes(sedeId)
    ? formulario.sedes.filter((s) => s !== sedeId)
    : [...formulario.sedes, sedeId];
  return { ...formulario, sedes };
}

// --- Textos de la tabla ------------------------------------------------------

const NOMBRE_UNIDAD = { kg: "kilo", g: "gramo", l: "litro", ml: "mililitro" };

// Cómo se vende: "gramo (a granel)", "unidad de 500 g", "paquete de 25 uds" o "unidad".
export function seVendePor(producto) {
  if (producto.tipo_venta === "fraccionado") {
    return `${NOMBRE_UNIDAD[producto.unidad] ?? producto.unidad} (a granel)`;
  }
  if (producto.contenido_neto === null) return "unidad";
  if (producto.unidad_contenido === "unidad") return `paquete de ${producto.contenido_neto} uds`;
  return `unidad de ${producto.contenido_neto} ${producto.unidad_contenido}`;
}

// Aviso (no bloquea el guardado): normalmente el mayorista paga menos que el detal.
export function avisoPrecios(formulario) {
  const detal = Number(formulario.precio_detal);
  const mayorista = Number(formulario.precio_mayorista);
  if (formulario.precio_detal === "" || formulario.precio_mayorista === "") return null;
  if (mayorista > detal) {
    return "El precio mayorista es más alto que el detal. ¿Es correcto? Normalmente el mayorista paga menos.";
  }
  return null;
}
