import { Suspense } from "react";

import PedidosTiendaView from "@/views/tienda-pedidos/PedidosTiendaView";

// Suspense: la vista lee ?nuevo= de la URL (useSearchParams).
export default async function PaginaPedidos({ params }) {
  const { empresa } = await params;
  return (
    <Suspense>
      <PedidosTiendaView empresa={empresa} />
    </Suspense>
  );
}
