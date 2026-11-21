// Datos del panel de administración que vienen del backend.

import { api } from "./api";

export const PERIODOS = [
  { id: "hoy", nombre: "Hoy" },
  { id: "semana", nombre: "Semana" },
  { id: "mes", nombre: "Mes" },
];

// Estadísticas, ventas de la semana, pedidos recientes, más vendidos y alertas.
// `sede` = id de una sede, o null para todas las sedes del usuario.
export function obtenerInicio(periodo, sede) {
  const parametros = new URLSearchParams({ periodo });
  if (sede) parametros.set("sede", sede);
  return api(`panel/inicio?${parametros}`);
}
