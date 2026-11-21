import CatalogoTiendaView from "@/views/tienda-catalogo/CatalogoTiendaView";

// Tienda online de una empresa: /tienda/surtidora-yocoima
export default async function PaginaTienda({ params }) {
  const { empresa } = await params;
  return <CatalogoTiendaView empresa={empresa} />;
}
