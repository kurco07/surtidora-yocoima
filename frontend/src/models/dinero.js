// Montos en centavos (enteros) para no acumular errores de redondeo de
// JavaScript; el backend vuelve a calcular y valida todo.

export function aCentavos(valor) {
  return Math.round(Number(valor || 0) * 100);
}

// Subtotal de una línea igual que el backend: cantidad × precio, redondeado al centavo.
export function subtotalCentavos(cantidad, precio) {
  return Math.round(Number(cantidad) * Number(precio) * 100);
}
