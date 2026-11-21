"use client";

import { usePosController } from "@/controllers/posController";
import AbrirCajaView from "@/views/abrir-caja/AbrirCajaView";
import CierreCajaView from "@/views/cierre-caja/CierreCajaView";
import PedidosView from "@/views/admin-pedidos/PedidosView";
import PedidosRetiroView from "@/views/pos-pedidos/PedidosRetiroView";
import { SinAcceso } from "@/views/compartido/componentes";
import VentaView from "@/views/venta/VentaView";

import { Encabezado } from "./componentes";
import estilos from "./pos.module.css";

// Marco del POS: sin turno abierto muestra "Abrir caja"; con turno, la venta
// (y "Cerrar caja" al terminar el turno).
export default function PosView() {
  const pos = usePosController();

  if (pos.error) return <SinAcceso mensaje={pos.error} onSalir={pos.salir} />;
  if (pos.cargando) return <p className={estilos.cargando}>Cargando…</p>;

  return (
    <main className={estilos.pantalla}>
      <Encabezado
        usuario={pos.estado.usuario}
        turno={pos.turno}
        onSalir={pos.salir}
        onCerrarCaja={pos.cerrando || pos.bandeja ? null : pos.abrirCierre}
        onPedidos={pos.cerrando || pos.bandeja ? null : pos.abrirPedidos}
        pedidosListos={pos.listos}
        onBandeja={pos.atiendePedidos && !pos.cerrando ? (pos.bandeja ? pos.cerrarBandeja : pos.abrirBandeja) : null}
        enBandeja={pos.bandeja}
        pendientes={pos.pendientes}
      />
      {pos.verPedidos && pos.turno && (
        <PedidosRetiroView tasa={pos.turno.tasa} onCerrar={pos.cerrarPedidos} onCambio={pos.contarListos} />
      )}
      {pos.turno ? (
        <>
          {pos.cerrando && <CierreCajaView onVolver={pos.volverDeCierre} onTerminar={pos.alTerminarCierre} />}
          {pos.bandeja && <PedidosView />}
          {/* Oculta (no desmontada) mientras se cierra o se ven los pedidos, para no perder el carrito. */}
          <div hidden={pos.cerrando || pos.bandeja}>
            <VentaView onSinSesion={pos.irAlLogin} />
          </div>
        </>
      ) : (
        <AbrirCajaView sedes={pos.estado.sedes} onAbierta={pos.alAbrirTurno} />
      )}
    </main>
  );
}
