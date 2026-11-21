// Proveedores del panel: el administrador los edita, el gerente consulta.

import { api } from "./api";

// `categoria` = id de una categoría principal, o null para todas.
export function listarProveedores(categoria) {
  return api(categoria ? `panel/proveedores?categoria=${categoria}` : "panel/proveedores");
}

export function obtenerProveedor(id) {
  return api(`panel/proveedores/${id}`);
}

export function guardarProveedor(id, formulario) {
  return id
    ? api(`panel/proveedores/${id}`, { metodo: "PUT", datos: formulario })
    : api("panel/proveedores", { metodo: "POST", datos: formulario });
}

export function eliminarProveedor(id) {
  return api(`panel/proveedores/${id}`, { metodo: "DELETE" });
}

export function formularioVacio() {
  return {
    nombre: "",
    rif: "",
    telefono: "",
    email: "",
    direccion: "",
    categoria_principal: "",
    entrega_estimada: "",
    forma_pago: "",
    nota: "",
    activo: true,
  };
}

export function formularioDesde(proveedor) {
  const formulario = formularioVacio();
  for (const campo of Object.keys(formulario)) formulario[campo] = proveedor[campo] ?? formulario[campo];
  return formulario;
}

export function iniciales(nombre) {
  return nombre
    .split(/\s+/)
    .filter((p) => /\p{L}/u.test(p))
    .slice(0, 2)
    .map((p) => p[0])
    .join("")
    .toUpperCase();
}
