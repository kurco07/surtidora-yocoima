// Controlador de "Nueva venta": catálogo, búsqueda, categorías, líneas,
// cliente, nota y qué ventana está abierta.

import { useCallback, useEffect, useMemo, useState } from "react";

import { obtenerCatalogo } from "@/models/posModel";
import {
  agregarLinea,
  cambiarCantidad,
  filtrarCatalogo,
  quitarLinea,
  tipoDeCliente,
  totalCentavos,
} from "@/models/ventaModel";

export function useVentaController(onSinSesion) {
  const [catalogo, setCatalogo] = useState(null);
  const [error, setError] = useState(null);
  const [busqueda, setBusqueda] = useState("");
  const [categoria, setCategoria] = useState(null);
  const [lineas, setLineas] = useState([]);
  const [cliente, setCliente] = useState(null);
  const [nota, setNota] = useState("");
  const [eligiendo, setEligiendo] = useState(null); // producto con presentaciones
  const [ventana, setVentana] = useState(null); // 'cliente' | 'cobro'
  const [registrada, setRegistrada] = useState(null);

  const cargarCatalogo = useCallback(() => {
    obtenerCatalogo()
      .then(setCatalogo)
      .catch((e) => (e.sinSesion ? onSinSesion() : setError(e.message)));
  }, [onSinSesion]);

  useEffect(cargarCatalogo, [cargarCatalogo]);

  const tipo = tipoDeCliente(cliente);

  const visibles = useMemo(
    () => filtrarCatalogo(catalogo?.productos ?? [], busqueda, categoria),
    [catalogo, busqueda, categoria],
  );

  // Cada categoría principal tiene su color de tarjeta.
  const indiceCategoria = useMemo(
    () => Object.fromEntries((catalogo?.categorias ?? []).map((c, i) => [c.id, i])),
    [catalogo],
  );

  return {
    catalogo,
    error,
    cargando: !catalogo && !error,
    tasa: catalogo?.tasa ?? null,
    categorias: catalogo?.categorias ?? [],
    visibles,
    indiceCategoria,
    busqueda,
    setBusqueda,
    categoria,
    setCategoria,

    lineas,
    tipo,
    totalCentavos: totalCentavos(lineas, tipo),
    agregar: (producto, cantidad) => {
      setLineas((actuales) => agregarLinea(actuales, producto, cantidad));
      setEligiendo(null);
    },
    cambiarCantidad: (id, valor) => setLineas((actuales) => cambiarCantidad(actuales, id, valor)),
    quitar: (id) => setLineas((actuales) => quitarLinea(actuales, id)),
    vaciar: () => setLineas([]),

    cliente,
    elegirCliente: (nuevo) => {
      setCliente(nuevo);
      setVentana(null);
    },
    nota,
    setNota,

    eligiendo,
    elegirPresentacion: setEligiendo,
    cerrarPresentaciones: () => setEligiendo(null),
    ventana,
    abrirClientes: () => setVentana("cliente"),
    abrirCobro: () => setVentana("cobro"),
    cerrarVentana: () => setVentana(null),

    registrada,
    alRegistrar: (venta) => {
      setVentana(null);
      setRegistrada(venta);
    },
    nuevaVenta: () => {
      setLineas([]);
      setCliente(null);
      setNota("");
      setRegistrada(null);
      cargarCatalogo(); // Refresca el stock.
    },
  };
}
