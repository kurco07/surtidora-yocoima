// Reportes y analítica del panel (HU13).

import { api } from "./api";

export const PERIODOS_REPORTE = [
  { id: "semana", nombre: "Semana" },
  { id: "mes", nombre: "Mes" },
  { id: "personalizado", nombre: "Personalizado" },
];

// `filtros` = { periodo, sede, desde, hasta }; desde/hasta solo en "personalizado".
export function obtenerReportes({ periodo, sede, desde, hasta }) {
  const parametros = new URLSearchParams({ periodo });
  if (sede) parametros.set("sede", sede);
  if (periodo === "personalizado") {
    parametros.set("desde", desde);
    parametros.set("hasta", hasta);
  }
  return api(`panel/reportes?${parametros}`);
}

// "personalizado" necesita las dos fechas antes de pedir datos.
export function filtrosCompletos({ periodo, desde, hasta }) {
  return periodo !== "personalizado" || (Boolean(desde) && Boolean(hasta));
}

// Alto relativo de cada barra (0 a 1) respecto de la mayor.
export function proporciones(barras) {
  const mayor = Math.max(0, ...barras.map((b) => Number(b.total)));
  return barras.map((b) => (mayor ? Number(b.total) / mayor : 0));
}

function celda(valor) {
  const texto = String(valor ?? "");
  return /[";\n]/.test(texto) ? `"${texto.replaceAll('"', '""')}"` : texto;
}

function filas(lista) {
  return lista.map((fila) => fila.map(celda).join(";")).join("\n");
}

// CSV (separado por ";", como lo abre Excel en español) con todo el reporte.
export function reporteCsv(datos, nombreSede) {
  const e = datos.estadisticas;
  return [
    filas([
      ["Reporte de ventas", nombreSede ?? "Todas las sedes"],
      ["Desde", datos.desde, "Hasta", datos.hasta],
      [],
      ["Ventas", e.ventas],
      ["Pedidos", e.pedidos],
      ["Ticket promedio", e.ticket],
      ["Costo de lo vendido", e.costo],
      ["Ganancia bruta", e.ganancia],
      ["Margen %", e.margen],
      [],
      ["Período", "Ventas"],
      ...datos.barras.map((b) => [`${b.etiqueta} (${b.desde} a ${b.hasta})`, b.total]),
      [],
      ["Categoría", "Ventas", "Participación %", "Ganancia", "Margen %"],
      ...datos.categorias.map((c) => [c.nombre, c.total, c.porcentaje, c.ganancia, c.margen]),
      [],
      ["Producto", "Cantidad", "Unidad", "Ventas", "Ganancia", "Margen %"],
      ...datos.mas_vendidos.map((p) => [p.producto, p.cantidad, p.unidad, p.total, p.ganancia, p.margen]),
      [],
      ["Sede", "Ventas", "Pedidos", "Ticket promedio"],
      ...datos.por_sede.map((s) => [s.sede, s.total, s.pedidos, s.ticket]),
    ]),
  ].join("\n");
}
