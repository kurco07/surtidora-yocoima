// Controlador del catálogo de productos: búsqueda, filtro por categoría,
// producto elegido y su formulario (crear, editar, eliminar).

import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import {
  alternarSede,
  cambiarCampo,
  eliminarProducto,
  formularioDesde,
  formularioVacio,
  guardarProducto,
  listarProductos,
  obtenerProducto,
} from "@/models/productosModel";

const ESPERA_BUSQUEDA_MS = 300;

export function useProductosController() {
  // Listado
  const [texto, setTexto] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [categoria, setCategoria] = useState(null);
  const [lista, setLista] = useState(null);
  const [error, setError] = useState(null);

  // Editor: seleccion = null (nada), "nuevo" o el id del producto.
  const [seleccion, setSeleccion] = useState(null);
  const [detalle, setDetalle] = useState(null);
  const [formulario, setFormulario] = useState(null);
  const [errores, setErrores] = useState({});
  const [errorEditor, setErrorEditor] = useState(null);
  const [aviso, setAviso] = useState(null);
  const [guardando, setGuardando] = useState(false);

  // Busca cuando se deja de escribir.
  useEffect(() => {
    const espera = setTimeout(() => setBusqueda(texto), ESPERA_BUSQUEDA_MS);
    return () => clearTimeout(espera);
  }, [texto]);

  const cargarLista = useCallback(() => {
    return listarProductos({ texto: busqueda, categoria })
      .then(setLista)
      .catch((e) => setError(e.message));
  }, [busqueda, categoria]);

  useEffect(() => {
    cargarLista();
  }, [cargarLista]);

  // ?producto=<id> (por ejemplo desde Lotes): abre ese producto una sola vez.
  const pedido = useSearchParams().get("producto");
  const abierto = useRef(null);
  useEffect(() => {
    if (pedido && abierto.current !== pedido) {
      abierto.current = pedido;
      elegir(pedido);
    }
  });

  function limpiarMensajes() {
    setErrores({});
    setErrorEditor(null);
    setAviso(null);
  }

  async function elegir(id) {
    limpiarMensajes();
    setSeleccion(id);
    setFormulario(null);
    try {
      const datos = await obtenerProducto(id);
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
    evento?.preventDefault();
    limpiarMensajes();
    setGuardando(true);
    try {
      const esNuevo = seleccion === "nuevo";
      const guardado = await guardarProducto(esNuevo ? null : seleccion, formulario);
      setSeleccion(guardado.id);
      setDetalle(guardado);
      setFormulario(formularioDesde(guardado));
      setAviso(esNuevo ? "Producto creado." : "Cambios guardados.");
      await cargarLista();
    } catch (e) {
      setErrores(e.campos ?? {});
      setErrorEditor(e.message);
    } finally {
      setGuardando(false);
    }
  }

  async function eliminar() {
    if (!window.confirm(`¿Eliminar "${detalle.nombre}"? Esta acción no se puede deshacer.`)) return;
    limpiarMensajes();
    try {
      await eliminarProducto(seleccion);
      cerrar();
      await cargarLista();
    } catch (e) {
      setErrorEditor(e.message);
    }
  }

  return {
    // Listado
    texto,
    setTexto,
    categoria,
    elegirCategoria: setCategoria,
    lista,
    error,
    cargando: !lista && !error,

    // Editor
    seleccion,
    esNuevo: seleccion === "nuevo",
    detalle,
    formulario,
    cambiar: (campo, valor) => setFormulario((f) => cambiarCampo(f, campo, valor)),
    alternarSede: (sedeId) => setFormulario((f) => alternarSede(f, sedeId)),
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
