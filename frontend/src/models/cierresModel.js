// Historial de cierres de caja del panel (HU12).

import { api } from "./api";

// Turnos de las sedes del usuario en el período: abiertos y cerrados.
// `sede` = id de una sede, o null para todas las sedes del usuario.
export function listarCierres(periodo, sede) {
  const parametros = new URLSearchParams({ periodo });
  if (sede) parametros.set("sede", sede);
  return api(`panel/cierres?${parametros}`);
}

// Arqueo de un turno (lo esperado y lo contado) y sus ventas.
export function obtenerCierre(id) {
  return api(`panel/cierres/${id}`);
}

// Estado del arqueo de un turno, para la columna de la tabla.
export function estadoArqueo(turno) {
  if (turno.estado === "abierto") return "abierto";
  return turno.cuadra ? "cuadra" : "diferencia";
}
