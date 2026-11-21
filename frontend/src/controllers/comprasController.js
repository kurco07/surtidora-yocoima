// Controlador de compras: filtros, lista y sugerencias; el panel lateral
// muestra una orden (con sus acciones y la recepción) o el formulario de una
// orden nueva o en borrador.

import { useCallback, useEffect, useState } from "react";

import {
  agregarLinea,
  buscarProductosCompra,
  cambiarLinea,
  FILTROS_COMPRAS,
  guardarOrden,
  hacerAccion,
  listarCompras,
  obtenerOrden,
  ordenDesde,
  ordenDesdeSugerencia,
  ordenVacia,
  quitarLinea,
  recepcionDesde,
  recibirOrden,
} from "@/models/comprasModel";

const ESPERA_BUSQUEDA_MS = 300;

export function useComprasController() {
  const [estado, setEstado] = useState("todas");
  const [sede, setSede] = useState(null);
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);

  // Panel lateral: { modo: 'ver' | 'editar', id } o null.
  const [panel, setPanel] = useState(null);
  const [detalle, setDetalle] = useState(null);
  const [formulario, setFormulario] = useState(null);
  const [recepcion, setRecepcion] = useState(null);
  const [comentario, setComentario] = useState("");
  const [errores, setErrores] = useState({});
  const [errorPanel, setErrorPanel] = useState(null);
  const [aviso, setAviso] = useState(null);
  const [ocupado, setOcupado] = useState(false);

  // Buscador de productos del formulario
  const [texto, setTexto] = useState("");
  const [resultados, setResultados] = useState([]);

  const cargar = useCallback(
    () =>
      listarCompras({ estado, sede })
        .then((respuesta) => {
          setDatos({ ...respuesta, filtros: `${estado}|${sede}` });
          setError(null);
        })
        .catch((e) => setError(e.message)),
    [estado, sede],
  );

  useEffect(() => {
    cargar();
  }, [cargar]);

  const proveedorElegido = formulario?.proveedor;
  useEffect(() => {
    const espera = setTimeout(() => {
      if (!texto.trim()) {
        setResultados([]);
        return;
      }
      buscarProductosCompra(texto, proveedorElegido)
        .then(setResultados)
        .catch(() => setResultados([]));
    }, ESPERA_BUSQUEDA_MS);
    return () => clearTimeout(espera);
  }, [texto, proveedorElegido]);

  function limpiar() {
    setErrores({});
    setErrorPanel(null);
    setAviso(null);
    setComentario("");
    setRecepcion(null);
  }

  async function ver(id) {
    limpiar();
    setPanel({ modo: "ver", id });
    setDetalle(null);
    setFormulario(null);
    try {
      setDetalle(await obtenerOrden(id));
    } catch (e) {
      setErrorPanel(e.message);
    }
  }

  function nueva(sugerencia) {
    limpiar();
    setPanel({ modo: "editar", id: null });
    setDetalle(null);
    setFormulario(sugerencia ? ordenDesdeSugerencia(sugerencia) : ordenVacia(datos?.sedes ?? []));
  }

  function editar() {
    limpiar();
    setPanel({ modo: "editar", id: detalle.id });
    setFormulario(ordenDesde(detalle));
  }

  async function guardar(evento) {
    evento.preventDefault();
    setErrores({});
    setErrorPanel(null);
    setOcupado(true);
    try {
      const orden = await guardarOrden(panel.id, formulario);
      setPanel({ modo: "ver", id: orden.id });
      setDetalle(orden);
      setFormulario(null);
      setAviso(`Orden ${orden.codigo} guardada como borrador.`);
      await cargar();
    } catch (e) {
      setErrores(e.campos ?? {});
      setErrorPanel(e.message);
    } finally {
      setOcupado(false);
    }
  }

  async function accion(nombre) {
    if (nombre === "cancelar" && !window.confirm(`¿Cancelar la orden ${detalle.codigo}?`)) return;
    setErrores({});
    setErrorPanel(null);
    setAviso(null);
    setOcupado(true);
    try {
      setDetalle(await hacerAccion(detalle.id, nombre, comentario));
      setComentario("");
      await cargar();
    } catch (e) {
      setErrores(e.campos ?? {});
      setErrorPanel(e.campos?.comentario ?? e.message);
    } finally {
      setOcupado(false);
    }
  }

  async function confirmarRecepcion(evento) {
    evento.preventDefault();
    setErrorPanel(null);
    setOcupado(true);
    try {
      const orden = await recibirOrden(detalle.id, recepcion);
      setDetalle(orden);
      setRecepcion(null);
      setAviso("Mercancía recibida: se crearon los lotes y el stock subió.");
      await cargar();
    } catch (e) {
      setErrorPanel(e.campos?.lineas ?? e.message);
    } finally {
      setOcupado(false);
    }
  }

  const sedes = datos?.sedes ?? [];
  return {
    filtros: FILTROS_COMPRAS,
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

    panel,
    cerrarPanel: () => setPanel(null),
    detalle,
    ver,
    nueva,
    editar,
    errores,
    errorPanel,
    aviso,
    ocupado,

    // Formulario
    formulario,
    cambiar: (campo, valor) => setFormulario((f) => ({ ...f, [campo]: valor })),
    texto,
    setTexto,
    resultados,
    agregar: (producto) => {
      setFormulario((f) => agregarLinea(f, producto));
      setTexto("");
      setResultados([]);
    },
    cambiarLinea: (productoId, campo, valor) => setFormulario((f) => cambiarLinea(f, productoId, campo, valor)),
    quitarLinea: (productoId) => setFormulario((f) => quitarLinea(f, productoId)),
    guardar,

    // Acciones
    comentario,
    setComentario,
    accion,

    // Recepción
    recepcion,
    abrirRecepcion: () => setRecepcion(recepcionDesde(detalle)),
    cancelarRecepcion: () => setRecepcion(null),
    cambiarRecepcion: (campo, valor) => setRecepcion((r) => ({ ...r, [campo]: valor })),
    cambiarLineaRecepcion: (detalleId, campo, valor) =>
      setRecepcion((r) => ({ ...r, lineas: r.lineas.map((l) => (l.detalle === detalleId ? { ...l, [campo]: valor } : l)) })),
    confirmarRecepcion,
  };
}
