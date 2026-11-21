// Controlador de "Pedidos por retirar" en el POS: pedidos online con retiro
// en la sede. Los que se pagan al retirar se cobran (entra al turno); los ya
// pagados en línea solo se entregan.

import { useCallback, useEffect, useState } from "react";

import { aCentavos } from "@/models/dinero";
import { cobrarPedido, entregarPedido, listarPedidosRetiro } from "@/models/posModel";

export function usePedidosRetiroController(onCambio) {
  const [pedidos, setPedidos] = useState(null);
  const [error, setError] = useState(null);
  const [cobrando, setCobrando] = useState(null);
  const [cobrado, setCobrado] = useState(null);
  const [entregado, setEntregado] = useState(null);
  const [errorAccion, setErrorAccion] = useState(null);

  const cargar = useCallback(
    () =>
      listarPedidosRetiro()
        .then((r) => {
          setPedidos(r.pedidos);
          onCambio?.(r.pedidos);
        })
        .catch((e) => setError(e.message)),
    [onCambio],
  );

  useEffect(() => {
    cargar();
  }, [cargar]);

  async function entregar(pedido) {
    if (!window.confirm(`¿Entregar el pedido #${pedido.numero} a ${pedido.cliente}? Ya está pagado.`)) return;
    setCobrado(null);
    setErrorAccion(null);
    try {
      setEntregado(await entregarPedido(pedido.id));
      await cargar();
    } catch (e) {
      setErrorAccion(e.message);
    }
  }

  async function alCobrar(resultado) {
    setCobrando(null);
    setEntregado(null);
    setCobrado(resultado);
    await cargar();
  }

  return {
    pedidos,
    error,
    cargando: !pedidos && !error,
    cobrando,
    totalCentavos: cobrando ? aCentavos(cobrando.total) : 0,
    abrirCobro: (pedido) => {
      setCobrado(null);
      setCobrando(pedido);
    },
    cerrarCobro: () => setCobrando(null),
    registrar: (pagos) => cobrarPedido(cobrando.id, pagos),
    alCobrar,
    cobrado,
    entregar,
    entregado,
    errorAccion,
  };
}
