// Controlador del historial de cierres: período, sede, lista de turnos y
// el turno abierto en detalle.

import { useEffect, useState } from "react";

import { listarCierres, obtenerCierre } from "@/models/cierresModel";
import { PERIODOS } from "@/models/panelModel";

export function useCierresController() {
  const [periodo, setPeriodo] = useState("semana");
  const [sede, setSede] = useState(null);
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);

  // Detalle (modal)
  const [seleccion, setSeleccion] = useState(null);
  const [detalle, setDetalle] = useState(null);
  const [errorDetalle, setErrorDetalle] = useState(null);

  useEffect(() => {
    let vigente = true;
    listarCierres(periodo, sede)
      .then((respuesta) => vigente && setDatos(respuesta))
      .catch((e) => vigente && setError(e.message));
    // Si se cambia de período o sede antes de que llegue la respuesta, se descarta.
    return () => {
      vigente = false;
    };
  }, [periodo, sede]);

  async function abrir(id) {
    setSeleccion(id);
    setDetalle(null);
    setErrorDetalle(null);
    try {
      setDetalle(await obtenerCierre(id));
    } catch (e) {
      setErrorDetalle(e.message);
    }
  }

  const sedes = datos?.sedes ?? [];
  return {
    periodos: PERIODOS,
    periodo,
    elegirPeriodo: setPeriodo,
    sedes,
    sede,
    elegirSede: (id) => setSede(id || null),
    variasSedes: sedes.length > 1,
    nombreSede: sedes.find((s) => s.id === sede)?.nombre ?? (sedes.length === 1 ? sedes[0].nombre : null),
    datos,
    error,
    cargando: !datos && !error,
    actualizando: Boolean(datos) && (datos.periodo !== periodo || datos.sede !== sede),

    seleccion,
    detalle,
    errorDetalle,
    abrir,
    cerrar: () => setSeleccion(null),
  };
}
