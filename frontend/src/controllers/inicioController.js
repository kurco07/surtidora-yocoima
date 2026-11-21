// Controlador del inicio del panel: período (hoy, semana, mes), sede elegida
// (o todas las del usuario) y sus datos.

import { useEffect, useState } from "react";

import { PERIODOS, obtenerInicio } from "@/models/panelModel";

export function useInicioController() {
  const [periodo, setPeriodo] = useState("hoy");
  const [sede, setSede] = useState(null);
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let vigente = true;
    obtenerInicio(periodo, sede)
      .then((respuesta) => vigente && setDatos(respuesta))
      .catch((e) => vigente && setError(e.message));
    // Si se cambia de período o sede antes de que llegue la respuesta, se descarta.
    return () => {
      vigente = false;
    };
  }, [periodo, sede]);

  const sedes = datos?.sedes ?? [];

  return {
    periodos: PERIODOS,
    periodo,
    elegirPeriodo: setPeriodo,
    sedes,
    sede,
    elegirSede: (id) => setSede(id || null),
    // Con una sola sede no hay nada que elegir: se muestra su nombre.
    variasSedes: sedes.length > 1,
    nombreSede: sedes.find((s) => s.id === sede)?.nombre ?? (sedes.length === 1 ? sedes[0].nombre : null),
    datos,
    error,
    cargando: !datos && !error,
    // Mientras llegan los datos nuevos se siguen mostrando los anteriores.
    actualizando: Boolean(datos) && (datos.periodo !== periodo || datos.sede !== sede),
  };
}
