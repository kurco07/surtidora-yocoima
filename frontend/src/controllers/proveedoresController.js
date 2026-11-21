// Controlador de proveedores: filtro por categoría, la lista y el editor.

import { useCallback, useEffect, useState } from "react";

import {
  eliminarProveedor,
  formularioDesde,
  formularioVacio,
  guardarProveedor,
  listarProveedores,
  obtenerProveedor,
} from "@/models/proveedoresModel";

export function useProveedoresController() {
  const [categoria, setCategoria] = useState(null);
  const [lista, setLista] = useState(null);
  const [error, setError] = useState(null);

  const [seleccion, setSeleccion] = useState(null); // null, "nuevo" o el id
  const [detalle, setDetalle] = useState(null);
  const [formulario, setFormulario] = useState(null);
  const [errores, setErrores] = useState({});
  const [errorEditor, setErrorEditor] = useState(null);
  const [aviso, setAviso] = useState(null);
  const [guardando, setGuardando] = useState(false);

  const cargar = useCallback(
    () =>
      listarProveedores(categoria)
        .then(setLista)
        .catch((e) => setError(e.message)),
    [categoria],
  );

  useEffect(() => {
    cargar();
  }, [cargar]);

  function limpiar() {
    setErrores({});
    setErrorEditor(null);
    setAviso(null);
  }

  async function elegir(id) {
    limpiar();
    setSeleccion(id);
    setFormulario(null);
    try {
      const datos = await obtenerProveedor(id);
      setDetalle(datos);
      setFormulario(formularioDesde(datos));
    } catch (e) {
      setErrorEditor(e.message);
    }
  }

  function nuevo() {
    limpiar();
    setSeleccion("nuevo");
    setDetalle(null);
    setFormulario(formularioVacio());
  }

  function cerrar() {
    limpiar();
    setSeleccion(null);
    setDetalle(null);
    setFormulario(null);
  }

  async function guardar(evento) {
    evento.preventDefault();
    limpiar();
    setGuardando(true);
    try {
      const esNuevo = seleccion === "nuevo";
      const guardado = await guardarProveedor(esNuevo ? null : seleccion, formulario);
      setSeleccion(guardado.id);
      setDetalle(guardado);
      setFormulario(formularioDesde(guardado));
      setAviso(esNuevo ? "Proveedor creado." : "Cambios guardados.");
      await cargar();
    } catch (e) {
      setErrores(e.campos ?? {});
      setErrorEditor(e.message);
    } finally {
      setGuardando(false);
    }
  }

  async function eliminar() {
    if (!window.confirm(`¿Eliminar a ${detalle.nombre}? Esta acción no se puede deshacer.`)) return;
    limpiar();
    try {
      await eliminarProveedor(seleccion);
      cerrar();
      await cargar();
    } catch (e) {
      setErrorEditor(e.message);
    }
  }

  return {
    lista,
    error,
    cargando: !lista && !error,
    puedeEditar: Boolean(lista?.puede_editar),
    categoria,
    elegirCategoria: setCategoria,
    seleccion,
    esNuevo: seleccion === "nuevo",
    detalle,
    formulario,
    cambiar: (campo, valor) => setFormulario((f) => ({ ...f, [campo]: valor })),
    errores,
    errorEditor,
    aviso,
    guardando,
    elegir,
    nuevo,
    cerrar,
    guardar,
    eliminar,
  };
}
