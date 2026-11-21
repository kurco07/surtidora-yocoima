// Personal de la empresa (HU4): solo el administrador lo gestiona.

import { api } from "./api";

// Pestañas de la maqueta: filtro por rol (null = todos).
export const FILTROS_ROL = [
  { id: null, nombre: "Todos" },
  { id: "Cajero", nombre: "Cajeros" },
  { id: "Almacenista", nombre: "Almacenistas" },
  { id: "Encargado de Despacho", nombre: "Despachadores" },
  { id: "Repartidor", nombre: "Repartidores" },
  { id: "Gerente de sede", nombre: "Gerentes" },
  { id: "Administrador", nombre: "Administradores" },
];

export function listarPersonal() {
  return api("panel/personal");
}

export function obtenerEmpleado(id) {
  return api(`panel/personal/${id}`);
}

// Crea (id = null) o actualiza. Al crear, la respuesta trae `clave_provisional`.
export function guardarEmpleado(id, formulario) {
  return id
    ? api(`panel/personal/${id}`, { metodo: "PUT", datos: formulario })
    : api("panel/personal", { metodo: "POST", datos: formulario });
}

export function eliminarEmpleado(id) {
  return api(`panel/personal/${id}`, { metodo: "DELETE" });
}

export function restablecerClave(id) {
  return api(`panel/personal/${id}/clave`, { metodo: "POST" });
}

export function filtrar(empleados, rol, texto) {
  const buscado = texto.trim().toLowerCase();
  return empleados.filter(
    (e) => (!rol || e.rol === rol) && (!buscado || e.nombre.toLowerCase().includes(buscado)),
  );
}

export function formularioVacio(sedes) {
  return {
    nombre: "",
    email: "",
    rol: "Cajero",
    turno: "",
    telefono: "",
    fecha_ingreso: "",
    activo: true,
    acceso_todas_sedes: false,
    // Con una sola sede no hay nada que elegir.
    sedes: sedes.length === 1 ? [sedes[0].id] : [],
  };
}

export function formularioDesde(empleado) {
  return {
    nombre: empleado.nombre,
    email: empleado.email,
    rol: empleado.rol,
    turno: empleado.turno ?? "",
    telefono: empleado.telefono ?? "",
    fecha_ingreso: empleado.fecha_ingreso ?? "",
    activo: empleado.activo,
    acceso_todas_sedes: empleado.acceso_todas_sedes,
    sedes: empleado.sedes,
  };
}

export function alternarSede(formulario, sedeId) {
  const sedes = formulario.sedes.includes(sedeId)
    ? formulario.sedes.filter((id) => id !== sedeId)
    : [...formulario.sedes, sedeId];
  return { ...formulario, sedes };
}

// Qué interfaces abre el rol elegido (texto que manda el backend).
export function accesoDel(rol, roles) {
  return roles.find((r) => r.nombre === rol)?.acceso ?? null;
}
