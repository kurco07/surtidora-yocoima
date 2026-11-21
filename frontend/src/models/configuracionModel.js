// Configuración del panel: datos del negocio, tienda online, quién atiende
// los pedidos online y la tasa del día de cada sede.

import { api } from "./api";

export function obtenerConfiguracion() {
  return api("panel/configuracion");
}

// Solo el administrador. Se envían todos los campos del formulario.
export function guardarConfiguracion(formulario) {
  return api("panel/configuracion", { metodo: "PUT", datos: formulario });
}

// Administrador o gerente, en sus sedes.
export function registrarTasa(sede, tasa, fuente) {
  return api("panel/configuracion/tasa", { metodo: "POST", datos: { sede, tasa, fuente } });
}

// El formulario editable a partir de lo que devuelve el backend.
export function formularioDesde(datos) {
  if (!datos.puede_editar) return null;
  return {
    ...datos.negocio,
    ...datos.tienda,
    ...datos.pedidos,
  };
}

// Qué significa cada combinación de los dos ajustes de pedidos (texto de ayuda).
export function resumenPedidos(formulario) {
  const quien = formulario.cajero_aprueba_pedidos
    ? "el gerente, el administrador y también el cajero (desde el POS)"
    : "el gerente y el administrador";
  const flujo = formulario.despacho_activo
    ? "Flujo completo: aprobado → en empaque → listo → en camino → entregado. Existe el rol Encargado de Despacho."
    : "Flujo corto: aprobado → listo → entregado o retirado. No existe el rol Encargado de Despacho.";
  return { quien: `Aprueban y atienden los pedidos online ${quien}${formulario.despacho_activo ? " y el encargado de despacho" : ""}.`, flujo };
}

export function tasaVacia(sedes) {
  return { sede: sedes[0]?.id ?? "", tasa: "", fuente: "BCV" };
}
