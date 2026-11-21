// Controlador del personal: lista con filtro por rol y búsqueda, y el editor
// del empleado elegido (crear, editar, restablecer clave, eliminar).

import { useCallback, useEffect, useState } from "react";

import {
  alternarSede,
  eliminarEmpleado,
  filtrar,
  FILTROS_ROL,
  formularioDesde,
  formularioVacio,
  guardarEmpleado,
  listarPersonal,
  obtenerEmpleado,
  restablecerClave,
} from "@/models/personalModel";

export function usePersonalController() {
  const [lista, setLista] = useState(null);
  const [error, setError] = useState(null);
  const [rol, setRol] = useState(null);
  const [texto, setTexto] = useState("");

  // Editor: seleccion = null, "nuevo" o el id del empleado.
  const [seleccion, setSeleccion] = useState(null);
  const [detalle, setDetalle] = useState(null);
  const [formulario, setFormulario] = useState(null);
  const [errores, setErrores] = useState({});
  const [errorEditor, setErrorEditor] = useState(null);
  const [aviso, setAviso] = useState(null);
  // Clave provisional recién generada: se muestra una sola vez.
  const [clave, setClave] = useState(null);
  const [guardando, setGuardando] = useState(false);

  const cargarLista = useCallback(
    () =>
      listarPersonal()
        .then(setLista)
        .catch((e) => setError(e.message)),
    [],
  );

  useEffect(() => {
    cargarLista();
  }, [cargarLista]);

  function limpiarMensajes() {
    setErrores({});
    setErrorEditor(null);
    setAviso(null);
    setClave(null);
  }

  async function elegir(id) {
    limpiarMensajes();
    setSeleccion(id);
    setFormulario(null);
    try {
      const datos = await obtenerEmpleado(id);
      setDetalle(datos);
      setFormulario(formularioDesde(datos));
    } catch (e) {
      setErrorEditor(e.message);
    }
  }

  function nuevo() {
    limpiarMensajes();
    setSeleccion("nuevo");
    setDetalle(null);
    setFormulario(formularioVacio(lista?.sedes ?? []));
  }

  function cerrar() {
    limpiarMensajes();
    setSeleccion(null);
    setDetalle(null);
    setFormulario(null);
  }

  async function guardar(evento) {
    evento.preventDefault();
    limpiarMensajes();
    setGuardando(true);
    try {
      const esNuevo = seleccion === "nuevo";
      const guardado = await guardarEmpleado(esNuevo ? null : seleccion, formulario);
      setSeleccion(guardado.id);
      setDetalle(guardado);
      setFormulario(formularioDesde(guardado));
      setAviso(esNuevo ? "Empleado creado." : "Cambios guardados.");
      setClave(guardado.clave_provisional ?? null);
      await cargarLista();
    } catch (e) {
      setErrores(e.campos ?? {});
      setErrorEditor(e.message);
    } finally {
      setGuardando(false);
    }
  }

  async function nuevaClave() {
    if (!window.confirm(`¿Generar una clave nueva para ${detalle.nombre}? La anterior dejará de servir.`)) return;
    limpiarMensajes();
    try {
      setClave((await restablecerClave(seleccion)).clave_provisional);
    } catch (e) {
      setErrorEditor(e.message);
    }
  }

  async function eliminar() {
    if (!window.confirm(`¿Eliminar a ${detalle.nombre}? Esta acción no se puede deshacer.`)) return;
    limpiarMensajes();
    try {
      await eliminarEmpleado(seleccion);
      cerrar();
      await cargarLista();
    } catch (e) {
      setErrorEditor(e.message);
    }
  }

  return {
    lista,
    error,
    cargando: !lista && !error,
    filtros: FILTROS_ROL,
    rol,
    elegirRol: setRol,
    texto,
    setTexto,
    empleados: lista ? filtrar(lista.empleados, rol, texto) : [],

    seleccion,
    esNuevo: seleccion === "nuevo",
    detalle,
    formulario,
    cambiar: (campo, valor) => setFormulario((f) => ({ ...f, [campo]: valor })),
    alternarSede: (id) => setFormulario((f) => alternarSede(f, id)),
    errores,
    errorEditor,
    aviso,
    clave,
    guardando,
    elegir,
    nuevo,
    cerrar,
    guardar,
    nuevaClave,
    eliminar,
  };
}
