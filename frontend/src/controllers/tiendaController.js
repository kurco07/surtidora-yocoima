// Controlador del catálogo de la tienda: datos de la tienda, sede elegida,
// catálogo de esa sede, filtros, el producto abierto ("Elegir presentación")
// y el carrito del cliente (para agregar y para la barra de abajo).

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import {
  agregarAlCarrito,
  filtrar,
  obtenerCarrito,
  guardarSede,
  obtenerCatalogo,
  obtenerTienda,
  salirTienda,
  sedeGuardada,
} from "@/models/tiendaModel";

export function useTiendaController(empresa) {
  const router = useRouter();
  const [tienda, setTienda] = useState(null);
  const [sede, setSede] = useState(null);
  const [catalogo, setCatalogo] = useState(null);
  const [error, setError] = useState(null);
  const [categoria, setCategoria] = useState(null);
  const [texto, setTexto] = useState("");
  const [abierto, setAbierto] = useState(null);
  const [carrito, setCarrito] = useState(null);
  const [agregando, setAgregando] = useState(false);
  const [errorAgregar, setErrorAgregar] = useState(null);
  const [aviso, setAviso] = useState(null);

  useEffect(() => {
    obtenerTienda(empresa)
      .then((datos) => {
        setTienda(datos);
        // La sede recordada si sigue existiendo; si solo hay una, esa.
        const recordada = datos.sedes.find((s) => s.id === sedeGuardada(empresa));
        setSede(recordada?.id ?? (datos.sedes.length === 1 ? datos.sedes[0].id : null));
      })
      .catch((e) => setError(e.estado === 404 ? "Esta tienda no existe." : e.message));
  }, [empresa]);

  useEffect(() => {
    if (!sede) return undefined;
    let vigente = true;
    obtenerCatalogo(empresa, sede)
      .then((datos) => vigente && setCatalogo(datos))
      .catch((e) => vigente && setError(e.message));
    return () => {
      vigente = false;
    };
  }, [empresa, sede]);

  const conCliente = Boolean(tienda?.cliente);
  useEffect(() => {
    if (!sede || !conCliente) return undefined;
    let vigente = true;
    obtenerCarrito(empresa, sede)
      .then((datos) => vigente && setCarrito(datos))
      .catch(() => {});
    return () => {
      vigente = false;
    };
  }, [empresa, sede, conCliente]);

  // Sin cuenta no hay carrito: se manda a entrar.
  async function agregar(producto, cantidad) {
    if (!conCliente) {
      router.push(`/tienda/${empresa}/entrar`);
      return;
    }
    setErrorAgregar(null);
    setAgregando(true);
    try {
      setCarrito(await agregarAlCarrito(empresa, sede, producto.id, cantidad));
      setAbierto(null);
      setAviso(`Agregaste ${producto.nombre} al carrito.`);
    } catch (e) {
      setErrorAgregar(e.campos?.cantidad ?? e.message);
    } finally {
      setAgregando(false);
    }
  }

  function elegirSede(id) {
    guardarSede(empresa, id);
    setCategoria(null);
    setSede(id);
  }

  async function salir() {
    await salirTienda(empresa).catch(() => {});
    setTienda((t) => ({ ...t, cliente: null }));
    setCarrito(null);
    // Los precios pueden cambiar (un mayorista vuelve a ver los de detal).
    if (sede) setCatalogo(await obtenerCatalogo(empresa, sede));
  }

  const sedeActual = tienda?.sedes.find((s) => s.id === sede) ?? null;
  return {
    tienda,
    error,
    cargando: !tienda && !error,
    cliente: tienda?.cliente ?? null,
    sedes: tienda?.sedes ?? [],
    sede: sedeActual,
    elegirSede,
    cambiarSede: () => setSede(null),
    catalogo: catalogo && catalogo.sede.id === sede ? catalogo : null,
    categoria,
    elegirCategoria: setCategoria,
    texto,
    setTexto,
    productos: catalogo ? filtrar(catalogo.productos, categoria, texto) : [],
    abierto,
    abrir: (producto) => {
      setErrorAgregar(null);
      setAviso(null);
      setAbierto(producto);
    },
    cerrar: () => setAbierto(null),
    carrito: carrito && carrito.sede.id === sede ? carrito : null,
    agregar,
    agregando,
    errorAgregar,
    aviso,
    salir,
  };
}
