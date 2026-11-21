// Controlador de "Mis pedidos" en la tienda: la lista del cliente y el
// pedido abierto. ?nuevo=<id> marca el pedido recién enviado.

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { misPedidos, obtenerPedido, obtenerTienda, salirTienda } from "@/models/tiendaModel";

export function usePedidosTiendaController(empresa) {
  const router = useRouter();
  const nuevo = useSearchParams().get("nuevo");
  const [tienda, setTienda] = useState(null);
  const [pedidos, setPedidos] = useState(null);
  const [error, setError] = useState(null);
  const [abierto, setAbierto] = useState(null);
  const [detalle, setDetalle] = useState(null);

  useEffect(() => {
    obtenerTienda(empresa)
      .then((datos) => {
        if (!datos.cliente) {
          router.replace(`/tienda/${empresa}/entrar`);
          return;
        }
        setTienda(datos);
        return misPedidos(empresa).then((r) => setPedidos(r.pedidos));
      })
      .catch((e) => setError(e.message));
  }, [empresa, router]);

  // Sin abrir otro a mano, el recién enviado se muestra abierto.
  const elegido = abierto ?? nuevo;
  useEffect(() => {
    if (!elegido) return undefined;
    let vigente = true;
    obtenerPedido(empresa, elegido)
      .then((datos) => vigente && setDetalle(datos))
      .catch(() => {});
    return () => {
      vigente = false;
    };
  }, [empresa, elegido]);

  async function salir() {
    await salirTienda(empresa).catch(() => {});
    router.replace(`/tienda/${empresa}`);
  }

  return {
    tienda,
    cliente: tienda?.cliente ?? null,
    pedidos,
    error,
    cargando: !pedidos && !error,
    nuevo: pedidos?.find((p) => p.id === nuevo) ?? null,
    elegido,
    detalle: detalle && detalle.id === elegido ? detalle : null,
    abrir: (id) => setAbierto(id === elegido ? "" : id),
    salir,
  };
}
