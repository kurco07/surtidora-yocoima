// Controlador de Configuración: el formulario del administrador y el
// registro de la tasa del día (administrador y gerente).

import { useEffect, useState } from "react";

import {
  formularioDesde,
  guardarConfiguracion,
  obtenerConfiguracion,
  registrarTasa,
  tasaVacia,
} from "@/models/configuracionModel";

export function useConfiguracionController() {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [formulario, setFormulario] = useState(null);
  const [errores, setErrores] = useState({});
  const [errorGuardar, setErrorGuardar] = useState(null);
  const [aviso, setAviso] = useState(null);
  const [guardando, setGuardando] = useState(false);

  const [tasa, setTasa] = useState(null);
  const [erroresTasa, setErroresTasa] = useState({});
  const [avisoTasa, setAvisoTasa] = useState(null);

  function recibir(respuesta) {
    setDatos(respuesta);
    setFormulario(formularioDesde(respuesta));
    setTasa((t) => ({ ...tasaVacia(respuesta.tasas), ...(t ? { sede: t.sede } : {}) }));
  }

  useEffect(() => {
    obtenerConfiguracion()
      .then(recibir)
      .catch((e) => setError(e.message));
  }, []);

  async function guardar(evento) {
    evento.preventDefault();
    setErrores({});
    setErrorGuardar(null);
    setAviso(null);
    setGuardando(true);
    try {
      recibir(await guardarConfiguracion(formulario));
      setAviso("Cambios guardados.");
    } catch (e) {
      setErrores(e.campos ?? {});
      setErrorGuardar(e.message);
    } finally {
      setGuardando(false);
    }
  }

  async function guardarTasa(evento) {
    evento.preventDefault();
    setErroresTasa({});
    setAvisoTasa(null);
    try {
      recibir(await registrarTasa(tasa.sede, tasa.tasa, tasa.fuente));
      setAvisoTasa("Tasa registrada: rige desde ahora.");
    } catch (e) {
      setErroresTasa({ ...(e.campos ?? {}), general: e.message });
    }
  }

  return {
    datos,
    error,
    cargando: !datos && !error,
    puedeEditar: Boolean(datos?.puede_editar),
    formulario,
    cambiar: (campo, valor) => setFormulario((f) => ({ ...f, [campo]: valor })),
    errores,
    errorGuardar,
    aviso,
    guardando,
    guardar,

    tasa,
    cambiarTasa: (campo, valor) => setTasa((t) => ({ ...t, [campo]: valor })),
    erroresTasa,
    avisoTasa,
    guardarTasa,
  };
}
