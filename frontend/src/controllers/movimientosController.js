// Controlador de movimientos: filtros (tipo, sede, búsqueda), la lista y el
// formulario de ajuste manual (producto -> lote -> merma o corrección).

import { useCallback, useEffect, useState } from "react";

import { buscarProductos, obtenerLotes } from "@/models/lotesModel";
import { formularioAjuste, listarMovimientos, lotesElegibles, registrarAjuste } from "@/models/movimientosModel";

const ESPERA_BUSQUEDA_MS = 300;

export function useMovimientosController() {
  // Lista
  const [tipo, setTipo] = useState("todos");
  const [sede, setSede] = useState(null);
  const [texto, setTexto] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);

  // Ajuste: producto elegido, sus lotes y el formulario
  const [textoProducto, setTextoProducto] = useState("");
  const [resultados, setResultados] = useState([]);
  const [producto, setProducto] = useState(null);
  const [lotes, setLotes] = useState([]);
  const [formulario, setFormulario] = useState(formularioAjuste);
  const [errores, setErrores] = useState({});
  const [errorAjuste, setErrorAjuste] = useState(null);
  const [aviso, setAviso] = useState(null);
  const [guardando, setGuardando] = useState(false);

  useEffect(() => {
    const espera = setTimeout(() => setBusqueda(texto), ESPERA_BUSQUEDA_MS);
    return () => clearTimeout(espera);
  }, [texto]);

  const cargar = useCallback(
    () =>
      listarMovimientos({ sede, tipo, texto: busqueda })
        .then((respuesta) => {
          setDatos({ ...respuesta, filtros: `${sede}|${tipo}|${busqueda}` });
          setError(null);
        })
        .catch((e) => setError(e.message)),
    [sede, tipo, busqueda],
  );

  useEffect(() => {
    cargar();
  }, [cargar]);

  useEffect(() => {
    const espera = setTimeout(() => {
      buscarProductos(textoProducto)
        .then(setResultados)
        .catch(() => setResultados([]));
    }, ESPERA_BUSQUEDA_MS);
    return () => clearTimeout(espera);
  }, [textoProducto]);

  async function elegirProducto(elegido) {
    setTextoProducto("");
    setResultados([]);
    setProducto(elegido);
    setLotes([]);
    setErrores({});
    setErrorAjuste(null);
    setAviso(null);
    try {
      const respuesta = await obtenerLotes({ producto: elegido.id });
      setLotes(respuesta.lotes);
      setFormulario((f) => ({ ...f, lote: lotesElegibles(respuesta.lotes, f)[0]?.id ?? "" }));
    } catch (e) {
      setErrorAjuste(e.message);
    }
  }

  // Al cambiar de producto se olvida el lote elegido del anterior.
  function quitarProducto() {
    setProducto(null);
    setLotes([]);
    setFormulario((f) => ({ ...f, lote: "" }));
  }

  function cambiar(campo, valor) {
    setFormulario((f) => {
      const nuevo = { ...f, [campo]: valor };
      // Si el lote elegido deja de servir (ej. agotado para una merma), se toma el primero que sirva.
      const elegibles = lotesElegibles(lotes, nuevo);
      if (!elegibles.some((l) => l.id === nuevo.lote)) nuevo.lote = elegibles[0]?.id ?? "";
      return nuevo;
    });
  }

  async function registrar(evento) {
    evento.preventDefault();
    setErrores({});
    setErrorAjuste(null);
    setAviso(null);
    setGuardando(true);
    try {
      const movimiento = await registrarAjuste(formulario);
      setAviso(`${movimiento.tipo === "merma" ? "Merma registrada" : "Ajuste registrado"}: ${movimiento.cantidad} ${movimiento.unidad} en el lote ${movimiento.lote}.`);
      setFormulario((f) => ({ ...formularioAjuste(), tipo: f.tipo, direccion: f.direccion, lote: f.lote }));
      const [respuesta] = await Promise.all([obtenerLotes({ producto: producto.id }), cargar()]);
      setLotes(respuesta.lotes);
    } catch (e) {
      setErrores(e.campos ?? {});
      setErrorAjuste(e.message);
    } finally {
      setGuardando(false);
    }
  }

  const sedes = datos?.sedes ?? [];
  return {
    // Lista
    tipo,
    elegirTipo: setTipo,
    texto,
    setTexto,
    sedes,
    sede,
    elegirSede: (id) => setSede(id || null),
    variasSedes: sedes.length > 1,
    nombreSede: sedes.find((s) => s.id === sede)?.nombre ?? (sedes.length === 1 ? sedes[0].nombre : null),
    datos,
    error,
    cargando: !datos && !error,
    actualizando: Boolean(datos) && datos.filtros !== `${sede}|${tipo}|${busqueda}`,

    // Ajuste
    textoProducto,
    setTextoProducto,
    resultados,
    producto,
    elegirProducto,
    quitarProducto,
    lotes: lotesElegibles(lotes, formulario),
    formulario,
    cambiar,
    errores,
    errorAjuste,
    aviso,
    guardando,
    registrar,
  };
}
