import CuentaTiendaView from "@/views/tienda-cuenta/CuentaTiendaView";

export default async function PaginaEntrarTienda({ params }) {
  const { empresa } = await params;
  return <CuentaTiendaView empresa={empresa} />;
}
