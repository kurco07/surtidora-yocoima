// Controlador de la bandeja de pedidos: filtros, lista (se refresca sola),
// el pedido abierto y sus acciones (aprobar, rechazar, avanzar, cancelar).

import { useCallback, useEffect, useState } from "react";

import {
  confirmacion,
  FILTROS_PEDIDOS,
  hacerAccion,
  listarPedidos,
  obtenerPedido,
  pideMotivo,
} from "@/models/pedidosModel";

// La lista se vuelve a pedir cada 30 s para ver los pedidos que van llegando.
const REFRESCAR_MS = 30000;

export function usePedidosController() {
  const [estado, setEstado] = useState("todos");
  const [sede, setSede] = useState(null);
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);

  const [seleccion, setSeleccion] = useState(null);
  const [detalle, setDetalle] = useState(null);
  const [errorDetalle, setErrorDetalle] = useState(null);
  const [motivo, setMotivo] = useState(null); // { accion, texto } mientras se escribe
  const [ocupado, setOcupado] = useState(false);

  const cargar = useCallback(
    () =>
      listarPedidos({ estado, sede })
        .then((respuesta) => {
          setDatos({ ...respuesta, filtros: `${estado}|${sede}` });
          setError(null);
        })
        .catch((e) => setError(e.message)),
    [estado, sede],
  );

  useEffect(() => {
    cargar();
    const intervalo = setInterval(cargar, REFRESCAR_MS);
    return () => clearInterval(intervalo);
  }, [cargar]);

  async function elegir(id) {
    setSeleccion(id);
    setDetalle(null);
    setErrorDetalle(null);
    setMotivo(null);
    try {
      setDetalle(await obtenerPedido(id));
    } catch (e) {
      setErrorDetalle(e.message);
    }
  }

  async function ejecutar(accion, texto) {
    setErrorDetalle(null);
    setOcupado(true);
    try {
      setDetalle(await hacerAccion(detalle.id, accion, texto));
      setMotivo(null);
      await cargar();
    } catch (e) {
      setErrorDetalle(e.campos?.motivo ?? e.message);
    } finally {
      setOcupado(false);
    }
  }

  // Botón de una acción: pide motivo o confirmación cuando hace falta.
  function accion(id) {
    if (pideMotivo(id)) {
      setMotivo({ accion: id, texto: "" });
      return;
    }
    const pregunta = confirmacion(id, detalle);
    if (pregunta && !window.confirm(pregunta)) return;
    ejecutar(id);
  }

  const sedes = datos?.sedes ?? [];
  return {
    filtros: FILTROS_PEDIDOS,
    estado,
    elegirEstado: setEstado,
    sedes,
    sede,
    elegirSede: (id) => setSede(id || null),
    variasSedes: sedes.length > 1,
    datos,
    error,
    cargando: !datos && !error,
    actualizando: Boolean(datos) && datos.filtros !== `${estado}|${sede}`,

    seleccion,
    detalle,
    errorDetalle,
    elegir,
    cerrar: () => setSeleccion(null),
    accion,
    motivo,
    escribirMotivo: (texto) => setMotivo((m) => ({ ...m, texto })),
    cancelarMotivo: () => setMotivo(null),
    enviarMotivo: () => ejecutar(motivo.accion, motivo.texto),
    ocupado,
  };
}
