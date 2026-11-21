// Lotes y vencimientos: consulta por sede/producto y entrada de mercancía (HU3).

import { api } from "./api";

// Lotes de un producto (o los que tienen stock de todos, si no hay producto),
// con estadísticas, productos sugeridos y proveedores para el formulario.
// `sede` = id de una sede, o null para todas las sedes del usuario.
export function obtenerLotes({ sede, producto }) {
  const parametros = new URLSearchParams();
  if (sede) parametros.set("sede", sede);
  if (producto) parametros.set("producto", producto);
  return api(`panel/lotes?${parametros}`);
}

export async function buscarProductos(texto) {
  if (!texto.trim()) return [];
  const { productos } = await api(`panel/lotes/productos?${new URLSearchParams({ q: texto })}`);
  return productos;
}

export function registrarLote(formulario) {
  return api("panel/lotes", { metodo: "POST", datos: formulario });
}

// "AAAA-MM-DD" de hoy en la hora local (no en UTC).
export function hoyIso() {
  const ahora = new Date();
  const local = new Date(ahora.getTime() - ahora.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}

// Sedes donde se puede recibir el producto: las del usuario donde está habilitado.
export function sedesParaRecibir(datos) {
  if (!datos?.producto) return [];
  const habilitadas = new Set(datos.producto.sedes_habilitadas);
  return datos.sedes.filter((s) => habilitadas.has(s.id));
}

// Formulario vacío para el producto elegido: la sede del filtro (si se
// puede), hoy como fecha de ingreso y el último proveedor del producto.
export function formularioLote(datos) {
  const sedes = sedesParaRecibir(datos);
  const sede = sedes.find((s) => s.id === datos.sede) ?? sedes[0];
  const proveedor = datos.proveedores.find((p) => p.nombre === datos.producto.proveedor);
  return {
    producto: datos.producto.id,
    sede: sede?.id ?? "",
    cantidad: "",
    fecha_ingreso: hoyIso(),
    fecha_vencimiento: "",
    costo_unitario: "",
    proveedor: proveedor?.id ?? "",
    numero_lote: "",
  };
}

// Qué tanto queda de un lote, de 0 a 1 (para la barra de la tabla).
export function nivel(lote) {
  const inicial = Number(lote.cantidad_inicial);
  return inicial > 0 ? Math.min(1, Number(lote.cantidad_actual) / inicial) : 0;
}

// --- Fraccionamiento o reempaque (HU10) ------------------------------------

// Presentaciones en las que se puede fraccionar un lote: las habilitadas en su sede.
export function presentacionesPara(producto, lote) {
  return (producto?.presentaciones ?? []).filter((p) => p.sedes_habilitadas.includes(lote.sede_id));
}

export function sePuedeFraccionar(producto, lote) {
  return Number(lote.cantidad_actual) > 0 && presentacionesPara(producto, lote).length > 0;
}

export function formularioFraccion(producto, lote) {
  return { presentacion: presentacionesPara(producto, lote)[0]?.id ?? "", unidades: "", cantidad_consumida: "" };
}

// Lo que llevan las unidades armadas, en la unidad del lote (ej. 20 x 0,5 kg = 10 kg).
export function consumoTeorico(producto, formulario) {
  const presentacion = producto.presentaciones.find((p) => p.id === formulario.presentacion);
  const unidades = Number(formulario.unidades);
  if (!presentacion || !(unidades > 0)) return null;
  return Math.round(unidades * Number(presentacion.consumo_unitario) * 1000) / 1000;
}

// Vista previa: lo que se descuenta, lo que queda y el costo de cada unidad.
export function vistaPrevia(producto, lote, formulario) {
  const teorico = consumoTeorico(producto, formulario);
  if (teorico === null) return null;
  const consumido = formulario.cantidad_consumida === "" ? teorico : Number(formulario.cantidad_consumida);
  const unidades = Number(formulario.unidades);
  return {
    teorico,
    consumido,
    queda: Math.round((Number(lote.cantidad_actual) - consumido) * 1000) / 1000,
    alcanza: consumido <= Number(lote.cantidad_actual),
    costoUnidad: (Number(lote.costo_unitario) * consumido) / unidades,
  };
}

export function fraccionarLote(loteId, formulario) {
  return api(`panel/lotes/${loteId}/fraccionar`, { metodo: "POST", datos: formulario });
}
