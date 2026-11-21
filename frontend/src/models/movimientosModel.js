// Movimientos de inventario (libro de auditoría) y ajustes manuales:
// mermas (HU11) y correcciones de conteo.

import { api } from "./api";

export const FILTROS = [
  { id: "todos", nombre: "Todos" },
  { id: "entradas", nombre: "Entradas" },
  { id: "ventas", nombre: "Salidas por venta" },
  { id: "fraccionamientos", nombre: "Fraccionamientos" },
  { id: "ajustes", nombre: "Mermas y ajustes" },
];

export const CAUSAS = [
  { id: "vencido", nombre: "Vencido" },
  { id: "dañado", nombre: "Dañado" },
  { id: "defectuoso", nombre: "Defectuoso" },
  { id: "otro", nombre: "Otro" },
];

// `sede` = id de una sede, o null para todas las sedes del usuario.
export function listarMovimientos({ sede, tipo, texto }) {
  const parametros = new URLSearchParams({ tipo });
  if (sede) parametros.set("sede", sede);
  if (texto.trim()) parametros.set("q", texto.trim());
  return api(`panel/movimientos?${parametros}`);
}

export function registrarAjuste(formulario) {
  return api("panel/movimientos/ajuste", { metodo: "POST", datos: formulario });
}

export function formularioAjuste() {
  return { tipo: "merma", direccion: "salida", causa: "vencido", cantidad: "", observaciones: "", lote: "" };
}

// Las mermas y las correcciones que restan solo pueden salir de lotes con stock.
export function restaStock(formulario) {
  return formulario.tipo === "merma" || formulario.direccion === "salida";
}

export function lotesElegibles(lotes, formulario) {
  return restaStock(formulario) ? lotes.filter((l) => Number(l.cantidad_actual) > 0) : lotes;
}

// El motivo escrito es obligatorio en correcciones y en mermas por "otro".
export function motivoObligatorio(formulario) {
  return formulario.tipo === "correccion" || formulario.causa === "otro";
}

// Grupo visual de cada tipo de movimiento (color de la fila y del chip).
export function grupoDe(tipo) {
  if (tipo === "entrada") return "entrada";
  if (tipo === "venta") return "salida";
  if (tipo === "merma") return "merma";
  if (tipo === "ajuste") return "ajuste";
  return "fraccion";
}
