import CarritoTiendaView from "@/views/tienda-carrito/CarritoTiendaView";

export default async function PaginaCarrito({ params }) {
  const { empresa } = await params;
  return <CarritoTiendaView empresa={empresa} />;
}
