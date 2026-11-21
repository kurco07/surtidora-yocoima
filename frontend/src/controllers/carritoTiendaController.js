// Controlador del carrito y checkout de la tienda (HU15, HU16): cantidades,
// entrega (retiro o delivery con dirección), método de pago, comprobante y
// confirmar el pedido.

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import {
  agregarDireccion,
  cambiarCantidad,
  crearPedido,
  MAXIMO_COMPROBANTE,
  metodosPara,
  necesitaComprobante,
  obtenerCarrito,
  obtenerTienda,
  quitarDelCarrito,
  salirTienda,
  sedeGuardada,
} from "@/models/tiendaModel";

const DIRECCION_VACIA = { alias: "", direccion: "", referencia: "" };

export function useCarritoTiendaController(empresa) {
  const router = useRouter();
  const [tienda, setTienda] = useState(null);
  const [sede, setSede] = useState(null);
  const [carrito, setCarrito] = useState(null);
  const [error, setError] = useState(null);
  const [errorLinea, setErrorLinea] = useState(null);

  // Checkout
  const [entrega, setEntrega] = useState("retiro_tienda");
  const [direccion, setDireccion] = useState(null);
  const [nuevaDireccion, setNuevaDireccion] = useState(null);
  const [metodoId, setMetodoId] = useState(null);
  const [referencia, setReferencia] = useState("");
  const [archivo, setArchivo] = useState(null);
  const [observaciones, setObservaciones] = useState("");
  const [errores, setErrores] = useState({});
  const [errorPedido, setErrorPedido] = useState(null);
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    obtenerTienda(empresa)
      .then((datos) => {
        if (!datos.cliente) {
          router.replace(`/tienda/${empresa}/entrar`);
          return;
        }
        const guardada = sedeGuardada(empresa);
        const elegida = datos.sedes.find((s) => s.id === guardada) ?? (datos.sedes.length === 1 ? datos.sedes[0] : null);
        if (!elegida) {
          router.replace(`/tienda/${empresa}`);
          return;
        }
        setTienda(datos);
        setSede(elegida.id);
        return obtenerCarrito(empresa, elegida.id).then((c) => {
          setCarrito(c);
          setDireccion(c.direcciones.find((d) => d.es_principal)?.id ?? c.direcciones[0]?.id ?? null);
        });
      })
      .catch((e) => setError(e.message));
  }, [empresa, router]);

  const metodos = carrito ? metodosPara(carrito, entrega) : [];
  // Si el método elegido no sirve para esta entrega (efectivo con delivery), se usa el primero.
  const metodo = metodos.find((m) => m.id === metodoId) ?? metodos[0] ?? null;

  async function cantidad(linea, valor) {
    setErrorLinea(null);
    try {
      setCarrito(await cambiarCantidad(empresa, sede, linea.producto_id, valor));
    } catch (e) {
      setErrorLinea(e.campos?.cantidad ?? e.message);
    }
  }

  async function quitar(linea) {
    setErrorLinea(null);
    try {
      setCarrito(await quitarDelCarrito(empresa, sede, linea.producto_id));
    } catch (e) {
      setErrorLinea(e.message);
    }
  }

  async function guardarDireccion() {
    setErrores({});
    try {
      const respuesta = await agregarDireccion(empresa, nuevaDireccion);
      setCarrito((c) => ({ ...c, direcciones: respuesta.direcciones }));
      setDireccion(respuesta.id);
      setNuevaDireccion(null);
    } catch (e) {
      setErrores(e.campos ?? {});
      setErrorPedido(e.message);
    }
  }

  function elegirArchivo(elegido) {
    setErrores((x) => ({ ...x, comprobante: undefined }));
    if (elegido && elegido.size > MAXIMO_COMPROBANTE) {
      setArchivo(null);
      setErrores((x) => ({ ...x, comprobante: "El archivo pesa más de 5 MB." }));
      return;
    }
    setArchivo(elegido ?? null);
  }

  async function confirmar(evento) {
    evento.preventDefault();
    setErrores({});
    setErrorPedido(null);
    setEnviando(true);
    try {
      const pedido = await crearPedido(empresa, {
        sede,
        entrega,
        direccion,
        metodo: metodo?.id,
        referencia,
        observaciones,
        archivo: necesitaComprobante(metodo) ? archivo : null,
      });
      router.replace(`/tienda/${empresa}/pedidos?nuevo=${pedido.id}`);
    } catch (e) {
      setErrores(e.campos ?? {});
      setErrorPedido(e.message);
      setEnviando(false);
      // El carrito pudo cambiar (stock, precios): se vuelve a leer.
      obtenerCarrito(empresa, sede).then(setCarrito).catch(() => {});
    }
  }

  async function salir() {
    await salirTienda(empresa).catch(() => {});
    router.replace(`/tienda/${empresa}`);
  }

  return {
    tienda,
    cliente: tienda?.cliente ?? null,
    carrito,
    error,
    cargando: !carrito && !error,
    errorLinea,
    cantidad,
    quitar,
    salir,

    entrega,
    elegirEntrega: setEntrega,
    direccion,
    elegirDireccion: setDireccion,
    nuevaDireccion,
    abrirNuevaDireccion: () => setNuevaDireccion(DIRECCION_VACIA),
    cancelarNuevaDireccion: () => setNuevaDireccion(null),
    cambiarNuevaDireccion: (campo, valor) => setNuevaDireccion((d) => ({ ...d, [campo]: valor })),
    guardarDireccion,
    metodos,
    metodo,
    elegirMetodo: setMetodoId,
    referencia,
    setReferencia,
    archivo,
    elegirArchivo,
    observaciones,
    setObservaciones,
    errores,
    errorPedido,
    enviando,
    confirmar,
  };
}
